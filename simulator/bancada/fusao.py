"""Regra nova da fusão (D29 a D35, D61 a D66, D86 a D90, D103 a D105, D109 a D111, D130 a D133). Chama shadow.assess e só troca hipótese por revisão ou corrige o peso lido.

Só conhece observações e saídas. Nada aqui reatribui uma compra ou escreve em carrinho."""
from bisect import bisect_left,bisect_right
from collections import Counter,defaultdict
from itertools import accumulate
from .campanha import FREIO_CAMERA,FREIO_CAMERA_1_3_0,FREIO_CAMERA_1_4_0,NOMINAL,UNIDADES,Campanha
from .modelos import Observacao,Previsao,Referencia,Saida
from .previsor import prever as regra_atual

VERSAO='1.6.0'   # 1.0.0 estimava o ganho por múltiplos de 500 g; 1.1.0 usa o peso padrão; 1.2.0 confere a janela de pessoas;
                 # 1.3.0 para de atribuir quando a câmera perde pulseiras; 1.4.0 faz o mesmo com o limite de 2%;
                 # 1.5.0 aplica o freio desde a primeira observação; 1.6.0 não deixa a câmera auxiliar atribuir sozinha
CORRECOES=('ganho','historico','saida','janela','camera','principal')
# Mantidas para comparação (D61, D86, D104, D110, D133). `camera-1.3.0` e `camera-1.4.0` são a conferência da câmera com os valores daquelas versões.
ANTERIORES={'1.1.0':('ganho','historico','saida'),'1.2.0':('ganho','historico','saida','janela'),
            '1.3.0':('ganho','historico','saida','janela','camera-1.3.0'),'1.4.0':('ganho','historico','saida','janela','camera-1.4.0'),
            '1.5.0':('ganho','historico','saida','janela','camera')}
ANTERIOR=('1.5.0',ANTERIORES['1.5.0'])
FREIOS={'camera':FREIO_CAMERA,'camera-1.4.0':FREIO_CAMERA_1_4_0,'camera-1.3.0':FREIO_CAMERA_1_3_0}
CONHECIDAS=(*CORRECOES,'camera-1.3.0','camera-1.4.0')
CAMERA_PERDENDO='câmera perdendo pulseiras'
SO_AUXILIAR='só a câmera auxiliar viu'

def revisar(p,motivo,quando=0):
    return p.model_copy(update=dict(status='revisao',motivos=p.motivos+[motivo],sku=None,acao=None,unidades=None,
                                    previsto_ms=max(p.previsto_ms,quando)))

def corrigir_ganho(obs:list[Observacao],referencias:list[Referencia],c:Campanha):
    """G: divide o peso pelo ganho medido na última pesagem do peso padrão, na mesma zona e antes da leitura."""
    por_zona=defaultdict(list)
    for r in sorted(referencias,key=lambda r:r.t_ms):
        por_zona[r.zona].append((r.t_ms,r.leitura_g/c.peso_padrao_g))
    saida=[]
    for o in obs:
        rs=por_zona[o.zona]
        i=bisect_right(rs,(o.t_ms,float('inf')))
        # Sem pesagem recente, o peso fica como foi lido.
        if o.delta_g and i and o.t_ms-rs[i-1][0]<=c.validade_referencia_ms:
            o=o.model_copy(update=dict(delta_g=round(o.delta_g/rs[i-1][1])))
        saida.append(o)
    return saida

def conferir_janela(ps:list[Previsao],obs:list[Observacao]):
    """J: outra pessoa vista na janela larga deixa a atribuição incerta. Sem a contagem, nada muda (D66)."""
    janela={o.id:o.pessoas_janela for o in obs}
    return [revisar(p,'outra pessoa na janela') if p.status=='hipotese' and janela[p.id] not in (None,1) else p for p in ps]

def sem_janela(obs:list[Observacao]):
    return sum(o.pessoas_janela is None for o in obs)

def sem_pulseira(o:Observacao):
    """Gesto sem pulseira: a câmera funcionava e não leu ninguém (D87)."""
    return not o.oclusao and o.pessoas==0

def conferir_camera(ps:list[Previsao],obs:list[Observacao],c:Campanha=NOMINAL,padrao=FREIO_CAMERA):
    """C: muitos gestos sem pulseira nos minutos anteriores tornam "uma pessoa vista" duvidoso, porque pode ser uma de duas (D87, D88).

    Só olha observações prontas antes do instante da hipótese: uma observação futura não muda a decisão.
    O limite gravado na campanha vale nas duas versões; sem ele, vale o da versão (D105)."""
    f=c.freio_camera or padrao
    gestos=sorted((o.disponivel_ms,sem_pulseira(o)) for o in obs if not o.oclusao)
    prontos=[t for t,_ in gestos]; soma=list(accumulate((z for _,z in gestos),initial=0))
    instante={o.id:o.t_ms for o in obs}
    def perdendo(t):
        i,j=bisect_left(prontos,t-f.janela_ms),bisect_left(prontos,t)
        return j-i>=f.minimo and (soma[j]-soma[i])/(j-i)>f.limite
    return [revisar(p,CAMERA_PERDENDO) if p.status=='hipotese' and perdendo(instante[p.id]) else p for p in ps]

def conferir_principal(ps:list[Previsao],obs:list[Observacao]):
    """P: com duas câmeras, a auxiliar soma dúvida, mas não atribui sozinha (D130). Sem a contagem da principal, nada muda."""
    principal={o.id:o.pessoas_principal for o in obs}
    return [revisar(p,SO_AUXILIAR) if p.status=='hipotese' and principal[p.id]==0 else p for p in ps]

def medir_camera(obs:list[Observacao],ps:list[Previsao]):
    """Para o relatório (D91): gestos com a câmera ligada, quantos sem pulseira e quantas hipóteses o freio levou à revisão."""
    return dict(gestos=sum(not o.oclusao for o in obs),sem_pulseira=sum(map(sem_pulseira,obs)),revisadas=sum(CAMERA_PERDENDO in p.motivos for p in ps))

def conferir_historico(ps:list[Previsao],obs:list[Observacao],c:Campanha=NOMINAL):
    """Q: a devolução precisa combinar com o que o rastro pegou. Uma revisão anterior deixa o histórico em dúvida."""
    peso={o.id:o.delta_g for o in obs}; tem,duvida,saida=Counter(),set(),[]
    for p in ps:
        if p.status=='revisao':
            duvida.add(p.rastro)
        elif p.acao=='pegar':
            tem[p.rastro,p.sku]+=p.unidades
        else:
            outros=[s for s,g in c.pesos.items() if s not in c.zonas[p.zona]
                    and any(abs(abs(peso[p.id])-g*n)<=c.tolerancia_g for n in UNIDADES)]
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

def prever(observacoes:list[Observacao],saidas:list[Saida]|None,correcoes=CORRECOES,campanha=NOMINAL,referencias=()):
    if desconhecidas:=set(correcoes)-set(CONHECIDAS):
        raise ValueError(f"Correção desconhecida: {', '.join(sorted(desconhecidas))}")
    if 'saida' in correcoes and saidas is None:
        raise ValueError('A conferência na saída precisa das saídas')
    if 'ganho' in correcoes and 'saida' not in correcoes:
        raise ValueError('A correção do ganho da balança exige a conferência na saída: sozinha, ela aumenta os erros')
    obs=sorted(observacoes,key=lambda o:o.t_ms)
    if 'ganho' in correcoes:
        obs=corrigir_ganho(obs,referencias,campanha)
    ps=regra_atual(obs,campanha.regra())
    if 'janela' in correcoes:   # antes do histórico: uma revisão aqui também deixa o rastro em dúvida
        ps=conferir_janela(ps,obs)
    cameras=[k for k in FREIOS if k in correcoes]
    if len(cameras)>1:
        raise ValueError('Duas conferências da câmera: escolha uma')
    if cameras:   # também antes do histórico, pelo mesmo motivo (D90)
        ps=conferir_camera(ps,obs,campanha,FREIOS[cameras[0]])
    if 'principal' in correcoes:   # também antes do histórico (D132)
        ps=conferir_principal(ps,obs)
    if 'historico' in correcoes:
        ps=conferir_historico(ps,obs,campanha)
    if 'saida' in correcoes:
        ps=conferir_saida(ps,saidas)
    return ps
