"""S4: prateleiras, fila, agregados e pausa por visita. Contrato em docs/twin/10-contrato-s4.md."""
import os,shutil,sqlite3,tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from unittest.mock import patch
from banco_teste import PG
from demo import client,headers
from test_runs import Base,corpo
from test_simulator import Humano,rodar

# Gerado pela API 0.3.0, antes de qualquer alteração de S4.
RESUMO_030='sha256:77954bcf79908e9dfd6d34c4da87da47b5e3a0ae55bcc79d4ac28f6f1d6fb579'

class Ops(Base):
    n=0
    def criar(self,pausa=None,**kw):
        c=corpo(**kw)|({'pausa':pausa} if pausa else {})
        r=client.post('/v1/runs',headers=headers('rio-edge'),json=c)
        r.raise_for_status()
        return r.json()['run_id']

    def op(self,run,tipo,papel='rio-repositor',id=None,**campos):
        Ops.n+=1
        return client.post(f'/v1/runs/{run}/shelf',headers=headers(papel),json=dict(id=id or f'op-{Ops.n}',tipo=tipo,**campos))

    def reservar(self,run,zona='B'):
        r=self.op(run,'reservar',zona=zona)
        r.raise_for_status()
        return r.json()['operacao']['id'],r.json()['cursor']

    def ver(self,run,rota,papel,**q):
        return client.get(f'/v1/runs/{run}/{rota}',headers=headers(papel),params=q)

    def zona(self,run,z='B'):
        return next(x for x in self.ver(run,'shelf','rio-repositor').json()['zonas'] if x['zona']==z)

    def totais(self,run):
        """Prateleira, carrinhos, repostos e ajustes de arroz; confere que fecham."""
        s=self.ler(run).json()
        z=self.zona(run)
        carrinhos=sum(v['cart'].get('arroz',0) for v in s['sessoes'].values())
        self.assertEqual(s['estoque_inicial']['arroz']+z['repostos']+z['ajustes'],z['saldo']+carrinhos)
        return z['saldo'],carrinhos,z['repostos'],z['ajustes']

class Prateleira(Ops):
    def test_exemplo_do_contrato(self):
        run=self.criar(estoque_inicial=dict(arroz=1))
        self.abrir(run,'c1','c2')
        self.obs(run,'c1',2).raise_for_status()
        self.assertEqual(self.totais(run),(0,1,0,0))
        base=self.obs(run,'c2',2).json()['cursor']
        self.assertEqual(self.totais(run),(0,1,0,0))
        self.assertEqual(self.revisar(run,'c2',3,'pegar').status_code,409)
        t,_=self.reservar(run)
        self.assertEqual(self.totais(run),(0,1,0,0))
        r=self.op(run,'confirmar',tarefa=t,contado=2,reposto=10,base=base).json()
        self.assertEqual(r['estoque']['arroz'],dict(saldo=12,contagem='confirmada'))
        self.assertEqual(self.totais(run),(12,1,10,2))
        self.assertTrue(self.ver(run,'queue','rio-revisor').json()['pendencias'][0]['conferida'])
        self.revisar(run,'c2',3,'pegar').raise_for_status()
        self.assertEqual(self.totais(run),(12,2,10,3))

    def test_pendencia_contada_com_saldo_zero(self):
        run=self.criar(estoque_inicial=dict(arroz=1))
        self.abrir(run,'c1','c2')
        self.obs(run,'c1',2); self.obs(run,'c2',2)
        t,c=self.reservar(run)
        self.op(run,'confirmar',tarefa=t,contado=0,reposto=0,base=c).raise_for_status()
        self.assertEqual(self.revisar(run,'c2',3,'pegar').status_code,200)
        self.assertEqual(self.totais(run),(0,2,0,1))

    def test_devolucao_pendente_ja_contada(self):
        run=self.criar()
        self.abrir(run,'c1')
        self.obs(run,'c1',2).raise_for_status()
        self.obs(run,'c1',3,'devolver',confianca=.5).raise_for_status()
        t,c=self.reservar(run)
        self.op(run,'confirmar',tarefa=t,contado=12,reposto=0,base=c).raise_for_status()
        self.assertEqual(self.totais(run),(12,1,0,1))
        self.revisar(run,'c1',4,'devolver').raise_for_status()
        self.assertEqual(self.totais(run),(12,0,0,0))

    def test_movimento_depois_da_contagem(self):
        run=self.criar()
        self.abrir(run,'c1','c2')
        t,c=self.reservar(run)
        self.obs(run,'c1',2).raise_for_status()
        r=self.op(run,'confirmar',tarefa=t,contado=12,reposto=3,base=c).json()
        self.assertEqual(r['estoque']['arroz']['saldo'],14)
        self.assertEqual(self.totais(run),(14,1,3,0))

    def test_pendencia_depois_da_contagem(self):
        run=self.criar()
        self.abrir(run,'c1')
        t,c=self.reservar(run)
        self.obs(run,'c1',2,confianca=.5).raise_for_status()
        self.op(run,'confirmar',tarefa=t,contado=12,reposto=0,base=c).raise_for_status()
        self.assertFalse(self.ver(run,'queue','rio-revisor').json()['pendencias'][0]['conferida'])
        self.revisar(run,'c1',3,'pegar').raise_for_status()
        self.assertEqual(self.totais(run),(11,1,0,0))

    def test_decisao_entre_contagem_e_confirmacao(self):
        """A unidade já fora da prateleira na contagem não é descontada, mesmo se a decisão veio antes da confirmação."""
        run=self.criar()
        self.abrir(run,'c1')
        base=self.obs(run,'c1',2,confianca=.5).json()['cursor']
        t,_=self.reservar(run)
        self.revisar(run,'c1',3,'pegar').raise_for_status()
        self.op(run,'confirmar',tarefa=t,contado=11,reposto=0,base=base).raise_for_status()
        self.assertEqual(self.totais(run),(11,1,0,0))

    def test_sem_saldo_depois_da_base_segue_incerta(self):
        run=self.criar(estoque_inicial=dict(arroz=1))
        self.abrir(run,'c1','c2')
        self.obs(run,'c1',2).raise_for_status()
        t,c=self.reservar(run)
        self.obs(run,'c2',2).raise_for_status()
        r=self.op(run,'confirmar',tarefa=t,contado=0,reposto=5,base=c).json()
        self.assertEqual(r['estoque']['arroz'],dict(saldo=5,contagem='incerta'))

    def test_reservas_paralelas(self):
        run=self.criar()
        with ThreadPoolExecutor(2) as pool:
            r=list(pool.map(lambda i:self.op(run,'reservar',id=f'p{i}',zona='B'),range(2)))
        self.assertEqual(sorted(x.status_code for x in r),[200,409])
        self.assertEqual(self.ler(run).json()['cursor'],1)

    def test_reenvio(self):
        run=self.criar()
        t,c=self.reservar(run)
        kw=dict(id='conf',tarefa=t,contado=12,reposto=4,base=c)
        a=self.op(run,'confirmar',**kw).json()
        self.abrir(run,'c1'); self.obs(run,'c1',2).raise_for_status()
        self.assertEqual(self.op(run,'confirmar',**kw).json(),a|dict(duplicado=True))
        self.assertEqual(self.op(run,'confirmar',**kw|dict(reposto=5)).status_code,409)
        self.assertEqual(self.op(run,'reservar',id='c1-1',zona='A').status_code,409)
        self.assertEqual(self.totais(run),(15,1,4,0))

    def test_recusas(self):
        run=self.criar()
        self.abrir(run,'c1')
        self.assertEqual(self.op(run,'reservar',zona='M').status_code,409)
        self.assertEqual(self.op(run,'liberar',tarefa='nada').status_code,409)
        t,c=self.reservar(run)
        for q in (2,3): self.obs(run,'c1',q).raise_for_status()
        antes=self.ler(run).json()
        self.assertEqual(self.op(run,'confirmar',tarefa=t,contado=1,reposto=0,base=c).status_code,409)
        self.assertEqual(self.op(run,'confirmar',tarefa=t,contado=1,reposto=0,base=99).status_code,409)
        for ruim in (dict(contado=-1),dict(reposto=1000),dict(contado=1.5),dict(base=None)):
            self.assertEqual(self.op(run,'confirmar',**dict(tarefa=t,contado=1,reposto=0,base=c)|ruim).status_code,422,ruim)
        self.assertEqual(self.ler(run).json(),antes)
        self.op(run,'liberar',tarefa=t).raise_for_status()
        self.assertEqual(self.op(run,'confirmar',tarefa=t,contado=9,reposto=0,base=c).status_code,409)
        # Contagem feita antes da última confirmação não vale mais.
        t,c2=self.reservar(run)
        self.op(run,'confirmar',tarefa=t,contado=10,reposto=2,base=c2).raise_for_status()
        t,_=self.reservar(run)
        self.assertEqual(self.op(run,'confirmar',tarefa=t,contado=10,reposto=0,base=c2).status_code,409)

    def test_sugestao_e_encerramento(self):
        run=self.criar(estoque_inicial=dict(arroz=2))
        z=self.zona(run)
        self.assertEqual((z['minimo'],z['sugerida'],z['tarefa']),(3,True,None))
        self.assertFalse(self.zona(run,'A')['sugerida'])
        m=self.zona(run,'M')
        self.assertEqual((m['saldo'],m['contagem'],m['sugerida']),(None,None,False))
        t,c=self.reservar(run)
        client.post(f'/v1/runs/{run}/finish',headers=headers('rio-edge')).raise_for_status()
        self.assertEqual(self.op(run,'confirmar',tarefa=t,contado=2,reposto=9,base=c).status_code,409)
        self.assertEqual(self.zona(run)['saldo'],2)

class Fila(Ops):
    def test_varias_pendencias(self):
        run=self.criar(pausa='visita',clientes=3,estoque_inicial=dict(arroz=1))
        self.abrir(run,'c1','c2','c3')
        self.obs(run,'c1',2,sku='cafe',confianca=.5).raise_for_status()
        self.obs(run,'c2',2).raise_for_status()
        self.obs(run,'c3',2).raise_for_status()
        self.assertEqual(self.obs(run,'c1',3).status_code,409)
        f=self.ver(run,'queue','rio-revisor').json()
        self.assertEqual([(p['sessao'],p['motivo'],p['zona'],p['cursor'],p['saldo']) for p in f['pendencias']],
                         [('c1','confianca','A',4,20),('c3','sem_saldo','B',6,0)])
        self.assertRegex(f['pendencias'][0]['aberta_em'],r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
        with ThreadPoolExecutor(2) as pool:
            r=list(pool.map(lambda i:client.post(f'/v1/runs/{run}/events',headers=headers('rio-revisor'),json=dict(
                justificativa='evidencia_conferida',evento=dict(id=f'rev{i}',session='c1',seq=3,kind='revisar',decisao='pegar'))),range(2)))
        self.assertEqual(sorted(x.status_code for x in r),[200,409])
        self.assertEqual([p['sessao'] for p in self.ver(run,'queue','rio-revisor').json()['pendencias']],['c3'])

    def test_justificativa(self):
        run=self.criar()
        self.abrir(run,'c1')
        self.obs(run,'c1',2,confianca=.5).raise_for_status()
        def rev(j,papel='rio-revisor',**e):
            return client.post(f'/v1/runs/{run}/events',headers=headers(papel),json=dict(justificativa=j,
                evento=dict(id='r',session='c1',seq=3,kind='revisar',decisao='ignorar')|e))
        self.assertEqual(rev('texto livre').status_code,422)
        self.assertEqual(rev('outro').status_code,200)
        self.assertTrue(rev('outro').json()['duplicado'])
        self.assertEqual(rev('leitura_invalida').status_code,409)
        r=client.post(f'/v1/runs/{run}/events',headers=headers('rio-edge'),json=dict(justificativa='outro',
            evento=dict(id='x',session='c1',seq=4,kind='sair'),quadro=dict(caminho=[[9000,1,8]])))
        self.assertEqual(r.status_code,422)

class Acesso(Ops):
    def test_perfis_e_isolamento(self):
        run=self.criar()
        for papel,pode in dict(repositor={'shelf'},gestor={'analytics'},revisor={'queue','shelf','','stream'},edge={'','stream'}).items():
            for rota in {'queue','shelf','analytics',''} | ({'stream'}-pode):
                r=client.get(f'/v1/runs/{run}'+(rota and '/'+rota),headers=headers('rio-'+papel))
                self.assertEqual(r.status_code,200 if rota in pode else 403,(papel,rota))
            self.assertEqual(client.get('/v1/runs',headers=headers('rio-'+papel)).status_code,200)
            self.assertEqual(client.get('/v1/runs',headers=headers('sul-'+papel)).json(),[])
        for papel,rota in (('revisor','queue'),('repositor','shelf'),('gestor','analytics')):
            self.assertEqual(self.ver(run,rota,'sul-'+papel).status_code,404)
        self.assertEqual(self.op(run,'reservar','sul-repositor',zona='B').status_code,404)
        for papel in ('edge','revisor','gestor'):
            self.assertEqual(self.op(run,'reservar','rio-'+papel,zona='B').status_code,403)

    def test_sem_visitas_para_gestor_e_repositor(self):
        run=self.criar()
        self.abrir(run,'visita-x')
        self.obs(run,'visita-x',2,confianca=.5).raise_for_status()
        self.assertNotIn('visita-x',self.ver(run,'analytics','rio-gestor').text+self.ver(run,'shelf','rio-repositor').text)

class Agregados(Ops):
    def ev(self,run,s,q,kind,caminho,papel='rio-edge',**campos):
        c=dict(evento=dict(id=f'{s}-{q}',session=s,seq=q,kind=kind,**campos))
        if caminho: c['quadro']=dict(caminho=caminho)
        client.post(f'/v1/runs/{run}/events',headers=headers(papel),json=c).raise_for_status()

    def caso(self,id='e1'):
        """c1 pega 2 arroz e devolve 1; c2 pega e devolve café, com uma revisão; c3 fica aberta."""
        run=self.criar(id=id,clientes=3,estoque_inicial=dict(arroz=3))
        p=dict(sku='arroz',camera='pegar',balanca='pegar',confianca=.99)
        d=dict(camera='devolver',balanca='devolver')
        self.ev(run,'c1',1,'abrir',[[0,1.2,8.2]])
        self.ev(run,'c1',2,'observar',[[0,1.2,8.2],[2000,5.2,4.2]],**p)
        self.ev(run,'c1',3,'observar',[[2000,5.2,4.2],[3000,5.2,4.2]],**p)
        self.ev(run,'c2',1,'abrir',[[4000,1.2,8.2]])
        self.ev(run,'c1',4,'observar',[[3000,5.2,4.2],[5000,5.2,4.2]],**p|d)
        self.ev(run,'c2',2,'observar',[[4000,1.2,8.2],[6000,2.2,4.2]],**p|dict(sku='cafe',balanca='devolver'))
        self.ev(run,'c2',3,'revisar',None,'rio-revisor',decisao='pegar')
        self.ev(run,'c2',4,'observar',[[6000,2.2,4.2],[7000,2.2,4.2]],**p|d|dict(sku='cafe'))
        self.ev(run,'c1',5,'sair',[[5000,5.2,4.2],[8000,11,8]])
        self.ev(run,'c2',5,'sair',[[7000,2.2,4.2],[9000,11,8]])
        self.ev(run,'c3',1,'abrir',[[10000,1.2,8.2]])
        return run

    def test_caso_manual(self):
        a=self.ver(self.caso(),'analytics','rio-gestor').json()
        o=a['origem']
        self.assertEqual((o['visitas_encerradas'],o['visitas_abertas'],o['cursor'],o['modo'],o['pausa']),(2,1,11,'simulado','execucao'))
        f={x['sku']:x for x in a['funil']}
        tx=lambda n,d:dict(numerador=n,denominador=d,valor=n/d if d else None)
        self.assertEqual(set(f),{'cafe','arroz'})
        self.assertEqual((f['arroz']['retiradas'],f['arroz']['devolucoes']),(2,1))
        self.assertEqual((f['arroz']['conversao'],f['arroz']['desistencia'],f['arroz']['fracao_devolvida']),(tx(1,1),tx(0,1),tx(1,2)))
        self.assertEqual((f['cafe']['conversao'],f['cafe']['desistencia'],f['cafe']['fracao_devolvida']),(tx(0,1),tx(1,1),tx(1,1)))
        self.assertEqual(a['divergencia']['total'],tx(1,5))
        self.assertEqual(a['divergencia']['por_motivo'],dict(divergencia=1,sinal_unico=0,confianca=0,sem_saldo=0))
        # arroz: 2 s com 3, 2 a 3 s com 2, 3 a 5 s com 1, 5 a 10 s com 2; mínimo 3.
        self.assertEqual(a['disponibilidade'][1],dict(sku='arroz',zona='B',ruptura_ms=0,abaixo_minimo_ms=8000,incerta_ms=0,observado_ms=10000))
        z={x['zona']:x for x in a['permanencia']}
        self.assertGreaterEqual(z['B']['pessoa_segundos'],3)
        self.assertEqual(z['B']['visitas'],2) # c2 atravessa a faixa de B a caminho da saída
        self.assertAlmostEqual(sum(v for _,_,v in a['mapa']['celulas']),8+5)
        self.assertEqual(a['mapa']['maximo'],max(v for _,_,v in a['mapa']['celulas']))
        parado=next(v for c,l,v in a['mapa']['celulas'] if (c,l)==(10,8))
        self.assertTrue(3<=parado<3.5)

    def test_periodo_e_zona(self):
        run=self.caso()
        a=self.ver(run,'analytics','rio-gestor',de_ms=4000,ate_ms=7000).json()
        self.assertEqual((a['origem']['visitas_encerradas'],a['origem']['visitas_abertas']),(1,0))
        self.assertEqual([x['retiradas'] for x in a['funil']],[1,0])
        self.assertIsNone(a['funil'][1]['conversao']['valor'])
        self.assertAlmostEqual(sum(v for _,_,v in a['mapa']['celulas']),3+3)
        b=self.ver(run,'analytics','rio-gestor',zona='B').json()
        self.assertEqual([x['sku'] for x in b['funil']],['arroz'])
        self.assertEqual(b['divergencia']['total']['denominador'],3)
        self.assertTrue(all(3<=c*.5+.25<=9 for c,_,_ in b['mapa']['celulas']))
        for ruim in (dict(de_ms=5,ate_ms=5),dict(de_ms=-1),dict(zona='X')):
            self.assertEqual(self.ver(run,'analytics','rio-gestor',**ruim).status_code,422)

    def test_vazio_sem_divisao_por_zero(self):
        a=self.ver(self.criar(),'analytics','rio-gestor').json()
        self.assertTrue(all(x['conversao']==dict(numerador=0,denominador=0,valor=None) for x in a['funil']))
        self.assertEqual((a['mapa']['maximo'],a['fila']['abertas'],a['divergencia']['total']['valor']),(0,0,None))

    def test_execucoes_nao_se_misturam(self):
        r1=self.caso()
        antes=self.ver(r1,'analytics','rio-gestor').json()
        r2=self.criar(id='e2')
        self.abrir(r2,'z1'); self.obs(r2,'z1',2).raise_for_status(); self.enviar(r2,'z1',3,'sair').raise_for_status()
        depois=self.ver(r1,'analytics','rio-gestor').json()
        for x in (antes,depois): x['origem'].pop('lida_em')
        self.assertEqual(antes,depois)
        self.assertEqual(self.ver(r2,'analytics','rio-gestor').json()['origem']['visitas_encerradas'],1)

    def test_reposicao_e_sugestao(self):
        run=self.criar(clientes=20)
        for i in range(20):
            s=f'c{i}'
            self.abrir(run,s)
            self.obs(run,s,2,sku='cafe').raise_for_status()
            self.obs(run,s,3,'devolver',sku='cafe').raise_for_status()
            self.enviar(run,s,4,'sair').raise_for_status()
        t,c=self.reservar(run)
        self.op(run,'confirmar',tarefa=t,contado=10,reposto=4,base=c).raise_for_status()
        a=self.ver(run,'analytics','rio-gestor').json()
        self.assertEqual([(s['sku'],s['amostra']) for s in a['sugestoes']],[('cafe',20)])
        self.assertEqual(a['reposicao'],[dict(sku='cafe',tarefas=0,repostos=0,diferenca=0),dict(sku='arroz',tarefas=1,repostos=4,diferenca=-2)])

class Compatibilidade(Ops):
    def test_mesmo_resumo_da_030(self):
        s,_,_=rodar('ouro',decisoes=['ignorar']*50,estoque_inicial=dict(arroz=2),prob_divergencia=.2)
        self.assertEqual(s['resumo'],RESUMO_030)

    @unittest.skipIf(PG,'migração do SQLite; o PostgreSQL começou depois de S3')
    def test_banco_de_s3(self):
        """Tabelas no formato da 0.3.0, sem as colunas novas."""
        s,_,_=rodar('ouro',estoque_inicial=dict(arroz=12))
        with closing(sqlite3.connect(os.environ['RETAIL_DB'])) as con,con:
            con.execute('ALTER TABLE run_records DROP COLUMN tipo')
            con.execute('ALTER TABLE run_records DROP COLUMN justificativa')
        self.assertEqual(self.ler(s['run_id']).json()['resumo'],s['resumo'])

class Equipe(Humano):
    """Fixture de pausa por visita: decisões e reposições escritas no teste, após alguns passos de espera."""
    def __init__(self,caso):
        super().__init__()
        self.caso,self.espera,self.maximo,self.cursores=caso,{},0,0
    def enviar(self,evento,quadro):
        self.enviados.append((evento,quadro))
        r=self.pedir('POST',f'/v1/runs/{self.run}/events',dict(evento=evento,quadro=quadro))
        if len(self.enviados)%40==0: self.repor()
        return r['estado']
    def repor(self):
        t,c=self.caso.reservar(self.run)
        z=self.caso.zona(self.run)
        self.caso.op(self.run,'confirmar',tarefa=t,contado=z['saldo'],reposto=3,base=c).raise_for_status()
        self.caso.totais(self.run)
    def decisao(self,sessao,esperando,bloquear):
        self.maximo=max(self.maximo,len(esperando))
        self.espera[sessao]=self.espera.get(sessao,0)+1
        if self.espera[sessao]<6 and not bloquear: return None
        del self.espera[sessao]
        self.decisoes=['ignorar']
        return self.esperar_revisao(sessao)

class PausaPorVisita(Ops):
    def test_cinquenta_clientes(self):
        porta=Equipe(self)
        c=corpo(id='fila',clientes=50,intervalo_chegada_ms=300,itens_por_cliente=2,prob_devolucao=.2,prob_divergencia=.2)|dict(semente=7,pausa='visita')
        from simulator.motor import Motor
        r=porta.criar(c)
        Motor(r['planta'],7,c['parametros'],porta,pausa='visita').rodar()
        s=porta.encerrar()
        self.assertGreater(porta.maximo,1)
        self.assertEqual((len(s['sessoes']),all(v['closed'] for v in s['sessoes'].values())),(50,True))
        self.totais(r['run_id'])
        # Em todo cursor, nenhum saldo negativo.
        from test_runs import sse
        regs=[d for e,_,d in sse(client.get(f"/v1/runs/{r['run_id']}/stream",headers=headers('rio-revisor')).text.split('\n')) if e=='registro']
        self.assertTrue(all(v['saldo']>=0 for d in regs for v in d['estoque'].values()))
        self.assertTrue(any('operacao' in d and 'evento' not in d for d in regs))
        aviso=self.ver(r['run_id'],'analytics','rio-gestor').json()['avisos']
        self.assertTrue(any('revisor' in x for x in aviso))

    def test_porta_com_stream_real(self):
        """Decisões chegam pelo stream enquanto outros clientes seguem; sem trabalho, o motor espera."""
        import threading,time,httpx
        from simulator.motor import Motor
        from simulator.porta import Porta
        base=self.servidor()
        c=corpo(id='vivo',clientes=3,intervalo_chegada_ms=1000,prob_divergencia=1)|dict(pausa='visita')
        with httpx.Client(base_url=base,timeout=30,trust_env=False) as http:
            p=Porta(http)
            run=p.criar(c)['run_id']
            erro=[]
            def motor():
                try: Motor(client.get(f'/v1/runs/{run}',headers=headers('rio-edge')).json()['planta'],42,c['parametros'],p,pausa='visita').rodar()
                except BaseException as e: erro.append(e)
            th=threading.Thread(target=motor); th.start()
            prazo=time.time()+30
            fila=[]
            while len(fila)<3 and time.time()<prazo:
                time.sleep(.05); fila=self.ver(run,'queue','rio-revisor').json()['pendencias']
            self.assertEqual(len(fila),3)
            for x in reversed(fila): self.revisar(run,x['sessao'],x['seq']+1,'pegar').raise_for_status()
            th.join(30)
            self.assertFalse(th.is_alive() or erro,erro)
            self.assertEqual(p.encerrar()['situacao'],'encerrada')

if __name__=='__main__':
    unittest.main()
