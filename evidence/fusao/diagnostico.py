"""Protótipo das correções candidatas da fusão. Não altera nada do projeto. Só sementes de AJUSTE.
Uso, na raiz: python evidence/fusao/diagnostico.py"""
import os,sys
from collections import Counter,defaultdict,deque
from statistics import median
sys.path.insert(0,os.getcwd())
from shadow import LAYOUT,WEIGHT
from simulator.bancada import fisica
from simulator.bancada.avaliador import julgar,resumir
from simulator.bancada.etapas import AJUSTE
from simulator.bancada.previsor import prever
from simulator.bancada.sensores import FALHAS,SITUACOES,CENARIOS,anotar,observar,rastros
from simulator.motor import gerador

SEMENTES=(101,102,103,104,105); VISITAS=1000
assert all(s in AJUSTE for s in SEMENTES)
CASOS={k:CENARIOS[k] for k in ('ideal','deriva','identidade','duas_pessoas','combinado')}
CASOS['prateleira+confusao']=dict(situacoes=SITUACOES['prateleira_errada'],falhas={'confusao':FALHAS['confusao']})

def revisar(p,motivo):
    return p.model_copy(update=dict(status='revisao',motivos=p.motivos+[motivo],sku=None,acao=None,unidades=None))

def ganho(obs):
    """G: corrige o ganho da balança pela mediana das 15 leituras anteriores da zona (usa só leituras passadas)."""
    hist=defaultdict(lambda:deque(maxlen=15)); saida=[]
    for o in obs:
        h=hist[o.zona]
        if o.delta_g:
            k=median(h) if len(h)>=5 else 1
            d=o.delta_g/k
            n=round(abs(d)/500)
            if n and o.estavel and abs(abs(d)-500*n)<60:
                h.append(abs(o.delta_g)/(500*n))
            o=o.model_copy(update=dict(delta_g=round(d)))
        saida.append(o)
    return saida

def estrangeiro(ps,obs):
    """P: devolução cujo peso também serve a um produto de outra zona vai para revisão."""
    todos=set(WEIGHT); d={o.id:o for o in obs}; saida=[]
    for p in ps:
        if p.status=='hipotese' and p.acao=='devolver' and any(
                abs(abs(d[p.id].delta_g)-WEIGHT[s]*n)<=15 for s in todos-set(LAYOUT[p.zona]) for n in range(1,7)):
            p=revisar(p,'peso de outro produto')
        saida.append(p)
    return saida

def historico(ps):
    """H: o rastro devolve mais do que pegou, sem revisão anterior que explique."""
    tem,duvida,saida=Counter(),set(),[]
    for p in ps:
        if p.status=='revisao':
            duvida.add(p.rastro)
        elif p.acao=='pegar':
            tem[p.rastro,p.sku]+=p.unidades
        elif tem[p.rastro,p.sku]<p.unidades and p.rastro not in duvida:
            p=revisar(p,'devolução sem retirada')
        else:
            tem[p.rastro,p.sku]-=p.unidades
        saida.append(p)
    return saida

def coerente(ps,obs):
    """Q: H, e P só quando o histórico não resolve: o rastro tem (ou pode ter, após uma revisão) o outro produto."""
    d={o.id:o for o in obs}; tem,duvida,saida=Counter(),set(),[]
    for p in ps:
        if p.status=='revisao':
            duvida.add(p.rastro)
        elif p.acao=='pegar':
            tem[p.rastro,p.sku]+=p.unidades
        else:
            g=abs(d[p.id].delta_g)
            outros=[s for s in set(WEIGHT)-set(LAYOUT[p.zona]) if any(abs(g-WEIGHT[s]*n)<=15 for n in range(1,7))]
            if outros and (p.rastro in duvida or any(tem[p.rastro,s]>0 for s in outros)):
                p=revisar(p,'peso de outro produto'); duvida.add(p.rastro)
            elif tem[p.rastro,p.sku]<p.unidades and p.rastro not in duvida:
                p=revisar(p,'devolução sem retirada'); duvida.add(p.rastro)
            else:
                tem[p.rastro,p.sku]-=p.unidades
        saida.append(p)
    return saida

def saida_conferida(semente,v,falhas,ps,falha_leitura=0):
    """S: na saída, a visita se identifica de novo. Se o rastro não é o da entrada, tudo que foi atribuído aos dois rastros vai para revisão."""
    ini=rastros(semente,[x['visita'] for x in v['entradas']]); atual=dict(ini)
    fim={}
    for x in v['interacoes']: fim[x['visita']]=x['t_ms']+5000
    trocas=[(x['t_ms'],x['visitas']) for c,x in enumerate(v['cruzamentos'])
            if 'identidade' in falhas and gerador(semente,f'identidade:{c}').random()<falhas['identidade']['troca_ao_cruzar']]
    suspeitos=set()
    for t,vis in sorted([(t,vis) for vis,t in fim.items()]):
        while trocas and trocas[0][0]<=t:
            a,b=trocas.pop(0)[1]; atual[a],atual[b]=atual[b],atual[a]
        if atual[vis]!=ini[vis] and gerador(semente,f'saida:{vis}').random()>=falha_leitura:
            suspeitos|={atual[vis],ini[vis]}
    return [revisar(p,'rastro trocado') if p.status=='hipotese' and p.rastro in suspeitos else p for p in ps]

def cruzou(semente,v,ps):
    """X: alternativa sem leitor de saída. Todo rastro que passou perto de outro fica em dúvida até o fim."""
    ini=rastros(semente,[x['visita'] for x in v['entradas']]); quando={}
    for x in v['cruzamentos']:
        for a in x['visitas']: quando.setdefault(ini[a],x['t_ms'])
    return [revisar(p,'passou perto de outro') if p.status=='hipotese' and quando.get(p.rastro,1e18)<=p.t_ms else p for p in ps]

def rodar(c,regras):
    js=[]
    for s in SEMENTES:
        v=fisica.gerar(s,VISITAS,c['situacoes']); obs=observar(s,v,c['falhas'])
        if 'G' in regras: obs=ganho(obs)
        ps=prever(obs)
        if 'P' in regras: ps=estrangeiro(ps,obs)
        if 'H' in regras: ps=historico(ps)
        if 'Q' in regras: ps=coerente(ps,obs)
        if 'X' in regras: ps=cruzou(s,v,ps)
        if 'S' in regras: ps=saida_conferida(s,v,c['falhas'],ps)
        if 's' in regras: ps=saida_conferida(s,v,c['falhas'],ps,.1)
        js.append(julgar(anotar(s,v),ps))
    return resumir(js)

print(f'Sementes de ajuste {SEMENTES}, {VISITAS} visitas cada. Erros fictícios. G ganho, P peso de outro produto, H histórico, Q histórico mais peso, X cruzou, S saída conferida, s saída com 10% de falha de leitura.')
for nome,c in CASOS.items():
    print(f'\n{nome}')
    for regras in ('','G','P','H','Q','X','S','s','QS','GQ','GQS'):
        r=rodar(c,regras); i=r['indicadores']
        e,t=i['erro_silencioso_por_mil'],i['taxa_revisao']
        print(f"  {regras or 'atual':6} erros/mil {e['valor']:6.1f} ({e['ic95'][0]} a {e['ic95'][1]})  revisão {t['valor']:6.1%}  campos {r['erros_por_campo']}")
