"""O que cada revisão evita (contrato 28, D144 a D148). Contrato em docs/twin/28-contrato-protecao-revisoes.md."""
import ast,json,tempfile,unittest
from pathlib import Path
from simulator.bancada import etapas,protecao
from simulator.bancada.modelos import Entrada,Interacao
from simulator.bancada.previsor import prever
from test_fusao import obs

def entrada(v,r): return Entrada(tipo='entrada',visita=v,rastro=r,t_ms=0)
def interacao(t,zona,sku,acao='pegar',unidades=1,v='v1'): return Interacao(tipo='interacao',visita=v,t_ms=t,zona=zona,sku=sku,acao=acao,unidades=unidades)
ANOTACAO=[entrada('v1','r1'),entrada('v2','r2')]

def medir(o,*x):
    return protecao.medir(ANOTACAO+list(x),[o],prever([o]))

class Palpite(unittest.TestCase):
    def test_camera_certa_custou(self):
        """Peso ambíguo na zona M, câmera leu o arroz certo: a revisão custou uma decisão certa."""
        c,=medir(obs(1000,'M','r1','pegar','arroz'),interacao(1000,'M','arroz'))
        self.assertEqual((c['motivos'],c['classe'],c['campos']),(['peso ambíguo'],'custou',[]))

    def test_camera_errada_evitou_erro(self):
        """O mesmo peso, câmera leu café: o palpite seria 2 cafés."""
        c,=medir(obs(1000,'M','r1','pegar','cafe',delta=-1000),interacao(1000,'M','arroz'))
        self.assertEqual((c['classe'],c['campos']),('evitou erro',['produto','unidades']))

    def test_rastro_de_outra_visita(self):
        c,=medir(obs(1000,'M','r2','pegar','arroz'),interacao(1000,'M','arroz'))
        self.assertEqual((c['classe'],c['campos']),('evitou erro',['visita']))

    def test_sem_palpite(self):
        """Sem rastro, sem peso, ou sem produto lido e com peso que cabe em dois produtos."""
        for o in (obs(1000,'M',None,'pegar','arroz'),obs(1000,'M','r1','pegar','arroz',delta=0,estavel=False),
                  obs(1000,'M','r1','pegar',None,delta=-1000)):
            c,=medir(o,interacao(1000,'M','arroz'))
            self.assertEqual(c['classe'],'sem palpite',o)

    def test_sem_produto_lido_usa_o_unico_que_cabe(self):
        """Zona A, câmera não leu a embalagem: só o café cabe em −1.000 g, 2 unidades."""
        o=obs(1000,'A','r1','pegar',None,delta=-1000)
        self.assertEqual(protecao.palpitar(o),dict(rastro='r1',sku='cafe',acao='pegar',unidades=2))
        c,=medir(o,interacao(1000,'A','cafe',unidades=2))
        self.assertEqual((c['motivos'][0],c['classe']),('visão inconclusiva','custou'))

    def test_acao_pelo_peso(self):
        """A câmera viu pegar, mas o peso subiu: o palpite é devolver."""
        self.assertEqual(protecao.palpitar(obs(1000,'A','r1','pegar','cafe',delta=500))['acao'],'devolver')

    def test_sem_interacao_evitou_erro(self):
        c,=medir(obs(1000,'M','r1','pegar','arroz'))
        self.assertEqual((c['classe'],c['campos'],c['interacao']),('evitou erro',[protecao.SEM_INTERACAO],False))

    def test_hipotese_fora(self):
        self.assertEqual(medir(obs(1000,'A','r1','pegar','cafe'),interacao(1000,'A','cafe')),[])

class Resumo(unittest.TestCase):
    def test_combinacao_e_motivo(self):
        casos=[dict(motivos=['peso ambíguo'],classe='custou',campos=[],interacao=True),
               dict(motivos=['atribuição incerta','peso ambíguo'],classe='evitou erro',campos=['visita'],interacao=True),
               dict(motivos=['peso ambíguo'],classe='sem palpite',campos=[],interacao=False)]
        r=protecao.resumir([casos[:2],casos[2:]])
        self.assertEqual((r['revisoes'],r['classes'],r['sem_interacao'],r['campos']),
                         (3,{'evitou erro':1,'custou':1,'sem palpite':1},1,{'visita':1}))
        self.assertEqual(r['por_combinacao']['peso ambíguo'],dict(revisoes=2,**{'evitou erro':0,'custou':1,'sem palpite':1},campos={}))
        self.assertEqual(r['por_motivo']['peso ambíguo']['revisoes'],3)
        self.assertEqual(list(r['por_motivo']),['peso ambíguo','atribuição incerta'])

class Isolamento(unittest.TestCase):
    PROIBIDOS={'protecao','avaliador','anotar','conciliacao','equipamentos','camera_virtual','sensores','fisica','cena_sintetica','etapas'}

    def test_previsao_nao_importa_a_medicao(self):
        """D146: a previsão não importa a medição, a anotação nem a verdade."""
        raiz=Path(__file__).parent
        for arquivo in ('shadow.py','simulator/bancada/previsor.py','simulator/bancada/fusao.py','simulator/bancada/campanha.py','simulator/bancada/modelos.py'):
            nomes=set()
            for n in ast.walk(ast.parse((raiz/arquivo).read_text(encoding='utf8'))):
                if isinstance(n,ast.ImportFrom):
                    nomes|={n.module or '',*(a.name for a in n.names)}
                elif isinstance(n,ast.Import):
                    nomes|={a.name for a in n.names}
            self.assertFalse({x.rsplit('.',1)[-1] for x in nomes}&self.PROIBIDOS,arquivo)

class Relatorio(unittest.TestCase):
    def test_secao_no_relatorio(self):
        """D148: a seção sai no relatório da bancada, e a previsão fica igual com ou sem ela."""
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            etapas.etapa_gerar(p,'confusao',7,80)
            etapas.etapa_prever(p,'nova')
            antes=(p/'previsoes.jsonl').read_bytes()
            _,r=etapas.etapa_avaliar(p)
            self.assertEqual((p/'previsoes.jsonl').read_bytes(),antes)
            k=r['protecao']
            self.assertEqual(k['revisoes'],r['resultados']['abstencao']+r['revisoes_sem_interacao'])
            self.assertEqual(sum(k['classes'].values()),k['revisoes'])
            self.assertIn('## O que cada revisão evita',(p/'relatorio.md').read_text(encoding='utf8'))
            self.assertEqual(json.loads((p/'relatorio.json').read_text(encoding='utf8'))['protecao'],k)

if __name__=='__main__':
    unittest.main()
