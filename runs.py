"""Execuções com estoque compartilhado (S3), fila, prateleiras e agregados (S4).
Contratos em docs/twin/09-contrato-s3.md e docs/twin/10-contrato-s4.md.

As rotas e tabelas da v0.2 não são usadas nem alteradas aqui."""
import asyncio,hashlib,json,os,secrets,sqlite3,threading
from collections import OrderedDict
from contextlib import closing
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
from typing import Annotated,Literal
from fastapi import APIRouter,Depends,Header,HTTPException,Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel,ConfigDict,Field,RootModel
from acesso import acrescentar_coluna,ainda_vale
from analytics import MOTIVOS,agregar
from domain import PRICE,SKU,Event,Name,apply,empty

# A loja vem do perfil. Só rio tem planta no laboratório.
PLANTAS={'rio':Path(__file__).resolve().parent/'examples'/'loja.json'}
INTERVALO_LEITURA=.25
ATIVIDADE_S=15
CONFERENCIA_S=5        # acesso retirado encerra o acompanhamento
LIMITE_ATALHO=16       # execuções guardadas por processo
Prob=Annotated[float,Field(ge=0,le=1)]

class Fechado(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)

class Parametros(Fechado):
    clientes:int=Field(ge=1,le=50)
    intervalo_chegada_ms:int=Field(ge=50,le=600000)
    itens_por_cliente:int=Field(ge=1,le=6)
    prob_devolucao:Prob=0
    prob_divergencia:Prob=0
    estoque_inicial:dict[SKU,Annotated[int,Field(ge=0)]]={}

class NovaExecucao(Fechado):
    id:Name
    semente:int=Field(ge=0,le=2**53-1)
    modo:Literal['simulado']
    motor_versao:str=Field(min_length=1,max_length=20)
    parametros:Parametros
    # Com 'visita', os demais clientes seguem durante a revisão e a semente deixa de garantir o mesmo resumo.
    pausa:Literal['execucao','visita']='execucao'

class Quadro(Fechado):
    """Apresentação da cena. Nunca participa das regras de carrinho ou estoque."""
    zona:Literal['A','B','M']|None=None
    caminho:list[Annotated[list[int|float],Field(min_length=3,max_length=3)]]=Field(min_length=1,max_length=2000)

class Registro(Fechado):
    evento:Event
    quadro:Quadro|None=None
    justificativa:Literal['evidencia_conferida','contagem_fisica','leitura_invalida','outro']|None=None

Unidades=Annotated[int,Field(ge=0,le=999)]
Zona=Literal['A','B','M']

class Reservar(Fechado):
    id:Name
    tipo:Literal['reservar']
    zona:Zona

class Liberar(Fechado):
    id:Name
    tipo:Literal['liberar']
    tarefa:Name

class Confirmar(Fechado):
    """contado: unidades vistas antes de repor. base: último cursor conhecido ao contar."""
    id:Name
    tipo:Literal['confirmar']
    tarefa:Name
    contado:Unidades
    reposto:Unidades
    base:int=Field(ge=0)

class Operacao(RootModel):
    root:Annotated[Reservar|Liberar|Confirmar,Field(discriminator='tipo')]

class Projecao:
    """Estado da execução, reconstruído dos registros em ordem de cursor."""
    def __init__(self,inicial,planta,pausa='execucao'):
        self.pausa=pausa
        self.zonas={g['id']:g['sku'] for g in planta['gondolas']}
        self.estoque={k:dict(saldo=v,contagem='confirmada') for k,v in inicial.items()}
        self.sessoes={}
        self.precos={}
        self.instante={}
        self.cursor=0
        # Contagem física: movimentos com leitura até base[sku] já estão incluídos nela.
        self.base=dict.fromkeys(inicial,0)
        self.movimentos={k:[] for k in inicial}
        self.repostos=dict.fromkeys(inicial,0)
        self.ajustes=dict.fromkeys(inicial,0)
        self.leitura={}    # visita com pendência -> cursor da leitura do sensor
        self.tarefas={}    # zona -> reserva aberta
        self.contagens={}  # zona -> última confirmação
        self.hash=hashlib.sha256()
        self.ultimo=None   # identificador gravado no cursor atual

    def _fechar(self,r):
        """Numera e resume o registro já aplicado."""
        self.cursor+=1
        r=dict(cursor=self.cursor,**r,estoque=deepcopy(self.estoque))
        self.hash.update(json.dumps(r,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()+b'\n')
        return r

    def operar(self,o):
        """Tarefa de prateleira. Só confirmar muda o saldo."""
        op=o.model_dump()
        if o.tipo=='reservar':
            sku=self.zonas.get(o.zona)
            if sku is None:
                raise ValueError('Zona sem contagem')
            if o.zona in self.tarefas:
                raise ValueError('Zona já reservada')
            self.tarefas[o.zona]=dict(id=o.id,cursor=self.cursor+1)
            return self._fechar(dict(operacao=op|dict(sku=sku)))
        zona=next((z for z,t in self.tarefas.items() if t['id']==o.tarefa),None)
        if zona is None:
            raise ValueError('Tarefa inexistente, liberada ou concluída')
        sku=self.zonas[zona]
        op|=dict(zona=zona,sku=sku)
        if o.tipo=='confirmar':
            if o.base>self.cursor:
                raise ValueError('Contagem à frente da execução')
            if zona in self.contagens and o.base<self.contagens[zona]['cursor']:
                raise ValueError('Contagem anterior à última confirmação. Conte de novo')
            depois=[(c,d) for c,d in self.movimentos[sku] if c>o.base]
            saldo=o.contado+o.reposto+sum(d for _,d in depois)
            if saldo<0:
                raise ValueError('Saíram mais unidades do que as contadas. Conte de novo')
            op['diferenca']=saldo-o.reposto-self.estoque[sku]['saldo']
            self.repostos[sku]+=o.reposto
            self.ajustes[sku]+=op['diferenca']
            self.base[sku],self.movimentos[sku]=o.base,depois
            aberta=any(v['pending'] and v['pending']['sku']==sku and v['pending']['motivo']=='sem_saldo'
                       and self.leitura[n]>o.base for n,v in self.sessoes.items())
            self.estoque[sku]=dict(saldo=saldo,contagem='incerta' if aberta else 'confirmada')
            self.contagens[zona]=dict(cursor=self.cursor+1,contado=o.contado,reposto=o.reposto,diferenca=op['diferenca'])
        del self.tarefas[zona]
        return self._fechar(dict(operacao=op))

    def conferida(self,sessao):
        return self.leitura[sessao]<=self.base[self.sessoes[sessao]['pending']['sku']]

    def aplicar(self,e,quadro,precos,justificativa=None):
        """Levanta ValueError se o evento não couber; a projeção deve então ser descartada."""
        if self.pausa=='execucao' and any(s['pending'] and n!=e.session for n,s in self.sessoes.items()):
            raise ValueError('Outra visita aguarda revisão')
        precos=self.precos.setdefault(e.session,precos)
        estado=self.sessoes.get(e.session) or empty()
        if e.kind=='observar' and e.sku is not None and e.sku not in self.estoque:
            raise ValueError('SKU sem prateleira nesta planta')
        if quadro:
            t=quadro['caminho'][0][0]
            if t<self.instante.get(e.session,0):
                raise ValueError('Trajeto anterior ao último evento da visita')
            self.instante[e.session]=quadro['caminho'][-1][0]
        antes=deepcopy(estado)
        sku,acao=apply(estado,e,precos)
        leitura=self.leitura[e.session] if e.kind=='revisar' else self.cursor+1
        # A unidade que saiu ou voltou antes da contagem já está refletida nela.
        na_contagem=sku is not None and leitura<=self.base[sku]
        if acao=='pegar' and not na_contagem and self.estoque[sku]['saldo']==0:
            if e.kind=='revisar':
                raise ValueError('Sem unidade disponível na prateleira')
            # Há evidência de retirada do que o sistema julgava esgotado: preservar e revisar.
            estado=antes|dict(seq=e.seq,pending=e.model_dump())
            self.estoque[sku]['contagem']='incerta'
            motivo='sem_saldo'
        else:
            if acao in ('pegar','devolver'):
                delta=-1 if acao=='pegar' else 1
                if na_contagem:
                    self.ajustes[sku]-=delta
                else:
                    self.estoque[sku]['saldo']+=delta
                    self.movimentos[sku].append((leitura,delta))
            motivo=('sinal_unico' if not (e.camera and e.balanca) else
                    'divergencia' if e.camera!=e.balanca else 'confianca')
        if estado['pending']:
            estado['pending']['motivo']=motivo
            self.leitura[e.session]=self.cursor+1
        else:
            self.leitura.pop(e.session,None)
        self.sessoes[e.session]=estado
        # Sem justificativa, o registro é idêntico ao de S3 e o resumo também.
        extra=dict(justificativa=justificativa) if justificativa else {}
        return self._fechar(dict(evento=e.model_dump(exclude_none=True),quadro=quadro,estado=deepcopy(estado),**extra))

def tabelas(con):
    con.execute('''CREATE TABLE IF NOT EXISTS runs
       (store TEXT, run_id TEXT, client_id TEXT, corpo TEXT, planta TEXT, inicial TEXT,
        situacao TEXT DEFAULT 'aberta', ts TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(store,run_id), UNIQUE(store,client_id))''')
    con.execute('''CREATE TABLE IF NOT EXISTS run_records
       (store TEXT, run_id TEXT, cursor INTEGER, event_id TEXT, payload TEXT, quadro TEXT, precos TEXT,
        actor TEXT, ts TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(store,run_id,cursor), UNIQUE(store,run_id,event_id))''')
    for coluna,tipo in (('tipo',"TEXT DEFAULT 'evento'"),('justificativa','TEXT'),('pessoa','TEXT')):
        acrescentar_coluna(con,'run_records',coluna,tipo)

def nova_projecao(row):
    return Projecao(json.loads(row['inicial']),json.loads(row['planta']),json.loads(row['corpo']).get('pausa','execucao'))

def avancar(con,row,p):
    """Aplica à projeção os registros gravados depois do seu cursor."""
    for x in con.execute('SELECT * FROM run_records WHERE store=? AND run_id=? AND cursor>? ORDER BY cursor',
                         (row['store'],row['run_id'],p.cursor)).fetchall():
        if x['tipo']=='operacao':
            r=p.operar(Operacao.model_validate_json(x['payload']).root)
        else:
            r=p.aplicar(Event.model_validate_json(x['payload']),json.loads(x['quadro']),json.loads(x['precos']),x['justificativa'])
        p.ultimo=x['event_id']
        yield dict(perfil=x['actor'],**r)

class Atalho:
    """Estado já calculado das execuções recentes (D55 a D60, docs/twin/16-contrato-gravacao.md).

    O banco é a fonte. O estado guardado só poupa reaplicar o histórico e pode sumir a qualquer momento.
    Quem toma uma execução é o único a usá-la até devolver; a gravação devolve só depois de o banco confirmar."""
    def __init__(self):
        self.guardados=OrderedDict()   # (loja, execução, id do cliente, criação) -> (projeção, registros)
        self.trava=threading.Lock()
        self.reconstrucoes=0

    @staticmethod
    def ligado():
        return os.getenv('RETAIL_ATALHO','1')!='0'

    @staticmethod
    def chave(row):
        return row['store'],row['run_id'],row['client_id'],str(row['ts'])

    def tomar(self,con,row):
        """Projeção e registros até o último cursor visível nesta transação, já conferidos no banco."""
        g=None
        if self.ligado():
            with self.trava:
                g=self.guardados.pop(self.chave(row),None)
        if g and g[0].cursor:
            # Atalho à frente da transação ou com outro registro no mesmo cursor: descartado.
            x=con.execute('SELECT event_id FROM run_records WHERE store=? AND run_id=? AND cursor=?',
                          (row['store'],row['run_id'],g[0].cursor)).fetchone()
            if not x or x[0]!=g[0].ultimo:
                g=None
        if not g:
            self.reconstrucoes+=1
            g=nova_projecao(row),[]
        p,registros=g
        registros.extend(avancar(con,row,p))
        return p,registros

    def devolver(self,row,p,registros):
        if not self.ligado():
            return
        k=self.chave(row)
        with self.trava:
            atual=self.guardados.get(k)
            if atual and atual[0].cursor>=p.cursor:
                return
            self.guardados[k]=p,registros
            self.guardados.move_to_end(k)
            while len(self.guardados)>LIMITE_ATALHO:
                self.guardados.popitem(last=False)

ATALHO=Atalho()

def utc(ts):
    return ts.replace(' ','T')+'Z'

def rotas(identity,db):
    api=APIRouter(prefix='/v1/runs')

    def conectar(loja):
        con=db(loja)
        if not con.postgres:
            con.row_factory=sqlite3.Row
            tabelas(con)
        return con

    def exigir(user,*papeis):
        if user[1] not in papeis:
            raise HTTPException(403)
        return user[0]

    def achar(con,loja,run):
        row=con.execute('SELECT * FROM runs WHERE store=? AND run_id=?',(loja,run)).fetchone()
        if not row:
            raise HTTPException(404)
        return row

    def cabecalho(row):
        corpo,planta=json.loads(row['corpo']),json.loads(row['planta'])
        return dict(run_id=row['run_id'],id=corpo['id'],situacao=row['situacao'],semente=corpo['semente'],modo=corpo['modo'],
                    motor_versao=corpo['motor_versao'],parametros=corpo['parametros'],loja=planta['id'],
                    planta_versao=planta['versao'],pausa=corpo.get('pausa','execucao'))

    def horario(con,row,cursor):
        return utc(con.execute('SELECT ts FROM run_records WHERE store=? AND run_id=? AND cursor=?',
                               (row['store'],row['run_id'],cursor)).fetchone()[0])

    def agora():
        return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

    def snapshot(row,p):
        """Cópia: a projeção volta ao atalho antes de a resposta ser serializada."""
        return dict(**cabecalho(row),planta=json.loads(row['planta']),estoque_inicial=json.loads(row['inicial']),
                    cursor=p.cursor,estoque=deepcopy(p.estoque),sessoes=deepcopy(p.sessoes),resumo='sha256:'+p.hash.hexdigest())

    @api.post('')
    def criar(nova:NovaExecucao,user=Depends(identity)):
        loja=exigir(user,'edge')
        if loja not in PLANTAS:
            raise HTTPException(409,'Loja sem planta cadastrada')
        planta=json.loads(PLANTAS[loja].read_text(encoding='utf8'))
        inicial={g['sku']:g['estoque'] for g in planta['gondolas'] if g['sku']}
        for sku,n in nova.parametros.estoque_inicial.items():
            if n>inicial.get(sku,-1):
                raise HTTPException(409,f'Estoque inicial de {sku} acima da planta ou sem prateleira')
            inicial[sku]=n
        with closing(conectar(loja)) as con,con:
            con.gravar((loja,'nova',nova.id))
            row=con.execute('SELECT * FROM runs WHERE store=? AND client_id=?',(loja,nova.id)).fetchone()
            if row and NovaExecucao.model_validate_json(row['corpo'])!=nova:
                raise HTTPException(409,'ID reutilizado com conteúdo diferente')
            duplicado=bool(row)
            if not row:
                run='r-'+secrets.token_hex(6)
                con.execute('INSERT INTO runs(store,run_id,client_id,corpo,planta,inicial) VALUES(?,?,?,?,?,?)',
                            (loja,run,nova.id,nova.model_dump_json(),json.dumps(planta),json.dumps(inicial)))
                row=achar(con,loja,run)
            p,registros=ATALHO.tomar(con,row)
            resposta=dict(duplicado=duplicado,**snapshot(row,p))
        ATALHO.devolver(row,p,registros)
        return resposta

    @api.get('')
    def listar(user=Depends(identity)):
        loja=exigir(user,'edge','revisor','gestor','repositor')
        with closing(conectar(loja)) as con:
            return [dict(**cabecalho(r),cursor=r['ultimo'],criada_em=r['ts']) for r in con.execute(
                '''SELECT r.*,(SELECT COUNT(*) FROM run_records x WHERE x.store=r.store AND x.run_id=r.run_id) ultimo
                   FROM runs r WHERE store=? ORDER BY r.rowid DESC LIMIT 100''',(loja,))]

    @api.get('/{run_id}')
    def ler(run_id:Name,user=Depends(identity)):
        loja=exigir(user,'edge','revisor')
        with closing(conectar(loja)) as con:
            con.fotografar()
            row=achar(con,loja,run_id)
            p,registros=ATALHO.tomar(con,row)
            resposta=snapshot(row,p)
        ATALHO.devolver(row,p,registros)
        return resposta

    @api.post('/{run_id}/events')
    def gravar(run_id:Name,corpo:Registro,user=Depends(identity)):
        e=corpo.evento
        loja=exigir(user,'revisor' if e.kind=='revisar' else 'edge')
        with closing(conectar(loja)) as con,con:
            con.gravar((loja,'execucao',run_id))
            row=achar(con,loja,run_id)
            planta=json.loads(row['planta'])
            if (corpo.quadro is None)!=(e.kind=='revisar'):
                raise HTTPException(422,'quadro: obrigatório para edge e proibido em revisar')
            if corpo.justificativa and e.kind!='revisar':
                raise HTTPException(422,'justificativa: só em revisar')
            quadro=corpo.quadro and corpo.quadro.model_dump()
            if quadro:
                anterior=0
                for t,x,z in quadro['caminho']:
                    if type(t) is not int or t<anterior or not (0<=x<=planta['largura'] and 0<=z<=planta['profundidade']):
                        raise HTTPException(422,'quadro.caminho: instante inteiro e crescente, posição dentro da planta')
                    anterior=t
            p,registros=ATALHO.tomar(con,row)
            prior=con.execute('SELECT * FROM run_records WHERE store=? AND run_id=? AND event_id=?',(loja,run_id,e.id)).fetchone()
            if prior:
                if (prior['tipo']!='evento' or Event.model_validate_json(prior['payload'])!=e
                        or json.loads(prior['quadro'])!=quadro or prior['justificativa']!=corpo.justificativa):
                    raise HTTPException(409,'ID reutilizado com conteúdo diferente')
                r=registros[prior['cursor']-1]
            else:
                if row['situacao']!='aberta':
                    raise HTTPException(409,'Execução encerrada')
                precos=PRICE.copy()
                try:
                    r=p.aplicar(e,quadro,precos,corpo.justificativa)
                except ValueError as err:
                    raise HTTPException(409,str(err))
                con.execute('''INSERT INTO run_records(store,run_id,cursor,event_id,payload,quadro,precos,actor,justificativa,pessoa)
                               VALUES(?,?,?,?,?,?,?,?,?,?)''',(loja,run_id,r['cursor'],e.id,e.model_dump_json(),
                               json.dumps(quadro),json.dumps(p.precos[e.session]),user[1],corpo.justificativa,user.pessoa))
                registros.append(dict(perfil=user[1],**r))
                p.ultimo=e.id
            resposta=dict(duplicado=bool(prior),**{k:r[k] for k in ('cursor','estado','estoque')})
        ATALHO.devolver(row,p,registros)   # só com a gravação confirmada
        return resposta

    @api.get('/{run_id}/queue')
    def fila(run_id:Name,user=Depends(identity)):
        loja=exigir(user,'revisor')
        with closing(conectar(loja)) as con:
            con.fotografar()
            row=achar(con,loja,run_id)
            p,registros=ATALHO.tomar(con,row)
            zona={v:k for k,v in p.zonas.items() if v}
            pendencias=[]
            for c,s in sorted((c,s) for s,c in p.leitura.items()):
                v=p.sessoes[s]
                x=v['pending']
                pendencias.append(dict(
                    sessao=s,seq=v['seq'],cursor=c,motivo=x['motivo'],sku=x['sku'],zona=zona[x['sku']],camera=x['camera'],
                    balanca=x['balanca'],confianca=x['confianca'],saldo=p.estoque[x['sku']]['saldo'],
                    no_carrinho=v['cart'].get(x['sku'],0),conferida=p.conferida(s),aberta_em=horario(con,row,c)))
            resposta=dict(cursor=p.cursor,situacao=row['situacao'],lida_em=agora(),pendencias=pendencias)
        ATALHO.devolver(row,p,registros)
        return resposta

    @api.get('/{run_id}/shelf')
    def prateleiras(run_id:Name,user=Depends(identity)):
        loja=exigir(user,'repositor','revisor')
        with closing(conectar(loja)) as con:
            con.fotografar()
            row=achar(con,loja,run_id)
            p,registros=ATALHO.tomar(con,row)
            zonas=[]
            for g in json.loads(row['planta'])['gondolas']:
                z,sku=g['id'],g['sku']
                e=p.estoque[sku] if sku else dict(saldo=None,contagem=None)
                tarefa,contagem=p.tarefas.get(z),p.contagens.get(z)
                zonas.append(dict(
                    zona=z,sku=sku,**e,minimo=g['minimo'],repostos=p.repostos.get(sku),ajustes=p.ajustes.get(sku),
                    sugerida=bool(sku) and (e['saldo']<g['minimo'] or e['contagem']=='incerta'),
                    tarefa=tarefa and dict(id=tarefa['id'],reservada_em=horario(con,row,tarefa['cursor'])),
                    ultima_contagem=contagem and contagem|dict(em=horario(con,row,contagem['cursor']))))
            resposta=dict(cursor=p.cursor,situacao=row['situacao'],lida_em=agora(),zonas=zonas)
        ATALHO.devolver(row,p,registros)
        return resposta

    @api.post('/{run_id}/shelf')
    def operar(run_id:Name,corpo:Operacao,user=Depends(identity)):
        o=corpo.root
        loja=exigir(user,'repositor')
        with closing(conectar(loja)) as con,con:
            con.gravar((loja,'execucao',run_id))
            row=achar(con,loja,run_id)
            p,registros=ATALHO.tomar(con,row)
            prior=con.execute('SELECT * FROM run_records WHERE store=? AND run_id=? AND event_id=?',(loja,run_id,o.id)).fetchone()
            if prior:
                if prior['tipo']!='operacao' or Operacao.model_validate_json(prior['payload'])!=corpo:
                    raise HTTPException(409,'ID reutilizado com conteúdo diferente')
                r=registros[prior['cursor']-1]
            else:
                if row['situacao']!='aberta':
                    raise HTTPException(409,'Execução encerrada')
                try:
                    r=p.operar(o)
                except ValueError as err:
                    raise HTTPException(409,str(err))
                con.execute('''INSERT INTO run_records(store,run_id,cursor,event_id,payload,quadro,precos,actor,tipo,pessoa)
                               VALUES(?,?,?,?,?,'null','null',?,'operacao',?)''',
                            (loja,run_id,r['cursor'],o.id,corpo.model_dump_json(),user[1],user.pessoa))
                registros.append(dict(perfil=user[1],**r))
                p.ultimo=o.id
            resposta=dict(duplicado=bool(prior),**{k:r[k] for k in ('cursor','operacao','estoque')})
        ATALHO.devolver(row,p,registros)   # só com a gravação confirmada
        return resposta

    def consultar(loja,run_id,de_ms=0,ate_ms=None,zona=None):
        """Agregados e saldo por zona, lidos no mesmo cursor. Sem visitas nem tarefas."""
        with closing(conectar(loja)) as con:
            con.fotografar()
            row=achar(con,loja,run_id)
            p,registros=ATALHO.tomar(con,row)
            skus={k for z,k in p.zonas.items() if zona in (None,z)}
            abertas=sorted((c,x['motivo']) for s,c in p.leitura.items() for x in [p.sessoes[s]['pending']] if x['sku'] in skus)
            primeira=horario(con,row,abertas[0][0]) if abertas else None
            cursor,lidos=p.cursor,registros[:]
            prateleiras=[dict(zona=g['id'],sku=g['sku'],minimo=g['minimo'],**(p.estoque[g['sku']] if g['sku'] else dict(saldo=None,contagem=None)))
                         for g in json.loads(row['planta'])['gondolas']]
        ATALHO.devolver(row,p,registros)
        # Os registros não mudam depois de criados; a lista copiada não cresce com gravações seguintes.
        a=agregar(lidos,json.loads(row['planta']),json.loads(row['inicial']),de_ms,ate_ms,zona)
        cab=cabecalho(row)
        origem=dict(**{k:cab[k] for k in ('run_id','id','loja','modo','semente','parametros','pausa','situacao')},
                    cursor=cursor,lida_em=agora(),periodo=dict(de_ms=de_ms,ate_ms=ate_ms),zona=zona,
                    **{k:a.pop(k) for k in ('visitas_abertas','visitas_encerradas','duracao_ms')})
        avisos=[]
        if cab['pausa']=='visita':
            avisos.append('A espera pelo revisor está incluída na permanência e no mapa.')
        if origem['visitas_abertas']:
            avisos.append('Visitas abertas ficam fora do funil. No mapa, contam até o último registro recebido.')
        return dict(origem=origem,avisos=avisos,fila=dict(
            abertas=len(abertas),por_motivo={m:sum(x==m for _,x in abertas) for m in MOTIVOS},
            mais_antiga_em=primeira),**a),prateleiras

    @api.get('/{run_id}/analytics')
    def analisar(run_id:Name,de_ms:Annotated[int,Query(ge=0)]=0,ate_ms:Annotated[int|None,Query(ge=1)]=None,
                 zona:Zona|None=None,user=Depends(identity)):
        loja=exigir(user,'gestor')
        if ate_ms is not None and ate_ms<=de_ms:
            raise HTTPException(422,'ate_ms: deve ser maior que de_ms')
        return consultar(loja,run_id,de_ms,ate_ms,zona)[0]

    @api.post('/{run_id}/finish')
    def encerrar(run_id:Name,user=Depends(identity)):
        loja=exigir(user,'edge')
        with closing(conectar(loja)) as con,con:
            con.gravar((loja,'execucao',run_id))
            row=achar(con,loja,run_id)
            p,registros=ATALHO.tomar(con,row)
            if any(not s['closed'] for s in p.sessoes.values()):
                raise HTTPException(409,'Há visita aberta')
            con.execute("UPDATE runs SET situacao='encerrada' WHERE store=? AND run_id=?",(loja,run_id))
            resposta=snapshot(achar(con,loja,run_id),p)
        ATALHO.devolver(row,p,registros)
        return resposta

    @api.get('/{run_id}/stream',response_class=StreamingResponse)
    async def acompanhar(run_id:Name,last_event_id:Annotated[int,Header(ge=0)]=0,user=Depends(identity)):
        loja=exigir(user,'edge','revisor')

        def novos(p):
            with closing(conectar(loja)) as con:
                # Na mesma leitura: se já encerrou, nenhum registro virá depois destes.
                con.fotografar()
                row=achar(con,loja,run_id)
                if p is None:
                    p=nova_projecao(row)
                return p,list(avancar(con,row,p)),row['situacao']=='encerrada'

        primeiro=await run_in_threadpool(novos,None)
        if last_event_id>primeiro[0].cursor:
            raise HTTPException(409,'Cursor à frente da execução')

        async def mensagens():
            p,registros,fim=primeiro
            parado=desde=0
            while True:
                for r in registros:
                    if r['cursor']>last_event_id:
                        parado=0
                        yield f"id: {r['cursor']}\nevent: registro\ndata: {json.dumps(r,ensure_ascii=False)}\n\n"
                if fim:
                    yield f'event: fim\ndata: {json.dumps(dict(cursor=p.cursor))}\n\n'
                    return
                if parado>=ATIVIDADE_S:
                    parado=0
                    yield ': ativo\n\n'
                await asyncio.sleep(INTERVALO_LEITURA)
                parado+=INTERVALO_LEITURA
                desde+=INTERVALO_LEITURA
                if desde>=CONFERENCIA_S:
                    desde=0
                    if not await ainda_vale(user):
                        return
                p,registros,fim=await run_in_threadpool(novos,p)

        return StreamingResponse(mensagens(),media_type='text/event-stream',headers={'Cache-Control':'no-store'})

    return api,consultar
