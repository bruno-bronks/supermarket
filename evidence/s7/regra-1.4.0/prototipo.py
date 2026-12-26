"""Protótipo da regra 1.4.0, só sementes de ajuste (21 e 22).

capturar SEMENTE CONF PASTA [FALHA]: monta a captura e guarda em PASTA (fora do projeto).
avaliar PASTA: compara a 1.3.0 com as variantes e escreve uma linha JSON por captura."""
import sys,json,pickle,time; sys.path.insert(0,'.')
from pathlib import Path
from bisect import bisect_left
VIS=60
CONFS=dict(ideal={},sala=dict(condicoes='sala'),dificil=dict(condicoes='dificil'),**{'12/15':dict(lado_pulseira_mm=12,lado_embalagem_mm=15)})

def capturar(sem,conf,pasta,falha='nenhuma'):
    from simulator.bancada import camera_virtual,captura,equipamentos,conciliacao
    from simulator.bancada.marcadores_ensaio import _perfeito
    t0=time.perf_counter(); ev,c,v=equipamentos.simular(sem,VIS,falha)
    lid,_=camera_virtual.ler(ev,sem,**CONFS[conf]); x=captura.montar(lid,c)
    _,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    nome=conf if falha=='nenhuma' else f'{conf}+{falha}'
    Path(pasta,f"{sem}-{nome.replace('/','-')}.pkl").write_bytes(pickle.dumps(dict(sem=sem,conf=nome,x=x,a=a,c=c)))
    print(sem,nome,round(time.perf_counter()-t0),'s',flush=True)

def perto(x,N):
    """B: outra pessoa lida em qualquer zona nos N ms antes do gesto e que ainda não saiu."""
    obs=sorted(x['observacoes'],key=lambda o:o.t_ms); ts=[o.t_ms for o in obs]
    saiu={s.rastro_entrada:s.t_ms for s in x['saidas']}
    def ha(o):
        for w in obs[bisect_left(ts,o.t_ms-N):bisect_left(ts,o.t_ms)]:
            if w.oclusao or w.pessoas==0: continue
            if (w.rastro!=o.rastro or w.pessoas>=2) and saiu.get(w.rastro,10**12)>o.t_ms: return True
        return False
    return {o.id:o.pessoas==1 and ha(o) for o in obs}

def avaliar(pasta):
    from simulator.bancada import fusao
    from simulator.bancada.avaliador import julgar,resumir
    from simulator.bancada.campanha import FreioCamera
    for f in sorted(Path(pasta).glob('*.pkl')):
        d=pickle.loads(f.read_bytes()); x,a,c=d['x'],d['a'],d['c']
        prever=lambda cc=c:fusao.prever(x['observacoes'],x['saidas'],campanha=cc,referencias=x['referencias'])
        res=lambda p:resumir([julgar(a,p,c.tolerancia_pareamento_ms)])['resultados']
        linha=dict(sem=d['sem'],conf=d['conf'],gestos=fusao.medir_camera(x['observacoes'],[]),r13=res(prever()))
        for L in (.02,.03):
            linha[f'A_{L}']=res(prever(c.model_copy(update=dict(freio_camera=FreioCamera(janela_ms=600000,minimo=8,limite=L)))))
        for N in (5000,10000):
            b=perto(x,N); p=[fusao.revisar(q,'outra pessoa por perto') if q.status=='hipotese' and b.get(q.id) else q for q in prever()]
            linha[f'B_{N//1000}s']=res(p)
        print(json.dumps(linha,ensure_ascii=False),flush=True)

if __name__=='__main__':
    if sys.argv[1]=='capturar': capturar(int(sys.argv[2]),sys.argv[3],*sys.argv[4:6])
    elif sys.argv[1]=='avaliar': avaliar(sys.argv[2])
