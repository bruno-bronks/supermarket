"""Caminhos em grade de 0,25 m, com gôndolas dilatadas em 0,30 m. Custos inteiros e empates fixos."""
import heapq
from math import hypot

PASSO_M=.25
RAIO_M=.30
VIZINHOS=[(dx,dz,14 if dx and dz else 10) for dx in (-1,0,1) for dz in (-1,0,1) if dx or dz]

class Grade:
    def __init__(self,planta):
        self.planta=planta
        self.nx=round(planta['largura']/PASSO_M)
        self.nz=round(planta['profundidade']/PASSO_M)
        self.livres={(i,j) for i in range(self.nx+1) for j in range(self.nz+1) if self.cabe(i*PASSO_M,j*PASSO_M)}
        self.cache={}

    def cabe(self,x,z):
        p=self.planta
        return (RAIO_M<=x<=p['largura']-RAIO_M and RAIO_M<=z<=p['profundidade']-RAIO_M and
                all(abs(x-g['centro'][0])>=g['largura']/2+RAIO_M or abs(z-g['centro'][1])>=g['profundidade']/2+RAIO_M
                    for g in p['gondolas']))

    def no(self,xz):
        n=(round(xz[0]/PASSO_M),round(xz[1]/PASSO_M))
        if n not in self.livres:
            raise ValueError(f'Posição {xz} ocupada ou fora da planta')
        return n

    def caminho(self,de,ate):
        """Pontos [x,z] das curvas, inclusive as pontas."""
        a,b=self.no(de),self.no(ate)
        if (a,b) not in self.cache:
            self.cache[a,b]=self._buscar(a,b)
        return self.cache[a,b]

    def _buscar(self,a,b):
        custo,veio,fila={a:0},{},[(0,a)]
        while fila:
            c,n=heapq.heappop(fila)
            if n==b:
                break
            if c>custo[n]:
                continue
            for dx,dz,w in VIZINHOS:
                m=(n[0]+dx,n[1]+dz)
                # Na diagonal os dois lados precisam estar livres, para não cortar quina.
                if m not in self.livres or (n[0]+dx,n[1]) not in self.livres or (n[0],n[1]+dz) not in self.livres:
                    continue
                if c+w<custo.get(m,1<<60):
                    custo[m]=c+w
                    veio[m]=n
                    heapq.heappush(fila,(c+w,m))
        if b not in custo:
            raise ValueError(f'Sem caminho entre {a} e {b}')
        nos=[b]
        while nos[-1]!=a:
            nos.append(veio[nos[-1]])
        nos.reverse()
        curvas=[n for i,n in enumerate(nos) if i in (0,len(nos)-1) or
                (n[0]-nos[i-1][0],n[1]-nos[i-1][1])!=(nos[i+1][0]-n[0],nos[i+1][1]-n[1])]
        return [[i*PASSO_M,j*PASSO_M] for i,j in curvas]

def distancia(a,b):
    return hypot(b[0]-a[0],b[1]-a[1])
