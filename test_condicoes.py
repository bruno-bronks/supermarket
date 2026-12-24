"""Condições de imagem da câmera virtual (contrato 21). Os testes com imagem precisam de requirements-bancada.txt e são pulados sem ela."""
import importlib.util,io,json,socket,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from simulator.bancada import __main__ as cli,conciliacao,etapas,relatorio
from simulator.bancada.__main__ import main
from test_camera_virtual import capturar,hashes

COM_OPENCV=importlib.util.find_spec('cv2') is not None

class Comando(unittest.TestCase):
    def test_so_com_camera_virtual(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(SystemExit,'só com --camera virtual'):
                capturar(Path(d)/'x','--condicoes','sala',visitas=2)
            with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()), patch('sys.stderr',io.StringIO()):
                capturar(Path(d)/'x','--camera','virtual','--condicoes','nublado',visitas=2)
            self.assertFalse((Path(d)/'x').exists())

@unittest.skipUnless(COM_OPENCV,'sem requirements-bancada.txt')
class Imagem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from simulator.bancada import cena_sintetica as cs,marcadores as mk
        cls.cs,cls.mk=cs,mk
        cls.vista=cs.vista_padrao(mk.FAMILIA); cls.camera=cs.Camera(cls.vista,1920,1080)

    def desenhar(self,objetos,nome,brilho=1.0,i=0):
        return self.cs.desenhar(self.camera,objetos,i,self.cs.perfil(nome),brilho).astype(float)

    def mao(self,**extra):
        return dict(numero=7,x=0.0,y=150.0,z=180.0,lado=40.0,tipo='pulseira',codigo='P07',lugar='mao')|extra

    def test_perfis(self):
        cs=self.cs
        self.assertEqual(cli.PERFIS,cs.PERFIS)
        self.assertIsNone(cs.perfil('ideal'))
        for grupo,chaves in cs.GRUPOS.items():
            p=cs.perfil(f'dificil-{grupo}')
            self.assertEqual({k for k in p if p[k]!=cs.NEUTRO[k]},set(chaves),grupo)
        for nome in ('nublado','sala-luz','dificil-cor'):
            with self.assertRaisesRegex(ValueError,'desconhecidas'):
                cs.perfil(nome)
        self.assertTrue((self.cs.desenhar(self.camera,[self.mao()],3)==self.cs.desenhar(self.camera,[self.mao()],3,None,1.0)).all())

    def test_luz(self):
        ideal,luz=self.desenhar([],'ideal'),self.desenhar([],'dificil-luz')
        razao=lambda x,y:luz[y-5:y+5,x-5:x+5].mean()/ideal[y-5:y+5,x-5:x+5].mean()
        lado=self.cs.CONDICOES['dificil']['lado']
        self.assertAlmostEqual(razao(1910,540)/razao(10,540),(1+lado)/(1-lado),delta=.1)   # a vinheta é igual dos dois lados
        self.assertAlmostEqual(razao(960,540),1,delta=.02)
        self.assertLess(razao(1910,10),razao(1910,540))   # canto mais escuro que a borda
        metade=self.desenhar([],'dificil-luz',brilho=.5)
        self.assertAlmostEqual(metade[500:580,900:1020].mean()/luz[500:580,900:1020].mean(),.5,delta=.03)

    def test_sombra(self):
        ideal,sombra=self.desenhar([self.mao()],'ideal'),self.desenhar([self.mao()],'dificil-sombra')
        x,y=self.camera.projetar(self.cs.cantos_3d(0,150,180,1)).mean(0).round().astype(int)
        perto=lambda a:a[y-60:y+60,x-60:x+60].mean()
        self.assertAlmostEqual(perto(sombra)/perto(ideal),1-self.cs.CONDICOES['dificil']['sombra'],delta=.1)
        self.assertTrue((sombra[:200]==ideal[:200]).all())   # longe da mão, nada muda

    def test_mao_cobrindo(self):
        c=self.cs.perfil('dificil-mao'); emb=self.mao(tipo='embalagem',codigo='E9',lugar='mao')
        sorteios=[self.cs.condicionar([self.mao(),emb],c,5,t) for t in range(0,500*400,500)]
        cobertas=[s[0]['cobrir'] for s in sorteios if 'cobrir' in s[0]]
        self.assertAlmostEqual(len(cobertas)/len(sorteios),c['cobrir'][0],delta=.07)
        self.assertTrue(all(.1<=f<=.6 and abs(f*20-round(f*20))<1e-9 for f in cobertas))
        self.assertFalse(any('cobrir' in s[1] for s in sorteios))
        self.assertEqual(self.cs.condicionar([self.mao()],c,5,1200),self.cs.condicionar([self.mao()],c,5,1499))   # mesmo meio segundo
        coberta=next(s[0] for s in sorteios if s[0].get('cobrir',0)>=.4)
        self.assertFalse((self.desenhar([coberta],'dificil-mao')==self.desenhar([self.mao()],'dificil-mao')).all())

    def test_reflexo(self):
        c=self.cs.perfil('dificil-reflexo')
        embalagens=[dict(numero=9,x=0.0,y=-200.0,z=0.0,lado=50.0,tipo='embalagem',codigo=f'E{n}',lugar='prateleira') for n in range(300)]
        a,b=self.cs.condicionar(embalagens,c,5,0),self.cs.condicionar(embalagens,c,5,600000)
        self.assertEqual(a,b)   # a lâmpada não se move
        com=[o for o in a if 'reflexo' in o]
        self.assertAlmostEqual(len(com)/len(a),c['reflexo'][0],delta=.08)
        self.assertTrue(all(o['reflexo'][0]<=c['reflexo'][1] for o in com))
        self.assertFalse(any('reflexo' in o for o in self.cs.condicionar([self.mao()],c,5,0)))
        o=com[0]|dict(reflexo=(.3,.5,.5)); img=self.desenhar([o],'dificil-reflexo')
        x,y=self.camera.projetar(self.cs.cantos_3d(0,-200,0,1)).mean(0).round().astype(int)
        self.assertGreaterEqual(img[y-2:y+3,x-2:x+3].min(),240)

    def test_impressao_e_ruido(self):
        o=self.mao(z=0.0)
        x,y=self.camera.projetar(self.cs.cantos_3d(0,150,0,1)).mean(0).round().astype(int)
        trecho=lambda a:a[y-25:y+25,x-25:x+25]
        self.assertLess(trecho(self.desenhar([o],'dificil-impressao')).std(),.65*trecho(self.desenhar([o],'ideal')).std())
        fundo=lambda nome:self.desenhar([],nome)[400:600,800:1100]
        ideal,ruido=fundo('ideal'),fundo('dificil-ruido')
        self.assertAlmostEqual((ruido-ideal).std(),10-3,delta=.7)   # o mesmo ruído, ampliado de 3 para 10

    def test_lente(self):
        mx,my=self.cs._mapa_lente(1920,1080,-.12)
        desvio=lambda x,y:((mx[y,x]-x)**2+(my[y,x]-y)**2)**.5
        self.assertLess(desvio(960,540),.01)
        self.assertGreater(desvio(1900,1060),5*desvio(1200,700))
        self.assertGreater(mx[540,1800],1800)   # barril: o que aparece na borda vem de mais longe do centro

@unittest.skipUnless(COM_OPENCV,'sem requirements-bancada.txt')
class Captura(unittest.TestCase):
    def test_ideal_como_antes_e_sala_repetivel(self):
        def recusar(*a,**k):
            raise AssertionError('tentou conectar')
        with tempfile.TemporaryDirectory() as d:
            capturar(Path(d)/'antes','--camera','virtual',semente=4,visitas=3)
            capturar(Path(d)/'ideal','--camera','virtual','--condicoes','ideal',semente=4,visitas=3)
            self.assertEqual(hashes(Path(d)/'antes'),hashes(Path(d)/'ideal'))
            self.assertNotIn('condicoes',json.loads((Path(d)/'ideal'/'captura.json').read_text(encoding='utf8'))['camera'])
            with patch.object(socket,'socket',recusar):
                saidas=[capturar(Path(d)/f'sala{n}','--camera','virtual','--condicoes','sala',semente=4,visitas=3) for n in (1,2)]
            self.assertEqual(hashes(Path(d)/'sala1'),hashes(Path(d)/'sala2'))
            self.assertEqual(sorted(hashes(Path(d)/'sala1')),sorted(hashes(Path(d)/'antes')))   # nenhum arquivo novo
            k=json.loads((Path(d)/'sala1'/'captura.json').read_text(encoding='utf8'))['camera']
            self.assertEqual(k['condicoes'],'sala'); self.assertIn(f"condições sala, {k['codigos_errados']} códigos errados",saidas[0])
            self.assertGreater(k['quadros_diferentes'],0)
            p=Path(d)/'sala1'
            for x in etapas.etapa_conciliar(p)['divergencias']:
                etapas.etapa_conciliar(p,conciliacao.Decisao(id=x['id'],escolha='1' if x['anotador_1'] else '2'))
            etapas.etapa_prever(p,'nova')
            texto=relatorio.uma_avaliacao(etapas.etapa_avaliar(p)[1])
            self.assertIn(f"Condições da imagem: sala; {k['codigos_errados']} códigos lidos que não estavam na cena.",texto)

    def test_ensaio_do_leitor(self):
        from simulator.bancada import marcadores_ensaio as me
        with patch.object(me,'LADOS_CONDICOES',(40,)), patch.object(me,'EXPOSICOES_CONDICOES',(0,)), patch.object(me,'IMAGENS_CONDICOES',1), tempfile.TemporaryDirectory() as d:
            with redirect_stdout(io.StringIO()):
                main(['marcadores','ensaio','--pasta',str(Path(d)/'m'),'--semente','11','--condicoes','ideal,dificil-reflexo'])
            s=json.loads((Path(d)/'m'/'condicoes.json').read_text(encoding='utf8'))
            self.assertEqual(list(s['perfis']),['ideal','dificil-reflexo'])
            ideal={x['tipo']:x for x in s['perfis']['ideal']}
            self.assertEqual(ideal['pulseira']['certos'],ideal['pulseira']['colocados'])
            self.assertIn('| `dificil-reflexo` |',(Path(d)/'m'/'condicoes.md').read_text(encoding='utf8'))
            self.assertEqual(sorted(x.name for x in (Path(d)/'m').iterdir()),['condicoes.json','condicoes.md'])
            with self.assertRaisesRegex(SystemExit,'desconhecidas'):
                main(['marcadores','ensaio','--pasta',str(Path(d)/'m'),'--condicoes','nublado'])

if __name__=='__main__':
    unittest.main()
