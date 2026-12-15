import json,threading,unittest
from collections import Counter
from demo import client,headers
from simulator.grade import Grade
from simulator.motor import Motor,em_passos
from simulator.porta import Porta,Recusa
from replay_twin import load
from test_runs import Base,corpo
import httpx

PLANTA=load('loja.json')

class Humano(Porta):
    """Fixture: decisões escritas no teste, enviadas com o perfil de revisor."""
    def __init__(self,decisoes=(),http=client):
        super().__init__(http,dormir=lambda s:None)
        self.decisoes=list(decisoes)
        self.motivos=[]
        self.enviados=[]
    def enviar(self,evento,quadro):
        self.enviados.append((evento,quadro))
        return super().enviar(evento,quadro)
    def esperar_revisao(self,sessao):
        s=client.get(f'/v1/runs/{self.run}',headers=headers('rio-revisor')).json()['sessoes'][sessao]
        self.motivos.append(s['pending']['motivo'])
        seq=s['seq']+1
        r=client.post(f'/v1/runs/{self.run}/events',headers=headers('rio-revisor'),json=dict(evento=dict(
            id=f'{sessao}-{seq}',session=sessao,seq=seq,kind='revisar',decisao=self.decisoes.pop(0))))
        r.raise_for_status()
        return r.json()['estado']

def rodar(id,semente=42,decisoes=(),porta=None,**parametros):
    c=corpo(id=id,**(dict(clientes=6,itens_por_cliente=2,prob_devolucao=.3)|parametros))|dict(semente=semente)
    porta=porta or Humano(decisoes)
    r=porta.criar(c)
    verdade=[]
    Motor(r['planta'],semente,c['parametros'],porta,verdade.append).rodar()
    return porta.encerrar(),porta,verdade

class Simulador(Base):
    def test_semente(self):
        a,b,c=rodar('a')[0],rodar('b')[0],rodar('c',semente=43)[0]
        self.assertEqual(a['resumo'],b['resumo'])
        self.assertNotEqual(a['resumo'],c['resumo'])
        self.assertTrue(all(s['closed'] for s in a['sessoes'].values()))

    def test_ultima_unidade_disputada(self):
        kw=dict(clientes=4,itens_por_cliente=1,prob_devolucao=0,estoque_inicial=dict(arroz=1,cafe=1),decisoes=['ignorar']*4)
        s,p,_=rodar('u1',**kw)
        self.assertEqual({k:v['saldo'] for k,v in s['estoque'].items()},dict(cafe=0,arroz=0))
        self.assertEqual(p.motivos,['sem_saldo']*2)
        self.assertEqual(sum(sum(v['cart'].values()) for v in s['sessoes'].values()),2)
        self.assertEqual(rodar('u2',**kw)[0]['resumo'],s['resumo'])

    def test_decisao_faz_parte_do_resultado(self):
        kw=dict(clientes=1,itens_por_cliente=1,prob_devolucao=0,prob_divergencia=1)
        r=[rodar(f'd{i}',decisoes=[d],**kw)[0] for i,d in enumerate(('pegar','ignorar','pegar'))]
        self.assertEqual(r[0]['resumo'],r[2]['resumo'])
        self.assertNotEqual(r[0]['resumo'],r[1]['resumo'])

    def test_cinquenta_clientes(self):
        s,p,verdade=rodar('cheio',clientes=50,intervalo_chegada_ms=300,decisoes=['ignorar']*200)
        self.assertEqual((len(s['sessoes']),len(verdade)),(50,len(p.enviados)))
        for sku,n in s['estoque_inicial'].items():
            self.assertEqual(n,s['estoque'][sku]['saldo']+sum(v['cart'].get(sku,0) for v in s['sessoes'].values()))
            self.assertGreaterEqual(s['estoque'][sku]['saldo'],0)
        instantes=[q['caminho'][-1][0] for _,q in p.enviados]
        self.assertEqual(instantes,sorted(instantes))
        self.assertTrue(all(t%50==0 for _,q in p.enviados for t,_,_ in q['caminho']))
        fim={}
        for e,q in p.enviados:
            if e['session'] in fim: self.assertEqual(q['caminho'][0],fim[e['session']])
            fim[e['session']]=q['caminho'][-1]
            for (t0,*a),(t1,*b) in zip(q['caminho'],q['caminho'][1:]):
                # 1,2 m/s, com tolerância de um passo de 50 ms (arredondamento de cada curva).
                self.assertLessEqual(((b[0]-a[0])**2+(b[1]-a[1])**2)**.5*1000,(t1-t0+50)*1.2)
                for i in range(21):
                    x,z=[u+(v-u)*i/20 for u,v in zip(a,b)]
                    for g in PLANTA['gondolas']:
                        self.assertTrue(abs(x-g['centro'][0])>=g['largura']/2+.3-1e-9 or abs(z-g['centro'][1])>=g['profundidade']/2+.3-1e-9)

    def test_vaga_atende_um_por_vez(self):
        _,p,_=rodar('vagas',clientes=50,intervalo_chegada_ms=50,itens_por_cliente=1,prob_devolucao=1,decisoes=['ignorar']*200)
        ate={}
        for e,q in p.enviados:
            if e['kind']=='observar':
                t,*xz=q['caminho'][-1]
                dono=ate.setdefault(tuple(xz),{})
                i,f=dono.get(e['session'],(t-800,t))
                dono[e['session']]=(i,t)
        self.assertGreater(max(len(d) for d in ate.values()),1)
        for d in ate.values():
            xs=sorted(d.values())
            for (_,f),(i,_) in zip(xs,xs[1:]): self.assertLessEqual(f,i)

    def test_mais_clientes_nao_muda_os_primeiros(self):
        _,a,_=rodar('p1',clientes=2); _,b,_=rodar('p2',clientes=5)
        abre=lambda p:{e['session']:q for e,q in p.enviados if e['kind']=='abrir'}
        self.assertEqual(abre(a),{k:v for k,v in abre(b).items() if k in ('c001','c002')})

    def test_verdade_nao_vai_para_a_api(self):
        _,p,v=rodar('v',clientes=2,itens_por_cliente=1,prob_devolucao=0,prob_divergencia=1,decisoes=['pegar']*2)
        self.assertEqual(Counter(x['acao_real'] for x in v)['pegar'],2)
        self.assertNotIn('acao_real',json.dumps(p.enviados))

    def test_resposta_perdida(self):
        esperado=rodar('r0')[0]
        class Instavel:
            n=0
            def request(self,*a,**kw):
                r=client.request(*a,**kw)
                Instavel.n+=1
                if Instavel.n%3==0: raise httpx.ReadTimeout('perdida depois de gravar')
                return r
        s,_,_=rodar('r1',porta=Humano(http=Instavel()))
        self.assertGreater(Instavel.n,esperado['cursor'])
        self.assertEqual(s['resumo'],esperado['resumo'])

    def test_retomada_com_stream_real(self):
        """Motor interrompido no meio; revisor humano simulado em outra conexão, pelo stream de verdade."""
        kw=dict(clientes=3,itens_por_cliente=1,prob_divergencia=1,prob_devolucao=0)
        esperado=rodar('i0',decisoes=['pegar']*3,**kw)[0]
        base=self.servidor()
        parar=threading.Event()
        def revisor():
            while not parar.wait(.05):
                for r in client.get('/v1/runs',headers=headers('rio-revisor')).json():
                    if r['id']!='i1': continue
                    for n,s in self.ler(r['run_id']).json()['sessoes'].items():
                        if s['pending']: self.revisar(r['run_id'],n,s['seq']+1,'pegar').raise_for_status()
        th=threading.Thread(target=revisor); th.start()
        self.addCleanup(th.join); self.addCleanup(parar.set)
        class Queda(Porta):
            n=0
            def enviar(self,*a):
                Queda.n+=1
                if Queda.n==6: raise Recusa('queda')
                return super().enviar(*a)
        with httpx.Client(base_url=base,timeout=10,trust_env=False) as http:
            with self.assertRaises(Recusa): rodar('i1',porta=Queda(http),**kw)
            s=rodar('i1',porta=Porta(http),**kw)[0]
        self.assertEqual(s['resumo'],esperado['resumo'])

    def test_recusa_interrompe(self):
        class Nega:
            n=0
            def request(self,*a,**kw):
                Nega.n+=1
                return httpx.Response(409,json=dict(detail='x'))
        with self.assertRaises(Recusa): Porta(Nega(),dormir=lambda s:None).criar({})
        self.assertEqual(Nega.n,1)

class Caminhos(unittest.TestCase):
    def test_grade(self):
        g=Grade(PLANTA)
        c=g.caminho([1,8],[11,8])
        self.assertEqual((c[0],c[-1]),([1,8],[11,8]))
        self.assertGreater(len(g.caminho([2,4],[4,4])),2)
        with self.assertRaises(ValueError): g.caminho([1,8],[3,4])
        self.assertEqual([em_passos(x) for x in (0,1,50,50.0000000001,51)],[0,50,50,50,100])

if __name__=='__main__':
    unittest.main()
