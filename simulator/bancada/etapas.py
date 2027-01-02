"""Gerar, prever e avaliar em arquivos separados. prever não abre a anotação: só observacoes.jsonl e,
na regra nova, saidas.jsonl, referencias.jsonl e campanha.json."""
import json
from pathlib import Path
from pydantic import ValidationError
from domain import Name
from shadow import Zone
from . import VERSAO,captura,conciliacao,equipamentos,fisica,fusao,protecao
from .avaliador import julgar,medir_janela,resumir
from .campanha import CAMPANHAS,NOMINAL,Campanha,Equipamento
from .modelos import Anotacao,Entrada,Fechado,Observacao,Previsao,Produto,Referencia,Registro,Saida
from .previsor import prever
from .relatorio import uma_avaliacao
from .sensores import CENARIOS,anotar,observar,referir,sair

RAIZ=Path(__file__).resolve().parents[2]
SAIDA=RAIZ/'simulator'/'saida'
# Faixas fixas e separadas (D18). Ajustes futuros da regra só podem olhar a primeira.
AJUSTE,AVALIACAO=range(1,1000),range(1001,2000)
REGRAS=('atual',*fusao.ANTERIORES,'nova')   # as do meio são regras novas anteriores, mantidas para comparação

def faixa(semente):
    return 'ajuste' if semente in AJUSTE else 'avaliação' if semente in AVALIACAO else 'fora das faixas'

def gravar(arquivo,linhas):
    arquivo.write_text(''.join(json.dumps(x.model_dump(),ensure_ascii=False)+'\n' for x in linhas),encoding='utf8',newline='\n')

def ler(arquivo,modelo):
    saida=[]
    for n,linha in enumerate(arquivo.read_text(encoding='utf8').splitlines(),1):
        if linha.strip():
            try:
                saida.append(modelo.model_validate_json(linha))
            except ValidationError as e:
                raise ValueError(f"{arquivo.name}, linha {n}: {e.errors()[0]['msg']}") from None
    return saida

def gravar_json(arquivo,dados):
    arquivo.write_text(json.dumps(dados,ensure_ascii=False,indent=1)+'\n',encoding='utf8',newline='\n')

def gravar_campanha(arquivo,c):
    d=c.model_dump(mode='json')
    if d['freio_camera'] is None:   # ausente, o arquivo fica como era antes da regra 1.3.0
        del d['freio_camera']
    gravar_json(arquivo,d)

def ler_campanha(pasta):
    """A campanha da pasta, ou os pesos fictícios de shadow.py se ela não existir."""
    arquivo=pasta/'campanha.json'
    if not arquivo.exists():
        return NOMINAL
    try:
        return Campanha.model_validate_json(arquivo.read_text(encoding='utf8'))
    except ValidationError as e:
        raise ValueError(f"campanha.json: {e.errors()[0]['msg']}") from None

class Detalhes(Fechado):
    """O que a pesagem das embalagens não informa. Ausente, vale o padrão da campanha."""
    zonas:dict[Zone,list[Produto]]={}
    peso_padrao_g:int=0
    validade_referencia_ms:int=0
    tolerancia_pareamento_ms:int=0
    equipamentos:list[Equipamento]=[]
    marcadores:dict[Name,Produto]={}

def ler_detalhes(arquivo):
    """Só o que o arquivo informou; os limites são conferidos pela campanha."""
    d=Detalhes.model_validate_json(arquivo.read_text(encoding='utf8'))
    return {k:getattr(d,k) for k in d.model_fields_set}

def etapa_gerar(pasta,cenario,semente,visitas,sobrescrever=False):
    if not sobrescrever and any((pasta/n).exists() for n in ('observacoes.jsonl','saidas.jsonl','anotacao.jsonl')):
        raise ValueError(f'{pasta} já tem uma bancada. Escolha outra pasta')
    pasta.mkdir(parents=True,exist_ok=True)
    c=CENARIOS[cenario]
    verdade=fisica.gerar(semente,visitas,c['situacoes'])
    k=CAMPANHAS[c.get('campanha','nominal')]
    gravar(pasta/'observacoes.jsonl',observar(semente,verdade,c['falhas'],k if 'campanha' in c else None))
    gravar(pasta/'referencias.jsonl',referir(semente,verdade,c['falhas'],k))
    gravar_campanha(pasta/'campanha.json',k)
    gravar(pasta/'saidas.jsonl',sair(semente,verdade,c['falhas']))
    gravar(pasta/'anotacao.jsonl',anotar(semente,verdade))
    gravar_json(pasta/'cenario.json',dict(versao=VERSAO,cenario=cenario,semente=semente,faixa=faixa(semente),visitas=visitas,**c))

def etapa_prever(pasta,regra='atual'):
    # Só confere se os arquivos existem: quem concilia não pode conhecer as previsões.
    if any(pasta.glob('anotador-*.jsonl')) and not (pasta/'anotacao.jsonl').exists():
        raise ValueError('Concilie os anotadores antes de prever')
    obs=ler(pasta/'observacoes.jsonl',Observacao)
    extra={}
    if regra!='atual':
        if not (pasta/'saidas.jsonl').exists():
            raise ValueError('A regra nova exige saidas.jsonl: sem a conferência na saída, corrigir a balança aumenta os erros')
        arquivo=pasta/'referencias.jsonl'
        previsoes=fusao.prever(obs,ler(pasta/'saidas.jsonl',Saida),fusao.CORRECOES if regra=='nova' else fusao.ANTERIORES[regra],
                               campanha=ler_campanha(pasta),referencias=ler(arquivo,Referencia) if arquivo.exists() else ())
        if regra=='nova':
            extra['sem_janela']=fusao.sem_janela(obs)   # D66: a falta da contagem fica visível
            extra['camera']=fusao.medir_camera(obs,previsoes)   # D91
    else:
        previsoes=prever(obs)
    gravar(pasta/'previsoes.jsonl',previsoes)
    gravar_json(pasta/'regra.json',dict(regra=regra,versao=fusao.VERSAO if regra=='nova' else None,**extra))

def vistas(pasta,regra,k):
    """As observações como a regra as viu: com o peso corrigido quando ela corrige o ganho."""
    obs=sorted(ler(pasta/'observacoes.jsonl',Observacao),key=lambda o:o.t_ms)
    correcoes=fusao.CORRECOES if regra=='nova' else fusao.ANTERIORES.get(regra,())
    if 'ganho' in correcoes and (pasta/'referencias.jsonl').exists():
        obs=fusao.corrigir_ganho(obs,ler(pasta/'referencias.jsonl',Referencia),k)
    return obs

def etapa_avaliar(pasta):
    k=ler_campanha(pasta)
    anotacao=[x.root for x in ler(pasta/'anotacao.jsonl',Anotacao)]
    previsoes=ler(pasta/'previsoes.jsonl',Previsao)
    j=julgar(anotacao,previsoes,k.tolerancia_pareamento_ms)
    janela=medir_janela(anotacao,ler(pasta/'observacoes.jsonl',Observacao),k.tolerancia_pareamento_ms) if (pasta/'observacoes.jsonl').exists() else None
    opcional=lambda n:json.loads((pasta/n).read_text(encoding='utf8')) if (pasta/n).exists() else None
    regra=opcional('regra.json')
    r=dict(cenario=opcional('cenario.json'),regra=regra,campanha=dict(id=k.id,tolerancia_pareamento_ms=k.tolerancia_pareamento_ms),
           conciliacao=opcional('conciliacao.json'),captura=opcional('captura.json'),janela=janela,**resumir([j]))  # a bancada real não tem cenario.json
    if (pasta/'observacoes.jsonl').exists():   # D148: o que cada revisão evita, só relatado
        r['protecao']=protecao.resumir([protecao.medir(anotacao,vistas(pasta,regra and regra['regra'],k),previsoes,k,k.tolerancia_pareamento_ms)])
    gravar_json(pasta/'relatorio.json',r)
    (pasta/'relatorio.md').write_text(uma_avaliacao(r),encoding='utf8',newline='\n')
    return j,r

def recusar_projeto(pasta):
    """Dados de bancada ficam fora do projeto, que é público (D44). simulator/saida não vai para o Git."""
    p=pasta.resolve()
    if p.is_relative_to(RAIZ) and not p.is_relative_to(SAIDA):
        raise ValueError(f'{pasta} fica na pasta do projeto, que é pública. Escolha outra')

def etapa_capturar(pasta,semente,visitas,falha='nenhuma',anotadores=False,camera=None):
    """Só equipamento simulado. O real passa por conferir_real, que ainda termina em recusa.
    camera: None entrega os quadros direto (padrão); um dict com as opções de camera_virtual.ler passa cada quadro pelo leitor (contrato 19)."""
    recusar_projeto(pasta)
    if pasta.exists() and any(pasta.iterdir()):
        raise ValueError(f'{pasta} não está vazia. Escolha outra pasta')
    eventos,c,verdade=equipamentos.simular(semente,visitas,falha)
    resumo=None
    if camera is not None:
        from . import camera_virtual   # precisa de requirements-bancada.txt
        eventos,resumo=camera_virtual.ler(eventos,semente,**camera)
    r=captura.montar(eventos,c)
    pasta.mkdir(parents=True,exist_ok=True)
    gravar_campanha(pasta/'campanha.json',c)
    gravar(pasta/'bruto.jsonl',eventos)
    for nome in ('observacoes','saidas','entradas','referencias'):
        gravar(pasta/f'{nome}.jsonl',r[nome])
    gravar_json(pasta/'marcos.json',r['marcos'])
    if anotadores:
        for n in (1,2):
            gravar(pasta/f'anotador-{n}.jsonl',equipamentos.anotador(semente,n,verdade,r['marcos']))
    d=dict(versao=VERSAO,equipamento='simulado',anotadores='simulados' if anotadores else None,semente=semente,visitas=visitas,falha=falha,
           observacoes=len(r['observacoes']),avisos=r['avisos'])
    if resumo:
        d['camera']=resumo   # com a câmera direta, captura.json fica como antes (D78)
    gravar_json(pasta/'captura.json',d)
    return d

def conferir_real(pasta,loja):
    """Tudo o que é preciso antes de ligar equipamento. Sempre termina em recusa: não existe programa para um modelo real."""
    from contextlib import closing
    import acesso,aprovacoes,banco
    try:
        if not acesso.piloto():
            raise ValueError('Equipamento real só no modo piloto, com as aprovações de bancada')
        if pasta.resolve().is_relative_to(RAIZ):
            raise ValueError('Dados de equipamento real ficam fora da pasta do projeto')
        with closing(aprovacoes.conectar(loja)) as con:
            s=aprovacoes.situacao(con,loja,'bancada')
    except acesso.ConfiguracaoInvalida as e:
        raise ValueError(str(e)) from None
    except banco.Indisponivel:
        raise ValueError('Banco indisponível') from None
    if not s['liberado']:
        raise ValueError('Bancada bloqueada. '+'; '.join(s['motivos']))
    raise ValueError('Bancada liberada, mas nenhum equipamento real foi escolhido nem tem programa de leitura')

def etapa_conciliar(pasta,decisao=None):
    if (pasta/'previsoes.jsonl').exists():
        raise ValueError('Já existem previsões nesta pasta. A conciliação precisa vir antes, sem conhecê-las')
    arquivo=pasta/'decisoes.jsonl'
    decisoes=ler(arquivo,conciliacao.Decisao) if arquivo.exists() else []
    registros=[[x.root for x in ler(pasta/f'anotador-{n}.jsonl',Registro)] for n in (1,2)]
    marcos=json.loads((pasta/'marcos.json').read_text(encoding='utf8')); entradas=ler(pasta/'entradas.jsonl',Entrada)
    resumo,anotacao=conciliacao.conciliar(registros,marcos,entradas,decisoes+([decisao] if decisao else []))
    if decisao:
        if decisao.id in resumo['decisoes_sem_uso']:
            raise ValueError(f'Não há divergência {decisao.id}')
        with arquivo.open('a',encoding='utf8',newline='\n') as f:
            f.write(json.dumps(decisao.model_dump(),ensure_ascii=False)+'\n')
    gravar_json(pasta/'conciliacao.json',resumo)
    if anotacao is None:
        (pasta/'anotacao.jsonl').unlink(missing_ok=True)   # uma anotação antiga não vale com divergência aberta
    else:
        gravar(pasta/'anotacao.jsonl',anotacao)
    return resumo
