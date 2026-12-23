"""Duas pessoas na gôndola: janela de pessoas, regra 1.2.0, captura e anotação. Contrato em docs/twin/17-contrato-duas-pessoas.md."""
import io,json,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from simulator.bancada import captura,conciliacao,equipamentos,fisica,fusao,relatorio
from simulator.bancada.__main__ import main
from simulator.bancada.avaliador import julgar,medir_janela,resumir
from simulator.bancada.campanha import NOMINAL
from simulator.bancada.modelos import Registro,Visto
from simulator.bancada.sensores import CENARIOS,anotar,observar,referir,sair
from test_captura import MARCOS,Conciliacao,caderno,perfeito,visto
from test_fusao import obs,sai

ANTERIOR=fusao.ANTERIORES['1.1.0']   # estes testes comparam a 1.2.0 com a 1.1.0 (contrato 17)
sem=lambda x:{k:v for k,v in x.model_dump().items() if k not in ('id','pessoas_janela')}

class Regra(unittest.TestCase):
    def prever(self,*os,correcoes=fusao.CORRECOES):
        return fusao.prever(list(os),[sai(90000,'r1','r1'),sai(90000,'r2','r2')],correcoes)

    def test_casos_a_mao(self):
        """D63: outra pessoa na janela leva à revisão e nunca muda quem pegou."""
        vista=obs(1000,'A','r1','pegar','cafe',pessoas_janela=2)      # escondida no instante, vista na janela, ou passante
        p,=self.prever(vista)
        self.assertEqual((p.status,p.motivos,p.rastro),('revisao',['outra pessoa na janela'],'r1'))
        self.assertEqual(self.prever(vista,correcoes=ANTERIOR)[0].status,'hipotese')
        p,=self.prever(obs(1000,'A','r1','pegar','cafe',pessoas_janela=1))  # escondida também na janela: a regra não percebe
        self.assertEqual((p.status,p.unidades),('hipotese',1))
        p,=self.prever(obs(1000,'A','r1','pegar','cafe',pessoas=2,pessoas_janela=2))
        self.assertEqual(p.motivos,['atribuição incerta'])   # já era revisão; o motivo novo não se repete

    def test_campo_ausente_age_como_a_anterior(self):
        """D66."""
        o=[obs(1000,'A','r1','pegar','cafe'),obs(9000,'B','r2','pegar','arroz',pessoas_janela=2)]
        self.assertEqual(fusao.sem_janela(o),1)
        nova,anterior=self.prever(*o),self.prever(*o,correcoes=ANTERIOR)
        self.assertEqual(nova[0],anterior[0]); self.assertNotEqual(nova[1],anterior[1])

    def dados(self,cenario,semente=7,visitas=300,**janela):
        c=CENARIOS[cenario]; v=fisica.gerar(semente,visitas,c['situacoes'])
        return v,observar(semente,v,c['falhas'],janela=janela or None),sair(semente,v,c['falhas']),referir(semente,v,c['falhas'],NOMINAL)

    def test_janela_que_nada_ve_e_a_regra_anterior(self):
        _,o,s,r=self.dados('combinado',q=1,f=0)
        self.assertEqual(fusao.prever(o,s,referencias=r),fusao.prever(o,s,ANTERIOR,referencias=r))

    def test_sorteios_novos_nao_mexem_no_resto(self):
        for cenario in ('ideal','combinado'):
            _,a,_,_=self.dados(cenario,q=0,f=.5); _,b,_,_=self.dados(cenario,q=1,f=0)
            self.assertEqual(list(map(sem,a)),list(map(sem,b)))
            self.assertNotEqual([x.pessoas_janela for x in a],[x.pessoas_janela for x in b])

    def test_menos_erros_com_duas_pessoas(self):
        v,o,s,r=self.dados('duas_pessoas',visitas=1000)
        e=lambda c:resumir([julgar(anotar(7,v),fusao.prever(o,s,c,referencias=r))])['indicadores']['erro_silencioso_por_mil']['numerador']
        self.assertGreater(e(ANTERIOR),5); self.assertLess(e(fusao.CORRECOES),e(ANTERIOR))

    def test_medida_de_q_e_f(self):
        """A medida da bancada, aplicada ao simulador, recupera os valores com que ele foi feito."""
        v,o,_,_=self.dados('duas_pessoas',semente=11,visitas=2000)
        m=medir_janela(anotar(11,v),o)
        self.assertGreater(m['q']['denominador'],50); self.assertGreater(m['f']['denominador'],1000)
        self.assertTrue(m['q']['ic95'][0]<=.3<=m['q']['ic95'][1],m['q']); self.assertTrue(m['f']['ic95'][0]<=.05<=m['f']['ic95'][1],m['f'])
        self.assertEqual(medir_janela(anotar(11,v),[x.model_copy(update=dict(pessoas_janela=None)) for x in o])['q']['denominador'],0)

class Captura(unittest.TestCase):
    def montar(self,falha,ms):
        e,c,v=equipamentos.simular(101,80,falha); c=c.model_copy(update=dict(janela_pessoas_ms=ms))
        return captura.montar(e,c),c,v

    def test_janela_larga_nao_muda_o_resto(self):
        curta,_,_=self.montar('pulseira',500); larga,_,_=self.montar('pulseira',3000)
        self.assertEqual(list(map(sem,curta['observacoes'])),list(map(sem,larga['observacoes'])))
        self.assertTrue(all(o.pessoas_janela>=o.pessoas for o in larga['observacoes']))

    def test_ve_a_pulseira_que_a_curta_perdeu(self):
        conta=lambda r:sum(o.pessoas==1 and o.pessoas_janela>1 for o in r['observacoes'])
        normal,_,_=self.montar('nenhuma',1500); escondida,c,v=self.montar('pulseira',1500)
        self.assertEqual(conta(normal),0); self.assertGreater(conta(escondida),5)
        _,a=conciliacao.conciliar([perfeito(v,escondida['marcos'],d) for d in (5000,900000)],escondida['marcos'],escondida['entradas'],[])
        m=medir_janela(a,escondida['observacoes'],c.tolerancia_pareamento_ms)
        self.assertGreater(m['q']['denominador'],5); self.assertLess(m['q']['valor'],.5)
        p=lambda correcoes:fusao.prever(escondida['observacoes'],escondida['saidas'],correcoes,campanha=c,referencias=escondida['referencias'])
        e=lambda correcoes:resumir([julgar(a,p(correcoes),c.tolerancia_pareamento_ms)])['resultados']['errada']
        self.assertLessEqual(e(fusao.CORRECOES),e(ANTERIOR))

    def test_fila_na_gondola_aparece_na_janela(self):
        """Com 3 s, a janela já alcança o próximo cliente da mesma zona; com 1,5 s, ainda não."""
        f=lambda ms:(lambda r,c,v:medir_janela(conciliacao.conciliar([perfeito(v,r['marcos'],d) for d in (5000,900000)],r['marcos'],r['entradas'],[])[1],
                                               r['observacoes'],c.tolerancia_pareamento_ms)['f']['valor'])(*self.montar('nenhuma',ms))
        self.assertEqual(f(1500),0); self.assertGreater(f(3000),.2)

class Anotacao(unittest.TestCase):
    rodar=Conciliacao.rodar; entradas=Conciliacao.entradas
    def outra(self,v,x): return v.model_copy(update=dict(outra_pessoa=x))

    def test_conciliacao(self):
        a,b=visto('a',5000),visto('b',35000)
        r,x=self.rodar(caderno(self.outra(a,True),self.outra(b,False)),caderno(self.outra(a,True),self.outra(b,True)))
        self.assertEqual([i.outra_pessoa for i in x if i.tipo=='interacao'],[True,None])   # divergiu: desconhecida, sem bloquear
        self.assertEqual((r['pendentes'],r['outra_pessoa_divergente']),(0,1))
        self.assertIn('divergiram sobre outra pessoa',relatorio.conciliacao(r))
        um,dois=caderno(self.outra(a,True)),caderno(self.outra(visto('a',5000,unidades=2),False))
        r,_=self.rodar(um,dois)   # o código da divergência só existe depois da primeira conciliação
        r,x=self.rodar(um,dois,dict(id=r['divergencias'][0]['id'],escolha='2'))
        self.assertEqual([(i.unidades,i.outra_pessoa) for i in x if i.tipo=='interacao'],[(2,False)])
        self.assertIsNone(visto('c',1).outra_pessoa)   # anotação antiga continua válida

    def test_tela(self):
        pagina=Path('simulator/bancada/anotar.html').read_text(encoding='utf8')
        self.assertIn("opcoes('outra_pessoa','Outra pessoa ao alcance'",pagina)
        r=Registro.model_validate_json(json.dumps(dict(tipo='interacao',id='x',t_ms=1,zona='A',cartao='C1',sku='cafe',acao='pegar',unidades=1,outra_pessoa=True))).root
        self.assertIsInstance(r,Visto); self.assertTrue(r.outra_pessoa)

class Comandos(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.p=Path(d.name)/'a'
    def comando(self,*a):
        with redirect_stdout(io.StringIO()) as s: main([str(x) for x in a])
        return s.getvalue()
    def previsoes(self): return (self.p/'previsoes.jsonl').read_bytes()
    def regra(self): return json.loads((self.p/'regra.json').read_text(encoding='utf8'))

    def test_regra_anterior_e_campo_ausente(self):
        self.comando('gerar','--cenario','duas_pessoas','--semente',7,'--visitas',150,'--saida',self.p)
        self.comando('prever',self.p,'--regra','1.1.0'); anterior=self.previsoes()
        self.assertEqual(self.regra(),dict(regra='1.1.0',versao=None)); self.assertIn('Regra da fusão: 1.1.0.',self.comando('avaliar',self.p))
        self.comando('prever',self.p,'--regra','nova'); self.assertNotEqual(self.previsoes(),anterior)
        r=self.regra(); self.assertEqual({k:r[k] for k in ('regra','versao','sem_janela')},dict(regra='nova',versao=fusao.VERSAO,sem_janela=0))
        self.assertEqual(r['camera']['revisadas'],0)   # contrato 20: aqui gesto sem pulseira sempre vem com oclusão
        texto=self.comando('avaliar',self.p); self.assertIn('Janela de pessoas medida na anotação',texto)
        # A previsão não lê a anotação, nem o campo novo dela.
        a=self.p/'anotacao.jsonl'; a.write_text(a.read_text(encoding='utf8').replace('"outra_pessoa": true','"outra_pessoa": false'),encoding='utf8')
        nova=self.previsoes(); self.comando('prever',self.p,'--regra','nova'); self.assertEqual(self.previsoes(),nova)
        # Arquivo de antes da 1.2.0: sem a contagem, a regra nova age como a anterior e diz quantas faltaram.
        o=self.p/'observacoes.jsonl'; linhas=[json.loads(x) for x in o.read_text(encoding='utf8').splitlines()]
        o.write_text(''.join(json.dumps({k:v for k,v in x.items() if k!='pessoas_janela'})+'\n' for x in linhas),encoding='utf8')
        self.comando('prever',self.p,'--regra','nova'); self.assertEqual(self.previsoes(),anterior)
        self.assertEqual(self.regra()['sem_janela'],len(linhas)); self.assertIn(f'{len(linhas)} observações sem contagem na janela',self.comando('avaliar',self.p))

if __name__=='__main__':
    unittest.main()
