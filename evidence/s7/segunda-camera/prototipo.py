"""Protótipo da segunda câmera virtual (contrato 25, D124 a D126). Só sementes de ajuste, 21 e 22. Precisa de requirements-bancada.txt.

python evidence/s7/segunda-camera/prototipo.py

Fase 1: as três posições candidatas da câmera 2, com cobre_nas_duas 0,5, em `dificil` e 12/15 mm, contra uma câmera só.
Escolha, fixada antes da rodada: vence a candidata com menos gestos sem pulseira em `dificil`, somadas as duas sementes;
empate, menos em 12/15 mm; depois, a primeira da lista.
Parada (D126): se a escolhida não tiver menos gestos sem pulseira que uma câmera só em `dificil`, a fase 2 não roda.
Fase 2: a escolhida com cobre_nas_duas 0 e 1, em `dificil`.
Grava uma linha JSON por captura em prototipo.jsonl e o resumo em prototipo.txt."""
import json,os,sys,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
RAIZ=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(RAIZ))
AQUI=Path(__file__).parent
SEMENTES=(21,22); VISITAS=60; PROCESSOS=4
PERFIS={'dificil':dict(condicoes='dificil'),'12/15 mm':dict(lado_pulseira_mm=12,lado_embalagem_mm=15)}
CANDIDATAS={'18°':dict(y_mm=300.0,altura_mm=1200.0,mira_y_mm=-100.0,cobertura_mm=1500.0),
            '27°':dict(y_mm=500.0,altura_mm=1200.0,mira_y_mm=-100.0,cobertura_mm=1500.0),
            '28° alta':dict(y_mm=700.0,altura_mm=1500.0,mira_y_mm=-100.0,cobertura_mm=1500.0)}

def executar(tarefa):
    from simulator.bancada import camera_virtual,captura,conciliacao,equipamentos,fusao
    from simulator.bancada.avaliador import julgar,resumir
    from simulator.bancada.marcadores_ensaio import _perfeito
    s,perfil,candidata,cobre=tarefa; t0=time.perf_counter()
    e,c,v=equipamentos.simular(s,VISITAS,'nenhuma')
    kw=dict(PERFIS[perfil])
    if candidata:
        kw|=dict(cameras=2,cobre_nas_duas=cobre,segunda=CANDIDATAS[candidata])
    lidos,k=camera_virtual.ler(e,s,**kw)
    x=captura.montar(lidos,c)
    _,a=conciliacao.conciliar([_perfeito(v,x['marcos'],d) for d in (5000,900000)],x['marcos'],x['entradas'],[])
    p=fusao.prever(x['observacoes'],x['saidas'],campanha=c,referencias=x['referencias'])
    r=resumir([julgar(a,p,c.tolerancia_pareamento_ms)])['resultados']
    leitura={n:k[n] for n in ('pulseiras_perdidas','pulseiras_a_mais','codigos_errados','pulseiras_so_camera_2','desencontros','recusados') if n in k}
    return dict(semente=s,perfil=perfil,candidata=candidata or 'uma câmera',cobre_nas_duas=cobre if candidata else None,
                camera=fusao.medir_camera(x['observacoes'],p),certa=r['certa'],errada=r['errada'],abstencao=r['abstencao'],
                leitura=leitura,segundos=round(time.perf_counter()-t0))

def rodar(lista,saida):
    with ProcessPoolExecutor(PROCESSOS) as ex:
        for r in ex.map(executar,lista):
            saida.append(r)
            print(f"{time.strftime('%H:%M')} {r['semente']} {r['perfil']} {r['candidata']} {r['cobre_nas_duas']}: "
                  f"{r['camera']['sem_pulseira']} sem pulseira; {r['certa']} • {r['errada']} • {r['abstencao']}; {r['segundos']} s",flush=True)

def soma(rs,perfil,candidata,cobre=None,campo='sem_pulseira'):
    return sum(r['camera'][campo] if campo in r['camera'] else r[campo] for r in rs
               if r['perfil']==perfil and r['candidata']==candidata and (cobre is None or r['cobre_nas_duas']==cobre))

def main():
    inicio=time.strftime('%Y-%m-%d %H:%M'); rs=[]
    fase1=[(s,p,None,None) for p in PERFIS for s in SEMENTES]+[(s,p,n,.5) for n in CANDIDATAS for p in PERFIS for s in SEMENTES]
    print(f'Fase 1: {len(fase1)} capturas, {PROCESSOS} processos',flush=True)
    rodar(fase1,rs)
    escolhida=min(CANDIDATAS,key=lambda n:(soma(rs,'dificil',n,.5),soma(rs,'12/15 mm',n,.5),list(CANDIDATAS).index(n)))
    base=soma(rs,'dificil','uma câmera'); com=soma(rs,'dificil',escolhida,.5); segue=com<base
    linhas=[f'Protótipo da segunda câmera, sementes {SEMENTES}, {VISITAS} visitas, anotação perfeita, regra 1.5.0. De {inicio}.','',
            'Somadas as duas sementes: gestos sem pulseira; retiradas certas • erradas • em revisão.','']
    for p in PERFIS:
        linhas.append(f'{p}, uma câmera: {soma(rs,p,"uma câmera")} sem pulseira; '
                      f'{soma(rs,p,"uma câmera",campo="certa")} • {soma(rs,p,"uma câmera",campo="errada")} • {soma(rs,p,"uma câmera",campo="abstencao")}')
        for n in CANDIDATAS:
            linhas.append(f'{p}, câmera 2 {n}, cobre_nas_duas 0,5: {soma(rs,p,n,.5)} sem pulseira; '
                          f'{soma(rs,p,n,.5,"certa")} • {soma(rs,p,n,.5,"errada")} • {soma(rs,p,n,.5,"abstencao")}')
    linhas+=['',f'Escolhida: {escolhida} {json.dumps(CANDIDATAS[escolhida])}',
             f'Parada (D126): dificil com uma câmera {base}, com a escolhida {com}: {"segue para a fase 2" if segue else "PARA: a câmera 2 não diminuiu os gestos sem pulseira"}']
    if segue:
        fase2=[(s,'dificil',escolhida,c) for c in (0.0,1.0) for s in SEMENTES]
        print(f'Fase 2: {len(fase2)} capturas',flush=True)
        rodar(fase2,rs)
        for c in (0.0,.5,1.0):
            linhas.append(f'dificil, câmera 2 {escolhida}, cobre_nas_duas {c:g}: {soma(rs,"dificil",escolhida,c)} sem pulseira; '
                          f'{soma(rs,"dificil",escolhida,c,"certa")} • {soma(rs,"dificil",escolhida,c,"errada")} • {soma(rs,"dificil",escolhida,c,"abstencao")}')
    linhas.append(f'Fim: {time.strftime("%Y-%m-%d %H:%M")}; {os.cpu_count()} núcleos, {PROCESSOS} processos.')
    (AQUI/'prototipo.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rs),encoding='utf8',newline='\n')
    (AQUI/'prototipo.txt').write_text('\n'.join(linhas)+'\n',encoding='utf8',newline='\n')
    print('\n'.join(linhas))

if __name__=='__main__':
    main()
