"""Resumo de medicao.json (contrato 21): só soma o que a medição registrou. python evidence/s7/condicoes-camera/resumo.py"""
import json
from pathlib import Path
AQUI=Path(__file__).parent
d=json.loads((AQUI/'medicao.json').read_text(encoding='utf8'))
R=d['resultados']; leitor=[r for r in R if r['tipo']=='leitor']; banc=[r for r in R if r['tipo']=='bancada']
perfis=[r['perfil'] for r in leitor]
pct=lambda a,b:'—' if not b else f'{100*a/b:.1f}%'.replace('.',',')
fmt=lambda n:f'{n:,}'.replace(',','.')
L=['# Medição das condições da câmera virtual','',f"Contrato 21. Rodada única de {d['inicio']} a {d['fim']}, {d['processos']} processos, OpenCV {d['opencv']}. "
   f"Bancada: sementes {d['sementes'][0]} a {d['sementes'][-1]}, {d['visitas']} visitas, 1080p, 40 e 50 mm, sem borrão, anotação perfeita. Leitor: semente {d['semente_leitor']}.",'',
   'Os perfis são escolhas fixadas antes da rodada, não medidas de uma sala. O resultado mede o programa, não uma câmera.','']

L+=['## Leitor, imagens soltas','','Leitura sem borrão, em % dos marcadores colocados; entre parênteses, com 4 ms. Errados: código que não estava na imagem.','',
    '| Perfil | Pulseira 20 mm | 30 mm | 40 mm | Embalagem 20 mm | 30 mm | 50 mm | Códigos errados | Zona ou lugar errado |','|---|---|---|---|---|---|---|---|---|']
for r in leitor:
    v=r['linhas']; c=lambda t,l,ms:next(x for x in v if x['tipo']==t and x['lado_mm']==l and x['exposicao_ms']==ms)
    cel=lambda t,l:f"{pct(c(t,l,0)['certos'],c(t,l,0)['colocados'])} ({pct(c(t,l,4)['certos'],c(t,l,4)['colocados'])})"
    L.append(f"| `{r['perfil']}` | {cel('pulseira',20)} | {cel('pulseira',30)} | {cel('pulseira',40)} | {cel('embalagem',20)} | {cel('embalagem',30)} | {cel('embalagem',50)} | "
             f"{sum(x['errados'] for x in v)} em {fmt(sum(x['colocados'] for x in v))} | {sum(x['zona_ou_lugar'] for x in v)} |")

def soma(rs,regra,k): return sum(r[regra][k] for r in rs)
def cam(rs,k): return sum(r['camera'][k] for r in rs)
L+=['','## Bancada sem falha do simulador','','Soma das cinco sementes, em retiradas: certas • erradas • revisão. Freio: hipóteses da 1.2.0 que a 1.3.0 levou à revisão por `câmera perdendo pulseiras`.','',
    '| Perfil | Regra 1.2.0 | Regra 1.3.0 | Gestos sem pulseira | Freio | Códigos errados | Pulseiras perdidas | Embalagens perdidas | Lugar trocado |','|---|---|---|---|---|---|---|---|---|']
for p in perfis:
    rs=[r for r in banc if r['falha']=='nenhuma' and r['perfil']==p]
    k=lambda regra:f"{fmt(soma(rs,regra,'certa'))} • {soma(rs,regra,'errada')} • {fmt(soma(rs,regra,'abstencao'))}"
    g=sum(r['1.3.0']['camera']['gestos'] for r in rs); sp=sum(r['1.3.0']['camera']['sem_pulseira'] for r in rs)
    fr=sum(r['1.3.0']['camera']['revisadas'] for r in rs); hp=sum(r['1.3.0']['hipoteses_na_1_2_0'] for r in rs)
    L.append(f"| `{p}` | {k('1.2.0')} | {k('1.3.0')} | {sp} de {fmt(g)} ({pct(sp,g)}) | {fr} de {fmt(hp)} ({pct(fr,hp)}) | {cam(rs,'codigos_errados')} | "
             f"{fmt(cam(rs,'pulseiras_perdidas'))} | {fmt(cam(rs,'embalagens_perdidas'))} | {fmt(cam(rs,'lugar_trocado'))} |")

L+=['','## Bancada com as falhas do simulador, `ideal` e `sala`','','| Falha | Perfil | Regra 1.2.0 | Regra 1.3.0 | Freio | Códigos errados |','|---|---|---|---|---|---|']
for f in dict.fromkeys(r['falha'] for r in banc if r['falha']!='nenhuma'):
    for p in ('ideal','sala'):
        rs=[r for r in banc if r['falha']==f and r['perfil']==p]
        k=lambda regra:f"{fmt(soma(rs,regra,'certa'))} • {soma(rs,regra,'errada')} • {fmt(soma(rs,regra,'abstencao'))}"
        fr=sum(r['1.3.0']['camera']['revisadas'] for r in rs); hp=sum(r['1.3.0']['hipoteses_na_1_2_0'] for r in rs)
        L.append(f"| `{f}` | `{p}` | {k('1.2.0')} | {k('1.3.0')} | {fr} de {fmt(hp)} ({pct(fr,hp)}) | {cam(rs,'codigos_errados')} |")

sala=[r for r in banc if r['falha']=='nenhuma' and r['perfil']=='sala']
cod=sum(x['errados'] for r in leitor for x in r['linhas'])+cam(banc,'codigos_errados')
err={regra:soma(sala,regra,'errada') for regra in ('1.2.0','1.3.0')}
fr=sum(r['1.3.0']['camera']['revisadas'] for r in sala); hp=sum(r['1.3.0']['hipoteses_na_1_2_0'] for r in sala)
L+=['','## Os três resultados que mudariam o plano','','| Resultado | Medido | Aconteceu |','|---|---|---|',
    f"| Código errado, em qualquer perfil | {cod} | {'**sim**' if cod else 'não'} |",
    f"| Retirada errada com `sala`, sem falha do simulador | 1.2.0: {err['1.2.0']}; 1.3.0: {err['1.3.0']} | {'**sim**' if any(err.values()) else 'não'} |",
    f"| Freio da 1.3.0 acima de 10% das hipóteses com `sala` | {pct(fr,hp)} | {'**sim**' if hp and fr>.1*hp else 'não'} |",
    '',f"Tempo por tarefa: {min(r['segundos'] for r in R)} a {max(r['segundos'] for r in R)} s."]
(AQUI/'resumo.md').write_text('\n'.join(L)+'\n',encoding='utf8',newline='\n'); print('\n'.join(L))
