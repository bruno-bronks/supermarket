"""Diagnóstico da troca que se desfaz (proposta do contrato 24). Só sementes já usadas (1601 a 1605) e de ajuste (21 e 22).

python evidence/s7/troca-desfeita/diagnostico.py > evidence/s7/troca-desfeita/diagnostico.txt
Para cada semente, com a falha `troca`, câmera virtual `ideal`, 60 visitas, anotação perfeita e a regra 1.5.0:
- as trocas reais, refeitas com o mesmo sorteio do simulador, e quem saiu com a própria pulseira depois de trocar;
- cada retirada errada: quem pegou, de quem era o rastro, as trocas entre os dois e quanto tempo depois veio o gesto;
- o sinal "salto": intervalo e zona desde a observação anterior do mesmo rastro, nas erradas e nas certas.
A verdade só entra no diagnóstico; a previsão não a recebe."""
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
SEMENTES=(21,22,1601,1602,1603,1604,1605); VISITAS=60

def trocas(s,n):
    """(trocas reais como (t_ms, visita, visita), cartão de cada visita), refeitas como em equipamentos.simular."""
    from simulator.bancada import equipamentos as eq,fisica
    from simulator.bancada.equipamentos import gerador
    v=fisica.gerar(s,n,{k:m for y in eq.SITUACOES.values() for k,m in y.items()})
    rng=lambda nome:gerador(s,f'equipamento:{nome}'); ini=20000
    entrou={y['visita']:y['t_ms']+ini for y in v['entradas']}; saiu={k:t+fisica.ANDAR_MS for k,t in entrou.items()}
    for y in v['interacoes']:
        for q in (y['visita'],y['vizinho']):
            if q: saiu[q]=max(saiu[q],y['t_ms']+ini+fisica.ANDAR_MS)
    return [(y['t_ms']+ini,*y['visitas']) for i,y in enumerate(v['cruzamentos'])
            if rng(f'troca:{i}').random()<.3 and all(entrou[r]<y['t_ms']+ini<saiu[r] for r in y['visitas'])],entrou

def executar(s):
    from simulator.bancada import equipamentos as eq,camera_virtual,captura,conciliacao,fusao
    from simulator.bancada.avaliador import julgar,parear,resumir
    from simulator.bancada.marcadores_ensaio import _perfeito
    e,c,v=eq.simular(s,VISITAS,'troca'); lidos,_=camera_virtual.ler(e,s); x=captura.montar(lidos,c)
    _,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    tr,entrou=trocas(s,VISITAS)
    leitor=sorted((y for y in e if y.tipo=='leitor' and y.ponto=='entrada'),key=lambda y:y.t_ms)
    cartao={k:next(y.cartao for y in leitor if y.t_ms==t) for k,t in entrou.items()}
    pul={k:k for k in entrou}
    for _,p,q in sorted(tr): pul[p],pul[q]=pul[q],pul[p]
    envolvidos={q for _,p,r in tr for q in (p,r)}
    pares=Counter(tuple(sorted((p,q))) for _,p,q in tr)
    linhas=[f'semente {s}: {len(tr)} trocas, {len(envolvidos)} pessoas trocaram, {sum(pul[q]==q for q in envolvidos)} saíram com a própria pulseira, '
            f'{sum(n>=2 for n in pares.values())} pares trocaram duas vezes ou mais']
    p=fusao.prever(x['observacoes'],x['saidas'],fusao.CORRECOES,campanha=c,referencias=x['referencias'])
    j=julgar(a,p,c.tolerancia_pareamento_ms); inter=[y for y in a if type(y).__name__=='Interacao']; de_i,_=parear(inter,p,c.tolerancia_pareamento_ms)
    dono={en.rastro:en.visita.split('-')[0] for en in x['entradas']}
    ult,salto={},{}
    for o in sorted(x['observacoes'],key=lambda o:o.t_ms):
        if o.rastro is None: continue
        if o.rastro in ult: salto[o.id]=(o.t_ms-ult[o.rastro][0],'mesma zona' if ult[o.rastro][1]==o.zona else 'outra zona')
        ult[o.rastro]=(o.t_ms,o.zona)
    certas=[salto.get(p[de_i[i]].id) for i,cs in enumerate(j['casos']) if cs['resultado']=='certa']
    for i,cs in enumerate(j['casos']):
        if cs['resultado']!='errada': continue
        q=p[de_i[i]]; quem=cs['visita'].split('-')[0]; d=dono.get(q.rastro,'?')
        entre=sorted(t for t,a_,b_ in tr if {cartao[a_],cartao[b_]}=={quem,d})
        antes=[t for t in entre if t<=q.t_ms]
        linhas.append(f'  errada aos {q.t_ms/1000:.1f} s, campos {cs["campos"]}: pegou {quem}, rastro de {d}; trocas entre os dois aos '
                      f'{", ".join(f"{t/1000:.1f}" for t in entre) or "-"} s; gesto {((q.t_ms-antes[-1])/1000 if antes else float("nan")):.1f} s depois da troca; '
                      f'salto desde a observação anterior do rastro: {salto.get(q.id,"primeira observação")}')
    r=resumir([j])['resultados']
    linhas.append(f'  regra {fusao.VERSAO}: {r["certa"]} certas, {r["errada"]} erradas, {r["abstencao"]} em revisão')
    outra=sorted(g for g,z in filter(None,certas) if z=='outra zona')
    linhas.append(f'  certas que vieram de outra zona: {len(outra)}, a mais rápida {outra[0]/1000 if outra else "-"} s depois')
    return '\n'.join(linhas)

if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex:
        for t in ex.map(executar,SEMENTES): print(t,flush=True)
