"""Compara os dois anotadores antes de qualquer acerto ser calculado (D42). Não conhece observações nem previsões.

O que os dois viram igual vira anotação. O resto espera a decisão de uma terceira pessoa."""
import hashlib,json
from bisect import bisect_right
from statistics import median
from typing import Annotated,Literal
from pydantic import Field
from domain import Action,Name
from .avaliador import parear,proporcao
from .modelos import Anular,Entrada,Fechado,Interacao,Marco,Produto,Visto

PAR_MS=2000              # diferença máxima entre os dois anotadores
MARCO_MS=500             # sobra máxima de um marco depois de acertado o relógio
MARCOS_MINIMOS=3
FOLGA_ENTRADA_MS=2000
CAMPOS=('cartao','sku','acao','unidades')
# "Outra pessoa" (D68) não bloqueia a conciliação: vale se os dois concordam e fica desconhecida se divergem.
def _outra(x,y=None):
    a=x and x.outra_pessoa
    return a if y is None or a==y.outra_pessoa else None

class Decisao(Fechado):
    """1 e 2: vale o que o anotador escreveu. nenhuma: não aconteceu. outra: vale o que vai nos campos."""
    id:Name
    escolha:Literal['1','2','nenhuma','outra']
    cartao:Name|None=None
    sku:Produto|None=None
    acao:Action|None=None
    unidades:Annotated[int,Field(ge=1,le=20)]|None=None

def validos(registros):
    """Aplica as anulações. O arquivo do anotador continua com tudo."""
    anulados={r.alvo for r in registros if isinstance(r,Anular)}
    vivos=[r for r in registros if not isinstance(r,Anular) and r.id not in anulados]
    if len({r.id for r in vivos})!=len(vivos):
        raise ValueError('Registro com id repetido')
    return [r for r in vivos if isinstance(r,Visto)],sorted(r.t_ms for r in vivos if isinstance(r,Marco))

def acertar(marcos,meus):
    """Quanto somar ao relógio do anotador. Os marcos têm intervalos irregulares, então só um encaixe serve."""
    d=sorted(m-x for m in marcos for x in meus)
    if not d:
        raise ValueError('sem marcos para acertar os relógios')
    # Diferença que mais se repete: cada marco em comum contribui com a mesma.
    grupos=[d[i:bisect_right(d,x+2*MARCO_MS)] for i,x in enumerate(d)]
    melhor=max(grupos,key=len); centro=round(median(melhor))
    rival=max((len(g) for g in grupos if abs(median(g)-centro)>2*MARCO_MS),default=0)
    sobra=max(abs(x-centro) for x in melhor)
    if len(melhor)<MARCOS_MINIMOS or rival>=len(melhor) or sobra>MARCO_MS:
        raise ValueError(f'{len(melhor)} marcos em comum, sem encaixe único. São necessários pelo menos {MARCOS_MINIMOS}')
    return centro,len(melhor),sobra

def _iguais(a,b):
    return all(getattr(a,c)==getattr(b,c) for c in CAMPOS)

def comparar(a,b):
    """Pares dos dois anotadores: primeiro os de mesmo conteúdo, depois os mais próximos. Devolve pares e sobras."""
    pares=[]
    # Sem a primeira passada, duas retiradas seguidas na mesma zona poderiam ser trocadas entre si.
    for chave in sorted({(x.zona,*(getattr(x,c) for c in CAMPOS)) for x in a}):
        mesma=lambda xs:[x for x in xs if (x.zona,*(getattr(x,c) for c in CAMPOS))==chave]
        xs,ys=mesma(a),mesma(b)
        pares+=[(xs[i],ys[j]) for i,j in parear(xs,ys,PAR_MS)[0].items()]
    def faltam():
        u,v={x.id for x,_ in pares},{y.id for _,y in pares}
        return [x for x in a if x.id not in u],[y for y in b if y.id not in v]
    xs,ys=faltam()
    pares+=[(xs[i],ys[j]) for i,j in parear(xs,ys,PAR_MS)[0].items()]
    return (pares,*faltam())

def conciliar(registros,marcos,entradas,decisoes):
    """registros: listas dos anotadores 1 e 2. Devolve (resumo, anotação ou None se ainda houver divergência)."""
    vistos,relogios=[],[]
    for n,r in enumerate(registros,1):
        v,m=validos(r)
        try:
            d,comuns,sobra=acertar(marcos,m)
        except ValueError as e:
            raise ValueError(f'Anotador {n}: {e}') from None
        relogios.append(dict(marcos=comuns,maior_sobra_ms=sobra))
        vistos.append([x.model_copy(update=dict(t_ms=max(0,x.t_ms+d))) for x in v])
    pares,so1,so2=comparar(*vistos)
    iguais=[(x,y) for x,y in pares if _iguais(x,y)]
    casos=[(x,y) for x,y in pares if not _iguais(x,y)]+[(x,None) for x in so1]+[(None,y) for y in so2]
    total=len(pares)+len(so1)+len(so2)
    ultima={d.id:d for d in decisoes}
    meio=lambda x,y:(x.t_ms+y.t_ms)//2
    aceitas=[(meio(x,y),x.zona,{c:getattr(x,c) for c in CAMPOS}|dict(outra_pessoa=_outra(x,y))) for x,y in iguais]
    divergencias=[]
    conteudo=lambda x:x and {c:getattr(x,c) for c in CAMPOS}
    for x,y in sorted(casos,key=lambda p:((p[0] or p[1]).t_ms,(p[0] or p[1]).zona)):
        zona=(x or y).zona; t=meio(x,y) if x and y else (x or y).t_ms
        # O código muda se o conteúdo mudar: uma decisão antiga não serve para outra divergência.
        id=hashlib.sha256(json.dumps([zona,*(z and [z.id,z.t_ms,conteudo(z)] for z in (x,y))]).encode()).hexdigest()[:8]
        d=ultima.pop(id,None); vale=None
        if d and d.escolha in '12':
            vale=conteudo((x,y)[int(d.escolha)-1])
            if vale is None:
                raise ValueError(f'{id}: o anotador {d.escolha} não registrou nada')
            vale|=dict(outra_pessoa=_outra((x,y)[int(d.escolha)-1]))
        elif d and d.escolha=='outra':
            vale=conteudo(d)
            if None in vale.values():
                raise ValueError(f'{id}: informe cartão, sku, ação e unidades')
        if vale:
            aceitas.append((t,zona,vale))
        divergencias.append(dict(id=id,t_ms=t,zona=zona,anotador_1=conteudo(x),anotador_2=conteudo(y),
                                 campos=[c for c in CAMPOS if x and y and getattr(x,c)!=getattr(y,c)],decisao=d and d.escolha))
    pendentes=sum(d['decisao'] is None for d in divergencias)
    anotacao,sem_entrada=[],{}
    por_cartao=sorted(entradas,key=lambda e:e.t_ms)
    for t,zona,c in sorted(aceitas,key=lambda x:(x[0],x[1],str(x[2]))):
        e=next((e for e in reversed(por_cartao) if e.visita.rsplit('-',1)[0]==c['cartao'] and e.t_ms<=t+FOLGA_ENTRADA_MS),None)
        if e is None:   # a entrada não foi lida: a visita existe, mas nenhum rastro é dela
            k=c['cartao']
            e=sem_entrada.setdefault(k,Entrada(tipo='entrada',visita=f'{k}-0',rastro=f'sem-leitura-{k}',t_ms=0))
        anotacao.append(Interacao(tipo='interacao',visita=e.visita,t_ms=t,zona=zona,**{k:v for k,v in c.items() if k!='cartao'}))
    divergem=sum(x.outra_pessoa is not None and y.outra_pessoa is not None and x.outra_pessoa!=y.outra_pessoa for x,y in iguais)
    resumo=dict(relogios=relogios,vistas=[len(v) for v in vistos],iguais=len(iguais),divergentes=len(divergencias),pendentes=pendentes,
                concordancia=proporcao(len(iguais),total),outra_pessoa_divergente=divergem,sem_entrada=sorted(sem_entrada),decisoes_sem_uso=sorted(ultima),divergencias=divergencias)
    return resumo,None if pendentes else [*entradas,*sem_entrada.values(),*anotacao]
