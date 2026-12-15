"""python -m simulator --semente 42 --clientes 8 --arroz 1"""
import argparse,json,sys,time
from datetime import datetime
from pathlib import Path
import httpx
from . import VERSAO
from .motor import Motor
from .porta import Porta,Recusa

def main():
    a=argparse.ArgumentParser(prog='simulator',description='Clientes autônomos contra a API local.')
    a.add_argument('--semente',type=int,default=42)
    a.add_argument('--clientes',type=int,default=8)
    a.add_argument('--intervalo',type=int,default=4000,help='ms virtuais entre chegadas')
    a.add_argument('--itens',type=int,default=2)
    a.add_argument('--devolucao',type=float,default=.2,help='probabilidade de devolver, 0 a 1')
    a.add_argument('--divergencia',type=float,default=0,help='probabilidade de câmera e balança divergirem, 0 a 1')
    a.add_argument('--pausa',choices=('execucao','visita'),default='execucao',
                   help='o que para durante uma revisão; com visita há fila, mas a semente não garante o mesmo resumo')
    a.add_argument('--cafe',type=int,help='estoque inicial de café (até 20)')
    a.add_argument('--arroz',type=int,help='estoque inicial de arroz (até 12)')
    a.add_argument('--velocidade',type=float,default=4,help='vezes o tempo real; 0 envia sem esperar')
    a.add_argument('--id',help='identificador; repetir o mesmo retoma a execução')
    a.add_argument('--porta',type=int,default=8000,help='porta da API em 127.0.0.1')
    a=a.parse_args()
    sys.stdout.reconfigure(encoding='utf8')
    id=a.id or f"s{a.semente}-{datetime.now():%Y%m%d-%H%M%S}"
    inicial={k:v for k,v in (('cafe',a.cafe),('arroz',a.arroz)) if v is not None}
    corpo=dict(id=id,semente=a.semente,modo='simulado',motor_versao=VERSAO,pausa=a.pausa,parametros=dict(
        clientes=a.clientes,intervalo_chegada_ms=a.intervalo,itens_por_cliente=a.itens,
        prob_devolucao=a.devolucao,prob_divergencia=a.divergencia,estoque_inicial=inicial))
    avisar=lambda texto:print(texto,flush=True)
    relogio=dict(t=0)
    retomar='' if a.pausa=='visita' else f'\nPara retomar, repita o comando com --id {id}'

    def ritmo(t):
        if a.velocidade>0:
            time.sleep(max(0,t-relogio['t'])/1000/a.velocidade)
        relogio['t']=t

    with httpx.Client(base_url=f'http://127.0.0.1:{a.porta}',timeout=10,trust_env=False) as http:
        porta=Porta(http,avisar=avisar)
        try:
            r=porta.criar(corpo)
            avisar(f"Execução {id} ({r['run_id']}){' retomada' if r['duplicado'] else ''}")
            if a.pausa=='visita' and r['cursor']:
                sys.exit('Execuções com --pausa visita não podem ser retomadas. Use outro --id.')
            # A verdade de referência fica só neste arquivo e nunca vai para a API.
            arquivo=Path(__file__).parent/'saida'/f"{r['run_id']}.jsonl"
            arquivo.parent.mkdir(exist_ok=True)
            with arquivo.open('w',encoding='utf8') as f:
                Motor(r['planta'],a.semente,corpo['parametros'],porta,
                      lambda linha:f.write(json.dumps(linha,ensure_ascii=False)+'\n'),ritmo,a.pausa).rodar()
            s=porta.encerrar()
        except Recusa as e:
            sys.exit(f'Simulação interrompida: {e}{retomar}')
        except KeyboardInterrupt:
            sys.exit(f'\nInterrompida.{retomar}')
    avisar(f"Encerrada: {s['cursor']} registros, {len(s['sessoes'])} visitas")
    for sku,e in s['estoque'].items():
        avisar(f"  {sku}: saldo {e['saldo']}, contagem {e['contagem']}")
    avisar(f"Resumo {s['resumo']}")

if __name__=='__main__':
    main()
