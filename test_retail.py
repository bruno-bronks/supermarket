import unittest,json,tempfile,os
from unittest.mock import patch
from pathlib import Path
from demo import send,obs,client,headers,insights,scenario,app
from domain import Event

class Retail(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        env=patch.dict(os.environ,RETAIL_DB=d.name+'/test.db')
        env.start()
        self.addCleanup(env.stop)
        self.assertEqual(send(1,'abrir').status_code,200)

    def test_replay(self):
        send(2,'observar',**obs())
        self.assertTrue(send(2,'observar',**obs()).json()['duplicado'])
        self.assertEqual(send(2,'observar',**obs(sku='leite')).status_code,409)
        self.assertEqual(send(3,'sair').json()['estado']['total_centavos'],2490)

    def test_divergencia(self):
        send(2,'observar',**(obs()|dict(balanca='devolver')))
        self.assertEqual(send(3,'sair').status_code,409)
        self.assertEqual(send(3,'revisar',decisao='pegar').status_code,403)
        send(3,'revisar','rio-revisor',decisao='ignorar').raise_for_status()
        self.assertEqual(send(4,'sair').json()['estado']['total_centavos'],0)

    def test_baixa(self):
        for seq,change in [(2,dict(confianca=.94)),(4,dict(camera=None))]:
            r=send(seq,'observar',**(obs()|change)).json()['estado']
            self.assertIsNotNone(r['pending'])
            self.assertEqual(send(seq+1,'revisar','rio-revisor',decisao='pegar').status_code,200)
        self.assertEqual(send(6,'sair').json()['estado']['total_centavos'],4980)

    def test_ordem(self):
        self.assertEqual(send(3,'sair').status_code,409)
        self.assertEqual(send(2,'observar',**obs('devolver')).status_code,409)
        self.assertEqual(send(2,'sair').status_code,200)
        self.assertEqual(send(3,'observar',**obs()).status_code,409)

    def test_escopo(self):
        send(2,'observar',**obs())
        self.assertIsNone(insights()['funil'][0]['conversao'])
        send(3,'sair')
        self.assertEqual(insights()['funil'][0]['conversao'],1)
        self.assertIsNone(insights('sul')['funil'][0]['conversao'])
        self.assertEqual(client.get('/v1/sessions/A',headers=headers('sul-revisor')).status_code,404)
        self.assertEqual(client.get('/v1/insights',headers=headers('rio-edge')).status_code,403)
        self.assertEqual(send(1,'abrir','sul-edge').status_code,200)

    def test_campos(self):
        self.assertEqual(send(2,'observar',store='sul',**obs()).status_code,422)
        self.assertEqual(send(2,'observar',**(obs()|dict(confianca=1.1))).status_code,422)

    def test_funil(self):
        result=scenario()
        self.assertEqual(result['funil'][0]['conversao'],.4)
        self.assertEqual(result['funil'][0]['devolucoes'],12)
        self.assertEqual(len(result['sugestoes']),1)

    def test_contrato(self):
        self.assertEqual(json.loads(Path('contracts/openapi.json').read_text()),app.openapi())
        self.assertEqual(json.loads(Path('contracts/event.json').read_text()),Event.model_json_schema())

    def test_preco_historico(self):
        from domain import PRICE
        send(2,'observar',**obs())
        send(3,'sair')
        with patch.dict(PRICE,cafe=3190):
            old=client.get('/v1/sessions/A',headers=headers('rio-revisor'))
            self.assertEqual(old.json()['total_centavos'],2490)
            send(1,'abrir',session='B')
            send(2,'observar',session='B',**obs())
            self.assertEqual(send(3,'sair',session='B').json()['estado']['total_centavos'],3190)

    def test_concorrencia(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=6) as pool:
            results=list(pool.map(lambda _:send(2,'observar',**obs()).json(),range(6)))
        self.assertEqual(sum(r['duplicado'] for r in results),5)
        self.assertEqual(send(3,'sair').json()['estado']['total_centavos'],2490)

    def test_backup(self):
        import sqlite3
        from contextlib import closing
        from domain import PRICE
        src=os.environ['RETAIL_DB']
        send(2,'observar',**obs())
        with closing(sqlite3.connect(src)) as a,closing(sqlite3.connect(src+'.copy')) as b:
            a.backup(b)
        with patch.dict(os.environ,RETAIL_DB=src+'.copy'),patch.dict(PRICE,cafe=4990):
            self.assertEqual(send(3,'sair').json()['estado']['total_centavos'],2490)
