import json,os,socket,tempfile,threading,time,unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import httpx,uvicorn
from demo import app,client,headers,insights,send

def corpo(id='e1',**parametros):
    return dict(id=id,semente=42,modo='simulado',motor_versao='1.0.0',
                parametros=dict(clientes=2,intervalo_chegada_ms=4000,itens_por_cliente=1,
                                prob_devolucao=0,prob_divergencia=0)|parametros)

def sse(linhas):
    """Mensagens (evento, id, dados) de um stream; ignora comentários de atividade."""
    m={}
    for linha in linhas:
        if linha.startswith(':'):
            continue
        if linha:
            k,_,v=linha.partition(': ')
            m[k]=v
        elif m:
            yield m['event'],m.get('id'),json.loads(m['data'])
            m={}

class Base(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        env=patch.dict(os.environ,RETAIL_DB=d.name+'/runs.db')
        env.start()
        self.addCleanup(env.stop)
        self.t={}

    def criar(self,papel='rio-edge',**kw):
        r=client.post('/v1/runs',headers=headers(papel),json=corpo(**kw))
        r.raise_for_status()
        return r.json()['run_id']

    def enviar(self,run,sessao,seq,kind,papel='rio-edge',quadro=True,**campos):
        t=self.t.setdefault((run,sessao,seq),1000*(len(self.t)+1))
        c=dict(evento=dict(id=f'{sessao}-{seq}',session=sessao,seq=seq,kind=kind,**campos))
        if quadro and kind!='revisar':
            c['quadro']=dict(zona=None,caminho=[[t,1,8]])
        return client.post(f'/v1/runs/{run}/events',headers=headers(papel),json=c)

    def obs(self,run,sessao,seq,acao='pegar',sku='arroz',**kw):
        return self.enviar(run,sessao,seq,'observar',**(dict(sku=sku,camera=acao,balanca=acao,confianca=.99)|kw))

    def abrir(self,run,*sessoes):
        for s in sessoes:
            self.enviar(run,s,1,'abrir').raise_for_status()

    def revisar(self,run,sessao,seq,decisao):
        return self.enviar(run,sessao,seq,'revisar','rio-revisor',decisao=decisao)

    def servidor(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',0)); porta=s.getsockname()[1]
        srv=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=porta,log_level='error'))
        th=threading.Thread(target=srv.run)
        th.start()
        self.addCleanup(th.join)
        self.addCleanup(setattr,srv,'should_exit',True)
        prazo=time.time()+60
        while not srv.started and time.time()<prazo: time.sleep(.05)
        return f'http://127.0.0.1:{porta}'

    def ler(self,run,papel='rio-revisor'):
        return client.get(f'/v1/runs/{run}',headers=headers(papel))

class Estoque(Base):
    def test_ultima_unidade(self):
        run=self.criar(estoque_inicial=dict(arroz=1))
        self.abrir(run,'c1','c2')
        a=self.obs(run,'c1',2).json()
        self.assertEqual((a['estado']['cart'],a['estoque']['arroz']),({'arroz':1},dict(saldo=0,contagem='confirmada')))
        b=self.obs(run,'c2',2)
        self.assertEqual(b.status_code,200)
        b=b.json()
        self.assertEqual(b['estado']['pending']['motivo'],'sem_saldo')
        self.assertEqual((b['estado']['cart'],b['estado']['total_centavos']),({},0))
        self.assertEqual(b['estoque']['arroz'],dict(saldo=0,contagem='incerta'))
        self.assertEqual(self.revisar(run,'c2',3,'pegar').status_code,409)
        self.assertIsNotNone(self.ler(run).json()['sessoes']['c2']['pending'])
        fim=self.revisar(run,'c2',3,'ignorar').json()
        self.assertIsNone(fim['estado']['pending'])
        self.assertEqual(fim['estoque']['arroz'],dict(saldo=0,contagem='incerta'))

    def test_escritas_paralelas(self):
        run=self.criar(clientes=6,estoque_inicial=dict(arroz=1))
        nomes=[f'c{i}' for i in range(6)]
        self.abrir(run,*nomes)
        for s in nomes: self.t[run,s,2]=9000
        with ThreadPoolExecutor(6) as pool:
            r=list(pool.map(lambda s:self.obs(run,s,2),nomes))
        # D4: depois da primeira pendência as demais escritas são recusadas, sem gravar.
        ok=[x.json() for x in r if x.status_code==200]
        self.assertEqual(sum(x['estado']['cart'].get('arroz',0) for x in ok),1)
        self.assertEqual(sum(bool(x['estado']['pending']) for x in ok),1)
        self.assertEqual({x.status_code for x in r}-{200},{409})
        s=self.ler(run).json()
        self.assertEqual((s['estoque']['arroz']['saldo'],s['cursor']),(0,8))

    def test_conservacao(self):
        run=self.criar()
        self.abrir(run,'c1','c2')
        for s,q,a,sku in [('c1',2,'pegar','cafe'),('c2',2,'pegar','cafe'),('c1',3,'devolver','cafe'),('c1',4,'pegar','arroz')]:
            self.obs(run,s,q,a,sku).raise_for_status()
        self.enviar(run,'c1',5,'sair').raise_for_status()
        s=self.ler(run).json()
        self.assertEqual({k:v['saldo'] for k,v in s['estoque'].items()},dict(cafe=19,arroz=11))
        for sku,n in dict(cafe=20,arroz=12).items():
            self.assertEqual(n,s['estoque'][sku]['saldo']+sum(v['cart'].get(sku,0) for v in s['sessoes'].values()))

    def test_recusas_nao_gravam(self):
        run=self.criar()
        self.abrir(run,'c1')
        self.assertEqual(self.obs(run,'c1',2,sku='leite').status_code,409)
        self.assertEqual(self.obs(run,'c1',2,'devolver').status_code,409)
        self.assertEqual(self.obs(run,'c1',3).status_code,409)
        self.assertEqual(self.ler(run).json()['cursor'],1)

    def test_motivos_e_pausa_global(self):
        for i,(campos,motivo) in enumerate([(dict(balanca='devolver'),'divergencia'),(dict(camera=None),'sinal_unico'),(dict(confianca=.9),'confianca')]):
            run=self.criar(id=f'm{i}')
            self.abrir(run,'c1','c2')
            p=self.obs(run,'c1',2,**campos).json()
            self.assertEqual(p['estado']['pending']['motivo'],motivo)
            self.assertEqual(p['estoque']['arroz'],dict(saldo=12,contagem='confirmada'))
            self.assertEqual(self.obs(run,'c2',2).status_code,409)
            self.assertEqual(self.revisar(run,'c1',3,'pegar').json()['estoque']['arroz']['saldo'],11)
            self.assertEqual(self.obs(run,'c2',2).status_code,200)

class Execucoes(Base):
    def test_criacao_idempotente(self):
        a,b=(client.post('/v1/runs',headers=headers('rio-edge'),json=corpo()).json() for _ in range(2))
        self.assertEqual((a['duplicado'],b['duplicado'],a['run_id']),(False,True,b['run_id']))
        self.assertEqual(client.post('/v1/runs',headers=headers('rio-edge'),json=corpo(clientes=3)).status_code,409)
        self.assertEqual((a['cursor'],a['planta_versao'],a['loja']),(0,1,'rio-lab-01'))

    def test_parametros(self):
        for ruim in (dict(clientes=0),dict(clientes=51),dict(prob_devolucao=1.1),dict(estoque_inicial=dict(arroz=-1)),dict(loja='sul')):
            r=client.post('/v1/runs',headers=headers('rio-edge'),json=corpo(**ruim))
            self.assertEqual(r.status_code,422,ruim)
        for ruim in (dict(arroz=13),dict(leite=1)):
            r=client.post('/v1/runs',headers=headers('rio-edge'),json=corpo(estoque_inicial=ruim))
            self.assertEqual(r.status_code,409,ruim)

    def test_reenvio_devolve_o_registro_original(self):
        run=self.criar()
        self.abrir(run,'c1')
        a=self.obs(run,'c1',2).json()
        self.enviar(run,'c1',3,'sair').raise_for_status()
        b=self.obs(run,'c1',2).json()
        self.assertEqual(b,a|dict(duplicado=True))
        self.assertEqual(self.obs(run,'c1',2,sku='cafe').status_code,409)
        self.assertEqual(self.ler(run).json()['estoque']['arroz']['saldo'],11)

    def test_quadro(self):
        run=self.criar()
        self.assertEqual(self.enviar(run,'c1',1,'abrir',quadro=False).status_code,422)
        def abrir(caminho):
            return client.post(f'/v1/runs/{run}/events',headers=headers('rio-edge'),json=dict(
                evento=dict(id='c1-1',session='c1',seq=1,kind='abrir'),quadro=dict(zona=None,caminho=caminho)))
        for ruim in ([],[[1,2]],[[0.5,1,8]],[[0,13,8]],[[50,1,8],[0,1,8]]):
            self.assertEqual(abrir(ruim).status_code,422,ruim)
        abrir([[5000,1,8]]).raise_for_status()
        self.t[run,'c1',2]=4950
        self.assertEqual(self.obs(run,'c1',2).status_code,409)

    def test_perfis_e_isolamento(self):
        run=self.criar()
        self.abrir(run,'c1')
        self.assertEqual(self.ler(run,'sul-revisor').status_code,404)
        self.assertEqual(client.get(f'/v1/runs/{run}/stream',headers=headers('sul-revisor')).status_code,404)
        self.assertEqual(self.enviar(run,'c2',1,'abrir','sul-edge').status_code,404)
        self.assertEqual(client.post(f'/v1/runs/{run}/finish',headers=headers('sul-edge')).status_code,404)
        self.assertEqual(client.get('/v1/runs',headers=headers('sul-edge')).json(),[])
        self.assertEqual(client.post('/v1/runs',headers=headers('sul-edge'),json=corpo()).status_code,409)
        self.assertEqual(self.ler(run,'rio-gestor').status_code,403)
        self.assertEqual(client.post('/v1/runs',headers=headers('rio-revisor'),json=corpo()).status_code,403)
        self.assertEqual(self.obs(run,'c1',2,papel='rio-revisor').status_code,403)
        self.obs(run,'c1',2,confianca=.5).raise_for_status()
        self.assertEqual(self.enviar(run,'c1',3,'revisar',decisao='pegar').status_code,403)

    def test_separada_da_v02(self):
        run=self.criar()
        self.abrir(run,'c1')
        self.obs(run,'c1',2).raise_for_status()
        self.enviar(run,'c1',3,'sair').raise_for_status()
        self.assertEqual(sum(l['retiradas'] for l in insights()['funil']),0)
        self.assertEqual(client.get('/v1/sessions/c1',headers=headers('rio-revisor')).status_code,404)
        self.assertEqual(send(1,'abrir',session='c1').status_code,200)

    def test_fim(self):
        run=self.criar()
        self.abrir(run,'c1')
        fim=lambda:client.post(f'/v1/runs/{run}/finish',headers=headers('rio-edge'))
        self.assertEqual(fim().status_code,409)
        self.enviar(run,'c1',2,'sair').raise_for_status()
        self.assertEqual([fim().json()['situacao'] for _ in range(2)],['encerrada']*2)
        self.assertEqual(self.enviar(run,'c2',1,'abrir').status_code,409)
        self.assertTrue(self.enviar(run,'c1',2,'sair').json()['duplicado'])

    def test_preco_congelado(self):
        from domain import PRICE
        run=self.criar()
        self.abrir(run,'c1')
        with patch.dict(PRICE,arroz=9990):
            self.assertEqual(self.obs(run,'c1',2).json()['estado']['total_centavos'],2990)

    def test_resumo(self):
        def rodar(id,sku='arroz'):
            self.t={}
            run=self.criar(id=id)
            self.abrir(run,'c1')
            self.obs(run,'c1',2,sku=sku).raise_for_status()
            return self.ler(run).json()['resumo']
        self.assertEqual(rodar('a'),rodar('b'))
        self.assertNotEqual(rodar('c'),rodar('d','cafe'))

class Stream(Base):
    def test_retomada_ate_o_fim(self):
        run=self.criar()
        self.abrir(run,'c1')
        self.obs(run,'c1',2).raise_for_status()
        self.enviar(run,'c1',3,'sair').raise_for_status()
        client.post(f'/v1/runs/{run}/finish',headers=headers('rio-edge')).raise_for_status()
        def ler(**h):
            return list(sse(client.get(f'/v1/runs/{run}/stream',headers=headers('rio-revisor')|h).text.split('\n')))
        tudo=ler()
        self.assertEqual([(e,i) for e,i,_ in tudo],[('registro','1'),('registro','2'),('registro','3'),('fim',None)])
        self.assertEqual(ler(**{'Last-Event-ID':'2'}),tudo[2:])
        s=self.ler(run).json()
        self.assertEqual((tudo[2][2]['estado'],tudo[2][2]['estoque']),(s['sessoes']['c1'],s['estoque']))
        for ruim,cod in (('4',409),('x',422),('-1',422)):
            self.assertEqual(client.get(f'/v1/runs/{run}/stream',headers=headers('rio-edge')|{'Last-Event-ID':ruim}).status_code,cod)

    def test_ao_vivo(self):
        """TestClient acumula a resposta; só um servidor real mostra a entrega durante a execução."""
        base=self.servidor()
        run=self.criar()
        self.abrir(run,'c1')
        with httpx.stream('GET',f'{base}/v1/runs/{run}/stream',headers=headers('rio-revisor'),timeout=30,trust_env=False) as r:
            self.assertIn('text/event-stream',r.headers['content-type'])
            m=sse(r.iter_lines())
            self.assertEqual(next(m)[1],'1')
            self.obs(run,'c1',2).raise_for_status()
            self.assertEqual(next(m)[2]['estoque']['arroz']['saldo'],11)

if __name__=='__main__':
    unittest.main()
