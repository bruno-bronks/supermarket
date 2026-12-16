"""Verdade física: o que as pessoas fizeram, sem saber de sensor algum.

Cada visita tem gerador próprio, e todos os sorteios saem sempre, com a situação ligada ou não."""
import heapq
from ..motor import gerador

INTERVALO_CHEGADA_MS=15000
PAUSA_ZONA_MS=4000     # tempo livre na zona entre interações que não são simultâneas
ANDAR_MS=5000
PROB_DEVOLVER=.25
PROB_RETIRADA_CRUZADA=.4
PROB_CRUZAMENTO=.3     # passar perto de outra visita no corredor
OUTRA={'A':'B','B':'A'}
CERTA={'cafe':'A','arroz':'B'}
UNIDADES=(1,1,1,2,2,3)

def interacao(t,zona,visita,sku,acao,unidades,vizinho=None):
    return dict(t_ms=t,zona=zona,visita=visita,sku=sku,acao=acao,unidades=unidades,vizinho=vizinho)

def roteiro(rng,situacoes):
    """Lista de compras de uma visita, com devoluções do que ela mesma pegou."""
    s=lambda n:int(rng.random()*n)
    passos=[]
    for _ in range(1+s(3)):
        zona='AAAABBBM'[s(8)]
        em_m=('cafe','arroz')[s(2)]
        sku={'A':'cafe','B':'arroz','M':em_m}[zona]
        n=UNIDADES[s(6)]
        devolve,u_errada,n_dev=rng.random()<PROB_DEVOLVER,rng.random(),1+s(n)
        comum=lambda:dict(andar=ANDAR_MS+s(8000),u_dupla=rng.random(),u_quem=rng.random(),u_cruza=rng.random(),
                          intervalo=200+s(1400),n_cruza=UNIDADES[s(6)],u_sku=s(2),u_corredor=rng.random())
        passos.append(dict(zona=zona,sku=sku,acao='pegar',unidades=n,**comum()))
        volta=comum()
        if devolve:
            destino=OUTRA[CERTA[sku]] if u_errada<situacoes.get('prateleira_errada',0) else CERTA[sku]
            passos.append(dict(zona=destino,sku=sku,acao='devolver',unidades=n_dev,**volta))
    return passos

def gerar(semente,visitas,situacoes={}):
    """Devolve entradas, interações e cruzamentos, em ordem de instante."""
    nome=lambda i:f'V{i+1:05d}'
    planos,agenda,proximo,ultima={},[],{},{}
    entradas=[]
    for i in range(visitas):
        rng=gerador(semente,f'fisica:{i}')
        t=i*INTERVALO_CHEGADA_MS+int(rng.random()*INTERVALO_CHEGADA_MS)
        entradas.append(dict(visita=nome(i),t_ms=t))
        planos[i]=roteiro(rng,situacoes)
        proximo[i]=t
        heapq.heappush(agenda,(t,i))
    ativas,livre,interacoes,cruzamentos=set(),{},[],[]
    entrou=set()
    while agenda:
        t,i=heapq.heappop(agenda)
        if t<proximo[i]:
            heapq.heappush(agenda,(proximo[i],i))
            continue
        if i not in entrou:
            entrou.add(i); ativas.add(i)
            ultima[i]=t
            proximo[i]=t+planos[i][0]['andar']
            heapq.heappush(agenda,(proximo[i],i))
            continue
        p=planos[i][0]
        z=p['zona']
        if t<livre.get(z,0):
            proximo[i]=livre[z]
            heapq.heappush(agenda,(livre[z],i))
            continue
        planos[i].pop(0)
        outros=sorted(ativas-{i})
        if outros and p['u_corredor']<PROB_CRUZAMENTO:
            cruzamentos.append(dict(t_ms=t-2000,visitas=[nome(i),nome(outros[int(p['u_quem']*len(outros))])]))
        # Companhia na gôndola: alguém que está na loja e não mexe em outra zona ao mesmo tempo.
        perto=[j for j in outros if ultima[j]<=t-ANDAR_MS and proximo[j]>=t]
        j=perto[int(p['u_quem']*len(perto))] if perto and p['u_dupla']<situacoes.get('duas_pessoas',0) else None
        fim=t
        interacoes.append(interacao(t,z,nome(i),p['sku'],p['acao'],p['unidades'],None if j is None else nome(j)))
        if j is not None:
            if p['u_cruza']<PROB_RETIRADA_CRUZADA:
                fim=t+p['intervalo']
                sku={'A':'cafe','B':'arroz','M':('cafe','arroz')[p['u_sku']]}[z]
                interacoes.append(interacao(fim,z,nome(j),sku,'pegar',p['n_cruza'],nome(i)))
            cruzamentos.append(dict(t_ms=fim+1,visitas=[nome(i),nome(j)]))
            ultima[j]=fim
            proximo[j]=max(proximo[j],fim+ANDAR_MS)
        livre[z]=fim+PAUSA_ZONA_MS
        ultima[i]=t
        if planos[i]:
            proximo[i]=fim+planos[i][0]['andar']
            heapq.heappush(agenda,(proximo[i],i))
        else:
            ativas.discard(i)
    ordem=lambda x:(x['t_ms'],str(x.get('visita',x.get('visitas'))))
    return dict(entradas=entradas,interacoes=sorted(interacoes,key=ordem),cruzamentos=sorted(cruzamentos,key=ordem))

RF10={
    'Duas pessoas, uma retira':'uma_retira',
    'Retirada cruzada entre duas pessoas':'cruzada',
    'Arroz devolvido em A':'arroz_em_a',
    '1 café devolvido em B':'cafe_em_b',
    '2 cafés devolvidos em B':'dois_cafes_em_b'}

def ensaio_rf10(semente,caso,n):
    """Repete n vezes uma única situação, com 20 s entre repetições e duas visitas novas em cada uma."""
    entradas,interacoes=[],[]
    for k in range(n):
        rng=gerador(semente,f'rf10:{k}')
        u=[rng.random() for _ in range(4)]
        t=20000*(k+1)
        a,b=f'V{2*k+1:05d}',f'V{2*k+2:05d}'
        entradas+=[dict(visita=a,t_ms=t-9000),dict(visita=b,t_ms=t-8000)]
        unidades=UNIDADES[int(u[0]*6)]
        zona,sku=(('A','cafe'),('B','arroz'))[int(u[1]*2)]
        if caso=='uma_retira':
            interacoes.append(interacao(t,zona,a,sku,'pegar',unidades,b))
        elif caso=='cruzada':
            interacoes+=[interacao(t,zona,a,sku,'pegar',unidades,b),
                         interacao(t+200+int(u[2]*1400),zona,b,sku,'pegar',UNIDADES[int(u[3]*6)],a)]
        elif caso=='arroz_em_a':
            interacoes.append(interacao(t,'A',a,'arroz','devolver',unidades))
        else:
            interacoes.append(interacao(t,'B',a,'cafe','devolver',1 if caso=='cafe_em_b' else 2))
    return dict(entradas=entradas,interacoes=interacoes,cruzamentos=[])
