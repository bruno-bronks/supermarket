"""Protótipo da regra 1.3.0, só sementes de ajuste."""
import sys,json; sys.path.insert(0,'.')
from simulator.bancada import camera_virtual,captura,equipamentos,conciliacao,fusao
from simulator.bancada.avaliador import julgar,resumir
from simulator.bancada.marcadores_ensaio import _perfeito
SEM=int(sys.argv[1]); VIS=60
def taxa_previa(obs,W,N):
    """Para cada observação, parcela das anteriores (W ms) com câmera e sem pulseira."""
    obs=sorted(obs,key=lambda o:o.t_ms); r={}
    for o in obs:
        prev=[x for x in obs if o.t_ms-W<=x.disponivel_ms<o.t_ms and not x.oclusao]
        r[o.id]=(sum(x.pessoas==0 for x in prev)/len(prev)) if len(prev)>=N else None
    return r
def avaliar(x,c,verdade,limite=None,W=600000,N=8):
    _,a=conciliacao.conciliar([_perfeito(verdade,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    p=fusao.prever(x['observacoes'],x['saidas'],campanha=c,referencias=x['referencias'])
    if limite is not None:
        t=taxa_previa(x['observacoes'],W,N)
        p=[fusao.revisar(q,'câmera perdendo pulseiras') if q.status=='hipotese' and t[q.id] is not None and t[q.id]>limite else q for q in p]
    return resumir([julgar(a,p,c.tolerancia_pareamento_ms)])['resultados']
confs=[('padrao',{}),('20/25',dict(lado_pulseira_mm=20,lado_embalagem_mm=25)),('15/20',dict(lado_pulseira_mm=15,lado_embalagem_mm=20)),
       ('15/20+4ms',dict(lado_pulseira_mm=15,lado_embalagem_mm=20,exposicao_ms=4.0)),('12/15',dict(lado_pulseira_mm=12,lado_embalagem_mm=15)),('10/12',dict(lado_pulseira_mm=10,lado_embalagem_mm=12))]
for falha in ('nenhuma',):
    ev,c,v=equipamentos.simular(SEM,VIS,falha)
    for nome,o in confs:
        lid,k=camera_virtual.ler(ev,SEM,**o); x=captura.montar(lid,c)
        obs=[q for q in x['observacoes'] if not q.oclusao]
        z=sum(q.pessoas==0 for q in obs)/len(obs)
        linha=dict(sem=SEM,conf=nome,sem_pulseira=round(z,3),r12=avaliar(x,c,v))
        for L in (.02,.05,.10): linha[f'r13_{L}']=avaliar(x,c,v,L)
        print(json.dumps(linha,ensure_ascii=False),flush=True)
