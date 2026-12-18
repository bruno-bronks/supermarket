"""Relatórios em Markdown. Toda taxa sai com numerador, denominador e intervalo de 95% (D20)."""
INDICADORES=dict(
    cobertura='Cobertura',acerto_quando_decide='Acerto quando decide',carrinho_completo='Carrinho completo, visitas sem revisão',
    taxa_revisao='Taxa de revisão',erro_silencioso_por_mil='Erros silenciosos por mil visitas',
    unidades_a_mais_por_mil='Unidades a mais por mil visitas',unidades_omitidas_por_mil='Unidades omitidas por mil visitas')
COLUNAS=dict(cafe='café',arroz='arroz',abstencao='abstenção',nao_detectada='não detectada')
AGUARDAM=('Calibração e peso bruto por embalagem','Deriva por temperatura','Sincronia entre dispositivos','Oclusão com pessoas reais',
    'Acerto e calibração da confiança da câmera','Troca de identidade','Reorganização da gôndola','Concordância entre dois anotadores')
AVISO=('Simulação com erros fictícios. Mede a regra de `shadow.py` sob essas hipóteses, não a qualidade de um equipamento. '
       'Nenhum valor serve como meta ou calibração de campo.')

def numero(x,casas=1):
    return f'{x:.{casas}f}'.replace('.',',')

def porcento(x):
    # 99,97% não pode aparecer como 100,0%, nem 0,03% como 0,0%.
    return numero(100*x,2 if 0<x<1 and round(100*x,1) in (0,100) else 1)+'%'

def medida(i,curta=False):
    if i['valor'] is None:
        return 'Sem amostra'
    f=numero if i.get('por_mil') else porcento
    ic=f"{f(i['ic95'][0])} a {f(i['ic95'][1])}"
    return f"{f(i['valor'])} ({ic})" if curta else f"{f(i['valor'])} | {i['numerador']} de {i['denominador']} | {ic}"

def tabela(cabecalho,linhas):
    return '\n'.join(['| '+' | '.join(cabecalho)+' |','|'+'---|'*len(cabecalho)]+['| '+' | '.join(map(str,l))+' |' for l in linhas])

def indicadores(r):
    linhas=[]
    for k,nome in INDICADORES.items():
        i=r['indicadores'][k]
        linhas.append([nome,*(['Sem amostra','—','—'] if i['valor'] is None else medida(i|dict(por_mil=k.endswith('_por_mil'))).split(' | '))])
    a=r['indicadores']['atraso_p95_ms']
    linhas.append(['Atraso p95, tempo virtual','Sem amostra' if a['valor'] is None else f"{a['valor']} ms",f"{a['amostra']} pareadas",'—'])
    return tabela(['Indicador','Valor','Contagem','Intervalo de 95%'],linhas)

def matriz(r):
    nomes=dict(cafe='café',arroz='arroz',nenhum='nenhuma interação')
    return tabela(['Real ↓ / previsto →',*COLUNAS.values()],
                  [[nomes[k],*(v[c] if k!='nenhum' or c in ('cafe','arroz') else '—' for c in COLUNAS)] for k,v in r['matriz'].items()])

def resultado(r):
    x=r['resultados']
    return (f"{r['visitas']} visitas e {r['interacoes']} interações: {x['certa']} certas, {x['errada']} erradas, {x['abstencao']} abstenções "
            f"e {x['nao_detectada']} não detectadas. Fora delas, {r['falsas']} hipóteses falsas e {r['revisoes_sem_interacao']} revisões sem interação. "
            f"Unidades em revisão: {r['unidades_em_revisao']}.")

def comparacao(d):
    """Regra atual × regra nova, nas mesmas observações."""
    cen=d['cenarios']
    ind=lambda x,k:medida(x['indicadores'][k]|dict(por_mil=k.endswith('_por_mil')),True)
    linhas=[[f'`{n}`',*(ind(x[r],k) for k in ('erro_silencioso_por_mil','taxa_revisao') for r in ('atual','nova')),
             x['criterio']['exigido'],{True:'sim',False:'**não**',None:'—'}[x['criterio']['cumprido']]] for n,x in cen.items()]
    ideal=cen['ideal']
    motivos=sorted({m for r in ('atual','nova') for m in ideal[r]['motivos']})
    parte=lambda r,m:f"{ideal[r]['motivos'].get(m,0)} ({porcento(ideal[r]['motivos'].get(m,0)/ideal[r]['interacoes'])})"
    espera=lambda x:'—' if (v:=x['indicadores']['atraso_p95_ms']['valor']) is None else numero(v/1000)+' s'
    nome=dict(ajuste='ajuste',avaliacao='avaliação')[d['faixa']]
    return '\n\n'.join(['## Regra atual × regra nova',
        f"Regra nova {d['versao_regra']}, com as três correções. Sementes de {nome} {', '.join(map(str,d['sementes']))}, {d['visitas']} visitas em cada uma.",
        tabela(['Cenário','Erros silenciosos por mil, atual','nova','Taxa de revisão, atual','nova','Exigido para os erros','Cumprido'],linhas),
        '**Custo sem falha alguma: motivos de revisão no cenário `ideal`, sobre todas as interações**',
        tabela(['Motivo','Atual','Nova'],[[m,parte('atual',m),parte('nova',m)] for m in motivos]),
        '**Outros efeitos**',
        tabela(['Cenário','Carrinho completo sem revisão, atual','nova','Espera p95 até ficar definitiva, atual','nova'],
               [[f'`{n}`',*(ind(x[r],'carrinho_completo') for r in ('atual','nova')),*(espera(x[r]) for r in ('atual','nova'))] for n,x in cen.items()]),
        'Na regra nova, a hipótese só fica definitiva na saída; por isso a espera vai até o fim da visita.'])

def detalhe(r):
    partes=[resultado(r),indicadores(r),'**Produto real × previsto, em interações**',matriz(r)]
    if any(r['erros_por_campo'].values()):
        partes.append('Campos incorretos nas erradas (uma pode ter vários): '+', '.join(
            f'{k} {v}' for k,v in r['erros_por_campo'].items())+'.')
    if r['motivos']:
        partes.append('Motivos das abstenções (uma pode ter vários): '+', '.join(f'{k} {v}' for k,v in r['motivos'].items())+'.')
    if r['por_zona']:
        partes.append(tabela(['Zona','certas','erradas','abstenções','não detectadas'],[[z,*x.values()] for z,x in r['por_zona'].items()]))
    return '\n\n'.join(partes)

def parametros(c):
    itens=[f'{k} {v}' for k,v in c['situacoes'].items()]+[f"{f} ({', '.join(f'{k} {v}' for k,v in p.items())})" for f,p in c['falhas'].items()]
    if 'campanha' in c:
        itens.append(f"pesos da campanha {c['campanha']}")
    return '; '.join(itens) or 'nenhuma falha'

NOTAS=('**Como ler.** Par formado por zona e horário, até 1 s de diferença se a campanha não disser outra, sem olhar o conteúdo. Proporções usam o intervalo de Wilson; '
    'taxas por mil visitas, reamostragem por visita. Com zero casos, o limite superior é 3 dividido pelo número de visitas. '
    'Os intervalos supõem visitas independentes, e uma troca de identidade afeta duas: nesses cenários eles podem ser estreitos demais. '
    'Na conta de unidades, o que foi para revisão fica fora, e erros opostos na mesma visita podem se cancelar.')

def pendencias():
    return '## Aguardam bancada real\nNenhum destes ensaios foi executado:\n'+'\n'.join('- '+x for x in AGUARDAM)

def uma_avaliacao(r):
    c=r['cenario']
    if c:
        titulo,aviso=f"# Bancada virtual • {c['cenario']}",AVISO
        origem=f"Semente {c['semente']} (faixa de {c['faixa']}), versão {c['versao']}. Erros simulados: {parametros(c)}."
    elif k:=r.get('captura'):
        titulo,aviso=f"# Bancada • equipamento {k['equipamento']}",AVISO+' Os anotadores também são simulados.'*bool(k['anotadores'])
        origem=f"Semente {k['semente']}, {k['visitas']} visitas, defeito: {k['falha']}, versão {k['versao']}."
        if k['avisos']:
            origem+=' Avisos da captura: '+', '.join(f'{a} {n}' for a,n in k['avisos'].items())+'.'
    else:
        titulo,aviso,origem='# Bancada','Sem cenario.json: origem dos dados não informada.',''
    g=r.get('regra')
    regra=f"Regra da fusão: {g['regra']}{' '+g['versao'] if g['versao'] else ''}." if g else ''
    if k:=r.get('campanha'):
        regra+=f" Campanha {k['id']}, com pareamento de até {k['tolerancia_pareamento_ms']} ms."
    if k:=r.get('conciliacao'):
        regra+=f" Anotadores: {medida(k['concordancia'],True)} de concordância, {k['divergentes']} divergências decididas pela terceira pessoa."
    return '\n\n'.join(x for x in (titulo,aviso,origem,regra,detalhe(r),NOTAS,pendencias()) if x)+'\n'

def conciliacao(r):
    def lado(x):
        return 'nada' if x is None else f"{x['cartao']} {x['acao']} {x['unidades']} {COLUNAS[x['sku']]}"
    abertas=[d for d in r['divergencias'] if d['decisao'] is None]
    c=r['concordancia']
    partes=[f"Concordância: {medida(c,True)}, {c['numerador']} de {c['denominador']}. Divergências: {r['divergentes']}, {r['pendentes']} sem decisão."]
    if r['sem_entrada']:
        partes.append('Cartões sem entrada lida: '+', '.join(r['sem_entrada'])+'. As interações deles não têm rastro para conferir.')
    if abertas:
        partes.append(tabela(['Divergência','Instante','Zona','Anotador 1','Anotador 2'],
                             [[d['id'],numero(d['t_ms']/1000)+' s',d['zona'],lado(d['anotador_1']),lado(d['anotador_2'])] for d in abertas]))
    else:
        partes.append('Anotação pronta.')
    return '\n\n'.join(partes)

def ensaios(d):
    cen=d['cenarios']
    partes=['# Ensaios da bancada virtual',AVISO,
        f"Versão {d['versao']}. Sementes de avaliação {', '.join(map(str,d['sementes']))}, com {d['visitas']} visitas em cada uma.",
        '## Seis variações do piloto',
        tabela(['Variação','Esperado','Obtido','Igual'],[[x['nome'],x['esperado'],x['obtido'],'sim' if x['igual'] else '**não**'] for x in d['piloto']]),
        '## RF10 simulado',
        f"{d['repeticoes_rf10']} repetições por linha. Na coluna com falha, a câmera erra com as taxas do cenário `combinado`. RF10 continua pendente até a bancada real.",
        tabela(['Situação','Câmera','Interações','Certas','Erradas','Abstenções','Não detectadas','Erradas sobre interações'],
               [[x['nome'],x['camera'],x['interacoes'],*x['resultados'].values(),medida(x['erradas'],True)] for x in d['rf10']]),
        'Na retirada cruzada, a balança junta as duas pessoas em uma só leitura quando elas estão a menos de 1 s: uma interação recebe essa leitura e a outra conta como não detectada. As unidades desta entram em omitidas, mesmo que a leitura conjunta tenha ido para revisão.',
        '## Cenários',
        tabela(['Cenário','Interações','Certas','Erradas','Abstenções','Não detectadas','Acerto quando decide','Erros silenciosos por mil visitas','Taxa de revisão'],
               [[f'`{n}`',x['interacoes'],*x['resultados'].values(),medida(x['indicadores']['acerto_quando_decide'],True),
                 medida(x['indicadores']['erro_silencioso_por_mil']|dict(por_mil=True),True),medida(x['indicadores']['taxa_revisao'],True)] for n,x in cen.items()]),
        'Sem falha alguma, a regra já se abstém na zona M quando o peso serve para 1 arroz ou 2 cafés. Esse custo está em todos os cenários.',
        *([comparacao(d['comparacao'])] if 'comparacao' in d else []),
        NOTAS]
    for n,x in cen.items():
        partes+=[f'## Cenário `{n}`',f'Erros simulados: {parametros(x)}.',detalhe(x)]
    return '\n\n'.join(partes+[pendencias()])+'\n'
