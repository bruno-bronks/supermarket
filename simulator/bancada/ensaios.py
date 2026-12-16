"""Tabela fixa do piloto, RF10 simulado e todos os cenários com as sementes de avaliação."""
from shadow import Sample,assess
from . import VERSAO,etapas,fisica
from .avaliador import julgar,proporcao,resumir
from .previsor import prever
from .sensores import CENARIOS,FALHAS,anotar,observar

BASE=dict(zona='A',pessoas=1,sku_visual='cafe',acao='pegar',confianca=.99,delta_g=-1000,desvio_ms=150,estavel=True,oclusao=False)
# docs/piloto.md: variação, mudanças, status, unidades e motivo que precisa aparecer.
PILOTO=(('A, −1000 g',{},'hipotese',2,None),
    ('M, −1000 g',dict(zona='M'),'revisao',None,'peso ambíguo'),
    ('B, −1000 g, câmera aponta café',dict(zona='B'),'revisao',None,'produto incompatível'),
    ('A, duas pessoas',dict(pessoas=2),'revisao',None,'atribuição incerta'),
    ('A, +500 g e ação devolver',dict(delta_g=500,acao='devolver'),'hipotese',1,None),
    ('Padaria',dict(zona='padaria'),'revisao',None,'peso variável fora do escopo'))

def piloto():
    texto=lambda s,n,m:f'hipótese, {n} un.' if s=='hipotese' else f'revisão, {m}'
    saida=[]
    for nome,muda,status,n,motivo in PILOTO:
        r=assess(Sample(**BASE|muda))
        igual=r['status']==status and r['unidades']==n and (motivo is None or motivo in r['motivos'])
        saida.append(dict(nome=nome,esperado=texto(status,n,motivo),obtido=texto(r['status'],r['unidades'],' e '.join(r['motivos'])),igual=igual))
    return saida

def rf10(semente,n):
    com_falha={k:FALHAS[k] for k in ('contagem','confusao')}
    saida=[]
    for nome,caso in fisica.RF10.items():
        verdade=fisica.ensaio_rf10(semente,caso,n)
        for camera,falhas in (('correta',{}),('com falha',com_falha)):
            r=resumir([julgar(anotar(semente,verdade),prever(observar(semente,verdade,falhas)))])
            saida.append(dict(nome=nome,camera=camera,interacoes=r['interacoes'],resultados=r['resultados'],
                              erros_por_campo=r['erros_por_campo'],erradas=proporcao(r['resultados']['errada'],r['interacoes'])))
    return saida

def rodar(sementes,visitas,repeticoes,pasta,avisar=lambda t:None):
    if any(s not in etapas.AVALIACAO for s in sementes):
        raise ValueError('Ensaios usam só a faixa de sementes de avaliação')
    d=dict(versao=VERSAO,sementes=list(sementes),visitas=visitas,repeticoes_rf10=repeticoes,
           piloto=piloto(),rf10=rf10(sementes[0],repeticoes),cenarios={})
    for nome,c in CENARIOS.items():
        julgados=[]
        for s in sementes:
            p=pasta/f'{nome}-{s}'
            etapas.etapa_gerar(p,nome,s,visitas,sobrescrever=True)
            etapas.etapa_prever(p)
            julgados.append(etapas.etapa_avaliar(p)[0])
        d['cenarios'][nome]=c|resumir(julgados)
        avisar(f'{nome}: pronto')
    return d
