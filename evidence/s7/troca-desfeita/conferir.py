"""Conferência do contrato 24 (D116, D117, D120). Só sementes já avaliadas; a regra não muda.

python evidence/s7/troca-desfeita/conferir.py > evidence/s7/troca-desfeita/conferencia.txt   grava também conferencia.json

Falha `troca`, câmera virtual `ideal`, anotação perfeita:
- sementes 1601 a 1605, 60 visitas, avaliadas no contrato 22: a 1.4.0 precisa repetir aqueles números;
- sementes 1701 a 1720, 20 visitas, avaliadas no contrato 23: a 1.4.0 e a 1.5.0 precisam repetir aqueles números.
Em cada semente: as trocas refeitas por equipamentos.trocas precisam explicar a pulseira lida em cada saída, e cada
retirada errada é classificada como troca desfeita (equipamentos.entre_trocas) ou outra causa. A verdade só entra aqui."""
import json,sys,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
RAIZ=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(RAIZ))
AQUI=Path(__file__).parent
GRUPOS=((range(1601,1606),60,RAIZ/'evidence/s7/regra-1.4.0/avaliacao-regra-1.4.0.json',('1.4.0',)),
        (range(1701,1721),20,RAIZ/'evidence/s7/regra-1.5.0/avaliacao-regra-1.5.0.json',('1.4.0','1.5.0')))
CHAVES=('certa','errada','abstencao','nao_detectada','camera')

def saidas_explicadas(eventos,trocas):
    """Quantas saídas lidas a pulseira refeita pelas trocas explica, e quantas foram lidas."""
    leitor=[e for e in eventos if e.tipo=='leitor']
    marcos=sorted([(e.t_ms,0,e) for e in leitor]+[(t,1,(a,b)) for t,a,b in trocas],key=lambda x:(x[0],x[1]))
    no_pulso,certas,lidas={},0,0
    for _,tipo,x in marcos:
        if tipo==1:
            a,b=x; no_pulso[a],no_pulso[b]=no_pulso[b],no_pulso[a]
        elif x.ponto=='entrada':
            no_pulso[x.cartao]=x.pulseira
        elif x.pulseira is not None:
            lidas+=1; certas+=no_pulso[x.cartao]==x.pulseira
    return certas,lidas

def executar(tarefa):
    from simulator.bancada import camera_virtual,captura,conciliacao,equipamentos,fusao
    from simulator.bancada.avaliador import julgar,parear,resumir
    from simulator.bancada.marcadores_ensaio import _perfeito
    s,n=tarefa; t0=time.perf_counter()
    e,c,v=equipamentos.simular(s,n,'troca'); tr=equipamentos.trocas(s,n)
    lidos,_=camera_virtual.ler(e,s); x=captura.montar(lidos,c)
    _,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    inter=[y for y in a if type(y).__name__=='Interacao']; dono={en.rastro:en.visita.split('-')[0] for en in x['entradas']}
    certas,lidas=saidas_explicadas(e,tr)
    r=dict(semente=s,visitas=n,trocas=len(tr),saidas_explicadas=certas,saidas_lidas=lidas)
    for nome,correcoes in (('1.4.0',fusao.ANTERIOR[1]),('1.5.0',fusao.CORRECOES)):
        p=fusao.prever(x['observacoes'],x['saidas'],correcoes,campanha=c,referencias=x['referencias'])
        j=julgar(a,p,c.tolerancia_pareamento_ms); de_i,_=parear(inter,p,c.tolerancia_pareamento_ms); erradas=[]
        for i,cs in enumerate(j['casos']):
            if cs['resultado']=='errada':
                q=p[de_i[i]]; quem=cs['visita'].split('-')[0]; d=dono.get(q.rastro)
                erradas.append(dict(visita=cs['visita'],t_ms=q.t_ms,rastro_de=d,campos=cs['campos'],
                                    causa='troca desfeita' if d and equipamentos.entre_trocas(tr,quem,d,q.t_ms) else 'outra'))
        r[nome]=resumir([j])['resultados']|dict(camera=fusao.medir_camera(x['observacoes'],p),erradas=erradas)
    return r|dict(segundos=round(time.perf_counter()-t0))

def main():
    from simulator.bancada import VERSAO,fusao
    tarefas=[(s,n) for sem,n,_,_ in GRUPOS for s in sem]
    with ProcessPoolExecutor(4) as ex:
        res={r['semente']:r for r in ex.map(executar,tarefas)}
    saida=dict(contrato=24,versao_bancada=VERSAO,versao_regra=fusao.VERSAO,resultados=[res[s] for s,_ in tarefas],conferencias=[])
    for sem,n,arquivo,versoes in GRUPOS:
        antes={r['semente']:r for r in json.loads(arquivo.read_text(encoding='utf8'))['resultados']
               if r.get('tipo')=='bancada' and r.get('falha')=='troca' and r.get('camera')=='ideal'}
        for s in sem:
            for ver in versoes:
                igual=all(res[s][ver][k]==antes[s][ver][k] for k in CHAVES)
                saida['conferencias'].append(dict(semente=s,versao=ver,avaliacao=arquivo.parent.name,igual=igual))
    for r in saida['resultados']:
        print(f"semente {r['semente']} ({r['visitas']} visitas): {r['trocas']} trocas; saídas explicadas {r['saidas_explicadas']} de {r['saidas_lidas']}")
        for ver in ('1.4.0','1.5.0'):
            q=r[ver]; causas=[f"{x['visita']} aos {x['t_ms']/1000:.1f} s: {x['causa']}" for x in q['erradas']]
            print(f"  {ver}: {q['certa']} • {q['errada']} • {q['abstencao']}" + (f"; erradas: {'; '.join(causas)}" if causas else ''))
    for c in saida['conferencias']:
        print(f"conferência {c['semente']} {c['versao']} contra {c['avaliacao']}: {'igual' if c['igual'] else 'DIFERENTE'}")
    todas=[x for r in saida['resultados'] for ver in ('1.4.0','1.5.0') for x in r[ver]['erradas']]
    print(f"erradas: {len(todas)}, troca desfeita {sum(x['causa']=='troca desfeita' for x in todas)}, outra causa {sum(x['causa']=='outra' for x in todas)}")
    (AQUI/'conferencia.json').write_text(json.dumps(saida,ensure_ascii=False,indent=1)+'\n',encoding='utf8',newline='\n')

if __name__=='__main__':
    main()
