"""Avaliação única da regra 1.3.0 (contrato 20, D92). Precisa de requirements-bancada.txt.

python evidence/s7/regra-1.3.0/avaliar.py congelar   grava regra-congelada.sha256
python evidence/s7/regra-1.3.0/avaliar.py rodar      confere os arquivos congelados e roda uma vez

Bancada: sementes 1401 a 1405, nunca usadas, 60 visitas, câmera virtual e anotação perfeita, 1.2.0 × 1.3.0.
ensaios: sementes 1301 a 1305, só para conferir que a 1.3.0 sai igual à 1.2.0 e que a 1.2.0 repete a avaliação dela."""
import hashlib,json,sys,tempfile,time
from pathlib import Path
RAIZ=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(RAIZ))
AQUI=Path(__file__).parent
CONGELADOS=('shadow.py','simulator/bancada/fusao.py','simulator/bancada/campanha.py','simulator/bancada/previsor.py',
            'simulator/bancada/captura.py','simulator/bancada/camera_virtual.py','simulator/bancada/marcadores.py',
            'simulator/bancada/cena_sintetica.py','simulator/bancada/equipamentos.py','simulator/bancada/fisica.py',
            'simulator/bancada/sensores.py','simulator/bancada/ensaios.py','simulator/bancada/avaliador.py','simulator/bancada/conciliacao.py')
SEMENTES=range(1401,1406); VISITAS=60
RUINS={'10/12 mm':dict(lado_pulseira_mm=10,lado_embalagem_mm=12),
       '15/20 mm com 4 ms':dict(lado_pulseira_mm=15,lado_embalagem_mm=20,exposicao_ms=4.0),
       '12/15 mm':dict(lado_pulseira_mm=12,lado_embalagem_mm=15)}
SELO=AQUI/'regra-congelada.sha256'; REGISTRO=AQUI/'avaliacao-regra-1.3.0.json'

def selo():
    return ''.join(f'{hashlib.sha256((RAIZ/f).read_bytes().replace(b"\r\n",b"\n")).hexdigest()} *{f}\n' for f in CONGELADOS)

def rodar():
    from simulator.bancada import camera_virtual,captura,conciliacao,ensaios,equipamentos,fusao
    from simulator.bancada.avaliador import julgar,resumir
    from simulator.bancada.marcadores_ensaio import _perfeito
    if REGISTRO.exists():
        sys.exit(f'A regra {fusao.VERSAO} já foi avaliada: {REGISTRO.name}')
    if not SELO.exists() or SELO.read_text(encoding='utf8')!=selo():
        sys.exit('Arquivos diferentes dos congelados: congele antes e não mude depois')
    linhas=[]
    def anotar(t):
        print(t,flush=True); linhas.append(t)
    def medir(lidos,c,verdade):
        x=captura.montar(lidos,c)
        _,a=conciliacao.conciliar([_perfeito(verdade,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
        r={}
        for nome,correcoes in (('1.2.0',fusao.ANTERIOR[1]),('1.3.0',fusao.CORRECOES)):
            p=fusao.prever(x['observacoes'],x['saidas'],correcoes,campanha=c,referencias=x['referencias'])
            r[nome]=resumir([julgar(a,p,c.tolerancia_pareamento_ms)])['resultados']|({'camera':fusao.medir_camera(x['observacoes'],p)} if nome=='1.3.0' else {})
        return r
    saida=dict(versao_regra=fusao.VERSAO,sementes=list(SEMENTES),visitas=VISITAS,inicio=time.strftime('%Y-%m-%d %H:%M'),bancada=[],ensaios=None)
    for s in SEMENTES:
        for falha in equipamentos.FALHAS:
            e,c,v=equipamentos.simular(s,VISITAS,falha)
            lidos,k=camera_virtual.ler(e,s)
            r=medir(lidos,c,v); saida['bancada'].append(dict(semente=s,camera='padrão',falha=falha,quadros_diferentes=k['quadros_diferentes'],**r))
            anotar(f"{s} padrão {falha}: 1.2.0 {r['1.2.0']}, 1.3.0 {r['1.3.0']}")
        e,c,v=equipamentos.simular(s,VISITAS,'nenhuma')
        for nome,lados in RUINS.items():
            lidos,k=camera_virtual.ler(e,s,**lados)
            r=medir(lidos,c,v); saida['bancada'].append(dict(semente=s,camera=nome,falha='nenhuma',quadros_diferentes=k['quadros_diferentes'],**r))
            anotar(f"{s} {nome}: 1.2.0 {r['1.2.0']}, 1.3.0 {r['1.3.0']}")
    with tempfile.TemporaryDirectory() as d:
        antes=json.loads((RAIZ/'evidence/s7/regra-1.2.0/ensaios.json').read_text(encoding='utf8'))['comparacao']
        x=ensaios.comparar('avaliacao',antes['visitas'],Path(d),anotar)
        saida['ensaios']={n:dict(igual_a_anterior=c['criterio']['cumprido'],repete_1_2_0=c['anterior']==antes['cenarios'][n]['nova'])
                          for n,c in x['cenarios'].items()}
    saida['fim']=time.strftime('%Y-%m-%d %H:%M')
    REGISTRO.write_text(json.dumps(saida,ensure_ascii=False,indent=1)+'\n',encoding='utf8',newline='\n')
    (AQUI/'avaliacao.txt').write_text('\n'.join(linhas)+'\n',encoding='utf8',newline='\n')

if __name__=='__main__':
    if sys.argv[1:]==['congelar']:
        if REGISTRO.exists():
            sys.exit('Já avaliada: congelar de novo não é permitido')
        SELO.write_text(selo(),encoding='utf8',newline='\n'); print(SELO.read_text(encoding='utf8'))
    elif sys.argv[1:]==['rodar']:
        rodar()
    else:
        sys.exit(__doc__)
