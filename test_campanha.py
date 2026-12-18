import unittest
from datetime import date
from pydantic import ValidationError
from shadow import WEIGHT,Sample,assess
from simulator.bancada.campanha import AMOSTRA_MINIMA,CAMPANHAS,NOMINAL,Campanha,Embalagem,Pesagem,ambiguidades,calibrar,tolerancia

def ler(zona,sku,acao,delta): return Sample(zona=zona,pessoas=1,sku_visual=sku,acao=acao,confianca=.99,delta_g=delta,desvio_ms=0,estavel=True,oclusao=False)
F=CAMPANHAS['ficticia']

class Pesos(unittest.TestCase):
    def test_sem_campanha_nada_muda(self):
        """Todas as leituras de 0 a 6100 g, nas quatro zonas: padrão e campanha nominal dão o mesmo."""
        for z in ('A','B','M','padaria'):
            for d in range(-6100,6101,5):
                x=ler(z,'cafe','pegar' if d<0 else 'devolver',d)
                self.assertEqual(assess(x),assess(x,**NOMINAL.regra()))

    def test_pesos_da_campanha(self):
        x=ler('A','cafe','pegar',-517)
        self.assertEqual(assess(x)['motivos'],['peso incompatível'])
        self.assertEqual((assess(x,**F.regra())['status'],assess(x,**F.regra())['unidades']),('hipotese',1))
        # 500 g deixa de ser 1 café quando a campanha diz 517; a tolerância é de 5+3×4×√6 = 34,4, para cima.
        self.assertEqual(F.tolerancia_g,35)
        self.assertEqual(assess(ler('A','cafe','pegar',-481),**F.regra())['motivos'],['peso incompatível'])

    def test_ambiguidades(self):
        self.assertEqual([(a[1],a[3]) for a in ambiguidades(NOMINAL)],[(1,2),(2,4),(3,6)])
        self.assertEqual([(a[1],a[3]) for a in ambiguidades(F)],[(1,2),(2,4),(3,6)])  # 1031 × 1034: continua sem separação
        separa=NOMINAL.model_copy(update=dict(produtos=dict(cafe=Embalagem(peso_g=430,desvio_padrao_g=1,amostra=0),arroz=Embalagem(peso_g=1000,desvio_padrao_g=1,amostra=0))))
        self.assertNotIn(('arroz',1,'cafe',2),ambiguidades(separa))

class Calibracao(unittest.TestCase):
    def pesagens(self,n=AMOSTRA_MINIMA):
        return [Pesagem(sku=s,peso_g=g+(1 if i%2 else -1)) for s,g in (('cafe',512),('arroz',1020)) for i in range(n)]

    def test_calcula(self):
        c=calibrar(self.pesagens(),'c1',date(2027,1,31))
        self.assertEqual(c.pesos,dict(cafe=512,arroz=1020))
        self.assertEqual({(p.desvio_padrao_g,p.amostra) for p in c.produtos.values()},{(1.02,30)})
        self.assertEqual((c.simulada,c.tolerancia_g),(False,tolerancia(c.produtos)))
        self.assertEqual(c.tolerancia_g,13)   # 5+3×1,02×√6 = 12,5
        self.assertEqual(Campanha.model_validate_json(c.model_dump_json()),c)

    def test_recusas(self):
        with self.assertRaisesRegex(ValueError,'29 embalagens'): calibrar(self.pesagens(29),'c1',date(2027,1,31))
        with self.assertRaises(ValidationError): calibrar(self.pesagens(),'c1',None)
        real=NOMINAL.model_dump()|dict(simulada=False,valida_ate=date(2027,1,31))
        with self.assertRaisesRegex(ValidationError,'30 embalagens'): Campanha(**real)
        with self.assertRaises(ValidationError): Campanha(**NOMINAL.model_dump()|dict(zonas={'A':['cafe']}))
        self.assertEqual(NOMINAL.pesos,WEIGHT)

if __name__=='__main__':
    unittest.main()
