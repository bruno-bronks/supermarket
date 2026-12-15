import unittest
from demo import client,headers

BASE=dict(zona='A',pessoas=1,sku_visual='cafe',acao='pegar',confianca=.99,
          delta_g=-1000,desvio_ms=150,estavel=True,oclusao=False)

class Shadow(unittest.TestCase):
    def assess(self,**changes):
        r=client.post('/v1/shadow/fusion',headers=headers('rio-edge'),json=BASE|changes)
        self.assertEqual(r.status_code,200)
        return r.json()

    def test_quantidade(self):
        self.assertEqual(self.assess()['unidades'],2)
        self.assertEqual(self.assess(acao='devolver',delta_g=500)['unidades'],1)

    def test_conflitos(self):
        for change in [dict(pessoas=2),dict(oclusao=True),dict(zona='M'),
                       dict(delta_g=-690),dict(acao='devolver'),dict(desvio_ms=-501),
                       dict(delta_g=None),dict(estavel=False),dict(zona='B'),
                       dict(confianca=.8),dict(zona='padaria'),dict(pessoas=0)]:
            with self.subTest(change=change):
                result=self.assess(**change)
                self.assertEqual(result['status'],'revisao')
                self.assertIsNone(result['unidades'])

    def test_perfil(self):
        r=client.post('/v1/shadow/fusion',headers=headers('rio-gestor'),json=BASE)
        self.assertEqual(r.status_code,403)

    def test_intervalos(self):
        rows=[dict(visita=v,zona='A',inicio=a,fim=b) for v,a,b in
              [('V1',1,11),('V1',6,16),('V2',1,11)]]
        r=client.post('/v1/shadow/zones',headers=headers('rio-gestor'),json=rows)
        self.assertEqual(r.json(),{'A':{'visitas':2,'pessoa_segundos':25,'media_s':12.5}})
        rows[0]['fim']=0
        self.assertEqual(client.post('/v1/shadow/zones',headers=headers('rio-gestor'),json=rows).status_code,422)
