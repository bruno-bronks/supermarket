"""Avaliação única da regra 1.6.0 (contrato 26, D135). Precisa de requirements-bancada.txt.

python evidence/s7/regra-1.6.0/avaliar.py congelar   grava regra-congelada.sha256
python evidence/s7/regra-1.6.0/avaliar.py rodar      confere os arquivos congelados e roda uma vez

Bancada: sementes 1901 a 1905, nunca usadas, 60 visitas cada, câmera virtual com duas câmeras (câmera 2 de 27°, cobre_nas_duas 0,5),
anotação perfeita, 1.5.0 × 1.6.0 na mesma captura. `ideal` com as sete falhas; `sala`, `dificil` e 12/15 mm sem falha.
Cada retirada leva o resultado, as pessoas vistas e as da câmera principal, nas duas regras.
`ensaios` (sementes 1301 a 1305, uma câmera): a 1.6.0 precisa sair igual à 1.5.0 nos 14 cenários.
As tarefas são independentes e determinísticas; rodam em processos paralelos, e o resultado não depende da ordem."""
import hashlib,json,os,sys,tempfile,time
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
RAIZ=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(RAIZ))
AQUI=Path(__file__).parent
CONGELADOS=('shadow.py','simulator/bancada/fusao.py','simulator/bancada/campanha.py','simulator/bancada/previsor.py','simulator/bancada/modelos.py',
            'simulator/bancada/captura.py','simulator/bancada/camera_virtual.py','simulator/bancada/marcadores.py',
            'simulator/bancada/cena_sintetica.py','simulator/bancada/marcadores_ensaio.py','simulator/bancada/equipamentos.py',
            'simulator/bancada/fisica.py','simulator/bancada/sensores.py','simulator/bancada/ensaios.py','simulator/bancada/etapas.py',
            'simulator/bancada/avaliador.py','simulator/bancada/conciliacao.py','evidence/s7/regra-1.6.0/avaliar.py')
SEMENTES=range(1901,1906); VISITAS=60; PROCESSOS=4
CAMERAS={'ideal':{},'sala':dict(condicoes='sala'),'dificil':dict(condicoes='dificil'),'12/15 mm':dict(lado_pulseira_mm=12,lado_embalagem_mm=15)}
SELO=AQUI/'regra-congelada.sha256'; REGISTRO=AQUI/'avaliacao-regra-1.6.0.json'

def selo():
    return ''.join(f'{hashlib.sha256((RAIZ/f).read_bytes().replace(b"\r\n",b"\n")).hexdigest()} *{f}\n' for f in CONGELADOS)

def tarefas():
    from simulator.bancada import equipamentos
    t=[('bancada',s,'nenhuma',c) for c in ('dificil','sala','12/15 mm') for s in SEMENTES]   # as mais longas primeiro
    t+=[('bancada',s,f,'ideal') for s in SEMENTES for f in equipamentos.FALHAS]
    return [*t,('ensaios',0,'-','-')]

def executar(tarefa):
    from simulator.bancada import camera_virtual,captura,conciliacao,ensaios,equipamentos,fusao
    from simulator.bancada.avaliador import julgar,parear,resumir
    from simulator.bancada.marcadores_ensaio import _perfeito
    tipo,s,falha,camera=tarefa; t0=time.perf_counter()
    if tipo=='ensaios':
        visitas=json.loads((RAIZ/'evidence/s7/regra-1.2.0/ensaios.json').read_text(encoding='utf8'))['comparacao']['visitas']   # as de sempre
        with tempfile.TemporaryDirectory() as d:
            x=ensaios.comparar('avaliacao',visitas,Path(d))
        return dict(tipo=tipo,versao_anterior=x['versao_anterior'],versao_regra=x['versao_regra'],visitas=visitas,
                    cenarios={n:c['criterio']['cumprido'] for n,c in x['cenarios'].items()},segundos=round(time.perf_counter()-t0))
    e,c,v=equipamentos.simular(s,VISITAS,falha)
    lidos,k=camera_virtual.ler(e,s,cameras=2,**CAMERAS[camera])
    x=captura.montar(lidos,c)
    _,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    obs=x['observacoes']; por_id={o.id:o for o in obs}; inter=[y for y in a if type(y).__name__=='Interacao']; r={}
    for nome,correcoes in (('1.5.0',fusao.ANTERIOR[1]),('1.6.0',fusao.CORRECOES)):
        p=fusao.prever(obs,x['saidas'],correcoes,campanha=c,referencias=x['referencias'])
        j=julgar(a,p,c.tolerancia_pareamento_ms); de_i,_=parear(inter,p,c.tolerancia_pareamento_ms); casos=[]
        for i,cs in enumerate(j['casos']):
            o=por_id[p[de_i[i]].id] if i in de_i else None
            casos.append([cs['resultado'],o.pessoas if o else None,o.pessoas_principal if o else None,
                          list(p[de_i[i]].motivos) if i in de_i else None])
        erradas=[dict(caso=i,visita=cs['visita'],zona=cs['zona'],campos=cs['campos'],t_ms=por_id[p[de_i[i]].id].t_ms,
                      pessoas=casos[i][1],principal=casos[i][2]) for i,cs in enumerate(j['casos']) if cs['resultado']=='errada']
        r[nome]=resumir([j])['resultados']|dict(camera=fusao.medir_camera(obs,p),so_auxiliar=sum(fusao.SO_AUXILIAR in q.motivos for q in p),
                                               erradas=erradas,casos=casos)
    return dict(tipo=tipo,semente=s,falha=falha,camera=camera,principal_sem_ninguem=sum(o.pessoas_principal==0 and o.pessoas>0 for o in obs),
                observacoes=len(obs),leitura={m:k[m] for m in ('pulseiras_perdidas','pulseiras_so_camera_2','desencontros','recusados') if m in k},
                **r,segundos=round(time.perf_counter()-t0))

def chave(r):
    return (r['tipo'],r.get('camera','-'),r.get('falha','-'),r.get('semente',0))

def rodar():
    from simulator.bancada import VERSAO,camera_virtual,fusao
    if REGISTRO.exists():
        sys.exit(f'A regra {fusao.VERSAO} já foi avaliada: {REGISTRO.name}')
    if not SELO.exists() or SELO.read_text(encoding='utf8')!=selo():
        sys.exit('Arquivos diferentes dos congelados: congele antes e não mude depois')
    lista=tarefas()
    saida=dict(contrato=26,versao_bancada=VERSAO,versao_regra=fusao.VERSAO,versao_anterior=fusao.ANTERIOR[0],segunda=camera_virtual.SEGUNDA,
               cobre_nas_duas=camera_virtual.COBRE_NAS_DUAS,sementes=list(SEMENTES),visitas=VISITAS,processos=PROCESSOS,
               nucleos=os.cpu_count(),inicio=time.strftime('%Y-%m-%d %H:%M'),resultados=[])
    print(f'{len(lista)} tarefas, {PROCESSOS} processos',flush=True)
    with ProcessPoolExecutor(PROCESSOS) as ex:
        futuros={ex.submit(executar,t):t for t in lista}
        for n,f in enumerate(as_completed(futuros),1):
            r=f.result(); saida['resultados'].append(r)
            if r['tipo']=='ensaios':
                resumo=f"{sum(r['cenarios'].values())} de {len(r['cenarios'])} iguais à anterior"
            else:
                q=lambda v:f"{r[v]['certa']} • {r[v]['errada']} • {r[v]['abstencao']}"
                resumo=f"1.5.0 {q('1.5.0')}; 1.6.0 {q('1.6.0')}; {r['1.6.0']['so_auxiliar']} por só a auxiliar"
            print(f"{time.strftime('%H:%M')} {n}/{len(lista)} {' '.join(map(str,futuros[f]))}: {resumo}; {r['segundos']} s",flush=True)
    saida['resultados'].sort(key=chave)
    saida['fim']=time.strftime('%Y-%m-%d %H:%M')
    REGISTRO.write_text(json.dumps(saida,ensure_ascii=False,indent=1)+'\n',encoding='utf8',newline='\n')
    print(f'Resultado em {REGISTRO.name}')

if __name__=='__main__':
    if sys.argv[1:]==['congelar']:
        if REGISTRO.exists():
            sys.exit('Já avaliada: congelar de novo não é permitido')
        SELO.write_text(selo(),encoding='utf8',newline='\n'); print(SELO.read_text(encoding='utf8'))
    elif sys.argv[1:]==['rodar']:
        rodar()
    else:
        sys.exit(__doc__)
