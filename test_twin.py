import unittest
from replay_twin import simulate,load

class Twin(unittest.TestCase):
    def test_replay_com_api(self):
        out=simulate()
        self.assertEqual(out,load('replay.json'))
        frames=out['frames']
        self.assertEqual([f['estado']['total_centavos'] for f in frames if 'evento' in f],[0,2490,0,2990,2990])
        self.assertTrue(frames[-1]['estado']['closed'])
        self.assertEqual(frames[-1]['estoque'],{'cafe':20,'arroz':11})
        self.assertEqual({r['sku']:r['conversao'] for r in out['indicadores']['funil']},
                         {'cafe':0,'arroz':1,'leite':None})

    def test_rota(self):
        frames=load('visita.json')
        store=load('loja.json')
        self.assertEqual(frames[0]['xz'],store['entrada'])
        self.assertEqual(frames[-1]['xz'],store['saida'])
        for a,b in zip(frames,frames[1:]):
            self.assertLess(a['t_ms'],b['t_ms'])
            for i in range(101):
                x,z=[p+(q-p)*i/100 for p,q in zip(a['xz'],b['xz'])]
                self.assertTrue(0<=x<=store['largura'] and 0<=z<=store['profundidade'])
                for shelf in store['gondolas']:
                    u,v=shelf['centro']
                    self.assertTrue(abs(x-u)>=shelf['largura']/2+.3 or abs(z-v)>=shelf['profundidade']/2+.3)
