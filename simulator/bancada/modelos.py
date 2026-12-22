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
    t_ms:Instante=Field(description='Variação de peso, no relógio da balança')
    disponivel_ms:Instante=Field(description='Quando a observação ficou pronta para a previsão')
    rastro:Name|None=Field(description='Rastro anônimo da câmera; nulo se ela não viu ninguém')
    pessoas_janela:int|None=Field(None,ge=0,le=100,description='Pulseiras distintas vistas na zona numa janela maior que a de pessoas; nula se não informada (D62)')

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
    outra_pessoa:bool|None=Field(None,description='Havia outra pessoa ao alcance da gôndola; nula se não anotado (D68)')

class Anotacao(RootModel):
    root:Annotated[Entrada|Interacao,Field(discriminator='tipo')]

class Saida(Fechado):
    """Leitura na saída: a visita se identifica de novo. Não traz a visita, para a previsão não receber a resposta."""
    t_ms:Instante
    rastro_entrada:Name=Field(description='Rastro que a câmera deu a esta identificação na entrada')
    rastro_saida:Name|None=Field(description='Rastro visto na saída; nulo se a leitura falhou')

class Referencia(Fechado):
    """Pesagem do peso padrão, de massa conhecida, durante o ensaio."""
    t_ms:Instante
    zona:Zone
    leitura_g:int=Field(ge=1,le=40000)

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

# Sinais dos equipamentos (S7B), todos no mesmo relógio. A câmera entrega só códigos lidos, nunca a imagem.
class Peso(Fechado):
    tipo:Literal['peso']
    t_ms:Instante
    zona:Zone
    gramas:int=Field(ge=-1000000,le=1000000)

class MarcaEmbalagem(Fechado):
    codigo:Name
    zona:Zone
    lugar:Literal['prateleira','mao']

class MarcaPulseira(Fechado):
    codigo:Name
    zona:Zone

class Quadro(Fechado):
    tipo:Literal['quadro']
    t_ms:Instante
    embalagens:list[MarcaEmbalagem]
    pulseiras:list[MarcaPulseira]

class Leitor(Fechado):
    """O cartão identifica a visita; a pulseira é o que a câmera acompanha."""
    tipo:Literal['leitor']
    t_ms:Instante
    ponto:Literal['entrada','saida']
    cartao:Name
    pulseira:Name|None=Field(description='Nula se a pulseira não foi lida')

class Operador(Fechado):
    """marco: sinal visível que os anotadores também registram, para acertar os relógios."""
    tipo:Literal['operador']
    t_ms:Instante
    acao:Literal['marco','referencia_inicio','referencia_fim']
    zona:Zone|None=None

class Bruto(RootModel):
    root:Annotated[Peso|Quadro|Leitor|Operador,Field(discriminator='tipo')]

# Registros de cada anotador, no relógio do próprio computador.
class Marco(Fechado):
    tipo:Literal['marco']
    id:Name
    t_ms:Instante

class Visto(Fechado):
    tipo:Literal['interacao']
    id:Name
    t_ms:Instante
    zona:Zone
    cartao:Name
    sku:Produto
    acao:Action
    unidades:int=Field(ge=1,le=20)
    outra_pessoa:bool|None=Field(None,description='Havia outra pessoa ao alcance da gôndola')

class Anular(Fechado):
    tipo:Literal['anular']
    id:Name
    alvo:Name

class Registro(RootModel):
    root:Annotated[Marco|Visto|Anular,Field(discriminator='tipo')]
