"""Formato dos arquivos da bancada, o mesmo para a virtual e a real. Schemas em contracts/bancada/."""
from typing import Annotated,Literal
from pydantic import BaseModel,ConfigDict,Field,RootModel
from domain import Action,Name
from shadow import Sample,Zone

Instante=Annotated[int,Field(ge=0)]
Produto=Literal['cafe','arroz']

class Fechado(BaseModel):
    model_config=ConfigDict(strict=True,extra='forbid')

class Observacao(Sample):
    """O que câmera e balança informaram. Nenhum campo identifica a visita verdadeira."""
    id:Name
    t_ms:Instante=Field(description='Peso estável, no relógio da balança')
    disponivel_ms:Instante=Field(description='Quando a observação ficou pronta para a previsão')
    rastro:Name|None=Field(description='Rastro anônimo da câmera; nulo se ela não viu ninguém')

class Entrada(Fechado):
    """Quem anota registra, na entrada, qual rastro a câmera deu à visita."""
    tipo:Literal['entrada']
    visita:Name
    rastro:Name
    t_ms:Instante

class Interacao(Fechado):
    tipo:Literal['interacao']
    visita:Name
    t_ms:Instante
    zona:Zone
    sku:Produto
    acao:Action
    unidades:int=Field(ge=1,le=20)

class Anotacao(RootModel):
    root:Annotated[Entrada|Interacao,Field(discriminator='tipo')]

class Saida(Fechado):
    """Leitura na saída: a visita se identifica de novo. Não traz a visita, para a previsão não receber a resposta."""
    t_ms:Instante
    rastro_entrada:Name=Field(description='Rastro que a câmera deu a esta identificação na entrada')
    rastro_saida:Name|None=Field(description='Rastro visto na saída; nulo se a leitura falhou')

class Previsao(Fechado):
    id:Name
    t_ms:Instante
    previsto_ms:Instante
    zona:Zone
    rastro:Name|None
    status:Literal['hipotese','revisao']
    motivos:list[str]
    sku:Produto|None
    acao:Action|None
    unidades:int|None
