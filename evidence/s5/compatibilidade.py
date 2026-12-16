"""Uma simulação por processo, contra a API em memória. Uso: python compatibilidade.py <raiz do simulator> (cwd na raiz do projeto)."""
import os,sys,tempfile
sys.path[:0]=[sys.argv[1],os.getcwd()]
os.environ['RETAIL_DB']=tempfile.mkdtemp()+'/c.sqlite'
import simulator
from demo import client
from simulator.motor import Motor
from simulator.porta import Porta
print("motor",simulator.VERSAO)
for semente,clientes in ((42,8),(7,20)):
    par=dict(clientes=clientes,intervalo_chegada_ms=4000,itens_por_cliente=2,prob_devolucao=.3,prob_divergencia=0,estoque_inicial={})
    p=Porta(client); r=p.criar(dict(id=f'c{semente}',semente=semente,modo='simulado',motor_versao=simulator.VERSAO,parametros=par))
    Motor(r['planta'],semente,par,p).rodar()
    print(f"semente {semente}, {clientes} clientes: {p.encerrar()['resumo']}")
