"""Diagnóstico da retirada errada do protótipo (contrato 25): semente de ajuste 21, `dificil`, câmera 2 de 27°, cobre_nas_duas 0,5.
Refaz a captura com uma e com duas câmeras e mostra, para cada errada, o gesto, quem pegou, as pulseiras lidas por cada câmera
em volta dele e o que a regra decidiu com uma câmera só. python evidence/s7/segunda-camera/diagnostico.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
RAIZ=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(RAIZ))
S,VISITAS=21,60
SEGUNDA=dict(y_mm=500.0,altura_mm=1200.0,mira_y_mm=-100.0,cobertura_mm=1500.0)

def capturar(cameras):
    from simulator.bancada import camera_virtual,captura,conciliacao,equipamentos,fusao
    from simulator.bancada.avaliador import julgar,parear
    from simulator.bancada.marcadores_ensaio import _perfeito
    e,c,v=equipamentos.simular(S,VISITAS,'nenhuma')
    kw=dict(condicoes='dificil')|(dict(cameras=2,cobre_nas_duas=.5,segunda=SEGUNDA) if cameras==2 else {})
    lidos,_=camera_virtual.ler(e,S,**kw); x=captura.montar(lidos,c)
    _,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    p=fusao.prever(x['observacoes'],x['saidas'],campanha=c,referencias=x['referencias'])
    j=julgar(a,p,c.tolerancia_pareamento_ms); inter=[y for y in a if type(y).__name__=='Interacao']
    de_i,_=parear(inter,p,c.tolerancia_pareamento_ms)
    obs={o.id:o for o in x['observacoes']}
    casos=[]
    for i,cs in enumerate(j['casos']):
        pr=p[de_i[i]] if i in de_i else None
        o=obs.get(pr.id) if pr else None
        casos.append(dict(caso=cs,status=pr.status if pr else None,motivos=list(pr.motivos) if pr else None,
                          t_ms=o.t_ms if o else None,zona=o.zona if o else None,pessoas=o.pessoas if o else None,rastro=o.rastro if o else None))
    quadros={q.t_ms:sorted((m.codigo,m.zona) for m in q.pulseiras) for q in lidos if q.tipo=='quadro'}
    cena={q.t_ms:sorted((m.codigo,m.zona) for m in q.pulseiras) for q in e if q.tipo=='quadro'}
    return casos,quadros,cena

if __name__=='__main__':
    with ProcessPoolExecutor(2) as ex:
        (c1,q1,cena),(c2,q2,_)=ex.map(capturar,(1,2))
    for i,cs in enumerate(c2):
        if cs['caso']['resultado']!='errada':
            continue
        t,z=cs['t_ms'],cs['zona']
        print(f"Errada com duas câmeras: {cs['caso']}")
        print(f"  observação aos {t/1000:.1f} s na zona {z}: {cs['pessoas']} pessoa(s), rastro {cs['rastro']}, {cs['status']} {cs['motivos']}")
        u=c1[i]
        print(f"  com uma câmera: {u['caso']['resultado']}, {u['status']} {u['motivos']}, {u['pessoas']} pessoa(s), rastro {u['rastro']}")
        for q in sorted(k for k in q2 if abs(k-t)<=1500):
            print(f"  {q/1000:.1f} s  cena {[p for p in cena[q] if p[1]==z]}  uma câmera {[p for p in q1.get(q,[]) if p[1]==z]}  duas {[p for p in q2[q] if p[1]==z]}")
