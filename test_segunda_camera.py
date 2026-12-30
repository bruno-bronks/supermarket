"""Contrato 25: segunda câmera virtual, junção das leituras antes da captura. Precisa de requirements-bancada.txt."""
import ast,unittest
from pathlib import Path
try:
    import cv2  # noqa: F401
except ImportError:
    cv2=None
from simulator.bancada import VERSAO
from simulator.bancada.modelos import MarcaEmbalagem,MarcaPulseira,Quadro

def quadro(pulseiras=(),embalagens=()):
    return Quadro(tipo='quadro',t_ms=0,pulseiras=[MarcaPulseira(codigo=c,zona=z) for c,z in pulseiras],
                  embalagens=[MarcaEmbalagem(codigo=c,zona=z,lugar=l) for c,z,l in embalagens])

class Versoes(unittest.TestCase):
    def test_versoes(self):
        from simulator.bancada import fusao   # noqa: F401
        self.assertGreaterEqual(tuple(map(int,VERSAO.split('.'))),(1,8,0))   # versões exatas em test_regra_1_6_0 (contrato 26)
        self.assertIn('1.5.0',fusao.ANTERIORES)

    def test_previsao_nao_usa_a_camera_virtual(self):
        """A regra recebe as observações e não sabe quantas câmeras houve."""
        raiz=Path(__file__).parent
        for f in ('shadow.py','simulator/bancada/fusao.py','simulator/bancada/previsor.py','simulator/bancada/captura.py',
                  'simulator/bancada/campanha.py','simulator/bancada/conciliacao.py'):
            nomes={a.name.split('.')[-1] for n in ast.walk(ast.parse((raiz/f).read_text(encoding='utf8')))
                   if isinstance(n,(ast.Import,ast.ImportFrom)) for a in n.names}
            nomes|={n.module.split('.')[-1] for n in ast.walk(ast.parse((raiz/f).read_text(encoding='utf8')))
                    if isinstance(n,ast.ImportFrom) and n.module}
            self.assertFalse(nomes&{'camera_virtual','cena_sintetica','marcadores'},f)

@unittest.skipIf(cv2 is None,'precisa de requirements-bancada.txt')
class Juntar(unittest.TestCase):
    def setUp(self):
        from simulator.bancada.camera_virtual import juntar
        self.juntar=juntar

    def test_pulseira_so_da_camera_2_entra(self):
        q,n,d=self.juntar(quadro([('P01','A')]),quadro([('P01','A'),('P02','A')]))
        self.assertEqual(([(m.codigo,m.zona) for m in q.pulseiras],n,d),([('P01','A'),('P02','A')],1,0))

    def test_pulseira_em_outra_zona_conta_como_nova(self):
        q,n,_=self.juntar(quadro([('P01','A')]),quadro([('P01','M')]))
        self.assertEqual(([(m.codigo,m.zona) for m in q.pulseiras],n),([('P01','A'),('P01','M')],1))

    def test_embalagem_em_desencontro_fica_com_a_camera_1(self):
        q,n,d=self.juntar(quadro(embalagens=[('E1','A','mao'),('E2','B','prateleira')]),
                          quadro(embalagens=[('E1','A','prateleira'),('E3','B','mao')]))
        self.assertEqual([(m.codigo,m.zona,m.lugar) for m in q.embalagens],[('E1','A','mao'),('E2','B','prateleira'),('E3','B','mao')])
        self.assertEqual((n,d),(0,1))

    def test_quadro_recusado_usa_o_outro(self):
        um=quadro([('P01','A')]); dois=quadro([('P02','B')])
        self.assertEqual(self.juntar(None,dois),(dois.model_copy(update=dict(so_auxiliar=dois.pulseiras)),1,0))
        self.assertEqual(self.juntar(um,None),(um.model_copy(update=dict(so_auxiliar=[])),0,0))
        self.assertEqual(self.juntar(None,None),(None,0,0))

    def test_marca_o_que_so_a_camera_2_leu(self):
        """Contrato 26 (D131): o quadro junto diz quais pulseiras a câmera 1 não leu."""
        q,_,_=self.juntar(quadro([('P01','A')]),quadro([('P01','A'),('P02','A'),('P01','M')]))
        self.assertEqual([(m.codigo,m.zona) for m in q.so_auxiliar],[('P01','M'),('P02','A')])
        self.assertEqual(self.juntar(quadro([('P01','A')]),quadro([('P01','A')]))[0].so_auxiliar,[])

@unittest.skipIf(cv2 is None,'precisa de requirements-bancada.txt')
class DuasCameras(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from simulator.bancada import camera_virtual,equipamentos
        cls.cv=camera_virtual
        cls.eventos,_,_=equipamentos.simular(21,4,'nenhuma')

    def ler(self,**kw):
        lidos,k=self.cv.ler(self.eventos,21,**kw)
        return [x.model_dump() for x in lidos],k

    def test_uma_camera_nao_ganha_campos(self):
        _,k=self.ler(condicoes='dificil-mao')
        self.assertFalse({'cameras','camera_1','camera_2','pulseiras_so_camera_2'}&set(k))

    def test_camera_2_igual_a_1_repete_a_leitura(self):
        """Mesma posição e lente, e a mão cobrindo igual nas duas: a junção é a leitura de uma câmera só (aceite)."""
        igual=dict(y_mm=0.0,altura_mm=1200.0,mira_y_mm=0.0,cobertura_mm=1500.0)
        for perfil in ('ideal','dificil-mao'):
            with self.subTest(perfil=perfil):
                um,k1=self.ler(condicoes=perfil)
                dois,k2=self.ler(condicoes=perfil,cameras=2,cobre_nas_duas=1.0,segunda=igual)
                self.assertTrue(all(x.pop('so_auxiliar')==[] for x in dois if x['tipo']=='quadro'))   # contrato 26
                self.assertEqual(dois,um)
                self.assertEqual((k2['pulseiras_so_camera_2'],k2['desencontros']),(0,0))
                self.assertEqual({c:k2[c] for c in self.cv.CAMPOS},{c:k1[c] for c in self.cv.CAMPOS})

    def test_resumo_de_duas_cameras(self):
        _,k=self.ler(condicoes='dificil-mao',cameras=2)
        self.assertEqual((k['cameras'],k['cobre_nas_duas'],k['segunda']),(2,self.cv.COBRE_NAS_DUAS,self.cv.SEGUNDA))
        self.assertEqual(k['imagens_lidas'],k['camera_1']['imagens_lidas']+k['camera_2']['imagens_lidas'])
        self.assertLessEqual(k['pulseiras_perdidas'],min(k['camera_1']['pulseiras_perdidas'],k['camera_2']['pulseiras_perdidas']))

    def test_opcoes_invalidas(self):
        for kw in (dict(cameras=3),dict(cameras=2,cobre_nas_duas=1.5)):
            with self.subTest(**kw), self.assertRaises(ValueError):
                self.ler(**kw)

@unittest.skipIf(cv2 is None,'precisa de requirements-bancada.txt')
class Cobertura(unittest.TestCase):
    def setUp(self):
        from simulator.bancada import cena_sintetica as cs
        self.cs=cs; self.cond=cs.perfil('dificil')
        self.objetos=[dict(tipo='pulseira',codigo=f'P{i:02d}',lugar='mao') for i in range(40)]

    def cobertas(self,camera,c,t):
        return [o.get('cobrir',0) for o in self.cs.condicionar(self.objetos,self.cond,5,t,camera,c)]

    def test_extremos(self):
        ts=range(0,200000,500)
        um=[self.cobertas(1,1.0,t) for t in ts]
        self.assertEqual([self.cobertas(2,1.0,t) for t in ts],um)   # 1: iguais
        dois=[self.cobertas(2,0.0,t) for t in ts]                    # 0: independentes
        juntas=sum(a>0 and b>0 for x,y in zip(um,dois) for a,b in zip(x,y)); n=len(ts)*40
        self.assertAlmostEqual(juntas/n,.4*.4,delta=.02)
        self.assertAlmostEqual(sum(b>0 for y in dois for b in y)/n,.4,delta=.02)   # mesma chance de cobrir na câmera 2

    def test_camera_1_nao_muda(self):
        for t in (0,500,123000):
            self.assertEqual(self.cs.condicionar(self.objetos,self.cond,5,t),self.cs.condicionar(self.objetos,self.cond,5,t,1,0.0))

    def test_inclinacao_zero_e_a_projecao_de_antes(self):
        import numpy as np
        v=self.cs.vista_padrao('apriltag_36h11'); p=np.array([[100.0,-200.0,0.0],[-300.0,250.0,190.0]])
        self.assertTrue((self.cs.Camera(v,1920,1080).projetar(p)==self.cs.Camera(v,1920,1080,inclinacao=0.0).projetar(p)).all())

if __name__=='__main__':
    unittest.main()
