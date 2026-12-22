"""Leitor de marcadores (contrato 18): imagem → códigos de embalagens e pulseiras, no formato que a captura já lê.

A imagem só existe na memória durante a leitura: nada é gravado nem enviado (D76). Precisa de requirements-bancada.txt."""
import cv2
import numpy as np
from .modelos import MarcaEmbalagem,MarcaPulseira,Quadro,Tabela,Vista

FAMILIAS=dict(apriltag_36h11=cv2.aruco.DICT_APRILTAG_36h11,aruco_4x4_250=cv2.aruco.DICT_4X4_250)
FAMILIA='apriltag_36h11'   # escolhida pelo ensaio sintético, pela regra de D70 (marcadores_ensaio.escolher)
MINIMO_ANCORAS=2           # com menos âncoras visíveis, não dá para saber se a câmera mexeu

def dicionario(familia):
    return cv2.aruco.getPredefinedDictionary(FAMILIAS[familia])

def capacidade(familia):
    return dicionario(familia).bytesList.shape[0]

def detector(familia):
    p=cv2.aruco.DetectorParameters()
    p.cornerRefinementMethod=cv2.aruco.CORNER_REFINE_SUBPIX
    return cv2.aruco.ArucoDetector(dicionario(familia),p)

def detectar(det,imagem):
    """[(número, cantos 4×2 em pixels)], na ordem do detector."""
    cantos,ids,_=det.detectMarkers(imagem)
    return [] if ids is None else [(int(n),c.reshape(4,2).astype(np.float64)) for n,c in zip(ids.ravel(),cantos)]

class Leitor:
    """calibrar uma vez com a prateleira vazia; depois ler cada imagem. ler devolve None quando não pode confiar na vista."""
    def __init__(self,vista:Vista,tabela:Tabela):
        if tabela.familia!=vista.familia:
            raise ValueError(f'A tabela é de {tabela.familia} e a vista, de {vista.familia}')
        self.oque={n:('embalagem',c) for c,n in tabela.embalagens.items()}|{n:('pulseira',c) for c,n in tabela.pulseiras.items()}
        ancoras={a.numero for a in vista.ancoras}
        if ancoras&set(self.oque):
            raise ValueError('Uma âncora tem o número de uma embalagem ou pulseira')
        limite=capacidade(vista.familia)
        if max([*self.oque,*ancoras])>=limite:
            raise ValueError(f'{vista.familia} tem só {limite} marcadores')
        self.vista,self.det=vista,detector(vista.familia)
        self.esperado,self.inversa,self.parado,self.aviso=None,None,None,None
        self.desconhecidos=0

    def calibrar(self,imagem):
        vistos={n:c.mean(0) for n,c in detectar(self.det,imagem)}
        falta=[a.numero for a in self.vista.ancoras if a.numero not in vistos]
        if falta:
            raise ValueError(f'Âncoras não vistas: {falta}')
        mm=np.float32([[a.centro.x,a.centro.y] for a in self.vista.ancoras])
        px=np.float32([vistos[a.numero] for a in self.vista.ancoras])
        self.inversa=np.linalg.inv(cv2.getPerspectiveTransform(mm,px))
        self.esperado={a.numero:vistos[a.numero] for a in self.vista.ancoras}
        self.parado=self.aviso=None

    def situar(self,cantos,lado_mm):
        """(x, y, altura) em mm. Quem está acima da prateleira parece maior e mais longe do ponto sob a lente (D73)."""
        p=cv2.perspectiveTransform(cantos.reshape(-1,1,2),self.inversa).reshape(4,2)
        k=float(np.linalg.norm(p-np.roll(p,1,0),axis=1).max())/lado_mm
        c0=np.array([self.vista.camera_sobre.x,self.vista.camera_sobre.y])
        x,y=c0+(p.mean(0)-c0)/k
        return float(x),float(y),self.vista.altura_camera_mm*(1-1/k),k

    def zona(self,x,y):
        z=self.vista.zonas
        dentro=[n for n,v in z.items() if v.alcance.contem(x,y)]
        if dentro:
            return dentro[0]
        fora=lambda r:max(r.x0-x,0,x-r.x1)**2+max(r.y0-y,0,y-r.y1)**2
        return min(z,key=lambda n:fora(z[n].alcance))

    def ler(self,imagem,t_ms):
        if self.esperado is None:
            raise RuntimeError('Calibre a vista antes de ler')
        if self.parado:
            return None
        achados=detectar(self.det,imagem)
        ancoras=[(n,c.mean(0)) for n,c in achados if n in self.esperado]
        if len(ancoras)<MINIMO_ANCORAS:
            self.aviso='âncoras cobertas'
            return None
        desvio=max(float(np.linalg.norm(p-self.esperado[n])) for n,p in ancoras)
        if desvio>self.vista.tolerancia_px:
            # Fica parado até nova calibração: a captura manda as leituras sem quadro para revisão.
            self.parado=self.aviso=f'câmera fora do lugar: âncora a {desvio:.0f} px'
            return None
        self.aviso=None
        embalagens,pulseiras={},{}
        for n,c in achados:
            if n in self.esperado:
                continue
            if n not in self.oque:
                self.desconhecidos+=1
                continue
            tipo,codigo=self.oque[n]
            x,y,altura,k=self.situar(c,self.vista.lado_embalagem_mm if tipo=='embalagem' else self.vista.lado_pulseira_mm)
            zona=self.zona(x,y)
            if tipo=='embalagem':
                lugar='prateleira' if self.vista.zonas[zona].prateleira.contem(x,y) and altura<=self.vista.altura_mao_mm else 'mao'
                # O mesmo código visto duas vezes (D74): vale o marcador mais de frente para a lente.
                if codigo not in embalagens or k>embalagens[codigo][0]:
                    embalagens[codigo]=(k,zona,lugar)
            elif (codigo,zona) not in pulseiras or k>pulseiras[codigo,zona]:
                pulseiras[codigo,zona]=k
        return Quadro(tipo='quadro',t_ms=t_ms,
                      embalagens=[MarcaEmbalagem(codigo=c,zona=z,lugar=l) for c,(_,z,l) in sorted(embalagens.items())],
                      pulseiras=[MarcaPulseira(codigo=c,zona=z) for c,z in sorted(pulseiras)])

def montar_tabela(familia,embalagens,pulseiras,ancoras=(0,1,2,3)):
    """Números em sequência, depois das âncoras: pulseiras primeiro, porque são poucas e reimpressas."""
    livres=(n for n in range(capacidade(familia)) if n not in ancoras)
    try:
        pul={c:next(livres) for c in pulseiras}
        emb={c:next(livres) for c in embalagens}
    except StopIteration:
        raise ValueError(f'{familia} tem só {capacidade(familia)} marcadores') from None
    return Tabela(familia=familia,embalagens=emb,pulseiras=pul)

def conferir_tabela(tabela,campanha):
    """Problemas entre a tabela impressa e os marcadores da campanha; lista vazia quando batem."""
    problemas=[]
    sem_numero=sorted(set(campanha.marcadores)-set(tabela.embalagens))
    sem_produto=sorted(set(tabela.embalagens)-set(campanha.marcadores))
    if sem_numero:
        problemas.append(f'Na campanha, sem marcador impresso: {", ".join(sem_numero[:10])}')
    if sem_produto:
        problemas.append(f'Impressos, sem produto na campanha: {", ".join(sem_produto[:10])}')
    return problemas

# Ficha para impressão: 300 pontos por polegada, folha A4 em pé.
DPI=300
A4=(2480,3508)
MARGEM=120

def _px(mm):
    return round(mm/25.4*DPI)

def _marcador(familia,numero,lado_mm):
    """Marcador com a margem branca de uma célula; lado_mm é o do quadrado preto."""
    d=dicionario(familia); celulas=d.markerSize+2
    lado=_px(lado_mm); celula=lado/celulas
    img=cv2.aruco.generateImageMarker(d,numero,lado,borderBits=1)
    m=round(celula)
    return cv2.copyMakeBorder(img,m,m,m,m,cv2.BORDER_CONSTANT,value=255)

def ficha(vista,tabela):
    """[(nome do arquivo, imagem)]: âncoras, pulseiras com três cópias (D74) e embalagens com duas, e uma régua de 100 mm por folha."""
    itens=[('ancora',str(a.numero),a.numero,vista.lado_ancora_mm,1) for a in vista.ancoras]
    itens+=[('pulseira',c,n,vista.lado_pulseira_mm,3) for c,n in sorted(tabela.pulseiras.items(),key=lambda x:x[1])]
    itens+=[('embalagem',c,n,vista.lado_embalagem_mm,2) for c,n in sorted(tabela.embalagens.items(),key=lambda x:x[1])]
    folhas,folha,x,y,linha=[],None,MARGEM,MARGEM+120,0
    def nova():
        f=np.full((A4[1],A4[0]),255,np.uint8)
        cv2.line(f,(MARGEM,MARGEM),(MARGEM+_px(100),MARGEM),0,4)
        cv2.putText(f,'100 mm: confira com uma regua antes de usar',(MARGEM,MARGEM+60),cv2.FONT_HERSHEY_SIMPLEX,1.2,0,2)
        return f
    for tipo,codigo,numero,lado,copias in itens:
        m=_marcador(tabela.familia,numero,lado)
        bloco=np.hstack([m]*copias)
        h,w=bloco.shape[0]+70,bloco.shape[1]
        if folha is None:
            folha=nova()
        if x+w>A4[0]-MARGEM:
            x,y,linha=MARGEM,y+linha+30,0
        if y+h>A4[1]-MARGEM:
            folhas.append(folha); folha=nova(); x,y,linha=MARGEM,MARGEM+120,0
        folha[y:y+bloco.shape[0],x:x+w]=bloco
        cv2.putText(folha,f'{tipo} {codigo} #{numero}',(x,y+bloco.shape[0]+50),cv2.FONT_HERSHEY_SIMPLEX,1.0,0,2)
        x+=w+40; linha=max(linha,h)
    if folha is not None:
        folhas.append(folha)
    return [(f'ficha-{i+1:02d}.png',f) for i,f in enumerate(folhas)]
