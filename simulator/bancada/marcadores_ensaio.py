"""Ensaio sintético do leitor de marcadores (contrato 18): códigos errados, tamanho mínimo, borrão, lugar,
câmera mexida, velocidade e a cadeia inteira até a captura. Mede o programa, não a câmera."""
import os,subprocess,sys,time
from math import ceil,pi,radians
import cv2
import numpy as np
from ..motor import gerador
from . import camera_virtual,captura,cena_sintetica as cs,conciliacao,equipamentos,fusao,marcadores as mk
from .avaliador import julgar,resumir
from .modelos import Marco,Visto

TAMANHOS=(10,12,14,16,20,24,32,40,48)    # lado do quadrado preto, em pixels
BORROES=(0,2,4,8)                        # comprimento do borrão, em pixels
IMAGENS=12
POR_IMAGEM=24                            # 9 × 4 × 12 × 24 = 10.368 marcadores por família
LEITURA_MINIMA=.99
EXPOSICOES=(0,1,2,4)                     # ms, com a mão a 1 m/s
LADOS_PULSEIRA=(30,40,50)                # mm
VISITAS=20

def _contar(det,familia,tamanho,borrao,semente,imagens=IMAGENS,por_imagem=POR_IMAGEM):
    """Marcadores numa grade, com giro, inclinação e borrão. Errado: número diferente no lugar ou leitura onde não há marcador."""
    n=cs.dicionario(familia).markerSize
    total=tamanho*(n+4)/(n+2); celula=int(ceil(total*1.9+borrao+10))
    colunas,linhas=6,ceil(por_imagem/6)
    margem=celula//2   # o detector recusa marcador colado na borda da imagem; sem margem, a borda da grade perdia leituras
    certos=errados=perdidos=0
    for i in range(imagens):
        r=gerador(semente,f'varredura:{familia}:{tamanho}:{borrao}:{i}')
        tela=np.clip(150+cv2.GaussianBlur(np.random.default_rng(r.randrange(2**32)).normal(0,6,(linhas*celula+2*margem,colunas*celula+2*margem)).astype(np.float32),(0,0),3),0,255).astype(np.float32)
        numeros=r.sample(range(mk.capacidade(familia)),por_imagem); centros={}
        for k,numero in enumerate(numeros):
            cx=margem+(k%colunas+.5)*celula+r.uniform(-.1,.1)*celula; cy=margem+(k//colunas+.5)*celula+r.uniform(-.1,.1)*celula
            q=cs.cantos_3d(cx,cy,0,total,radians(r.uniform(0,360)),radians(r.uniform(0,30)),r.uniform(0,2*pi))[:,:2]
            cs.colar(tela,familia,numero,q,(borrao,r.uniform(0,2*pi)))
            centros[numero]=np.array([cx,cy])
        img=cs.revelar(tela,i)
        achados=mk.detectar(det,img); vistos=set()
        for numero,c in achados:
            perto=[k for k,p in centros.items() if np.linalg.norm(c.mean(0)-p)<total/2]
            if perto==[numero] and numero not in vistos:
                certos+=1; vistos.add(numero)
            else:
                errados+=1
        perdidos+=len(centros)-len(vistos)
    return dict(colocados=imagens*por_imagem,certos=certos,errados=errados,perdidos=perdidos)

def varredura(familia,semente=1):
    det=mk.detector(familia)
    return [dict(tamanho=t,borrao=b,**_contar(det,familia,t,b,semente)) for t in TAMANHOS for b in BORROES]

def minimo(linhas,borrao):
    """Menor lado com 99% de leitura, desde que todos os maiores também tenham."""
    ok=[x['tamanho'] for x in linhas if x['borrao']==borrao and x['certos']>=LEITURA_MINIMA*x['colocados']]
    maiores=[x['tamanho'] for x in linhas if x['borrao']==borrao]
    for t in sorted(maiores):
        if all(m in ok for m in maiores if m>=t):
            return t
    return None

def escolher(resultado):
    """D70: primeiro, nenhum código errado; depois, o menor tamanho com 99% de leitura sem borrão. Empate: AprilTag, que tem mais códigos."""
    candidatas=[f for f,v in resultado.items() if sum(x['errados'] for x in v)==0]
    if not candidatas:
        return None
    return min(candidatas,key=lambda f:(minimo(resultado[f],0) or 10**6,f!='apriltag_36h11'))

def _aleatorios(vista,n,lado,semente,rotulo,lugar='mao',exposicao_ms=0.0):
    """n objetos em vagas sorteadas de todas as zonas."""
    todas=[(z,i,xy) for z,d in cs.vagas(vista).items() for i,xy in enumerate(d[lugar])]
    r=gerador(semente,rotulo); escolhidas=r.sample(todas,min(n,len(todas)))
    return [cs.objeto(semente,f'{rotulo}:{z}:{i}',4+k,lugar,x,y,lado,exposicao_ms)|dict(zona=z) for k,(z,i,(x,y)) in enumerate(escolhidas)]

def _leitor(familia,largura,altura,embalagens=(),pulseiras=()):
    vista=cs.vista_padrao(familia,largura); camera=cs.Camera(vista,largura,altura)
    tabela=mk.Tabela(familia=familia,embalagens={f'E{n}':n for n in embalagens},pulseiras={f'P{n}':n for n in pulseiras})
    leitor=mk.Leitor(vista,tabela); leitor.calibrar(cs.desenhar(camera,[]))
    return vista,camera,leitor

def aplicado(familia,semente=1,imagens={'1080p':20,'4K':8}):
    """Pulseiras na altura da mão, nas duas câmeras, com os lados e exposições da especificação."""
    linhas=[]
    for res,(w,h) in cs.RESOLUCOES.items():
        vista,camera,leitor=_leitor(familia,w,h,pulseiras=range(4,31))
        for lado in LADOS_PULSEIRA:
            for ms in EXPOSICOES:
                certos=errados=zona_errada=total=0
                for i in range(imagens[res]):
                    obj=_aleatorios(vista,27,lado,semente,f'aplicado:{res}:{lado}:{ms}:{i}',exposicao_ms=ms)
                    q=leitor.ler(cs.desenhar(camera,obj,i),0)
                    esperado={f"P{o['numero']}":o['zona'] for o in obj}
                    for m in (q.pulseiras if q else []):
                        if m.codigo not in esperado:
                            errados+=1                 # código que não estava na imagem
                        elif esperado[m.codigo]!=m.zona:
                            zona_errada+=1             # código certo, zona errada
                        else:
                            certos+=1
                    total+=len(esperado)
                px=lado*camera.f/(vista.altura_camera_mm-sum(cs.MAO_MM)/2)
                linhas.append(dict(resolucao=res,lado_mm=lado,exposicao_ms=ms,lado_px=round(px),colocados=total,certos=certos,errados=errados,zona_errada=zona_errada))
    return linhas

def lugar(familia,semente=1,imagens={'1080p':20,'4K':8}):
    """Embalagens paradas na prateleira e levantadas na mão: o leitor acerta o lugar e a zona?"""
    saida=[]
    for res,(w,h) in cs.RESOLUCOES.items():
        vista,camera,leitor=_leitor(familia,w,h,embalagens=range(4,100))
        certos=errados=lidos=total=0
        for i in range(imagens[res]):
            obj=[o|dict(lugar='prateleira') for o in _aleatorios(vista,12,vista.lado_embalagem_mm,semente,f'lugar:{res}:p:{i}','prateleira')]
            obj+=[o|dict(numero=o['numero']+48,lugar='mao') for o in _aleatorios(vista,12,vista.lado_embalagem_mm,semente,f'lugar:{res}:m:{i}')]
            q=leitor.ler(cs.desenhar(camera,obj,i),0)
            esperado={f"E{o['numero']}":(o['zona'],o['lugar']) for o in obj}; total+=len(esperado)
            for m in (q.embalagens if q else []):
                lidos+=1
                if esperado.get(m.codigo)==(m.zona,m.lugar):
                    certos+=1
                else:
                    errados+=1
        saida.append(dict(resolucao=res,colocados=total,lidos=lidos,certos=certos,errados=errados))
    return saida

def mexida(familia):
    """Imagem deslocada: até a tolerância, segue lendo; além dela, para e avisa até nova calibração."""
    vista,camera,leitor=_leitor(familia,1920,1080,embalagens=range(4,10))
    img=cs.desenhar(camera,[])
    mover=lambda d:cv2.warpAffine(img,np.float32([[1,0,d],[0,1,0]]),(img.shape[1],img.shape[0]),borderMode=cv2.BORDER_REPLICATE)
    perto=leitor.ler(mover(vista.tolerancia_px/2),0) is not None
    longe=leitor.ler(mover(vista.tolerancia_px*3),0)
    depois=leitor.ler(img,0)
    aviso=leitor.parado
    leitor.calibrar(img)
    return dict(tolerancia_px=vista.tolerancia_px,dentro_le=perto,fora_para=longe is None,continua_parado=depois is None,aviso=aviso,
                recalibrado_le=leitor.ler(img,0) is not None)

def carga():
    """Uso da CPU da máquina inteira, em %, se o sistema informar."""
    try:
        if sys.platform=='win32':
            r=subprocess.run(['powershell','-NoProfile','-Command','(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average'],
                             capture_output=True,text=True,timeout=90)
            return float(r.stdout.strip().replace(',','.'))
        return round(os.getloadavg()[0]/os.cpu_count()*100)
    except Exception:
        return None

def velocidade(familia,semente=1,quadros=40):
    saida=[]
    for res,(w,h) in cs.RESOLUCOES.items():
        vista,camera,leitor=_leitor(familia,w,h,embalagens=range(4,40),pulseiras=range(40,50))
        imgs=[cs.desenhar(camera,_aleatorios(vista,6,vista.lado_embalagem_mm,semente,f'vel:{res}:p:{i}','prateleira')+
                          [o|dict(numero=o['numero']+36) for o in _aleatorios(vista,4,vista.lado_pulseira_mm,semente,f'vel:{res}:m:{i}')],i) for i in range(quadros)]
        antes=carga(); t0,c0=time.perf_counter(),time.process_time()
        for i,img in enumerate(imgs):
            leitor.ler(img,i)
        t,c=time.perf_counter()-t0,time.process_time()-c0
        saida.append(dict(resolucao=res,quadros=quadros,por_segundo=round(quadros/t,1),ms_por_quadro=round(t/quadros*1000),
                          cpu_do_processo=round(c/t,2),carga_maquina=antes,nucleos=os.cpu_count(),threads_opencv=cv2.getNumThreads()))
    return saida

def cadeia(familia,semente=1,visitas=VISITAS,falha='nenhuma',lados=None,exposicao_ms=0.0,resolucao='1080p'):
    """Simulador de equipamentos → câmera virtual → captura, comparado à entrega direta."""
    eventos,c,verdade=equipamentos.simular(semente,visitas,falha)
    lados=lados or dict(embalagem=camera_virtual.PADRAO['lado_embalagem_mm'],pulseira=camera_virtual.PADRAO['lado_pulseira_mm'])
    lidos,r=camera_virtual.ler(eventos,semente,resolucao,exposicao_ms,lados['pulseira'],lados['embalagem'],familia)
    return dict(base=captura.montar(eventos,c),lido=captura.montar(lidos,c),campanha=c,verdade=verdade,
                quadros=r['quadros'],imagens_lidas=r['imagens_lidas'],sem_vaga=r['sem_lugar_no_desenho'],nulos=r['recusados'],desconhecidos=r['desconhecidos'])

def _perfeito(verdade,marcos,atraso):
    return ([Marco(tipo='marco',id=f'm{i}',t_ms=t+atraso) for i,t in enumerate(marcos)]+
            [Visto(tipo='interacao',id=f'i{i}',**x|dict(t_ms=x['t_ms']+atraso)) for i,x in enumerate(verdade)])

def medir(r,chave):
    """Certas, erradas e abstenções da regra 1.2.0 contra a verdade do simulador, com anotação perfeita."""
    x,c=r[chave],r['campanha']
    _,a=conciliacao.conciliar([_perfeito(r['verdade'],x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    p=fusao.prever(x['observacoes'],x['saidas'],campanha=c,referencias=x['referencias'])
    return resumir([julgar(a,p,c.tolerancia_pareamento_ms)])['resultados']

def _igual(r):
    despejar=lambda x:{k:[o.model_dump() if hasattr(o,'model_dump') else o for o in v] if isinstance(v,list) else v for k,v in x.items()}
    return despejar(r['base'])==despejar(r['lido'])

def ensaio(semente=1,progresso=print):
    familias={}
    for f in mk.FAMILIAS:
        progresso(f'{f}: varredura'); familias[f]=varredura(f,semente)
    escolhida=escolher(familias)
    saida=dict(versao=1,semente=semente,familias=familias,escolhida=escolhida,
               minimos={f:{b:minimo(v,b) for b in BORROES} for f,v in familias.items()},
               opencv=cv2.__version__)
    if escolhida is None:
        return saida
    progresso(f'{escolhida}: pulseiras na altura da mão'); saida['aplicado']=aplicado(escolhida,semente)
    progresso(f'{escolhida}: lugar'); saida['lugar']=lugar(escolhida,semente)
    progresso(f'{escolhida}: câmera mexida'); saida['mexida']=mexida(escolhida)
    progresso(f'{escolhida}: velocidade'); saida['velocidade']=velocidade(escolhida,semente)
    saida['cadeia']=[]
    for falha in equipamentos.FALHAS:
        progresso(f'{escolhida}: cadeia, falha {falha}')
        r=cadeia(escolhida,semente,falha=falha)
        saida['cadeia'].append(dict(falha=falha,igual=_igual(r),**{k:r[k] for k in ('quadros','imagens_lidas','sem_vaga','nulos','desconhecidos')}))
    saida['degradada']=[]
    for nome,lados,ms in (('marcadores de 25 e 20 mm',dict(embalagem=25,pulseira=20),0),('exposição de 4 ms',None,4),
                          ('marcadores de 20 e 15 mm',dict(embalagem=20,pulseira=15),0),('20 e 15 mm, exposição de 4 ms',dict(embalagem=20,pulseira=15),4),
                          ('marcadores de 12 e 10 mm',dict(embalagem=12,pulseira=10),0)):
        progresso(f'{escolhida}: cadeia, {nome}')
        r=cadeia(escolhida,semente,lados=lados,exposicao_ms=ms)
        saida['degradada'].append(dict(caso=nome,igual=_igual(r),base=medir(r,'base'),lido=medir(r,'lido'),
                                       **{k:r[k] for k in ('quadros','imagens_lidas','sem_vaga','nulos','desconhecidos')}))
    return saida

def cumprido(s):
    """Aceite do contrato 18 que este ensaio mede."""
    a=dict(familia=s['escolhida'] is not None)
    if s['escolhida'] is None:
        return a
    f=s['escolhida']
    a['nenhum_errado']=sum(x['errados'] for x in s['familias'][f])==0 and sum(x['errados'] for x in s['aplicado'])==0
    a['dez_mil']=sum(x['colocados'] for x in s['familias'][f])>=10000
    a['lugar']=all(x['lidos'] and x['certos']>=.99*x['lidos'] for x in s['lugar'])
    a['mexida']=s['mexida']['dentro_le'] and s['mexida']['fora_para'] and s['mexida']['continua_parado'] and s['mexida']['recalibrado_le']
    a['cadeia_igual']=all(x['igual'] and x['sem_vaga']==0 for x in s['cadeia'])
    a['degradada_sem_erro']=all(x['lido']['errada']<=x['base']['errada'] for x in s['degradada'])
    a['velocidade']=next(x for x in s['velocidade'] if x['resolucao']=='1080p')['por_segundo']>=10
    return a

LADOS_CONDICOES=(10,15,20,30,40,50)    # mm (contrato 21)
EXPOSICOES_CONDICOES=(0,2,4)            # ms
IMAGENS_CONDICOES=10

def _com_condicoes(objetos,tipo,prefixo):
    return [o|dict(tipo=tipo,codigo=f"{prefixo}{o['numero']}",lugar=o.get('lugar','mao')) for o in objetos]

def leitura_condicoes(familia,nome,semente=1,imagens=IMAGENS_CONDICOES):
    """Pulseiras na mão e embalagens na prateleira e na mão, em 1080p, com as condições do perfil.
    As mesmas imagens, mão e brilho em cada lado e exposição, para a comparação ser pareada."""
    c=cs.perfil(nome); w,h=cs.RESOLUCOES['1080p']; linhas=[]
    for tipo in ('pulseira','embalagem'):
        for lado in LADOS_CONDICOES:
            vista=cs.vista_padrao(familia,w).model_copy(update={f'lado_{tipo}_mm':lado})   # D80: a vista declara o tamanho impresso
            camera=cs.Camera(vista,w,h)
            tabela=mk.Tabela(familia=familia,embalagens={f'E{n}':n for n in range(4,100)} if tipo=='embalagem' else {},
                             pulseiras={f'P{n}':n for n in range(4,31)} if tipo=='pulseira' else {})
            leitor=mk.Leitor(vista,tabela); leitor.calibrar(cs.desenhar(camera,[],0,c))
            for ms in EXPOSICOES_CONDICOES:
                n=dict(colocados=0,certos=0,errados=0,zona_ou_lugar=0,recusadas=0)
                for i in range(imagens):
                    rotulo=f'condicoes:{tipo}:{i}'
                    if tipo=='pulseira':
                        obj=_com_condicoes(_aleatorios(vista,27,lado,semente,rotulo,exposicao_ms=ms),'pulseira','P')
                    else:
                        obj=[o|dict(lugar='prateleira') for o in _aleatorios(vista,12,lado,semente,rotulo+':p','prateleira')]
                        obj+=[o|dict(numero=o['numero']+48,lugar='mao') for o in _aleatorios(vista,12,lado,semente,rotulo+':m',exposicao_ms=ms)]
                        obj=_com_condicoes(obj,'embalagem','E')
                    t_ms=i*60000; brilho=1.0
                    if c:
                        obj=cs.condicionar(obj,c,semente,t_ms); brilho=cs.sortear_brilho(c,semente,t_ms)
                    q=leitor.ler(cs.desenhar(camera,obj,i,c,brilho),0)
                    esperado={o['codigo']:(o['zona'],'mao' if tipo=='pulseira' else o['lugar']) for o in obj}
                    n['colocados']+=len(esperado); n['recusadas']+=q is None
                    lidos=[(m.codigo,m.zona,'mao') for m in q.pulseiras] if q and tipo=='pulseira' else [(m.codigo,m.zona,m.lugar) for m in q.embalagens] if q else []
                    for codigo,zona,lugar in lidos:
                        if codigo not in esperado:
                            n['errados']+=1          # código que não estava na imagem
                        elif esperado[codigo]!=(zona,lugar):
                            n['zona_ou_lugar']+=1    # código certo, zona ou lugar errado
                        else:
                            n['certos']+=1
                linhas.append(dict(tipo=tipo,lado_mm=lado,exposicao_ms=ms,imagens=imagens,**n))
    return linhas

def condicoes(familia,perfis,semente=1,progresso=print):
    saida=dict(versao=1,semente=semente,familia=familia,opencv=cv2.__version__,perfis={})
    for nome in perfis:
        progresso(f'{familia}: condições {nome}'); saida['perfis'][nome]=leitura_condicoes(familia,nome,semente)
    return saida

def relatorio_condicoes(s):
    L=['# Leitura dos marcadores com condições de imagem','',
       'Contrato 21. Imagens 1080p geradas pelo próprio programa, com luz, sombra, mão, reflexo, impressão, ruído e lente de cada perfil. '
       'Os perfis são escolhas fixadas antes da rodada, não medidas de uma sala: o resultado mede o programa, não uma câmera.','',
       f"Família `{s['familia']}`, OpenCV {s['opencv']}, semente {s['semente']}. Leitura: código, zona e lugar certos. "
       'Errado: código que não estava na imagem. Recusadas: imagens em que o leitor não achou as âncoras.','',
       '| Perfil | Códigos errados | Zona ou lugar errado | Imagens recusadas |','|---|---|---|---|']
    for nome,v in s['perfis'].items():
        L.append(f"| `{nome}` | {sum(x['errados'] for x in v)} em {sum(x['colocados'] for x in v)} | {sum(x['zona_ou_lugar'] for x in v)} | "
                 f"{sum(x['recusadas'] for x in v)} de {sum(x['imagens'] for x in v)} |")
    for tipo,titulo in (('pulseira','Pulseiras na mão'),('embalagem','Embalagens, metade na prateleira e metade na mão')):
        L+=['',f'## {titulo}','','| Perfil | Lado | '+' | '.join(f'exposição {m} ms' if m else 'sem borrão' for m in EXPOSICOES_CONDICOES)+' |',
            '|---|---|'+'---|'*len(EXPOSICOES_CONDICOES)]
        for nome,v in s['perfis'].items():
            for lado in LADOS_CONDICOES:
                c=[x for x in v if x['tipo']==tipo and x['lado_mm']==lado]
                L.append(f"| `{nome}` | {lado} mm | "+' | '.join(pct(x['certos'],x['colocados'])+(f" ({x['errados']} errados)" if x['errados'] else '') for x in c)+' |')
    return '\n'.join(L)+'\n'

def pct(a,b):
    return '—' if not b else f'{100*a/b:.1f}%'.replace('.',',')

def relatorio(s):
    f=s['escolhida']; ok=cumprido(s); sim=lambda v:'sim' if v else '**não**'
    L=['# Ensaio sintético do leitor de marcadores','',
       'Imagens geradas pelo próprio programa, com câmera ideal de cima, ruído leve e sem distorção de lente. '
       'Mede o programa, não uma câmera: luz real, brilho de embalagem e impressão não estão aqui (contrato 18).','',
       f"OpenCV {s['opencv']}. Semente {s['semente']}.",'',
       '## Famílias de marcadores','',
       f'{IMAGENS*len(TAMANHOS)*len(BORROES)*POR_IMAGEM} marcadores por família, com giro livre e inclinação de até 30°. '
       'Leitura: marcador achado com o número certo. Errado: número diferente no lugar, ou leitura onde não havia marcador.','',
       '| Família | Códigos errados | Menor lado com 99% de leitura, sem borrão | borrão de 2 px | 4 px | 8 px |','|---|---|---|---|---|---|']
    for fam,v in s['familias'].items():
        m=s['minimos'][fam]; px=lambda b:f'{m[b]} px' if m[b] else 'nenhum'
        L.append(f"| `{fam}` | {sum(x['errados'] for x in v)} em {sum(x['colocados'] for x in v)} | {px(0)} | {px(2)} | {px(4)} | {px(8)} |")
    L+=['',f"**Escolhida pela regra de D70:** `{f}`." if f else '**Nenhuma família cumpriu a regra de D70: as duas tiveram código errado.**','']
    for fam,v in s['familias'].items():
        L+=[f'**Leitura por lado e borrão, `{fam}`**','','| Lado | '+' | '.join(f'borrão {b} px' for b in BORROES)+' |','|---|'+'---|'*len(BORROES)]
        for t in TAMANHOS:
            c=[x for x in v if x['tamanho']==t]
            L.append(f'| {t} px | '+' | '.join(pct(x['certos'],x['colocados'])+(f" ({x['errados']} errados)" if x['errados'] else '') for x in c)+' |')
        L.append('')
    if not f:
        return '\n'.join(L)
    L+=['## Pulseiras na altura da mão','',f'Câmera a 1,2 m da prateleira, cobrindo 1,5 m; pulseira de {cs.MAO_MM[0]//10} a {cs.MAO_MM[1]//10} cm acima dela; mão a 1 m/s.','',
        '| Câmera | Pulseira | Lado na imagem | '+' | '.join(f'exposição {m} ms' if m else 'sem borrão' for m in EXPOSICOES)+' |','|---|---|---|'+'---|'*len(EXPOSICOES)]
    for res in cs.RESOLUCOES:
        for lado in LADOS_PULSEIRA:
            c=[x for x in s['aplicado'] if x['resolucao']==res and x['lado_mm']==lado]
            nota=lambda x:''.join(f' ({n} {t})' for n,t in ((x['errados'],'código errado'),(x['zona_errada'],'zona errada')) if n)
            L.append(f"| {res} | {lado} mm | {c[0]['lado_px']} px | "+' | '.join(pct(x['certos'],x['colocados'])+nota(x) for x in c)+' |')
    zonas={ms:sum(x['zona_errada'] for x in s['aplicado'] if x['exposicao_ms']==ms) for ms in EXPOSICOES}
    L+=['','Zona errada: código certo atribuído à zona vizinha, porque o borrão aumenta o lado aparente e o leitor supõe a pulseira mais alta. '
        +'; '.join(f"{'sem borrão' if not ms else f'{ms} ms'}: {n}" for ms,n in zonas.items())+'.']
    L+=['','## Lugar e zona das embalagens','','Metade parada na prateleira, metade levantada de 15 a 22 cm e inclinada até 30°. A geometria das imagens é a mesma que o leitor supõe: confirma o código, não o limite real.','',
        '| Câmera | Colocadas | Lidas | Lugar e zona certos | Errados |','|---|---|---|---|---|']
    for x in s['lugar']:
        L.append(f"| {x['resolucao']} | {x['colocados']} | {x['lidos']} | {pct(x['certos'],x['lidos'])} | {x['errados']} |")
    m=s['mexida']
    L+=['','## Câmera mexida','',f"Tolerância de {m['tolerancia_px']:.0f} px. Deslocada pela metade dela: {'segue lendo' if m['dentro_le'] else 'parou'}. "
        f"Deslocada três vezes a tolerância: {'para e avisa' if m['fora_para'] else 'continuou lendo'} (\"{m['aviso']}\"). "
        f"De volta ao lugar, {'continua parada até nova calibração' if m['continua_parado'] else 'voltou a ler sozinha'}; recalibrada, {'volta a ler' if m['recalibrado_le'] else 'não lê'}.",'',
        '## Velocidade','','| Câmera | Quadros por segundo | ms por quadro | CPU usada pelo leitor, em núcleos | Carga da máquina antes |','|---|---|---|---|---|']
    for x in s['velocidade']:
        L.append(f"| {x['resolucao']} | {x['por_segundo']:.1f} | {x['ms_por_quadro']} | {x['cpu_do_processo']:.2f} de {x['nucleos']} | {'—' if x['carga_maquina'] is None else f'{x['carga_maquina']:.0f}%'} |".replace('.',','))
    L+=['','## Cadeia inteira','',f'Simulador de equipamentos, {VISITAS} visitas, semente {s["semente"]}: cada quadro vira imagem 1080p, o leitor a lê e a captura recebe o resultado. '
        'Imagens idênticas são lidas uma vez. "Igual": a captura dá as mesmas observações, saídas, entradas e referências de quando recebe os quadros direto do simulador.','',
        '| Falha | Quadros | Imagens lidas | Sem lugar no desenho | Quadros recusados | Igual |','|---|---|---|---|---|---|']
    for x in s['cadeia']:
        L.append(f"| `{x['falha']}` | {x['quadros']} | {x['imagens_lidas']} | {x['sem_vaga']} | {x['nulos']} | {sim(x['igual'])} |")
    L+=['','**Marcadores pequenos ou borrados.** Regra 1.2.0 com anotação perfeita, contra a verdade do simulador.','',
        '| Caso | Certas, direto | lido | Erradas, direto | lido | Abstenções, direto | lido |','|---|---|---|---|---|---|---|']
    for x in s['degradada']:
        b,l=x['base'],x['lido']
        L.append(f"| {x['caso']} | {b['certa']} | {l['certa']} | {b['errada']} | {l['errada']} | {b['abstencao']} | {l['abstencao']} |")
    L+=['','## Aceite','','| Item | Cumprido |','|---|---|',
        f"| Nenhum código errado, na varredura e nas pulseiras | {sim(ok['nenhum_errado'])} |",f"| Pelo menos 10.000 marcadores na família escolhida | {sim(ok['dez_mil'])} |",
        f"| Lugar e zona certos em 99% das embalagens lidas | {sim(ok['lugar'])} |",f"| Câmera mexida para a entrega | {sim(ok['mexida'])} |",
        f"| Cadeia igual com marcadores grandes, em todas as falhas | {sim(ok['cadeia_igual'])} |",f"| Marcadores pequenos ou borrão não criam erro | {sim(ok['degradada_sem_erro'])} |",
        f"| 10 quadros por segundo ou mais em 1080p | {sim(ok['velocidade'])} |"]
    return '\n'.join(L)+'\n'
