"""Aceite do contrato 19 que depende de tamanho: 60 visitas nas sete falhas, tempo em 1080p e 4K e câmera ruim.

python evidence/s7/camera-virtual/comparar.py  (precisa de requirements-bancada.txt)"""
import json,sys,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from simulator.bancada import camera_virtual,captura,equipamentos,etapas
from simulator.bancada.marcadores_ensaio import carga,medir

SEMENTE,VISITAS=11,60
AQUI=Path(__file__).parent
saida=dict(semente=SEMENTE,visitas=VISITAS,falhas=[],tempo=[],ruim=None)
linhas=[]
def anotar(t):
    print(t,flush=True); linhas.append(t)

with tempfile.TemporaryDirectory() as d:
    for falha in equipamentos.FALHAS:
        etapas.etapa_capturar(Path(d)/f'd-{falha}',SEMENTE,VISITAS,falha)
        antes=carga(); t0=time.perf_counter()
        k=etapas.etapa_capturar(Path(d)/f'v-{falha}',SEMENTE,VISITAS,falha,camera=camera_virtual.PADRAO)['camera']
        t=time.perf_counter()-t0
        iguais={n:(Path(d)/f'd-{falha}'/f'{n}.jsonl').read_bytes()==(Path(d)/f'v-{falha}'/f'{n}.jsonl').read_bytes()
                for n in ('observacoes','saidas','entradas','referencias')}
        saida['falhas'].append(dict(falha=falha,iguais=iguais,segundos=round(t),carga=antes,camera=k))
        anotar(f"{falha}: {'iguais' if all(iguais.values()) else 'DIFERENTES '+str(iguais)}, {k['quadros_diferentes']} de {k['quadros']} quadros diferentes da cena, "
               f"{k['imagens_lidas']} imagens lidas, {t:.0f} s, carga antes {antes}%")
    for res in ('1080p','4K'):
        antes=carga(); t0=time.perf_counter()
        k=etapas.etapa_capturar(Path(d)/f't-{res}',SEMENTE,VISITAS,'nenhuma',camera=camera_virtual.PADRAO|dict(resolucao=res))['camera']
        t=time.perf_counter()-t0
        saida['tempo'].append(dict(resolucao=res,segundos=round(t),carga=antes,imagens_lidas=k['imagens_lidas'],quadros_diferentes=k['quadros_diferentes']))
        anotar(f'tempo {res}: {t:.0f} s para {VISITAS} visitas, {k["imagens_lidas"]} imagens lidas, carga antes {antes}%')

# Câmera ruim: pulseira de 10 mm e embalagem de 12 mm, avaliada com anotação perfeita ao lado da direta.
eventos,c,verdade=equipamentos.simular(SEMENTE,VISITAS,'nenhuma')
lidos,k=camera_virtual.ler(eventos,SEMENTE,lado_pulseira_mm=10,lado_embalagem_mm=12)
r=dict(base=captura.montar(eventos,c),lido=captura.montar(lidos,c),campanha=c,verdade=verdade)
saida['ruim']=dict(camera=k,direta=medir(r,'base'),virtual=medir(r,'lido'))
anotar(f"ruim (10 e 12 mm): {k['quadros_diferentes']} de {k['quadros']} quadros diferentes, {k['pulseiras_perdidas']} pulseiras perdidas, "
       f"{k['embalagens_perdidas']} embalagens perdidas; direta {saida['ruim']['direta']}; virtual {saida['ruim']['virtual']}")

(AQUI/'comparar.json').write_text(json.dumps(saida,ensure_ascii=False,indent=1)+'\n',encoding='utf8',newline='\n')
(AQUI/'comparar.txt').write_text('\n'.join(linhas)+'\n',encoding='utf8',newline='\n')
