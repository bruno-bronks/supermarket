"""Leitor de marcadores (contrato 18). Os testes com imagem precisam de requirements-bancada.txt e são pulados sem ela."""
import importlib.util,io,os,socket,subprocess,sys,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from pydantic import ValidationError
from simulator.bancada.modelos import Ancora,MarcaEmbalagem,MarcaPulseira,Ponto,Quadro,Retangulo,Tabela,Vista

COM_OPENCV=importlib.util.find_spec('cv2') is not None
if COM_OPENCV:
    import cv2
    import numpy as np
    from simulator.bancada import cena_sintetica as cs,equipamentos,marcadores as mk,marcadores_ensaio as me
    from simulator.bancada.campanha import NOMINAL
    from simulator.bancada.__main__ import main

F='apriltag_36h11'

class Formatos(unittest.TestCase):
    def vista(self,**mudar):
        base=dict(familia=F,altura_camera_mm=1200,camera_sobre=Ponto(x=0,y=0),
                  ancoras=[Ancora(numero=i,centro=Ponto(x=x,y=y)) for i,(x,y) in enumerate(((0,0),(10,0),(10,10),(0,10)))],
                  lado_ancora_mm=60,lado_embalagem_mm=50,lado_pulseira_mm=40,
                  zonas={'A':dict(alcance=Retangulo(x0=0,x1=1,y0=0,y1=1),prateleira=Retangulo(x0=0,x1=1,y0=0,y1=1))})
        return Vista(**base|mudar)

    def test_vista(self):
        self.assertEqual(self.vista().altura_mao_mm,75)
        with self.assertRaisesRegex(ValidationError,'números distintos'):
            self.vista(ancoras=[Ancora(numero=1,centro=Ponto(x=i,y=0)) for i in range(4)])
        with self.assertRaisesRegex(ValidationError,'abaixo da câmera'):
            self.vista(altura_mao_mm=900,altura_camera_mm=800)
        with self.assertRaisesRegex(ValidationError,'x0 < x1'):
            Retangulo(x0=5,x1=1,y0=0,y1=1)
        with self.assertRaises(ValidationError):
            self.vista(ancoras=[Ancora(numero=i,centro=Ponto(x=i,y=0)) for i in range(3)])

    def test_tabela(self):
        with self.assertRaisesRegex(ValidationError,'duas vezes'):
            Tabela(familia=F,embalagens={'E1':5},pulseiras={'P1':5})
        with self.assertRaisesRegex(ValidationError,'negativo'):
            Tabela(familia=F,embalagens={'E1':-1},pulseiras={})
        # JSON vindo de arquivo: chaves texto, números inteiros.
        t=Tabela.model_validate_json('{"familia":"aruco_4x4_250","embalagens":{"E00001":44},"pulseiras":{"P01":4}}')
        self.assertEqual(t.embalagens['E00001'],44)

    def test_sem_opencv(self):
        """O comando explica o que falta, e o resto da bancada importa sem a dependência."""
        codigo=("import sys; sys.modules['cv2']=None\n"
                "from simulator.bancada.__main__ import main\n"
                "from simulator.bancada import captura,equipamentos\n"
                "main(['marcadores','ensaio','--pasta',sys.argv[1]])")
        with tempfile.TemporaryDirectory() as d:
            r=subprocess.run([sys.executable,'-c',codigo,str(Path(d)/'x')],capture_output=True,text=True,encoding='utf8',env=os.environ|dict(PYTHONUTF8='1'))
        self.assertEqual(r.returncode,1)
        self.assertIn('requirements-bancada.txt',r.stderr)

@unittest.skipUnless(COM_OPENCV,'sem requirements-bancada.txt')
class Leitura(unittest.TestCase):
    def preparar(self,embalagens=('E1','E2'),pulseiras=('P1',),largura=1920,altura=1080):
        vista=cs.vista_padrao(F,largura); camera=cs.Camera(vista,largura,altura)
        tabela=mk.montar_tabela(F,embalagens,pulseiras)
        leitor=mk.Leitor(vista,tabela); leitor.calibrar(cs.desenhar(camera,[]))
        return vista,camera,tabela,leitor

    def test_lugar_e_zona(self):
        vista,camera,tabela,leitor=self.preparar(('E1','E2','E3'),('P1',))
        n=lambda c:tabela.embalagens.get(c) or tabela.pulseiras[c]
        obj=[dict(numero=n('E1'),x=-400,y=-200,z=0,lado=50),                  # parada na prateleira de A
             dict(numero=n('E2'),x=0,y=-200,z=150,lado=50,inclinacao=.4),     # levantada sobre a prateleira de M
             dict(numero=n('E3'),x=400,y=150,z=0,lado=50),                    # fora da prateleira de B, na altura dela
             # Pulseira alta perto da borda: sem descontar a altura, pareceria estar em B.
             dict(numero=n('P1'),x=180,y=150,z=220,lado=40)]
        q=leitor.ler(cs.desenhar(camera,obj),5)
        self.assertEqual(q,Quadro(tipo='quadro',t_ms=5,embalagens=[MarcaEmbalagem(codigo='E1',zona='A',lugar='prateleira'),
                         MarcaEmbalagem(codigo='E2',zona='M',lugar='mao'),MarcaEmbalagem(codigo='E3',zona='B',lugar='mao')],
                         pulseiras=[MarcaPulseira(codigo='P1',zona='M')]))
        cantos=dict(mk.detectar(leitor.det,cs.desenhar(camera,obj[3:])))[n('P1')]
        x,y,altura,_=leitor.situar(cantos,vista.lado_pulseira_mm)
        self.assertAlmostEqual(altura,220,delta=15)
        self.assertAlmostEqual(x,180,delta=10)

    def test_quadros_do_simulador(self):
        e,_,_=equipamentos.simular(3,4)
        quadros=[x for x in e if x.tipo=='quadro' and x.embalagens and x.pulseiras][:25:5]
        self.assertTrue(quadros)
        codigos=sorted({m.codigo for x in e if x.tipo=='quadro' for m in x.embalagens})
        vista,camera,tabela,leitor=self.preparar(codigos,[f'P{i:02d}' for i in range(41)])
        canon=lambda q:(sorted(m.model_dump().items() for m in q.embalagens),sorted(m.model_dump().items() for m in q.pulseiras))
        for i,q in enumerate(quadros):
            obj,sem_vaga=cs.leiaute(q,vista,tabela)
            self.assertEqual(sem_vaga,0)
            self.assertEqual(canon(leitor.ler(cs.desenhar(camera,obj,i),q.t_ms)),canon(q))

    def test_ancoras_e_desconhecidos(self):
        vista,camera,tabela,leitor=self.preparar()
        img=cs.desenhar(camera,[dict(numero=200,x=0,y=-200,z=0,lado=50)])
        self.assertEqual(leitor.ler(img,0).embalagens,[])
        self.assertEqual(leitor.desconhecidos,1)
        # Sem âncoras visíveis: não entrega, mas também não trava.
        vazia=np.full_like(img,150)
        self.assertIsNone(leitor.ler(vazia,0)); self.assertEqual(leitor.aviso,'âncoras cobertas')
        self.assertIsNotNone(leitor.ler(img,0))
        with self.assertRaisesRegex(ValueError,'Âncoras não vistas'):
            leitor.calibrar(vazia)
        with self.assertRaisesRegex(RuntimeError,'Calibre'):
            mk.Leitor(vista,tabela).ler(img,0)

    def test_camera_mexida(self):
        m=me.mexida(F)
        self.assertEqual({k:m[k] for k in ('dentro_le','fora_para','continua_parado','recalibrado_le')},
                         dict(dentro_le=True,fora_para=True,continua_parado=True,recalibrado_le=True))
        self.assertTrue(m['aviso'].startswith('câmera fora do lugar'))

    def test_tabela_e_campanha(self):
        vista=cs.vista_padrao(F)
        with self.assertRaisesRegex(ValueError,'é de'):
            mk.Leitor(vista,mk.montar_tabela('aruco_4x4_250',['E1'],[]))
        with self.assertRaisesRegex(ValueError,'âncora'):
            mk.Leitor(vista,Tabela(familia=F,embalagens={'E1':2},pulseiras={}))
        with self.assertRaisesRegex(ValueError,'só 587'):
            mk.Leitor(vista,Tabela(familia=F,embalagens={'E1':600},pulseiras={}))
        with self.assertRaisesRegex(ValueError,'só 250'):
            mk.montar_tabela('aruco_4x4_250',[f'E{i}' for i in range(300)],[])
        t=mk.montar_tabela(F,['E1','E2'],['P1'])
        self.assertEqual((t.pulseiras,t.embalagens),({'P1':4},{'E1':5,'E2':6}))
        c=NOMINAL.model_copy(update=dict(marcadores={'E1':'cafe','E9':'arroz'}))
        self.assertEqual(mk.conferir_tabela(t,c),['Na campanha, sem marcador impresso: E9','Impressos, sem produto na campanha: E2'])
        self.assertEqual(mk.conferir_tabela(mk.montar_tabela(F,['E1','E9'],[]),c),[])

    def test_sem_imagem_guardada_nem_rede(self):
        """D76: ler não grava arquivo nem abre conexão."""
        vista,camera,tabela,leitor=self.preparar()
        imgs=[cs.desenhar(camera,[dict(numero=tabela.embalagens['E1'],x=-400,y=-200,z=0,lado=50)],i) for i in range(3)]
        def recusar(*a,**k):
            raise AssertionError('tentou gravar ou conectar')
        with tempfile.TemporaryDirectory() as d:
            antes=os.getcwd(); os.chdir(d)
            try:
                with patch.object(socket,'socket',recusar),patch.object(cv2,'imwrite',recusar),patch.object(cv2,'VideoWriter',recusar):
                    for i,img in enumerate(imgs):
                        self.assertEqual(len(leitor.ler(img,i).embalagens),1)
                self.assertEqual(os.listdir(d),[])
            finally:
                os.chdir(antes)

    def test_escolher(self):
        linha=lambda t,certos,errados=0,b=0:dict(tamanho=t,borrao=b,colocados=100,certos=certos,errados=errados,perdidos=100-certos)
        a=[linha(10,50),linha(12,99),linha(14,100)]; b=[linha(10,99),linha(12,100),linha(14,100)]
        self.assertEqual(me.minimo(a,0),12)
        self.assertEqual(me.minimo([linha(10,99),linha(12,90),linha(14,100)],0),14)   # precisa valer para todos os maiores
        self.assertEqual(me.escolher(dict(apriltag_36h11=a,aruco_4x4_250=b)),'aruco_4x4_250')
        self.assertEqual(me.escolher(dict(apriltag_36h11=a,aruco_4x4_250=b+[linha(16,100,1)])),'apriltag_36h11')
        self.assertEqual(me.escolher(dict(apriltag_36h11=b,aruco_4x4_250=b)),'apriltag_36h11')
        self.assertIsNone(me.escolher(dict(apriltag_36h11=[linha(10,99,1)],aruco_4x4_250=[linha(10,99,2)])))

@unittest.skipUnless(COM_OPENCV,'sem requirements-bancada.txt')
class Cadeia(unittest.TestCase):
    def test_igual_com_marcadores_grandes(self):
        for falha in ('nenhuma','troca'):
            r=me.cadeia(F,semente=5,visitas=3,falha=falha)
            self.assertTrue(me._igual(r),falha)
            self.assertEqual((r['sem_vaga'],r['nulos'],r['desconhecidos']),(0,0,0))
            self.assertLess(r['imagens_lidas'],r['quadros'])

    def test_marcador_ilegivel_vai_para_revisao(self):
        r=me.cadeia(F,semente=5,visitas=3,lados=dict(embalagem=8,pulseira=8))
        base,lido=me.medir(r,'base'),me.medir(r,'lido')
        self.assertGreater(base['certa'],0)
        self.assertEqual(lido['errada'],0)
        self.assertLess(lido['certa'],base['certa'])

@unittest.skipUnless(COM_OPENCV,'sem requirements-bancada.txt')
class Ficha(unittest.TestCase):
    def test_ficha_e_comando(self):
        with tempfile.TemporaryDirectory() as d:
            pasta=Path(d)/'ficha'
            with redirect_stdout(io.StringIO()) as saida:
                main(['marcadores','ficha','--pasta',str(pasta),'--embalagens','3','--pulseiras','2'])
            self.assertIn('vista fictícia',saida.getvalue())
            nomes=sorted(p.name for p in pasta.iterdir())
            self.assertEqual(nomes[-2:],['tabela.json','vista.json']); self.assertTrue(all(x.startswith('ficha-') for x in nomes[:-2]))
            t=Tabela.model_validate_json((pasta/'tabela.json').read_text(encoding='utf8'))
            self.assertEqual((t.pulseiras,t.embalagens),({'P01':4,'P02':5},{'E00001':6,'E00002':7,'E00003':8}))
            folhas=[cv2.imread(str(pasta/x),cv2.IMREAD_GRAYSCALE) for x in nomes[:-2]]
            self.assertEqual({f.shape for f in folhas},{(3508,2480)})
            achados=[x for f in folhas for x in mk.detectar(mk.detector(F),f)]
            numeros=sorted(n for n,_ in achados)
            # Quatro âncoras, três cópias de cada pulseira e duas de cada embalagem (D74).
            self.assertEqual(numeros,[0,1,2,3,4,4,4,5,5,5,6,6,7,7,8,8])
            lados={n:float(np.linalg.norm(c[1]-c[0])) for n,c in achados}
            self.assertAlmostEqual(lados[4],40/25.4*300,delta=3)
            self.assertAlmostEqual(lados[6],50/25.4*300,delta=3)
            with self.assertRaisesRegex(SystemExit,'já existe'):
                main(['marcadores','ficha','--pasta',str(pasta)])
            c=Path(d)/'campanha.json'
            c.write_text(NOMINAL.model_copy(update=dict(marcadores={'X1':'cafe'})).model_dump_json(),encoding='utf8')
            with redirect_stdout(io.StringIO()):
                main(['marcadores','ficha','--pasta',str(Path(d)/'outra'),'--campanha',str(c)])
            self.assertEqual(Tabela.model_validate_json((Path(d)/'outra'/'tabela.json').read_text(encoding='utf8')).embalagens,{'X1':44})
            with self.assertRaisesRegex(SystemExit,'é de'):
                main(['marcadores','ficha','--pasta',str(Path(d)/'terceira'),'--familia','aruco_4x4_250','--vista',str(pasta/'vista.json')])

if __name__=='__main__':
    unittest.main()
