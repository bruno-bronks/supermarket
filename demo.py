import os,tempfile,json
from fastapi.testclient import TestClient
from app import app

client=TestClient(app)

def headers(role):
    return {'X-Demo-Key':role}

def send(seq,kind,role='rio-edge',session='A',**kwargs):
    return client.post('/v1/events',headers=headers(role),
                       json=dict(id=f'{session}-{seq}',session=session,seq=seq,kind=kind,**kwargs))

def obs(action='pegar',sku='cafe'):
    return dict(camera=action,balanca=action,sku=sku,confianca=0.98)

def insights(store='rio'):
    return client.get('/v1/insights',headers=headers(store+'-gestor')).json()

def scenario():
    for i in range(20):
        s=f'visita{i}'
        send(1,'abrir',session=s).raise_for_status()
        send(2,'observar',session=s,**obs()).raise_for_status()
        if i<12:
            send(3,'observar',session=s,**obs('devolver')).raise_for_status()
        send(4 if i<12 else 3,'sair',session=s).raise_for_status()
    return insights()

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        os.environ['RETAIL_DB']=d+'/demo.db'
        print(json.dumps(scenario(),ensure_ascii=False,indent=2))
