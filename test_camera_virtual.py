"""Câmera virtual no capturar (contrato 19). Os testes com imagem precisam de requirements-bancada.txt e são pulados sem ela."""
import hashlib,importlib.util,io,json,os,socket,subprocess,sys,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from simulator.bancada import VERSAO,conciliacao,etapas,fusao,relatorio
from simulator.bancada.__main__ import main
from simulator.bancada.modelos import Bruto

COM_OPENCV=importlib.util.find_spec('cv2') is not None

# Arquivos de capturar antes do contrato 19: semente 7, 30 visitas, com anotadores (D78).
REFERENCIA={
 'nenhuma':dict(anotador_1='70b2e774af6fed19769b38d02ebe28053beac5c0f90d25eeafaa3045a982ebb2',anotador_2='d9ad32be0b25b5151cfbb021cb1b278cc8fd7e9e36ab2eea92f0a841e60aa5f6',
                bruto='4b94b441aedb135dcc67f1ee63ddd3f45d5db27a74c0396515a4a9fea6058a99',campanha='1e7de27c6679e72b1f910afa5f61a75e7786bd915e8fe136d346eac5f33ae9f7',
                captura='af8da1ad17ee081a9cac08304b1c0a700cd681ed0a3f08e0e5043cc12e2b9325',entradas='0e51e0a132132aa4c664b1cddf4e5c2f5e4326b23a95989b10e0548fcd90c46a',
                marcos='69045f2a8307143f92141c43fc40d0209bf17165f9e73e954a503243ac0249ed',observacoes='7d4af72ba5c820ad2b9bba9d12fcda6a35d676fefe5ecee6f39a2b3eec7586d6',
                referencias='0f48c23cba14e8f37edf500069dbeb6e58a75bc92c4e088e068a1f7a45267ef7',saidas='ce021a1647de2f0846b8a6bb8a7289a3f6e52e6c7c55fd3a9fee273e1f255461'),
 'troca':dict(anotador_1='70b2e774af6fed19769b38d02ebe28053beac5c0f90d25eeafaa3045a982ebb2',anotador_2='d9ad32be0b25b5151cfbb021cb1b278cc8fd7e9e36ab2eea92f0a841e60aa5f6',
              bruto='7634345612a37f9bd6ab157e567f3358fc441042358907d354f678f457d39579',campanha='1e7de27c6679e72b1f910afa5f61a75e7786bd915e8fe136d346eac5f33ae9f7',
              captura='c1608d641d634a880da484c04e63a9cb113ce6f070c64460556a4115d78b2c13',entradas='0e51e0a132132aa4c664b1cddf4e5c2f5e4326b23a95989b10e0548fcd90c46a',
              marcos='69045f2a8307143f92141c43fc40d0209bf17165f9e73e954a503243ac0249ed',observacoes='c246481e440e1cfe168102e73c8664e4786f656e41e81a7ca0822e3f6750925d',
              referencias='0f48c23cba14e8f37edf500069dbeb6e58a75bc92c4e088e068a1f7a45267ef7',saidas='b32bcfa207c1244a7441c58b2c0b225a127d6df8a4a320c2a89730ebd4302d9e')}

def hashes(pasta):
    return {p.stem.replace('-','_'):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(pasta.iterdir())}

def hashes_de_antes(pasta):
    """Como hashes, com a versão da bancada de captura.json trocada pela da referência (1.3.0): o resto continua byte a byte."""
    h=hashes(pasta); k=pasta/'captura.json'
    t=k.read_text(encoding='utf8').replace(f'"versao": "{VERSAO}"','"versao": "1.3.0"')
    return h|dict(captura=hashlib.sha256(t.encode('utf8')).hexdigest())

def capturar(pasta,*extra,semente=7,visitas=30,falha='nenhuma'):
    with redirect_stdout(io.StringIO()) as saida:
        main(['capturar',str(pasta),'--equipamento','simulado','--semente',str(semente),'--visitas',str(visitas),'--falha',falha,'--anotadores',*extra])
    return saida.getvalue()

class Direta(unittest.TestCase):
    def test_arquivos_de_antes(self):
        with tempfile.TemporaryDirectory() as d:
            for falha,esperado in REFERENCIA.items():
                capturar(Path(d)/falha,falha=falha)
                self.assertEqual(hashes_de_antes(Path(d)/falha),esperado,falha)
            self.assertNotIn('camera',json.loads((Path(d)/'nenhuma'/'captura.json').read_text(encoding='utf8')))

    def test_opcoes_so_com_camera_virtual(self):
        with tempfile.TemporaryDirectory() as d:
            for extra in (['--resolucao','4K'],['--exposicao','2'],['--lado-pulseira','30'],['--lado-embalagem','30']):
                with self.assertRaisesRegex(SystemExit,'só com --camera virtual'):
                    capturar(Path(d)/'x',*extra,visitas=2)
            self.assertFalse((Path(d)/'x').exists())

    def test_sem_opencv(self):
        codigo=("import sys; sys.modules['cv2']=None\n"
                "from simulator.bancada.__main__ import main\n"
                "main(['capturar',sys.argv[1],'--equipamento','simulado','--visitas','2']+sys.argv[2:])")
        with tempfile.TemporaryDirectory() as d:
            rodar=lambda pasta,*extra:subprocess.run([sys.executable,'-c',codigo,str(Path(d)/pasta),*extra],capture_output=True,text=True,encoding='utf8',env=os.environ|dict(PYTHONUTF8='1'))
            r=rodar('virtual','--camera','virtual')
            self.assertEqual(r.returncode,1); self.assertIn('requirements-bancada.txt',r.stderr)
            self.assertFalse((Path(d)/'virtual').exists())
            self.assertEqual(rodar('direta').returncode,0)

@unittest.skipUnless(COM_OPENCV,'sem requirements-bancada.txt')
class Virtual(unittest.TestCase):
    def test_igual_a_direta(self):
        with tempfile.TemporaryDirectory() as d:
            for falha in ('nenhuma','troca','camera'):
                capturar(Path(d)/f'd-{falha}',semente=3,visitas=6,falha=falha)
                saida=capturar(Path(d)/f'v-{falha}','--camera','virtual',semente=3,visitas=6,falha=falha)
                self.assertIn('câmera virtual',saida)
                a,b=hashes(Path(d)/f'd-{falha}'),hashes(Path(d)/f'v-{falha}')
                for nome in ('observacoes','saidas','entradas','referencias','marcos','anotador_1','anotador_2','campanha'):
                    self.assertEqual(a[nome],b[nome],(falha,nome))
                k=json.loads((Path(d)/f'v-{falha}'/'captura.json').read_text(encoding='utf8'))['camera']
                self.assertEqual((k['tipo'],k['resolucao'],k['exposicao_ms'],k['lado_pulseira_mm'],k['lado_embalagem_mm']),('virtual','1080p',0.0,40.0,50.0))
                self.assertEqual((k['quadros_diferentes'],k['recusados'],k['sem_lugar_no_desenho'],k['desconhecidos']),(0,0,0,0))
                self.assertLess(k['imagens_lidas'],k['quadros'])
                etapas.ler(Path(d)/f'v-{falha}'/'bruto.jsonl',Bruto)

    def test_repeticao_e_sem_arquivo_ou_rede(self):
        def recusar(*a,**k):
            raise AssertionError('tentou conectar')
        with tempfile.TemporaryDirectory() as d:
            with patch.object(socket,'socket',recusar):
                for n in (1,2):
                    capturar(Path(d)/f'v{n}','--camera','virtual','--exposicao','2',semente=4,visitas=4)
            capturar(Path(d)/'direta',semente=4,visitas=4)
            self.assertEqual(hashes(Path(d)/'v1'),hashes(Path(d)/'v2'))
            self.assertEqual(sorted(hashes(Path(d)/'v1')),sorted(hashes(Path(d)/'direta')))

    def test_camera_ruim(self):
        with tempfile.TemporaryDirectory() as d:
            saida=capturar(Path(d)/'ruim','--camera','virtual','--lado-pulseira','10','--lado-embalagem','12',semente=3,visitas=6)
            k=json.loads((Path(d)/'ruim'/'captura.json').read_text(encoding='utf8'))['camera']
            self.assertGreater(k['pulseiras_perdidas'],0); self.assertGreater(k['quadros_diferentes'],0)
            self.assertIn(f"{k['quadros_diferentes']} de {k['quadros']} quadros diferentes da cena",saida)
            for extra,erro in ((['--lado-pulseira','5'],'10 a 200'),(['--exposicao','-1'],'0 a 50')):
                with self.assertRaisesRegex(SystemExit,erro):
                    capturar(Path(d)/'x','--camera','virtual',*extra,visitas=2)

    def test_regra_nova_com_camera_ruim(self):
        """Contrato 20: com pulseira de 10 mm, a regra nova para de atribuir; com a padrão, é igual à anterior."""
        from simulator.bancada import camera_virtual,captura,equipamentos
        e,c,_=equipamentos.simular(22,20,'nenhuma')
        for lados,trava in (({},False),(dict(lado_pulseira_mm=10,lado_embalagem_mm=12),True)):
            lidos,_=camera_virtual.ler(e,22,**lados); r=captura.montar(lidos,c)
            p=lambda k:fusao.prever(r['observacoes'],r['saidas'],k,campanha=c,referencias=r['referencias'])
            self.assertEqual(fusao.medir_camera(r['observacoes'],p(fusao.CORRECOES))['revisadas']>0,trava,lados)
            if not trava:
                self.assertEqual(p(fusao.CORRECOES),p(fusao.ANTERIOR[1]))

    def test_fluxo_completo(self):
        """Capturar com câmera virtual, conciliar, prever com a regra nova e avaliar."""
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fluxo'
            capturar(p,'--camera','virtual','--resolucao','4K',semente=2,visitas=4)
            for x in etapas.etapa_conciliar(p)['divergencias']:
                quem='1' if x['anotador_1'] else '2'
                etapas.etapa_conciliar(p,conciliacao.Decisao(id=x['id'],escolha=quem))
            self.assertEqual(etapas.etapa_conciliar(p)['pendentes'],0)
            etapas.etapa_prever(p,'nova')
            texto=relatorio.uma_avaliacao(etapas.etapa_avaliar(p)[1])
            self.assertIn('Câmera virtual: 4K, exposição de 0 ms, marcadores de 40 mm na pulseira e 50 mm na embalagem.',texto)
            self.assertIn(f'Regra da fusão: nova {fusao.VERSAO}.',texto)

if __name__=='__main__':
    unittest.main()
