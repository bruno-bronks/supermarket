"""Caso do protótipo do contrato 25 com a regra 1.6.0 (contrato 26, aceite "Caso do protótipo"). Precisa de requirements-bancada.txt.

python evidence/s7/regra-1.6.0/caso.py

Semente de ajuste 21, 60 visitas, `dificil`, duas câmeras (câmera 2 de 27°, cobre_nas_duas 0,5), anotação perfeita.
A 1.5.0 e a 1.6.0 rodam sobre a mesma captura. Mostra a retirada errada dos 372 s nas duas regras e toda retirada que mudou
de resultado, com as pessoas vistas e as da câmera principal. Grava caso.txt."""
import sys
from collections import Counter
from pathlib import Path
RAIZ=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(RAIZ))
AQUI=Path(__file__).parent
S,VISITAS=21,60

def main():
    from simulator.bancada import camera_virtual,captura,conciliacao,equipamentos,fusao
    from simulator.bancada.avaliador import julgar,parear,resumir
    from simulator.bancada.marcadores_ensaio import _perfeito
    e,c,v=equipamentos.simular(S,VISITAS,'nenhuma')
    lidos,_=camera_virtual.ler(e,S,condicoes='dificil',cameras=2)
    x=captura.montar(lidos,c); obs=x['observacoes']; por_id={o.id:o for o in obs}
    _,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    inter=[y for y in a if type(y).__name__=='Interacao']; r={}
    for nome,correcoes in (('1.5.0',fusao.ANTERIOR[1]),('1.6.0',fusao.CORRECOES)):
        p=fusao.prever(obs,x['saidas'],correcoes,campanha=c,referencias=x['referencias'])
        j=julgar(a,p,c.tolerancia_pareamento_ms); de_i,_=parear(inter,p,c.tolerancia_pareamento_ms)
        r[nome]=(j,[(cs['resultado'],p[de_i[i]] if i in de_i else None) for i,cs in enumerate(j['casos'])],
                 resumir([j])['resultados'],sum(fusao.SO_AUXILIAR in q.motivos for q in p))
    linhas=[f'Semente {S}, {VISITAS} visitas, dificil, duas câmeras {camera_virtual.SEGUNDA}, cobre_nas_duas {camera_virtual.COBRE_NAS_DUAS}',
            f'Observações com a câmera principal sem ninguém e alguém visto: {sum(o.pessoas_principal==0 and o.pessoas>0 for o in obs)} de {len(obs)}','']
    for nome,(_,_,t,n) in r.items():
        linhas.append(f"Regra {nome}: {t['certa']} certas • {t['errada']} erradas • {t['abstencao']} em revisão; {n} revisões por '{fusao.SO_AUXILIAR}'")
    linhas+=['','Retiradas que mudaram de resultado (1.5.0 → 1.6.0):']
    mudou=Counter()
    for i,((r1,p1),(r2,p2)) in enumerate(zip(r['1.5.0'][1],r['1.6.0'][1])):
        if r1==r2:
            continue
        o=por_id[(p2 or p1).id]; cs=r['1.5.0'][0]['casos'][i]; mudou[r1,r2]+=1
        linhas.append(f"  caso {i}, visita {cs['visita']}, zona {cs['zona']}, aos {o.t_ms/1000:.1f} s: {r1} → {r2}; "
                      f"pessoas {o.pessoas}, principal {o.pessoas_principal}; motivos 1.6.0 {p2.motivos if p2 else None}")
    linhas+=['','Soma: '+('; '.join(f'{a} → {b}: {n}' for (a,b),n in sorted(mudou.items())) or 'nenhuma')]
    alvo=[i for i,(res,q) in enumerate(r['1.5.0'][1]) if res=='errada' and q and abs(por_id[q.id].t_ms-372800)<2000]
    linhas+=['',f'Errada dos 372 s na 1.5.0: {"caso "+str(alvo[0]) if alvo else "não encontrada"}']
    if alvo:
        res,q=r['1.6.0'][1][alvo[0]]
        linhas.append(f'  na 1.6.0: {res}, {q.status if q else None} {q.motivos if q else None}')
        linhas.append(f"  aceite: {'cumpre' if res!='errada' and q and fusao.SO_AUXILIAR in q.motivos else 'NÃO cumpre'}")
    (AQUI/'caso.txt').write_text('\n'.join(linhas)+'\n',encoding='utf8',newline='\n')
    print('\n'.join(linhas))

if __name__=='__main__':
    main()
