"""Campanha de calibração (D43): pesos, tolerância, zonas e equipamentos de um ensaio. Sem ela valem os valores de shadow.py."""
from collections import defaultdict
from datetime import date
from math import ceil,sqrt
from statistics import mean,stdev
from typing import Annotated,Literal
from pydantic import Field,model_validator
from domain import Name
from shadow import LAYOUT,WEIGHT,Zone
from .modelos import Fechado,Produto

AMOSTRA_MINIMA=30
ERRO_BALANCA_G=5      # requisito de compra em 14-contrato-s7.md
UNIDADES=range(1,7)   # o mesmo limite de shadow.assess

class Embalagem(Fechado):
    peso_g:int=Field(ge=50,le=10000)
    desvio_padrao_g:float=Field(ge=0,le=200)
    amostra:int=Field(ge=0)

class FreioCamera(Fechado):
    """Quando a parcela de gestos sem pulseira para a regra de atribuir (D87 a D89)."""
    janela_ms:int=Field(ge=60000,le=3600000,description='Quanto tempo antes da hipótese a regra olha')
    minimo:int=Field(ge=1,le=1000,description='Observações com a câmera ligada que a janela precisa ter')
    limite:float=Field(ge=0,le=1,description='Parcela de gestos sem pulseira acima da qual a hipótese vai à revisão')

FREIO_CAMERA=FreioCamera(janela_ms=600000,minimo=1,limite=.02)   # regra 1.5.0 (D109); fictício, até a bancada real medir
FREIO_CAMERA_1_4_0=FreioCamera(janela_ms=600000,minimo=8,limite=.02)   # regra 1.4.0, mantida para comparação (D110)
FREIO_CAMERA_1_3_0=FreioCamera(janela_ms=600000,minimo=8,limite=.05)   # regra 1.3.0, mantida para comparação (D104)

class Equipamento(Fechado):
    id:Name
    tipo:Literal['balanca','camera','leitor_entrada','leitor_saida']
    zona:Zone|None=None

class Campanha(Fechado):
    id:Name
    simulada:bool
    valida_ate:date|None=Field(description='Nula só em campanha simulada')
    produtos:dict[Produto,Embalagem]
    tolerancia_g:int=Field(ge=1,le=200)
    zonas:dict[Zone,list[Produto]]
    peso_padrao_g:int=Field(ge=100,le=20000)
    validade_referencia_ms:int=Field(ge=60000,le=3600000,description='Por quanto tempo uma pesagem do peso padrão corrige a balança')
    tolerancia_pareamento_ms:int=Field(ge=100,le=3000,description='Diferença máxima entre observação e anotação')
    janela_pessoas_ms:int=Field(1500,ge=500,le=10000,description='Quanto antes e depois da variação de peso a câmera procura outra pessoa (D64)')
    freio_camera:FreioCamera|None=Field(None,description='Ausente, valem os valores fictícios da regra (D89)')
    equipamentos:list[Equipamento]=[]
    marcadores:dict[Name,Produto]=Field({},description='Marcador impresso em cada embalagem')

    @model_validator(mode='after')
    def conferir(self):
        if set(self.produtos)!=set(WEIGHT) or set(self.zonas)!=set(LAYOUT):
            raise ValueError('a campanha precisa trazer todos os produtos e todas as zonas')
        if not self.simulada and (self.valida_ate is None or any(p.amostra<AMOSTRA_MINIMA for p in self.produtos.values())):
            raise ValueError(f'campanha real exige validade e {AMOSTRA_MINIMA} embalagens pesadas por produto')
        return self

    @property
    def pesos(self):
        return {k:v.peso_g for k,v in self.produtos.items()}

    def regra(self):
        """Argumentos de shadow.assess."""
        return dict(pesos=self.pesos,tolerancia=self.tolerancia_g,layout=self.zonas)

def tolerancia(produtos):
    """Erro da balança mais três desvios da maior retirada que a regra aceita."""
    return ceil(ERRO_BALANCA_G+3*max(p.desvio_padrao_g for p in produtos.values())*sqrt(UNIDADES[-1]))

def ambiguidades(c):
    """Quantidades de produtos diferentes que a balança não separa."""
    ps=sorted(c.pesos.items())
    return [(a,n,b,m) for i,(a,pa) in enumerate(ps) for b,pb in ps[i+1:] for n in UNIDADES for m in UNIDADES
            if abs(pa*n-pb*m)<=2*c.tolerancia_g]

_COMUM=dict(simulada=True,valida_ate=None,zonas=LAYOUT,peso_padrao_g=2000,validade_referencia_ms=1800000,tolerancia_pareamento_ms=1000)
NOMINAL=Campanha(id='nominal',produtos={k:Embalagem(peso_g=v,desvio_padrao_g=0,amostra=0) for k,v in WEIGHT.items()},tolerancia_g=15,**_COMUM)
_ficticias=dict(cafe=Embalagem(peso_g=517,desvio_padrao_g=2,amostra=0),arroz=Embalagem(peso_g=1031,desvio_padrao_g=4,amostra=0))
# Pesos inventados que não são múltiplos de 500 g, com variação entre embalagens.
CAMPANHAS=dict(nominal=NOMINAL,ficticia=Campanha(id='ficticia',produtos=_ficticias,tolerancia_g=tolerancia(_ficticias),**_COMUM))

class Pesagem(Fechado):
    """Uma embalagem pesada à mão no dia de calibração."""
    sku:Produto
    peso_g:Annotated[float,Field(gt=0,le=10000)]

def calibrar(pesagens,id,valida_ate,**campos):
    por=defaultdict(list)
    for p in pesagens:
        por[p.sku].append(p.peso_g)
    for sku in WEIGHT:
        if len(por[sku])<AMOSTRA_MINIMA:
            raise ValueError(f'{sku}: {len(por[sku])} embalagens pesadas; são necessárias {AMOSTRA_MINIMA}')
    produtos={k:Embalagem(peso_g=round(mean(v)),desvio_padrao_g=round(stdev(v),2),amostra=len(v)) for k,v in por.items()}
    return Campanha(**_COMUM|dict(id=id,simulada=False,valida_ate=valida_ate,produtos=produtos,tolerancia_g=tolerancia(produtos))|campos)
