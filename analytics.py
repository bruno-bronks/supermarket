"""Agregados de uma execução para o gestor (S4). Definições em docs/twin/06-inteligencia.md e 10-contrato-s4.md.

Funções puras sobre os registros. Nenhuma visita aparece no resultado."""
from collections import Counter,defaultdict
from insights import suggest

CELULA_M=.5
PASSO_MS=50
ALCANCE_M=1
MOTIVOS=('divergencia','sinal_unico','confianca','sem_saldo')
FONTE='Trajeto gerado pelo simulador, não medido por câmera'

def taxa(n,d):
    return dict(numerador=n,denominador=d,valor=round(n/d,4) if d else None)

def faixa(g):
    """Retângulo da zona: até 1 m de cada lado da gôndola."""
    (x,z),l,p=g['centro'],g['largura']/2+ALCANCE_M,g['profundidade']/2
    return x-l,x+l,z-p,z+p

def ocupacao(caminhos,planta,de,ate,zona):
    """Milissegundos por célula e por zona, em passos de 50 ms dentro do período."""
    colunas,linhas=(int(-(-planta[k]//CELULA_M)) for k in ('largura','profundidade'))
    faixas={g['id']:faixa(g) for g in planta['gondolas'] if zona in (None,g['id'])}
    celulas=Counter()
    zonas=defaultdict(Counter)
    for visita,caminho in caminhos.items():
        for (t0,x0,z0),(t1,x1,z1) in zip(caminho,caminho[1:]):
            a,b=max(t0,de),min(t1,ate)
            passo=b-a if (x0,z0)==(x1,z1) else PASSO_MS
            while a<b:
                fim=min(a+passo,b)
                k=((a+fim)/2-t0)/(t1-t0)
                x,z=x0+(x1-x0)*k,z0+(z1-z0)*k
                dentro=[i for i,(xa,xb,za,zb) in faixas.items() if xa<=x<xb and za<=z<=zb]
                for i in dentro:
                    zonas[i][visita]+=fim-a
                if zona is None or dentro:
                    celulas[min(int(x/CELULA_M),colunas-1),min(int(z/CELULA_M),linhas-1)]+=fim-a
                a=fim
    mapa=dict(celula_m=CELULA_M,colunas=colunas,linhas=linhas,unidade='pessoa-segundos',fonte=FONTE,
              maximo=max(celulas.values(),default=0)/1000,
              celulas=[[c,l,ms/1000] for (c,l),ms in sorted(celulas.items())])
    permanencia=[dict(zona=i,visitas=len(v),pessoa_segundos=sum(v.values())/1000,
                      media_s=round(sum(v.values())/1000/len(v),2) if v else None)
                 for i in faixas for v in [zonas[i]]]
    return mapa,permanencia

def agregar(registros,planta,inicial,de,ate,zona):
    gondolas={g['sku']:g for g in planta['gondolas'] if g['sku'] and zona in (None,g['id'])}
    limite=float('inf') if ate is None else ate
    no_periodo=lambda t:de<=t<limite
    caminhos,abertura,estados=defaultdict(list),{},{}
    movimentos=defaultdict(Counter)
    leituras,motivos=0,Counter()
    repor={k:Counter() for k in gondolas}
    tempos={k:Counter() for k in gondolas}
    estoque={k:dict(saldo=v,contagem='confirmada') for k,v in inicial.items()}
    agora=0

    def decorrer(ate_ms):
        """Soma o tempo passado com o estoque que vigorava."""
        dt=min(ate_ms,limite)-max(agora,de)
        if dt<=0:
            return
        for sku,g in gondolas.items():
            e=estoque[sku]
            tempos[sku]['observado']+=dt
            if e['contagem']!='confirmada':
                tempos[sku]['incerta']+=dt
            else:
                tempos[sku]['ruptura']+=dt*(e['saldo']==0)
                tempos[sku]['abaixo']+=dt*(e['saldo']<g['minimo'])

    for r in registros:
        e=r.get('evento')
        if e:
            s=e['session']
            if r['quadro']:
                # Revisão e prateleira não têm instante próprio: vale o maior já gravado.
                t=r['quadro']['caminho'][-1][0]
                if t>agora:
                    decorrer(t)
                    agora=t
                caminhos[s]+=r['quadro']['caminho']
            abertura.setdefault(s,agora)
            antes=estados.get(s,{}).get('cart',{})
            for sku,n in r['estado']['cart'].items():
                d=n-antes.get(sku,0)
                if d:
                    movimentos[s][sku,'pegar' if d>0 else 'devolver']+=1
            estados[s]=r['estado']
            if e['kind']=='observar' and e['sku'] in gondolas and no_periodo(agora):
                leituras+=1
                if r['estado']['pending']:
                    motivos[r['estado']['pending']['motivo']]+=1
        elif r['operacao']['tipo']=='confirmar' and r['operacao']['sku'] in gondolas and no_periodo(agora):
            o=r['operacao']
            repor[o['sku']].update(tarefas=1,repostos=o['reposto'],diferenca=o['diferenca'])
        estoque=r['estoque']

    amostra=[s for s,t in abertura.items() if no_periodo(t)]
    encerradas=[s for s in amostra if estados[s]['closed']]
    funil=[]
    for sku in gondolas:
        com=[s for s in encerradas if movimentos[s][sku,'pegar']]
        compra=sum(estados[s]['cart'].get(sku,0)>0 for s in com)
        pegou,devolveu=(sum(movimentos[s][sku,a] for s in com) for a in ('pegar','devolver'))
        funil.append(dict(sku=sku,retiradas=pegou,devolucoes=devolveu,conversao=taxa(compra,len(com)),
                          desistencia=taxa(len(com)-compra,len(com)),fracao_devolvida=taxa(devolveu,pegou)))
    mapa,permanencia=ocupacao(caminhos,planta,de,limite,zona)
    return dict(
        visitas_abertas=len(amostra)-len(encerradas),visitas_encerradas=len(encerradas),duracao_ms=agora,funil=funil,
        sugestoes=suggest([dict(sku=f['sku'],sessoes_com_retirada=f['conversao']['denominador'],
                                conversao=f['conversao']['valor']) for f in funil]),
        divergencia=dict(total=taxa(sum(motivos.values()),leituras),por_motivo={m:motivos[m] for m in MOTIVOS}),
        disponibilidade=[dict(sku=k,zona=gondolas[k]['id'],ruptura_ms=v['ruptura'],abaixo_minimo_ms=v['abaixo'],
                              incerta_ms=v['incerta'],observado_ms=v['observado']) for k,v in tempos.items()],
        reposicao=[dict(sku=k,**{c:v[c] for c in ('tarefas','repostos','diferenca')}) for k,v in repor.items()],
        permanencia=permanencia,mapa=mapa)
