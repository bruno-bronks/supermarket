"""Diagnóstico do contrato 27: as revisões com câmera boa evitam erros? Precisa de requirements-bancada.txt.

Sementes de ajuste 11, 21 e 22, câmera virtual `ideal`, sem falha, uma câmera, regra 1.6.0, 60 visitas, anotação perfeita.
Cada revisão é comparada com a verdade da simulação: a revisão apaga produto e unidades, então o roteiro olha o que a câmera
leu na embalagem e o peso, antes e depois da correção do ganho. Usa a verdade, que só existe na simulação; a previsão nunca a recebe.
python evidence/s7/regra-1.7.0/diagnostico.py   grava diagnostico.json e diagnostico.txt"""
import json,sys
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
RAIZ=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(RAIZ))
AQUI=Path(__file__).parent
SEMENTES=(11,21,22); VISITAS=60

def uma(s):
    from simulator.bancada import camera_virtual,captura,conciliacao,equipamentos,fusao
    from simulator.bancada.avaliador import parear
    from simulator.bancada.marcadores_ensaio import _perfeito
    from simulator.bancada.modelos import Entrada,Interacao
    e,c,v=equipamentos.simular(s,VISITAS,'nenhuma')
    lidos,_=camera_virtual.ler(e,s)
    x=captura.montar(lidos,c)
    _,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    obs={o.id:o for o in x['observacoes']}
    corrigido={o.id:o.delta_g for o in fusao.corrigir_ganho(sorted(x['observacoes'],key=lambda o:o.t_ms),x['referencias'],c)}
    p=fusao.prever(x['observacoes'],x['saidas'],fusao.CORRECOES,campanha=c,referencias=x['referencias'])
    inter=[y for y in a if isinstance(y,Interacao)]; visita_de={y.rastro:y.visita for y in a if isinstance(y,Entrada)}
    de_i,_=parear(inter,p,c.tolerancia_pareamento_ms)
    por_zona=defaultdict(list)
    for y in inter: por_zona[y.zona].append(y.t_ms)
    casos=[]
    for i,y in enumerate(inter):
        if i not in de_i or p[de_i[i]].status!='revisao': continue
        q=p[de_i[i]]; o=obs[q.id]
        casos.append(dict(motivos=q.motivos,pessoas=o.pessoas,zona=y.zona,sku=y.sku,acao=y.acao,unidades=y.unidades,
                          sku_visual=o.sku_visual,acao_visual=o.acao,lido_g=o.delta_g,corrigido_g=corrigido[q.id],
                          rastro_certo=visita_de.get(q.rastro)==y.visita,fora_da_zona=y.sku not in c.zonas[y.zona],
                          outra_retirada_2s=sum(abs(t-y.t_ms)<=2000 for t in por_zona[y.zona])>1))
    return dict(semente=s,interacoes=len(inter),pesos={k:v for k,v in c.pesos.items()},tolerancia_g=c.tolerancia_g,casos=casos)

def grupo(m):
    if 'atribuição incerta' in m: return 'atribuição incerta (2 pessoas), sozinho ou com outros'
    if m in (['produto incompatível'],['peso incompatível']): return 'produto ou peso incompatível'
    return ' + '.join(m)

def texto(r):
    g=defaultdict(Counter)
    for x in r:
        for c in x['casos']:
            k=g[grupo(c['motivos'])]; k['revisões']+=1; k['câmera leu o produto certo']+=c['sku_visual']==c['sku']
            k['outra retirada a até 2 s']+=c['outra_retirada_2s']; k['devolução fora da zona']+=c['fora_da_zona']
            k['rastro certo']+=c['rastro_certo']
    l=[f"Diagnóstico do contrato 27 • sementes de ajuste {', '.join(map(str,SEMENTES))} • {VISITAS} visitas • câmera ideal, sem falha • regra 1.6.0",
       f"Interações: {sum(x['interacoes'] for x in r)}; revisões: {sum(len(x['casos']) for x in r)}; pesos da campanha {r[0]['pesos']}, tolerância {r[0]['tolerancia_g']} g",'']
    for m,k in sorted(g.items(),key=lambda t:-t[1]['revisões']):
        l.append(f"{k['revisões']:4d}  {m}: "+'; '.join(f'{a} {b}' for a,b in k.items() if a!='revisões'))
    l+=['','Exemplos de peso ambíguo (zona, lido, corrigido, embalagem lida, verdade):']
    l+=[f"  {c['zona']} {c['lido_g']} g → {c['corrigido_g']} g, leu {c['sku_visual']}; foi {c['acao']} {c['unidades']} {c['sku']}"
        for x in r for c in x['casos'] if c['motivos']==['peso ambíguo']][:8]
    return '\n'.join(l)+'\n'

if __name__=='__main__':
    with ProcessPoolExecutor(len(SEMENTES)) as ex: r=list(ex.map(uma,SEMENTES))
    (AQUI/'diagnostico.json').write_text(json.dumps(r,ensure_ascii=False,indent=1)+'\n',encoding='utf8',newline='\n')
    t=texto(r); (AQUI/'diagnostico.txt').write_text(t,encoding='utf8',newline='\n'); print(t,end='')
