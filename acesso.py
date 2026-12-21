"""Modos da API, login OIDC, sessões e vínculos (S7A). Contrato em docs/twin/14-contrato-s7.md.

laboratorio: chaves públicas, dados sintéticos, como sempre. piloto: só login, banco próprio, só nesta máquina.
O provedor diz quem é a pessoa; loja e papel vêm da tabela vinculos (D37)."""
import argparse,base64,hashlib,hmac,os,re,secrets,sqlite3,sys,time
from contextlib import closing
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode,urlsplit
import httpx,jwt
from fastapi import APIRouter,Depends,Header,HTTPException,Request,Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse,RedirectResponse
from pydantic import BaseModel,ConfigDict,model_validator
import banco
from banco import ConfiguracaoInvalida,Indisponivel,local
from domain import Name

RAIZ=Path(__file__).resolve().parent
LOJAS=('rio','sul')
PERFIS={f'{t}-{r}':(t,r) for t in LOJAS for r in ('edge','gestor','revisor','repositor')}
AREAS=('operacao','privacidade','qualidade')
Papel=Literal['gestor','revisor','repositor','administrador','aprovador']
Area=Literal['operacao','privacidade','qualidade']
COOKIE,COOKIE_LOGIN='__Host-sessao','__Host-login'
OCIOSA_S,TOTAL_S,LOGIN_S=30*60,8*3600,600
PENDENTE_S=7*86400       # quem entrou e nunca recebeu vínculo é apagado
ACESSO=('acesso',)       # trava única: login, vínculo e exclusão são raros e dependem uns dos outros
MARCA=0x52535031         # application_id do banco de piloto
GOOGLE='https://accounts.google.com'
MICROSOFT='login.microsoftonline.com'
LOCATARIO=re.compile(r'/[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}/v2\.0')

class Recusa(Exception):
    """Login que não pode ser aceito. O motivo é um código fixo, nunca conteúdo do token."""

def agora():
    return int(time.time())

def piloto():
    modo=os.getenv('RETAIL_MODO','laboratorio')
    if modo not in ('laboratorio','piloto'):
        raise ConfiguracaoInvalida('RETAIL_MODO deve ser laboratorio ou piloto')
    return modo=='piloto'

def fora_do_projeto(variavel):
    valor=os.getenv(variavel)
    if not valor:
        raise ConfiguracaoInvalida(f'{variavel} é obrigatório no modo piloto')
    p=Path(valor).resolve()
    if p.is_relative_to(RAIZ):
        raise ConfiguracaoInvalida(f'{variavel} deve ficar fora da pasta do projeto, que é pública')
    return p

def teste():
    """Provedor falso em uso: identidades não provam nada e nenhuma aprovação libera."""
    return os.getenv('RETAIL_PROVEDOR_TESTE')=='1'

def configuracao():
    nomes=dict(emissor='OIDC_EMISSOR',cliente='OIDC_CLIENTE',segredo='OIDC_SEGREDO',origem='RETAIL_ORIGEM')
    c={k:os.getenv(v,'') for k,v in nomes.items()}
    for k in ('emissor','cliente','origem'):
        if not c[k]:
            raise ConfiguracaoInvalida(f'{nomes[k]} é obrigatório no modo piloto')
    e,o=urlsplit(c['emissor']),urlsplit(c['origem'])
    if e.scheme!='https' and not (teste() and e.scheme=='http' and local(e.hostname)):
        raise ConfiguracaoInvalida('OIDC_EMISSOR deve usar https. Provedor local de teste exige RETAIL_PROVEDOR_TESTE=1')
    if e.hostname==MICROSOFT and not LOCATARIO.fullmatch(e.path):
        # common, organizations e o nome do domínio devolvem outro emissor no token: o login seria sempre recusado.
        raise ConfiguracaoInvalida('No Microsoft Entra, OIDC_EMISSOR é https://login.microsoftonline.com/<ID do locatário>/v2.0, com o ID numérico')
    if e.hostname=='accounts.google.com' and c['emissor']!=GOOGLE:
        raise ConfiguracaoInvalida(f'No Google, OIDC_EMISSOR é exatamente {GOOGLE}, sem barra no fim')
    if o.scheme not in ('http','https') or not local(o.hostname) or c['origem']!=f'{o.scheme}://{o.netloc}':
        raise ConfiguracaoInvalida('RETAIL_ORIGEM deve ser um endereço desta máquina, como http://127.0.0.1:5173')
    return c

# Banco

def abrir(loja=None,pessoa=None,dono=False):
    """Banco do modo atual. Um banco de laboratório nunca abre no piloto, nem o contrário (D38)."""
    piloto()
    return banco.abrir(abrir_sqlite,loja,pessoa,dono)

def abrir_sqlite():
    em_piloto=piloto()
    con=sqlite3.connect(fora_do_projeto('RETAIL_DB') if em_piloto else os.getenv('RETAIL_DB','demo.sqlite'),factory=banco.Lite)
    try:
        marcado=con.execute('PRAGMA application_id').fetchone()[0]==MARCA
        if em_piloto and not marcado:
            if con.execute('SELECT COUNT(*) FROM sqlite_master').fetchone()[0]:
                raise ConfiguracaoInvalida('O banco tem dados de laboratório e não pode ser usado no modo piloto')
            con.execute(f'PRAGMA application_id={MARCA}')
        if marcado and not em_piloto:
            raise ConfiguracaoInvalida('O banco é de piloto e não pode ser usado no modo laboratorio')
    except BaseException:
        con.close()
        raise
    return con

def acrescentar_coluna(con,tabela,nome,tipo):
    if nome not in {x[1] for x in con.execute(f'PRAGMA table_info({tabela})')}:
        try:
            con.execute(f'ALTER TABLE {tabela} ADD COLUMN {nome} {tipo}')
        except sqlite3.OperationalError as e:
            if 'duplicate column' not in str(e):  # outra conexão migrou antes
                raise

def conectar(loja=None,dono=False):
    con=abrir(loja,dono=dono)
    if con.postgres:
        return con
    con.row_factory=sqlite3.Row
    # Nome, e-mail e identificação no provedor ficam só em pessoas: apagar a linha não altera o histórico.
    con.execute('''CREATE TABLE IF NOT EXISTS pessoas(id TEXT PRIMARY KEY, emissor TEXT, sub TEXT, nome TEXT, email TEXT,
        vista INTEGER, UNIQUE(emissor,sub))''')
    con.execute('''CREATE TABLE IF NOT EXISTS vinculos(id TEXT PRIMARY KEY, pessoa TEXT, loja TEXT, papel TEXT, area TEXT,
        criado INTEGER, criado_por TEXT, retirado INTEGER, retirado_por TEXT)''')
    con.execute('''CREATE UNIQUE INDEX IF NOT EXISTS vinculo_ativo ON vinculos(pessoa,loja,papel,COALESCE(area,''))
        WHERE retirado IS NULL''')
    con.execute('CREATE TABLE IF NOT EXISTS sessoes(hash TEXT PRIMARY KEY, pessoa TEXT, vinculo TEXT, criada INTEGER, usada INTEGER)')
    con.execute('CREATE TABLE IF NOT EXISTS logins(estado TEXT PRIMARY KEY, navegador TEXT, nonce TEXT, verificador TEXT, criado INTEGER)')
    return con

def conferir_inicio():
    """Chamada ao iniciar a API. No laboratório, não cria arquivo."""
    if piloto():
        configuracao()
        fora_do_projeto('RETAIL_DOCUMENTOS')
        conectar().close()
    elif banco.postgres() or Path(os.getenv('RETAIL_DB','demo.sqlite')).exists():
        abrir().close()

# Provedor

def cliente_http():
    return httpx.Client(timeout=10,follow_redirects=False)

def resumo(texto):
    return hashlib.sha256(texto.encode()).hexdigest()

def _json(r):
    if r.status_code!=200:
        raise Recusa('provedor')
    d=r.json()
    if not isinstance(d,dict):
        raise Recusa('provedor')
    return d

def descobrir(http,c):
    d=_json(http.get(c['emissor'].rstrip('/')+'/.well-known/openid-configuration'))
    if d.get('issuer')!=c['emissor']:
        raise Recusa('provedor')
    for k in ('authorization_endpoint','token_endpoint','jwks_uri'):
        u=urlsplit(str(d.get(k,'')))
        if u.scheme!='https' and not (teste() and local(u.hostname)):
            raise Recusa('provedor')
    return d

def validar(token,chaves,c,nonce):
    """Assinatura, emissor, destinatário, prazo e nonce. Só algoritmos assimétricos."""
    try:
        kid=jwt.get_unverified_header(token).get('kid')
        candidatas=[k for k in jwt.PyJWKSet.from_dict(chaves).keys if k.key_id==kid]
        if len(candidatas)!=1:
            raise Recusa('token')
        # O Google documenta as duas formas do próprio emissor. A pessoa é gravada sempre com a configurada.
        emissores=[GOOGLE,'accounts.google.com'] if c['emissor']==GOOGLE else [c['emissor']]
        d=jwt.decode(token,candidatas[0],algorithms=['RS256','ES256'],audience=c['cliente'],issuer=emissores,leeway=60,
                     options=dict(require=['exp','iat','iss','aud','sub','nonce']))
    except jwt.PyJWTError:
        raise Recusa('token') from None
    varios=isinstance(d['aud'],list) and len(d['aud'])>1
    if (varios or 'azp' in d) and d.get('azp')!=c['cliente']:
        raise Recusa('token')
    if not hmac.compare_digest(str(d['nonce']).encode(),nonce.encode()) or not isinstance(d['sub'],str) or not d['sub']:
        raise Recusa('token')
    return d

def trocar_codigo(c,codigo,verificador,nonce):
    try:
        with cliente_http() as http:
            d=descobrir(http,c)
            corpo=dict(grant_type='authorization_code',code=codigo,redirect_uri=c['origem']+'/v1/auth/callback',
                       client_id=c['cliente'],code_verifier=verificador)
            if c['segredo']:
                corpo['client_secret']=c['segredo']
            r=_json(http.post(d['token_endpoint'],data=corpo))
            return validar(str(r.get('id_token','')),_json(http.get(d['jwks_uri'])),c,nonce)
    except (httpx.HTTPError,ValueError):
        raise Recusa('provedor') from None

# Sessão

class Usuario(tuple):
    """(loja, papel), como no laboratório. No piloto, traz também a pessoa e a conferência do vínculo."""
    pessoa=None
    area=None
    @staticmethod
    def vale():
        return True

def ler_sessao(con,token):
    """Sessão válida e, se houver, o vínculo ativo dela."""
    if not token:
        return None
    t=agora()
    s=con.execute('SELECT pessoa FROM sessoes WHERE hash=?',(resumo(token),)).fetchone()
    if not s:
        return None
    con.assumir(s['pessoa'])   # a partir daqui, o PostgreSQL mostra a pessoa e os vínculos dela
    s=con.execute('''SELECT s.hash,s.criada,s.usada,p.id pessoa,p.nome,p.email,v.id vinculo,v.loja,v.papel,v.area FROM sessoes s
        JOIN pessoas p ON p.id=s.pessoa LEFT JOIN vinculos v ON v.id=s.vinculo AND v.pessoa=p.id AND v.retirado IS NULL
        WHERE s.hash=? AND p.emissor=?''',(resumo(token),configuracao()['emissor'])).fetchone()
    return s if s and t-s['usada']<OCIOSA_S and t-s['criada']<TOTAL_S else None

def usar_sessao(con,request):
    s=ler_sessao(con,request.cookies.get(COOKIE))
    if not s:
        raise HTTPException(401,'Entre para continuar')
    # As telas se atualizam sozinhas; só ação da pessoa adia o fim por falta de uso.
    if (request.method!='GET' or request.headers.get('x-atividade')=='1') and agora()-s['usada']>=30:
        with con:
            con.execute('UPDATE sessoes SET usada=? WHERE hash=?',(agora(),s['hash']))
    return s

def identity(request:Request,x_demo_key:str|None=Header(None,description='Obrigatório no modo laboratorio e recusado no modo piloto')):
    if not piloto():
        if x_demo_key is None:
            raise RequestValidationError([dict(type='missing',loc=('header','x-demo-key'),msg='Field required',input=None)])
        if x_demo_key not in PERFIS:
            raise HTTPException(403)
        return Usuario(PERFIS[x_demo_key])
    with closing(conectar()) as con:
        s=usar_sessao(con,request)
    if not s['vinculo']:
        raise HTTPException(403,'Sem vínculo ativo')
    u=Usuario((s['loja'],s['papel']))
    u.pessoa,u.area=s['pessoa'],s['area']
    token,vinculo=request.cookies.get(COOKIE),s['vinculo']
    def vale():
        with closing(conectar()) as con:
            x=ler_sessao(con,token)
            return bool(x) and x['vinculo']==vinculo
    u.vale=vale
    return u

async def ainda_vale(user):
    return await run_in_threadpool(user.vale)

def so_piloto():
    if not piloto():
        raise HTTPException(409,'Disponível só no modo piloto')

class Portaria:
    """No piloto: só esta máquina, sem chave pública e sem escrita vinda de outra origem. No laboratório, não interfere."""
    def __init__(self,app):
        self.app=app

    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or not piloto():
            return await self.app(scope,receive,send)
        h={k.decode('latin1').lower():v.decode('latin1') for k,v in scope['headers']}
        erro=None
        if not local((scope.get('client') or ('',))[0]) or not local(urlsplit('//'+h.get('host','')).hostname):
            erro='O modo piloto atende só nesta máquina'
        elif 'x-demo-key' in h:
            erro='Chave de laboratório recusada no modo piloto'
        elif scope['method'] not in ('GET','HEAD','OPTIONS') and h.get('origin')!=configuracao()['origem']:
            erro='Origem não autorizada'
        if erro:
            return await JSONResponse(dict(detail=erro),403)(scope,receive,send)

        async def enviar(m):
            if m['type']=='http.response.start' and not any(k.lower()==b'cache-control' for k,_ in m['headers']):
                m=m|dict(headers=[*m['headers'],(b'cache-control',b'no-store')])
            await send(m)
        await self.app(scope,receive,enviar)

class Escolha(BaseModel):
    model_config=ConfigDict(strict=True,extra='forbid')
    vinculo:Name

class NovoVinculo(BaseModel):
    """A loja não é aceita aqui: vem do vínculo de quem administra."""
    model_config=ConfigDict(strict=True,extra='forbid')
    pessoa:Name
    papel:Papel
    area:Area|None=None

    @model_validator(mode='after')
    def conferir_area(self):
        if (self.papel=='aprovador')!=(self.area is not None):
            raise ValueError('area: obrigatória para aprovador e proibida nos demais')
        return self

def vincular(con,pessoa,loja,papel,area,por):
    """Dentro de uma transação. Repetir o mesmo vínculo ativo não cria outro."""
    if not con.execute('SELECT 1 WHERE pessoa_existe(?)' if con.postgres else 'SELECT 1 FROM pessoas WHERE id=?',(pessoa,)).fetchone():
        raise HTTPException(404,'Pessoa não encontrada')
    v=con.execute("SELECT id FROM vinculos WHERE pessoa=? AND loja=? AND papel=? AND COALESCE(area,'')=? AND retirado IS NULL",
                  (pessoa,loja,papel,area or '')).fetchone()
    if v:
        return dict(duplicado=True,id=v['id'])
    id='v-'+secrets.token_hex(6)
    con.execute('INSERT INTO vinculos(id,pessoa,loja,papel,area,criado,criado_por) VALUES(?,?,?,?,?,?,?)',
                (id,pessoa,loja,papel,area,agora(),por))
    return dict(duplicado=False,id=id)

def limpar(con):
    t=agora()
    con.execute('DELETE FROM logins WHERE criado<?',(t-LOGIN_S,))
    con.execute('DELETE FROM sessoes WHERE usada<? OR criada<?',(t-OCIOSA_S,t-TOTAL_S))
    if con.postgres:
        con.execute('SELECT apagar_pendentes(?)',(t-PENDENTE_S,))
        return
    con.execute('''DELETE FROM pessoas WHERE vista<? AND id NOT IN (SELECT pessoa FROM vinculos)
        AND id NOT IN (SELECT pessoa FROM sessoes)''',(t-PENDENTE_S,))

def rotas_acesso():
    api=APIRouter(prefix='/v1')
    biscoito=dict(secure=True,httponly=True,samesite='lax',path='/')

    @api.get('/auth/session')
    def sessao(request:Request):
        if not piloto():
            return dict(modo='laboratorio')
        with closing(conectar()) as con:
            s=ler_sessao(con,request.cookies.get(COOKIE))
            if not s:
                return dict(modo='piloto',teste=teste(),autenticado=False)
            return dict(modo='piloto',teste=teste(),autenticado=True,pessoa=dict(id=s['pessoa'],nome=s['nome'],email=s['email']),
                ativo=s['vinculo'],expira_em=min(s['usada']+OCIOSA_S,s['criada']+TOTAL_S),
                vinculos=[dict(x) for x in con.execute(
                    'SELECT id,loja,papel,area FROM vinculos WHERE pessoa=? AND retirado IS NULL ORDER BY loja,papel,area',(s['pessoa'],))])

    @api.get('/auth/login',dependencies=[Depends(so_piloto)])
    def entrar():
        c=configuracao()
        try:
            with cliente_http() as http:
                destino=descobrir(http,c)['authorization_endpoint']
        except (Recusa,httpx.HTTPError,ValueError):
            return RedirectResponse(c['origem']+'/?modo=acesso&erro=provedor',303)
        estado,navegador,nonce,verificador=(secrets.token_urlsafe(32) for _ in range(4))
        with closing(conectar()) as con,con:
            con.gravar(ACESSO)
            limpar(con)
            con.execute('INSERT INTO logins VALUES(?,?,?,?,?)',(resumo(estado),resumo(navegador),nonce,verificador,agora()))
        desafio=base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).rstrip(b'=').decode()
        r=RedirectResponse(destino+('&' if '?' in destino else '?')+urlencode(dict(
            response_type='code',client_id=c['cliente'],redirect_uri=c['origem']+'/v1/auth/callback',scope='openid profile email',
            state=estado,nonce=nonce,code_challenge=desafio,code_challenge_method='S256',prompt='select_account')),303)
        r.set_cookie(COOKIE_LOGIN,navegador,max_age=LOGIN_S,**biscoito)
        return r

    @api.get('/auth/callback',dependencies=[Depends(so_piloto)])
    def retorno(request:Request,state:str='',code:str='',error:str='',iss:str|None=None):
        c=configuracao()
        try:
            with closing(conectar()) as con,con:
                con.gravar(ACESSO)
                x=con.execute('SELECT * FROM logins WHERE estado=?',(resumo(state),)).fetchone()
                # O login só termina no navegador que o começou, e uma única vez.
                if (not x or x['criado']<agora()-LOGIN_S
                        or not hmac.compare_digest(x['navegador'],resumo(request.cookies.get(COOKIE_LOGIN,'')))):
                    raise Recusa('expirado')
                con.execute('DELETE FROM logins WHERE estado=?',(x['estado'],))
            if error or not code:
                raise Recusa('cancelado')
            if iss not in (None,c['emissor']):
                raise Recusa('token')
            d=trocar_codigo(c,code,x['verificador'],x['nonce'])
        except Recusa as e:
            r=RedirectResponse(f"{c['origem']}/?modo=acesso&erro={e}",303)
            r.delete_cookie(COOKIE_LOGIN,**biscoito)
            return r
        token,t=secrets.token_urlsafe(32),agora()
        texto=lambda k:str(d.get(k) or '').replace('\0','')[:200]
        # Quem dá o vínculo reconhece a pessoa pelo e-mail: o que o provedor diz não ter verificado não aparece.
        email='' if d.get('email_verified') in (False,'false') else texto('email') or texto('preferred_username')  # o Entra pode não mandar e-mail
        with closing(conectar()) as con,con:
            con.gravar(ACESSO)
            p=con.execute('SELECT pessoa_de(?,?) id' if con.postgres else 'SELECT id FROM pessoas WHERE emissor=? AND sub=?',(c['emissor'],d['sub'])).fetchone()
            pessoa=p and p['id'] or 'p-'+secrets.token_hex(6)
            con.assumir(pessoa)
            con.execute('''INSERT INTO pessoas VALUES(?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET nome=excluded.nome,email=excluded.email,vista=excluded.vista''',
                        (pessoa,c['emissor'],d['sub'],texto('name'),email,t))
            con.execute('DELETE FROM sessoes WHERE hash=?',(resumo(request.cookies.get(COOKIE,'')),))
            ativos=con.execute('SELECT id FROM vinculos WHERE pessoa=? AND retirado IS NULL',(pessoa,)).fetchall()
            con.execute('INSERT INTO sessoes VALUES(?,?,?,?,?)',(resumo(token),pessoa,ativos[0]['id'] if len(ativos)==1 else None,t,t))
        r=RedirectResponse(c['origem']+'/?modo=acesso',303)
        r.delete_cookie(COOKIE_LOGIN,**biscoito)
        r.set_cookie(COOKIE,token,max_age=TOTAL_S,**biscoito)
        return r

    @api.post('/auth/logout',status_code=204,dependencies=[Depends(so_piloto)])
    def sair(request:Request):
        with closing(conectar()) as con,con:
            con.execute('DELETE FROM sessoes WHERE hash=?',(resumo(request.cookies.get(COOKIE,'')),))
        r=Response(status_code=204)
        r.delete_cookie(COOKIE,**biscoito)
        return r

    @api.post('/auth/vinculo',dependencies=[Depends(so_piloto)])
    def escolher(e:Escolha,request:Request):
        with closing(conectar()) as con:
            s=usar_sessao(con,request)
            with con:
                if not con.execute('SELECT 1 FROM vinculos WHERE id=? AND pessoa=? AND retirado IS NULL',(e.vinculo,s['pessoa'])).fetchone():
                    raise HTTPException(404)
                con.execute('UPDATE sessoes SET vinculo=? WHERE hash=?',(e.vinculo,s['hash']))
        return dict(ativo=e.vinculo)

    def administrador(user=Depends(identity)):
        so_piloto()
        if user[1]!='administrador':
            raise HTTPException(403)
        return user

    @api.get('/access')
    def listar(user=Depends(administrador)):
        """Quem tem vínculo nesta loja e quem entrou e ainda não tem vínculo algum."""
        with closing(conectar(user[0])) as con:
            con.fotografar()
            vs=[dict(x) for x in con.execute(
                'SELECT pessoa,id,papel,area FROM vinculos WHERE loja=? AND retirado IS NULL ORDER BY papel,area',(user[0],))]
            ps=con.execute('''SELECT id,nome,email FROM pessoas WHERE id IN (SELECT pessoa FROM vinculos WHERE loja=? AND retirado IS NULL)
                OR (emissor=? AND '''+('sem_vinculo(id)' if con.postgres else 'id NOT IN (SELECT pessoa FROM vinculos WHERE retirado IS NULL)')+') ORDER BY nome,id',
                (user[0],configuracao()['emissor'])).fetchall()
        return dict(loja=user[0],pessoas=[dict(p)|dict(vinculos=[{k:v[k] for k in ('id','papel','area')} for v in vs if v['pessoa']==p['id']])
                                          for p in ps])

    @api.post('/access')
    def criar(n:NovoVinculo,user=Depends(administrador)):
        if n.pessoa==user.pessoa:
            raise HTTPException(403,'Ninguém altera os próprios vínculos')
        with closing(conectar(user[0])) as con,con:
            con.gravar(ACESSO)
            return vincular(con,n.pessoa,user[0],n.papel,n.area,user.pessoa)

    @api.post('/access/{vinculo}/revoke')
    def retirar(vinculo:Name,user=Depends(administrador)):
        with closing(conectar(user[0])) as con,con:
            con.gravar(ACESSO)
            v=con.execute('SELECT * FROM vinculos WHERE id=? AND loja=?',(vinculo,user[0])).fetchone()
            if not v:
                raise HTTPException(404)
            if v['pessoa']==user.pessoa:
                raise HTTPException(403,'Ninguém altera os próprios vínculos')
            con.execute('UPDATE vinculos SET retirado=?,retirado_por=? WHERE id=? AND retirado IS NULL',(agora(),user.pessoa,vinculo))
            return dict(duplicado=v['retirado'] is not None,id=vinculo)

    return api

def conferir(provedor=False):
    """O que falta para o modo piloto. Nunca imprime o segredo, só se ele existe."""
    try:
        if not piloto():
            raise ConfiguracaoInvalida('Defina RETAIL_MODO=piloto')
        c=configuracao()
        for v in ('RETAIL_DOCUMENTOS',) if banco.postgres() else ('RETAIL_DB','RETAIL_DOCUMENTOS'):
            fora_do_projeto(v)
        if banco.postgres():
            banco.endereco()
    except ConfiguracaoInvalida as e:
        sys.exit(f'Configuração incompleta: {e}')
    avisos=[]
    if teste():
        avisos.append('RETAIL_PROVEDOR_TESTE=1: nenhuma aprovação libera a bancada')
    if not c['segredo']:
        avisos.append('OIDC_SEGREDO vazio. Google e Microsoft Entra exigem o segredo em aplicativo Web')
    print('Banco:','PostgreSQL; confira com python -m banco conferir' if banco.postgres() else 'SQLite')
    print('Emissor:',c['emissor'])
    print('Aplicativo:',c['cliente'])
    print('Segredo:','definido' if c['segredo'] else 'ausente')
    print('Endereço de retorno a registrar no provedor:',c['origem']+'/v1/auth/callback')
    if provedor:
        try:
            with cliente_http() as http:
                d=descobrir(http,c)
                chaves=_json(http.get(d['jwks_uri'])).get('keys')
            if not isinstance(chaves,list) or not chaves:
                raise Recusa('provedor')
            print(f'Provedor respondeu: emissor confere, {len(chaves)} chaves de assinatura')
        except (Recusa,httpx.HTTPError,ValueError):
            sys.exit('O provedor não respondeu como esperado. Confira OIDC_EMISSOR e a conexão')
    for x in avisos:
        print('Aviso:',x)
    print('Pronto' if not avisos else 'Pronto para teste, não para aprovar')

# Comandos de quem administra a máquina: o primeiro vínculo não pode vir de uma tela.

def main(argv=None):
    a=argparse.ArgumentParser(prog='acesso',description='Vínculos do modo piloto, com as mesmas variáveis RETAIL_* e OIDC_* da API.')
    sub=a.add_subparsers(dest='comando',required=True)
    sub.add_parser('listar',help='pessoas que já entraram e seus vínculos')
    v=sub.add_parser('vincular',help='cria um vínculo; use para o primeiro administrador')
    v.add_argument('pessoa')
    v.add_argument('loja',choices=LOJAS)
    v.add_argument('papel',choices=Papel.__args__)
    v.add_argument('--area',choices=AREAS)
    sub.add_parser('retirar',help='retira um vínculo').add_argument('vinculo')
    sub.add_parser('excluir',help='apaga nome, e-mail e acesso; o histórico fica só com o código').add_argument('pessoa')
    sub.add_parser('conferir',help='confere a configuração sem mostrar o segredo').add_argument(
        '--provedor',action='store_true',help='também consulta o provedor pela internet')
    a=a.parse_args(argv)
    sys.stdout.reconfigure(encoding='utf8') if hasattr(sys.stdout,'reconfigure') else None
    if a.comando=='conferir':
        return conferir(a.provedor)
    try:
        if not piloto():
            raise ConfiguracaoInvalida('Defina RETAIL_MODO=piloto')
        with closing(conectar(dono=True)) as con,con:
            con.gravar(ACESSO)
            if a.comando=='listar':
                for p in con.execute('SELECT * FROM pessoas ORDER BY vista DESC').fetchall():
                    print(p['id'],p['nome'] or '—',p['email'] or '—')
                    for x in con.execute('SELECT * FROM vinculos WHERE pessoa=? AND retirado IS NULL',(p['id'],)):
                        print('  ',x['id'],x['loja'],x['papel'],x['area'] or '')
            elif a.comando=='vincular':
                NovoVinculo(pessoa=a.pessoa,papel=a.papel,area=a.area)
                print(vincular(con,a.pessoa,a.loja,a.papel,a.area,'maquina')['id'])
            elif a.comando=='retirar':
                if not con.execute("UPDATE vinculos SET retirado=?,retirado_por='maquina' WHERE id=? AND retirado IS NULL",
                                   (agora(),a.vinculo)).rowcount:
                    sys.exit('Vínculo ativo não encontrado')
                print('Vínculo retirado')
            else:
                if not con.execute('DELETE FROM pessoas WHERE id=?',(a.pessoa,)).rowcount:
                    sys.exit('Pessoa não encontrada')
                con.execute('DELETE FROM sessoes WHERE pessoa=?',(a.pessoa,))
                con.execute("UPDATE vinculos SET retirado=?,retirado_por='maquina' WHERE pessoa=? AND retirado IS NULL",(agora(),a.pessoa))
                print('Pessoa excluída')
    except HTTPException as e:
        sys.exit(str(e.detail))
    except ConfiguracaoInvalida as e:
        sys.exit(str(e))
    except Indisponivel:
        sys.exit('Banco indisponível')
    except ValueError:
        sys.exit('--area: obrigatória para aprovador e proibida nos demais')

if __name__=='__main__':
    main()
