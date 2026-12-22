"""PostgreSQL: isolamento por loja, permissões, travas e recuperação. Contrato em docs/twin/15-contrato-postgresql.md.

Sem RETAIL_TESTE_PG, só rodam os testes que não precisam de servidor. Preparação em docs/operations.md."""
import io,os,secrets,subprocess,sys,threading,time,unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing,redirect_stdout
from unittest.mock import patch
import acesso,banco,test_acesso
from app import app
from banco_teste import PG,SENHAS,admin,ambiente,apagar,bruto,como_dono,dados,endereco,foto,novo,usar,vazio
from demo import client,headers,send
from fastapi.testclient import TestClient
from test_ops import RESUMO_030
from test_runs import Base,corpo
from test_simulator import rodar

servidor=unittest.skipUnless(PG,'precisa de RETAIL_TESTE_PG')
COM_LOJA=dict(events='store',catalogs='store',runs='store',run_records='store',assistant_log='store',aprovacoes='loja',vinculos='loja')

def semear():
    """Uma linha de cada loja em cada tabela com loja, e pessoas em situações diferentes. Grava por fora do isolamento."""
    with bruto() as con:
        for l in acesso.LOJAS:
            for q,v in ((f"INSERT INTO events VALUES(%s,'e','s',1,'{{}}','edge')",(l,)),("INSERT INTO catalogs VALUES(%s,'s','{}')",(l,)),
                    ("INSERT INTO runs VALUES(%s,'r','c','{}','{}','{}')",(l,)),
                    ("INSERT INTO run_records VALUES(%s,'r',1,'e','{}','null','{}','edge')",(l,)),
                    ("INSERT INTO assistant_log(store,perfil,situacao,leituras,regra,duracao_ms,gasto_centavos) VALUES(%s,'gestor','x','[]','x',1,0)",(l,)),
                    ("""INSERT INTO aprovacoes(loja,id,escopo,area,decisao,pessoa,em,vence,documento,regra,justificativa,corpo,teste)
                        VALUES(%s,'d','bancada','operacao','aprovar',%s,1,1,'x','x','x','x',false)""",(l,'p-'+l)),
                    ("INSERT INTO pessoas VALUES(%s,'x',%s,%s,'',1)",('p-'+l,l,l)),
                    ("INSERT INTO vinculos VALUES(%s,%s,%s,'gestor',NULL,1,'x')",('v-'+l,'p-'+l,l))): con.execute(q,v)
        con.execute("INSERT INTO pessoas VALUES('p-livre','x','livre','livre','',1)")

class Endereco(unittest.TestCase):
    """Sem servidor."""
    def test_recusa(self):
        bom='host=127.0.0.1 dbname=retail user=retail_api'
        ruins={bom+' password=abc':'não leva senha','postgresql://retail_api:abc@127.0.0.1/retail':'não leva senha',bom+' service=x':'não leva senha',
               'host=banco.exemplo.invalid dbname=r user=u':'esta máquina',bom+' hostaddr=10.0.0.5':'esta máquina','host=127.0.0.1,10.0.0.5 dbname=r user=u':'esta máquina',
               'host=/tmp dbname=r user=u':'esta máquina','dbname=r user=u':'precisa de host','host=127.0.0.1 user=u':'precisa de host','???':'não é um endereço'}
        ambiente(self); os.environ.pop('RETAIL_DB',None)
        for d,motivo in ruins.items():
            with self.subTest(d),patch.dict(os.environ,RETAIL_PG=d),self.assertRaisesRegex(banco.ConfiguracaoInvalida,motivo) as e: banco.endereco()
            self.assertNotIn('abc',str(e.exception))
        with patch.dict(os.environ,RETAIL_PG=bom):
            self.assertEqual(banco.endereco()['dbname'],'retail')
            with patch.dict(os.environ,RETAIL_DB='x.sqlite'),self.assertRaisesRegex(banco.ConfiguracaoInvalida,'só um banco'): banco.endereco()

    def test_sqlite_nao_carrega_o_postgresql(self):
        """Laboratório sem PostgreSQL: nem o driver é importado."""
        ambiente(self); os.environ.pop('RETAIL_PG',None)
        r=subprocess.run([sys.executable,'-c',"import os,sys,tempfile;os.environ['RETAIL_DB']=tempfile.mkdtemp()+'/x.db';from demo import scenario;scenario();sys.exit('psycopg' in sys.modules)"],capture_output=True)
        self.assertEqual(r.returncode,0,r.stderr[-500:])

@servidor
class Isolamento(unittest.TestCase):
    def setUp(self):
        self.nome=novo(self); usar(self,self.nome); semear()

    def con(self,loja=None,pessoa=None): return closing(banco.abrir(None,loja,pessoa))

    def test_consulta_sem_filtro_so_ve_a_loja(self):
        with bruto() as b: self.assertEqual({t for t in COM_LOJA if b.execute(f'SELECT count(*) FROM {t}').fetchone()[0]!=2},set())
        for loja in acesso.LOJAS:
            with self.con(loja) as con:
                for t,c in COM_LOJA.items(): self.assertEqual([x[c] for x in con.execute(f'SELECT * FROM {t}').fetchall()],[loja],t)
                self.assertEqual({x['id'] for x in con.execute('SELECT id FROM pessoas')},{'p-'+loja,'p-livre'})

    def test_sem_loja_nada_aparece(self):
        for loja in (None,'','outra'):
            with self.con(loja) as con:
                for t in COM_LOJA: self.assertEqual(con.execute(f'SELECT * FROM {t}').fetchall(),[],t)
                self.assertEqual([x['id'] for x in con.execute('SELECT id FROM pessoas')],['p-livre'])
        # Fora de transação da camada, a conta também não vê nada.
        with closing(banco.ligar(dados(self.nome,banco.API))) as con:
            for t in COM_LOJA: self.assertEqual(con.execute(f'SELECT * FROM {t}').fetchall(),[],t)

    def test_pessoa_ve_os_proprios_vinculos(self):
        with self.con(None,'p-sul') as con:
            self.assertEqual([x['loja'] for x in con.execute('SELECT * FROM vinculos')],['sul'])
            self.assertEqual({x['id'] for x in con.execute('SELECT * FROM pessoas')},{'p-sul','p-livre'})

    def test_gravar_em_outra_loja(self):
        import psycopg
        for q in ("INSERT INTO events VALUES('sul','n','n',1,'{}','edge')","INSERT INTO catalogs VALUES('sul','n','{}')",
                  "INSERT INTO runs VALUES('sul','n','n','{}','{}','{}')","INSERT INTO run_records VALUES('sul','r',2,'n','{}','null','{}','edge')",
                  "INSERT INTO vinculos VALUES('n','p-livre','sul','gestor',NULL,1,'x')","INSERT INTO pessoas VALUES('p-n','x','n','n','',1)",
                  "INSERT INTO assistant_log(store,perfil,situacao,leituras,regra,duracao_ms,gasto_centavos) VALUES('sul','g','x','[]','x',1,0)",
                  "INSERT INTO aprovacoes(loja,id,escopo,area,decisao,pessoa,em,vence,documento,regra,justificativa,corpo,teste) VALUES('sul','n','b','o','a','p',1,1,'x','x','x','x',false)"):
            with self.subTest(q[:30]),self.con('rio') as con,self.assertRaisesRegex(psycopg.errors.InsufficientPrivilege,'row-level security'): con.execute(q)
        with self.con('rio') as con,con:
            self.assertEqual(con.execute("UPDATE runs SET situacao='encerrada'").rowcount,1)
            self.assertEqual(con.execute("UPDATE vinculos SET retirado=1 WHERE loja='sul'").rowcount,0)
        with bruto() as b: self.assertEqual(dict(b.execute('SELECT store,situacao FROM runs').fetchall()),dict(rio='encerrada',sul='aberta'))

    def test_mesma_conexao_nao_leva_a_loja(self):
        with patch.object(banco,'CONEXOES',1):
            banco.fechar(); pids=set()
            def ver(loja):
                with self.con(loja) as con:
                    pids.add(con.execute('SELECT pg_backend_pid()').fetchone()[0])
                    return {x['store'] for x in con.execute('SELECT * FROM events')}
            self.assertEqual((ver('rio'),ver('sul'),ver(None)),({'rio'},{'sul'},set()))
            with self.assertRaises(ZeroDivisionError),self.con('rio') as con,con: con.execute('SELECT * FROM events'); 1/0
            self.assertEqual(ver(None),set())
            with self.assertRaises(Exception),self.con('rio') as con: con.execute('SELECT 1/0')
            self.assertEqual((ver(None),ver('sul'),len(pids)),(set(),{'sul'},1))

    def test_historico_so_inclui_e_le(self):
        import psycopg
        colunas=dict(events='payload',catalogs='prices',run_records='payload',assistant_log='situacao',aprovacoes='decisao')
        self.assertEqual(set(colunas),set(banco.HISTORICO))
        for t,c in colunas.items():
            for q in (f"UPDATE {t} SET {c}='x'",f'DELETE FROM {t}',f'TRUNCATE {t}',f'ALTER TABLE {t} DISABLE ROW LEVEL SECURITY',f'DROP TABLE {t}'):
                with self.subTest(q),self.con('rio') as con,self.assertRaises(psycopg.errors.InsufficientPrivilege): con.execute(q)
        for q in ('DELETE FROM runs','UPDATE runs SET corpo=corpo','DELETE FROM pessoas','DELETE FROM vinculos',"UPDATE vinculos SET loja='sul'",
                  f'SET ROLE {banco.INTERNO}',f'SET ROLE {banco.DONO}','CREATE TABLE x(y int)','CREATE TEMP TABLE x(y int)',"UPDATE instalacao SET modo='piloto'"):
            with self.subTest(q),self.con('rio') as con,self.assertRaises(psycopg.errors.InsufficientPrivilege): con.execute(q)

    def test_dono_nao_ve_as_visitas(self):
        with closing(banco.ligar(dados(self.nome,banco.DONO))) as con:
            for t in ('events','runs','run_records','aprovacoes','assistant_log'): self.assertEqual(con.execute(f'SELECT * FROM {t}').fetchall(),[])
            self.assertEqual(con.execute('SELECT count(*) FROM vinculos').fetchone()[0],2)

@servidor
class Inicio(unittest.TestCase):
    """A API não abre banco inseguro, desatualizado ou do outro modo."""
    def setUp(self): self.nome=novo(self); usar(self,self.nome)

    def recusa(self,motivo):
        banco.fechar()
        with self.assertRaisesRegex(banco.ConfiguracaoInvalida,motivo):
            with TestClient(app): pass
        banco.fechar()

    def test_contas(self):
        with TestClient(app): pass
        with patch.dict(os.environ,RETAIL_PG=endereco(self.nome,banco.DONO),PGPASSWORD=SENHAS[banco.DONO]): self.recusa('Use a conta retail_api')
        with patch.dict(os.environ,RETAIL_PG=os.environ['RETAIL_TESTE_PG'].replace('dbname=postgres','dbname='+self.nome),PGPASSWORD=os.environ['RETAIL_TESTE_PG_SENHA']): self.recusa('Use a conta retail_api')
        for dar,tirar,motivo in (('ALTER ROLE retail_api BYPASSRLS','ALTER ROLE retail_api NOBYPASSRLS','ignora o isolamento'),
                ('ALTER ROLE retail_api SUPERUSER','ALTER ROLE retail_api NOSUPERUSER','ignora o isolamento'),
                ('GRANT retail_dono TO retail_api','REVOKE retail_dono FROM retail_api','assumir outra conta'),
                ('ALTER TABLE catalogs OWNER TO retail_api','ALTER TABLE catalogs OWNER TO retail_dono','dona de tabelas'),
                ('GRANT DELETE ON events TO retail_api','REVOKE DELETE ON events FROM retail_api','alterar o histórico em events'),
                ('GRANT UPDATE(payload) ON run_records TO retail_api','REVOKE UPDATE(payload) ON run_records FROM retail_api','histórico em run_records')):
            with self.subTest(dar),bruto() as con:
                con.execute(dar)
                try: self.recusa(motivo)
                finally: con.execute(tirar)
        with TestClient(app): pass

    def test_tabela_nova_sem_isolamento(self):
        for cria,some in (('CREATE TABLE precos_novos(store text)','DROP TABLE precos_novos'),('CREATE VIEW tudo AS SELECT * FROM events','DROP VIEW tudo'),
                          ('ALTER TABLE runs NO FORCE ROW LEVEL SECURITY','ALTER TABLE runs FORCE ROW LEVEL SECURITY')):
            with self.subTest(cria),bruto() as con: con.execute(cria); self.recusa('sem isolamento'); con.execute(some)

    def test_versao_e_modo(self):
        with bruto() as con:
            con.execute("UPDATE migracoes SET resumo='x'||resumo"); self.recusa('outra versão'); con.execute('UPDATE migracoes SET resumo=substr(resumo,2)')
            con.execute("INSERT INTO migracoes VALUES(999,'x')"); self.recusa('outra versão')
            with self.assertRaisesRegex(banco.ConfiguracaoInvalida,'mais nova'): banco.migrar(dados(self.nome,banco.DONO),'laboratorio')
            con.execute('DELETE FROM migracoes WHERE versao=999')
            con.execute("UPDATE instalacao SET modo='piloto'"); self.recusa('modo laboratorio')

    def test_migrar(self):
        nome='rt_'+secrets.token_hex(5); self.addCleanup(apagar,nome); vazio(nome)
        with patch.dict(os.environ,RETAIL_PG=endereco(nome)): self.recusa('sem tabelas')
        d=dados(nome,banco.DONO); todas=[x for _,x,_ in banco.migracoes()]
        ruim=[*banco.migracoes(),(998,'998_ruim.sql',b'CREATE TABLE a(b int); SELECT 1/0')]
        with patch.object(banco,'migracoes',lambda:ruim),self.assertRaises(Exception): banco.migrar(d,'piloto')
        with admin(nome) as con: self.assertEqual(con.execute("SELECT count(*) FROM pg_tables WHERE schemaname='public'").fetchone()[0],0)   # tudo ou nada
        self.assertEqual(banco.migrar(d,'piloto'),todas); self.assertEqual(banco.migrar(d,'piloto'),[])
        with self.assertRaisesRegex(banco.ConfiguracaoInvalida,'modo laboratorio'): banco.migrar(d,'laboratorio')
        with self.assertRaisesRegex(banco.ConfiguracaoInvalida,'conta retail_dono'): banco.migrar(dados(nome,banco.API),'piloto')
        mudou=[(n,x,b+b' ') for n,x,b in banco.migracoes()]
        with patch.object(banco,'migracoes',lambda:mudou),self.assertRaisesRegex(banco.ConfiguracaoInvalida,'mudou depois de aplicado'): banco.migrar(d,'piloto')

    def test_comandos(self):
        def rodar(*a):
            with redirect_stdout(io.StringIO()) as s: banco.main(list(a))
            return s.getvalue().strip()
        self.assertEqual(rodar('conferir'),'Pronto')
        with como_dono(): self.assertIn('já estava em dia',rodar('migrar'))
        with patch.dict(os.environ,PGPASSWORD='senha-errada'),self.assertRaises(SystemExit) as e: rodar('conferir')
        self.assertIn('Sem acesso',str(e.exception)); self.assertNotIn('senha-errada',str(e.exception))
        for respostas,motivo in ((['curta','curta'],'12 caracteres'),(['a'*12,'b'*12],'ser iguais'),(['a'*12]*4,'senhas diferentes'),(['a'*12]*2+['b'*12]*2,'conta administradora')):
            r=iter(respostas)
            with patch('getpass.getpass',lambda _:next(r)),self.assertRaisesRegex(SystemExit,motivo): rodar('preparar')
        # Caminho completo, da conta administradora à API.
        nome='rt_'+secrets.token_hex(5); self.addCleanup(apagar,nome); d,a=SENHAS[banco.DONO],SENHAS[banco.API]; r=iter([d,d,a,a])
        with patch('getpass.getpass',lambda _:next(r)),patch.dict(os.environ,RETAIL_PG=endereco(nome,'postgres'),PGPASSWORD=os.environ['RETAIL_TESTE_PG_SENHA']): self.assertIn('prontos',rodar('preparar'))
        with patch.dict(os.environ,RETAIL_PG=endereco(nome)):
            with como_dono(): self.assertIn('001_inicial.sql',rodar('migrar'))
            self.assertEqual(rodar('conferir'),'Pronto'); self.assertEqual(client.get('/v1/runs',headers=headers('rio-gestor')).json(),[])

@servidor
class Concorrencia(Base):
    def test_mesmo_resumo_nos_dois_bancos(self):
        s,_,_=rodar('ouro',decisoes=['ignorar']*50,estoque_inicial=dict(arroz=2),prob_divergencia=.2)
        self.assertEqual(s['resumo'],RESUMO_030)

    def test_ultima_unidade(self):
        run=client.post('/v1/runs',headers=headers('rio-edge'),json=corpo(estoque_inicial=dict(arroz=1))|dict(pausa='visita')).json()['run_id']; cs=[f'c{i}' for i in range(20)]; self.abrir(run,*cs)
        for c in cs: self.t[(run,c,2)]=99000
        with ThreadPoolExecutor(20) as pool: rs=list(pool.map(lambda c:self.obs(run,c,2),cs))
        self.assertEqual({r.status_code for r in rs},{200})
        self.assertEqual(sorted(r.json()['cursor'] for r in rs),list(range(21,41)))
        self.assertEqual(sum(r.json()['estado']['cart'].get('arroz',0) for r in rs),1)
        self.assertEqual(sum(r.json()['estado']['pending'] is not None for r in rs),19)

    def test_reenvio_simultaneo(self):
        run=self.criar(); self.abrir(run,'c1'); self.t[(run,'c1',2)]=99000
        with ThreadPoolExecutor(20) as pool:
            rs=list(pool.map(lambda _:self.obs(run,'c1',2),range(20)))
            novas=list(pool.map(lambda _:client.post('/v1/runs',headers=headers('rio-edge'),json=corpo('igual')),range(20)))
        for x in (rs,novas): self.assertEqual(([r.status_code for r in x],sum(not r.json()['duplicado'] for r in x)),([200]*20,1))

    def test_mesmo_identificador_em_visitas_diferentes(self):
        with ThreadPoolExecutor(20) as pool:
            rs=list(pool.map(lambda i:client.post('/v1/events',headers=headers('rio-edge'),json=dict(id='mesmo',session=f's{i}',seq=1,kind='abrir')).status_code,range(20)))
        self.assertEqual((rs.count(200),rs.count(409)),(1,19))

    def test_uma_loja_nao_espera_a_outra(self):
        run=self.criar(); solta,presa=threading.Event(),threading.Event()
        def segurar():
            with closing(banco.abrir(None,'rio')) as con,con: con.gravar(('rio','execucao',run)); presa.set(); solta.wait(20)
        with ThreadPoolExecutor(2) as pool:
            f=pool.submit(segurar); presa.wait(10); lento=pool.submit(self.enviar,run,'c1',1,'abrir')
            t=time.monotonic(); self.assertEqual(send(1,'abrir','sul-edge').status_code,200); self.criar(id='outra'); self.assertLess(time.monotonic()-t,3)
            self.assertFalse(lento.done()); solta.set(); f.result(); self.assertEqual(lento.result().status_code,200)

    def test_leitura_em_fotografia_unica(self):
        run=self.criar()
        with closing(banco.abrir(None,'rio')) as con:
            con.fotografar(); antes=con.execute('SELECT count(*) FROM run_records').fetchone()[0]
            self.abrir(run,'c1'); self.assertEqual(con.execute('SELECT count(*) FROM run_records').fetchone()[0],antes)

@servidor
class Queda(Base):
    def cair(self):
        """Derruba as conexões e recusa novas, como um servidor parado."""
        nome=os.environ['RETAIL_PG'].split('dbname=')[1].split()[0]
        with admin() as con:
            con.execute(f'ALTER DATABASE {nome} ALLOW_CONNECTIONS false')
            con.execute('SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=%s',(nome,))
        return nome

    def test_queda_durante_gravacoes(self):
        run=self.criar(clientes=2); ok,erros,parar=[],[],threading.Event()
        def gravar(c):
            i=0
            while not parar.is_set() and i<400:
                r=self.enviar(run,f'{c}-{i}',1,'abrir')
                (ok if r.status_code==200 else erros).append((f'{c}-{i}',r)); i+=1
                if r.status_code!=200: return
        with patch.object(banco,'ESPERA_S',1),ThreadPoolExecutor(4) as pool:
            banco.fechar(); fs=[pool.submit(gravar,f'x{k}') for k in range(4)]
            while len(ok)<15: time.sleep(.05)
            nome=self.cair(); [f.result(60) for f in fs]; parar.set()
            self.assertEqual({r.status_code for _,r in erros},{503}); self.assertEqual(len(erros),4)
            for _,r in erros: self.assertEqual((r.json(),r.headers['retry-after']),(dict(detail='Banco indisponível. Tente de novo com o mesmo identificador'),'2'))
            with admin() as con: con.execute(f'ALTER DATABASE {nome} ALLOW_CONNECTIONS true')
            time.sleep(1.5)
            existentes=set(self.ler(run).json()['sessoes']); self.assertLessEqual({s for s,_ in ok},existentes)
            for s,_ in erros: self.enviar(run,s,1,'abrir').raise_for_status()
            fim=self.ler(run).json(); self.assertEqual((fim['cursor'],len(fim['sessoes'])),(len(ok)+4,len(ok)+4))
            with patch.dict(os.environ,RETAIL_ATALHO='0'): self.assertEqual(self.ler(run).json(),fim)   # D58: atalho igual ao banco

    def test_banco_desligado_ao_iniciar(self):
        with patch.dict(os.environ,RETAIL_PG='host=127.0.0.1 port=1 dbname=x user=retail_api'),patch.object(banco,'ESPERA_S',1):
            with self.assertRaises(banco.Indisponivel),TestClient(app): pass
            self.assertEqual(client.get('/v1/runs',headers=headers('rio-gestor')).status_code,503)

@unittest.skipUnless(PG and os.getenv('RETAIL_TESTE_PG_PROGRAMAS'),'precisa de RETAIL_TESTE_PG_PROGRAMAS, como "docker exec -i retail-pg-teste"')
class Copia(test_acesso.Aprovacoes):
    def programa(self,*a,entrada=None):
        return subprocess.run([*os.environ['RETAIL_TESTE_PG_PROGRAMAS'].split(),*a],input=entrada,capture_output=True)

    def test_copia_e_restauracao(self):
        run=self.semear(('c1',1,'abrir',{}),('c2',1,'abrir',{}),('c1',2,'observar',dict(sku='arroz',camera='pegar',balanca='devolver',confianca=.99)))
        self.liberar(); rev,_,_=self.com_papel('davi','revisor')
        ler=lambda:(rev.get(f'/v1/runs/{run}').json(),rev.get(f'/v1/runs/{run}/queue').json()['pendencias'],self.quem['operacao'].get('/v1/approvals').json())
        origem=os.environ['RETAIL_PG'].split('dbname=')[1].split()[0]; antes,tudo=ler(),foto()
        self.assertGreater(min(len(tudo[x]) for x in ('runs','run_records','aprovacoes','pessoas','vinculos','sessoes')),0)
        # A conta dona não consegue fazer cópia incompleta sem perceber.
        r=self.programa('pg_dump','-U',banco.DONO,origem); self.assertNotEqual(r.returncode,0); self.assertIn(b'row-level security',r.stderr)
        copia=self.programa('pg_dump','-U','postgres',origem); self.assertEqual(copia.returncode,0,copia.stderr)
        destino='rt_'+secrets.token_hex(5); self.addCleanup(apagar,destino); vazio(destino)
        r=self.programa('psql','-U','postgres','-q','-v','ON_ERROR_STOP=1','--single-transaction','-d',destino,entrada=copia.stdout); self.assertEqual(r.returncode,0,r.stderr)
        banco.fechar(); usar(self,destino); self.assertEqual(foto(),tudo)
        depois=ler(); self.assertEqual(depois[0]['resumo'],antes[0]['resumo']); self.assertEqual(depois,antes); self.assertTrue(self.bancada()['liberado'])
        # O isolamento e a trava das aprovações vêm junto, e a execução continua de onde parou.
        with closing(banco.abrir(None,'sul')) as con: self.assertEqual(con.execute('SELECT * FROM run_records').fetchall(),[])
        self.assertEqual(rev.post(f'/v1/runs/{run}/events',json=dict(evento=dict(id='c1-3',session='c1',seq=3,kind='revisar',decisao='ignorar'))).json()['cursor'],4)

# Herda só a preparação: os demais testes já rodam em test_acesso.
for _t in [x for x in dir(test_acesso.Aprovacoes) if x.startswith('test_')]: setattr(Copia,_t,None)

@servidor
class NoPiloto(test_acesso.Piloto):
    def test_nulo_no_texto(self):
        """O PostgreSQL recusa o caractere nulo: a justificativa responde 422 e o nome é limpo."""
        self.provedor(adulterar=lambda c:c|dict(name='A\0na',email='a\0@x.invalid'))
        p=self.eu(self.entrar('ana'))['pessoa']; self.assertEqual((p['nome'],p['email']),('Ana','a@x.invalid'))

    def test_pessoa_de_outra_loja(self):
        """Quem administra o rio não vê quem só trabalha no sul, nem quem saiu do rio e hoje está no sul."""
        adm,_,_=self.com_papel('ana','administrador'); _,bia,v=self.com_papel('bia','gestor'); self.vincular(bia,'sul','gestor')
        ids=lambda:{p['id'] for p in adm.get('/v1/access').json()['pessoas']}
        self.assertIn(bia,ids()); self.assertEqual(adm.post(f'/v1/access/{v}/revoke').status_code,200); self.assertNotIn(bia,ids())
        # Com o código em mãos, o vínculo continua possível, como no SQLite.
        self.assertEqual(adm.post('/v1/access',json=dict(pessoa=bia,papel='gestor')).status_code,200)
        self.assertEqual(adm.post('/v1/access',json=dict(pessoa='p-nao-existe',papel='gestor')).status_code,404)
        self.assertEqual({x['loja'] for x in self.eu(self.entrar('bia'))['vinculos']},{'rio','sul'})

if __name__=='__main__':
    unittest.main()
