"""Regra nova da fusão (D29 a D35). Chama shadow.assess, sem mudá-la, e só troca hipótese por revisão ou corrige o peso lido.

Só conhece observações e saídas. Nada aqui reatribui uma compra ou escreve em carrinho."""
from collections import Counter,defaultdict,deque
from math import gcd
from statistics import median
from shadow import LAYOUT,WEIGHT
from .modelos import Observacao,Previsao,Saida
from .previsor import prever as regra_atual

VERSAO='1.0.0'
CORRECOES=('ganho','historico','saida')
LEITURAS,MINIMO=15,5       # leituras anteriores da zona usadas no ganho, e o mínimo para corrigir
BASE_G=gcd(*WEIGHT.values())
FOLGA_G=60                 # acima disso a leitura não ensina o ganho
TOLERANCIA_G=15            # a mesma de shadow.assess

def revisar(p,motivo,quando=0):
    return p.model_copy(update=dict(status='revisao',motivos=p.motivos+[motivo],sku=None,acao=None,unidades=None,
                                    previsto_ms=max(p.previsto_ms,quando)))

def corrigir_ganho(obs:list[Observacao]):
    """G: divide o peso pela mediana do ganho nas leituras anteriores da mesma zona."""
    anteriores=defaultdict(lambda:deque(maxlen=LEITURAS)); saida=[]
    for o in obs:
        if o.delta_g:
            h=anteriores[o.zona]
            g=o.delta_g/(median(h) if len(h)>=MINIMO else 1)
            n=round(abs(g)/BASE_G)
            if n and o.estavel and abs(abs(g)-BASE_G*n)<FOLGA_G:
                h.append(abs(o.delta_g)/(BASE_G*n))
            o=o.model_copy(update=dict(delta_g=round(g)))
        saida.append(o)
    return saida

def conferir_historico(ps:list[Previsao],obs:list[Observacao]):
    """Q: a devolução precisa combinar com o que o rastro pegou. Uma revisão anterior deixa o histórico em dúvida."""
    peso={o.id:o.delta_g for o in obs}; tem,duvida,saida=Counter(),set(),[]
    for p in ps:
        if p.status=='revisao':
            duvida.add(p.rastro)
        elif p.acao=='pegar':
            tem[p.rastro,p.sku]+=p.unidades
        else:
            outros=[s for s in WEIGHT if s not in LAYOUT[p.zona]
                    and any(abs(abs(peso[p.id])-WEIGHT[s]*n)<=TOLERANCIA_G for n in range(1,7))]
            if outros and (p.rastro in duvida or any(tem[p.rastro,s]>0 for s in outros)):
                p=revisar(p,'peso de outro produto'); duvida.add(p.rastro)
            elif tem[p.rastro,p.sku]<p.unidades and p.rastro not in duvida:
                p=revisar(p,'devolução sem retirada'); duvida.add(p.rastro)
            else:
                tem[p.rastro,p.sku]-=p.unidades
        saida.append(p)
    return saida

def conferir_saida(ps:list[Previsao],saidas:list[Saida]):
    """S: a hipótese só fica definitiva na saída, se o rastro ainda for o da entrada e ninguém mais sair com ele."""
    por_rastro={s.rastro_entrada:s for s in saidas}
    if len(por_rastro)!=len(saidas):
        raise ValueError('Rastro de entrada repetido nas saídas')
    trocado={}
    for s in sorted(saidas,key=lambda s:s.t_ms):
        if s.rastro_saida not in (None,s.rastro_entrada):
            for r in (s.rastro_entrada,s.rastro_saida):
                trocado.setdefault(r,s.t_ms)
    saida=[]
    for p in ps:
        if p.status=='hipotese':
            s=por_rastro.get(p.rastro)
            if p.rastro in trocado:
                p=revisar(p,'rastro trocado',trocado[p.rastro])
            elif s is None or s.rastro_saida is None:   # sem registro de saída também não há conferência
                p=revisar(p,'saída não lida',s.t_ms if s else 0)
            else:
                p=p.model_copy(update=dict(previsto_ms=max(p.previsto_ms,s.t_ms)))
        saida.append(p)
    return saida

def prever(observacoes:list[Observacao],saidas:list[Saida]|None,correcoes=CORRECOES):
    if desconhecidas:=set(correcoes)-set(CORRECOES):
        raise ValueError(f"Correção desconhecida: {', '.join(sorted(desconhecidas))}")
    if 'saida' in correcoes and saidas is None:
        raise ValueError('A conferência na saída precisa das saídas')
    if 'ganho' in correcoes and 'saida' not in correcoes:
        raise ValueError('A correção do ganho da balança exige a conferência na saída: sozinha, ela aumenta os erros')
    obs=sorted(observacoes,key=lambda o:o.t_ms)
    if 'ganho' in correcoes:
        obs=corrigir_ganho(obs)
    ps=regra_atual(obs)
    if 'historico' in correcoes:
        ps=conferir_historico(ps,obs)
    if 'saida' in correcoes:
        ps=conferir_saida(ps,saidas)
    return ps
