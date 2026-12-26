"""Regra 1.3.0: câmera perdendo pulseiras. Contrato em docs/twin/20-contrato-regra-1.3.0.md.

Os casos de limite usam a 1.3.0, com 5%; a 1.4.0, com 2%, está em test_regra_1_4_0.py."""
import io,json,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from simulator.bancada import captura,equipamentos,etapas,fusao
from simulator.bancada.__main__ import main
from simulator.bancada.campanha import FREIO_CAMERA,FREIO_CAMERA_1_3_0,NOMINAL,Campanha,FreioCamera
from test_fusao import obs,sai

MIN=60000
def gesto(t,perdido=False,oclusao=False):
    """Gesto de outra visita, com ou sem pulseira lida. Vai à revisão pela regra de sempre quando não há pulseira."""
    return obs(t,'B',None if perdido else 'r9','pegar','arroz',pessoas=0 if perdido else 1,oclusao=oclusao)

class Regra(unittest.TestCase):
    def prever(self,os,correcoes=fusao.ANTERIORES['1.3.0'],campanha=NOMINAL):
        return {p.id:p for p in fusao.prever(os,[sai(10**8,'r1','r1'),sai(10**8,'r9','r9')],correcoes,campanha=campanha)}

    def alvo(self,antes,depois=(),**kw):
        o=obs(20*MIN,'A','r1','pegar','cafe')
        return self.prever([*antes,o,*depois],**kw)[o.id]

    def historia(self,n,perdidos,fim=20*MIN-5000):
        """n gestos nos minutos anteriores ao alvo, os primeiros `perdidos` sem pulseira."""
        return [gesto(fim-i*20000,perdido=i<perdidos) for i in range(n)]

    def test_abaixo_e_acima_do_limite(self):
        self.assertEqual(self.alvo(self.historia(20,1)).status,'hipotese')   # 5%: não passa do limite
        p=self.alvo(self.historia(20,2))                                      # 10%
        self.assertEqual((p.status,p.motivos,p.rastro),('revisao',[fusao.CAMERA_PERDENDO],'r1'))   # nunca muda quem estava

    def test_poucas_observacoes(self):
        self.assertEqual(self.alvo(self.historia(7,7)).status,'hipotese')
        self.assertEqual(self.alvo(self.historia(8,8)).status,'revisao')

    def test_so_oclusao_nao_conta(self):
        antes=[gesto(20*MIN-5000-i*20000,perdido=True,oclusao=True) for i in range(20)]
        self.assertEqual(self.alvo(antes).status,'hipotese')
        self.assertEqual(self.alvo(antes+self.historia(8,0,20*MIN-1000)).status,'hipotese')   # só os 8 sem oclusão contam

    def test_so_o_passado_dentro_da_janela(self):
        bom=self.historia(20,0)
        self.assertEqual(self.alvo(bom,[gesto(20*MIN+1000+i*1000,perdido=True) for i in range(20)]).status,'hipotese')
        velhos=[gesto(20*MIN-11*MIN-i*1000,perdido=True) for i in range(20)]   # mais de 10 min antes
        self.assertEqual(self.alvo(velhos+bom).status,'hipotese')
        # Pronta só depois do instante do alvo: não conta, mesmo tendo começado antes.
        tarde=[o.model_copy(update=dict(disponivel_ms=20*MIN+1)) for o in self.historia(20,20,20*MIN-100)]
        self.assertEqual(self.alvo(tarde+bom).status,'hipotese')

    def test_campanha_troca_os_valores(self):
        frouxa=NOMINAL.model_copy(update=dict(freio_camera=FreioCamera(janela_ms=600000,minimo=8,limite=.5)))
        self.assertEqual(self.alvo(self.historia(20,5),campanha=frouxa).status,'hipotese')
        self.assertEqual(self.alvo(self.historia(20,5)).status,'revisao')
        self.assertEqual((FREIO_CAMERA_1_3_0.janela_ms,FREIO_CAMERA_1_3_0.minimo,FREIO_CAMERA_1_3_0.limite),(600000,8,.05))

    def test_regras_anteriores_ignoram(self):
        for v in (fusao.ANTERIORES['1.1.0'],fusao.ANTERIORES['1.2.0']):
            self.assertEqual(self.alvo(self.historia(20,20),correcoes=v).status,'hipotese')

    def test_historico_fica_em_duvida(self):
        """D90: a devolução do que foi revisto por este motivo não vira "devolução sem retirada"."""
        pegou=obs(20*MIN,'A','r1','pegar','cafe'); devolveu=obs(40*MIN,'A','r1','devolver','cafe')
        p=self.prever([*self.historia(20,20),pegou,*self.historia(20,0,40*MIN-5000),devolveu])
        self.assertEqual(p[pegou.id].motivos,[fusao.CAMERA_PERDENDO])
        self.assertEqual((p[devolveu.id].status,p[devolveu.id].motivos),('hipotese',[]))
        m=fusao.medir_camera([*self.historia(20,20),pegou],list(p.values()))
        self.assertEqual(m,dict(gestos=21,sem_pulseira=20,revisadas=1))

class Bancada(unittest.TestCase):
    def test_camera_boa_igual_a_anterior(self):
        """Sem câmera virtual, a câmera do simulador não perde pulseira: a regra nova e a anterior dão as mesmas previsões nas sete falhas."""
        for falha in equipamentos.FALHAS:
            e,c,_=equipamentos.simular(21,40,falha); r=captura.montar(e,c)
            p=lambda correcoes:fusao.prever(r['observacoes'],r['saidas'],correcoes,campanha=c,referencias=r['referencias'])
            self.assertEqual(p(fusao.CORRECOES),p(fusao.ANTERIOR[1]),falha)
            self.assertEqual(fusao.medir_camera(r['observacoes'],p(fusao.CORRECOES))['revisadas'],0,falha)

    def test_campanha_gravada_como_antes(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/'campanha.json'; etapas.gravar_campanha(a,NOMINAL)
            self.assertNotIn('freio_camera',json.loads(a.read_text(encoding='utf8')))
            etapas.gravar_campanha(a,NOMINAL.model_copy(update=dict(freio_camera=FREIO_CAMERA)))
            self.assertEqual(Campanha.model_validate_json(a.read_text(encoding='utf8')).freio_camera,FREIO_CAMERA)

    def test_relatorio(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a'
            for a in (['gerar','--cenario','combinado','--semente','7','--visitas','80','--saida',str(p)],['prever',str(p),'--regra','nova']):
                with redirect_stdout(io.StringIO()): main(a)
            k=json.loads((p/'regra.json').read_text(encoding='utf8'))['camera']
            self.assertEqual((k['sem_pulseira'],k['revisadas']),(0,0)); self.assertGreater(k['gestos'],0)
            with redirect_stdout(io.StringIO()) as s: main(['avaliar',str(p)])
            self.assertIn(f"Gestos sem pulseira com a câmera ligada: 0 de {k['gestos']}; 0 hipóteses foram à revisão por câmera perdendo pulseiras.",s.getvalue())

if __name__=='__main__':
    unittest.main()
