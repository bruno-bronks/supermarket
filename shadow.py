"""Análise sem escrita. Todas as constantes representam uma bancada fictícia."""
from collections import defaultdict
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from domain import SKU, Action, Name

Zone = Literal['A','B','M','padaria']
WEIGHT = {'cafe':500,'arroz':1000}
LAYOUT = {'A':['cafe'],'B':['arroz'],'M':['cafe','arroz'],'padaria':[]}

class Sample(BaseModel):
    model_config = ConfigDict(strict=True,extra='forbid')
    zona: Zone
    pessoas: int = Field(ge=0,le=100)
    sku_visual: SKU | None
    acao: Action | None
    confianca: float = Field(ge=0,le=1)
    delta_g: int | None = Field(ge=-100000,le=100000)
    desvio_ms: int | None
    estavel: bool
    oclusao: bool

def assess(x:Sample,pesos=WEIGHT,tolerancia=15,layout=LAYOUT):
    """Pesos, tolerância e zonas podem vir de uma campanha de calibração (D43); o padrão é fictício."""
    reasons=[]
    if x.pessoas!=1 or x.oclusao:
        reasons.append('atribuição incerta')
    if x.desvio_ms is None or abs(x.desvio_ms)>500:
        reasons.append('sincronia insuficiente')
    if not x.estavel or x.delta_g is None:
        reasons.append('peso indisponível ou instável')
    if x.confianca<.95 or not x.acao or not x.sku_visual:
        reasons.append('visão inconclusiva')
    candidates=[]
    if not layout[x.zona]:
        reasons.append('peso variável fora do escopo')
    elif x.delta_g is not None:
        candidates=[(sku,n) for sku in layout[x.zona] for n in range(1,7)
                    if abs(abs(x.delta_g)-pesos[sku]*n)<=tolerancia]
        if len(candidates)!=1:
            reasons.append('peso ambíguo' if candidates else 'peso incompatível')
        elif candidates[0][0]!=x.sku_visual:
            reasons.append('produto incompatível')
        if x.acao!=('pegar' if x.delta_g<0 else 'devolver'):
            reasons.append('sentido divergente')
    return dict(status='revisao' if reasons else 'hipotese',motivos=reasons,
                unidades=None if reasons else candidates[0][1],altera_carrinho=False)

class Stay(BaseModel):
    model_config = ConfigDict(strict=True,extra='forbid')
    visita: Name
    zona: Zone
    inicio: int = Field(ge=0,lt=86400)
    fim: int = Field(gt=0,le=86400)

    @model_validator(mode='after')
    def check_interval(self):
        if self.fim<=self.inicio:
            raise ValueError('intervalo inválido')
        return self

def summarize(rows):
    by_visit=defaultdict(list)
    totals=defaultdict(list)
    for x in rows:
        by_visit[x.zona,x.visita].append((x.inicio,x.fim))
    for (zone,_),intervals in by_visit.items():
        end=duration=0
        for a,b in sorted(intervals):
            duration+=max(0,b-max(a,end))
            end=max(end,b)
        totals[zone].append(duration)
    return {k:dict(visitas=len(v),pessoa_segundos=sum(v),media_s=round(sum(v)/len(v),2))
            for k,v in totals.items()}
