"""Transforma os sinais dos equipamentos em observações (S7B). Sinal ausente vira revisão; nada é preenchido por suposição.

montar é pura: os mesmos sinais dão sempre as mesmas observações. A imagem não chega aqui, só os códigos lidos nela."""
from bisect import bisect_left,bisect_right
from collections import Counter,defaultdict
from statistics import median
from .modelos import Entrada,Observacao,Referencia,Saida

AMOSTRAS=5               # leituras seguidas que formam um peso parado
PARADO_G=10              # diferença máxima entre elas
MOVIMENTO_G=25           # acima disso, alguém mexeu
MUDANCA_G=50             # abaixo disso, o peso voltou ao que era
ASSENTAR_MS=3000         # tempo máximo para o peso parar
LACUNA_MS=500            # sem leitura por mais tempo que isso, a balança falhou
PROCURA_MS=1500          # distância máxima entre o peso e o movimento visto
MESMO_GESTO_MS=1000      # embalagens movidas juntas contam como um gesto
PRESENCA_MS=500          # folga para achar quem estava na zona
QUADROS=2                # leituras seguidas para aceitar que a embalagem mudou de lugar
LEITURA_REPETIDA_MS=5000
ERRO_PESO_PADRAO=.1      # fora disso, não é o peso padrão que está na balança

def mudancas(leituras):
    """Variações de uma balança: dict(inicio,fim,delta,estavel). delta nulo quando não dá para saber."""
    saida,nivel,janela,inicio,avisada,duvida,antes=[],None,[],None,False,False,None
    for x in leituras:
        if antes is not None and x.t_ms-antes>LACUNA_MS:
            janela=[]; duvida=True
        antes=x.t_ms
        janela=(janela+[x.gramas])[-AMOSTRAS:]
        if nivel is not None and inicio is None and abs(x.gramas-nivel)>MOVIMENTO_G:
            inicio,avisada,janela=x.t_ms,False,[x.gramas]
        parado=len(janela)==AMOSTRAS and max(janela)-min(janela)<=PARADO_G
        if parado:
            novo=round(median(janela))
            if inicio is not None and not avisada and (duvida or abs(novo-nivel)>=MUDANCA_G):
                saida.append(dict(inicio=inicio,fim=x.t_ms,delta=None if duvida else novo-nivel,estavel=True))
            nivel,inicio,avisada,duvida=novo,None,False,False
        elif inicio is not None and not avisada and x.t_ms-inicio>ASSENTAR_MS:
            saida.append(dict(inicio=inicio,fim=x.t_ms,delta=None,estavel=False)); avisada=True
    if inicio is not None and not avisada:
        saida.append(dict(inicio=inicio,fim=antes,delta=None,estavel=False))
    return saida

def movimentos(quadros):
    """Embalagens que passaram da prateleira para a mão, ou o contrário: dict(t,fim,zona,acao,codigo)."""
    lugar,novo,visto,saida={},{},{},[]
    for q in quadros:
        for m in q.embalagens:
            onde,antes=(m.zona,m.lugar),visto.get(m.codigo)
            visto[m.codigo]=q.t_ms
            # Sumida por muito tempo, não dá para saber quando ela mudou de lugar.
            if antes is None or q.t_ms-antes>PROCURA_MS or lugar[m.codigo]==onde:
                lugar[m.codigo]=onde; novo.pop(m.codigo,None)
                continue
            onde_novo,t,n=novo.get(m.codigo,(onde,q.t_ms,0))
            if onde_novo!=onde:
                t,n=q.t_ms,0
            if n+1<QUADROS:
                novo[m.codigo]=(onde,t,n+1)
                continue
            novo.pop(m.codigo,None)
            de,lugar[m.codigo]=lugar[m.codigo],onde
            if de[1]!=m.lugar:
                # A zona é a da prateleira: a mão pode já estar em outro lugar.
                saida.append(dict(t=t,fim=q.t_ms,zona=de[0] if m.lugar=='mao' else m.zona,acao='pegar' if m.lugar=='mao' else 'devolver',codigo=m.codigo))
    return saida

def _referencias(marcas,por_zona,c,avisos):
    """Pesagens do peso padrão e os períodos em que a zona estava ocupada por elas."""
    saida,ocupada,aberta=[],defaultdict(list),{}
    for m in marcas:
        if m.zona is None:
            avisos['pesagem do peso padrão sem zona']+=1
        elif m.acao=='referencia_inicio':
            avisos['pesagem do peso padrão sem fim']+=m.zona in aberta
            aberta[m.zona]=m.t_ms
        elif m.zona not in aberta:
            avisos['pesagem do peso padrão sem início']+=1
        else:
            a,b=aberta.pop(m.zona),m.t_ms
            ocupada[m.zona].append((a,b))
            v=[x for x in por_zona[m.zona] if a<=x['inicio']<=b]
            ok=len(v)==2 and all(x['delta'] is not None for x in v)
            if ok and abs(v[0]['delta']+v[1]['delta'])<=MOVIMENTO_G and abs(v[0]['delta']/c.peso_padrao_g-1)<=ERRO_PESO_PADRAO:
                saida.append(Referencia(t_ms=v[0]['fim'],zona=m.zona,leitura_g=v[0]['delta']))
            else:
                avisos['pesagem do peso padrão descartada']+=1
    for z,a in aberta.items():
        avisos['pesagem do peso padrão sem fim']+=1
        ocupada[z].append((a,float('inf')))
    return saida,ocupada

def _leitores(leituras,avisos):
    """Entradas, saídas e, para cada pulseira, quando cada uso dela começou."""
    entradas,saidas,usos,aberta,visitas,ultima=[],[],defaultdict(list),{},Counter(),{}
    for x in leituras:
        antes=ultima.get((x.cartao,x.ponto))
        ultima[x.cartao,x.ponto]=x
        if antes and antes.pulseira==x.pulseira and x.t_ms-antes.t_ms<=LEITURA_REPETIDA_MS:
            continue
        if x.ponto=='entrada':
            avisos['entrada sem a saída anterior']+=x.cartao in aberta
            aberta.pop(x.cartao,None)
            if x.pulseira is None:
                avisos['entrada sem pulseira lida']+=1
                continue
            visitas[x.cartao]+=1; usos[x.pulseira].append(x.t_ms)
            aberta[x.cartao]=f'm{x.pulseira}-{len(usos[x.pulseira])}'
            entradas.append(Entrada(tipo='entrada',visita=f'{x.cartao}-{visitas[x.cartao]}',rastro=aberta[x.cartao],t_ms=x.t_ms))
        elif x.cartao not in aberta:
            avisos['saída sem entrada lida']+=1
        else:
            saidas.append(Saida(t_ms=x.t_ms,rastro_entrada=aberta.pop(x.cartao),rastro_saida=x.pulseira and rastro_de(usos,x.pulseira,x.t_ms)))
    avisos['visita sem saída lida']+=len(aberta)
    return entradas,saidas,usos

def rastro_de(usos,pulseira,t):
    """Pulseira e número do uso. Uso 0: ela apareceu sem ter sido lida na entrada."""
    return f'm{pulseira}-{sum(u<=t for u in usos[pulseira])}'

def montar(eventos,c):
    """eventos: Peso, Quadro, Leitor e Operador, em qualquer ordem. c: campanha, que diz o produto de cada marcador."""
    eventos=sorted(eventos,key=lambda e:e.t_ms); avisos=Counter()
    de=lambda tipo:[e for e in eventos if e.tipo==tipo]
    leituras=defaultdict(list)
    for p in de('peso'):
        leituras[p.zona].append(p)
    variacoes=defaultdict(list,{z:mudancas(v) for z,v in leituras.items()})
    entradas,saidas,usos=_leitores(de('leitor'),avisos)
    operador=de('operador')
    referencias,ocupada=_referencias([m for m in operador if m.acao!='marco'],variacoes,c,avisos)
    em_pesagem=lambda z,t:any(a<=t<=b for a,b in ocupada[z])
    quadros=de('quadro'); instantes=[q.t_ms for q in quadros]
    for nome,xs in (('câmera',quadros),*((f'balança {z}',v) for z,v in sorted(leituras.items()))):
        avisos[f'interrupção de {nome}']+=sum(b.t_ms-a.t_ms>LACUNA_MS for a,b in zip(xs,xs[1:]))

    gestos=[]
    for m in movimentos(quadros):
        sku=c.marcadores.get(m['codigo'])
        avisos['embalagem com marcador fora da campanha']+=sku is None
        g=next((g for g in reversed(gestos) if g['zona']==m['zona'] and m['t']-g['t']<MESMO_GESTO_MS),None)
        if g is None:
            g=dict(zona=m['zona'],t=m['t'],fim=m['fim'],vistos=set()); gestos.append(g)
        g['fim']=max(g['fim'],m['fim']); g['vistos'].add((sku,m['acao']))
    # Par por zona e horário, do mais próximo ao mais distante. Sem par, o outro sinal fica nulo.
    pesos=[v|dict(zona=z) for z,vs in variacoes.items() for v in vs if not em_pesagem(z,v['inicio'])]
    pares=sorted((abs(g['t']-p['inicio']),p['inicio'],i,j) for i,p in enumerate(pesos) for j,g in enumerate(gestos)
                 if p['zona']==g['zona'] and abs(g['t']-p['inicio'])<=PROCURA_MS)
    gesto_de,usados={},set()
    for *_,i,j in pares:
        if i not in gesto_de and j not in usados:
            gesto_de[i]=j; usados.add(j)
    juntos=[(p,gestos[gesto_de[i]] if i in gesto_de else None) for i,p in enumerate(pesos)]
    juntos+=[(None,g) for j,g in enumerate(gestos) if j not in usados]
    avisos['movimento visto sem variação de peso']+=len(gestos)-len(usados)

    saida=[]
    for p,g in juntos:
        zona=(p or g)['zona']
        t=p['inicio'] if p else g['t']
        fim=max(p['fim'] if p else 0,g['fim'] if g else 0)
        perto=quadros[bisect_left(instantes,t-PRESENCA_MS):bisect_right(instantes,fim+PRESENCA_MS)]
        quem=Counter(m.codigo for q in perto for m in q.pulseiras if m.zona==zona)
        # Duas câmeras (D131): as mesmas pulseiras, menos as que só a câmera auxiliar leu naquele quadro. Uma câmera: nulo.
        principal=len({m.codigo for q in perto for m in q.pulseiras if m.zona==zona and m not in (q.so_auxiliar or ())}) \
            if any(q.so_auxiliar is not None for q in perto) else None
        # Janela larga (D62): mesma câmera, mais tempo antes e depois. Não muda rastro nem pessoas.
        larga=quadros[bisect_left(instantes,t-c.janela_pessoas_ms):bisect_right(instantes,fim+c.janela_pessoas_ms)]
        janela=len({m.codigo for q in larga for m in q.pulseiras if m.zona==zona})
        sku,acao=next(iter(g['vistos'])) if g and len(g['vistos'])==1 else (None,None)
        if sku is None:
            acao=None
        saida.append(dict(
            t_ms=t,disponivel_ms=max([fim]+[q.t_ms for q in perto]),zona=zona,
            rastro=rastro_de(usos,min(quem,key=lambda k:(-quem[k],k)),t) if quem else None,pessoas=len(quem),
            # Um marcador é lido ou não é: não existe confiança intermediária.
            sku_visual=sku,acao=acao,confianca=1.0 if sku else 0.0,
            delta_g=p['delta'] if p else None,desvio_ms=g['t']-p['inicio'] if p and g else None,
            estavel=bool(p and p['estavel']),oclusao=not perto,pessoas_janela=janela,pessoas_principal=principal))
    saida.sort(key=lambda o:(o['t_ms'],o['zona']))
    return dict(observacoes=[Observacao(id=f'o{i:06d}',**o) for i,o in enumerate(saida,1)],
                saidas=saidas,entradas=entradas,referencias=sorted(referencias,key=lambda r:(r.t_ms,r.zona)),
                marcos=[m.t_ms for m in operador if m.acao=='marco'],
                avisos={k:n for k,n in sorted(avisos.items()) if n})
