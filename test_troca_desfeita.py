"""Contrato 24: as trocas refeitas para a avaliação e a troca que se desfaz (D115 a D117)."""
import ast,unittest
from pathlib import Path
from simulator.bancada import equipamentos,fusao

class Trocas(unittest.TestCase):
    def test_versoes(self):
        """D115: a regra continua a 1.5.0. A versão da bancada passou a ser conferida no teste do contrato 25."""
        self.assertEqual(fusao.VERSAO,'1.5.0')

    @classmethod
    def setUpClass(cls):
        cls.eventos,_,cls.verdade=equipamentos.simular(1711,20,'troca')
        cls.trocas=equipamentos.trocas(1711,20)

    def test_mesmas_trocas_da_simulacao(self):
        # Refaz a pulseira de cada cartão com as trocas e confere com o leitor da saída.
        leitor=[e for e in self.eventos if e.tipo=='leitor']
        marcos=sorted([(e.t_ms,0,e) for e in leitor]+[(t,1,(a,b)) for t,a,b in self.trocas],key=lambda x:(x[0],x[1]))
        no_pulso,conferidas=dict(),0
        for _,tipo,x in marcos:
            if tipo==1:
                a,b=x; no_pulso[a],no_pulso[b]=no_pulso[b],no_pulso[a]
            elif x.ponto=='entrada':
                no_pulso[x.cartao]=x.pulseira
            else:
                self.assertEqual(no_pulso[x.cartao],x.pulseira,x); conferidas+=1
        self.assertEqual(conferidas,20)
        self.assertGreater(sum(e.ponto=='saida' and e.pulseira!=next(f.pulseira for f in leitor if f.ponto=='entrada' and f.cartao==e.cartao) for e in leitor),0)

    def test_sem_falha_tambem_refaz(self):
        # As trocas dependem só da semente e das visitas; com outra falha, simular não as aplica.
        self.assertEqual(equipamentos.trocas(1711,20),self.trocas)
        e,_,_=equipamentos.simular(1711,20,'nenhuma')
        par={x.cartao:x.pulseira for x in e if x.tipo=='leitor' and x.ponto=='entrada'}
        self.assertTrue(all(x.pulseira==par[x.cartao] for x in e if x.tipo=='leitor' and x.ponto=='saida'))

    def test_troca_desfeita_da_semente_1711(self):
        # C30 e C11 trocam aos 165,9 s e destrocam aos 182,7 s; C30 pega um café aos 167,9 s com a pulseira de C11.
        self.assertIn((165904,'C30','C11'),self.trocas); self.assertIn((182699,'C30','C11'),self.trocas)
        self.assertTrue(any(v['cartao']=='C30' and v['t_ms']==167904 for v in self.verdade))
        self.assertTrue(equipamentos.entre_trocas(self.trocas,'C30','C11',167904))
        self.assertTrue(equipamentos.entre_trocas(self.trocas,'C11','C30',167904))
        self.assertFalse(equipamentos.entre_trocas(self.trocas,'C30','C11',190000))   # já destrocaram
        self.assertFalse(equipamentos.entre_trocas(self.trocas,'C30','C15',170000))   # trocaram uma vez só: a saída percebe

    def test_entre_trocas(self):
        t=[(1000,'C01','C02'),(5000,'C02','C01'),(7000,'C03','C04')]
        self.assertTrue(equipamentos.entre_trocas(t,'C01','C02',1000))
        self.assertTrue(equipamentos.entre_trocas(t,'C02','C01',4999))
        self.assertFalse(equipamentos.entre_trocas(t,'C01','C02',999))
        self.assertFalse(equipamentos.entre_trocas(t,'C01','C02',5000))
        self.assertFalse(equipamentos.entre_trocas(t,'C03','C04',8000))
        self.assertFalse(equipamentos.entre_trocas(t,'C01','C01',3000))
        self.assertFalse(equipamentos.entre_trocas([],'C01','C02',3000))

    def test_previsao_nao_recebe_a_verdade(self):
        # Quem prevê não importa o simulador de equipamentos, de onde vêm as trocas.
        raiz=Path(__file__).parent
        for arquivo in ('shadow.py','simulator/bancada/fusao.py','simulator/bancada/previsor.py','simulator/bancada/captura.py',
                        'simulator/bancada/campanha.py','simulator/bancada/conciliacao.py'):
            arvore=ast.parse((raiz/arquivo).read_text(encoding='utf8'))
            nomes={a.name for n in ast.walk(arvore) if isinstance(n,(ast.Import,ast.ImportFrom)) for a in n.names}
            modulos={n.module or '' for n in ast.walk(arvore) if isinstance(n,ast.ImportFrom)}
            self.assertFalse({'equipamentos','trocas','entre_trocas'}&nomes,arquivo)
            self.assertFalse(any('equipamentos' in m for m in modulos),arquivo)

if __name__=='__main__':
    unittest.main()
