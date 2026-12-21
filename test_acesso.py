import io,json,os,sqlite3,tempfile,time,unittest
from datetime import date,timedelta
from contextlib import closing,redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs,urlsplit
import httpx,jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
import acesso,aprovacoes,runs
from app import app
from demo import client as laboratorio,headers
from simulator.bancada import etapas
from simulator.bancada.campanha import NOMINAL,Pesagem,calibrar
from simulator.provedor_falso import criar
from test_runs import corpo,sse

ORIGEM,EMISSOR,CLIENTE='https://127.0.0.1:5173','https://idp.exemplo.invalid','retail-teste'
FRASE='Li o documento inteiro e concordo.'

def rotas():
    """Todas as rotas da API, inclusive as de roteadores incluídos."""
    return [(m.upper(),c) for c,ms in app.openapi()['paths'].items() for m in ms]

class Piloto(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d=Path(d.name)
        self.docs=self.d/'docs'; self.docs.mkdir()
        self.ambiente(RETAIL_MODO='piloto',RETAIL_DB=str(self.d/'p.sqlite'),RETAIL_DOCUMENTOS=str(self.docs),
                      OIDC_EMISSOR=EMISSOR,OIDC_CLIENTE=CLIENTE,OIDC_SEGREDO='s3',RETAIL_ORIGEM=ORIGEM,RETAIL_PROVEDOR_TESTE='0')
        self.provedor()

    def ambiente(self,**v):
        p=patch.dict(os.environ,v); p.start(); self.addCleanup(p.stop)

    def provedor(self,**kw):
        falso=criar(EMISSOR,CLIENTE,ORIGEM+'/v1/auth/callback',segredo='s3',**kw)
        self.idp=lambda:TestClient(falso,base_url=EMISSOR,follow_redirects=False)
        p=patch.object(acesso,'cliente_http',self.idp); p.start(); self.addCleanup(p.stop)

    def navegador(self,**kw):
        return TestClient(app,**(dict(base_url=ORIGEM,client=('127.0.0.1',1),follow_redirects=False,headers=dict(origin=ORIGEM))|kw))

    def ida(self,n,pessoa):
        """Até o provedor devolver o código. Retorna o endereço de retorno."""
        r=n.get('/v1/auth/login'); self.assertEqual(r.status_code,303)
        with self.idp() as idp:
            return idp.get(r.headers['location'].replace('/authorize?',f'/entrar?pessoa={pessoa}&')).headers['location']

    def entrar(self,pessoa):
        n=self.navegador(); r=n.get(self.ida(n,pessoa))
        self.assertEqual(r.headers['location'],ORIGEM+'/?modo=acesso',r.text)
        return n

    def eu(self,n): return n.get('/v1/auth/session').json()

    def vincular(self,pessoa,loja,papel,area=None):
        """Como quem administra a máquina."""
        with redirect_stdout(io.StringIO()) as s: acesso.main(['vincular',pessoa,loja,papel,*(['--area',area] if area else [])])
        return s.getvalue().strip()

    def com_papel(self,pessoa,papel,area=None,loja='rio'):
        id=self.eu(self.entrar(pessoa))['pessoa']['id']
        v=self.vincular(id,loja,papel,area); n=self.entrar(pessoa)
        self.assertEqual(n.post('/v1/auth/vinculo',json=dict(vinculo=v)).status_code,200)
        return n,id,v

    def semear(self,*eventos):
        """Execução sintética gravada como o equipamento gravaria: não há edge no piloto."""
        ids=[]
        def edge(): u=acesso.Usuario(('rio','edge')); return u
        app.dependency_overrides[acesso.identity]=edge
        try:
            n=self.navegador(); run=n.post('/v1/runs',json=corpo()).json()['run_id']
            for i,(s,q,kind,x) in enumerate(eventos):
                n.post(f'/v1/runs/{run}/events',json=dict(evento=dict(id=f'{s}-{q}',session=s,seq=q,kind=kind,**x),
                    quadro=dict(zona=None,caminho=[[1000*(i+1),1,8]]))).raise_for_status()
        finally:
            app.dependency_overrides.clear()
        return run

class Modos(Piloto):
    def test_chave_publica_recusada_em_todas_as_rotas(self):
        n,_,_=self.com_papel('ana','gestor')
        todas=rotas(); self.assertGreater(len(todas),20)
        for metodo,caminho in todas:
            for papel in ('rio-gestor','rio-edge'):
                r=n.request(metodo,caminho.replace('{','').replace('}',''),headers={'X-Demo-Key':papel},json={} if metodo=='POST' else None)
                self.assertEqual((r.status_code,r.json()['detail']),(403,'Chave de laboratório recusada no modo piloto'),caminho)

    def test_sem_sessao_nenhuma_rota_responde(self):
        livres={'/v1/auth/session','/v1/auth/login','/v1/auth/callback','/v1/auth/logout'}
        n=self.navegador(); validos=dict(run_id='r',session='s',vinculo='v',escopo='bancada',area='operacao')
        for metodo,caminho in rotas():
            if caminho not in livres:
                r=n.request(metodo,caminho.format(**validos),json={} if metodo=='POST' else None)
                self.assertIn(r.status_code,(401,422),caminho)
                self.assertNotIn('run_id":',r.text)
        # Com corpo válido, a recusa é por falta de sessão.
        self.assertEqual(n.post('/v1/access',json=dict(pessoa='p',papel='gestor')).status_code,401)
        self.assertEqual(n.get('/v1/runs').status_code,401)

    def test_bancos_nao_se_misturam(self):
        lab=self.d/'lab.sqlite'
        with closing(sqlite3.connect(lab)) as con,con: con.execute('CREATE TABLE events(x)')
        with patch.dict(os.environ,RETAIL_DB=str(lab)),self.assertRaisesRegex(acesso.ConfiguracaoInvalida,'laboratório'):
            with self.navegador(): pass   # a API não inicia
        with self.navegador(): pass
        with patch.dict(os.environ,RETAIL_MODO='laboratorio'),self.assertRaisesRegex(acesso.ConfiguracaoInvalida,'de piloto'):
            with TestClient(app): pass

    def test_configuracao_insegura_nao_inicia(self):
        for ruim in (dict(OIDC_EMISSOR=''),dict(OIDC_EMISSOR='http://idp.exemplo.invalid'),dict(OIDC_EMISSOR='http://127.0.0.1:9000'),
                     dict(RETAIL_ORIGEM='https://loja.exemplo.invalid'),dict(RETAIL_ORIGEM=ORIGEM+'/'),dict(RETAIL_DB=''),
                     dict(RETAIL_DB=str(acesso.RAIZ/'x.sqlite')),dict(RETAIL_DOCUMENTOS=str(acesso.RAIZ/'docs')),dict(RETAIL_MODO='outro')):
            with patch.dict(os.environ,ruim),self.assertRaises(acesso.ConfiguracaoInvalida,msg=ruim):
                with self.navegador(): pass
        self.assertFalse((acesso.RAIZ/'x.sqlite').exists())

    def test_so_esta_maquina_e_esta_origem(self):
        n,_,v=self.com_papel('ana','gestor'); cookies=dict(n.cookies)
        fora=self.navegador(client=('192.168.0.9',1),cookies=cookies); self.assertEqual(fora.get('/v1/runs').status_code,403)
        self.assertEqual(n.get('/v1/runs',headers=dict(host='loja.exemplo.invalid')).status_code,403)
        for origem in ('https://mal.exemplo.invalid','null','http://127.0.0.1:5173'):
            self.assertEqual(n.post('/v1/auth/vinculo',json=dict(vinculo=v),headers=dict(origin=origem)).status_code,403)
        sem=self.navegador(cookies=cookies,headers={}); self.assertEqual(sem.post('/v1/auth/logout').status_code,403)
        self.assertEqual(n.get('/v1/runs').status_code,200)

    def test_laboratorio_sem_mudanca(self):
        with patch.dict(os.environ,RETAIL_MODO='laboratorio',RETAIL_DB=str(self.d/'lab.sqlite')):
            self.assertEqual(laboratorio.get('/v1/auth/session').json(),dict(modo='laboratorio'))
            self.assertEqual(laboratorio.get('/v1/runs',headers=headers('rio-gestor')).status_code,200)
            r=laboratorio.get('/v1/runs')
            self.assertEqual((r.status_code,r.json()['detail'][0]['loc'],r.json()['detail'][0]['msg']),(422,['header','x-demo-key'],'Field required'))
            self.assertEqual(laboratorio.get('/v1/runs',headers=headers('x')).status_code,403)
            for rota in ('/v1/access','/v1/approvals'): self.assertIn(laboratorio.get(rota,headers=headers('rio-gestor')).status_code,(403,409))
            self.assertEqual(laboratorio.get('/v1/auth/login',follow_redirects=False).status_code,409)

class Configuracao(Piloto):
    def comando(self,*a):
        with redirect_stdout(io.StringIO()) as s: acesso.main(['conferir',*a])
        return s.getvalue()

    def test_emissor_do_microsoft(self):
        guid='0f8fad5b-d9cb-469f-a165-70867728950e'
        for ruim in ('common','organizations','consumers','empresa.onmicrosoft.com',f'{guid}',f'{guid}/v2.0/x'):
            self.ambiente(OIDC_EMISSOR=f'https://login.microsoftonline.com/{ruim}')
            with self.assertRaisesRegex(acesso.ConfiguracaoInvalida,'ID do locatário'): acesso.configuracao()
        self.ambiente(OIDC_EMISSOR=f'https://login.microsoftonline.com/{guid}/v2.0'); acesso.configuracao()
        self.ambiente(OIDC_EMISSOR=f'https://login.microsoftonline.com/common/v2.0')
        with self.assertRaisesRegex(SystemExit,'Configuração incompleta'): self.comando()

    def test_emissor_do_google(self):
        for ruim in ('https://accounts.google.com/','https://accounts.google.com/o/oauth2/v2/auth'):
            self.ambiente(OIDC_EMISSOR=ruim)
            with self.assertRaisesRegex(acesso.ConfiguracaoInvalida,'sem barra no fim'): acesso.configuracao()
        self.ambiente(OIDC_EMISSOR=acesso.GOOGLE); acesso.configuracao()

    def test_conferir_sem_mostrar_segredo(self):
        s=self.comando(); self.assertNotIn('s3',s.replace('/v1','')); self.assertIn('Segredo: definido',s)
        self.assertIn(f'{ORIGEM}/v1/auth/callback',s); self.assertTrue(s.strip().endswith('Pronto'))
        self.assertIn('Provedor respondeu: emissor confere, 1 chaves',self.comando('--provedor'))
        self.ambiente(OIDC_SEGREDO='',RETAIL_PROVEDOR_TESTE='1'); s=self.comando()
        self.assertIn('Segredo: ausente',s); self.assertIn('nenhuma aprovação libera',s); self.assertIn('não para aprovar',s)
        with patch.object(acesso,'cliente_http',lambda:httpx.Client(transport=httpx.MockTransport(lambda r:httpx.Response(500)))):
            with self.assertRaisesRegex(SystemExit,'não respondeu'): self.comando('--provedor')
        self.ambiente(RETAIL_MODO='laboratorio')
        with self.assertRaisesRegex(SystemExit,'RETAIL_MODO=piloto'): self.comando()

class Login(Piloto):
    def test_sessao(self):
        n=self.navegador(); self.assertEqual(self.eu(n),dict(modo='piloto',teste=False,autenticado=False))
        r=n.get(self.ida(n,'ana')); cookie=r.headers['set-cookie']
        sessao=next(x for x in r.headers.get_list('set-cookie') if x.startswith('__Host-sessao='))
        for parte in ('HttpOnly','Secure','SameSite=lax','Path=/'): self.assertIn(parte,sessao)
        self.assertNotIn('Domain',sessao)
        s=self.eu(n); self.assertEqual((s['autenticado'],s['pessoa']['nome'],s['vinculos'],s['ativo']),(True,'Ana (fictícia)',[],None))
        self.assertEqual(n.get('/v1/runs').json()['detail'],'Sem vínculo ativo')
        # O banco não guarda o token da sessão nem o do provedor.
        token=n.cookies['__Host-sessao']
        self.assertNotIn(token.encode(),(self.d/'p.sqlite').read_bytes())
        self.assertEqual(n.post('/v1/auth/logout').status_code,204)
        self.assertFalse(self.eu(n)['autenticado'])
        self.assertEqual(self.navegador(cookies={'__Host-sessao':token}).get('/v1/runs').status_code,401)

    def recusado(self,motivo,n=None,retorno=None):
        n=n or self.navegador(); r=n.get(retorno or self.ida(n,'ana'))
        self.assertEqual((r.status_code,r.headers['location']),(303,f'{ORIGEM}/?modo=acesso&erro={motivo}'))
        self.assertFalse(self.eu(n)['autenticado'])

    def test_token_invalido(self):
        t=int(time.time()); outra=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        ruins=dict(emissor=dict(iss='https://outro.invalid'),destinatario=dict(aud='outro'),prazo=dict(exp=t-120),futuro=dict(iat=t+900),
                   nonce=dict(nonce='x'),varios=dict(aud=[CLIENTE,'outro']),azp=dict(azp='outro'),sub=dict(sub=''))
        for nome,muda in ruins.items():
            with self.subTest(nome): self.provedor(adulterar=lambda c,m=muda:c|m); self.recusado('token')
        for falta in ('exp','iat','nonce','sub','aud','iss'):
            with self.subTest(falta): self.provedor(adulterar=lambda c,f=falta:{k:v for k,v in c.items() if k!=f}); self.recusado('token')
        assinaturas=dict(chave=lambda c:jwt.encode(c,outra,algorithm='RS256',headers=dict(kid='k1')),
            kid=lambda c:jwt.encode(c,outra,algorithm='RS256',headers=dict(kid='k2')),
            nenhuma=lambda c:jwt.encode(c,None,algorithm='none',headers=dict(kid='k1')),
            simetrica=lambda c:jwt.encode(c,'x'*40,algorithm='HS256',headers=dict(kid='k1')),lixo=lambda c:'a.b.c')
        for nome,f in assinaturas.items():
            with self.subTest(nome): self.provedor(assinar=f); self.recusado('token')
        with closing(acesso.conectar()) as con: self.assertEqual(con.execute('SELECT COUNT(*) FROM pessoas').fetchone()[0],0)

    def test_retorno_so_no_mesmo_navegador_e_uma_vez(self):
        a,b=self.navegador(),self.navegador()
        volta=self.ida(a,'ana'); self.ida(b,'bia')
        self.recusado('expirado',b,volta)              # alguém induzido a concluir o login de outra pessoa
        a.get(volta); self.assertTrue(self.eu(a)['autenticado'])
        n=self.navegador(cookies=dict(a.cookies)); r=n.get(volta); self.assertIn('erro=expirado',r.headers['location'])
        c=self.navegador(); volta=self.ida(c,'ana')
        with patch.object(acesso,'agora',lambda:int(time.time())+601): self.recusado('expirado',c,volta)

    def test_token_do_microsoft(self):
        """Como o Entra envia: sem e-mail, com tid, oid e preferred_username, sem azp."""
        self.provedor(adulterar=lambda c:{k:v for k,v in c.items() if k!='email'}|dict(ver='2.0',tid='t1',oid='o1',preferred_username='ana@empresa.invalid'))
        n=self.navegador(); n.get(self.ida(n,'ana'))
        self.assertEqual(self.eu(n)['pessoa']['email'],'ana@empresa.invalid')

    def test_token_do_google(self):
        """Formato documentado pelo Google, produzido pelo provedor falso: nada sai desta máquina."""
        self.ambiente(OIDC_EMISSOR=acesso.GOOGLE); ids=set()
        def google(**kw):
            falso=criar(acesso.GOOGLE,CLIENTE,ORIGEM+'/v1/auth/callback',segredo='s3',
                        adulterar=lambda c:c|dict(azp=CLIENTE,email_verified=True,given_name='Ana',picture='https://x.invalid/a')|kw)
            self.idp=lambda:TestClient(falso,base_url=acesso.GOOGLE,follow_redirects=False)
            p=patch.object(acesso,'cliente_http',self.idp); p.start(); self.addCleanup(p.stop)
        for iss in (acesso.GOOGLE,'accounts.google.com'):
            google(iss=iss); s=self.eu(self.entrar('ana')); ids.add(s['pessoa']['id'])
            self.assertEqual((s['pessoa']['email'],s['vinculos'],s['ativo']),('ana@exemplo.invalid',[],None))
        self.assertEqual(len(ids),1)                                        # as duas formas são a mesma pessoa
        for falso in (False,'false'):
            google(email_verified=falso); self.assertEqual(self.eu(self.entrar('ana'))['pessoa']['email'],'')
        google(iss='https://accounts.google.com.mal.invalid'); self.recusado('token')
        google(azp='outro'); self.recusado('token')

    def test_forma_curta_do_emissor_so_no_google(self):
        self.provedor(adulterar=lambda c:c|dict(iss='accounts.google.com')); self.recusado('token')

    def test_cancelado_e_provedor_fora(self):
        n=self.navegador(); estado=parse_qs(urlsplit(self.ida(n,'ana')).query)['state'][0]
        self.recusado('cancelado',n,f'/v1/auth/callback?state={estado}&error=access_denied')
        n=self.navegador(); volta=self.ida(n,'ana'); self.recusado('token',n,volta+'&iss=https://outro.invalid')
        with patch.object(acesso,'cliente_http',lambda:httpx.Client(transport=httpx.MockTransport(lambda r:httpx.Response(500)))):
            self.assertIn('erro=provedor',self.navegador().get('/v1/auth/login').headers['location'])

    def test_prazos(self):
        n,_,_=self.com_papel('ana','gestor'); t0=time.time()
        em=lambda s:patch.object(acesso,'agora',lambda:int(t0+s))
        with em(1790): self.assertEqual(n.get('/v1/runs').status_code,200)       # leitura automática não conta como uso
        with em(1810): self.assertEqual(n.get('/v1/runs').status_code,401)
        with em(1700): self.assertEqual(n.get('/v1/runs',headers={'X-Atividade':'1'}).status_code,200)
        with em(3400): self.assertEqual(n.get('/v1/runs').status_code,200)
        for m in range(3400,28700,1700):
            with em(m): self.assertEqual(n.get('/v1/runs',headers={'X-Atividade':'1'}).status_code,200)
        with em(28900): self.assertEqual(n.get('/v1/runs',headers={'X-Atividade':'1'}).status_code,401)

    def test_quem_nunca_recebeu_vinculo_e_apagado(self):
        self.entrar('ana'); self.com_papel('bia','gestor')
        with patch.object(acesso,'agora',lambda:int(time.time())+8*86400): self.navegador().get('/v1/auth/login')
        with closing(acesso.conectar()) as con: self.assertEqual([x['nome'] for x in con.execute('SELECT nome FROM pessoas')],['Bia (fictícia)'])

class Vinculos(Piloto):
    def test_papel_e_loja_vem_do_servidor(self):
        run=self.semear(('c1',1,'abrir',{}))
        rio,_,_=self.com_papel('ana','gestor'); sul,_,_=self.com_papel('bia','gestor',loja='sul'); rev,_,_=self.com_papel('caio','revisor')
        self.assertEqual([x['run_id'] for x in rio.get('/v1/runs').json()],[run])
        self.assertEqual(sul.get('/v1/runs').json(),[])
        self.assertEqual(sul.get(f'/v1/runs/{run}/analytics').status_code,404)
        self.assertEqual(rio.get(f'/v1/runs/{run}/analytics').status_code,200)
        self.assertEqual(rio.get(f'/v1/runs/{run}').status_code,403)
        self.assertEqual(rev.get(f'/v1/runs/{run}').status_code,200)
        # Não há equipamento no piloto: ninguém cria execução ou evento de retirada.
        for n in (rio,rev): self.assertEqual(n.post('/v1/runs',json=corpo(id='x')).status_code,403)

    def test_vinculo_de_outra_pessoa_e_campo_loja(self):
        a,_,_=self.com_papel('ana','gestor'); _,_,vb=self.com_papel('bia','revisor')
        self.assertEqual(a.post('/v1/auth/vinculo',json=dict(vinculo=vb)).status_code,404)
        adm,_,_=self.com_papel('caio','administrador')
        self.assertEqual(adm.post('/v1/access',json=dict(pessoa='p',papel='gestor',loja='sul')).status_code,422)

    def test_varios_vinculos_exigem_escolha(self):
        id=self.eu(self.entrar('ana'))['pessoa']['id']; v1,v2=self.vincular(id,'rio','gestor'),self.vincular(id,'sul','revisor')
        n=self.entrar('ana'); self.assertIsNone(self.eu(n)['ativo']); self.assertEqual(n.get('/v1/runs').status_code,403)
        n.post('/v1/auth/vinculo',json=dict(vinculo=v2)).raise_for_status(); self.assertEqual(self.eu(n)['ativo'],v2)
        self.assertEqual(self.vincular(id,'rio','gestor'),v1)  # repetir não duplica

    def test_administrador(self):
        adm,id,v=self.com_papel('ana','administrador'); nova=self.entrar('bia'); bia=self.eu(nova)['pessoa']['id']
        _,fora,_=self.com_papel('davi','gestor',loja='sul')
        lista=adm.get('/v1/access').json(); self.assertEqual({p['id'] for p in lista['pessoas']},{id,bia}); self.assertNotIn(fora,json.dumps(lista))
        r=adm.post('/v1/access',json=dict(pessoa=bia,papel='aprovador',area='qualidade')); self.assertFalse(r.json()['duplicado'])
        self.assertTrue(adm.post('/v1/access',json=dict(pessoa=bia,papel='aprovador',area='qualidade')).json()['duplicado'])
        for ruim in (dict(papel='aprovador'),dict(papel='gestor',area='qualidade'),dict(papel='edge')):
            self.assertEqual(adm.post('/v1/access',json=dict(pessoa=bia,**ruim)).status_code,422)
        # Não amplia o próprio acesso, não vê visitas e não administra outra loja.
        self.assertEqual(adm.post('/v1/access',json=dict(pessoa=id,papel='revisor')).status_code,403)
        self.assertEqual(adm.post(f'/v1/access/{v}/revoke').status_code,403)
        self.assertEqual(adm.get('/v1/runs').status_code,403)
        with closing(acesso.conectar()) as con: de_sul=con.execute("SELECT id FROM vinculos WHERE loja='sul'").fetchone()['id']
        self.assertEqual(adm.post(f'/v1/access/{de_sul}/revoke').status_code,404)
        gestor,_,_=self.com_papel('caio','gestor'); self.assertEqual(gestor.get('/v1/access').status_code,403)

    def test_retirada_vale_na_chamada_seguinte(self):
        adm,_,_=self.com_papel('ana','administrador'); n,_,v=self.com_papel('bia','gestor')
        self.assertEqual(n.get('/v1/runs').status_code,200)
        self.assertFalse(adm.post(f'/v1/access/{v}/revoke').json()['duplicado'])
        self.assertEqual(n.get('/v1/runs').status_code,403)
        self.assertEqual((self.eu(n)['autenticado'],self.eu(n)['vinculos'],self.eu(n)['ativo']),(True,[],None))

    def test_retirada_encerra_acompanhamento(self):
        run=self.semear(('c1',1,'abrir',{})); n,_,v=self.com_papel('bia','revisor')
        self.assertLessEqual(runs.CONFERENCIA_S,15)
        with patch.object(runs,'CONFERENCIA_S',.5):
            conexoes=[]
            original=runs.ainda_vale
            async def conferir(u):
                conexoes.append(1)
                if len(conexoes)==2: acesso.main(['retirar',v])
                return await original(u)
            with patch.object(runs,'ainda_vale',conferir),redirect_stdout(io.StringIO()):
                r=n.get(f'/v1/runs/{run}/stream')
        eventos=list(sse(r.text.split('\n')))
        self.assertEqual([e for e,_,_ in eventos],['registro'])   # terminou sem dizer que a execução acabou
        self.assertEqual(len(conexoes),2)
        self.assertEqual(n.get(f'/v1/runs/{run}/stream').status_code,403)

    def test_historico_guarda_so_o_codigo(self):
        run=self.semear(('c1',1,'abrir',{}),('c1',2,'observar',dict(sku='arroz',camera='pegar',balanca='devolver',confianca=.99)))
        n,id,_=self.com_papel('bia','revisor')
        n.post(f'/v1/runs/{run}/events',json=dict(evento=dict(id='c1-3',session='c1',seq=3,kind='revisar',decisao='ignorar'))).raise_for_status()
        ver=lambda q:[tuple(x) for x in self.consulta(q)]
        self.assertEqual(ver('SELECT actor,pessoa FROM run_records ORDER BY cursor'),[('edge',None),('edge',None),('revisor',id)])
        self.assertNotIn(id,n.get(f'/v1/runs/{run}').text+n.get(f'/v1/runs/{run}/queue').text)
        with redirect_stdout(io.StringIO()): acesso.main(['excluir',id])
        self.assertEqual(ver('SELECT COUNT(*) FROM pessoas'),[(0,)]); self.assertEqual(ver('SELECT pessoa FROM run_records WHERE cursor=3'),[(id,)])
        self.assertEqual(n.get('/v1/runs').status_code,401)
        self.assertNotEqual(self.eu(self.entrar('bia'))['pessoa']['id'],id)

    def consulta(self,q):
        with closing(sqlite3.connect(self.d/'p.sqlite')) as con: return con.execute(q).fetchall()

class Aprovacoes(Piloto):
    def setUp(self):
        super().setUp()
        for a in acesso.AREAS: (self.docs/f'bancada-{a}.md').write_text(f'# {a}\nTexto fictício.',encoding='utf8')
        self.campanha=self.docs/'campanha.json'
        etapas.gravar_campanha(self.campanha,calibrar([Pesagem(sku=s,peso_g=g) for s,g in (('cafe',512),('arroz',1020)) for _ in range(30)],'c1',date.today()+timedelta(days=60)))
        self.quem={a:self.com_papel(p,'aprovador',a)[0] for a,p in zip(acesso.AREAS,('ana','bia','caio'))}

    def decidir(self,area,n=None,id=None,**muda):
        n=n or self.quem[area]; doc=n.get(f'/v1/approvals/documents/bancada/{area}').json()
        self.ultimo=dict(id=id or f'd{time.time_ns()}',escopo='bancada',area=area,decisao='aprovar',justificativa=FRASE,validade_dias=30,
                         documento=doc.get('documento','0'*64),regra=doc.get('regra','0'*64))|muda
        return n.post('/v1/approvals',json=self.ultimo)

    def bancada(self): return self.quem['operacao'].get('/v1/approvals').json()['escopos'][0]
    def comando(self,*a):
        with redirect_stdout(io.StringIO()) as s: aprovacoes.main(list(a))
        return s.getvalue().strip()
    def liberar(self):
        for a in acesso.AREAS: self.decidir(a).raise_for_status()
        self.assertTrue(self.bancada()['liberado'],self.bancada()['motivos'])

    def test_libera_so_com_as_tres(self):
        self.assertEqual(self.bancada()['motivos'],[f'{a}: sem decisão' for a in acesso.AREAS])
        for a in acesso.AREAS[:2]: self.decidir(a).raise_for_status()
        self.assertFalse(self.bancada()['liberado'])
        with self.assertRaisesRegex(SystemExit,'qualidade: sem decisão'): self.comando('rio','bancada')
        self.decidir('qualidade').raise_for_status()
        self.assertEqual(self.comando('rio','bancada'),'Liberado'); self.assertFalse(self.bancada()['mesma_pessoa'])
        with self.assertRaises(SystemExit): self.comando('sul','bancada')   # a aprovação é da loja
        with self.assertRaisesRegex(SystemExit,'S7C'): self.comando('rio','loja')

    def test_quem_pode_decidir(self):
        self.assertEqual(self.decidir('qualidade',self.quem['operacao']).status_code,403)
        for papel,p in (('administrador','davi'),('gestor','edu')):
            n,_,_=self.com_papel(p,papel); self.assertEqual(n.get('/v1/approvals').status_code,200)
            self.assertEqual(self.decidir('operacao',n).status_code,403)
        rep,_,_=self.com_papel('davi','repositor'); self.assertEqual(rep.get('/v1/approvals').status_code,403)

    def test_mudanca_prazo_e_recusa_bloqueiam(self):
        self.liberar(); doc=self.docs/'bancada-privacidade.md'; texto=doc.read_bytes()
        estado=lambda a:self.bancada()['areas'][a]['situacao']
        doc.write_bytes(texto+b' '); self.assertEqual(estado('privacidade'),'documento alterado'); self.assertFalse(self.bancada()['liberado'])
        doc.unlink(); self.assertEqual(estado('privacidade'),'documento ausente')
        doc.write_bytes(texto); self.assertTrue(self.bancada()['liberado'])
        with patch.object(aprovacoes,'resumo_regra',lambda:'f'*64): self.assertEqual({estado(a) for a in acesso.AREAS},{'regra alterada'})
        with closing(aprovacoes.conectar()) as con,patch.object(acesso,'agora',lambda:int(time.time())+30*86400+5):
            self.assertEqual(aprovacoes.situacao(con,'rio','bancada')['areas']['operacao']['situacao'],'vencida')
        self.decidir('operacao',decisao='recusar').raise_for_status(); self.assertEqual(estado('operacao'),'recusada')
        self.assertEqual(len(self.quem['operacao'].get('/v1/approvals').json()['historico']),4)  # a anterior continua registrada

    def test_campanha_bloqueia(self):
        self.liberar(); original=self.campanha.read_text(encoding='utf8'); estados=lambda:{x['situacao'] for x in self.bancada()['areas'].values()}
        # Mudar um peso exige nova decisão das três áreas.
        self.campanha.write_text(original.replace('512','513'),encoding='utf8'); self.assertEqual(estados(),{'regra alterada'})
        self.campanha.unlink(); self.assertIn('campanha ausente',self.bancada()['motivos'])
        self.campanha.write_text('{}',encoding='utf8'); self.assertIn('campanha inválida',self.bancada()['motivos'])
        etapas.gravar_campanha(self.campanha,NOMINAL); self.assertIn('campanha simulada',self.bancada()['motivos'])
        self.campanha.write_text(original,encoding='utf8'); self.assertTrue(self.bancada()['liberado'])
        with closing(aprovacoes.conectar()) as con,patch.object(acesso,'agora',lambda:int(time.time())+62*86400):
            self.assertIn('campanha vencida',aprovacoes.situacao(con,'rio','bancada')['motivos'])
        self.assertEqual(self.quem['operacao'].get('/v1/approvals/documents/bancada/operacao').json()['campanha'],original)

    def test_rascunho_nao_e_aprovado(self):
        self.liberar(); (self.docs/'bancada-operacao.md').write_text('Responsável: [PREENCHER: nome]',encoding='utf8')
        self.assertIn('operacao: documento incompleto',self.bancada()['motivos'])
        self.assertEqual(self.decidir('operacao').status_code,409)
        self.decidir('operacao',decisao='recusar').raise_for_status()

    def test_equipamento_real(self):
        """Aceite de S7B: sem aprovação, nenhum equipamento real. Com ela, ainda falta o programa do equipamento."""
        from simulator.bancada.__main__ import main
        fora=self.d/'ensaio'; rodar=lambda p=fora:main(['capturar',str(p),'--equipamento','real'])
        with self.assertRaisesRegex(SystemExit,'Bancada bloqueada.*operacao: sem decisão'): rodar()
        self.liberar()
        with self.assertRaisesRegex(SystemExit,'nenhum equipamento real foi escolhido'): rodar()
        with self.assertRaisesRegex(SystemExit,'fora da pasta do projeto'): rodar(acesso.RAIZ/'simulator'/'saida'/'x')
        self.ambiente(RETAIL_PROVEDOR_TESTE='1')
        with self.assertRaisesRegex(SystemExit,'provedor de teste'): rodar()
        self.ambiente(RETAIL_MODO='laboratorio')
        with self.assertRaisesRegex(SystemExit,'só no modo piloto'): rodar()
        self.assertFalse(fora.exists())

    def test_decisao_exige_versao_atual(self):
        self.assertEqual(self.decidir('operacao',documento='0'*64).status_code,409)
        self.assertEqual(self.decidir('operacao',regra='0'*64).status_code,409)
        self.assertEqual(self.decidir('operacao',escopo='loja').status_code,409)
        for ruim in (dict(validade_dias=91),dict(validade_dias=0),dict(justificativa='ok'),dict(justificativa=' '*20),dict(pessoa='p-1')):
            self.assertEqual(self.decidir('operacao',**ruim).status_code,422,ruim)

    def test_reenvio_e_registro_fixo(self):
        self.assertFalse(self.decidir('operacao',id='x1').json()['duplicado']); corpo=self.ultimo
        self.assertTrue(self.quem['operacao'].post('/v1/approvals',json=corpo).json()['duplicado'])
        self.assertEqual(self.quem['operacao'].post('/v1/approvals',json=corpo|dict(decisao='recusar')).status_code,409)
        with closing(aprovacoes.conectar()) as con:
            for q in ("UPDATE aprovacoes SET decisao='recusar'",'DELETE FROM aprovacoes'):
                with self.assertRaisesRegex(sqlite3.IntegrityError,'não pode ser alterada'): con.execute(q)

    def test_mesma_pessoa_aparece(self):
        id=self.eu(self.quem['operacao'])['pessoa']['id']; v=self.vincular(id,'rio','aprovador','qualidade')
        self.decidir('operacao').raise_for_status(); n=self.quem['operacao']; n.post('/v1/auth/vinculo',json=dict(vinculo=v)).raise_for_status()
        self.decidir('qualidade',n).raise_for_status(); self.assertTrue(self.bancada()['mesma_pessoa'])

    def test_provedor_de_teste_nunca_libera(self):
        self.ambiente(RETAIL_PROVEDOR_TESTE='1')
        for a in acesso.AREAS: self.decidir(a).raise_for_status()
        self.assertFalse(self.bancada()['liberado']); self.assertEqual(self.bancada()['areas']['operacao']['situacao'],'provedor de teste')
        self.ambiente(RETAIL_PROVEDOR_TESTE='0'); self.assertFalse(self.bancada()['liberado'])

    def test_regra_nao_muda_com_fim_de_linha(self):
        base=aprovacoes.resumo_regra(); raiz=self.d/'copia'
        for crlf in (False,True):
            for nome in aprovacoes.REGRA:
                p=raiz/nome; p.parent.mkdir(parents=True,exist_ok=True); b=(acesso.RAIZ/nome).read_bytes().replace(b'\r\n',b'\n')
                p.write_bytes(b.replace(b'\n',b'\r\n') if crlf else b)
            with patch.object(aprovacoes,'RAIZ',raiz): self.assertEqual(aprovacoes.resumo_regra(),base)
        (raiz/'shadow.py').write_bytes(b'#')
        with patch.object(aprovacoes,'RAIZ',raiz): self.assertNotEqual(aprovacoes.resumo_regra(),base)

if __name__=='__main__':
    unittest.main()
