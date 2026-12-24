"""Hashes do perfil ideal (contrato 21): imagens da câmera virtual e do ensaio do leitor, e arquivos de uma captura.
Gerados antes do código das condições (gravar) e conferidos depois (conferir). Uso: python evidence/s7/condicoes-camera/referencia.py gravar|conferir"""
import hashlib,sys,tempfile
from math import pi,radians
from pathlib import Path
import numpy as np
RAIZ=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(RAIZ))
from simulator.motor import gerador
from simulator.bancada import camera_virtual,cena_sintetica as cs,equipamentos,etapas,marcadores as mk
ARQUIVO=Path(__file__).with_name('referencia-ideal.sha256')

def h(b): return hashlib.sha256(b).hexdigest()

def hashes():
    saida={}
    eventos,_,_=equipamentos.simular(11,20,'pulseira')
    quadros=[e for e in eventos if e.tipo=='quadro']
    f=mk.FAMILIA; w,hh=cs.RESOLUCOES['1080p']
    vista=cs.vista_padrao(f,w); camera=cs.Camera(vista,w,hh)
    tabela=mk.montar_tabela(f,sorted({m.codigo for e in quadros for m in e.embalagens}),camera_virtual.PULSEIRAS)
    saida['imagem:vazia']=h(cs.desenhar(camera,[]).tobytes())
    for i in range(0,len(quadros),max(1,len(quadros)//60)):
        for ms in (0,4):
            objetos,_=cs.leiaute(quadros[i],vista,tabela,11,ms)
            saida[f'imagem:quadro{i}:{ms}ms']=h(cs.desenhar(camera,objetos,i).tobytes())
    tela=np.full((400,600),150,np.float32)   # como a varredura do ensaio do leitor
    r=gerador(1,'referencia')
    for k in range(12):
        q=cs.cantos_3d(60+(k%6)*90,80+(k//6)*160,0,40,radians(r.uniform(0,360)),radians(r.uniform(0,30)),r.uniform(0,2*pi))[:,:2]
        cs.colar(tela,f,k,q,(k%3*2.0,r.uniform(0,2*pi)),cobrir=.3 if k==5 else 0)
    saida['imagem:varredura']=h(cs.revelar(tela,3).tobytes())
    with tempfile.TemporaryDirectory() as d:
        for falha in ('nenhuma','pulseira'):
            p=Path(d)/falha; etapas.etapa_capturar(p,11,20,falha,False,dict(camera_virtual.PADRAO))
            for a in sorted(p.iterdir()):
                saida[f'captura:{falha}:{a.name}']=h(a.read_bytes().replace(b'\r\n',b'\n'))
    return saida

if __name__=='__main__':
    x=hashes()
    if sys.argv[1:]==['gravar']:
        if ARQUIVO.exists(): sys.exit(f'{ARQUIVO.name} já existe')
        ARQUIVO.write_text(''.join(f'{v}  {k}\n' for k,v in x.items()),encoding='utf8',newline='\n'); print(f'{len(x)} hashes gravados')
    else:
        antes=dict(reversed(l.split('  ',1)) for l in ARQUIVO.read_text(encoding='utf8').splitlines())
        dif=[k for k in antes.keys()|x.keys() if antes.get(k)!=x.get(k)]
        print(f'{len(antes)-len(dif)} de {len(antes)} iguais'+(': diferem '+', '.join(sorted(dif)) if dif else '')); sys.exit(1 if dif else 0)
