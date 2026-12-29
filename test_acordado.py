"""Contrato 24, D119: o utilitário que mantém o Windows acordado nas rodadas longas. O pedido ao Windows é simulado."""
import os,sys,unittest
import acordado

class Kernel:
    def __init__(self,aceita=True):
        self.pedidos,self.aceita=[],aceita
    def SetThreadExecutionState(self,estado):
        self.pedidos.append(estado); return 0x80000000 if self.aceita else 0

class Acordado(unittest.TestCase):
    def test_pede_e_devolve(self):
        k=Kernel()
        with acordado.acordado(k) as pedido:
            self.assertTrue(pedido)
            self.assertEqual(k.pedidos,[acordado.ES_CONTINUOUS|acordado.ES_SYSTEM_REQUIRED|acordado.ES_DISPLAY_REQUIRED])
        self.assertEqual(k.pedidos[-1],acordado.ES_CONTINUOUS)

    def test_devolve_mesmo_com_erro(self):
        k=Kernel()
        with self.assertRaises(RuntimeError):
            with acordado.acordado(k):
                raise RuntimeError('falhou')
        self.assertEqual(k.pedidos[-1],acordado.ES_CONTINUOUS)

    def test_recusado_ou_fora_do_windows(self):
        k=Kernel(aceita=False)
        with acordado.acordado(k) as pedido:
            self.assertFalse(pedido)
        self.assertEqual(len(k.pedidos),1)   # nada a devolver
        with acordado.acordado(None) as pedido:
            self.assertFalse(pedido)

    def test_comando_devolve_o_codigo_dele(self):
        k=Kernel(); vistos=[]
        def rodar(argv):
            vistos.append((argv,list(k.pedidos))); return 3
        self.assertEqual(acordado.main(['--',sys.executable,'x.py'],k,rodar),3)
        self.assertEqual(vistos,[([os.path.abspath(sys.executable),'x.py'],[acordado.ACORDADO])])   # o comando roda com o pedido feito
        self.assertEqual(k.pedidos[-1],acordado.ES_CONTINUOUS)

    def test_caminho_relativo_com_barras(self):
        # Como em `acordado.py -- .venv/Scripts/python.exe ...`: o programa é achado a partir da pasta atual.
        relativo=os.path.relpath(sys.executable).replace(os.sep,'/')
        self.assertEqual(acordado.localizar(relativo),os.path.abspath(sys.executable))
        self.assertEqual(acordado.main(['--',relativo,'-c','import sys; sys.exit(4)'],None),4)

    def test_programa_inexistente(self):
        k=Kernel(); vistos=[]
        self.assertEqual(acordado.main(['--','nao-existe-este-programa'],k,vistos.append),127)
        self.assertEqual((vistos,k.pedidos),([],[]))   # nada roda e nada é pedido

    def test_sem_comando(self):
        self.assertEqual(acordado.main([],Kernel(),lambda a:0),2)
        self.assertEqual(acordado.main(['--'],Kernel(),lambda a:0),2)

    def test_comando_de_verdade(self):
        # Um processo filho real, sem pedido ao Windows: o código de saída passa adiante.
        self.assertEqual(acordado.main(['--',sys.executable,'-c','import sys; sys.exit(5)'],None),5)

if __name__=='__main__':
    unittest.main()
