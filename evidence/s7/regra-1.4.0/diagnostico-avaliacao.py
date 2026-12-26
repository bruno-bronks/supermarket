"""Depois da avaliação: por que as retiradas erradas da 1.4.0 passaram. Sementes já avaliadas; não muda nenhum resultado.

python evidence/s7/regra-1.4.0/diagnostico-avaliacao.py SEMENTE dificil|1215   saídas em diagnostico-avaliacao.txt"""
import sys; sys.path.insert(0,'.')
from simulator.bancada import camera_virtual,captura,conciliacao,equipamentos,fusao
from simulator.bancada.avaliador import julgar,parear
from simulator.bancada.marcadores_ensaio import _perfeito
s=int(sys.argv[1]); kw=dict(condicoes='dificil') if sys.argv[2]=='dificil' else dict(lado_pulseira_mm=12,lado_embalagem_mm=15)
e,c,v=equipamentos.simular(s,60,'nenhuma'); lidos,_=camera_virtual.ler(e,s,**kw); x=captura.montar(lidos,c)
_,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
obs=x['observacoes']; por={o.id:o for o in obs}; inter=[y for y in a if type(y).__name__=='Interacao']
p=fusao.prever(obs,x['saidas'],campanha=c,referencias=x['referencias'])
j=julgar(a,p,c.tolerancia_pareamento_ms); de_i,_=parear(inter,p,c.tolerancia_pareamento_ms)
for i,cs in enumerate(j['casos']):
    if cs['resultado']!='errada': continue
    o=por[p[de_i[i]].id]; t=o.t_ms; jan=[w for w in obs if not w.oclusao and t-600000<=w.disponivel_ms<t]
    print(s,sys.argv[2],cs['visita'],cs['zona'],cs['sku'],cs['acao'],cs['unidades'],cs['campos'],f't {t/1000} s pessoas {o.pessoas} janela {o.pessoas_janela} freio {sum(map(fusao.sem_pulseira,jan))}/{len(jan)}',
          'outra pessoa na verdade:',inter[i].outra_pessoa)
