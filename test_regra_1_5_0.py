"""Regra 1.5.0: o freio da câmera desde a primeira observação. Contrato em docs/twin/23-contrato-regra-1.5.0.md.

Desde a 1.6.0, a 1.5.0 é a anterior de comparação, e estes casos a chamam explicitamente; a 1.6.0 está em test_regra_1_6_0.py."""
import unittest
from simulator.bancada import etapas,fusao
from simulator.bancada.campanha import FREIO_CAMERA,FREIO_CAMERA_1_4_0,NOMINAL
from test_regra_1_4_0 import MIN,Regra as Base,gesto

class Regra(Base):
    """Os casos da 1.4.0 com a regra nova: limite, janela, passado, oclusão e histórico saem iguais (herdados); o mínimo muda (abaixo)."""
    def prever(self,os,correcoes=fusao.ANTERIORES['1.5.0'],campanha=NOMINAL):
        return super().prever(os,correcoes,campanha)

    def test_poucas_observacoes(self):
        """D109: no começo da sessão, um gesto sem pulseira já trava; sem gesto perdido, nada muda."""
        for n in (1,3,7):
            p=self.alvo(self.historia(n,1))
            self.assertEqual((p.status,p.motivos,p.rastro),('revisao',[fusao.CAMERA_PERDENDO],'r1'),n)
        self.assertEqual(self.alvo(self.historia(7,1),correcoes=fusao.ANTERIORES['1.4.0']).status,'hipotese')
        for n in (0,1,7):
            self.assertEqual(self.alvo(self.historia(n,0)).status,'hipotese',n)

    def test_campanha_troca_os_valores(self):
        """D111: um mínimo gravado na campanha vale em todas as versões."""
        h=self.historia(7,1)
        oito=NOMINAL.model_copy(update=dict(freio_camera=FREIO_CAMERA_1_4_0))
        self.assertEqual(self.alvo(h,campanha=oito).status,'hipotese')
        um=NOMINAL.model_copy(update=dict(freio_camera=FREIO_CAMERA))
        self.assertEqual(self.alvo(h,correcoes=fusao.ANTERIORES['1.4.0'],campanha=um).status,'revisao')
        self.assertEqual((FREIO_CAMERA.janela_ms,FREIO_CAMERA.minimo,FREIO_CAMERA.limite),(600000,1,.02))

    def test_futuro_no_comeco(self):
        """Um gesto perdido depois do instante da hipótese não a leva à revisão, mesmo sem histórico."""
        self.assertEqual(self.alvo([],[gesto(20*MIN+1000,perdido=True)]).status,'hipotese')

    def test_versoes(self):
        """D110: a 1.4.0 continua disponível; as três conferências da câmera são exclusivas. Versões em test_regra_1_6_0 (contrato 26)."""
        self.assertTrue({'1.3.0','1.4.0','1.5.0'}<=set(etapas.REGRAS))
        h=self.historia(3,1)
        for outra in ('camera-1.3.0','camera-1.4.0'):
            with self.assertRaisesRegex(ValueError,'Duas conferências'):
                self.prever(h,(*fusao.ANTERIORES['1.5.0'],outra))

del Base   # não roda os casos da 1.4.0 duas vezes

if __name__=='__main__':
    unittest.main()
