"""python -m simulator.bancada ensaios"""
import argparse,json,sys
from datetime import date,timedelta
from pathlib import Path
import httpx
from . import anotar,campanha,conciliacao,conferencia,ensaios,equipamentos,etapas,fusao,relatorio
from .sensores import CENARIOS

# Perfis da câmera virtual (contrato 21), sem importar o OpenCV; test_condicoes confere com cena_sintetica.PERFIS.
PERFIS=('ideal','sala','dificil',*(f'dificil-{g}' for g in ('luz','sombra','mao','reflexo','impressao','ruido','lente')))

def pasta(nome):
    """Um nome simples fica em simulator/saida/; um caminho é usado como está."""
    p=Path(nome)
    return p if p.is_absolute() or len(p.parts)>1 else etapas.SAIDA/p

def opcoes_camera(a):
    """None para a câmera direta; senão, as opções da câmera virtual. Recusa opção de câmera virtual sem ela."""
    dadas={k:v for k,v in dict(resolucao=a.resolucao,exposicao_ms=a.exposicao,lado_pulseira_mm=a.lado_pulseira,lado_embalagem_mm=a.lado_embalagem,condicoes=a.condicoes).items() if v is not None}
    if a.camera=='direta':
        if dadas:
            sys.exit('--resolucao, --exposicao, --lado-pulseira, --lado-embalagem e --condicoes valem só com --camera virtual')
        return None
    if a.equipamento!='simulado':
        sys.exit('A câmera virtual só existe com --equipamento simulado')
    try:
        import cv2
        from . import camera_virtual
    except ImportError:
        sys.exit('Falta a dependência da bancada: python -m pip install -r requirements-bancada.txt')
    for k in ('lado_pulseira_mm','lado_embalagem_mm'):
        if k in dadas and not 10<=dadas[k]<=200:
            sys.exit('O lado do marcador vai de 10 a 200 mm')
    if dadas.get('exposicao_ms',0)<0 or dadas.get('exposicao_ms',0)>50:
        sys.exit('--exposicao vai de 0 a 50 ms')
    return camera_virtual.PADRAO|dadas

def marcadores_cli(a):
    try:
        import cv2
        from . import cena_sintetica,marcadores,marcadores_ensaio
        from .modelos import Vista
    except ImportError:
        sys.exit('Falta a dependência da bancada: python -m pip install -r requirements-bancada.txt')
    a.pasta.mkdir(parents=True,exist_ok=True)
    if a.acao=='ensaio' and a.condicoes:   # contrato 21: só a leitura com as condições pedidas
        perfis=a.condicoes.split(',')
        if errados:=[x for x in perfis if x not in PERFIS]:
            sys.exit(f"Condições desconhecidas: {', '.join(errados)}. Use: {', '.join(PERFIS)}")
        s=marcadores_ensaio.condicoes(a.familia or marcadores.FAMILIA,perfis,a.semente,lambda t:print(t,flush=True))
        etapas.gravar_json(a.pasta/'condicoes.json',s)
        (a.pasta/'condicoes.md').write_text(marcadores_ensaio.relatorio_condicoes(s),encoding='utf8',newline='\n')
        print(f"Relatório em {a.pasta/'condicoes.md'}")
        return
    if a.acao=='ensaio':
        s=marcadores_ensaio.ensaio(a.semente,lambda t:print(t,flush=True))
        etapas.gravar_json(a.pasta/'marcadores.json',s)
        (a.pasta/'marcadores.md').write_text(marcadores_ensaio.relatorio(s),encoding='utf8',newline='\n')
        print(f"Relatório em {a.pasta/'marcadores.md'}")
        falhas=[k for k,v in marcadores_ensaio.cumprido(s).items() if not v]
        if falhas:
            print('Não cumprido: '+', '.join(falhas))
        return
    if (a.pasta/'tabela.json').exists():
        sys.exit(f"{a.pasta/'tabela.json'} já existe. Reimprimir com outra tabela trocaria os números dos marcadores")
    vista=Vista.model_validate_json(a.vista.read_text(encoding='utf8')) if a.vista else cena_sintetica.vista_padrao(a.familia or marcadores.FAMILIA)
    if a.familia and a.familia!=vista.familia:
        sys.exit(f'A vista é de {vista.familia}')
    c=campanha.Campanha.model_validate_json(a.campanha.read_text(encoding='utf8')) if a.campanha else None
    embalagens=sorted(c.marcadores) if c else [f'E{i:05d}' for i in range(1,a.embalagens+1)]
    tabela=marcadores.montar_tabela(vista.familia,embalagens,[f'P{i:02d}' for i in range(1,a.pulseiras+1)],tuple(x.numero for x in vista.ancoras))
    if c:
        problemas=marcadores.conferir_tabela(tabela,c)
        if problemas:
            sys.exit('\n'.join(problemas))
    for nome,img in marcadores.ficha(vista,tabela):
        if not cv2.imwrite(str(a.pasta/nome),img):
            sys.exit(f'Não foi possível gravar {a.pasta/nome}')
    etapas.gravar_json(a.pasta/'tabela.json',tabela.model_dump())
    if not a.vista:
        etapas.gravar_json(a.pasta/'vista.json',vista.model_dump())
        print('Aviso: vista fictícia do ensaio. Meça a montagem real antes de usar a câmera.')
    print(f"Ficha em {a.pasta}: imprimir em 300 dpi, sem ajustar à página, e conferir a régua de 100 mm")

def main(argv=None):
    a=argparse.ArgumentParser(prog='simulator.bancada',description='Bancada virtual: mede a fusão em arquivos, sem cobrança.')
    sub=a.add_subparsers(dest='comando',required=True)
    g=sub.add_parser('gerar',help='cria observações e anotação')
    g.add_argument('--cenario',choices=tuple(CENARIOS),required=True)
    g.add_argument('--semente',type=int,required=True,help='1 a 999 para ajuste, 1001 a 1999 para avaliação')
    g.add_argument('--visitas',type=int,default=1000)
    g.add_argument('--saida',type=pasta,required=True,help='nome em simulator/saida/ ou caminho')
    r=sub.add_parser('prever',help='lê só observacoes.jsonl e, na regra nova, saidas.jsonl')
    r.add_argument('pasta',type=pasta)
    r.add_argument('--regra',choices=etapas.REGRAS,default='atual')
    sub.add_parser('avaliar',help='compara previsões com a anotação').add_argument('pasta',type=pasta)
    e=sub.add_parser('ensaios',help='piloto, RF10 simulado, todos os cenários e comparação das regras')
    e.add_argument('--visitas',type=int,default=1000,help='por semente')
    e.add_argument('--relatorio',type=Path,help='pasta do relatório final; padrão simulator/saida/ensaios')
    e.add_argument('--comparar',choices=tuple(ensaios.COMPARACAO),default='ajuste',help='sementes da comparação; avaliacao roda uma vez por versão da regra')
    k=sub.add_parser('calibrar',help='cria a campanha com as embalagens pesadas à mão')
    k.add_argument('medidas',type=Path,help='uma linha por embalagem: {"sku":"cafe","peso_g":512.4}')
    k.add_argument('--saida',type=Path,required=True,help='arquivo campanha.json a criar, fora do projeto')
    k.add_argument('--id',required=True,help='nome da campanha, sem dados pessoais')
    k.add_argument('--validade-dias',type=int,required=True)
    k.add_argument('--detalhes',type=Path,help='JSON com marcadores, equipamentos, zonas, peso padrão e prazos')
    k=sub.add_parser('capturar',help='lê os equipamentos e grava observações')
    k.add_argument('pasta',type=pasta)
    k.add_argument('--equipamento',choices=('simulado','real'),required=True)
    k.add_argument('--loja',default='rio',help='loja das aprovações, para equipamento real')
    k.add_argument('--semente',type=int,default=1)
    k.add_argument('--visitas',type=int,default=60)
    k.add_argument('--falha',choices=equipamentos.FALHAS,default='nenhuma')
    k.add_argument('--anotadores',action='store_true',help='cria também dois anotadores simulados')
    k.add_argument('--camera',choices=('direta','virtual'),default='direta',help='virtual: cada quadro vira imagem e passa pelo leitor de marcadores (contrato 19)')
    k.add_argument('--resolucao',choices=('1080p','4K'),help='câmera virtual; padrão 1080p')
    k.add_argument('--exposicao',type=float,help='câmera virtual, em ms; padrão 0, sem borrão')
    k.add_argument('--lado-pulseira',type=float,help='câmera virtual, marcador da pulseira em mm; padrão 40')
    k.add_argument('--lado-embalagem',type=float,help='câmera virtual, marcador da embalagem em mm; padrão 50')
    k.add_argument('--condicoes',choices=PERFIS,help='câmera virtual: luz, sombra, mão, reflexo, impressão, ruído e lente (contrato 21); padrão ideal')
    k=sub.add_parser('anotar',help='abre a tela de um anotador, só nesta máquina')
    k.add_argument('pasta',type=pasta)
    k.add_argument('--anotador',type=int,choices=(1,2),required=True)
    k.add_argument('--porta',type=int,default=8010)
    sub.add_parser('conciliar',help='compara os dois anotadores').add_argument('pasta',type=pasta)
    k=sub.add_parser('resolver',help='registra a decisão da terceira pessoa sobre uma divergência')
    k.add_argument('pasta',type=pasta)
    k.add_argument('id')
    k.add_argument('--escolha',choices=('1','2','nenhuma','outra'),required=True)
    k.add_argument('--cartao')
    k.add_argument('--sku',choices=('cafe','arroz'))
    k.add_argument('--acao',choices=('pegar','devolver'))
    k.add_argument('--unidades',type=int)
    m=sub.add_parser('marcadores',help='leitor de marcadores: ficha para imprimir ou ensaio sintético (contrato 18)')
    m.add_argument('acao',choices=('ficha','ensaio'))
    m.add_argument('--pasta',type=pasta,required=True,help='onde gravar; um nome simples fica em simulator/saida/')
    m.add_argument('--vista',type=Path,help='vista.json medida na montagem; sem ela, a vista fictícia do ensaio')
    m.add_argument('--familia',choices=('apriltag_36h11','aruco_4x4_250'),help='padrão: a escolhida pelo ensaio')
    m.add_argument('--campanha',type=Path,help='usa os marcadores desta campanha e confere a tabela')
    m.add_argument('--embalagens',type=int,default=0,help='sem campanha: quantas embalagens numerar')
    m.add_argument('--pulseiras',type=int,default=40)
    m.add_argument('--semente',type=int,default=1)
    m.add_argument('--condicoes',help='ensaio: perfis separados por vírgula (contrato 21); mede só a leitura com essas condições')
    c=sub.add_parser('conferir',help='compara uma execução encerrada com a verdade do motor; só lê')
    c.add_argument('run_id')
    c.add_argument('--porta',type=int,default=8000,help='porta da API em 127.0.0.1')
    a=a.parse_args(argv)
    sys.stdout.reconfigure(encoding='utf8') if hasattr(sys.stdout,'reconfigure') else None
    if getattr(a,'visitas',1)<1:
        sys.exit('--visitas deve ser pelo menos 1')
    try:
        if a.comando=='gerar':
            etapas.etapa_gerar(a.saida,a.cenario,a.semente,a.visitas)
            print(f'Bancada {a.cenario} em {a.saida}, semente de {etapas.faixa(a.semente)}')
        elif a.comando=='prever':
            etapas.etapa_prever(a.pasta,a.regra)
            print(f"Previsões em {a.pasta/'previsoes.jsonl'}")
        elif a.comando=='avaliar':
            print(relatorio.uma_avaliacao(etapas.etapa_avaliar(a.pasta)[1]))
        elif a.comando=='calibrar':
            etapas.recusar_projeto(a.saida)
            if a.saida.exists():
                sys.exit(f'{a.saida} já existe. Uma campanha não é sobrescrita')
            if not 1<=a.validade_dias<=90:
                sys.exit('--validade-dias vai de 1 a 90')
            extra=etapas.ler_detalhes(a.detalhes) if a.detalhes else {}
            x=campanha.calibrar(etapas.ler(a.medidas,campanha.Pesagem),a.id,date.today()+timedelta(days=a.validade_dias),**extra)
            etapas.gravar_campanha(a.saida,x)
            print(f'Campanha em {a.saida}, tolerância de {x.tolerancia_g} g')
            for p,n,q,m in campanha.ambiguidades(x):
                print(f'A balança não separa {n} {p} de {m} {q}')
        elif a.comando=='capturar':
            if a.equipamento=='real':
                etapas.conferir_real(a.pasta,a.loja)
            d=etapas.etapa_capturar(a.pasta,a.semente,a.visitas,a.falha,a.anotadores,opcoes_camera(a))
            print(f"{d['observacoes']} observações em {a.pasta}, de equipamento simulado"+(', câmera virtual' if 'camera' in d else ''))
            if 'camera' in d:
                k=d['camera']
                print(f"Câmera: {k['resolucao']}, {k['exposicao_ms']:g} ms, pulseira de {k['lado_pulseira_mm']:g} mm, embalagem de {k['lado_embalagem_mm']:g} mm; "
                      f"{k['quadros_diferentes']} de {k['quadros']} quadros diferentes da cena"
                      +(f"; condições {k['condicoes']}, {k['codigos_errados']} códigos errados" if 'condicoes' in k else ''))
            for k,n in d['avisos'].items():
                print(f'Aviso: {k}: {n}')
        elif a.comando=='anotar':
            etapas.recusar_projeto(a.pasta)
            a.pasta.mkdir(parents=True,exist_ok=True)
            with anotar.servidor(a.pasta,a.anotador,a.porta) as s:
                print(f'Anotador {a.anotador} em http://127.0.0.1:{s.server_port}. Ctrl+C encerra',flush=True)
                try:
                    s.serve_forever()
                except KeyboardInterrupt:
                    pass
        elif a.comando in ('conciliar','resolver'):
            d=conciliacao.Decisao(**{k:getattr(a,k) for k in ('id','escolha','cartao','sku','acao','unidades')}) if a.comando=='resolver' else None
            print(relatorio.conciliacao(etapas.etapa_conciliar(a.pasta,d)))
        elif a.comando=='ensaios':
            base=etapas.SAIDA/'ensaios'
            destino=a.relatorio or base
            registro=destino/f'avaliacao-regra-{fusao.VERSAO}.json'
            if a.comparar=='avaliacao' and registro.exists():
                sys.exit(f'A regra {fusao.VERSAO} já foi avaliada: {registro}. Uma nova avaliação exige outra versão e outra faixa')
            destino.mkdir(parents=True,exist_ok=True)
            avisar=lambda t:print(t,flush=True)
            d=ensaios.rodar(range(1001,1006),a.visitas,2000,base,avisar)
            d['comparacao']=ensaios.comparar(a.comparar,a.visitas,base,avisar)
            if a.comparar=='avaliacao':
                etapas.gravar_json(registro,d['comparacao'])
            etapas.gravar_json(destino/'ensaios.json',d)
            (destino/'ensaios.md').write_text(relatorio.ensaios(d),encoding='utf8',newline='\n')
            print(f"Relatório em {destino/'ensaios.md'}")
            if not all(x['igual'] for x in d['piloto']):
                sys.exit('Há variação do piloto diferente do esperado')
        elif a.comando=='marcadores':
            marcadores_cli(a)
        else:
            arquivo=etapas.SAIDA/f'{a.run_id}.jsonl'
            if Path(a.run_id).name!=a.run_id or not arquivo.exists():
                sys.exit(f'Sem arquivo da verdade para {a.run_id} em {etapas.SAIDA}')
            verdade=[json.loads(x) for x in arquivo.read_text(encoding='utf8').splitlines()]
            with httpx.Client(base_url=f'http://127.0.0.1:{a.porta}',timeout=30,trust_env=False) as http:
                print(conferencia.texto(conferencia.conferir(*conferencia.buscar(http,a.run_id),verdade)))
    except FileNotFoundError as erro:
        sys.exit(f'Arquivo ausente: {erro.filename}')
    except (ValueError,conferencia.SemDados) as erro:
        sys.exit(str(erro))
    except httpx.TransportError:
        sys.exit(f'API sem resposta na porta {a.porta}')

if __name__=='__main__':
    main()
