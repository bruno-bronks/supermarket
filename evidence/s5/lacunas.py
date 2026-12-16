"""Comportamento da fusão atual antes de S5. Uso, na raiz: python evidence/s5/lacunas.py"""
import os,random,sys
sys.path.insert(0,os.getcwd())
from shadow import Sample,assess
BASE=dict(zona='A',pessoas=1,sku_visual='cafe',acao='pegar',confianca=.99,delta_g=-500,desvio_ms=100,estavel=True,oclusao=False)
s=lambda **k:assess(Sample(**(BASE|k)))
casos={
 'arroz devolvido em A, câmera reconhece arroz':dict(sku_visual='arroz',acao='devolver',delta_g=1000),
 'arroz devolvido em A, câmera confunde com café':dict(acao='devolver',delta_g=1000),
 'duas pessoas no alcance, câmera conta duas':dict(pessoas=2),
 'duas pessoas no alcance, câmera conta uma':{},
 'retirada e devolução na mesma janela, peso volta ao início':dict(delta_g=0)}
for nome,k in casos.items():
    r=s(**k); print(f"{nome}: {r['status']}, unidades {r['unidades']}, {r['motivos']}")
for dp in (3,5,10,15):
    rng=random.Random(1); n=20000
    rev=sum(s(delta_g=round(-500+rng.gauss(0,dp)))['status']=='revisao' for _ in range(n))
    print(f'ruído de {dp} g em retirada de 1 café: {rev} de {n} em revisão ({rev/n:.1%})')
