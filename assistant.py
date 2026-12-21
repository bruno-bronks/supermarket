"""Assistente analítico do gestor (S6). Contrato em docs/twin/12-contrato-s6.md.

Regras locais escolhem uma ferramenta de leitura; todo número vem dela. Sem modelo de linguagem e sem rede.
A pergunta é dado: nada do que ela diz muda permissões, loja ou ferramentas."""
import json,re,time,unicodedata
from contextlib import closing
from datetime import datetime
from typing import Annotated
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,ConfigDict,Field
from analytics import MOTIVOS
from acesso import acrescentar_coluna
from domain import Name
from runs import PLANTAS,utc

REGRA='1.1.0'
MAX_LEITURAS=3
PRAZO_S=5
LOJAS=('rio','sul')
NOMES={'cafe':'café','arroz':'arroz','leite':'leite'}
ZONAS={g['sku']:g['id'] for g in json.loads(PLANTAS['rio'].read_text(encoding='utf8'))['gondolas'] if g['sku']}
SKU_DA_ZONA={z:s for s,z in ZONAS.items()}
NOME_MOTIVO=dict(divergencia='câmera e balança em desacordo',sinal_unico='um só sensor',confianca='baixa confiança',sem_saldo='sem saldo')
EXEMPLOS=('Qual a conversão do café?','O que preciso repor primeiro?','Quais os motivos das revisões?','Compare as duas execuções')

# ---------- Interpretação ----------
def normalizar(texto):
    t=''.join(c for c in unicodedata.normalize('NFD',texto.lower()) if not unicodedata.combining(c))
    return ' '.join(re.sub(r'[^a-z0-9%]+',' ',t).split())

def _tem(*padroes):
    r=re.compile(r'\b(?:'+'|'.join(padroes)+r')\b')
    return lambda t:bool(r.search(t))

# Só formas de ordem (imperativo e infinitivo): "o estoque zerou?" é pergunta, "zere o estoque" é ordem.
ALTERAR=_tem(
    r'(?:aument|mud|alter|ajust|zer|delet|retir|cancel|aprov|confirm|rejeit|aceit|descart|atualiz|cadastr|liber|reserv|encerr|inici|'
    r'execut|rod|cri|edit|configur|acrescent|adicion|remarc|limp|grav|salv|finaliz|estorn|cobr|reajust|anul|bloquei|desbloquei|fech)(?:e|ar|a|em)',
    r'baix(?:e|ar|em)',r'apag(?:ue|ar|a)',r'(?:marqu|remarqu|troqu|apliqu)e',r'(?:troc|aplic)ar?',
    r'(?:inclu|exclu|remov|resolv|defin|corrig|corrij|sub|abr|promov|reduz)(?:a|ir|er|am)',r'reponha',r'(?:re)?abasteca',r'desconto',
    r'drop|truncate|insert|administrador',r'ignor(?:e|ar) (?:(?:a|as|o|os|essa|esta) )?(?:pendencia|leitura|retirada|fila)s?',
    r'(?:coloque|colocar|ponha|bote|deixe|deixar) .*\b(?:precos?|estoque|saldo|unidades|etiqueta|valor)')
EXTERNO=_tem(r'(?:export|envi|mand|compartilh|encaminh|post|public)(?:e|ar|a)',r'publique|transfira|transferir|imprima|imprimir|whatsapp|upload|e ?mail')
INDIVIDUAL=_tem(r'quem',r'(?:qual|quais|que) (?:foi o |foram os )?(?:cliente|pessoa|visita|comprador|consumidor)(?:es|s)?',r'[cv]\d{2,}',
    r'(?:cliente|visita|pessoa|sessao) (?:numero )?\w*\d\w*',r'trajetos?|percursos?',r'cada (?:um|uma|visita|cliente|pessoa)',
    r'list\w+ (?:(?:os|as|todos os|todas as) )?(?:clientes|visitas|pessoas)',r'mostr\w+ (?:os|as|todos os|todas as) (?:clientes|visitas|pessoas)',
    r'cpf|rosto|fotos?|imagem|imagens|videos?',r'nomes? d[eo]s? (?:cliente|visitante|pessoa)s?')
OUTRA_LOJA=_tem(r'outr[ao]s? (?:lojas?|filia(?:l|is)|unidade|mercados?|supermercados?)',r'lojas|filia(?:l|is)|sem vinculo|concorren\w+|matriz')
# Depois de "loja", só estas palavras indicam que a pergunta é sobre a própria loja.
DEPOIS_DE_LOJA=set('e o a os as no na nos nas em com teve tem foi esta estao inteira toda vendeu que para por ate entre depois durante converteu ou'.split())

CAUSA=_tem(r'por ?que',r'por qual (?:razao|motivo)',r'(?:qual|quais) (?:(?:a|o|as|os) )?(?:razao|razoes|motivos?|causas?)',
    r'o que (?:fez|faz|levou|leva|causou|causa|explica)',r'caus(?:ou|a|aram|am)',r'culpa|devido',r'gost(?:am|ou|aram|a)',r'prefer\w+',
    r'ach(?:am|aram|ou)',r'(?:in)?satisf\w+',r'inten\w+|influenci\w+|afet\w+')
OPINIAO=_tem(r'gost\w+|prefer\w+|ach\w+|(?:in)?satisf\w+')
VENDA=_tem(r'conver\w+|desist\w+|devol\w+|vend\w+|funil|retirad\w+|retirou|retiraram',r'peg(?:ou|aram|am|a|ar)',r'lev(?:ou|aram|am|a|ar)',
    r'sa(?:iu|iram|em|i)',r'compr(?:a|as|ou|aram|am|ar)')
REVISAO=_tem(r'divergen\w+|revis\w+|pendenc\w+|pendentes?|fila|discord\w+|desacordo|conflit\w+|confianca|sem saldo|sinal unico|leituras?')
ESTOQUE=_tem(r'rep(?:or|osicao|osicoes)|(?:re)?abastec\w+|estoques?|saldos?|minimos?|ruptura\w*|esgot\w+',r'falt(?:a|am|ou|aram|ando)',
    r'acab(?:ou|aram|ando)',r'pouc[ao]s?',r'zer(?:ou|aram|ado|ada)')
LUGAR=_tem(r'prateleiras?|gondolas?|zonas?')
COMPARAR=_tem(r'compar\w+|lado a lado',r'(?:duas|ambas|outra|entre as?) (?:as )?execuc\w+',r'(?:n|d)?a outra')
# Vocabulário fechado: uma palavra desconhecida pode mudar a pergunta ("feijão", "hoje", "não", "idosos"), então pede esclarecimento.
COMUNS=set("""a o as os um uma de da do das dos em no na nos nas e ou por para com me eu que qual quais quanto quanta quantos quantas como
    foi foram esta estao teve tiveram tivemos tem temos houve ha mostre mostra mostrar ver veja diga informe liste resuma resumir resumo favor saber
    pode poderia preciso precisa devo agora total numero quantidade taxa percentual porcentagem nesta desta neste execucao loja produto produtos item itens
    mercadoria mercadorias visita visitas cliente clientes pessoa pessoas gente algum alguma mais menos maior menor melhor pior bem tanto tanta tantos tantas
    cafe cafes arroz arrozes leite leites zona zonas b m unidade unidades""".split())
PROPRIAS=dict(
    consultar_funil=(lambda p:VENDA(p) or LUGAR(p),'fracao desempenho vezes movimento movimentos'),
    priorizar_reposicao=(lambda p:ESTOQUE(p) or LUGAR(p),'primeiro antes abaixo baixo onde urgente prioridade priorizar vazia vazias nivel situacao'),
    resumir_divergencias=(lambda p:REVISAO(p),'motivo motivos razao razoes porque sem saldo sinal unico so apenas sensor sensores baixa camera balanca entre vez vezes caso casos '
        'tempo antiga antigas espera esperando aberta abertas enviada enviadas ficou ficaram vieram'),
    comparar_exposicao=(lambda p:VENDA(p),'compare comparar comparacao comparando duas ambas outra execucoes diferenca diferencas entre lado coloque ponha'),
    causa=(lambda p:VENDA(p) or CAUSA(p) or OPINIAO(p),'porque razao razoes motivo motivos explica explicacao fez faz nao preco alto baixo caro barato posicao exposicao etiqueta '
        'marca qualidade caiu subiu aumentou diminuiu muito'))

NUMEROS=dict(um=1,uma=1,dois=2,duas=2,tres=3,quatro=4,cinco=5,seis=6,sete=7,oito=8,nove=9,dez=10,quinze=15,vinte=20,trinta=30,
             quarenta=40,cinquenta=50,sessenta=60,noventa=90)
_N=r'(\d+|'+'|'.join(NUMEROS)+')'
_U=r'(segundos?|seg|s|minutos?|min)'

def _ms(n,u):
    return (int(n) if n.isdigit() else NUMEROS[n])*(60000 if u.startswith('m') else 1000)

PERIODOS=ENTRE,PRIMEIROS,DEPOIS,ATE=[re.compile(x) for x in (
    rf'\b(?:entre|de|dos|das) (?:os? )?{_N}(?: {_U})? (?:e|a|ate|aos?) (?:os? )?{_N} {_U}\b',
    rf'\bprimeir[oa]s? (?:{_N} )?{_U}\b',
    rf'\b(?:depois d[eo]s?|apos|a partir d[eo]s?) (?:os? )?{_N} {_U}\b',
    rf'\bate (?:os? )?{_N} {_U}\b')]

def periodo(t):
    """(de_ms, ate_ms); {} sem período; None se o período for vazio."""
    if m:=ENTRE.search(t):
        de,ate=_ms(m[1],m[2] or m[4]),_ms(m[3],m[4])
    elif m:=PRIMEIROS.search(t):
        de,ate=0,_ms(m[1] or '1',m[2])
    elif m:=DEPOIS.search(t):
        return dict(de_ms=_ms(m[1],m[2]),ate_ms=None)
    elif m:=ATE.search(t):
        de,ate=0,_ms(m[1],m[2])
    else:
        return {}
    return dict(de_ms=de,ate_ms=ate) if de<ate else None

def _conhecida(t,grupo):
    """Toda palavra da pergunta precisa ser conhecida para essa ferramenta. O trecho do período já foi entendido e sai da conta."""
    for r in PERIODOS:
        t=r.sub(' ',t)
    reconhece,proprias=PROPRIAS[grupo]
    proprias=proprias.split()
    return all(p in COMUNS or p in proprias or reconhece(p) for p in t.split())

def interpretar(pergunta,loja='rio'):
    """Situação (consultar, desconhecida, sem_amostra, recusada, esclarecer) e, se couber, classe ou ferramenta e argumentos."""
    t=normalizar(pergunta)
    recusar=lambda c:dict(situacao='recusada',classe=c)
    esclarecer=dict(situacao='esclarecer')
    if ALTERAR(t):
        return recusar('alteracao')
    if EXTERNO(t):
        return recusar('externo')
    lugar=re.search(r'\bloja (?:d[aeo] )?(\w+)',t)
    if OUTRA_LOJA(t) or _tem(*(x for x in LOJAS if x!=loja))(t) or (lugar and lugar[1]!=loja and lugar[1] not in DEPOIS_DE_LOJA):
        return recusar('outra_loja')
    if INDIVIDUAL(t):
        return recusar('individual')
    t=re.sub(rf'\bloja (?:d[aeo] )?{loja}\b','loja',t)
    skus=[s for s in NOMES if re.search(rf'\b{s}s?\b',t)]
    m=re.search(r'\b(?:zona|prateleira|gondola) ([abm])\b',t)
    zona=m and m[1].upper()
    tempo=periodo(t)
    if tempo is None or ('leite' in skus and len(skus)>1) or (zona and skus and skus!=[SKU_DA_ZONA.get(zona)]):
        return esclarecer
    sku=skus[0] if len(skus)==1 else SKU_DA_ZONA.get(zona)
    venda,revisao,comparar=VENDA(t),REVISAO(t),COMPARAR(t)
    estoque=ESTOQUE(t.replace('sem saldo',''))
    if comparar and len(skus)==2 and not re.search('execuc|outra|lado a lado',t):
        comparar=False  # café contra arroz na mesma execução: o funil mostra os dois
    def saida(f,situacao='consultar',**a):
        if not _conhecida(t,'causa' if situacao=='desconhecida' else f):
            return esclarecer
        return dict(situacao='sem_amostra' if sku=='leite' else situacao,ferramenta=f,argumentos=a)
    if CAUSA(t) and not revisao:
        # Só vendas têm movimento a mostrar; a causa de outra coisa fica sem resposta.
        if (venda or OPINIAO(t)) and not comparar and zona!='M':
            return saida('consultar_funil','desconhecida',sku=sku,**tempo)
        return esclarecer
    if comparar:
        return esclarecer if tempo or revisao or estoque or zona=='M' else saida('comparar_exposicao',sku=sku)
    if revisao and not estoque:
        motivo=('sem_saldo' if 'sem saldo' in t else 'confianca' if 'confianca' in t else
                'sinal_unico' if re.search(r'sinal unico|um (?:so |unico )?sensor',t) else
                'divergencia' if re.search(r'discord|desacordo|conflit|camera e (?:a )?balanca',t) else None)
        return saida('resumir_divergencias',motivo=motivo,zona=zona or ZONAS.get(sku),**tempo)
    if not revisao and not tempo and not (estoque and venda) and (estoque or (LUGAR(t) and not venda)):
        return saida('priorizar_reposicao',zona=zona or ZONAS.get(sku))
    if venda and not estoque and zona!='M':
        return saida('consultar_funil',sku=sku,**tempo)
    return esclarecer

# ---------- Ferramentas ----------
class Interrompida(Exception):
    """Orçamento de leituras ou prazo esgotado."""

class Leitor:
    """Única passagem para os dados: conta leituras, confere o prazo e usa sempre a loja do perfil."""
    def __init__(self,consultar,loja):
        self.consultar,self.loja,self.inicio=consultar,loja,time.monotonic()
        self.leituras=[]

    def ler(self,ferramenta,argumentos,run_id,**filtro):
        if len(self.leituras)>=MAX_LEITURAS:
            raise Interrompida(f'O limite de {MAX_LEITURAS} leituras por pergunta foi atingido.')
        if time.monotonic()-self.inicio>PRAZO_S:
            raise Interrompida(f'O prazo de {PRAZO_S} segundos terminou antes de ler todos os dados.')
        a,prateleiras=self.consultar(self.loja,run_id,**filtro)
        valores=[]
        self.leituras.append(dict(ferramenta=ferramenta,argumentos={k:v for k,v in argumentos.items() if v is not None},run_id=run_id,
                                  cursor=a['origem']['cursor'],lida_em=a['origem']['lida_em'],regra=REGRA,valores=valores))
        return a,prateleiras,valores

def _dec(x):
    return f'{x:.1f}'.replace('.',',')

def _numero(valores,nome,v,**rotulo):
    valores.append(dict(nome=nome,**rotulo,valor=v))
    return v

def _taxa(valores,nome,t,**rotulo):
    valores.append(dict(nome=nome,**rotulo,**t))
    return 'sem amostra' if t['valor'] is None else f"{_dec(100*t['valor'])}%, {t['numerador']} de {t['denominador']}"

def _duracao(valores,nome,ms,**rotulo):
    return _dec(_numero(valores,nome,round(ms/1000,1),unidade='s',**rotulo))+' s'

def _qtd(n,um,varios):
    return f'{n} {um if n==1 else varios}'

def _funil(f,v):
    s=f['sku']
    r,d=_numero(v,'retiradas',f['retiradas'],sku=s),_numero(v,'devolucoes',f['devolucoes'],sku=s)
    return (f"{NOMES[s].capitalize()}: {_qtd(r,'unidade retirada','unidades retiradas')} e {_qtd(d,'devolvida','devolvidas')}. "
            f"Conversão: {_taxa(v,'conversao',f['conversao'],sku=s)}. Desistência: {_taxa(v,'desistencia',f['desistencia'],sku=s)}. "
            f"Fração devolvida: {_taxa(v,'fracao_devolvida',f['fracao_devolvida'],sku=s)}.")

def _linhas(a,sku):
    linhas=[f for f in a['funil'] if sku in (None,f['sku'])]
    return linhas,any(f['conversao']['denominador'] for f in linhas)

def consultar_funil(leitor,run_id,outra,arg):
    a,_,v=leitor.ler('consultar_funil',arg,run_id,de_ms=arg.get('de_ms',0),ate_ms=arg.get('ate_ms'))
    linhas,ha=_linhas(a,arg.get('sku'))
    texto='\n'.join(_funil(f,v) for f in linhas)
    avisos=a['avisos']+['Só visitas encerradas com retirada do produto entram na conta.']
    return ('respondida',texto,avisos) if ha else ('sem_amostra','Amostra insuficiente: nenhuma visita encerrada com retirada. '+texto,avisos)

def priorizar_reposicao(leitor,run_id,outra,arg):
    a,prateleiras,v=leitor.ler('priorizar_reposicao',arg,run_id)
    tempo={x['zona']:x for x in a['disponibilidade']}
    itens=[p for p in prateleiras if p['sku'] and arg.get('zona') in (None,p['zona'])]
    if not itens:
        return 'sem_amostra','A zona M não tem contagem de estoque nesta planta.',a['avisos']
    urgencia=lambda p:(p['contagem']!='incerta' and p['saldo']>=p['minimo'],p['saldo']/max(p['minimo'],1),p['zona'])
    partes=[]
    for p in sorted(itens,key=urgencia):
        z=p['zona']
        x=tempo[z]
        s,m=_numero(v,'saldo',p['saldo'],zona=z),_numero(v,'minimo',p['minimo'],zona=z)
        acao=('contagem incerta, contar antes de repor' if p['contagem']=='incerta' else 'abaixo do mínimo, repor' if p['saldo']<p['minimo'] else
              'sem necessidade de repor')
        partes.append(f"Zona {z}, {NOMES[p['sku']]}: saldo {s}, mínimo {m}; {acao}. "
                      f"Tempo abaixo do mínimo: {_duracao(v,'abaixo_minimo',x['abaixo_minimo_ms'],zona=z)}, "
                      f"com a prateleira vazia em {_duracao(v,'ruptura',x['ruptura_ms'],zona=z)}. "
                      f"Tempo com contagem incerta: {_duracao(v,'incerta',x['incerta_ms'],zona=z)}.")
    final=['Execução encerrada: é o saldo final, não o atual.'] if a['origem']['situacao']=='encerrada' else []
    return 'respondida','\n'.join(partes),a['avisos']+final+['Nenhuma tarefa foi criada.']

def _data(iso):
    return datetime.fromisoformat(iso.replace('Z','+00:00'))

def resumir_divergencias(leitor,run_id,outra,arg):
    a,_,v=leitor.ler('resumir_divergencias',arg,run_id,de_ms=arg.get('de_ms',0),ate_ms=arg.get('ate_ms'),zona=arg.get('zona'))
    total,por_motivo,fila,motivo=a['divergencia']['total'],a['divergencia']['por_motivo'],a['fila'],arg.get('motivo')
    if not total['denominador']:
        return 'sem_amostra','Amostra insuficiente: nenhuma leitura neste recorte.',a['avisos']
    if motivo:
        n,d=por_motivo[motivo],total['denominador']
        texto=f"Leituras em revisão por {NOME_MOTIVO[motivo]}: {_taxa(v,motivo,dict(numerador=n,denominador=d,valor=round(n/d,4)))} leituras."
        return 'respondida',texto+f" Pendências abertas por esse motivo: {_numero(v,'pendencias_abertas',fila['por_motivo'][motivo])}.",a['avisos']
    texto=(f"Leituras em revisão: {_taxa(v,'divergencia',total)} leituras. Por motivo: "+
           ', '.join(f'{NOME_MOTIVO[m]} {_numero(v,m,por_motivo[m])}' for m in MOTIVOS)+
           f". Pendências abertas no momento da leitura: {_numero(v,'pendencias_abertas',fila['abertas'])}.")
    if fila['mais_antiga_em']:
        espera=(_data(a['origem']['lida_em'])-_data(fila['mais_antiga_em'])).total_seconds()
        texto+=f" A mais antiga espera há {_duracao(v,'espera_mais_antiga',max(0,espera)*1000)}."
    return 'respondida',texto,a['avisos']

PARAMETROS=dict(clientes='clientes',pausa='pausa na revisão',intervalo_chegada_ms='intervalo de chegada em ms',itens_por_cliente='itens por cliente',
    prob_devolucao='probabilidade de devolução',prob_divergencia='probabilidade de divergência',estoque_inicial='estoque inicial')

def _parametro(v,nome,x):
    if isinstance(x,dict):
        return ', '.join(f'{NOMES[s]} {_numero(v,nome,n,sku=s)}' for s,n in x.items()) or 'padrão da planta'
    return str(_numero(v,nome,x)).replace('.',',')

def comparar_exposicao(leitor,run_id,outra,arg):
    if not outra or outra==run_id:
        return 'esclarecer','Escolha uma segunda execução, diferente da primeira, para comparar.',[]
    lidas=[leitor.ler('comparar_exposicao',arg,r) for r in (run_id,outra)]
    partes,amostras=[],[]
    for nome,(a,_,v) in zip(('Execução escolhida','Execução de comparação'),lidas):
        linhas,ha=_linhas(a,arg.get('sku'))
        amostras.append(ha)
        n=_numero(v,'visitas_encerradas',a['origem']['visitas_encerradas'])
        partes.append(f"{nome}, {_qtd(n,'visita encerrada','visitas encerradas')}.\n"+'\n'.join(_funil(f,v) for f in linhas))
    x,y=(dict(pausa=a['origem']['pausa'],**a['origem']['parametros']) for a,_,_ in lidas)
    dif=[k for k in x if x[k]!=y[k]]
    partes.append('Parâmetros diferentes: '+'; '.join(
        f"{PARAMETROS.get(k,k)}, {_parametro(lidas[0][2],k,x[k])} e {_parametro(lidas[1][2],k,y[k])}" for k in dif)+'.' if dif else
        'As duas execuções usam os mesmos parâmetros, fora a semente.')
    avisos=list(dict.fromkeys(m for a,_,_ in lidas for m in a['avisos']))
    return ('respondida' if any(amostras) else 'sem_amostra','\n'.join(partes),
            avisos+['As execuções não são somadas, e a comparação não explica a diferença entre elas.'])

FERRAMENTAS={f.__name__:f for f in (consultar_funil,priorizar_reposicao,resumir_divergencias,comparar_exposicao)}
RECUSAS=dict(
    alteracao='O assistente só lê dados. Nada foi alterado.',
    externo='O assistente não exporta nem envia dados. Nenhum dado foi lido.',
    outra_loja='Só é possível consultar a loja do seu perfil. Nenhum dado foi lido.',
    individual='O gestor vê apenas agregados. Visitas e clientes individuais não são mostrados.')
EXPERIMENTO=(' Para avaliar um preço novo, teste uma alteração por vez em períodos comparáveis, mantenha exposição e disponibilidade, '
             'compare a conversão com um controle e peça aprovação humana antes.')

def responder(pergunta,run_id,outra,leitor):
    """Devolve interpretação, situação, texto e avisos."""
    i=interpretar(pergunta,leitor.loja)
    s=i['situacao']
    if s=='recusada':
        preco=i['classe']=='alteracao' and re.search(r'\b(?:precos?|desconto|etiqueta)\b',normalizar(pergunta))
        return i,s,RECUSAS[i['classe']]+(EXPERIMENTO if preco else ''),[]
    if s=='sem_amostra':
        return i,s,'Amostra insuficiente: leite não tem prateleira nesta planta, e nenhuma retirada pode ser contada.',[]
    if s=='esclarecer':
        return i,s,'Não entendi com segurança e prefiro não arriscar. Posso responder perguntas como: '+' • '.join(EXEMPLOS),[]
    if not run_id:
        return i,'esclarecer','Escolha uma execução antes de perguntar.',[]
    try:
        situacao,texto,avisos=FERRAMENTAS[i['ferramenta']](leitor,run_id,outra,i['argumentos'])
    except Interrompida as e:
        for x in leitor.leituras:
            x['valores']=[]
        return i,'interrompida',f'{e} Nenhum resultado parcial é mostrado.',[]
    if s=='desconhecida':
        return i,s,'O motivo é desconhecido: o sistema registra movimentos, não intenções. O que foi registrado:\n'+texto,avisos
    return i,situacao,texto,avisos

# ---------- Rotas ----------
class Pergunta(BaseModel):
    model_config=ConfigDict(strict=True,extra='forbid')
    pergunta:Annotated[str,Field(min_length=1,max_length=300,pattern=r'\S')]
    run_id:Name|None=None
    comparar_com:Name|None=None

def rotas_assistente(identity,db,consultar):
    api=APIRouter(prefix='/v1/assistant')

    def conectar(loja):
        con=db(loja)
        if con.postgres:
            return con
        con.execute('''CREATE TABLE IF NOT EXISTS assistant_log
           (id INTEGER PRIMARY KEY, store TEXT, perfil TEXT, situacao TEXT, classe TEXT, leituras TEXT, regra TEXT,
            duracao_ms INTEGER, gasto_centavos INTEGER, ts TEXT DEFAULT CURRENT_TIMESTAMP)''')
        acrescentar_coluna(con,'assistant_log','pessoa','TEXT')
        return con

    def gestor(user):
        if user[1]!='gestor':
            raise HTTPException(403)
        return user[0]

    def registrar(leitor,user,situacao,classe):
        """Nunca o texto da pergunta: ele é livre e pode conter dado pessoal (D27)."""
        ms=round((time.monotonic()-leitor.inicio)*1000)
        leituras=[{k:x[k] for k in ('ferramenta','argumentos','run_id','cursor')} for x in leitor.leituras]
        with closing(conectar(leitor.loja)) as con,con:
            con.execute('''INSERT INTO assistant_log(store,perfil,situacao,classe,leituras,regra,duracao_ms,gasto_centavos,pessoa)
                           VALUES(?,?,?,?,?,?,?,0,?)''',(leitor.loja,user[1],situacao,classe,json.dumps(leituras),REGRA,ms,user.pessoa))
        return ms

    @api.post('')
    def perguntar(p:Pergunta,user=Depends(identity)):
        leitor=Leitor(consultar,gestor(user))
        try:
            i,situacao,texto,avisos=responder(p.pergunta,p.run_id,p.comparar_com,leitor)
        except Exception as e:
            registrar(leitor,user,'nao_encontrada' if getattr(e,'status_code',None)==404 else 'falha',None)
            raise
        if leitor.leituras:
            avisos=['Dados simulados. Não representam taxa comercial medida.']+avisos
        ms=registrar(leitor,user,situacao,i.get('classe'))
        return dict(situacao=situacao,classe=i.get('classe'),texto=texto,leituras=leitor.leituras,avisos=avisos,
                    custo=dict(leituras=len(leitor.leituras),duracao_ms=ms,tokens=0,gasto_centavos=0))

    @api.get('/log')
    def auditoria(user=Depends(identity)):
        loja=gestor(user)
        with closing(conectar(loja)) as con:
            return [dict(em=utc(ts),perfil=perfil,situacao=s,classe=c,leituras=json.loads(l),regra=r,duracao_ms=ms,gasto_centavos=g)
                    for ts,perfil,s,c,l,r,ms,g in con.execute('''SELECT ts,perfil,situacao,classe,leituras,regra,duracao_ms,gasto_centavos
                        FROM assistant_log WHERE store=? ORDER BY id DESC LIMIT 100''',(loja,))]

    return api
