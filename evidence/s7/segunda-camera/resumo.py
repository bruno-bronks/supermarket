"""Resumo da avaliação única da segunda câmera (contrato 25). Lê avaliacao-segunda-camera.json e grava avaliacao.txt.

python evidence/s7/segunda-camera/resumo.py

Soma certa, errada, abstenção e sem pulseira por captura, com uma e com duas câmeras, e compara cada retirada errada com duas
câmeras com a mesma retirada (mesmo índice de caso) na captura de uma câmera: o resultado e quantas pessoas a observação viu."""
import json
from collections import Counter,defaultdict
from pathlib import Path
AQUI=Path(__file__).parent

def main():
    d=json.loads((AQUI/'avaliacao-segunda-camera.json').read_text(encoding='utf8'))
    por={(r['camera'],r['falha'],r['semente'],r['cameras']):r for r in d['resultados']}
    linhas=[f"Contrato 25 • avaliação única • bancada {d['versao_bancada']} • regra {d['versao_regra']} • sementes "
            f"{d['sementes'][0]}–{d['sementes'][-1]} • {d['visitas']} visitas • {d['inicio']} a {d['fim']}",
            f"Câmera 2: {d['segunda']}; cobre_nas_duas {d['cobre_nas_duas']}",'',
            'Captura (falha)        câmeras  certa  errada  abstenção  sem pulseira  desencontros']
    somas={}
    grupos=sorted({(c,f) for c,f,_,_ in por},key=lambda g:(g[0]!='dificil',g[0]!='12/15 mm',g[0]!='sala',g))
    for c,f in grupos:
        for n in (1,2):
            rs=[por[(c,f,s,n)] for s in d['sementes']]
            t={m:sum(r[m] for r in rs) for m in ('certa','errada','abstencao')}
            t['sem']=sum(r['medida']['sem_pulseira'] for r in rs); t['des']=sum(r['leitura'].get('desencontros',0) for r in rs)
            somas[(c,f,n)]=t
            linhas.append(f"{c+' ('+f+')':<22} {n:>7}  {t['certa']:>5}  {t['errada']:>6}  {t['abstencao']:>9}  {t['sem']:>12}  "
                          f"{t['des'] if n==2 else '':>12}")
    linhas+=['','Cada retirada errada com duas câmeras, comparada com a mesma retirada numa câmera só',
             'Captura (falha)        semente  caso  visita  zona  pessoas 2  uma câmera (resultado; pessoas)']
    tipos=Counter(); inversas=[]
    for c,f in grupos:
        for s in d['sementes']:
            r1,r2=por[(c,f,s,1)],por[(c,f,s,2)]
            for e in r2['erradas']:
                res1,p1=r1['casos'][e['caso']]
                tipos[(res1,p1,e['pessoas'])]+=1
                linhas.append(f"{c+' ('+f+')':<22} {s:>7}  {e['caso']:>4}  {e['visita']:>6}  {e['zona']:>4}  {e['pessoas']:>9}  {res1}; {p1}")
            for i,(res1,p1) in enumerate(r1['casos']):
                if res1=='errada' and r2['casos'][i][0]!='errada':
                    inversas.append((c,f,s,i,r2['casos'][i]))
    linhas+=['','Tipos (uma câmera: resultado, pessoas → duas câmeras: pessoas):']
    linhas+=[f'  {a}, {b} → {p}: {n}' for (a,b,p),n in sorted(tipos.items(),key=str)]
    linhas+=['',f'Erradas com uma câmera que deixaram de ser erradas com duas: {len(inversas)}']
    linhas+=[f'  {c} ({f}) semente {s} caso {i}: {r}' for c,f,s,i,r in inversas]
    linhas+=['','Mudanças caso a caso, de uma para duas câmeras (somadas as cinco sementes)']
    for c,f in grupos:
        m=Counter((a[0],b[0]) for s in d['sementes'] for a,b in zip(por[(c,f,s,1)]['casos'],por[(c,f,s,2)]['casos']) if a[0]!=b[0])
        linhas.append(f"  {c+' ('+f+')':<22} "+('; '.join(f'{a}→{b}: {n}' for (a,b),n in sorted(m.items())) or 'nenhuma'))
    linhas+=['','Aceitação (D125): ideal e sala sem errada a mais; dificil e 12/15 mm com menos sem pulseira e sem errada a mais']
    for c,f in grupos:
        a,b=somas[(c,f,1)],somas[(c,f,2)]
        ok=b['errada']<=a['errada'] and (c not in ('dificil','12/15 mm') or b['sem']<a['sem'])
        linhas.append(f"  {c+' ('+f+')':<22} errada {a['errada']}→{b['errada']}; sem pulseira {a['sem']}→{b['sem']}; "
                      f"certa {a['certa']}→{b['certa']}: {'cumpre' if ok else 'NÃO cumpre'}")
    (AQUI/'avaliacao.txt').write_text('\n'.join(linhas)+'\n',encoding='utf8',newline='\n')
    print('\n'.join(linhas))

if __name__=='__main__':
    main()
