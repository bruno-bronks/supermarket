"""Regra 1.6.0: a câmera auxiliar não atribui sozinha. Contrato em docs/twin/26-contrato-regra-1.6.0.md."""
import json,unittest
from pathlib import Path
from simulator.bancada import VERSAO,captura,ensaios,etapas,fusao
from simulator.bancada.campanha import NOMINAL
from simulator.bancada.modelos import Bruto,MarcaPulseira,Observacao,Peso,Quadro
from test_fusao import obs,sai

class Regra(unittest.TestCase):
    def prever(self,o,correcoes=fusao.CORRECOES):
        return fusao.prever([o],[sai(9000,o.rastro,o.rastro)],correcoes)[0]

    def test_principal_sem_ninguem_vai_para_revisao(self):
        """D130: a auxiliar viu uma pessoa e a principal ninguém; nunca muda quem estava."""
        p=self.prever(obs(1000,'A','r1','pegar','cafe',pessoas_principal=0))
        self.assertEqual((p.status,p.motivos,p.rastro),('revisao',[fusao.SO_AUXILIAR],'r1'))

    def test_principal_viu_ou_uma_camera_nada_muda(self):
        for principal in (1,None):
            self.assertEqual(self.prever(obs(1000,'A','r1','pegar','cafe',pessoas_principal=principal)).status,'hipotese',principal)

    def test_regra_1_5_0_nao_confere(self):
        self.assertEqual(self.prever(obs(1000,'A','r1','pegar','cafe',pessoas_principal=0),fusao.ANTERIORES['1.5.0']).status,'hipotese')

    def test_revisao_deixa_o_historico_em_duvida(self):
        """D132: roda antes do histórico. Com o rastro em dúvida, devolver mais do que pegou cai na conferência de dúvida
        (o peso de 2 cafés também serve a outro produto), e não em 'devolução sem retirada'."""
        o=[obs(1000,'A','r1','pegar','cafe',pessoas_principal=0),obs(5000,'A','r1','devolver','cafe',unidades=2)]
        s=[sai(9000,'r1','r1')]
        self.assertEqual([p.motivos for p in fusao.prever(o,s)],[[fusao.SO_AUXILIAR],['peso de outro produto']])
        self.assertEqual([p.motivos for p in fusao.prever(o,s,fusao.ANTERIORES['1.5.0'])],[[],['devolução sem retirada']])

    def test_versoes(self):
        """D133, D136: a 1.5.0 é a anterior; a bancada passou a 1.9.0, e a 1.10.0 no contrato 28 (D148)."""
        self.assertEqual((VERSAO,fusao.VERSAO,fusao.ANTERIOR[0]),('1.10.0','1.6.0','1.5.0'))
        self.assertEqual(ensaios.COMPARADAS,('1.5.0','nova'))
        self.assertIn('1.5.0',etapas.REGRAS)
        self.assertEqual(fusao.CORRECOES,(*fusao.ANTERIORES['1.5.0'],'principal'))

def pesos(t0=0,t1=4000):
    """Zona A: 1000 g parados, alguém pega 500 g aos 2 s."""
    return [Peso(tipo='peso',t_ms=t,zona='A',gramas=1000 if t<2000 else 500) for t in range(t0,t1,100)]

def quadros(pulseiras,auxiliar=None):
    """Um quadro a cada 100 ms; pulseiras e auxiliar dão as pulseiras de cada quadro pelo instante."""
    return [Quadro(tipo='quadro',t_ms=t,embalagens=[],pulseiras=[MarcaPulseira(codigo=c,zona='A') for c in pulseiras(t)],
                   **({} if auxiliar is None else dict(so_auxiliar=[MarcaPulseira(codigo=c,zona='A') for c in auxiliar(t)])))
            for t in range(0,4000,100)]

class Captura(unittest.TestCase):
    def observacao(self,qs):
        o,=captura.montar(pesos()+qs,NOMINAL)['observacoes']
        return o

    def test_so_a_auxiliar_viu(self):
        o=self.observacao(quadros(lambda t:['P01'],lambda t:['P01']))
        self.assertEqual((o.pessoas,o.pessoas_principal),(1,0))

    def test_principal_viu_num_quadro(self):
        o=self.observacao(quadros(lambda t:['P01'],lambda t:[] if t==2000 else ['P01']))
        self.assertEqual((o.pessoas,o.pessoas_principal),(1,1))

    def test_auxiliar_soma_outra_pessoa(self):
        o=self.observacao(quadros(lambda t:['P01','P02'],lambda t:['P02']))
        self.assertEqual((o.pessoas,o.pessoas_principal),(2,1))

    def test_uma_camera_fica_nulo(self):
        o=self.observacao(quadros(lambda t:['P01']))
        self.assertEqual((o.pessoas,o.pessoas_principal),(1,None))

class Formato(unittest.TestCase):
    def test_nulo_nao_vai_para_o_arquivo(self):
        """Com uma câmera, observação e quadro ficam byte a byte como antes do contrato 26."""
        o=obs(1000,'A','r1','pegar','cafe')
        self.assertNotIn('pessoas_principal',o.model_dump())
        self.assertEqual(o.model_copy(update=dict(pessoas_principal=0)).model_dump()['pessoas_principal'],0)
        q,=quadros(lambda t:['P01'])[:1]
        self.assertNotIn('so_auxiliar',Bruto(q).model_dump())
        self.assertEqual(Observacao(**json.loads(json.dumps(o.model_dump()))),o)

    def test_schemas(self):
        for nome,campo in (('observacao','pessoas_principal'),('bruto','so_auxiliar')):
            self.assertIn(campo,Path(f'contracts/bancada/{nome}.json').read_text(encoding='utf8'),nome)

if __name__=='__main__':
    unittest.main()
