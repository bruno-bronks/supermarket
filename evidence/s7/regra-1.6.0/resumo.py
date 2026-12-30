"""Resumo da avaliação única da regra 1.6.0 (contrato 26). Lê avaliacao-regra-1.6.0.json e grava avaliacao.txt.

python evidence/s7/regra-1.6.0/resumo.py

Soma, por captura, certas, erradas e revisões nas duas regras, as revisões pelo motivo novo e as retiradas que mudaram de
resultado, com as pessoas vistas e as da câmera principal. Confere o aceite (D135)."""
import json
from collections import Counter
from pathlib import Path
AQUI=Path(__file__).parent

def main():
    d=json.loads((AQUI/'avaliacao-regra-1.6.0.json').read_text(encoding='utf8'))
    bancada=[r for r in d['resultados'] if r['tipo']=='bancada']; ens=[r for r in d['resultados'] if r['tipo']=='ensaios']
    linhas=[f"Contrato 26 • avaliação única • bancada {d['versao_bancada']} • regra {d['versao_regra']} × {d['versao_anterior']} • sementes "
            f"{d['sementes'][0]}–{d['sementes'][-1]} • {d['visitas']} visitas • duas câmeras • {d['inicio']} a {d['fim']}",'',
            'Captura (falha)        1.5.0: certa errada revisão   1.6.0: certa errada revisão   só a auxiliar   principal sem ninguém']
    grupos=sorted({(r['camera'],r['falha']) for r in bancada},key=lambda g:(g[0]!='dificil',g[0]!='12/15 mm',g[0]!='sala',g))
    aceite=[]
    for c,f in grupos:
        rs=[r for r in bancada if (r['camera'],r['falha'])==(c,f)]
        t={v:{m:sum(r[v][m] for r in rs) for m in ('certa','errada','abstencao','so_auxiliar')} for v in ('1.5.0','1.6.0')}
        ninguem=sum(r['principal_sem_ninguem'] for r in rs)
        linhas.append(f"{c+' ('+f+')':<22} {t['1.5.0']['certa']:>12} {t['1.5.0']['errada']:>6} {t['1.5.0']['abstencao']:>7}"
                      f"   {t['1.6.0']['certa']:>12} {t['1.6.0']['errada']:>6} {t['1.6.0']['abstencao']:>7}   {t['1.6.0']['so_auxiliar']:>13}   {ninguem:>21}")
        aceite.append((c,f,t))
    linhas+=['','Retiradas que mudaram de resultado (1.5.0 → 1.6.0)']
    tipos=Counter()
    for r in sorted(bancada,key=lambda r:(r['camera'],r['falha'],r['semente'])):
        for i,(a,b) in enumerate(zip(r['1.5.0']['casos'],r['1.6.0']['casos'])):
            if a[0]!=b[0]:
                tipos[(r['camera'],a[0],b[0])]+=1
                linhas.append(f"  {r['camera']} ({r['falha']}) semente {r['semente']} caso {i}: {a[0]} → {b[0]}; pessoas {b[1]}, principal {b[2]}; motivos {b[3]}")
    linhas+=['','Soma: '+('; '.join(f'{c}: {a} → {b}: {n}' for (c,a,b),n in sorted(tipos.items())) or 'nenhuma')]
    linhas+=['','Erradas da 1.5.0 com a câmera principal sem ninguém (o caminho de 0 para 1 pessoa):']
    de_0=[(r['camera'],r['falha'],r['semente'],e) for r in bancada for e in r['1.5.0']['erradas'] if e['principal']==0]
    linhas+=[f"  {c} ({f}) semente {s} caso {e['caso']}: na 1.6.0, {next(r for r in bancada if (r['camera'],r['falha'],r['semente'])==(c,f,s))['1.6.0']['casos'][e['caso']][0]}"
             for c,f,s,e in de_0] or ['  nenhuma']
    linhas+=['','Ensaios (uma câmera, 1.6.0 × 1.5.0): '+(f"{sum(ens[0]['cenarios'].values())} de {len(ens[0]['cenarios'])} cenários iguais" if ens else 'ausentes')]
    linhas+=['','Aceite (D135): nenhuma errada a mais que a 1.5.0; em dificil e 12/15 mm, a 1.6.0 pega as erradas de 0 para 1 pessoa']
    for c,f,t in aceite:
        ok=t['1.6.0']['errada']<=t['1.5.0']['errada'] and not [1 for cc,ff,s,e in de_0 if (cc,ff)==(c,f)
            and next(r for r in bancada if (r['camera'],r['falha'],r['semente'])==(c,f,s))['1.6.0']['casos'][e['caso']][0]=='errada']
        linhas.append(f"  {c+' ('+f+')':<22} errada {t['1.5.0']['errada']}→{t['1.6.0']['errada']}; certa {t['1.5.0']['certa']}→{t['1.6.0']['certa']}: "
                      f"{'cumpre' if ok else 'NÃO cumpre'}")
    linhas.append(f"  sem caso para medir: {'sim' if not de_0 else 'não'} ({len(de_0)} erradas da 1.5.0 de 0 para 1 pessoa)")
    (AQUI/'avaliacao.txt').write_text('\n'.join(linhas)+'\n',encoding='utf8',newline='\n')
    print('\n'.join(linhas))

if __name__=='__main__':
    main()
