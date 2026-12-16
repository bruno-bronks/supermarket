"""Repositor roteirizado do ensaio: conta 1 unidade a mais e repõe 6. Uso: python evidence/s5/repositor.py <porta> <id da execução>"""
import sys,time
import httpx
porta,id=sys.argv[1:]
h={'X-Demo-Key':'rio-repositor'}
with httpx.Client(base_url=f'http://127.0.0.1:{porta}',headers=h,trust_env=False) as http:
    for _ in range(600):
        run=next((r['run_id'] for r in http.get('/v1/runs').json() if r['id']==id and r['cursor']>=20),None)
        if run: break
        time.sleep(.1)
    s=http.get(f'/v1/runs/{run}/shelf').json()
    http.post(f'/v1/runs/{run}/shelf',json=dict(id='rep1',tipo='reservar',zona='A')).raise_for_status()
    # Prateleira física vazia neste ponto do ensaio; o repositor digita 1.
    r=http.post(f'/v1/runs/{run}/shelf',json=dict(id='rep2',tipo='confirmar',tarefa='rep1',contado=1,reposto=6,base=s['cursor']))
    print(r.status_code,r.json())
