"""Compara previsões com a anotação independente. Funções puras, sem acesso a arquivos."""
import random
from collections import Counter,defaultdict
from math import ceil,sqrt
from .modelos import Entrada,Interacao

TOLERANCIA_MS=1000
REAMOSTRAS=1000
SKUS=('cafe','arroz')
RESULTADOS=('certa','errada','abstencao','nao_detectada')
CAMPOS=('visita','produto','acao','unidades')

def parear(interacoes,previsoes,tolerancia=TOLERANCIA_MS):
    """Um para um, na mesma zona, do par mais próximo ao mais distante. Só usa zona e horário (D19)."""
    por_zona=defaultdict(list)
    for j,p in enumerate(previsoes):
        por_zona[p.zona].append((p.t_ms,j))
    for x in por_zona.values():
        x.sort()
    pares=[]
    inicio=Counter()
    for t,i in sorted((x.t_ms,i) for i,x in enumerate(interacoes)):
        z=interacoes[i].zona
        fila=por_zona[z]
        while inicio[z]<len(fila) and fila[inicio[z]][0]<t-tolerancia:
            inicio[z]+=1
        for tp,j in fila[inicio[z]:]:
            if tp>t+tolerancia:
                break
            pares.append((abs(tp-t),t,tp,i,j))
    de_i,de_j={},{}
    for *_,i,j in sorted(pares):
        if i not in de_i and j not in de_j:
            de_i[i],de_j[j]=j,i
    return de_i,de_j

def julgar(anotacao,previsoes,tolerancia=TOLERANCIA_MS):
    """Classifica cada interação e acumula, por visita, o que o indicador por mil visitas precisa."""
    entradas=[x for x in anotacao if isinstance(x,Entrada)]
    interacoes=[x for x in anotacao if isinstance(x,Interacao)]
    visita_de={x.rastro:x.visita for x in entradas}
    visitas={x.visita:dict(erros=0,revisao=False,saldo=Counter()) for x in entradas}
    if len(visitas)!=len(entradas) or len(visita_de)!=len(entradas):
        raise ValueError('Visita ou rastro de entrada repetido na anotação')
    if any(x.visita not in visitas for x in interacoes):
        raise ValueError('Interação de visita sem entrada na anotação')
    sem_visita=dict(erros=0,revisao=False,saldo=Counter())  # hipótese com rastro que não entrou
    de_i,de_j=parear(interacoes,previsoes,tolerancia)
    sinal=lambda acao:1 if acao=='pegar' else -1
    casos=[]
    for i,x in enumerate(interacoes):
        p=previsoes[de_i[i]] if i in de_i else None
        v=visitas[x.visita]
        caso=dict(visita=x.visita,zona=x.zona,sku=x.sku,acao=x.acao,unidades=x.unidades,previsto=None,campos=[],motivos=[],
                  atraso=p and p.previsto_ms-x.t_ms)
        if p is None:
            caso['resultado']='nao_detectada'
        elif p.status=='revisao':
            caso.update(resultado='abstencao',motivos=p.motivos)
            v['revisao']=True
        else:
            iguais=(visita_de.get(p.rastro)==x.visita,p.sku==x.sku,p.acao==x.acao,p.unidades==x.unidades)
            campos=[c for c,ok in zip(CAMPOS,iguais) if not ok]
            caso.update(resultado='errada' if campos else 'certa',campos=campos,previsto=p.sku)
            v['erros']+=bool(campos)
        if caso['resultado']!='abstencao':
            v['saldo'][x.sku]-=sinal(x.acao)*x.unidades
        casos.append(caso)
    falsas=[]
    sem_interacao=0
    for j,p in enumerate(previsoes):
        if p.status!='hipotese':
            sem_interacao+=j not in de_j
            continue
        v=visitas.get(visita_de.get(p.rastro),sem_visita)
        v['saldo'][p.sku]+=sinal(p.acao)*p.unidades
        if j not in de_j:
            falsas.append(p.sku)
            v['erros']+=1
    return dict(casos=casos,visitas=list(visitas.values()),sem_visita=sem_visita,falsas=falsas,revisoes_sem_interacao=sem_interacao)

def medir_janela(anotacao,observacoes,tolerancia=TOLERANCIA_MS):
    """q e f medidos (D68): só interações com "outra pessoa" anotada e observação com as duas contagens.

    q: com outra pessoa e a câmera contando uma no instante, quantas vezes a janela também contou uma.
    f: sem outra pessoa, quantas vezes a janela contou mais de uma."""
    interacoes=[x for x in anotacao if isinstance(x,Interacao)]
    de_i,_=parear(interacoes,observacoes,tolerancia)
    perdidas=escondidas=sozinhas=passantes=fora=0
    for i,x in enumerate(interacoes):
        o=observacoes[de_i[i]] if i in de_i else None
        if x.outra_pessoa is None or o is None or o.pessoas_janela is None:
            fora+=1
        elif x.outra_pessoa:
            if o.pessoas==1:
                perdidas+=1; escondidas+=o.pessoas_janela==1
        else:
            sozinhas+=1; passantes+=o.pessoas_janela>1
    return dict(q=proporcao(escondidas,perdidas),f=proporcao(passantes,sozinhas),sem_dado=fora)

def wilson(k,n,z=1.959964):
    p=k/n
    meio=(p+z*z/(2*n))/(1+z*z/n)
    raio=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return max(0,meio-raio),min(1,meio+raio)

def proporcao(k,n):
    return dict(numerador=k,denominador=n,valor=round(k/n,4) if n else None,ic95=[round(x,4) for x in wilson(k,n)] if n else None)

def por_mil(valores,fora,reamostras):
    """Taxa por mil visitas. fora: parcela que não pertence a nenhuma visita anotada."""
    n,total=len(valores),sum(valores)+fora
    r=dict(numerador=total,denominador=n,valor=None,ic95=None)
    if n:
        r['valor']=round(total/n*1000,1)
        if total:
            s=sorted(sum(valores[i] for i in idx)+fora for idx in reamostras)
            r['ic95']=[round(s[ceil(len(s)*q)-1]/n*1000,1) for q in (.025,.975)]
        else:
            r['ic95']=[0,round(min(1,3/n)*1000,1)]  # regra de três: nenhum caso visto não prova taxa zero
    return r

def resumir(julgados):
    """Junta uma ou mais avaliações, por exemplo uma por semente."""
    casos=[c for j in julgados for c in j['casos']]
    visitas=[v for j in julgados for v in j['visitas']]
    fora=[j['sem_visita'] for j in julgados]
    falsas=Counter(s for j in julgados for s in j['falsas'])
    contar=lambda cs:{r:sum(c['resultado']==r for c in cs) for r in RESULTADOS}
    r=contar(casos)
    n,decididas,nf=len(casos),r['certa']+r['errada'],sum(falsas.values())
    a_mais=lambda v:sum(x for x in v['saldo'].values() if x>0)
    omitidas=lambda v:-sum(x for x in v['saldo'].values() if x<0)
    livres=[v for v in visitas if not v['revisao']]
    colunas=SKUS+RESULTADOS[2:]
    matriz={s:{c:sum(x['sku']==s and (x['previsto'] or x['resultado'])==c for x in casos) for c in colunas} for s in SKUS}
    matriz['nenhum']={c:falsas[c] for c in colunas}
    rng=random.Random(5)
    # Só as visitas sorteadas com algum efeito importam para a soma; os índices são os mesmos nas três taxas.
    efeito={i for i,v in enumerate(visitas) if v['erros'] or any(v['saldo'].values())}
    reamostras=[[i for i in rng.choices(range(len(visitas)),k=len(visitas)) if i in efeito] for _ in range(REAMOSTRAS)] if efeito else []
    if not reamostras:
        reamostras=[[]]
    taxa=lambda f:por_mil([f(v) for v in visitas],sum(map(f,fora)),reamostras)
    atrasos=sorted(c['atraso'] for c in casos if c['atraso'] is not None)
    motivos=Counter(m for c in casos for m in c['motivos'])
    return dict(
        visitas=len(visitas),interacoes=n,resultados=r,falsas=nf,
        revisoes_sem_interacao=sum(j['revisoes_sem_interacao'] for j in julgados),
        erros_por_campo={k:sum(k in c['campos'] for c in casos) for k in CAMPOS},
        motivos=dict(sorted(motivos.items(),key=lambda x:(-x[1],x[0]))),
        unidades_em_revisao=sum(c['unidades'] for c in casos if c['resultado']=='abstencao'),
        matriz=matriz,
        por_zona={z:contar([c for c in casos if c['zona']==z]) for z in sorted({c['zona'] for c in casos})},
        indicadores=dict(
            cobertura=proporcao(decididas,n),
            acerto_quando_decide=proporcao(r['certa'],decididas+nf),
            taxa_revisao=proporcao(r['abstencao'],n),
            carrinho_completo=proporcao(sum(not any(v['saldo'].values()) for v in livres),len(livres)),
            erro_silencioso_por_mil=taxa(lambda v:v['erros']),
            unidades_a_mais_por_mil=taxa(a_mais),
            unidades_omitidas_por_mil=taxa(omitidas),
            atraso_p95_ms=dict(amostra=len(atrasos),valor=atrasos[ceil(.95*len(atrasos))-1] if atrasos else None)))
