"""Tabela fixa do piloto, RF10 simulado e todos os cenários com as sementes de avaliação. Compara também as duas regras."""
from shadow import Sample,assess
from . import VERSAO,etapas,fisica,fusao
from .avaliador import julgar,proporcao,resumir
from .campanha import NOMINAL
from .previsor import prever
from .sensores import CENARIOS,FALHAS,anotar,observar,referir,sair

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

# Sementes da comparação entre as regras (D35, D67). As de avaliação rodam uma vez por versão da regra.
# 1101 a 1105 avaliaram a regra 1.0.0, e 1201 a 1205, a 1.1.0.
COMPARACAO=dict(ajuste=range(101,106),avaliacao=range(1301,1306))
COMPARADAS=(fusao.ANTERIOR[0],'nova')   # regra nova anterior × regra nova
# Regras 1.3.0 a 1.5.0 (contratos 20, 22 e 23): aqui, gesto sem pulseira sempre vem com oclusão, e a regra precisa sair igual à anterior.
# O ganho delas é medido na bancada com câmera virtual, em evidence/s7/regra-1.3.0/, regra-1.4.0/ e regra-1.5.0/.
EXIGEM_GANHO=()
EXIGEM_IGUAL=tuple(CENARIOS)
SO_RELATADOS=()
# Tabela de sensibilidade (D65): q e f fictícios, só nos cenários em que a janela pesa.
SENSIBILIDADE=dict(q=(0,.3,.5,1),f=(0,.05,.15,.45),   # .45: janela de 3 s com fila na gôndola, no simulador de equipamentos
                   cenarios=('ideal','duas_pessoas','combinado'))

def criterio(nome,atual,nova):
    a,n=(x['indicadores']['erro_silencioso_por_mil'] for x in (atual,nova))   # atual: a regra com que a nova é comparada
    if nome in SO_RELATADOS:
        return dict(exigido='só relatado',cumprido=None)
    if nome in EXIGEM_IGUAL:
        return dict(exigido='igual à anterior',cumprido=atual==nova)
    if nome in EXIGEM_GANHO:
        return dict(exigido='menor, sem sobreposição dos intervalos',cumprido=n['ic95'][1]<a['ic95'][0])
    return dict(exigido='não maior',cumprido=n['numerador']<=a['numerador'])

def comparar(faixa,visitas,pasta,avisar=lambda t:None):
    sementes=COMPARACAO[faixa]
    d=dict(faixa=faixa,versao_regra=fusao.VERSAO,versao_anterior=COMPARADAS[0],sementes=list(sementes),visitas=visitas,cenarios={})
    for nome,c in CENARIOS.items():
        julgados={r:[] for r in COMPARADAS}
        for s in sementes:
            p=pasta/f'{nome}-{s}'
            etapas.etapa_gerar(p,nome,s,visitas,sobrescrever=True)
            for r in COMPARADAS:
                etapas.etapa_prever(p,r)
                julgados[r].append(etapas.etapa_avaliar(p)[0])
        x={r:resumir(j) for r,j in julgados.items()}
        d['cenarios'][nome]=dict(anterior=x[COMPARADAS[0]],nova=x['nova'],criterio=criterio(nome,x[COMPARADAS[0]],x['nova']))
        avisar(f'{nome}: regras comparadas')
    d['sensibilidade']=sensibilidade(sementes,visitas,avisar)
    return d

def sensibilidade(sementes,visitas,avisar=lambda t:None):
    """Regra nova com cada par de q e f. Só relatada: mostra de quanto o resultado depende desses valores inventados."""
    linhas=[]
    for nome in SENSIBILIDADE['cenarios']:
        c=CENARIOS[nome]
        base=[(s,fisica.gerar(s,visitas,c['situacoes'])) for s in sementes]
        for q in SENSIBILIDADE['q']:
            for f in SENSIBILIDADE['f']:
                j=[julgar(anotar(s,v),fusao.prever(observar(s,v,c['falhas'],janela=dict(q=q,f=f)),sair(s,v,c['falhas']),
                                                    referencias=referir(s,v,c['falhas'],NOMINAL))) for s,v in base]
                i=resumir(j)['indicadores']
                linhas.append(dict(cenario=nome,q=q,f=f,erro_silencioso_por_mil=i['erro_silencioso_por_mil'],taxa_revisao=i['taxa_revisao']))
        avisar(f'{nome}: sensibilidade pronta')
    return linhas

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
