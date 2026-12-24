"""Medição única das condições da câmera virtual (contrato 21, D100). Precisa de requirements-bancada.txt.

python evidence/s7/condicoes-camera/medir.py congelar   grava codigo-congelado.sha256
python evidence/s7/condicoes-camera/medir.py rodar      confere os arquivos congelados e roda uma vez

Leitor: imagens soltas em 1080p, semente 1501, cada perfil.
Bancada: sementes 1501 a 1505, nunca usadas, 60 visitas, 1080p, 40 e 50 mm, sem borrão, anotação perfeita, regras 1.2.0 e 1.3.0
sobre as mesmas capturas. Sem falha do simulador: todos os perfis. Com as outras seis falhas: ideal e sala.
As capturas são independentes e determinísticas; rodam em processos paralelos, e o resultado não depende da ordem."""
import hashlib,json,os,sys,time
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
RAIZ=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(RAIZ))
AQUI=Path(__file__).parent
CONGELADOS=('shadow.py','simulator/bancada/fusao.py','simulator/bancada/campanha.py','simulator/bancada/previsor.py',
            'simulator/bancada/captura.py','simulator/bancada/camera_virtual.py','simulator/bancada/marcadores.py',
            'simulator/bancada/cena_sintetica.py','simulator/bancada/marcadores_ensaio.py','simulator/bancada/equipamentos.py',
            'simulator/bancada/fisica.py','simulator/bancada/avaliador.py','simulator/bancada/conciliacao.py',
            'evidence/s7/condicoes-camera/medir.py')
SEMENTES=range(1501,1506); VISITAS=60; SEMENTE_LEITOR=1501; PROCESSOS=4
SELO=AQUI/'codigo-congelado.sha256'; REGISTRO=AQUI/'medicao.json'

def selo():
    return ''.join(f'{hashlib.sha256((RAIZ/f).read_bytes().replace(b"\r\n",b"\n")).hexdigest()} *{f}\n' for f in CONGELADOS)

def tarefas():
    from simulator.bancada import cena_sintetica as cs,equipamentos
    t=[('leitor',SEMENTE_LEITOR,'-',p) for p in cs.PERFIS]
    t+=[('bancada',s,'nenhuma',p) for s in SEMENTES for p in cs.PERFIS]
    t+=[('bancada',s,f,p) for s in SEMENTES for f in equipamentos.FALHAS if f!='nenhuma' for p in ('ideal','sala')]
    return t

def executar(tarefa):
    from simulator.bancada import camera_virtual,captura,conciliacao,equipamentos,fusao,marcadores as mk,marcadores_ensaio as me
    from simulator.bancada.avaliador import julgar,resumir
    tipo,s,falha,perfil=tarefa; t0=time.perf_counter()
    if tipo=='leitor':
        return dict(tipo=tipo,semente=s,perfil=perfil,linhas=me.leitura_condicoes(mk.FAMILIA,perfil,s),segundos=round(time.perf_counter()-t0))
    e,c,v=equipamentos.simular(s,VISITAS,falha)
    lidos,k=camera_virtual.ler(e,s,condicoes=perfil)
    x=captura.montar(lidos,c)
    _,a=conciliacao.conciliar([me._perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    r={}
    for nome,correcoes in (('1.2.0',fusao.ANTERIOR[1]),('1.3.0',fusao.CORRECOES)):
        p=fusao.prever(x['observacoes'],x['saidas'],correcoes,campanha=c,referencias=x['referencias'])
        r[nome]=resumir([julgar(a,p,c.tolerancia_pareamento_ms)])['resultados']
        if nome=='1.2.0':
            hipoteses=sum(q.status=='hipotese' for q in p)
        else:
            r[nome]|=dict(camera=fusao.medir_camera(x['observacoes'],p),hipoteses_na_1_2_0=hipoteses)
    camera={n:k.get(n,0) for n in ('quadros','imagens_lidas','recusados','quadros_diferentes','embalagens_perdidas','lugar_trocado',
                                    'embalagens_a_mais','pulseiras_perdidas','pulseiras_a_mais','desconhecidos','codigos_errados')}
    return dict(tipo=tipo,semente=s,falha=falha,perfil=perfil,camera=camera,**r,segundos=round(time.perf_counter()-t0))

def rodar():
    if REGISTRO.exists():
        sys.exit(f'A medição já foi feita: {REGISTRO.name}')
    if not SELO.exists() or SELO.read_text(encoding='utf8')!=selo():
        sys.exit('Arquivos diferentes dos congelados: congele antes e não mude depois')
    import cv2
    lista=tarefas(); saida=dict(contrato=21,sementes=list(SEMENTES),visitas=VISITAS,semente_leitor=SEMENTE_LEITOR,processos=PROCESSOS,
                                nucleos=os.cpu_count(),opencv=cv2.__version__,inicio=time.strftime('%Y-%m-%d %H:%M'),resultados=[])
    print(f'{len(lista)} tarefas, {PROCESSOS} processos',flush=True)
    with ProcessPoolExecutor(PROCESSOS) as ex:
        futuros={ex.submit(executar,t):t for t in lista}
        for n,f in enumerate(as_completed(futuros),1):
            r=f.result(); saida['resultados'].append(r)
            resumo=f"{r['segundos']} s" if r['tipo']=='leitor' else f"1.2.0 {r['1.2.0']['errada']} erradas, 1.3.0 {r['1.3.0']['errada']}, {r['camera']['codigos_errados']} códigos errados, {r['segundos']} s"
            print(f"{time.strftime('%H:%M')} {n}/{len(lista)} {' '.join(map(str,futuros[f]))}: {resumo}",flush=True)
    ordem={t:i for i,t in enumerate(lista)}
    saida['resultados'].sort(key=lambda r:ordem[(r['tipo'],r['semente'],r.get('falha','-'),r['perfil'])])
    saida['fim']=time.strftime('%Y-%m-%d %H:%M')
    REGISTRO.write_text(json.dumps(saida,ensure_ascii=False,indent=1)+'\n',encoding='utf8',newline='\n')
    print(f'Resultado em {REGISTRO.name}')

if __name__=='__main__':
    if sys.argv[1:]==['congelar']:
        if REGISTRO.exists():
            sys.exit('Já medido: congelar de novo não é permitido')
        SELO.write_text(selo(),encoding='utf8',newline='\n'); print(SELO.read_text(encoding='utf8'))
    elif sys.argv[1:]==['rodar']:
        rodar()
    else:
        sys.exit(__doc__)
