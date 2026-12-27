"""Protótipo da regra 1.5.0, só sementes de ajuste (21 e 22) e a captura do diagnóstico da semente 1503.

As capturas são as do protótipo da 1.4.0 (evidence/s7/regra-1.4.0/prototipo.py capturar), guardadas fora do projeto.
python evidence/s7/regra-1.5.0/prototipo.py PASTA [ARQUIVO_1503]   uma linha JSON por captura"""
import sys,json,pickle; sys.path.insert(0,'.')
from pathlib import Path
from bisect import bisect_left
from simulator.bancada import fusao
from simulator.bancada.avaliador import julgar,resumir
from simulator.bancada.campanha import FreioCamera

def aquecimento(p,obs,minimo=8):
    """Descartada: nenhuma hipótese é atribuída antes de 8 observações com a câmera ligada."""
    prontos=sorted(o.disponivel_ms for o in obs if not o.oclusao); t={o.id:o.t_ms for o in obs}
    return [fusao.revisar(q,'câmera sem histórico') if q.status=='hipotese' and bisect_left(prontos,t[q.id])<minimo else q for q in p]

arquivos=sorted(Path(sys.argv[1]).glob('*.pkl'))+[Path(a) for a in sys.argv[2:]]
for arq in arquivos:
    d=pickle.loads(arq.read_bytes()); x,a,c=d['x'],d['a'],d['c']
    prever=lambda cc:fusao.prever(x['observacoes'],x['saidas'],campanha=cc,referencias=x['referencias'])
    res=lambda p:resumir([julgar(a,p,c.tolerancia_pareamento_ms)])['resultados']
    freio=lambda n:c.model_copy(update=dict(freio_camera=FreioCamera(janela_ms=600000,minimo=n,limite=.02)))
    linha=dict(sem=d.get('sem',1503),conf=d.get('conf','dificil'),**{f'minimo_{n}':res(prever(freio(n))) for n in (8,4,1)})
    linha['aquecimento']=res(aquecimento(prever(freio(8)),x['observacoes']))
    print(json.dumps(linha,ensure_ascii=False),flush=True)
