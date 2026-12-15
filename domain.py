from collections import Counter
from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field

SKU = Literal['cafe','leite','arroz']
Action = Literal['pegar','devolver']
Name = Annotated[str, Field(pattern=r'^[a-zA-Z0-9_-]{1,48}$')]
PRICE = {'cafe':2490,'leite':590,'arroz':2990}

class Event(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    id: Name
    session: Name
    seq: int = Field(ge=1,le=100000)
    kind: Literal['abrir','observar','revisar','sair']
    sku: SKU | None = None
    camera: Action | None = None
    balanca: Action | None = None
    confianca: float | None = Field(None,ge=0,le=1)
    decisao: Literal['pegar','devolver','ignorar'] | None = None

def empty():
    return dict(seq=0,cart={},pending=None,closed=False,total_centavos=0)

def apply(state,e,prices=PRICE):
    if state['closed'] or e.seq!=state['seq']+1:
        raise ValueError('Sessão encerrada ou sequência incorreta')
    if (e.seq==1)!=(e.kind=='abrir'):
        raise ValueError('Abertura inválida')
    if bool(state['pending'])!=(e.kind=='revisar'):
        raise ValueError('Confira a pendência antes de prosseguir')
    fields=set(e.model_dump(exclude_none=True))-{'id','session','seq','kind'}
    action=sku=None
    if e.kind=='observar':
        if not {'sku','confianca'}<=fields or 'decisao' in fields or not (e.camera or e.balanca):
            raise ValueError('Evidência inválida')
        if e.camera==e.balanca and e.confianca>=0.95:
            action,sku=e.camera,e.sku
        else:
            state['pending']=e.model_dump()
    elif e.kind=='revisar':
        if fields!={'decisao'}:
            raise ValueError('Decisão obrigatória')
        sku=state['pending']['sku']
        action=e.decisao
        state['pending']=None
    elif fields:
        raise ValueError('Campos incompatíveis')
    if action in ('pegar','devolver'):
        cart=state['cart']
        n=cart.get(sku,0)+(1 if action=='pegar' else -1)
        if n<0:
            raise ValueError('Sem unidade para devolver')
        cart[sku]=n
    state.update(seq=e.seq,closed=e.kind=='sair',
                 total_centavos=sum(prices[k]*v for k,v in state['cart'].items()))
    return sku,action

def replay(events,prices=PRICE):
    state=empty()
    counts=Counter()
    for e in events:
        sku,action=apply(state,e,prices)
        if action in ('pegar','devolver'):
            counts[sku,action]+=1
    return state,counts
