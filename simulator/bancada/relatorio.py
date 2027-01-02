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
    """Regra nova anterior × regra nova, nas mesmas observações."""
    cen=d['cenarios']; va,vn=d['versao_anterior'],d['versao_regra']; lados=('anterior','nova')
    ind=lambda x,k:medida(x['indicadores'][k]|dict(por_mil=k.endswith('_por_mil')),True)
    linhas=[[f'`{n}`',*(ind(x[r],k) for k in ('erro_silencioso_por_mil','taxa_revisao') for r in lados),
             x['criterio']['exigido'],{True:'sim',False:'**não**',None:'—'}[x['criterio']['cumprido']]] for n,x in cen.items()]
    def motivos(nome):
        c=cen[nome]; ms=sorted({m for r in lados for m in c[r]['motivos']})
        parte=lambda r,m:f"{c[r]['motivos'].get(m,0)} ({porcento(c[r]['motivos'].get(m,0)/c[r]['interacoes'])})"
        return tabela(['Motivo',va,vn],[[m,parte('anterior',m),parte('nova',m)] for m in ms])
    espera=lambda x:'—' if (v:=x['indicadores']['atraso_p95_ms']['valor']) is None else numero(v/1000)+' s'
    nome=dict(ajuste='ajuste',avaliacao='avaliação')[d['faixa']]
    partes=[f'## Regra {va} × regra {vn}',
        f"Mesmas observações. Sementes de {nome} {', '.join(map(str,d['sementes']))}, {d['visitas']} visitas em cada uma.",
        tabela(['Cenário',f'Erros silenciosos por mil, {va}',vn,f'Taxa de revisão, {va}',vn,'Exigido para os erros','Cumprido'],linhas),
        '**Custo sem falha alguma: motivos de revisão no cenário `ideal`, sobre todas as interações**',motivos('ideal'),
        '**Motivos de revisão no cenário `duas_pessoas`**',motivos('duas_pessoas'),
        '**Outros efeitos**',
        tabela(['Cenário',f'Carrinho completo sem revisão, {va}',vn,f'Espera p95 até ficar definitiva, {va}',vn],
               [[f'`{n}`',*(ind(x[r],'carrinho_completo') for r in lados),*(espera(x[r]) for r in lados)] for n,x in cen.items()])]
    if t:=d.get('sensibilidade'):
        partes+=[f'**Sensibilidade da regra {vn}.** q: parcela das pessoas não contadas no instante que continua escondida na janela. '
                 'f: parcela das retiradas sem segunda pessoa em que a janela vê alguém de passagem. Valores inventados; só a bancada real os mede.',
                 tabela(['Cenário','q','f','Erros silenciosos por mil','Taxa de revisão'],
                        [[f"`{x['cenario']}`",numero(x['q'],2),numero(x['f'],2),medida(x['erro_silencioso_por_mil']|dict(por_mil=True),True),
                          medida(x['taxa_revisao'],True)] for x in t])]
    return '\n\n'.join(partes)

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

def protecao(p):
    """D148: só relatado. O palpite é o que uma regra sem a revisão decidiria; nada aqui volta para a previsão."""
    if not p or not p['revisoes']:
        return ''
    x=p['classes']
    linhas=[[k or 'nenhum',v['revisoes'],v['evitou erro'],v['custou'],v['sem palpite'],
             ', '.join(f'{a} {b}' for a,b in v['campos'].items()) or '—'] for k,v in p['por_combinacao'].items()]
    return '\n\n'.join(['## O que cada revisão evita',
        f"Para cada revisão, o palpite segue a câmera para o produto e o peso para as unidades e a ação, e é julgado como hipótese. "
        f"Das {p['revisoes']} revisões, {x['evitou erro']} evitaram erro, {x['custou']} custaram uma decisão certa e {x['sem palpite']} não tinham dado para um palpite. "
        f"{p['sem_interacao']} não correspondem a nenhuma interação. Só relatado: o palpite é uma regra possível, não a única.",
        tabela(['Motivos da revisão','Revisões','Evitou erro','Custou','Sem palpite','Campos que o palpite erraria'],linhas)])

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
        if v:=k.get('camera'):
            numero=lambda x:f'{x:g}'.replace('.',',')
            origem+=(f" Câmera virtual: {v['resolucao']}, exposição de {numero(v['exposicao_ms'])} ms, marcadores de {numero(v['lado_pulseira_mm'])} mm na pulseira"
                     f" e {numero(v['lado_embalagem_mm'])} mm na embalagem. {v['quadros_diferentes']} de {v['quadros']} quadros diferentes da cena:"
                     f" {v['embalagens_perdidas']} embalagens perdidas, {v['lugar_trocado']} com lugar trocado, {v['pulseiras_perdidas']} pulseiras perdidas"
                     f" e {v['pulseiras_a_mais']} a mais; {v['recusados']} quadros recusados pelo leitor.")
            if 'condicoes' in v:   # contrato 21
                origem+=f" Condições da imagem: {v['condicoes']}; {v['codigos_errados']} códigos lidos que não estavam na cena."
    else:
        titulo,aviso,origem='# Bancada','Sem cenario.json: origem dos dados não informada.',''
    g=r.get('regra')
    regra=f"Regra da fusão: {g['regra']}{' '+g['versao'] if g['versao'] else ''}." if g else ''
    if g and g.get('sem_janela'):
        regra+=f" {g['sem_janela']} observações sem contagem na janela: nelas, a regra agiu como a anterior."
    if g and (v:=g.get('camera')) and v['gestos']:
        regra+=(f" Gestos sem pulseira com a câmera ligada: {v['sem_pulseira']} de {v['gestos']};"
                f" {v['revisadas']} hipóteses foram à revisão por câmera perdendo pulseiras.")
    if (j:=r.get('janela')) and (j['q']['denominador'] or j['f']['denominador']):
        regra+=(f" Janela de pessoas medida na anotação: q {medida(j['q'],True)} sobre {j['q']['denominador']} pessoas não contadas no instante, "
                f"f {medida(j['f'],True)} sobre {j['f']['denominador']} retiradas sem outra pessoa.")
    if k:=r.get('campanha'):
        regra+=f" Campanha {k['id']}, com pareamento de até {k['tolerancia_pareamento_ms']} ms."
    if k:=r.get('conciliacao'):
        regra+=f" Anotadores: {medida(k['concordancia'],True)} de concordância, {k['divergentes']} divergências decididas pela terceira pessoa."
    return '\n\n'.join(x for x in (titulo,aviso,origem,regra,detalhe(r),protecao(r.get('protecao')),NOTAS,pendencias()) if x)+'\n'

def conciliacao(r):
    def lado(x):
        return 'nada' if x is None else f"{x['cartao']} {x['acao']} {x['unidades']} {COLUNAS[x['sku']]}"
    abertas=[d for d in r['divergencias'] if d['decisao'] is None]
    c=r['concordancia']
    partes=[f"Concordância: {medida(c,True)}, {c['numerador']} de {c['denominador']}. Divergências: {r['divergentes']}, {r['pendentes']} sem decisão."]
    if r.get('outra_pessoa_divergente'):
        partes.append(f"Em {r['outra_pessoa_divergente']} interações iguais, os anotadores divergiram sobre outra pessoa ao alcance; nelas, o campo fica desconhecido.")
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
