"""python -m simulator.bancada ensaios"""
import argparse,json,sys
from datetime import date,timedelta
from pathlib import Path
import httpx
from . import anotar,campanha,conciliacao,conferencia,ensaios,equipamentos,etapas,fusao,relatorio
from .sensores import CENARIOS

def pasta(nome):
    """Um nome simples fica em simulator/saida/; um caminho é usado como está."""
    p=Path(nome)
    return p if p.is_absolute() or len(p.parts)>1 else etapas.SAIDA/p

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
            d=etapas.etapa_capturar(a.pasta,a.semente,a.visitas,a.falha,a.anotadores)
            print(f"{d['observacoes']} observações em {a.pasta}, de equipamento simulado")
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
