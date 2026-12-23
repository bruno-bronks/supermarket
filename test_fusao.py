import io,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from shadow import WEIGHT
from simulator.bancada import ensaios,etapas,fisica,fusao,relatorio
from simulator.bancada.__main__ import main
from simulator.bancada.campanha import NOMINAL
from simulator.bancada.avaliador import julgar,resumir
from simulator.bancada.modelos import Observacao,Referencia,Saida
from simulator.bancada.previsor import prever as atual
from simulator.bancada.sensores import CENARIOS,FALHAS,anotar,observar,rastros,sair

def obs(t,zona,rastro,acao,sku,delta=None,unidades=1,**kw):
    if delta is None: delta=(-1 if acao=='pegar' else 1)*unidades*WEIGHT[sku]
    return Observacao(**dict(id=f'o{t}',t_ms=t,disponivel_ms=t+300,zona=zona,rastro=rastro,pessoas=1,sku_visual=sku,acao=acao,
                             confianca=.99,delta_g=delta,desvio_ms=100,estavel=True,oclusao=False)|kw)
def sai(t,a,b): return Saida(t_ms=t,rastro_entrada=a,rastro_saida=b)
def motivos(ps): return [p.motivos for p in ps]

class Historico(unittest.TestCase):
    def rodar(self,*o): return fusao.prever(list(o),None,['historico'])

    def test_devolucao_sem_retirada(self):
        self.assertEqual(motivos(self.rodar(obs(1,'A','a','pegar','cafe'),obs(2,'A','a','devolver','cafe',unidades=2))),
                         [[],['devolução sem retirada']])
        # O que outro rastro pegou não explica a devolução.
        self.assertEqual(motivos(self.rodar(obs(1,'A','a','pegar','cafe'),obs(2,'A','b','devolver','cafe'))),[[],['devolução sem retirada']])
        # Devolver em duas vezes o que pegou é normal; a terceira não.
        self.assertEqual(motivos(self.rodar(obs(1,'A','a','pegar','cafe',unidades=2),*(obs(t,'A','a','devolver','cafe') for t in (2,3,4)))),
                         [[],[],[],['devolução sem retirada']])

    def test_um_arroz_em_a_visto_como_dois_cafes(self):
        arroz=obs(1,'B','a','pegar','arroz'); volta=obs(3,'A','a','devolver','cafe',delta=1000)
        self.assertEqual(atual([arroz,volta])[1].unidades,2)  # a regra atual erra em silêncio
        self.assertEqual(motivos(self.rodar(arroz,volta))[-1],['peso de outro produto'])
        # Mesmo quem também tem 2 cafés: os dois casos são possíveis.
        self.assertEqual(motivos(self.rodar(arroz,obs(2,'A','a','pegar','cafe',unidades=2),volta))[-1],['peso de outro produto'])

    def test_dois_cafes_em_b_vistos_como_um_arroz(self):
        cafes=obs(1,'A','a','pegar','cafe',unidades=2); volta=obs(2,'B','a','devolver','arroz',delta=1000)
        self.assertEqual(atual([cafes,volta])[1].sku,'arroz')
        self.assertEqual(motivos(self.rodar(cafes,volta))[-1],['peso de outro produto'])

    def test_historico_resolve_o_peso_ambiguo(self):
        ps=self.rodar(obs(1,'A','a','pegar','cafe',unidades=2),obs(2,'A','a','devolver','cafe',unidades=2))
        self.assertEqual((ps[1].status,ps[1].sku,ps[1].unidades),('hipotese','cafe',2))

    def test_revisao_anterior_deixa_duvida(self):
        duvida=obs(1,'A','a','pegar','cafe',pessoas=2)
        # 500 g só pode ser café, e a revisão pode ter sido a retirada dele; 1000 g também pode ser arroz.
        self.assertEqual(motivos(self.rodar(duvida,obs(2,'A','a','devolver','cafe')))[1],[])
        self.assertEqual(motivos(self.rodar(duvida,obs(2,'A','a','devolver','cafe',unidades=2)))[1],['peso de outro produto'])

class NaSaida(unittest.TestCase):
    o=[obs(1000,'A','a','pegar','cafe'),obs(9000,'A','b','pegar','cafe'),obs(9500,'B','c','pegar','arroz')]
    def rodar(self,*s): return fusao.prever(self.o,list(s),['saida'])

    def test_troca_detectada(self):
        ps=self.rodar(sai(20000,'a','b'),sai(30000,'b','a'),sai(25000,'c','c'))
        self.assertEqual(motivos(ps),[['rastro trocado'],['rastro trocado'],[]])
        self.assertEqual([p.previsto_ms for p in ps],[20000,20000,25000])
        self.assertTrue(all(p.sku is p.acao is p.unidades is None for p in ps[:2]))
        # Uma das leituras basta, mesmo que a outra falhe.
        self.assertEqual(motivos(self.rodar(sai(20000,'a',None),sai(30000,'b','a'),sai(25000,'c','c')))[:2],[['rastro trocado']]*2)

    def test_troca_desfeita_passa_sem_aviso(self):
        """Limite conhecido: duas trocas que se anulam antes da saída não deixam sinal."""
        ps=self.rodar(*(sai(20000+i,r,r) for i,r in enumerate('abc')))
        self.assertEqual({p.status for p in ps},{'hipotese'})

    def test_saida_nao_lida_ou_ausente(self):
        self.assertEqual(motivos(self.rodar(sai(20000,'a',None),sai(20001,'b','b'))),[['saída não lida'],[],['saída não lida']])
        sem_rastro=[obs(1,'A',None,'pegar','cafe')]
        self.assertEqual(fusao.prever(sem_rastro,[],['saida'])[0].status,'revisao')

    def test_entrada_repetida(self):
        with self.assertRaises(ValueError): self.rodar(sai(1,'a','a'),sai(2,'a','a'))

    def test_leitor_virtual(self):
        v=dict(entradas=[dict(visita=x,t_ms=0) for x in ('V1','V2','V3')],
               interacoes=[fisica.interacao(t,'A',x,'cafe','pegar',1) for t,x in ((9000,'V1'),(20000,'V2'))],
               cruzamentos=[dict(t_ms=10000,visitas=['V1','V2'])])
        r=rastros(1,['V1','V2','V3']); ver=lambda f:{s.rastro_entrada:(s.t_ms,s.rastro_saida) for s in sair(1,v,f)}
        self.assertEqual(ver({}),{r['V1']:(14000,r['V1']),r['V2']:(25000,r['V2']),r['V3']:(5000,r['V3'])})
        troca=dict(identidade=dict(troca_ao_cruzar=1))
        self.assertEqual(ver(troca),{r['V1']:(14000,r['V2']),r['V2']:(25000,r['V1']),r['V3']:(5000,r['V3'])})
        # A câmera e o leitor veem a mesma troca.
        self.assertEqual([o.rastro for o in observar(1,v,troca)],[r['V1'],r['V1']])
        self.assertEqual({x[1] for x in ver(dict(saida=dict(nao_lida=1))).values()},{None})
        self.assertNotIn('V1',''.join(s.model_dump_json() for s in sair(1,v,{})))

class Ganho(unittest.TestCase):
    """Peso padrão de 2000 g, válido por 30 minutos."""
    def ref(self,t,k,zona='A'): return Referencia(t_ms=t,zona=zona,leitura_g=round(2000*k))
    def pesos(self,o,*r): return [x.delta_g for x in fusao.corrigir_ganho(o,list(r),NOMINAL)]

    def test_corrige_pela_ultima_pesagem(self):
        o=[obs(t,'A','a','pegar','cafe',delta=-1030) for t in (10,20,30)]
        self.assertEqual({p.status for p in atual(o)},{'revisao'})
        # A leitura 10 vem antes da primeira pesagem e fica como está.
        self.assertEqual(self.pesos(o,self.ref(15,1.03),self.ref(25,1.0)),[-1030,-1000,-1030])
        # Cada zona tem a própria balança.
        self.assertEqual(self.pesos(o,self.ref(5,1.03,'B')),[-1030]*3)

    def test_pesagem_vencida_nao_corrige(self):
        v=NOMINAL.validade_referencia_ms
        o=[obs(t,'A','a','pegar','cafe',delta=-1030) for t in (v,v+1)]
        self.assertEqual(self.pesos(o,self.ref(0,1.03)),[-1000,-1030])

    def test_so_usa_o_passado(self):
        o=[obs(10,'A','a','pegar','cafe',delta=-1030)]
        base=self.pesos(o,self.ref(5,1.03))
        self.assertEqual(self.pesos(o,self.ref(5,1.03),self.ref(11,1.5)),base)
        self.assertEqual(self.pesos(o,self.ref(11,1.03)),[-1030])

    def test_sem_peso_continua_sem_peso(self):
        o=[obs(10,'A','a','pegar','cafe').model_copy(update=dict(delta_g=None))]
        self.assertEqual(self.pesos(o,self.ref(5,1.03)),[None])

    def test_exige_a_saida(self):
        with self.assertRaisesRegex(ValueError,'exige a conferência na saída'): fusao.prever([],[],['ganho','historico'])
        with self.assertRaises(ValueError): fusao.prever([],None)
        with self.assertRaises(ValueError): fusao.prever([],[],['outra'])

class RegraNova(unittest.TestCase):
    def dados(self,cenario,semente=7,visitas=400):
        c=CENARIOS[cenario]; v=fisica.gerar(semente,visitas,c['situacoes'])
        return v,observar(semente,v,c['falhas']),sair(semente,v,c['falhas'])

    def test_nunca_reatribui(self):
        """D34: nenhuma correção muda o rastro, e, sem mexer no peso, nenhuma hipótese nova aparece."""
        _,o,s=self.dados('combinado')
        antes={p.id:p for p in atual(o)}
        for p in fusao.prever(o,s,['historico','saida']):
            a=antes[p.id]
            self.assertEqual((p.rastro,p.zona,p.t_ms),(a.rastro,a.zona,a.t_ms))
            if p.status=='hipotese': self.assertEqual((a.status,p.sku,p.acao,p.unidades),('hipotese',a.sku,a.acao,a.unidades))
        nova=fusao.prever(o,s); origem={x.id:x for x in o}
        for p in nova:
            self.assertEqual(p.rastro,origem[p.id].rastro)
            if p.status=='hipotese': self.assertEqual((p.sku,p.acao),(origem[p.id].sku_visual,origem[p.id].acao))

    def test_menos_erros_de_identidade(self):
        v,o,s=self.dados('identidade')
        e=lambda ps:resumir([julgar(anotar(7,v),ps)])['indicadores']['erro_silencioso_por_mil']['numerador']
        self.assertGreater(e(atual(o)),20); self.assertLess(e(fusao.prever(o,s)),e(atual(o))/5)

    def test_ordem_do_arquivo_nao_importa(self):
        _,o,s=self.dados('combinado',visitas=100)
        self.assertEqual(fusao.prever(o[::-1],s[::-1]),fusao.prever(o,s))

class Comandos(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d=Path(d.name)
    def comando(self,*a):
        with redirect_stdout(io.StringIO()) as s: main([str(x) for x in a])
        return s.getvalue()

    def test_regra_escolhida(self):
        p=self.d/'a'; self.comando('gerar','--cenario','combinado','--semente',7,'--visitas',80,'--saida',p)
        self.comando('prever',p); padrao=(p/'previsoes.jsonl').read_bytes()
        self.comando('prever',p,'--regra','atual'); self.assertEqual((p/'previsoes.jsonl').read_bytes(),padrao)
        self.assertIn('Regra da fusão: atual.',self.comando('avaliar',p))
        self.comando('prever',p,'--regra','nova'); nova=(p/'previsoes.jsonl').read_bytes(); self.assertNotEqual(nova,padrao)
        self.assertIn(f'Regra da fusão: nova {fusao.VERSAO}.',self.comando('avaliar',p))
        # A previsão não lê a anotação.
        (p/'anotacao.jsonl').write_text('trocada',encoding='utf8'); (p/'cenario.json').unlink()
        self.comando('prever',p,'--regra','nova'); self.assertEqual((p/'previsoes.jsonl').read_bytes(),nova)
        # Sem a saída, a regra nova é recusada e a atual continua disponível.
        (p/'saidas.jsonl').unlink()
        with self.assertRaisesRegex(SystemExit,'exige saidas.jsonl'): self.comando('prever',p,'--regra','nova')
        self.comando('prever',p); self.assertEqual((p/'previsoes.jsonl').read_bytes(),padrao)

    def test_comparacao(self):
        self.assertTrue(all(s in etapas.AJUSTE for s in ensaios.COMPARACAO['ajuste']))
        self.assertTrue(all(s in etapas.AVALIACAO and s>1105 for s in ensaios.COMPARACAO['avaliacao']))
        with patch('httpx.Client',side_effect=AssertionError('bancada não chama a API')):
            d=ensaios.comparar('ajuste',30,self.d)
        self.assertEqual(set(d['cenarios']),set(CENARIOS)); texto=relatorio.comparacao(d)
        for n in CENARIOS: self.assertIn(f'`{n}`',texto)

    def test_criterio(self):
        x=lambda n,a,b:dict(indicadores=dict(erro_silencioso_por_mil=dict(numerador=n,ic95=[a,b])))
        c=lambda nome,a,n:ensaios.criterio(nome,a,n)['cumprido']
        # Regra 1.3.0: todo cenário precisa sair igual à 1.2.0, inclusive com menos erros.
        self.assertTrue(c('ideal',x(0,0,1),x(0,0,1))); self.assertFalse(c('duas_pessoas',x(50,40,60),x(10,5,15)))
        self.assertEqual(ensaios.criterio('ideal',x(0,0,1),x(0,0,1))['exigido'],'igual à anterior')
        with patch.object(ensaios,'EXIGEM_GANHO',('duas_pessoas',)),patch.object(ensaios,'EXIGEM_IGUAL',()):   # como avaliou a 1.2.0
            self.assertTrue(c('duas_pessoas',x(50,40,60),x(10,5,15)))
            self.assertFalse(c('duas_pessoas',x(50,40,60),x(35,25,45)))  # menor, mas os intervalos se sobrepõem
            self.assertTrue(c('ideal',x(0,0,1),x(0,0,1))); self.assertFalse(c('ideal',x(0,0,1),x(1,0,2)))

    def test_avaliacao_unica_por_versao(self):
        (self.d/f'avaliacao-regra-{fusao.VERSAO}.json').write_text('{}',encoding='utf8')
        with patch.object(ensaios,'rodar',side_effect=AssertionError('não pode rodar')), self.assertRaisesRegex(SystemExit,'já foi avaliada'):
            self.comando('ensaios','--comparar','avaliacao','--relatorio',self.d)

if __name__=='__main__':
    unittest.main()
