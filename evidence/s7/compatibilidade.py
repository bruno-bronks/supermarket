"""O que mudou no contrato desde a API 0.5.0? Uso, na raiz: python evidence/s7/compatibilidade.py"""
import json,subprocess,sys
antes=json.loads(subprocess.run(['git','show','a9956bd:contracts/openapi.json'],capture_output=True,check=True).stdout)
depois=json.load(open('contracts/openapi.json',encoding='utf8'))
def sem_chave(op):
    """Operação sem o parâmetro X-Demo-Key, e o parâmetro à parte."""
    ps=op.get('parameters',[])
    resto={k:v for k,v in op.items() if k!='parameters'}|dict(parameters=[p for p in ps if p['name']!='x-demo-key'])
    return resto,next((p for p in ps if p['name']=='x-demo-key'),None)
ok,opcionais=True,0
for rota,ms in antes['paths'].items():
    for m,op in ms.items():
        (a,ka),(b,kb)=sem_chave(op),sem_chave(depois['paths'].get(rota,{}).get(m,{}))
        if a!=b:
            ok=False; print('DIFERENTE',m.upper(),rota)
        opcionais+=ka is not None and ka['required'] and not kb['required']
for nome,x in antes['components']['schemas'].items():
    if depois['components']['schemas'].get(nome)!=x:
        ok=False; print('DIFERENTE esquema',nome)
print(f"{antes['info']['version']} → {depois['info']['version']}")
print('Rotas e esquemas anteriores:','iguais' if ok else 'com diferença')
print(f'X-Demo-Key passou de obrigatório a opcional em {opcionais} operações')
print('Rotas novas:',', '.join(sorted(set(depois['paths'])-set(antes['paths']))))
sys.exit(not ok)
