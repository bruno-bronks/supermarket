"""Câmera virtual (contrato 19): cada quadro do simulador vira imagem sintética e passa pelo leitor de marcadores.

A captura recebe o que o leitor entregou, como receberia de uma câmera real. Nenhuma imagem é gravada (D76).
Imagens idênticas, com os mesmos objetos e o mesmo ruído, são lidas uma vez: o resultado é o mesmo (D83).
Com condições (contrato 21), a imagem ganha luz, sombra, mão, reflexo, impressão, ruído e lente do perfil escolhido."""
from . import cena_sintetica as cs,marcadores as mk

PADRAO=dict(resolucao='1080p',exposicao_ms=0.0,lado_pulseira_mm=40.0,lado_embalagem_mm=50.0)
PULSEIRAS=[f'P{i:02d}' for i in range(41)]

def _assinatura(objetos):
    return tuple(sorted(tuple(sorted((k,round(v,6) if isinstance(v,float) else v) for k,v in o.items())) for o in objetos))

def diferenca(cena,lido):
    """O que a leitura perdeu ou trocou em relação à cena de um quadro."""
    e={m.codigo:(m.zona,m.lugar) for m in cena.embalagens}
    l={m.codigo:(m.zona,m.lugar) for m in lido.embalagens} if lido else {}
    pc={(m.codigo,m.zona) for m in cena.pulseiras}
    pl={(m.codigo,m.zona) for m in lido.pulseiras} if lido else set()
    return dict(embalagens_perdidas=len(e.keys()-l.keys()),lugar_trocado=sum(1 for c in e.keys()&l.keys() if e[c]!=l[c]),
                embalagens_a_mais=len(l.keys()-e.keys()),pulseiras_perdidas=len(pc-pl),pulseiras_a_mais=len(pl-pc))

def ler(eventos,semente,resolucao=PADRAO['resolucao'],exposicao_ms=PADRAO['exposicao_ms'],
        lado_pulseira_mm=PADRAO['lado_pulseira_mm'],lado_embalagem_mm=PADRAO['lado_embalagem_mm'],familia=None,condicoes='ideal'):
    """(eventos com os quadros lidos no lugar dos da cena, resumo para captura.json). Quadro recusado pelo leitor some, como numa câmera real.
    condicoes: perfil de cena_sintetica.PERFIS; ideal desenha e grava como antes do contrato 21 (D94)."""
    familia=familia or mk.FAMILIA
    cond=cs.perfil(condicoes)
    if resolucao not in cs.RESOLUCOES:
        raise ValueError(f'Resolução desconhecida: {resolucao}')
    w,h=cs.RESOLUCOES[resolucao]
    # A vista declara os tamanhos impressos (D80).
    vista=cs.vista_padrao(familia,w).model_copy(update=dict(lado_embalagem_mm=lado_embalagem_mm,lado_pulseira_mm=lado_pulseira_mm))
    camera=cs.Camera(vista,w,h)
    quadros=[e for e in eventos if e.tipo=='quadro']
    tabela=mk.montar_tabela(familia,sorted({m.codigo for e in quadros for m in e.embalagens}),PULSEIRAS)
    leitor=mk.Leitor(vista,tabela); leitor.calibrar(cs.desenhar(camera,[],0,cond))   # calibrada na imagem com a lente e a impressão do perfil
    lados=dict(embalagem=lado_embalagem_mm,pulseira=lado_pulseira_mm)
    saida,memoria,sem_vaga,recusados,diferentes,errados=[],{},0,0,0,0
    soma=dict.fromkeys(('embalagens_perdidas','lugar_trocado','embalagens_a_mais','pulseiras_perdidas','pulseiras_a_mais'),0)
    for i,e in enumerate(eventos):
        if e.tipo!='quadro':
            saida.append(e); continue
        objetos,s=cs.leiaute(e,vista,tabela,semente,exposicao_ms,lados); sem_vaga+=s
        brilho=1.0
        if cond:
            objetos=cs.condicionar(objetos,cond,semente,e.t_ms); brilho=cs.sortear_brilho(cond,semente,e.t_ms)
        chave=(_assinatura(objetos),i%8,brilho)
        if chave not in memoria:
            memoria[chave]=leitor.ler(cs.desenhar(camera,objetos,i,cond,brilho),0)
        q=memoria[chave]
        d=diferenca(e,q)
        if cond:   # D97: código lido que não estava na cena
            errados+=d['embalagens_a_mais']+len({m.codigo for m in q.pulseiras}-{m.codigo for m in e.pulseiras} if q else set())
        for k,n in d.items():
            soma[k]+=n
        diferentes+=any(d.values())
        if q is None:
            recusados+=1; continue
        saida.append(q.model_copy(update=dict(t_ms=e.t_ms)))
    resumo=dict(tipo='virtual',familia=familia,resolucao=resolucao,exposicao_ms=exposicao_ms,lado_pulseira_mm=lado_pulseira_mm,
                lado_embalagem_mm=lado_embalagem_mm,quadros=len(quadros),imagens_lidas=len(memoria),recusados=recusados,
                sem_lugar_no_desenho=sem_vaga,desconhecidos=leitor.desconhecidos,quadros_diferentes=diferentes,**soma)
    if cond:   # com ideal, captura.json fica como antes (D97)
        resumo|=dict(condicoes=condicoes,codigos_errados=errados)
    return saida,resumo
