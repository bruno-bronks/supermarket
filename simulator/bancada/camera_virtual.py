"""Câmera virtual (contrato 19): cada quadro do simulador vira imagem sintética e passa pelo leitor de marcadores.

A captura recebe o que o leitor entregou, como receberia de uma câmera real. Nenhuma imagem é gravada (D76).
Imagens idênticas, com os mesmos objetos e o mesmo ruído, são lidas uma vez: o resultado é o mesmo (D83).
Com condições (contrato 21), a imagem ganha luz, sombra, mão, reflexo, impressão, ruído e lente do perfil escolhido.
Com cameras=2 (contrato 25), uma segunda câmera, inclinada e do lado do corredor, lê a mesma cena, e as leituras se juntam
por quadro antes da captura (D123)."""
from math import atan2
from . import cena_sintetica as cs,marcadores as mk
from .modelos import MarcaPulseira,Ponto,Quadro

PADRAO=dict(resolucao='1080p',exposicao_ms=0.0,lado_pulseira_mm=40.0,lado_embalagem_mm=50.0)
PULSEIRAS=[f'P{i:02d}' for i in range(41)]
# Câmera 2 (D124): ponto logo abaixo da lente (y), altura, ponto da prateleira para onde mira e largura vista. Valores fictícios.
SEGUNDA=dict(y_mm=500.0,altura_mm=1200.0,mira_y_mm=-100.0,cobertura_mm=1500.0)
COBRE_NAS_DUAS=.5   # D125: chance de a câmera 2 repetir a cobertura da mão da câmera 1
CAMPOS=('embalagens_perdidas','lugar_trocado','embalagens_a_mais','pulseiras_perdidas','pulseiras_a_mais')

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

def juntar(q1,q2):
    """(quadro junto, pulseiras que só a câmera 2 leu, embalagens em desencontro) (D123).
    Pulseira lida por qualquer câmera entra; embalagem lida pelas duas em zona ou lugar diferente fica com a leitura da câmera 1.
    Quadro recusado por uma câmera usa o da outra; recusado pelas duas, some.
    O quadro junto marca em so_auxiliar as pulseiras que a câmera 1 não leu (D131)."""
    if q1 is None or q2 is None:
        if q1 is None and q2 is None:
            return None,0,0
        if q1 is None:
            return q2.model_copy(update=dict(so_auxiliar=list(q2.pulseiras))),len(q2.pulseiras),0
        return q1.model_copy(update=dict(so_auxiliar=[])),0,0
    emb={m.codigo:m for m in q1.embalagens}; desencontros=0
    for m in q2.embalagens:
        if m.codigo not in emb:
            emb[m.codigo]=m
        elif (emb[m.codigo].zona,emb[m.codigo].lugar)!=(m.zona,m.lugar):
            desencontros+=1
    p1={(m.codigo,m.zona) for m in q1.pulseiras}; p2={(m.codigo,m.zona) for m in q2.pulseiras}
    return (Quadro(tipo='quadro',t_ms=q1.t_ms,embalagens=[emb[c] for c in sorted(emb)],
                   pulseiras=[MarcaPulseira(codigo=c,zona=z) for c,z in sorted(p1|p2)],
                   so_auxiliar=[MarcaPulseira(codigo=c,zona=z) for c,z in sorted(p2-p1)]),len(p2-p1),desencontros)

class _Conta:
    """Diferenças entre o que a câmera leu e a cena, somadas nos quadros."""
    def __init__(self,cond):
        self.cond,self.soma,self.recusados,self.diferentes,self.errados=cond,dict.fromkeys(CAMPOS,0),0,0,0

    def __call__(self,cena,q):
        d=diferenca(cena,q)
        if self.cond:   # D97: código lido que não estava na cena
            self.errados+=d['embalagens_a_mais']+len({m.codigo for m in q.pulseiras}-{m.codigo for m in cena.pulseiras} if q else set())
        for k,n in d.items():
            self.soma[k]+=n
        self.diferentes+=any(d.values()); self.recusados+=q is None

class _Olho:
    """Uma câmera: vista, desenho, leitor calibrado e memória das imagens já lidas."""
    def __init__(self,vista,camera,tabela,cond):
        self.camera,self.cond,self.memoria=camera,cond,{}
        self.leitor=mk.Leitor(vista,tabela); self.leitor.calibrar(cs.desenhar(camera,[],0,cond))   # com a lente e a impressão do perfil
        self.conta=_Conta(cond)

    def ler(self,cena,objetos,i,brilho):
        chave=(_assinatura(objetos),i%8,brilho)
        if chave not in self.memoria:
            self.memoria[chave]=self.leitor.ler(cs.desenhar(self.camera,objetos,i,self.cond,brilho),0)
        q=self.memoria[chave]; self.conta(cena,q)
        return q

    def resumo(self):
        r=dict(imagens_lidas=len(self.memoria),recusados=self.conta.recusados,desconhecidos=self.leitor.desconhecidos,
               quadros_diferentes=self.conta.diferentes,**self.conta.soma)
        return r|(dict(codigos_errados=self.conta.errados) if self.cond else {})

def vista_segunda(vista,segunda=None):
    """(vista, inclinação) da câmera 2: a vista da câmera 1 com outro ponto sob a lente e outra altura."""
    s=SEGUNDA|(segunda or {})
    v=vista.model_copy(update=dict(camera_sobre=Ponto(x=vista.camera_sobre.x,y=s['y_mm']),altura_camera_mm=s['altura_mm']))
    return v,atan2(s['y_mm']-s['mira_y_mm'],s['altura_mm'])

def ler(eventos,semente,resolucao=PADRAO['resolucao'],exposicao_ms=PADRAO['exposicao_ms'],
        lado_pulseira_mm=PADRAO['lado_pulseira_mm'],lado_embalagem_mm=PADRAO['lado_embalagem_mm'],familia=None,condicoes='ideal',
        cameras=1,cobre_nas_duas=COBRE_NAS_DUAS,segunda=None):
    """(eventos com os quadros lidos no lugar dos da cena, resumo para captura.json). Quadro recusado pelo leitor some, como numa câmera real.
    condicoes: perfil de cena_sintetica.PERFIS; ideal desenha e grava como antes do contrato 21 (D94).
    cameras: 1, como antes do contrato 25 (D122), ou 2; cobre_nas_duas e segunda (campos de SEGUNDA) só valem com 2."""
    familia=familia or mk.FAMILIA
    cond=cs.perfil(condicoes)
    if resolucao not in cs.RESOLUCOES:
        raise ValueError(f'Resolução desconhecida: {resolucao}')
    if cameras not in (1,2):
        raise ValueError(f'Câmeras: 1 ou 2, não {cameras}')
    if not 0<=cobre_nas_duas<=1:
        raise ValueError('cobre_nas_duas fica entre 0 e 1')
    w,h=cs.RESOLUCOES[resolucao]
    # A vista declara os tamanhos impressos (D80).
    vista=cs.vista_padrao(familia,w).model_copy(update=dict(lado_embalagem_mm=lado_embalagem_mm,lado_pulseira_mm=lado_pulseira_mm))
    quadros=[e for e in eventos if e.tipo=='quadro']
    tabela=mk.montar_tabela(familia,sorted({m.codigo for e in quadros for m in e.embalagens}),PULSEIRAS)
    olho=_Olho(vista,cs.Camera(vista,w,h),tabela,cond); olho2=None
    if cameras==2:
        v2,inclinacao=vista_segunda(vista,segunda)
        olho2=_Olho(v2,cs.Camera(v2,w,h,(SEGUNDA|(segunda or {}))['cobertura_mm'],inclinacao),tabela,cond)
    lados=dict(embalagem=lado_embalagem_mm,pulseira=lado_pulseira_mm)
    saida,sem_vaga=[],0; junta=_Conta(cond); so_segunda=desencontros=0
    for i,e in enumerate(eventos):
        if e.tipo!='quadro':
            saida.append(e); continue
        cena,s=cs.leiaute(e,vista,tabela,semente,exposicao_ms,lados); sem_vaga+=s   # a mesma cena para as duas câmeras
        objetos=cena; brilho=1.0
        if cond:
            objetos=cs.condicionar(cena,cond,semente,e.t_ms); brilho=cs.sortear_brilho(cond,semente,e.t_ms)
        q=olho.ler(e,objetos,i,brilho)
        if olho2:
            objetos2=cs.condicionar(cena,cond,semente,e.t_ms,2,cobre_nas_duas) if cond else cena
            q,n,d=juntar(q,olho2.ler(e,objetos2,i,brilho)); so_segunda+=n; desencontros+=d
            junta(e,q)
        if q is None:
            continue
        saida.append(q.model_copy(update=dict(t_ms=e.t_ms)))
    um=olho.resumo()
    if olho2:
        dois=olho2.resumo()
        geral=dict(imagens_lidas=um['imagens_lidas']+dois['imagens_lidas'],recusados=junta.recusados,
                   desconhecidos=um['desconhecidos']+dois['desconhecidos'],quadros_diferentes=junta.diferentes,**junta.soma)
    else:
        geral={k:v for k,v in um.items() if k!='codigos_errados'}
    resumo=dict(tipo='virtual',familia=familia,resolucao=resolucao,exposicao_ms=exposicao_ms,lado_pulseira_mm=lado_pulseira_mm,
                lado_embalagem_mm=lado_embalagem_mm,quadros=len(quadros),imagens_lidas=geral['imagens_lidas'],recusados=geral['recusados'],
                sem_lugar_no_desenho=sem_vaga,desconhecidos=geral['desconhecidos'],quadros_diferentes=geral['quadros_diferentes'],
                **{k:geral[k] for k in CAMPOS})
    if cond:   # com ideal, captura.json fica como antes (D97)
        resumo|=dict(condicoes=condicoes,codigos_errados=junta.errados if olho2 else um['codigos_errados'])
    if olho2:   # D128
        resumo|=dict(cameras=2,cobre_nas_duas=cobre_nas_duas,segunda=SEGUNDA|(segunda or {}),camera_1=um,camera_2=dois,
                     pulseiras_so_camera_2=so_segunda,desencontros=desencontros)
    return saida,resumo
