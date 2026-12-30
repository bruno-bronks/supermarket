"""Formato dos arquivos da bancada, o mesmo para a virtual e a real. Schemas em contracts/bancada/."""
from typing import Annotated,Literal
from pydantic import BaseModel,ConfigDict,Field,RootModel,model_serializer,model_validator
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
    pessoas_principal:int|None=Field(None,ge=0,le=100,description='Pessoas que a câmera principal viu, na janela de pessoas; nula com uma câmera (D131)')

    @model_serializer(mode='wrap')
    def _sem_principal_nulo(self,h):
        """Com uma câmera, o arquivo fica byte a byte como antes do contrato 26."""
        return {k:v for k,v in h(self).items() if k!='pessoas_principal' or v is not None}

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
    so_auxiliar:list[MarcaPulseira]|None=Field(None,description='Pulseiras que só a câmera auxiliar leu; nula com uma câmera (D131)')

    @model_serializer(mode='wrap')
    def _sem_auxiliar_nulo(self,h):
        return {k:v for k,v in h(self).items() if k!='so_auxiliar' or v is not None}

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

# Leitor de marcadores (contrato 18). Medidas em milímetros, no plano da prateleira.
Familia=Literal['apriltag_36h11','aruco_4x4_250']
Milimetros=Annotated[float,Field(ge=-10000,le=10000)]

class Ponto(Fechado):
    x:Milimetros
    y:Milimetros

class Retangulo(Fechado):
    x0:Milimetros
    x1:Milimetros
    y0:Milimetros
    y1:Milimetros

    @model_validator(mode='after')
    def _ordem(self):
        if not (self.x0<self.x1 and self.y0<self.y1):
            raise ValueError('O retângulo precisa de x0 < x1 e y0 < y1')
        return self

    def contem(self,x,y):
        return self.x0<=x<=self.x1 and self.y0<=y<=self.y1

class Ancora(Fechado):
    """Marcador de referência fixo na prateleira (D72)."""
    numero:int=Field(ge=0,le=1000)
    centro:Ponto

class ZonaVista(Fechado):
    alcance:Retangulo=Field(description='Faixa da zona, da prateleira até onde a mão chega')
    prateleira:Retangulo=Field(description='Onde a embalagem fica parada')

class Vista(Fechado):
    """Como a câmera vê a prateleira. Medida na montagem, sem dados pessoais."""
    familia:Familia
    altura_camera_mm:float=Field(gt=200,le=5000,description='Altura da lente acima da prateleira')
    camera_sobre:Ponto=Field(description='Ponto da prateleira logo abaixo da lente')
    ancoras:list[Ancora]=Field(min_length=4,max_length=4)
    lado_ancora_mm:float=Field(ge=10,le=300)
    lado_embalagem_mm:float=Field(ge=10,le=300)
    lado_pulseira_mm:float=Field(ge=10,le=300)
    zonas:dict[Zone,ZonaVista]=Field(min_length=1)
    altura_mao_mm:float=Field(75,ge=10,le=1000,description='Acima disso, a embalagem está na mão (D73)')
    tolerancia_px:float=Field(4,gt=0,le=100,description='Deslocamento das âncoras que para a entrega (D72)')

    @model_validator(mode='after')
    def _coerente(self):
        if len({a.numero for a in self.ancoras})!=4:
            raise ValueError('As quatro âncoras precisam de números distintos')
        if self.altura_mao_mm>=self.altura_camera_mm:
            raise ValueError('A altura da mão precisa ficar abaixo da câmera')
        return self

class Tabela(Fechado):
    """Liga o código usado pela captura ao número impresso no marcador (D71)."""
    familia:Familia
    embalagens:dict[Name,int]
    pulseiras:dict[Name,int]

    @model_validator(mode='after')
    def _distintos(self):
        numeros=[*self.embalagens.values(),*self.pulseiras.values()]
        if len(set(numeros))!=len(numeros):
            raise ValueError('Um número de marcador aparece duas vezes na tabela')
        if any(n<0 for n in numeros):
            raise ValueError('Número de marcador negativo')
        return self
