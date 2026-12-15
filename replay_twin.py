"""Cria uma projeção sintética com a API local em banco temporário."""
import json,os,tempfile
from pathlib import Path
from unittest.mock import patch
from demo import client,headers,insights

ROOT=Path(__file__).resolve().parent
def load(name):
    return json.loads((ROOT/'examples'/name).read_text(encoding='utf8'))

def simulate():
    store=load('loja.json')
    frames=load('visita.json')
    initial={s['sku']:s['estoque'] for s in store['gondolas'] if s['sku']}
    with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,RETAIL_DB=str(Path(tmp)/'sim.sqlite')):
        for f in frames:
            if 'evento' in f:
                response=client.post('/v1/events',headers=headers('rio-edge'),json=f['evento'])
                response.raise_for_status()
                state=response.json()['estado']
            f['estado']=state
            f['estoque']={k:v-state['cart'].get(k,0) for k,v in initial.items()}
        return dict(loja=store,frames=frames,indicadores=insights())

if __name__=='__main__':
    print(json.dumps(simulate(),ensure_ascii=False,indent=2))
