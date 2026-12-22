"""Câmera, balança e relógio virtuais. Os valores de erro são hipóteses, não medidas de equipamento (D21).

Cada falha usa gerador próprio por interação: ligar uma não altera os sorteios das outras."""
from math import pi,sin,sqrt
from shadow import LAYOUT,WEIGHT
from ..motor import gerador
from .fisica import ANDAR_MS
from .modelos import Entrada,Interacao,Observacao,Referencia,Saida

JANELA_BALANCA_MS=1000   # interações mais próximas que isso viram uma só variação de peso
PERIODO_DERIVA_MS=6*3600*1000
INTERVALO_REFERENCIA_MS=600000   # alguém coloca o peso padrão em cada balança a cada 10 minutos
LEITURAS_REFERENCIA=10           # com o peso parado, a leitura é a média destas
PASSANTE_NA_JANELA=.05           # f: sem segunda pessoa, a janela larga vê alguém de passagem (D65, fictício)

# Situações físicas mudam o que acontece; falhas mudam só o que os sensores informam.
SITUACOES={'duas_pessoas':dict(duas_pessoas=.3),'prateleira_errada':dict(prateleira_errada=.5)}
FALHAS={
    'oclusao':dict(parcial=.08,total=.02),
    'ruido':dict(desvio_padrao_g=8,instavel=.03,ausente=.01),
    'deriva':dict(amplitude=.03),
    'atraso':dict(fixo_ms=250,desvio_padrao_ms=150),
    'confusao':dict(produto=.05,acao=.02,confianca_alta_no_erro=.7,confianca_baixa_no_acerto=.05),
    'identidade':dict(troca_ao_cruzar=.05),
    'contagem':dict(pessoa_nao_contada=.1,escondida_na_janela=.3),   # q: continua escondida na janela larga (D65)
    'saida':dict(nao_lida=.05)}

def _c(situacoes=(),falhas=()):
    return dict(situacoes={k:v for s in situacoes for k,v in SITUACOES[s].items()},falhas={f:FALHAS[f] for f in falhas})

CENARIOS=dict(
    ideal=_c(),
    **{f:_c(falhas=[f]) for f in ('oclusao','ruido','deriva','atraso','confusao','identidade','saida')},
    duas_pessoas=_c(['duas_pessoas'],['contagem']),   # não contar alguém só importa com duas pessoas
    prateleira_errada=_c(['prateleira_errada']),
    prateleira_confusao=_c(['prateleira_errada'],['confusao']),
    combinado=_c(SITUACOES,FALHAS),
    # Embalagens que não são múltiplos de 500 g: a regra atual só conhece os pesos fictícios de shadow.py.
    embalagem=_c()|dict(campanha='ficticia'),
    embalagem_combinado=_c(SITUACOES,FALHAS)|dict(campanha='ficticia'))

def rastros(semente,visitas):
    """Número anônimo, em ordem embaralhada para não lembrar o número da visita."""
    ordem=sorted(visitas)
    numeros=list(range(1,len(ordem)+1))
    gerador(semente,'rastros').shuffle(numeros)
    return {v:f'r{n:05d}' for v,n in zip(ordem,numeros)}

def anotar(semente,verdade):
    """O que a pessoa que anota registraria. Na bancada real, este arquivo é preenchido à mão."""
    r=rastros(semente,[x['visita'] for x in verdade['entradas']])
    return ([Entrada(tipo='entrada',rastro=r[x['visita']],**x) for x in verdade['entradas']]+
            [Interacao(tipo='interacao',outra_pessoa=x['vizinho'] is not None,**{k:v for k,v in x.items() if k!='vizinho'}) for x in verdade['interacoes']])

def _janelas(interacoes):
    """Junta as interações que a balança da zona não consegue separar."""
    abertas,todas={},[]
    for k,x in enumerate(interacoes):
        j=abertas.get(x['zona'])
        if j and x['t_ms']-j[-1][1]['t_ms']<JANELA_BALANCA_MS:
            j.append((k,x))
        else:
            j=abertas[x['zona']]=[(k,x)]
            todas.append(j)
    return todas

def _trocas(semente,verdade,falhas):
    """Cruzamentos em que a câmera trocou os dois rastros, em ordem de instante."""
    f=falhas.get('identidade')
    return [(x['t_ms'],x['visitas']) for c,x in enumerate(verdade['cruzamentos'])
            if f and gerador(semente,f'identidade:{c}').random()<f['troca_ao_cruzar']]

def sair(semente,verdade,falhas):
    """Leitor da saída: compara o rastro da entrada com o que a câmera vê ao sair. Não muda nenhuma observação."""
    inicial=rastros(semente,[x['visita'] for x in verdade['entradas']])
    atual,trocas=dict(inicial),_trocas(semente,verdade,falhas)
    fim={x['visita']:x['t_ms']+ANDAR_MS for x in verdade['entradas']}
    for x in verdade['interacoes']:
        fim[x['visita']]=x['t_ms']+ANDAR_MS
    saida=[]
    for t,v in sorted((t,v) for v,t in fim.items()):
        while trocas and trocas[0][0]<=t:
            a,b=trocas.pop(0)[1]
            atual[a],atual[b]=atual[b],atual[a]
        f=falhas.get('saida')
        falhou=f and gerador(semente,f'saida:{v}').random()<f['nao_lida']
        saida.append(Saida(t_ms=t,rastro_entrada=inicial[v],rastro_saida=None if falhou else atual[v]))
    return saida

def _deriva(semente,falhas,zona,t):
    f=falhas.get('deriva')
    return 1+f['amplitude']*sin(2*pi*(t/PERIODO_DERIVA_MS+gerador(semente,f'deriva:{zona}').random())) if f else 1

def referir(semente,verdade,falhas,campanha):
    """Pesagens do peso padrão, com a mesma deriva e o mesmo ruído da balança."""
    fim=max((x['t_ms'] for x in verdade['interacoes']),default=0)
    sigma=falhas.get('ruido',{}).get('desvio_padrao_g',0)/sqrt(LEITURAS_REFERENCIA)
    return [Referencia(t_ms=t,zona=z,leitura_g=round(campanha.peso_padrao_g*_deriva(semente,falhas,z,t)
                                                    +gerador(semente,f'referencia:{z}:{t}').gauss(0,sigma)))
            for t in range(0,fim+1,INTERVALO_REFERENCIA_MS) for z in LAYOUT if LAYOUT[z]]

def observar(semente,verdade,falhas,campanha=None,janela=None):
    """Devolve as observações em ordem de instante. A verdade não sai daqui.

    janela: dict(q=...,f=...) troca os valores da janela larga, para a tabela de sensibilidade."""
    q=(janela or {}).get('q',falhas.get('contagem',{}).get('escondida_na_janela',1))
    f_passante=(janela or {}).get('f',PASSANTE_NA_JANELA)
    atual=rastros(semente,[x['visita'] for x in verdade['entradas']])
    trocas=_trocas(semente,verdade,falhas)
    saida=[]
    for janela in _janelas(verdade['interacoes']):
        k,x=janela[0]
        t=janela[-1][1]['t_ms']
        while trocas and trocas[0][0]<=x['t_ms']:
            a,b=trocas.pop(0)[1]
            atual[a],atual[b]=atual[b],atual[a]
        rng=lambda falha:gerador(semente,f'{falha}:{k}')
        base=rng('base')
        confianca=.95+int(base.random()*5)/100
        estavel_ms,desvio,processo=t+50+int(base.random()*100),int(base.random()*100),300+int(base.random()*200)
        # Câmera: vê a primeira interação da janela.
        visto,pessoas=x['visita'],2 if x['vizinho'] else 1
        sku,acao,oclusao=x['sku'],x['acao'],False
        escondida=False
        if f:=falhas.get('contagem'):
            r=rng('contagem'); u,quem=r.random(),r.random()
            if x['vizinho'] and u<f['pessoa_nao_contada']:
                pessoas,escondida=1,True
                visto=x['visita'] if quem<.5 else x['vizinho']  # a pessoa escondida pode ser quem pegou
        # Janela larga, da mesma câmera: a pessoa escondida no instante pode aparecer antes ou depois.
        u=rng('janela').random()
        if x['vizinho']:
            pessoas_janela=1 if escondida and u<q else 2
        else:
            pessoas_janela=2 if u<f_passante else 1
        if f:=falhas.get('confusao'):
            r=rng('confusao'); u=[r.random() for _ in range(4)]
            errou=False
            if u[0]<f['produto']:
                sku,errou='arroz' if sku=='cafe' else 'cafe',True
            if u[1]<f['acao']:
                acao,errou='devolver' if acao=='pegar' else 'pegar',True
            if (errou and u[2]>=f['confianca_alta_no_erro']) or (not errou and u[3]<f['confianca_baixa_no_acerto']):
                confianca=round(confianca-.2,2)
        rastro=atual[visto]
        if f:=falhas.get('oclusao'):
            u=rng('oclusao').random()
            if u<f['total']:
                pessoas,sku,acao,confianca,rastro,oclusao=0,None,None,0.0,None,True
            elif u<f['total']+f['parcial']:
                oclusao=True
        # Balança: soma tudo o que mudou na janela.
        pesos=campanha.pesos if campanha else WEIGHT
        delta=sum((-1 if i['acao']=='pegar' else 1)*i['unidades']*pesos[i['sku']] for _,i in janela)
        if campanha:
            r=rng('embalagem')
            delta+=sum(r.gauss(0,campanha.produtos[i['sku']].desvio_padrao_g*sqrt(i['unidades'])) for _,i in janela)
        estavel=True
        if 'deriva' in falhas:
            delta*=_deriva(semente,falhas,x['zona'],t)
        if f:=falhas.get('ruido'):
            r=rng('ruido'); g,u=r.gauss(0,f['desvio_padrao_g']),r.random()
            delta+=g
            if u<f['ausente']:
                delta=None
            elif u<f['ausente']+f['instavel']:
                estavel=False
        if f:=falhas.get('atraso'):
            desvio+=round(f['fixo_ms']+rng('atraso').gauss(0,f['desvio_padrao_ms']))
        if delta is None and rastro is None:
            continue  # nenhum dos dois sinais: a interação passa sem observação
        saida.append(dict(
            t_ms=estavel_ms,disponivel_ms=estavel_ms+max(0,desvio)+processo,zona=x['zona'],rastro=rastro,pessoas=pessoas,
            sku_visual=sku,acao=acao,confianca=confianca,delta_g=None if delta is None else round(delta),
            desvio_ms=None if delta is None or rastro is None else desvio,estavel=estavel,oclusao=oclusao,pessoas_janela=pessoas_janela))
    saida.sort(key=lambda o:(o['t_ms'],o['zona']))
    return [Observacao(id=f'o{i:06d}',**o) for i,o in enumerate(saida,1)]
