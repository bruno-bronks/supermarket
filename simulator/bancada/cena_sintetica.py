"""Imagens sintéticas para testar o leitor de marcadores sem câmera (contrato 18).

Câmera ideal, de cima, sem distorção de lente. Luz, brilho de embalagem e impressão reais não estão aqui:
o resultado mede o programa, não a câmera."""
from functools import lru_cache
from math import ceil,cos,pi,radians,sin
import cv2
import numpy as np
from ..motor import gerador
from .marcadores import dicionario
from .modelos import Ancora,Ponto,Retangulo,Vista,ZonaVista

COBERTURA_MM=1500            # largura da prateleira vista pela câmera (especificação dos equipamentos)
PRETO,BRANCO,PELE=40,220,100 # tinta, papel e mão, em tons de cinza
RUIDO=3                      # desvio do ruído do sensor
VELOCIDADE_MM_S=1000         # mão em movimento, para o borrão
MAO_MM=(150,220)             # altura da mão e da pulseira acima da prateleira
RESOLUCOES={'1080p':(1920,1080),'4K':(3840,2160)}

def vista_padrao(familia,largura=1920):
    """Montagem fictícia: câmera a 1,2 m, três zonas de 40 cm, âncoras nos cantos da prateleira."""
    zonas={}
    for nome,c in (('A',-400),('M',0),('B',400)):
        zonas[nome]=ZonaVista(alcance=Retangulo(x0=c-200,x1=c+200,y0=-400,y1=400),
                              prateleira=Retangulo(x0=c-190,x1=c+190,y0=-390,y1=-30))
    # Nos cantos da faixa da prateleira, longe da borda da imagem: o detector recusa marcador colado nela.
    cantos=((-690,-360),(690,-360),(690,-20),(-690,-20))
    return Vista(familia=familia,altura_camera_mm=1200,camera_sobre=Ponto(x=0,y=0),
                 ancoras=[Ancora(numero=i,centro=Ponto(x=x,y=y)) for i,(x,y) in enumerate(cantos)],
                 lado_ancora_mm=60,lado_embalagem_mm=50,lado_pulseira_mm=40,zonas=zonas,
                 tolerancia_px=4*largura/1920)

class Camera:
    def __init__(self,vista,largura,altura,cobertura_mm=COBERTURA_MM):
        self.vista,self.largura,self.altura=vista,largura,altura
        self.f=largura*vista.altura_camera_mm/cobertura_mm
        self.c=np.array([(largura-1)/2,(altura-1)/2])

    def projetar(self,p):
        """Pontos (n, 3) em mm, z para cima a partir da prateleira → pixels (n, 2)."""
        c0=np.array([self.vista.camera_sobre.x,self.vista.camera_sobre.y])
        d=self.vista.altura_camera_mm-p[:,2]
        return self.c+self.f*(p[:,:2]-c0)/d[:,None]

    def mm_por_px(self,z):
        return (self.vista.altura_camera_mm-z)/self.f

def girar(guinada,inclinacao,eixo):
    """Matriz de rotação: inclina em torno de um eixo do plano, depois gira em torno da vertical."""
    r,_=cv2.Rodrigues(np.array([cos(eixo),sin(eixo),0.0])*inclinacao)
    g=np.array([[cos(guinada),-sin(guinada),0],[sin(guinada),cos(guinada),0],[0,0,1]])
    return g@r

def cantos_3d(x,y,z,lado_total,guinada=0.0,inclinacao=0.0,eixo=0.0):
    h=lado_total/2
    local=np.array([[-h,-h,0],[h,-h,0],[h,h,0],[-h,h,0]],float)
    return np.array([x,y,z])+local@girar(guinada,inclinacao,eixo).T

def lado_total(familia,lado):
    """Lado com a margem branca de uma célula, a partir do lado do quadrado preto."""
    n=dicionario(familia).markerSize
    return lado*(n+4)/(n+2)

@lru_cache(maxsize=4096)
def _imagem(familia,numero,celula):
    d=dicionario(familia); n=d.markerSize+2
    m=cv2.aruco.generateImageMarker(d,numero,n*celula)
    m=cv2.copyMakeBorder(m,celula,celula,celula,celula,cv2.BORDER_CONSTANT,value=255)
    return (m.astype(np.float32)/255*(BRANCO-PRETO)+PRETO)

def colar(tela,familia,numero,quad,borrao=(0.0,0.0),cobrir=0.0,cobrir_lado=0):
    """Desenha um marcador com margem nos quatro pontos quad (pixels, sentido horário a partir do canto superior esquerdo)."""
    a,b=np.floor(quad.min(0)).astype(int)-2,np.ceil(quad.max(0)).astype(int)+2
    comprimento,angulo=borrao
    folga=int(ceil(comprimento))+1
    x0,y0=max(a[0]-folga,0),max(a[1]-folga,0)
    x1,y1=min(b[0]+folga,tela.shape[1]),min(b[1]+folga,tela.shape[0])
    if x0>=x1 or y0>=y1:
        return
    lado_px=float(np.linalg.norm(quad[1]-quad[0]))
    n=dicionario(familia).markerSize+4
    src=_imagem(familia,numero,max(4,int(ceil(lado_px/n*1.5))))
    s=src.shape[0]-1
    m=cv2.getPerspectiveTransform(np.float32([[0,0],[s,0],[s,s],[0,s]]),np.float32(quad-[x0,y0]))
    w,h=x1-x0,y1-y0
    marca=cv2.warpPerspective(src,m,(w,h),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=0)
    alfa=cv2.warpPerspective(np.ones_like(src),m,(w,h),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=0)
    roi=tela[y0:y1,x0:x1]
    roi[:]=roi*(1-alfa)+marca*alfa
    if cobrir>0:
        q=np.roll(quad,-cobrir_lado,axis=0)-[x0,y0]
        poligono=np.array([q[0],q[1],q[1]+(q[2]-q[1])*cobrir,q[0]+(q[3]-q[0])*cobrir])
        cv2.fillPoly(roi,[np.round(poligono*16).astype(np.int32)],PELE,cv2.LINE_AA,shift=4)
    if comprimento>=1:
        k=int(ceil(comprimento))|1
        nucleo=np.zeros((k,k),np.float32); c=(k-1)/2
        dx,dy=cos(angulo)*(comprimento-1)/2,sin(angulo)*(comprimento-1)/2
        cv2.line(nucleo,(round((c-dx)*16),round((c-dy)*16)),(round((c+dx)*16),round((c+dy)*16)),1.0,1,cv2.LINE_AA,shift=4)
        nucleo/=nucleo.sum()
        roi[:]=cv2.filter2D(roi,-1,nucleo,borderType=cv2.BORDER_REPLICATE)

@lru_cache(maxsize=8)
def fundo(largura,altura,semente=0):
    """Prateleira cinza com textura leve; as zonas ficam um pouco mais escuras."""
    r=np.random.default_rng(semente)
    textura=cv2.GaussianBlur(r.normal(0,6,(altura,largura)).astype(np.float32),(0,0),3)
    gradiente=np.linspace(-8,8,largura,dtype=np.float32)[None,:]
    return np.clip(150+textura+gradiente,0,255).astype(np.float32)

@lru_cache(maxsize=8)
def _ruidos(largura,altura):
    r=np.random.default_rng(7)
    return [r.normal(0,RUIDO,(altura,largura)).astype(np.float32) for _ in range(8)]

def revelar(tela,i):
    return np.clip(tela+_ruidos(tela.shape[1],tela.shape[0])[i%8],0,255).astype(np.uint8)

def desenhar(camera,objetos,i=0):
    """Imagem em tons de cinza com as âncoras e os objetos: dict(numero, x, y, z, lado, guinada, inclinacao, eixo, borrao_ms, cobrir)."""
    v=camera.vista; tela=fundo(camera.largura,camera.altura).copy()
    total=lambda lado:lado_total(v.familia,lado)
    for a in v.ancoras:
        colar(tela,v.familia,a.numero,camera.projetar(cantos_3d(a.centro.x,a.centro.y,0,total(v.lado_ancora_mm))))
    for o in objetos:
        q=camera.projetar(cantos_3d(o['x'],o['y'],o['z'],total(o['lado']),o.get('guinada',0),o.get('inclinacao',0),o.get('eixo',0)))
        px=VELOCIDADE_MM_S*o.get('borrao_ms',0)/1000/camera.mm_por_px(o['z'])
        colar(tela,v.familia,o['numero'],q,(px,o.get('angulo',0)),o.get('cobrir',0),o.get('cobrir_lado',0))
    return revelar(tela,i)

def _vagas(r,nx,ny):
    return [(r.x0+(r.x1-r.x0)*(i+.5)/nx,r.y0+(r.y1-r.y0)*(j+.5)/ny) for j in range(ny) for i in range(nx)]

def vagas(vista):
    """Lugares sem sobreposição: 4 × 4 na prateleira e 3 × 3 na faixa da mão, por zona."""
    saida={}
    for nome,z in vista.zonas.items():
        p=z.prateleira; a=z.alcance; c=(a.x0+a.x1)/2
        saida[nome]=dict(prateleira=_vagas(Retangulo(x0=p.x0+10,x1=p.x1-10,y0=p.y0+10,y1=p.y1-10),4,4),
                         mao=_vagas(Retangulo(x0=c-195,x1=c+195,y0=20,y1=320),3,3))
    return saida

def objeto(semente,codigo,numero,lugar,x,y,lado,exposicao_ms=0.0):
    """Altura, giro e inclinação fixos por código, para a cena não mudar a cada quadro."""
    r=gerador(semente,f'marcador:{codigo}:{lugar}')
    if lugar=='prateleira':
        return dict(numero=numero,x=x,y=y,z=0.0,lado=lado,guinada=radians(r.uniform(-20,20)),inclinacao=radians(r.uniform(0,5)),eixo=r.uniform(0,2*pi))
    return dict(numero=numero,x=x,y=y,z=r.uniform(*MAO_MM),lado=lado,guinada=radians(r.uniform(-25,25)),inclinacao=radians(r.uniform(0,30)),
                eixo=r.uniform(0,2*pi),borrao_ms=exposicao_ms,angulo=r.uniform(0,2*pi))

def leiaute(quadro,vista,tabela,semente=0,exposicao_ms=0.0,lados=None):
    """Objetos de um quadro do simulador. Devolve (objetos, sem_vaga): o que não coube não é desenhado."""
    lados=lados or dict(embalagem=vista.lado_embalagem_mm,pulseira=vista.lado_pulseira_mm)
    livres={z:{k:list(range(len(v))) for k,v in d.items()} for z,d in vagas(vista).items()}
    todas=vagas(vista); objetos=[]; sem_vaga=0
    itens=[(m.zona,m.lugar,m.codigo,tabela.embalagens[m.codigo],'embalagem') for m in quadro.embalagens]
    itens+=[(m.zona,'mao',m.codigo,tabela.pulseiras[m.codigo],'pulseira') for m in quadro.pulseiras]
    for zona,lugar,codigo,numero,tipo in sorted(itens,key=lambda x:(x[0],x[1],x[2])):
        disponiveis=livres[zona][lugar]
        if not disponiveis:
            sem_vaga+=1
            continue
        preferida=gerador(semente,f'vaga:{codigo}').randrange(len(todas[zona][lugar]))
        vaga=min(disponiveis,key=lambda i:(i-preferida)%len(todas[zona][lugar]))
        disponiveis.remove(vaga)
        x,y=todas[zona][lugar][vaga]
        objetos.append(objeto(semente,codigo,numero,lugar,x,y,lados[tipo],exposicao_ms if lugar=='mao' else 0.0))
    return objetos,sem_vaga
