"""Execuções com estoque compartilhado (S3). Contrato em docs/twin/09-contrato-s3.md.

As rotas e tabelas da v0.2 não são usadas nem alteradas aqui."""
import asyncio,hashlib,json,secrets,sqlite3
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from typing import Annotated,Literal
from fastapi import APIRouter,Depends,Header,HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel,ConfigDict,Field
from domain import PRICE,SKU,Event,Name,apply,empty

# A loja vem do perfil. Só rio tem planta no laboratório.
PLANTAS={'rio':Path(__file__).resolve().parent/'examples'/'loja.json'}
INTERVALO_LEITURA=.25
ATIVIDADE_S=15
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

class Quadro(Fechado):
    """Apresentação da cena. Nunca participa das regras de carrinho ou estoque."""
    zona:Literal['A','B','M']|None=None
    caminho:list[Annotated[list[int|float],Field(min_length=3,max_length=3)]]=Field(min_length=1,max_length=2000)

class Registro(Fechado):
    evento:Event
    quadro:Quadro|None=None

class Projecao:
    """Estado da execução, reconstruído dos registros em ordem de cursor."""
    def __init__(self,inicial):
        self.estoque={k:dict(saldo=v,contagem='confirmada') for k,v in inicial.items()}
        self.sessoes={}
        self.precos={}
        self.instante={}
        self.cursor=0
        self.hash=hashlib.sha256()

    def aplicar(self,e,quadro,precos):
        """Levanta ValueError se o evento não couber; a projeção deve então ser descartada."""
        if any(s['pending'] and n!=e.session for n,s in self.sessoes.items()):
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
        if acao=='pegar' and self.estoque[sku]['saldo']==0:
            if e.kind=='revisar':
                raise ValueError('Sem unidade disponível na prateleira')
            # Há evidência de retirada do que o sistema julgava esgotado: preservar e revisar.
            estado=antes|dict(seq=e.seq,pending=e.model_dump())
            self.estoque[sku]['contagem']='incerta'
            motivo='sem_saldo'
        else:
            if acao in ('pegar','devolver'):
                self.estoque[sku]['saldo']+=-1 if acao=='pegar' else 1
            motivo=('sinal_unico' if not (e.camera and e.balanca) else
                    'divergencia' if e.camera!=e.balanca else 'confianca')
        if estado['pending']:
            estado['pending']['motivo']=motivo
        self.sessoes[e.session]=estado
        self.cursor+=1
        r=dict(cursor=self.cursor,evento=e.model_dump(exclude_none=True),quadro=quadro,
               estado=deepcopy(estado),estoque=deepcopy(self.estoque))
        self.hash.update(json.dumps(r,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()+b'\n')
        return r

def tabelas(con):
    con.execute('''CREATE TABLE IF NOT EXISTS runs
       (store TEXT, run_id TEXT, client_id TEXT, corpo TEXT, planta TEXT, inicial TEXT,
        situacao TEXT DEFAULT 'aberta', ts TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(store,run_id), UNIQUE(store,client_id))''')
    con.execute('''CREATE TABLE IF NOT EXISTS run_records
       (store TEXT, run_id TEXT, cursor INTEGER, event_id TEXT, payload TEXT, quadro TEXT, precos TEXT,
        actor TEXT, ts TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(store,run_id,cursor), UNIQUE(store,run_id,event_id))''')

def rotas(identity,db):
    api=APIRouter(prefix='/v1/runs')

    def conectar():
        con=db()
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

    def avancar(con,row,p):
        """Aplica à projeção os registros gravados depois do seu cursor."""
        for x in con.execute('SELECT * FROM run_records WHERE store=? AND run_id=? AND cursor>? ORDER BY cursor',
                             (row['store'],row['run_id'],p.cursor)).fetchall():
            r=p.aplicar(Event.model_validate_json(x['payload']),json.loads(x['quadro']),json.loads(x['precos']))
            yield dict(perfil=x['actor'],**r)

    def projetar(con,row):
        p=Projecao(json.loads(row['inicial']))
        return p,list(avancar(con,row,p))

    def cabecalho(row):
        corpo,planta=json.loads(row['corpo']),json.loads(row['planta'])
        return dict(run_id=row['run_id'],id=corpo['id'],situacao=row['situacao'],semente=corpo['semente'],modo=corpo['modo'],
                    motor_versao=corpo['motor_versao'],parametros=corpo['parametros'],loja=planta['id'],
                    planta_versao=planta['versao'])

    def snapshot(con,row):
        p,_=projetar(con,row)
        return dict(**cabecalho(row),planta=json.loads(row['planta']),estoque_inicial=json.loads(row['inicial']),
                    cursor=p.cursor,estoque=p.estoque,sessoes=p.sessoes,resumo='sha256:'+p.hash.hexdigest())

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
        with closing(conectar()) as con,con:
            con.execute('BEGIN IMMEDIATE')
            row=con.execute('SELECT * FROM runs WHERE store=? AND client_id=?',(loja,nova.id)).fetchone()
            if row and NovaExecucao.model_validate_json(row['corpo'])!=nova:
                raise HTTPException(409,'ID reutilizado com conteúdo diferente')
            duplicado=bool(row)
            if not row:
                run='r-'+secrets.token_hex(6)
                con.execute('INSERT INTO runs(store,run_id,client_id,corpo,planta,inicial) VALUES(?,?,?,?,?,?)',
                            (loja,run,nova.id,nova.model_dump_json(),json.dumps(planta),json.dumps(inicial)))
                row=achar(con,loja,run)
            return dict(duplicado=duplicado,**snapshot(con,row))

    @api.get('')
    def listar(user=Depends(identity)):
        loja=exigir(user,'edge','revisor')
        with closing(conectar()) as con:
            return [dict(**cabecalho(r),cursor=r['ultimo'],criada_em=r['ts']) for r in con.execute(
                '''SELECT r.*,(SELECT COUNT(*) FROM run_records x WHERE x.store=r.store AND x.run_id=r.run_id) ultimo
                   FROM runs r WHERE store=? ORDER BY r.rowid DESC LIMIT 100''',(loja,))]

    @api.get('/{run_id}')
    def ler(run_id:Name,user=Depends(identity)):
        loja=exigir(user,'edge','revisor')
        with closing(conectar()) as con:
            con.execute('BEGIN')
            return snapshot(con,achar(con,loja,run_id))

    @api.post('/{run_id}/events')
    def gravar(run_id:Name,corpo:Registro,user=Depends(identity)):
        e=corpo.evento
        loja=exigir(user,'revisor' if e.kind=='revisar' else 'edge')
        with closing(conectar()) as con,con:
            con.execute('BEGIN IMMEDIATE')
            row=achar(con,loja,run_id)
            planta=json.loads(row['planta'])
            if (corpo.quadro is None)!=(e.kind=='revisar'):
                raise HTTPException(422,'quadro: obrigatório para edge e proibido em revisar')
            quadro=corpo.quadro and corpo.quadro.model_dump()
            if quadro:
                anterior=0
                for t,x,z in quadro['caminho']:
                    if type(t) is not int or t<anterior or not (0<=x<=planta['largura'] and 0<=z<=planta['profundidade']):
                        raise HTTPException(422,'quadro.caminho: instante inteiro e crescente, posição dentro da planta')
                    anterior=t
            p,registros=projetar(con,row)
            prior=con.execute('SELECT * FROM run_records WHERE store=? AND run_id=? AND event_id=?',(loja,run_id,e.id)).fetchone()
            if prior:
                if Event.model_validate_json(prior['payload'])!=e or json.loads(prior['quadro'])!=quadro:
                    raise HTTPException(409,'ID reutilizado com conteúdo diferente')
                r=registros[prior['cursor']-1]
            else:
                if row['situacao']!='aberta':
                    raise HTTPException(409,'Execução encerrada')
                precos=PRICE.copy()
                try:
                    r=p.aplicar(e,quadro,precos)
                except ValueError as err:
                    raise HTTPException(409,str(err))
                con.execute('''INSERT INTO run_records(store,run_id,cursor,event_id,payload,quadro,precos,actor)
                               VALUES(?,?,?,?,?,?,?,?)''',(loja,run_id,r['cursor'],e.id,e.model_dump_json(),
                               json.dumps(quadro),json.dumps(p.precos[e.session]),user[1]))
            return dict(duplicado=bool(prior),**{k:r[k] for k in ('cursor','estado','estoque')})

    @api.post('/{run_id}/finish')
    def encerrar(run_id:Name,user=Depends(identity)):
        loja=exigir(user,'edge')
        with closing(conectar()) as con,con:
            con.execute('BEGIN IMMEDIATE')
            row=achar(con,loja,run_id)
            p,_=projetar(con,row)
            if any(not s['closed'] for s in p.sessoes.values()):
                raise HTTPException(409,'Há visita aberta')
            con.execute("UPDATE runs SET situacao='encerrada' WHERE store=? AND run_id=?",(loja,run_id))
            return snapshot(con,achar(con,loja,run_id))

    @api.get('/{run_id}/stream',response_class=StreamingResponse)
    async def acompanhar(run_id:Name,last_event_id:Annotated[int,Header(ge=0)]=0,user=Depends(identity)):
        loja=exigir(user,'edge','revisor')

        def novos(p):
            with closing(conectar()) as con:
                # Na mesma leitura: se já encerrou, nenhum registro virá depois destes.
                con.execute('BEGIN')
                row=achar(con,loja,run_id)
                if p is None:
                    p=Projecao(json.loads(row['inicial']))
                return p,list(avancar(con,row,p)),row['situacao']=='encerrada'

        primeiro=await run_in_threadpool(novos,None)
        if last_event_id>primeiro[0].cursor:
            raise HTTPException(409,'Cursor à frente da execução')

        async def mensagens():
            p,registros,fim=primeiro
            parado=0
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
                p,registros,fim=await run_in_threadpool(novos,p)

        return StreamingResponse(mensagens(),media_type='text/event-stream',headers={'Cache-Control':'no-store'})

    return api
