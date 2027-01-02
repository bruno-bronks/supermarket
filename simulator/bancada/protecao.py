"""O que cada revisão evita (D144 a D146). Só para o relatório: usa a anotação, e a previsão nunca importa este módulo.

Para cada revisão, monta o palpite que uma regra sem ela tomaria e o julga como hipótese. O palpite não volta para a
previsão, para as conferências nem para o carrinho."""
from collections import Counter,defaultdict
from .avaliador import CAMPOS,TOLERANCIA_MS,parear
from .campanha import NOMINAL,UNIDADES
from .modelos import Entrada,Interacao

CLASSES=('evitou erro','custou','sem palpite')
SEM_INTERACAO='sem interação'   # campo do palpite que viraria hipótese falsa

def cabe(c,sku,g):
    return any(abs(abs(g)-c.pesos[sku]*n)<=c.tolerancia_g for n in UNIDADES)

def palpitar(o,c=NOMINAL):
    """D145. o: a observação com o peso que a regra viu. Sem rastro, sem peso ou sem produto, não há palpite."""
    if o.rastro is None or not o.delta_g:
        return None
    sku=o.sku_visual
    if sku is None:
        cabem=[s for s in c.zonas[o.zona] if cabe(c,s,o.delta_g)]
        if len(cabem)!=1:
            return None
        sku=cabem[0]
    unidades=min(UNIDADES,key=lambda n:abs(abs(o.delta_g)-c.pesos[sku]*n))
    return dict(rastro=o.rastro,sku=sku,acao='pegar' if o.delta_g<0 else 'devolver',unidades=unidades)

def medir(anotacao,observacoes,previsoes,c=NOMINAL,tolerancia=TOLERANCIA_MS):
    """Um caso por revisão: motivos, classe e campos que o palpite erraria.

    observacoes: as que a regra viu, já com o peso corrigido pelo ganho quando a regra o corrige."""
    obs={o.id:o for o in observacoes}
    interacoes=[x for x in anotacao if isinstance(x,Interacao)]
    visita_de={x.rastro:x.visita for x in anotacao if isinstance(x,Entrada)}
    _,de_j=parear(interacoes,previsoes,tolerancia)
    casos=[]
    for j,p in enumerate(previsoes):
        if p.status!='revisao':
            continue
        x=interacoes[de_j[j]] if j in de_j else None
        g=palpitar(obs[p.id],c)
        if g is None:
            classe,campos='sem palpite',[]
        elif x is None:
            classe,campos='evitou erro',[SEM_INTERACAO]
        else:
            iguais=(visita_de.get(g['rastro'])==x.visita,g['sku']==x.sku,g['acao']==x.acao,g['unidades']==x.unidades)
            campos=[k for k,ok in zip(CAMPOS,iguais) if not ok]
            classe='evitou erro' if campos else 'custou'
        casos.append(dict(motivos=list(p.motivos),classe=classe,campos=campos,interacao=x is not None))
    return casos

def contar(casos):
    return {k:sum(c['classe']==k for c in casos) for k in CLASSES}

def resumir(medidas):
    """Junta uma ou mais medições. Combinação: os motivos exatos da revisão; motivo: cada um, sozinho ou com outros."""
    casos=[c for m in medidas for c in m]
    comb,motivo=defaultdict(list),defaultdict(list)
    for c in casos:
        comb[' + '.join(c['motivos'])].append(c)
        for m in c['motivos']:
            motivo[m].append(c)
    campos=lambda cs:dict(Counter(k for c in cs for k in c['campos']))
    ordem=lambda d:sorted(d.items(),key=lambda t:(-len(t[1]),t[0]))
    return dict(revisoes=len(casos),classes=contar(casos),sem_interacao=sum(not c['interacao'] for c in casos),campos=campos(casos),
                por_combinacao={k:dict(revisoes=len(v),**contar(v),campos=campos(v)) for k,v in ordem(comb)},
                por_motivo={k:dict(revisoes=len(v),**contar(v),campos=campos(v)) for k,v in ordem(motivo)})
