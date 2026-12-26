"""Diagnóstico da retirada errada que passou pela regra 1.3.0 com as condições `dificil` (contrato 21, semente 1503).

A semente 1503 já tinha sido usada na medição do contrato 21; repetir a tarefa não é avaliação.
Rodado em duas etapas (captura, cerca de 40 min, e análise da captura guardada); as saídas estão em diagnostico.txt.

python evidence/s7/regra-1.4.0/diagnostico.py ARQUIVO   monta a captura, se ARQUIVO não existir, e analisa"""
import sys,pickle; sys.path.insert(0,'.')
from pathlib import Path
from simulator.bancada import camera_virtual,captura,conciliacao,equipamentos,fusao
from simulator.bancada.avaliador import julgar,parear
from simulator.bancada.marcadores_ensaio import _perfeito

arquivo=Path(sys.argv[1])
if not arquivo.exists():
    e,c,v=equipamentos.simular(1503,60,'nenhuma')
    lidos,_=camera_virtual.ler(e,1503,condicoes='dificil'); x=captura.montar(lidos,c)
    _,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    arquivo.write_bytes(pickle.dumps(dict(x=x,a=a,c=c)))
d=pickle.loads(arquivo.read_bytes()); x,a,c=d['x'],d['a'],d['c']; obs=x['observacoes']; por_id={o.id:o for o in obs}
inter=[y for y in a if type(y).__name__=='Interacao']
for nome,cor in (('1.2.0',fusao.ANTERIORES['1.2.0']),('1.3.0',fusao.ANTERIORES['1.3.0'])):
    p=fusao.prever(obs,x['saidas'],cor,campanha=c,referencias=x['referencias'])
    j=julgar(a,p,c.tolerancia_pareamento_ms); de_i,_=parear(inter,p,c.tolerancia_pareamento_ms)
    for i,cs in enumerate(j['casos']):
        if cs['resultado']!='errada': continue
        o=por_id[p[de_i[i]].id]; t=o.t_ms
        jan=[w for w in obs if not w.oclusao and t-600000<=w.disponivel_ms<t]
        print(nome,'errada:',cs['visita'],cs['zona'],cs['sku'],cs['acao'],cs['unidades'],'campos errados',cs['campos'],
              f'| t {t/1000} s, cobrada de {o.rastro}, pessoas {o.pessoas} | freio: {sum(map(fusao.sem_pulseira,jan))} sem pulseira em {len(jan)}')
print('Observações de 255 a 315 s (t, zona, rastro, pessoas):')
for o in obs:
    if 255000<o.t_ms<315000: print(' ',o.t_ms,o.zona,o.rastro,o.pessoas)
print('Verdade de 255 a 315 s (t, zona, visita, produto, ação, unidades, outra pessoa):')
for y in inter:
    if 255000<y.t_ms<315000: print(' ',y.t_ms,y.zona,y.visita,y.sku,y.acao,y.unidades,y.outra_pessoa)
print('Entradas:',[(e.visita,e.rastro,e.t_ms) for e in x['entradas'] if 200000<e.t_ms<315000])
