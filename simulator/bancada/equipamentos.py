"""Balanças, câmera, leitores e anotadores simulados, para testar a captura sem equipamento nem pessoas.

Os defeitos são hipóteses. Um resultado obtido aqui mede o programa, não a bancada."""
from collections import defaultdict
from heapq import heappop,heappush
from math import pi,sin
from ..motor import gerador
from . import fisica
from .campanha import CAMPANHAS
from .modelos import Anular,Leitor,MarcaEmbalagem,MarcaPulseira,Marco,Operador,Peso,Quadro,Visto
from .sensores import SITUACOES

PASSO_MS=100             # 10 leituras por segundo
ASSENTA_MS=300
CENA_MS=1500             # quanto a pessoa fica na zona antes e depois do gesto
FALHAS=('nenhuma','camera','balanca','troca','saida','deriva','pulseira')
ESCONDE_MS=(-1000,1500)   # falha pulseira: a de quem está ao lado some da câmera neste trecho em torno do gesto
CADA_REFERENCIA_MS=300000
PESAGEM_MS=10000

def _intervalos(t,fim):
    return range(-(-t//PASSO_MS)*PASSO_MS,fim+1,PASSO_MS)

def _visitas(semente,visitas):
    """Roteiro, instantes, cartões e pulseiras de uma simulação; simular e trocas partem daqui."""
    v=fisica.gerar(semente,visitas,{k:n for s in SITUACOES.values() for k,n in s.items()})
    rng=lambda nome:gerador(semente,f'equipamento:{nome}')
    inicio=20000
    entrou={x['visita']:x['t_ms']+inicio for x in v['entradas']}
    saiu={k:t+fisica.ANDAR_MS for k,t in entrou.items()}
    inter=[x|dict(t_ms=x['t_ms']+inicio) for x in v['interacoes']]
    for x in inter:
        for q in (x['visita'],x['vizinho']):
            if q:
                saiu[q]=max(saiu[q],x['t_ms']+fisica.ANDAR_MS)
    fim=max(saiu.values())+20000

    # Cartões e pulseiras voltam a ser usados depois que alguém sai.
    livres,usando,cartao,pulseira=list(range(1,41)),[],{},{}
    rng('cartoes').shuffle(livres)
    for k,t in sorted(entrou.items(),key=lambda x:(x[1],x[0])):
        while usando and usando[0][0]+8000<t:
            livres.append(heappop(usando)[1])
        n=livres.pop(0); heappush(usando,(saiu[k],n))
        cartao[k],pulseira[k]=f'C{n:02d}',f'P{(n*7)%41:02d}'
    return v,rng,inicio,entrou,saiu,inter,fim,cartao,pulseira

def _trocas(v,rng,inicio,entrou,saiu):
    """Dois voluntários trocam as pulseiras no corredor; o mesmo par pode trocar de novo e desfazer a troca."""
    saida=[]
    for i,x in enumerate(v['cruzamentos']):
        t=x['t_ms']+inicio; a,b=x['visitas']
        if rng(f'troca:{i}').random()<.3 and all(entrou[q]<t<saiu[q] for q in (a,b)):
            saida.append((t,a,b))
    return saida

def trocas(semente,visitas):
    """As trocas que simular(semente, visitas, 'troca') aplica, como (t_ms, cartão, cartão).
    Só para classificar erros na avaliação (D116): é verdade da simulação, e a previsão nunca a recebe."""
    v,rng,inicio,entrou,saiu,_,_,cartao,_=_visitas(semente,visitas)
    return [(t,cartao[a],cartao[b]) for t,a,b in _trocas(v,rng,inicio,entrou,saiu)]

def entre_trocas(trocas,quem,dono,t_ms):
    """A retirada de `quem`, atribuída à pulseira de `dono`, caiu entre duas trocas do mesmo par: a troca que se desfaz (D115, D117)."""
    par={quem,dono}; ts=[t for t,a,b in trocas if {a,b}==par]
    return quem!=dono and any(t<=t_ms for t in ts) and any(t>t_ms for t in ts)

def simular(semente,visitas,falha='nenhuma'):
    """(eventos, campanha, verdade). A verdade traz o cartão de cada interação; a captura não a recebe."""
    if falha not in FALHAS:
        raise ValueError(f'Falha desconhecida: {falha}')
    v,rng,inicio,entrou,saiu,inter,fim,cartao,pulseira=_visitas(semente,visitas)
    c=CAMPANHAS['ficticia']
    eventos=[Leitor(tipo='leitor',t_ms=t,ponto='entrada',cartao=cartao[k],pulseira=pulseira[k]) for k,t in entrou.items()]
    trocas=_trocas(v,rng,inicio,entrou,saiu) if falha=='troca' else []
    def no_pulso(k,t):
        atual=dict(pulseira)
        for quando,a,b in trocas:
            if quando<=t:
                atual[a],atual[b]=atual[b],atual[a]
        return atual[k]
    for k,t in saiu.items():
        nao_leu=falha=='saida' and rng(f'saida:{k}').random()<.1
        eventos.append(Leitor(tipo='leitor',t_ms=t,ponto='saida',cartao=cartao[k],pulseira=None if nao_leu else no_pulso(k,t)))

    # Embalagens: cada uma tem marcador e peso próprios, e quem devolve põe de volta uma que pegou.
    marcadores,peso,maos,degraus,cenas={},{},defaultdict(list),defaultdict(list),[]
    for i,x in enumerate(inter):
        r=rng(f'gesto:{i}'); mao=maos[x['visita'],x['sku']]
        if x['acao']=='pegar':
            codigos=[]
            for _ in range(x['unidades']):
                n=f'E{len(marcadores)+1:05d}'; codigos.append(n); marcadores[n]=x['sku']
                e=c.produtos[x['sku']]; peso[n]=r.gauss(e.peso_g,e.desvio_padrao_g)
            mao+=codigos
        else:
            codigos=[mao.pop() for _ in range(x['unidades'])]
        sinal=-1 if x['acao']=='pegar' else 1
        degraus[x['zona']].append((x['t_ms'],sinal*sum(peso[n] for n in codigos)))
        atraso=50+int(r.random()*100)
        cenas.append(dict(a=x['t_ms']-CENA_MS,b=x['t_ms']+CENA_MS,t=x['t_ms']+atraso,zona=x['zona'],codigos=codigos,
                          lugares=('prateleira','mao') if sinal<0 else ('mao','prateleira'),pessoas=[q for q in (x['visita'],x['vizinho']) if q],
                          escondido=x['vizinho'] if falha=='pulseira' and x['vizinho'] and r.random()<.5 else None))

    # Peso padrão em cada balança, quando a zona está livre.
    for z in ('A','B','M'):
        ocupado=[(a['a']-2000,a['b']+2000) for a in cenas if a['zona']==z]
        t=2000
        while t+PESAGEM_MS<fim:
            choque=[b for a,b in ocupado if a<t+PESAGEM_MS and b>t]
            if choque:
                t=max(choque)
                continue
            eventos+=[Operador(tipo='operador',t_ms=t,acao='referencia_inicio',zona=z),
                      Operador(tipo='operador',t_ms=t+PESAGEM_MS,acao='referencia_fim',zona=z)]
            degraus[z]+=[(t+2000,c.peso_padrao_g),(t+6000,-c.peso_padrao_g)]
            t+=CADA_REFERENCIA_MS
    r=rng('marcos'); t=3000
    while t<fim:
        eventos.append(Operador(tipo='operador',t_ms=t,acao='marco')); t+=20000+int(r.random()*40000)

    apagao=(fim//3,fim//3+fim//4)
    fora=lambda t:apagao[0]<=t<=apagao[1]
    for z in ('A','B','M'):
        passos=sorted(degraus[z]); r=rng(f'balanca:{z}'); fase=r.random()
        parado=60000.0; ativos=[]
        for t in _intervalos(0,fim):
            while passos and passos[0][0]<=t:
                ativos.append(passos.pop(0))
            for a in [a for a in ativos if t-a[0]>=ASSENTA_MS]:
                parado+=a[1]; ativos.remove(a)
            g=parado+sum(d*(t-a)/ASSENTA_MS for a,d in ativos)+r.gauss(0,1)
            if falha=='deriva':
                g*=1+.03*sin(2*pi*(t/3600000+fase))
            if not (falha=='balanca' and z=='A' and fora(t)):
                eventos.append(Peso(tipo='peso',t_ms=t,zona=z,gramas=round(g)))
    cenas.sort(key=lambda a:a['a']); perto=[]; proxima=0
    for t in _intervalos(0,fim):
        while proxima<len(cenas) and cenas[proxima]['a']<=t:
            perto.append(cenas[proxima]); proxima+=1
        perto=[a for a in perto if a['b']>=t]
        if falha=='camera' and fora(t):
            continue
        eventos.append(Quadro(tipo='quadro',t_ms=t,
            embalagens=[MarcaEmbalagem(codigo=n,zona=a['zona'],lugar=a['lugares'][t>=a['t']]) for a in perto for n in a['codigos']],
            pulseiras=[MarcaPulseira(codigo=p,zona=z) for p,z in sorted({(no_pulso(q,t),a['zona']) for a in perto for q in a['pessoas']
                                                                          if not (q==a['escondido'] and ESCONDE_MS[0]<=t-a['t']<=ESCONDE_MS[1])})]))
    verdade=[dict(t_ms=x['t_ms'],zona=x['zona'],cartao=cartao[x['visita']],sku=x['sku'],acao=x['acao'],unidades=x['unidades'],
                  outra_pessoa=x['vizinho'] is not None) for x in inter]
    return (sorted(eventos,key=lambda e:(e.t_ms,e.tipo)),
            c.model_copy(update=dict(id='equipamento-simulado',marcadores=marcadores,tolerancia_pareamento_ms=1500)),verdade)

def anotador(semente,n,verdade,marcos):
    """Uma pessoa simulada: relógio próprio, reação de até meio segundo e alguns enganos."""
    relogio=1_700_000_000_000+n*37_123; saida=[]
    for i,t in enumerate(marcos):
        r=gerador(semente,f'anotador:{n}:marco:{i}')
        if r.random()>=.03:
            saida.append(Marco(tipo='marco',id=f'm{i}',t_ms=relogio+t+300+round(r.gauss(0,80))))
    for i,x in enumerate(verdade):
        r=gerador(semente,f'anotador:{n}:{i}')
        u,t=[r.random() for _ in range(3)],relogio+x['t_ms']+300+round(r.gauss(0,120))
        if u[0]<.02:
            continue   # não viu
        x=dict(x)
        if u[1]<.02:
            x['unidades']+=1
        if u[2]<.01:
            # Percebeu o engano e anulou.
            saida+=[Visto(tipo='interacao',id=f'e{i}',**x|dict(t_ms=t,unidades=x['unidades']+1)),Anular(tipo='anular',id=f'a{i}',alvo=f'e{i}')]
        saida.append(Visto(tipo='interacao',id=f'i{i}',**x|dict(t_ms=t)))
    return saida
