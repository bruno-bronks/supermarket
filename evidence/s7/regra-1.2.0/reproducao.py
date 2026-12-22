"""Reprodução: com o código da regra 1.2.0, as regras atual e 1.1.0 dão os mesmos números da avaliação de 1.1.0 (sementes 1201 a 1205).

Não é avaliação nova: as sementes já tinham sido usadas. Uso, na raiz: python evidence/s7/regra-1.2.0/reproducao.py"""
import json,os,sys,tempfile
from pathlib import Path
sys.path.insert(0,os.getcwd())
from simulator.bancada import etapas
from simulator.bancada.avaliador import resumir
from simulator.bancada.sensores import CENARIOS

sys.stdout.reconfigure(encoding='utf8')
antes=json.loads(Path('evidence/s7/regra-1.1.0/avaliacao-regra-1.1.0.json').read_text(encoding='utf8'))
diferentes=[]
with tempfile.TemporaryDirectory() as d:
    for nome in CENARIOS:
        julgados={'atual':[],'1.1.0':[]}
        for s in antes['sementes']:
            p=Path(d)/f'{nome}-{s}'
            etapas.etapa_gerar(p,nome,s,antes['visitas'],sobrescrever=True)
            for r in julgados:
                etapas.etapa_prever(p,r); julgados[r].append(etapas.etapa_avaliar(p)[0])
        for r,chave in (('atual','atual'),('1.1.0','nova')):
            igual=resumir(julgados[r])==antes['cenarios'][nome][chave]
            diferentes+=[] if igual else [(nome,r)]
            print(f"{nome}, regra {r}: {'igual' if igual else 'DIFERENTE'}",flush=True)
print(f"Resultado: {len(CENARIOS)*2-len(diferentes)} de {len(CENARIOS)*2} iguais à avaliação de 1.1.0")
