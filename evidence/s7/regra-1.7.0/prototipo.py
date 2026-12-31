"""Protótipo do contrato 27 (D141): a 1.7.0 erra mais que a 1.6.0 nas sementes de ajuste? Precisa de requirements-bancada.txt.

A regra 1.7.0 não foi adotada, e o código dela saiu da bancada. Para o protótipo continuar reproduzível, a correção `embalagem`
testada está aqui, igual à que ficou em fusao.py durante o contrato: roda logo depois de shadow.assess, antes de todas as conferências.
Bancada: sementes de ajuste 11, 21 e 22, 60 visitas, câmera do simulador (lê as embalagens sem errar), as sete falhas, anotação perfeita.
`ensaios`: sementes de ajuste 101 a 105, 1000 visitas, os 14 cenários, inclusive `confusao`, em que a câmera erra o produto com confiança alta.
Se a 1.7.0 errar mais que a 1.6.0 em qualquer caso, o contrato para antes de congelar.
python evidence/s7/regra-1.7.0/prototipo.py   grava prototipo.json e prototipo.txt"""
import json,sys,tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch
RAIZ=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(RAIZ))
AQUI=Path(__file__).parent
SEMENTES=(11,21,22); VISITAS=60; VISITAS_ENSAIOS=1000
PESO_AMBIGUO='peso ambíguo'

def desempatar(ps,obs,c):
    """E (D137 a D139): revisão só por peso ambíguo vira hipótese se a embalagem lida tem um único candidato no peso corrigido."""
    from simulator.bancada.campanha import UNIDADES
    por_id={o.id:o for o in obs}; saida=[]
    for p in ps:
        o=por_id[p.id]
        if p.status=='revisao' and p.motivos==[PESO_AMBIGUO] and o.sku_visual in c.zonas[o.zona]:
            n=[n for n in UNIDADES if abs(abs(o.delta_g)-c.pesos[o.sku_visual]*n)<=c.tolerancia_g]
            if len(n)==1:
                p=p.model_copy(update=dict(status='hipotese',motivos=[],sku=o.sku_visual,acao=o.acao,unidades=n[0]))
        saida.append(p)
    return saida

def prever_1_7_0(observacoes,saidas,campanha,referencias=()):
    """fusao.prever da 1.6.0 com a correção `embalagem` logo depois de shadow.assess."""
    from simulator.bancada import fusao
    obs=fusao.corrigir_ganho(sorted(observacoes,key=lambda o:o.t_ms),referencias,campanha)
    ps=desempatar(fusao.regra_atual(obs,campanha.regra()),obs,campanha)
    ps=fusao.conferir_janela(ps,obs)
    ps=fusao.conferir_camera(ps,obs,campanha,fusao.FREIO_CAMERA)
    ps=fusao.conferir_principal(ps,obs)
    ps=fusao.conferir_historico(ps,obs,campanha)
    return fusao.conferir_saida(ps,saidas)

def bancada(t):
    from simulator.bancada import captura,conciliacao,equipamentos,fusao
    from simulator.bancada.avaliador import julgar,resumir
    from simulator.bancada.marcadores_ensaio import _perfeito
    s,falha=t
    e,c,v=equipamentos.simular(s,VISITAS,falha); x=captura.montar(e,c)
    _,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    antes=fusao.prever(x['observacoes'],x['saidas'],fusao.CORRECOES,campanha=c,referencias=x['referencias'])
    depois=prever_1_7_0(x['observacoes'],x['saidas'],c,x['referencias'])
    nota=lambda p:resumir([julgar(a,p,c.tolerancia_pareamento_ms)])['resultados']
    r={'1.6.0':nota(antes),'1.7.0':nota(depois)|dict(desempatadas=sum(PESO_AMBIGUO in p.motivos and q.status=='hipotese' for p,q in zip(antes,depois)))}
    return dict(semente=s,falha=falha,**r)

def ensaios():
    """`ensaios.comparar` com a 1.6.0 como anterior e a 1.7.0 como nova; nenhum cenário pode errar mais."""
    from simulator.bancada import ensaios,fusao
    original,anterior=fusao.prever,fusao.CORRECOES; EMB=(*anterior,'embalagem')
    def prever(obs,saidas,correcoes=anterior,campanha=fusao.NOMINAL,referencias=()):
        return prever_1_7_0(obs,saidas,campanha,referencias) if 'embalagem' in correcoes else original(obs,saidas,correcoes,campanha,referencias)
    with patch.object(fusao,'prever',prever),patch.object(fusao,'CORRECOES',EMB),patch.dict(fusao.ANTERIORES,{'1.6.0':anterior}), \
         patch.object(fusao,'VERSAO','1.7.0'),patch.object(ensaios,'COMPARADAS',('1.6.0','nova')),patch.object(ensaios,'EXIGEM_IGUAL',()), \
         tempfile.TemporaryDirectory() as d:
        x=ensaios.comparar('ajuste',VISITAS_ENSAIOS,Path(d))
    i=lambda r:r['indicadores']
    return dict(versao_anterior=x['versao_anterior'],versao_regra=x['versao_regra'],cenarios={n:dict(
        criterio=c['criterio'],anterior=dict(erro_silencioso=i(c['anterior'])['erro_silencioso_por_mil']['numerador'],resultados=c['anterior']['resultados']),
        nova=dict(erro_silencioso=i(c['nova'])['erro_silencioso_por_mil']['numerador'],resultados=c['nova']['resultados'])) for n,c in x['cenarios'].items()})

if __name__=='__main__':
    from simulator.bancada import equipamentos
    with ProcessPoolExecutor(4) as ex:
        f=ex.submit(ensaios); b=list(ex.map(bancada,[(s,falha) for s in SEMENTES for falha in equipamentos.FALHAS])); e=f.result()
    (AQUI/'prototipo.json').write_text(json.dumps(dict(bancada=b,ensaios=e),ensure_ascii=False,indent=1)+'\n',encoding='utf8',newline='\n')
    q=lambda r:f"{r['certa']} • {r['errada']} • {r['abstencao']}"
    l=[f'Protótipo do contrato 27 • 1.6.0 × 1.7.0 • certas • erradas • revisão','',f'Bancada, sementes de ajuste {SEMENTES}, {VISITAS} visitas, câmera do simulador:']
    l+=[f"  {x['semente']} {x['falha']:9s} 1.6.0 {q(x['1.6.0'])}   1.7.0 {q(x['1.7.0'])}   desempatadas {x['1.7.0']['desempatadas']}" for x in b]
    soma=lambda r,k:sum(x[r][k] for x in b)
    l+=[f"  soma      1.6.0 {soma('1.6.0','certa')} • {soma('1.6.0','errada')} • {soma('1.6.0','abstencao')}   1.7.0 {soma('1.7.0','certa')} • {soma('1.7.0','errada')} • {soma('1.7.0','abstencao')}",'',
        f"Ensaios, sementes de ajuste 101 a 105, {VISITAS_ENSAIOS} visitas (erros silenciosos; certas • erradas • revisão):"]
    for n,c in e['cenarios'].items():
        l.append(f"  {n:22s} erros {c['anterior']['erro_silencioso']} → {c['nova']['erro_silencioso']}   1.6.0 {q(c['anterior']['resultados'])}   1.7.0 {q(c['nova']['resultados'])}   {'cumpre' if c['criterio']['cumprido'] else 'NÃO CUMPRE'}")
    piora=[f"bancada {x['semente']} {x['falha']}" for x in b if x['1.7.0']['errada']>x['1.6.0']['errada']]+[f'ensaios {n}' for n,c in e['cenarios'].items() if not c['criterio']['cumprido']]
    l+=['',f"Aceite do protótipo: nenhuma errada a mais que a 1.6.0: {'cumpre' if not piora else 'NÃO CUMPRE em '+', '.join(piora)}"]
    t='\n'.join(l)+'\n'; (AQUI/'prototipo.txt').write_text(t,encoding='utf8',newline='\n'); print(t,end='')
