"""Rodadas do contrato 28 (D147): o que cada revisão evita, só com sementes de ajuste. Precisa de requirements-bancada.txt.

Regra 1.6.0, anotação perfeita. Bancada: sementes 11, 21 e 22, 60 visitas, uma câmera; câmera do simulador com as sete falhas,
e câmera virtual `ideal`, `sala`, `dificil` e 12/15 mm sem falha. `ensaios`: sementes 101 a 105, 1000 visitas, os 14 cenários.
Confere também que as previsões são as mesmas de antes do contrato: os resultados da 1.6.0 têm de ser os de
evidence/s7/regra-1.7.0/prototipo.json (câmera do simulador e `ensaios`) e de diagnostico.json (câmera virtual `ideal`).
python evidence/s7/protecao-revisoes/rodadas.py   grava rodadas.json e rodadas.txt"""
import json,sys,tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
RAIZ=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(RAIZ))
AQUI=Path(__file__).parent
ANTES=RAIZ/'evidence'/'s7'/'regra-1.7.0'
SEMENTES=(11,21,22); VISITAS=60; SEMENTES_ENSAIOS=range(101,106); VISITAS_ENSAIOS=1000
CAMERAS={'ideal':{},'sala':dict(condicoes='sala'),'dificil':dict(condicoes='dificil'),'12/15 mm':dict(lado_pulseira_mm=12,lado_embalagem_mm=15)}
AMBIGUO='peso ambíguo'

def bancada(t):
    from simulator.bancada import captura,conciliacao,equipamentos,fusao,protecao
    from simulator.bancada.avaliador import julgar,resumir
    from simulator.bancada.marcadores_ensaio import _perfeito
    s,camera,falha=t
    e,c,v=equipamentos.simular(s,VISITAS,falha)
    if camera!='simulador':
        from simulator.bancada import camera_virtual
        e,_=camera_virtual.ler(e,s,**CAMERAS[camera])
    x=captura.montar(e,c)
    _,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    p=fusao.prever(x['observacoes'],x['saidas'],fusao.CORRECOES,campanha=c,referencias=x['referencias'])
    vistas=fusao.corrigir_ganho(sorted(x['observacoes'],key=lambda o:o.t_ms),x['referencias'],c)
    casos=protecao.medir(a,vistas,p,c,c.tolerancia_pareamento_ms)
    return dict(semente=s,camera=camera,falha=falha,resultados=resumir([julgar(a,p,c.tolerancia_pareamento_ms)])['resultados'],casos=casos)

def ensaio(nome):
    from simulator.bancada import etapas,protecao
    from simulator.bancada.avaliador import resumir
    from simulator.bancada.modelos import Anotacao,Previsao
    julgados,casos,iguais=[],[],True
    with tempfile.TemporaryDirectory() as d:
        for s in SEMENTES_ENSAIOS:
            p=Path(d)/f'{nome}-{s}'
            etapas.etapa_gerar(p,nome,s,VISITAS_ENSAIOS,sobrescrever=True)
            etapas.etapa_prever(p,'nova')
            antes=(p/'previsoes.jsonl').read_bytes()
            j,r=etapas.etapa_avaliar(p)
            iguais&=(p/'previsoes.jsonl').read_bytes()==antes
            k=etapas.ler_campanha(p)
            m=protecao.medir([x.root for x in etapas.ler(p/'anotacao.jsonl',Anotacao)],etapas.vistas(p,'nova',k),
                             etapas.ler(p/'previsoes.jsonl',Previsao),k,k.tolerancia_pareamento_ms)
            iguais&=protecao.resumir([m])==r['protecao']
            julgados.append(j); casos+=m
    x=resumir(julgados)
    return dict(cenario=nome,resultados=x['resultados'],erro_silencioso=x['indicadores']['erro_silencioso_por_mil']['numerador'],
                previsoes_intactas=iguais,casos=casos)

def linhas_protecao(r,recuo='  '):
    l=[f"{recuo}{r['revisoes']} revisões: evitou erro {r['classes']['evitou erro']}, custou {r['classes']['custou']}, sem palpite {r['classes']['sem palpite']}"
       f"; sem interação {r['sem_interacao']}"]
    # Cada motivo, sozinho ou com outros; as combinações exatas ficam em rodadas.json.
    for k,v in r['por_motivo'].items():
        campos=', '.join(f'{a} {b}' for a,b in v['campos'].items()) or '—'
        s=r['por_combinacao'].get(k)
        so=f"; sozinho {s['revisoes']}: evitou {s['evitou erro']}, custou {s['custou']}" if s else '; nunca sozinho'
        l.append(f"{recuo}  {v['revisoes']:5d}  {k}: evitou {v['evitou erro']}, custou {v['custou']}, sem palpite {v['sem palpite']} ({campos}){so}")
    return l

def rodar():
    from simulator.bancada import VERSAO,equipamentos,fusao,protecao
    from simulator.bancada.sensores import CENARIOS
    tarefas=[(s,c,'nenhuma') for c in ('dificil','sala','12/15 mm','ideal') for s in SEMENTES]+[(s,'simulador',f) for s in SEMENTES for f in equipamentos.FALHAS]
    with ProcessPoolExecutor(4) as ex:
        fe=[ex.submit(ensaio,n) for n in CENARIOS]; b=list(ex.map(bancada,tarefas)); e=[f.result() for f in fe]
    prot=json.loads((ANTES/'prototipo.json').read_text(encoding='utf8')); diag=json.loads((ANTES/'diagnostico.json').read_text(encoding='utf8'))
    # Previsões de antes: os resultados da 1.6.0 no protótipo e as revisões do diagnóstico.
    ant_b={(x['semente'],x['falha']):x['1.6.0'] for x in prot['bancada']}
    conf_b=all(x['resultados']==ant_b[x['semente'],x['falha']] for x in b if x['camera']=='simulador')
    conf_e=all(x['resultados']==prot['ensaios']['cenarios'][x['cenario']]['anterior']['resultados'] and x['previsoes_intactas'] for x in e)
    rev_diag={x['semente']:len(x['casos']) for x in diag}
    conf_d=all(sum(c['interacao'] for c in x['casos'])==rev_diag[x['semente']] for x in b if x['camera']=='ideal')
    grupos={}
    for x in b:
        grupos.setdefault('câmera do simulador, sete falhas' if x['camera']=='simulador' else f"câmera virtual {x['camera']}, sem falha",[]).append(x)
    resumo=dict(versao=VERSAO,regra=fusao.VERSAO,sementes=list(SEMENTES),visitas=VISITAS,sementes_ensaios=list(SEMENTES_ENSAIOS),visitas_ensaios=VISITAS_ENSAIOS,
        previsoes_de_antes=dict(bancada_simulador=conf_b,ensaios=conf_e,diagnostico_ideal=conf_d),
        bancada={g:dict(resultados={k:sum(x['resultados'][k] for x in xs) for k in xs[0]['resultados']},protecao=protecao.resumir([x['casos'] for x in xs])) for g,xs in grupos.items()},
        ensaios={x['cenario']:dict(resultados=x['resultados'],erro_silencioso=x['erro_silencioso'],protecao=protecao.resumir([x['casos']]),
                 prototipo_1_7_0=dict(erro_silencioso_1_6_0=prot['ensaios']['cenarios'][x['cenario']]['anterior']['erro_silencioso'],
                                      erro_silencioso_1_7_0=prot['ensaios']['cenarios'][x['cenario']]['nova']['erro_silencioso'])) for x in e})
    (AQUI/'rodadas.json').write_text(json.dumps(resumo,ensure_ascii=False,indent=1)+'\n',encoding='utf8',newline='\n')
    escrever(resumo)

def escrever(resumo):
    VERSAO=resumo['versao']; conf_b,conf_e,conf_d=resumo['previsoes_de_antes'].values()
    sim=lambda v:'sim' if v else 'NÃO'
    l=[f"Contrato 28 • o que cada revisão evita • bancada {VERSAO}, regra {resumo['regra']} • só sementes de ajuste",'',
       'Previsões iguais às de antes do contrato:',
       f"  bancada, câmera do simulador, contra o protótipo do contrato 27: {sim(conf_b)}",
       f"  ensaios, contra o protótipo do contrato 27, e previsões intactas depois da medição: {sim(conf_e)}",
       f"  câmera virtual ideal, revisões pareadas contra o diagnóstico do contrato 27: {sim(conf_d)}",'',
       f"Bancada, sementes {', '.join(map(str,SEMENTES))}, {VISITAS} visitas, uma câmera:"]
    for g,x in resumo['bancada'].items():
        q=x['resultados']; l+=[f"  {g}: certas {q['certa']}, erradas {q['errada']}, revisão {q['abstencao']}"]+linhas_protecao(x['protecao'],'    ')
    l+=['',f"Ensaios, sementes 101 a 105, {VISITAS_ENSAIOS} visitas:"]
    for n,x in resumo['ensaios'].items():
        q=x['resultados']; l+=[f"  {n}: certas {q['certa']}, erradas {q['errada']}, revisão {q['abstencao']}"]+linhas_protecao(x['protecao'],'    ')
    l+=['','Conferência com o protótipo da 1.7.0 (peso ambíguo sozinho que evitou erro × erros silenciosos a mais da 1.7.0):']
    for n,x in resumo['ensaios'].items():
        a=x['protecao']['por_combinacao'].get(AMBIGUO,{'revisoes':0,'evitou erro':0,'custou':0})
        t=x['prototipo_1_7_0']; l.append(f"  {n:22s} peso ambíguo sozinho {a['revisoes']:4d}: evitou {a['evitou erro']:3d}, custou {a['custou']:4d}"
                                       f"   1.7.0: {t['erro_silencioso_1_6_0']} → {t['erro_silencioso_1_7_0']} (+{t['erro_silencioso_1_7_0']-t['erro_silencioso_1_6_0']})")
    t='\n'.join(l)+'\n'; (AQUI/'rodadas.txt').write_text(t,encoding='utf8',newline='\n'); print(t,end='')

if __name__=='__main__':   # --texto refaz rodadas.txt a partir de rodadas.json, sem rodar de novo
    escrever(json.loads((AQUI/'rodadas.json').read_text(encoding='utf8'))) if '--texto' in sys.argv else rodar()
