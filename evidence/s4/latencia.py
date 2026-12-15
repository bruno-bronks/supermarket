"""Latência com 50 clientes e 6 itens, API em 8001 com banco descartável. Uso: python evidence/s4/latencia.py (na raiz)."""
import os,sys,time
sys.path.insert(0,os.getcwd())
import httpx
from simulator.motor import Motor
from simulator.porta import Porta
h=lambda p:{'X-Demo-Key':'rio-'+p}
with httpx.Client(base_url='http://127.0.0.1:8001',timeout=30,trust_env=False) as http:
    class Medida(Porta):
        tempos=[]
        def pedir(self,*a):
            t=time.perf_counter(); r=super().pedir(*a); self.tempos.append(time.perf_counter()-t); return r
    p=Medida(http)
    par=dict(clientes=50,intervalo_chegada_ms=1500,itens_por_cliente=6,prob_devolucao=.2,prob_divergencia=0)
    r=p.criar(dict(id=f'lat-{int(time.time())}',semente=3,modo='simulado',motor_versao='1.1.0',parametros=par))
    run=r['run_id']
    # Repõe antes que falte, para não depender de revisor: 400 unidades em cada zona.
    for z in 'AB':
        http.post(f'/v1/runs/{run}/shelf',headers=h('repositor'),json=dict(id='r'+z,tipo='reservar',zona=z)).raise_for_status()
        http.post(f'/v1/runs/{run}/shelf',headers=h('repositor'),json=dict(id='c'+z,tipo='confirmar',tarefa='r'+z,contado=0,reposto=400,base=0)).raise_for_status()
    Motor(r['planta'],3,par,p).rodar()
    ms=[x*1000 for x in p.tempos[1:]]
    q=lambda v,f:sorted(v)[int(len(v)*f)]
    print(f'{len(ms)} gravações: média das 50 primeiras {sum(ms[:50])/50:.0f} ms, das 50 últimas {sum(ms[-50:])/50:.0f} ms, p95 {q(ms,.95):.0f} ms')
    for rota,perfil in (('queue','revisor'),('shelf','repositor'),('analytics','gestor')):
        v=[]
        for _ in range(10):
            t=time.perf_counter(); http.get(f'/v1/runs/{run}/{rota}',headers=h(perfil)).raise_for_status(); v.append((time.perf_counter()-t)*1000)
        print(f'GET {rota}: mediana {q(v,.5):.0f} ms, máximo {max(v):.0f} ms')
