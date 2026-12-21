"""Latência nos dois bancos, com o roteiro de S4: 50 clientes e 6 itens, uma execução e depois duas ao mesmo tempo.

Uso, na raiz, com RETAIL_TESTE_PG apontando para um PostgreSQL com disco (não tmpfs): python evidence/postgresql/latencia.py"""
import os,subprocess,sys,tempfile,time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,os.getcwd())
import httpx
import banco,banco_teste
from simulator.motor import Motor
from simulator.porta import Porta

PORTA=8011
q=lambda v,f:sorted(v)[int(len(v)*f)]
h=lambda p:{'X-Demo-Key':'rio-'+p}
PAR=dict(clientes=50,intervalo_chegada_ms=1500,itens_por_cliente=6,prob_devolucao=.2,prob_divergencia=0)

def execucao(id):
    with httpx.Client(base_url=f'http://127.0.0.1:{PORTA}',timeout=60,trust_env=False) as http:
        tempos=[]
        class Medida(Porta):
            def pedir(self,*a):
                t=time.perf_counter(); r=super().pedir(*a); tempos.append((time.perf_counter()-t)*1000); return r
        p=Medida(http); r=p.criar(dict(id=id,semente=3,modo='simulado',motor_versao='1.1.0',parametros=PAR)); run=r['run_id']
        # Repõe antes que falte, para não depender de revisor: 400 unidades em cada zona.
        for z in 'AB':
            for c in (dict(id='r'+z,tipo='reservar',zona=z),dict(id='c'+z,tipo='confirmar',tarefa='r'+z,contado=0,reposto=400,base=0)):
                http.post(f'/v1/runs/{run}/shelf',headers=h('repositor'),json=c).raise_for_status()
        t=time.perf_counter(); Motor(r['planta'],3,PAR,p).rodar(); total=time.perf_counter()-t
        leituras={}
        for rota,perfil in (('queue','revisor'),('shelf','repositor'),('analytics','gestor')):
            v=[]
            for _ in range(10):
                t=time.perf_counter(); http.get(f'/v1/runs/{run}/{rota}',headers=h(perfil)).raise_for_status(); v.append((time.perf_counter()-t)*1000)
            leituras[rota]=q(v,.5)
        return tempos[1:],total,leituras

def medir(nome,env):
    api=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--port',str(PORTA),'--log-level','error'],env=env)
    try:
        for _ in range(60):
            try: httpx.get(f'http://127.0.0.1:{PORTA}/openapi.json',trust_env=False).raise_for_status(); break
            except httpx.HTTPError: time.sleep(.5)
        for n in (1,2):
            with ThreadPoolExecutor(n) as pool: rs=list(pool.map(lambda i:execucao(f'lat-{n}-{i}'),range(n)))
            for ms,total,l in rs:
                print(f"{nome}, {n} ao mesmo tempo: {len(ms)} gravações em {total:.0f} s, 50 primeiras {sum(ms[:50])/50:.0f} ms, 50 últimas {sum(ms[-50:])/50:.0f} ms, "
                      f"p95 {q(ms,.95):.0f} ms, máximo {max(ms):.0f} ms; "+', '.join(f'{k} {v:.0f} ms' for k,v in l.items()),flush=True)
    finally:
        api.terminate(); api.wait()

class Caso:
    def __init__(self): self.fim=[]
    def addCleanup(self,f,*a): self.fim.append((f,a))

sys.stdout.reconfigure(encoding='utf8')
env={k:v for k,v in os.environ.items() if k not in ('RETAIL_DB','RETAIL_PG')}
c=Caso(); nome=banco_teste.novo(c)
try:
    for volta in (1,2):
        print(f'Volta {volta}')
        with tempfile.TemporaryDirectory() as d: medir('SQLite',env|dict(RETAIL_DB=d+'/l.sqlite'))
        if volta==2: nome=banco_teste.novo(c)
        medir('PostgreSQL',env|dict(RETAIL_PG=banco_teste.endereco(nome),PGPASSWORD=banco_teste.SENHAS[banco.API]))
finally:
    for f,a in reversed(c.fim): f(*a)
