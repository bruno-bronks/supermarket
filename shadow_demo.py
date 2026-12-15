import json
from shadow import Sample,assess
base=dict(zona='A',pessoas=1,sku_visual='cafe',acao='pegar',confianca=.99,
          delta_g=-1000,desvio_ms=150,estavel=True,oclusao=False)
if __name__=='__main__':
    for change in [{},{'zona':'M'},{'pessoas':2},{'delta_g':None}]:
        x=Sample(**(base|change))
        print(json.dumps(dict(entrada=x.model_dump(),saida=assess(x)),ensure_ascii=False))
