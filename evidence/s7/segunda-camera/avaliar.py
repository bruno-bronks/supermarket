"""Avaliação única da segunda câmera virtual (contrato 25, D127). Precisa de requirements-bancada.txt.

python evidence/s7/segunda-camera/avaliar.py congelar   grava camera-congelada.sha256
python evidence/s7/segunda-camera/avaliar.py rodar      confere os arquivos congelados e roda uma vez

Sementes 1801 a 1805, nunca usadas, 60 visitas cada, câmera virtual, anotação perfeita, regra 1.5.0.
`ideal` com as sete falhas; `sala`, `dificil` e 12/15 mm sem falha. Cada captura com uma câmera e com duas: a câmera 2 de 27°
(camera_virtual.SEGUNDA, escolhida no protótipo) e cobre_nas_duas 0,5. Cada retirada errada leva junto quantas pessoas a
observação viu, para comparar com a mesma retirada na captura de uma câmera.
As tarefas são independentes e determinísticas; rodam em processos paralelos, e o resultado não depende da ordem."""
import hashlib,json,os,sys,time
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
RAIZ=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(RAIZ))
AQUI=Path(__file__).parent
CONGELADOS=('shadow.py','simulator/bancada/fusao.py','simulator/bancada/campanha.py','simulator/bancada/previsor.py',
            'simulator/bancada/captura.py','simulator/bancada/camera_virtual.py','simulator/bancada/marcadores.py',
            'simulator/bancada/cena_sintetica.py','simulator/bancada/marcadores_ensaio.py','simulator/bancada/equipamentos.py',
            'simulator/bancada/fisica.py','simulator/bancada/sensores.py','simulator/bancada/avaliador.py',
            'simulator/bancada/conciliacao.py','evidence/s7/segunda-camera/avaliar.py')
SEMENTES=range(1801,1806); VISITAS=60; PROCESSOS=4
CAMERAS={'ideal':{},'sala':dict(condicoes='sala'),'dificil':dict(condicoes='dificil'),'12/15 mm':dict(lado_pulseira_mm=12,lado_embalagem_mm=15)}
SELO=AQUI/'camera-congelada.sha256'; REGISTRO=AQUI/'avaliacao-segunda-camera.json'

def selo():
    return ''.join(f'{hashlib.sha256((RAIZ/f).read_bytes().replace(b"\r\n",b"\n")).hexdigest()} *{f}\n' for f in CONGELADOS)

def tarefas():
    from simulator.bancada import equipamentos
    t=[(s,'nenhuma',c,n) for c in ('dificil','sala','12/15 mm') for n in (2,1) for s in SEMENTES]   # as mais longas primeiro
    t+=[(s,f,'ideal',n) for n in (2,1) for s in SEMENTES for f in equipamentos.FALHAS]
    return t

def executar(tarefa):
    from simulator.bancada import camera_virtual,captura,conciliacao,equipamentos,fusao
    from simulator.bancada.avaliador import julgar,parear,resumir
    from simulator.bancada.marcadores_ensaio import _perfeito
    s,falha,camera,n=tarefa; t0=time.perf_counter()
    e,c,v=equipamentos.simular(s,VISITAS,falha)
    lidos,k=camera_virtual.ler(e,s,**CAMERAS[camera],**(dict(cameras=2) if n==2 else {}))
    x=captura.montar(lidos,c)
    _,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    obs=x['observacoes']; por_id={o.id:o for o in obs}; inter=[y for y in a if type(y).__name__=='Interacao']
    p=fusao.prever(obs,x['saidas'],fusao.CORRECOES,campanha=c,referencias=x['referencias'])
    j=julgar(a,p,c.tolerancia_pareamento_ms); de_i,_=parear(inter,p,c.tolerancia_pareamento_ms)
    casos=[]
    for i,cs in enumerate(j['casos']):
        o=por_id[p[de_i[i]].id] if i in de_i else None
        casos.append([cs['resultado'],o.pessoas if o else None])
    erradas=[dict(caso=i,visita=cs['visita'],zona=cs['zona'],campos=cs['campos'],t_ms=por_id[p[de_i[i]].id].t_ms,pessoas=casos[i][1])
             for i,cs in enumerate(j['casos']) if cs['resultado']=='errada']
    leitura={m:k[m] for m in ('pulseiras_perdidas','pulseiras_a_mais','codigos_errados','pulseiras_so_camera_2','desencontros','recusados',
                              'quadros_diferentes','imagens_lidas') if m in k}
    return dict(semente=s,falha=falha,camera=camera,cameras=n,**resumir([j])['resultados'],medida=fusao.medir_camera(obs,p),
                erradas=erradas,casos=casos,leitura=leitura,segundos=round(time.perf_counter()-t0))

def chave(r):
    return (r['camera'],r['falha'],r['semente'],r['cameras'])

def rodar():
    from simulator.bancada import VERSAO,camera_virtual,fusao
    if REGISTRO.exists():
        sys.exit(f'A segunda câmera já foi avaliada: {REGISTRO.name}')
    if not SELO.exists() or SELO.read_text(encoding='utf8')!=selo():
        sys.exit('Arquivos diferentes dos congelados: congele antes e não mude depois')
    lista=tarefas()
    saida=dict(contrato=25,versao_bancada=VERSAO,versao_regra=fusao.VERSAO,segunda=camera_virtual.SEGUNDA,
               cobre_nas_duas=camera_virtual.COBRE_NAS_DUAS,sementes=list(SEMENTES),visitas=VISITAS,processos=PROCESSOS,
               nucleos=os.cpu_count(),inicio=time.strftime('%Y-%m-%d %H:%M'),resultados=[])
    print(f'{len(lista)} tarefas, {PROCESSOS} processos',flush=True)
    with ProcessPoolExecutor(PROCESSOS) as ex:
        futuros={ex.submit(executar,t):t for t in lista}
        for n,f in enumerate(as_completed(futuros),1):
            r=f.result(); saida['resultados'].append(r)
            print(f"{time.strftime('%H:%M')} {n}/{len(lista)} {' '.join(map(str,futuros[f]))}: "
                  f"{r['certa']} • {r['errada']} • {r['abstencao']}; {r['medida']['sem_pulseira']} sem pulseira; {r['segundos']} s",flush=True)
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
