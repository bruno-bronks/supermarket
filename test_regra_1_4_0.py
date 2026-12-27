"""Regra 1.4.0: o freio da câmera com o limite de 2%. Contrato em docs/twin/22-contrato-regra-1.4.0.md.

Desde a 1.5.0, a 1.4.0 é a anterior de comparação, e estes casos a chamam explicitamente; a 1.5.0 está em test_regra_1_5_0.py."""
import unittest
from simulator.bancada import etapas,fusao
from simulator.bancada.campanha import FREIO_CAMERA_1_3_0,FREIO_CAMERA_1_4_0,NOMINAL,FreioCamera
from test_freio_camera import MIN,Regra as Base,gesto

class Regra(Base):
    """Os mesmos casos da 1.3.0, com a regra nova: os que não dependem do limite saem iguais (herdados), e os de limite mudam (abaixo)."""
    def prever(self,os,correcoes=fusao.ANTERIORES['1.4.0'],campanha=NOMINAL):
        return super().prever(os,correcoes,campanha)

    def test_abaixo_e_acima_do_limite(self):
        """D103: com até 49 observações na janela, um gesto sem pulseira já passa de 2%."""
        for n in (8,20,49):
            p=self.alvo(self.historia(n,1))
            self.assertEqual((p.status,p.motivos,p.rastro),('revisao',[fusao.CAMERA_PERDENDO],'r1'),n)
        cinquenta=lambda k:[gesto(20*MIN-5000-i*10000,perdido=i<k) for i in range(50)]   # todos dentro dos 10 min
        self.assertEqual(self.alvo(cinquenta(1)).status,'hipotese')   # 2% exatos: não passa do limite
        self.assertEqual(self.alvo(cinquenta(2)).status,'revisao')
        self.assertEqual(self.alvo(self.historia(20,0)).status,'hipotese')   # câmera boa: nada muda

    def test_poucas_observacoes(self):
        self.assertEqual(self.alvo(self.historia(7,1)).status,'hipotese')
        self.assertEqual(self.alvo(self.historia(8,1)).status,'revisao')

    def test_campanha_troca_os_valores(self):
        """D105: um limite gravado na campanha vale nas duas versões."""
        h=self.historia(20,1)
        cinco=NOMINAL.model_copy(update=dict(freio_camera=FREIO_CAMERA_1_3_0))
        self.assertEqual(self.alvo(h,campanha=cinco).status,'hipotese')
        dois=NOMINAL.model_copy(update=dict(freio_camera=FreioCamera(janela_ms=600000,minimo=8,limite=.02)))
        self.assertEqual(self.alvo(h,correcoes=fusao.ANTERIORES['1.3.0'],campanha=dois).status,'revisao')
        self.assertEqual((FREIO_CAMERA_1_4_0.janela_ms,FREIO_CAMERA_1_4_0.minimo,FREIO_CAMERA_1_4_0.limite),(600000,8,.02))

    def test_versoes(self):
        """D104: com 5%, a 1.3.0 não trava com um gesto em 20; a 1.4.0 trava."""
        h=self.historia(20,1)
        self.assertEqual(self.alvo(h,correcoes=fusao.ANTERIORES['1.3.0']).status,'hipotese')
        self.assertEqual(self.alvo(h).status,'revisao')
        self.assertIn('1.3.0',etapas.REGRAS)
        with self.assertRaisesRegex(ValueError,'Duas conferências'):
            self.prever(h,(*fusao.ANTERIORES['1.4.0'],'camera-1.3.0'))
        with self.assertRaisesRegex(ValueError,'desconhecida'):
            self.prever(h,('ganho','saida','camera-1.2.0'))

del Base   # não roda os casos da 1.3.0 duas vezes

if __name__=='__main__':
    unittest.main()
