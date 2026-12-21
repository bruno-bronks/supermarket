"""Banco descartável por teste. SQLite por padrão; PostgreSQL com RETAIL_TESTE_PG e RETAIL_TESTE_PG_SENHA (conta administradora).

RETAIL_TESTE_PG="host=127.0.0.1 port=55432 dbname=postgres user=postgres". Só para um PostgreSQL de teste: troca senhas e apaga bancos rt_*."""
import os,secrets,sqlite3,tempfile
from contextlib import closing,contextmanager
from unittest.mock import patch
import banco

PG=bool(os.getenv('RETAIL_TESTE_PG'))
SENHAS={banco.DONO:secrets.token_hex(16),banco.API:secrets.token_hex(16)}
_modelos={}

def ambiente(caso,**v):
    p=patch.dict(os.environ,v); p.start(); caso.addCleanup(p.stop)

def admin(nome='postgres'):
    from psycopg.conninfo import conninfo_to_dict
    return banco.ligar(conninfo_to_dict(os.environ['RETAIL_TESTE_PG']),dbname=nome,password=os.environ['RETAIL_TESTE_PG_SENHA'])

def endereco(nome,conta=banco.API):
    from psycopg.conninfo import conninfo_to_dict,make_conninfo
    d=conninfo_to_dict(os.environ['RETAIL_TESTE_PG'])
    return make_conninfo(host=d['host'],port=d.get('port','5432'),dbname=nome,user=conta)

def dados(nome,conta): return dict(host='127.0.0.1',user=conta,password=SENHAS[conta],dbname=nome)|{k:v for k,v in _base().items() if k in ('host','port')}

def _base():
    from psycopg.conninfo import conninfo_to_dict
    return conninfo_to_dict(os.environ['RETAIL_TESTE_PG'])

def vazio(nome):
    """Banco com contas e sem tabelas."""
    banco.preparar(_base()|dict(dbname=nome,password=os.environ['RETAIL_TESTE_PG_SENHA']),*SENHAS.values())

def _modelo(modo):
    if modo not in _modelos:
        nome=f'rt_modelo_{modo}_{secrets.token_hex(3)}'
        vazio(nome); banco.migrar(dados(nome,banco.DONO),modo)
        _modelos[modo]=nome
    return _modelos[modo]

def novo(caso,modo='laboratorio'):
    """Cópia do modelo, apagada no fim do teste."""
    nome='rt_'+secrets.token_hex(5); modelo=_modelo(modo)
    with admin() as con:
        con.execute(f"CREATE DATABASE {nome} OWNER {banco.DONO} TEMPLATE {modelo}")
        con.execute(f'REVOKE ALL ON DATABASE {nome} FROM PUBLIC'); con.execute(f'GRANT CONNECT ON DATABASE {nome} TO {banco.API}')
    caso.addCleanup(apagar,nome)
    return nome

def apagar(nome):
    banco.fechar()
    with admin() as con: con.execute(f'DROP DATABASE IF EXISTS {nome} WITH (FORCE)')

def usar(caso,nome):
    ambiente(caso,RETAIL_PG=endereco(nome),PGPASSWORD=SENHAS[banco.API]); os.environ.pop('RETAIL_DB',None)

def isolar(caso,modo='laboratorio'):
    """Banco só deste teste, no ambiente."""
    if PG: return usar(caso,novo(caso,modo))
    d=tempfile.TemporaryDirectory(); caso.addCleanup(d.cleanup); ambiente(caso,RETAIL_DB=d.name+'/teste.sqlite')

@contextmanager
def como_dono():
    """Terminal de quem administra a máquina: no PostgreSQL, outra conta e outra senha."""
    if not PG: yield; return
    with patch.dict(os.environ,RETAIL_PG=os.environ['RETAIL_PG'].replace(banco.API,banco.DONO),PGPASSWORD=SENHAS[banco.DONO]): yield

@contextmanager
def bruto():
    """O banco do teste sem isolamento, para conferir o que foi gravado."""
    if PG:
        from psycopg.conninfo import conninfo_to_dict
        with closing(admin(conninfo_to_dict(os.environ['RETAIL_PG'])['dbname'])) as con: yield con
    else:
        with closing(sqlite3.connect(os.environ['RETAIL_DB'])) as con: yield con

def tabelas(con):
    q="SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1" if PG else "SELECT name FROM sqlite_master WHERE type='table' ORDER BY 1"
    return [x[0] for x in con.execute(q).fetchall()]

def foto(*menos):
    """Todo o conteúdo do banco, por tabela."""
    with bruto() as con: return {t:sorted(map(str,con.execute(f'SELECT * FROM {t}').fetchall())) for t in tabelas(con) if t not in menos}

def limpar_modelos():
    if PG:
        with admin() as con:
            while _modelos: con.execute(f'DROP DATABASE IF EXISTS {_modelos.popitem()[1]} WITH (FORCE)')

import atexit
atexit.register(limpar_modelos)
