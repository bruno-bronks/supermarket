from shadow import Sample,Stay,assess,summarize
from typing import Annotated
from fastapi import Body
import json
from domain import PRICE
from contextlib import asynccontextmanager,closing
from collections import defaultdict
from fastapi import FastAPI,HTTPException,Depends
from fastapi.responses import JSONResponse
import banco
from domain import Event,replay,apply,Name
from insights import funnel,suggest
from runs import rotas
from assistant import rotas_assistente
from acesso import Portaria,abrir,acrescentar_coluna,conferir_inicio,identity,rotas_acesso
from aprovacoes import rotas_aprovacoes

@asynccontextmanager
async def inicio(_):
    conferir_inicio()
    try:
        yield
    finally:
        banco.fechar()

app=FastAPI(title='RetailSense • Simulador local',version='0.6.0',lifespan=inicio)
app.add_middleware(Portaria)

@app.exception_handler(banco.Indisponivel)
def sem_banco(_,erro):
    return JSONResponse(dict(detail='Banco indisponível. Tente de novo com o mesmo identificador'),503,{'Retry-After':'2'})

def db(loja):
    con=abrir(loja)
    if con.postgres:
        return con
    con.execute('''CREATE TABLE IF NOT EXISTS events
       (store TEXT, id TEXT, session TEXT, seq INTEGER, payload TEXT, actor TEXT,
        ts TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(store,id), UNIQUE(store,session,seq))''')
    acrescentar_coluna(con,'events','pessoa','TEXT')
    con.execute("CREATE TABLE IF NOT EXISTS catalogs(store TEXT, session TEXT, prices TEXT, PRIMARY KEY(store,session))")
    return con

def catalog(con,t,s):
    row=con.execute("SELECT prices FROM catalogs WHERE store=? AND session=?",(t,s)).fetchone()
    if not row:
        raise HTTPException(409,"Histórico sem catálogo. Conferência necessária.")
    return json.loads(row[0])

def history(con,t,s):
    return [Event.model_validate_json(row[0]) for row in con.execute(
        'SELECT payload FROM events WHERE store=? AND session=? ORDER BY seq',(t,s))]

@app.post('/v1/events')
def ingest(e:Event,user=Depends(identity)):
    t,r=user
    if r!=('revisor' if e.kind=='revisar' else 'edge'):
        raise HTTPException(403)
    with closing(db(t)) as con,con:
        con.gravar((t,'visita',e.session),(t,'evento',e.id))
        prior=con.execute('SELECT payload FROM events WHERE store=? AND id=?',(t,e.id)).fetchone()
        if prior and Event.model_validate_json(prior[0])!=e:
            raise HTTPException(409,'ID reutilizado com conteúdo diferente')
        events=history(con,t,e.session)
        prices=catalog(con,t,e.session) if events else PRICE.copy()
        state,_=replay(events,prices)
        if not prior:
            try:
                apply(state,e,prices)
            except ValueError as err:
                raise HTTPException(409,str(err))
            if not events:
                con.execute("INSERT INTO catalogs VALUES(?,?,?)",(t,e.session,json.dumps(prices)))
            con.execute('INSERT INTO events(store,id,session,seq,payload,actor,pessoa) VALUES(?,?,?,?,?,?,?)',
                        (t,e.id,e.session,e.seq,e.model_dump_json(),r,user.pessoa))
        return dict(duplicado=bool(prior),estado=state)

@app.get('/v1/sessions/{session}')
def inspect_session(session:Name,user=Depends(identity)):
    t,r=user
    if r!='revisor':
        raise HTTPException(403)
    with closing(db(t)) as con:
        events=history(con,t,session)
        if not events:
            raise HTTPException(404)
        return replay(events,catalog(con,t,session))[0]

@app.get('/v1/insights')
def report(user=Depends(identity)):
    t,r=user
    if r!='gestor':
        raise HTTPException(403)
    groups=defaultdict(list)
    with closing(db(t)) as con:
        for s,p in con.execute('SELECT session,payload FROM events WHERE store=? ORDER BY session,seq',(t,)):
            groups[s].append(Event.model_validate_json(p))
        rows=funnel([(events,catalog(con,t,s)) for s,events in groups.items()])
    return dict(funil=rows,sugestoes=suggest(rows))

@app.post('/v1/shadow/fusion')
def analyze(sample:Sample,user=Depends(identity)):
    if user[1]!='edge':
        raise HTTPException(403)
    return assess(sample)

@app.post('/v1/shadow/zones')
def zones(rows:Annotated[list[Stay],Body(min_length=1,max_length=5000)],user=Depends(identity)):
    if user[1]!='gestor':
        raise HTTPException(403)
    return summarize(rows)

execucoes,consultar=rotas(identity,db)
app.include_router(execucoes)
app.include_router(rotas_assistente(identity,db,consultar))
app.include_router(rotas_acesso())
app.include_router(rotas_aprovacoes())
