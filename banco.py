"""Acesso ao banco: SQLite, padrão do laboratório, ou PostgreSQL com isolamento por loja. Contrato em docs/twin/15-contrato-postgresql.md.

RETAIL_PG escolhe o PostgreSQL, sem senha: "host=127.0.0.1 port=55432 dbname=retail user=retail_api". A senha vem de PGPASSWORD.
As duas conexões têm os mesmos métodos: gravar, fotografar e assumir. No SQLite, a loja informada não tem efeito; o filtro
de cada consulta continua sendo a primeira barreira nos dois."""
import argparse,getpass,hashlib,os,sqlite3,sys,threading
from contextlib import contextmanager
from pathlib import Path

RAIZ=Path(__file__).resolve().parent
API,DONO,INTERNO='retail_api','retail_dono','retail_interno'
SEM_LOJA={'instalacao','migracoes','sessoes','logins'}   # existem antes de a loja ser conhecida, ou não têm dado de loja
HISTORICO=('events','catalogs','run_records','assistant_log','aprovacoes')
CONEXOES=40              # igual ao limite de requisições simultâneas do servidor: quem espera uma trava não barra as demais
ESPERA_S=5

class ConfiguracaoInvalida(Exception):
    """Impede a API de iniciar ou o banco de ser aberto."""

class Indisponivel(Exception):
    """Banco fora do ar ou ocupado demais. Repetir com o mesmo identificador é seguro."""

def local(host):
    return host in ('127.0.0.1','localhost','::1')

def postgres():
    return bool(os.getenv('RETAIL_PG'))

class Lite(sqlite3.Connection):
    postgres=False

    def gravar(self,*chaves):
        self.execute('BEGIN IMMEDIATE')

    def fotografar(self):
        self.execute('BEGIN')

    def assumir(self,pessoa):
        pass

class Linha(tuple):
    """Como sqlite3.Row: aceita posição, nome e dict()."""
    def __new__(cls,nomes,valores):
        x=super().__new__(cls,valores)
        x.nomes=nomes
        return x

    def keys(self):
        return self.nomes

    def __getitem__(self,k):
        return super().__getitem__(self.nomes.index(k) if isinstance(k,str) else k)

@contextmanager
def _traduzir():
    import psycopg
    try:
        yield
    except (psycopg.OperationalError,psycopg.InterfaceError) as e:   # inclui prazo de trava, de consulta e do conjunto de conexões
        raise Indisponivel(type(e).__name__) from None

class Postgres:
    """Uma conexão emprestada do conjunto. Loja e pessoa são informadas em cada transação e somem no fim dela."""
    postgres=True

    def __init__(self,conjunto,loja,pessoa):
        self.conjunto,self.loja,self.pessoa=conjunto,loja,pessoa
        with _traduzir():
            self.con=conjunto.getconn()

    def _iniciar(self,modo=''):
        self.con.execute('BEGIN'+modo)
        self._contexto()

    def _contexto(self):
        self.con.execute("SELECT set_config('retail.loja',%s,true),set_config('retail.pessoa',%s,true)",(self.loja or '',self.pessoa or ''))

    def _parada(self):
        return self.con.info.transaction_status.name=='IDLE'

    def execute(self,sql,valores=()):
        with _traduzir():
            if self._parada():
                self._iniciar()
            return self.con.execute(sql.replace('?','%s'),valores)

    def gravar(self,*chaves):
        """Trava antes da primeira leitura. Ordem fixa entre as chaves: duas gravações nunca esperam uma pela outra."""
        with _traduzir():
            if not self._parada():
                raise RuntimeError('gravar() precisa abrir a transação')
            self._iniciar()
            for k in sorted({'\0'.join(x) for x in chaves}):
                self.con.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',(k.replace('\0','|'),))

    def fotografar(self):
        with _traduzir():
            self._iniciar(' ISOLATION LEVEL REPEATABLE READ READ ONLY')

    def assumir(self,pessoa):
        self.pessoa=pessoa
        with _traduzir():
            if not self._parada():
                self._contexto()

    def __enter__(self):
        return self

    def __exit__(self,tipo,*_):
        if tipo is None:
            with _traduzir():
                if not self._parada():
                    self.con.execute('COMMIT')
        else:
            self._desfazer()

    def _desfazer(self):
        import psycopg
        try:
            if not self._parada():
                self.con.execute('ROLLBACK')
        except psycopg.Error:
            self.con.close()   # o conjunto descarta e abre outra

    def close(self):
        if self.con is not None:
            self._desfazer()
            self.conjunto.putconn(self.con)
            self.con=None

# Conexão

def endereco():
    """RETAIL_PG conferido: sem senha, com conta e banco, só nesta máquina."""
    import psycopg
    from psycopg.conninfo import conninfo_to_dict
    if os.getenv('RETAIL_DB'):
        raise ConfiguracaoInvalida('Defina só um banco: RETAIL_DB para SQLite ou RETAIL_PG para PostgreSQL')
    try:
        d=conninfo_to_dict(os.environ['RETAIL_PG'])
    except psycopg.Error:
        raise ConfiguracaoInvalida('RETAIL_PG não é um endereço de conexão válido') from None
    if 'password' in d or 'service' in d or 'passfile' in d:
        raise ConfiguracaoInvalida('RETAIL_PG não leva senha. Use PGPASSWORD, digitada no terminal')
    if not all(d.get(k) for k in ('host','dbname','user')):
        raise ConfiguracaoInvalida('RETAIL_PG precisa de host, dbname e user')
    if not local(d['host']) or not local(d.get('hostaddr','127.0.0.1')):
        raise ConfiguracaoInvalida('RETAIL_PG deve apontar para esta máquina')
    return d

def ligar(d,**muda):
    """Conexão avulsa, dos comandos. Cada instrução vale sozinha, salvo dentro de transaction()."""
    import psycopg
    try:
        return psycopg.connect(**(d|dict(connect_timeout=ESPERA_S,autocommit=True)|muda))
    except psycopg.OperationalError:
        raise ConfiguracaoInvalida(f"Sem acesso ao PostgreSQL em {d['host']}, banco {muda.get('dbname',d['dbname'])}, conta {d['user']}. Confira se está ligado e a senha") from None

def _preparar_conexao(con):
    from psycopg.types.string import TextLoader
    class Instante(TextLoader):
        def load(self,data):
            return bytes(data)[:19].decode()   # mesmo texto do SQLite: UTC, sem fração
    con.adapters.register_loader('timestamptz',Instante)

def _linhas(cursor):
    nomes=[c.name for c in cursor.description or ()]
    return lambda valores:Linha(nomes,valores)

_conjuntos,_trava={},threading.Lock()

def _conjunto(dono):
    d=endereco()
    chave=(tuple(sorted(d.items())),dono)
    with _trava:
        if chave not in _conjuntos:
            from psycopg_pool import ConnectionPool
            c=ConnectionPool(kwargs=d|dict(autocommit=True,row_factory=_linhas,connect_timeout=ESPERA_S,
                             options='-c timezone=UTC -c lock_timeout=10s -c statement_timeout=30s'),
                             min_size=1,max_size=CONEXOES,timeout=ESPERA_S,configure=_preparar_conexao,check=ConnectionPool.check_connection,open=False)
            c.open()
            try:
                con=Postgres(c,None,None)
                try:
                    with _traduzir():
                        examinar(con.con,dono)
                finally:
                    con.close()
            except BaseException:
                c.close()
                raise
            _conjuntos[chave]=c
        return _conjuntos[chave]

def fechar():
    """Ao encerrar a API e entre testes."""
    with _trava:
        while _conjuntos:
            _conjuntos.popitem()[1].close()

def abrir(sqlite,loja=None,pessoa=None,dono=False):
    """sqlite: função que devolve a conexão conferida, usada só sem RETAIL_PG."""
    return Postgres(_conjunto(dono),loja,pessoa) if postgres() else sqlite()

# Tabelas

def migracoes():
    return [(int(p.name[:3]),p.name,p.read_bytes().replace(b'\r\n',b'\n')) for p in sorted((RAIZ/'migracoes').glob('*.sql'))]

def resumo(b):
    return hashlib.sha256(b).hexdigest()

def examinar(con,dono=False):
    """Recusa conta com poder demais, tabela sem isolamento, versão diferente e banco do outro modo."""
    def um(sql,*v):
        return con.execute(sql,v).fetchone()[0]
    if um('SELECT current_user')!=(DONO if dono else API):
        raise ConfiguracaoInvalida(f"Use a conta {DONO if dono else API} em RETAIL_PG para {'este comando' if dono else 'a API'}")
    if um('SELECT rolsuper OR rolbypassrls OR rolcreaterole OR rolreplication FROM pg_roles WHERE rolname=current_user'):
        raise ConfiguracaoInvalida('A conta do banco ignora o isolamento entre lojas')
    if um("SELECT to_regclass('public.migracoes') IS NULL"):
        raise ConfiguracaoInvalida('Banco sem tabelas. Execute python -m banco migrar com a conta do dono')
    if [tuple(x) for x in con.execute('SELECT versao,resumo FROM migracoes ORDER BY versao')]!=[(n,resumo(b)) for n,_,b in migracoes()]:
        raise ConfiguracaoInvalida('As tabelas são de outra versão do programa. Execute python -m banco migrar com a conta do dono')
    modo=os.getenv('RETAIL_MODO','laboratorio')
    if um('SELECT modo FROM instalacao')!=modo:
        raise ConfiguracaoInvalida(f'O banco não é do modo {modo}')
    if tuple(con.execute('SELECT datcollate,pg_encoding_to_char(encoding) FROM pg_database WHERE datname=current_database()').fetchone())!=('C','UTF8'):
        raise ConfiguracaoInvalida('O banco precisa de ordenação C e codificação UTF8. Use python -m banco preparar')
    abertas={x[0] for x in con.execute("""SELECT relname FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind IN ('r','p','v','m','f')
        AND NOT (relrowsecurity AND relforcerowsecurity)""")}-SEM_LOJA
    if abertas:
        raise ConfiguracaoInvalida('Tabela sem isolamento entre lojas: '+', '.join(sorted(abertas)))
    if dono:
        return
    if um('SELECT EXISTS (SELECT FROM pg_roles WHERE rolname<>current_user AND pg_has_role(current_user,oid,%s))','MEMBER'):
        raise ConfiguracaoInvalida('A conta da API não pode assumir outra conta')
    if um("SELECT EXISTS (SELECT FROM pg_class WHERE relnamespace='public'::regnamespace AND relowner=current_user::regrole)"):
        raise ConfiguracaoInvalida('A conta da API não pode ser dona de tabelas')
    for t in HISTORICO:
        if um("SELECT has_table_privilege(%s,'DELETE,TRUNCATE') OR has_any_column_privilege(%s,'UPDATE')",t,t):
            raise ConfiguracaoInvalida(f'A conta da API pode alterar o histórico em {t}')

def preparar(d,senha_dono,senha_api):
    """Contas e banco vazio. Exige a conta administradora do PostgreSQL. Repetir só troca as senhas."""
    from psycopg import sql
    with ligar(d,dbname='postgres') as con:
        if not con.execute('SELECT rolsuper FROM pg_roles WHERE rolname=current_user').fetchone()[0]:
            raise ConfiguracaoInvalida('Use a conta administradora do PostgreSQL em RETAIL_PG para este comando')
        for conta,senha in ((INTERNO,None),(DONO,senha_dono),(API,senha_api)):
            if not con.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(conta,)).fetchone():
                con.execute(sql.SQL('CREATE ROLE {} NOLOGIN').format(sql.Identifier(conta)))
            if senha:
                # Cifrada aqui: a senha não passa pelo servidor nem pelos registros dele.
                cifrada=con.pgconn.encrypt_password(senha.encode(),conta.encode(),b'scram-sha-256').decode()
                con.execute(sql.SQL('ALTER ROLE {} LOGIN PASSWORD {}').format(sql.Identifier(conta),sql.Literal(cifrada)))
        # Só para entregar as funções internas a ela na migração.
        con.execute(f'GRANT {INTERNO} TO {DONO} WITH INHERIT FALSE, SET TRUE')
        banco=sql.Identifier(d['dbname'])
        if not con.execute('SELECT 1 FROM pg_database WHERE datname=%s',(d['dbname'],)).fetchone():
            con.execute(sql.SQL("CREATE DATABASE {} OWNER {} TEMPLATE template0 ENCODING 'UTF8' LOCALE 'C'").format(banco,sql.Identifier(DONO)))
        con.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(banco))
        con.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(banco,sql.Identifier(API)))

def migrar(d,modo):
    """Aplica os arquivos que faltam, todos ou nenhum. O modo é gravado uma vez e não muda."""
    with ligar(d) as con,con.transaction():
        if con.execute('SELECT current_user').fetchone()[0]!=DONO:
            raise ConfiguracaoInvalida(f'Use a conta {DONO} em RETAIL_PG para este comando')
        con.execute("SELECT pg_advisory_xact_lock(hashtextextended('migrar',0))")
        con.execute('CREATE TABLE IF NOT EXISTS migracoes(versao int PRIMARY KEY, resumo text NOT NULL, em timestamptz NOT NULL DEFAULT now())')
        feitas=dict(con.execute('SELECT versao,resumo FROM migracoes').fetchall())
        todas=migracoes()
        if set(feitas)-{n for n,_,_ in todas}:
            raise ConfiguracaoInvalida('O banco é de uma versão mais nova do programa')
        novas=[]
        for n,nome,b in todas:
            if n in feitas:
                if feitas[n]!=resumo(b):
                    raise ConfiguracaoInvalida(f'{nome} mudou depois de aplicado. Desfaça a mudança e crie outro arquivo')
                continue
            con.execute(b.decode('utf8'))
            con.execute('INSERT INTO migracoes(versao,resumo) VALUES(%s,%s)',(n,resumo(b)))
            novas.append(nome)
        con.execute('INSERT INTO instalacao SELECT %s WHERE NOT EXISTS (SELECT FROM instalacao)',(modo,))
        if con.execute('SELECT modo FROM instalacao').fetchone()[0]!=modo:
            raise ConfiguracaoInvalida(f'O banco não é do modo {modo}')
        return novas

def main(argv=None):
    a=argparse.ArgumentParser(prog='banco',description='Comandos do PostgreSQL. Usam RETAIL_PG, PGPASSWORD e RETAIL_MODO.')
    sub=a.add_subparsers(dest='comando',required=True)
    sub.add_parser('preparar',help='cria contas e banco vazio, com a conta administradora; pergunta as duas senhas novas')
    sub.add_parser('migrar',help='cria ou atualiza as tabelas, com a conta retail_dono')
    sub.add_parser('conferir',help='confere conta, versão e isolamento, com a conta retail_api')
    a=a.parse_args(argv)
    sys.stdout.reconfigure(encoding='utf8') if hasattr(sys.stdout,'reconfigure') else None
    try:
        if not postgres():
            raise ConfiguracaoInvalida('Defina RETAIL_PG')
        modo=os.getenv('RETAIL_MODO','laboratorio')
        if modo not in ('laboratorio','piloto'):
            raise ConfiguracaoInvalida('RETAIL_MODO deve ser laboratorio ou piloto')
        d=endereco()
        if a.comando=='preparar':
            senhas=[]
            for conta in (DONO,API):
                senhas.append(getpass.getpass(f'Senha nova de {conta}: '))
                if len(senhas[-1])<12 or getpass.getpass('Repita: ')!=senhas[-1]:
                    raise ConfiguracaoInvalida('As senhas precisam ter ao menos 12 caracteres e ser iguais')
            if senhas[0]==senhas[1]:
                raise ConfiguracaoInvalida('Use senhas diferentes: a API não pode conhecer a do dono')
            preparar(d,*senhas)
            print('Contas e banco prontos')
        elif a.comando=='migrar':
            print('Aplicadas: '+(', '.join(migrar(d,modo)) or 'nenhuma, já estava em dia'))
        else:
            with ligar(d) as con:
                examinar(con)
            print('Pronto')
    except ConfiguracaoInvalida as e:
        sys.exit(str(e))

if __name__=='__main__':
    main()
