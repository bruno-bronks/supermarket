import http.client,io,json,socket,tempfile,threading,unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from simulator.bancada import anotar,captura,conciliacao,equipamentos,etapas,fusao,previsor
from simulator.bancada.__main__ import main
from simulator.bancada.avaliador import julgar,resumir
from simulator.bancada.campanha import NOMINAL
from simulator.bancada.modelos import Anular,Entrada,Leitor,MarcaEmbalagem,MarcaPulseira,Marco,Operador,Peso,Quadro,Visto

C=NOMINAL.model_copy(update=dict(marcadores=dict(E1='cafe',E2='cafe',E3='arroz')))

def balanca(*trechos,zona='A',ate=10000,fora=()):
    """trechos: (instante, gramas). Uma leitura a cada 100 ms, menos nos períodos fora."""
    return [Peso(tipo='peso',t_ms=t,zona=zona,gramas=next(g for a,g in reversed(trechos) if a<=t))
            for t in range(0,ate+1,100) if not any(a<=t<=b for a,b in fora)]
def camera(*marcas,quem=('P1',),zona='A',ate=10000,fora=()):
    """marcas: (código, instante em que muda, de, para)."""
    return [Quadro(tipo='quadro',t_ms=t,embalagens=[MarcaEmbalagem(codigo=c,zona=zona,lugar=b if t>=m else a) for c,m,a,b in marcas],
                   pulseiras=[MarcaPulseira(codigo=p,zona=zona) for p in quem]) for t in range(0,ate+1,100) if not any(a<=t<=b for a,b in fora)]
def leitor(t,ponto,cartao,pulseira): return Leitor(tipo='leitor',t_ms=t,ponto=ponto,cartao=cartao,pulseira=pulseira)
def operador(t,acao,zona=None): return Operador(tipo='operador',t_ms=t,acao=acao,zona=zona)
PEGOU=('E1',5100,'prateleira','mao')
ENTROU=[leitor(0,'entrada','C1','P1')]

class Captura(unittest.TestCase):
    def um(self,*eventos,campanha=C):
        r=captura.montar([e for x in eventos for e in x],campanha); self.assertEqual(len(r['observacoes']),1,r['observacoes'])
        return r['observacoes'][0],r
    def revisao(self,o): return previsor.prever([o],C.regra())[0].motivos

    def test_retirada(self):
        o,r=self.um(ENTROU,balanca((0,9000),(5000,8500)),camera(PEGOU))
        self.assertEqual((o.t_ms,o.delta_g,o.desvio_ms,o.sku_visual,o.acao,o.pessoas,o.rastro,o.estavel,o.oclusao),(5000,-500,100,'cafe','pegar',1,'mP1-1',True,False))
        p=previsor.prever([o],C.regra())[0]; self.assertEqual((p.status,p.sku,p.unidades),('hipotese','cafe',1))
        self.assertGreaterEqual(o.disponivel_ms,5400); self.assertEqual(r['avisos'],{'visita sem saída lida':1})

    def test_devolucao(self):
        o,_=self.um(ENTROU,balanca((0,8500),(5000,9000)),camera(('E1',5100,'mao','prateleira')))
        self.assertEqual((o.delta_g,o.acao),(500,'devolver'))

    def test_sinal_ausente_nao_e_inventado(self):
        """Aceite: com um equipamento fora, a leitura vai para revisão."""
        peso,cam=balanca((0,9000),(5000,8500)),camera(PEGOU)
        o,_=self.um(ENTROU,peso)                                             # sem câmera
        self.assertEqual((o.pessoas,o.rastro,o.sku_visual,o.acao,o.confianca,o.desvio_ms,o.oclusao),(0,None,None,None,0,None,True)); self.assertTrue(self.revisao(o))
        o,r=self.um(ENTROU,cam)                                              # sem balança
        self.assertEqual((o.delta_g,o.estavel,o.desvio_ms),(None,False,None)); self.assertTrue(self.revisao(o))
        self.assertEqual(r['avisos']['movimento visto sem variação de peso'],1)
        o,_=self.um(ENTROU,balanca((0,9000),(5000,8500),fora=[(4600,5400)]),cam)  # a balança caiu durante o gesto
        self.assertEqual(o.delta_g,None); self.assertTrue(self.revisao(o))
        o,_=self.um(ENTROU,peso,camera(PEGOU,quem=()))                       # ninguém com pulseira
        self.assertEqual((o.pessoas,o.rastro),(0,None)); self.assertTrue(self.revisao(o))
        o,_=self.um(ENTROU,peso,camera(PEGOU,quem=('P1','P2')))
        self.assertEqual(o.pessoas,2); self.assertTrue(self.revisao(o))

    def test_marcador_desconhecido_ou_gestos_opostos(self):
        peso=balanca((0,9000),(5000,8500))
        o,r=self.um(ENTROU,peso,camera(('ZZ',5100,'prateleira','mao')))
        self.assertEqual((o.sku_visual,o.acao),(None,None)); self.assertEqual(r['avisos']['embalagem com marcador fora da campanha'],1)
        o,_=self.um(ENTROU,peso,camera(PEGOU,('E3',5200,'mao','prateleira')))
        self.assertEqual((o.sku_visual,o.acao,o.confianca),(None,None,0))

    def test_balanca(self):
        ver=lambda *a,**k:[(m['inicio'],m['delta'],m['estavel']) for m in captura.mudancas(balanca(*a,**k))]
        self.assertEqual(ver((0,9000)),[])
        self.assertEqual(ver((0,9000),(3000,8980),(6000,8960)),[])                       # deriva lenta não é retirada
        self.assertEqual(ver((0,9000),(3000,8500),(3800,9000)),[(3000,-500,True),(3800,500,True)])
        self.assertEqual(ver((0,9000),(3000,8500),(3300,8000)),[(3000,-1000,True)])      # duas retiradas antes de assentar
        self.assertEqual(ver((0,9000),(3000,9040),(3300,9000)),[])                       # encostou e soltou
        self.assertEqual(ver((0,9000),(9800,8500)),[(9800,None,False)])                  # acabou antes de assentar
        self.assertEqual(ver((0,9000),(5000,8500),fora=[(4000,6000)]),[(6100,None,True)])
        agitada=balanca((0,9000))[:30]+[Peso(tipo='peso',t_ms=t,zona='A',gramas=9000+(t//100%2)*200) for t in range(3000,8000,100)]
        self.assertEqual([(m['delta'],m['estavel']) for m in captura.mudancas(agitada)],[(None,False)])

    def test_embalagem_sumida_nao_tem_instante(self):
        """Pega durante a falha da câmera e vista depois na mão: não há como dizer quando saiu."""
        self.assertEqual(captura.movimentos(camera(('E1',5100,'prateleira','mao'),fora=[(4000,7000)])),[])
        self.assertEqual(len(captura.movimentos(camera(PEGOU,fora=[(4600,5400)]))),1)
        pisca=camera(('E1',99999,'prateleira','mao')); pisca[50]=camera(('E1',0,'mao','mao'))[50]
        self.assertEqual(captura.movimentos(pisca),[])   # uma leitura isolada não vale

    def test_leitores(self):
        r=captura.montar([leitor(0,'entrada','C1','P1'),leitor(900,'entrada','C1','P1'),leitor(1000,'entrada','C2','P2'),
            leitor(20000,'saida','C1','P2'),leitor(21000,'saida','C2',None),leitor(22000,'saida','C9','P3'),
            leitor(60000,'entrada','C1','P1'),leitor(70000,'entrada','C3',None)],C)
        self.assertEqual([(e.visita,e.rastro) for e in r['entradas']],[('C1-1','mP1-1'),('C2-1','mP2-1'),('C1-2','mP1-2')])
        self.assertEqual([(s.rastro_entrada,s.rastro_saida) for s in r['saidas']],[('mP1-1','mP2-1'),('mP2-1',None)])
        self.assertEqual(r['avisos'],{'entrada sem pulseira lida':1,'saída sem entrada lida':1,'visita sem saída lida':1})
        self.assertNotIn('C1',''.join(s.model_dump_json() for s in r['saidas']))   # a previsão não recebe o cartão

    def test_peso_padrao(self):
        r=lambda g,*x:captura.montar(balanca((0,9000),(4000,9000+g),(7000,9000))+list(x),C)
        marcas=operador(3000,'referencia_inicio','A'),operador(9000,'referencia_fim','A')
        x=r(2040,*marcas); self.assertEqual([(a.t_ms,a.leitura_g) for a in x['referencias']],[(4400,2040)]); self.assertEqual(x['observacoes'],[])
        x=r(1000,*marcas); self.assertEqual((x['referencias'],x['avisos']),([],{'pesagem do peso padrão descartada':1}))
        # Sem o aviso do operador, é uma mudança de peso como outra qualquer.
        self.assertEqual(len(r(2040)['observacoes']),2)
        self.assertEqual(r(2040,marcas[0])['avisos'],{'pesagem do peso padrão sem fim':1})

    def test_ordem_nao_importa(self):
        e,c,_=equipamentos.simular(7,10); self.assertEqual(captura.montar(e[::-1],c),captura.montar(e,c))

def perfeito(verdade,marcos,atraso):
    return ([Marco(tipo='marco',id=f'm{i}',t_ms=t+atraso) for i,t in enumerate(marcos)]+
            [Visto(tipo='interacao',id=f'i{i}',**x|dict(t_ms=x['t_ms']+atraso)) for i,x in enumerate(verdade)])

class Cadeia(unittest.TestCase):
    """Equipamento simulado → captura → conciliação → regra → avaliação."""
    def medir(self,falha):
        e,c,v=equipamentos.simular(101,80,falha); r=captura.montar(e,c)
        _,a=conciliacao.conciliar([perfeito(v,r['marcos'],d) for d in (5000,900000)],r['marcos'],r['entradas'],[])
        regras=dict(atual=previsor.prever(r['observacoes'],c.regra()),nova=fusao.prever(r['observacoes'],r['saidas'],campanha=c,referencias=r['referencias']),
                    anterior=fusao.prever(r['observacoes'],r['saidas'],fusao.ANTERIOR[1],campanha=c,referencias=r['referencias']))
        return {k:resumir([julgar(a,p,c.tolerancia_pareamento_ms)])['resultados'] for k,p in regras.items()},r

    def test_cada_falha(self):
        base,_=self.medir('nenhuma'); self.assertGreater(base['anterior']['certa'],100)
        # Janela de 1,5 s: menor que o intervalo entre clientes na mesma zona, ela não alcança o próximo (17-contrato-duas-pessoas.md).
        self.assertEqual(base['nova'],base['anterior'])
        for f,regra in (('nenhuma','atual'),('nenhuma','nova'),('camera','nova'),('balanca','nova'),('saida','nova'),('deriva','nova')):
            x,r=self.medir(f); self.assertEqual(x[regra]['errada'],0,(f,regra))
            if f in ('camera','balanca','saida'): self.assertGreater(x['nova']['abstencao'],base['nova']['abstencao'],f)
            if f in ('camera','balanca'): self.assertTrue(any(k.startswith('interrupção') for k in r['avisos']),f)
            if f=='deriva': self.assertGreater(x['nova']['certa'],x['atual']['certa'])
        x,_=self.medir('troca'); self.assertGreater(x['atual']['errada'],10); self.assertLess(x['nova']['errada'],x['atual']['errada']/4)

def visto(id,t,cartao='C1',sku='cafe',acao='pegar',unidades=1,zona='A'): return Visto(tipo='interacao',id=id,t_ms=t,zona=zona,cartao=cartao,sku=sku,acao=acao,unidades=unidades)
MARCOS=[1000,14000,40000,47000]
def caderno(*vistos,relogio=0): return [Marco(tipo='marco',id=f'm{i}',t_ms=t+relogio) for i,t in enumerate(MARCOS)]+[v.model_copy(update=dict(t_ms=v.t_ms+relogio)) if isinstance(v,Visto) else v for v in vistos]

class Conciliacao(unittest.TestCase):
    entradas=[Entrada(tipo='entrada',visita=f'C{i}-1',rastro=f'mP{i}-1',t_ms=0) for i in (1,2)]+[Entrada(tipo='entrada',visita='C1-2',rastro='mP1-2',t_ms=30000)]
    def rodar(self,a,b,*decisoes): return conciliacao.conciliar([a,b],MARCOS,self.entradas,[conciliacao.Decisao(**d) for d in decisoes])

    def test_relogios_e_visita_pelo_horario(self):
        v=[visto('a',5000),visto('b',35000)]
        r,x=self.rodar(caderno(*v,relogio=7_000_000),caderno(*v,relogio=-900))
        self.assertEqual([(i.visita,i.t_ms) for i in x if i.tipo=='interacao'],[('C1-1',5000),('C1-2',35000)])
        self.assertEqual((r['iguais'],r['pendentes'],r['concordancia']['valor']),(2,0,1))

    def test_relogio_sem_encaixe(self):
        bom=caderno(visto('a',5000))
        for ruim in ([visto('a',5000)],[m for m in bom if m.id in ('m0','m1','a')],
                     [Marco(tipo='marco',id=f'm{i}',t_ms=t) for i,t in enumerate((0,100000,300000,700000))]):
            with self.assertRaisesRegex(ValueError,'Anotador 2'): self.rodar(bom,ruim)
        # Marcos a intervalos iguais encaixam em mais de um lugar.
        with self.assertRaisesRegex(ValueError,'sem encaixe único'): conciliacao.acertar([0,10000,20000,30000],[0,10000,20000])

    def test_divergencias(self):
        a=caderno(visto('a',5000),visto('b',10000),visto('c',20000,'C2'),visto('d',25000,'C2'))
        b=caderno(visto('a',5100),visto('b',10100,unidades=2),visto('e',22500,'C2'),visto('d',25000,'C2'))
        r,x=self.rodar(a,b); self.assertIsNone(x)
        # a e d iguais; b com unidades diferentes; c e e distantes demais para serem a mesma.
        self.assertEqual((r['iguais'],r['divergentes'],r['pendentes'],r['concordancia']['numerador'],r['concordancia']['denominador']),(2,3,3,2,5))
        ids=[d['id'] for d in r['divergencias']]; self.assertEqual([d['campos'] for d in r['divergencias']],[['unidades'],[],[]])
        tudo=[dict(id=ids[0],escolha='2'),dict(id=ids[1],escolha='nenhuma'),dict(id=ids[2],escolha='outra',cartao='C1',sku='arroz',acao='pegar',unidades=3)]
        r,x=self.rodar(a,b,*tudo); self.assertEqual((r['pendentes'],r['concordancia']['valor']),(0,.4))  # decidir não melhora a concordância
        self.assertEqual([(i.visita,i.sku,i.unidades) for i in x if i.tipo=='interacao'],[('C1-1','cafe',1),('C1-1','cafe',2),('C1-1','arroz',3),('C2-1','cafe',1)])
        self.assertEqual(self.rodar(a,b,*tudo,dict(id=ids[0],escolha='1'))[1][4].unidades,1)   # vale a última decisão
        with self.assertRaisesRegex(ValueError,'não registrou nada'): self.rodar(a,b,dict(id=ids[1],escolha='2'))
        with self.assertRaisesRegex(ValueError,'informe cartão'): self.rodar(a,b,dict(id=ids[1],escolha='outra',sku='cafe'))
        # Se o registro muda, a decisão antiga não serve.
        b[5]=b[5].model_copy(update=dict(unidades=3)); self.assertEqual(self.rodar(a,b,*tudo)[0]['decisoes_sem_uso'],[ids[0]])

    def test_retiradas_cruzadas(self):
        """Duas pessoas em sequência, anotadas em ordem trocada: são as mesmas duas interações."""
        a=caderno(visto('a',5000),visto('b',5900,'C2')); b=caderno(visto('a',5800),visto('b',5100,'C2'))
        self.assertEqual(self.rodar(a,b)[0]['iguais'],2)

    def test_anulacao_e_cartao_sem_entrada(self):
        a=caderno(visto('x',5000,unidades=9),Anular(tipo='anular',id='y',alvo='x'),visto('a',5000,'C7'))
        r,x=self.rodar(a,caderno(visto('a',5000,'C7'))); self.assertEqual((r['iguais'],r['sem_entrada']),(1,['C7']))
        self.assertEqual([i.visita for i in x if i.tipo=='interacao'],['C7-0'])
        julgar(x,[])   # o avaliador aceita

class Tela(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d=Path(d.name)
        self.s=anotar.servidor(self.d,1,0); self.porta=self.s.server_port
        t=threading.Thread(target=self.s.serve_forever,daemon=True); t.start()
        self.addCleanup(t.join); self.addCleanup(self.s.server_close); self.addCleanup(self.s.shutdown)
    def pedir(self,metodo,rota,corpo=None,**cab):
        c=http.client.HTTPConnection('127.0.0.1',self.porta,timeout=5)
        padrao={'Origin':f'http://127.0.0.1:{self.porta}','Content-Type':'application/json'} if metodo=='POST' else {}
        c.request(metodo,rota,None if corpo is None else json.dumps(corpo),{k:v for k,v in (padrao|cab).items() if v is not None})
        r=c.getresponse(); b=r.read(); c.close(); return r,b
    M=dict(tipo='marco',id='m1',t_ms=5)

    def test_grava_so_no_proprio_arquivo(self):
        for n in ('previsoes.jsonl','observacoes.jsonl','anotador-2.jsonl'): (self.d/n).write_text('segredo',encoding='utf8')
        self.assertEqual(self.pedir('POST','/registros',self.M)[0].status,200); self.assertEqual(self.pedir('POST','/registros',self.M)[0].status,200)
        self.assertEqual(self.pedir('POST','/registros',self.M|dict(t_ms=6))[0].status,409)
        self.assertEqual(self.pedir('POST','/registros',dict(tipo='anular',id='a1',alvo='nada'))[0].status,409)
        self.assertEqual(self.pedir('POST','/registros',dict(tipo='anular',id='a1',alvo='m1'))[0].status,200)
        self.assertEqual(len((self.d/'anotador-1.jsonl').read_text(encoding='utf8').splitlines()),2)
        self.assertEqual(len(json.loads(self.pedir('GET','/registros')[1])),2)
        self.assertEqual(len(anotar.Caderno(self.d,1).linhas),2)   # reabrir continua de onde parou
        for rota in ('/previsoes.jsonl','/../previsoes.jsonl','/anotador-2.jsonl','/registros?x=1'):
            r,b=self.pedir('GET',rota); self.assertEqual(r.status,404); self.assertNotIn(b'segredo',b)

    def test_so_a_propria_pagina(self):
        self.assertEqual(self.s.server_address[0],'127.0.0.1')
        for cab in (dict(Origin='https://exemplo.invalid'),dict(Origin=None),dict(Host='exemplo.invalid')):
            self.assertEqual(self.pedir('POST','/registros',self.M,**cab)[0].status,403,cab)
        self.assertEqual(self.pedir('GET','/registros',Host='exemplo.invalid')[0].status,403)
        self.assertEqual(self.pedir('POST','/registros',self.M,**{'Content-Type':'text/plain'})[0].status,413)
        self.assertEqual(self.pedir('POST','/registros',self.M|dict(nome='x'*5000))[0].status,413)
        self.assertEqual(self.pedir('POST','/registros',self.M|dict(nome='Ana'))[0].status,422)
        r,b=self.pedir('GET','/'); self.assertIn("default-src 'none'",r.headers['Content-Security-Policy']); self.assertNotIn(b'{{',b)
        self.assertFalse((self.d/'anotador-1.jsonl').exists())

    def test_recusa_le_o_corpo(self):
        """No Windows, recusar sem ler o corpo derrubava a conexão às vezes (18 em 600 pedidos antes da correção)."""
        grande=self.M|dict(nome='x'*3000)
        for _ in range(100):
            self.assertEqual(self.pedir('POST','/registros',grande,Origin='https://exemplo.invalid')[0].status,403)
            self.assertEqual(self.pedir('POST','/registros',grande,**{'Content-Type':'text/plain'})[0].status,413)
            self.assertEqual(self.pedir('POST','/outra',grande)[0].status,404)
        with socket.create_connection(('127.0.0.1',self.porta),timeout=5) as s:   # corpo enorme anunciado: recusa sem esperar por ele
            s.sendall(f'POST /registros HTTP/1.1\r\nHost: 127.0.0.1:{self.porta}\r\nOrigin: http://127.0.0.1:{self.porta}\r\nContent-Type: application/json\r\nContent-Length: {anotar.DESCARTE+1}\r\n\r\n'.encode())
            r=http.client.HTTPResponse(s); r.begin()
            self.assertEqual((r.status,r.headers['Connection']),(413,'close'))
        self.assertEqual(self.pedir('POST','/registros',self.M)[0].status,200)   # a tela segue atendendo

class Comandos(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d=Path(d.name)
    def comando(self,*a):
        with redirect_stdout(io.StringIO()) as s: main([str(x) for x in a])
        return s.getvalue()

    def test_do_inicio_ao_fim(self):
        p=self.d/'e'; saida=self.comando('capturar',p,'--equipamento','simulado','--semente',101,'--visitas',40,'--anotadores'); self.assertIn('equipamento simulado',saida)
        with self.assertRaisesRegex(SystemExit,'Concilie os anotadores antes'): self.comando('prever',p)
        self.assertIn('sem decisão',self.comando('conciliar',p)); self.assertFalse((p/'anotacao.jsonl').exists())
        with self.assertRaisesRegex(SystemExit,'Não há divergência'): self.comando('resolver',p,'abc','--escolha','1')
        self.assertFalse((p/'decisoes.jsonl').exists())
        for d in json.loads((p/'conciliacao.json').read_text(encoding='utf8'))['divergencias']:
            texto=self.comando('resolver',p,d['id'],'--escolha','1' if d['anotador_1'] else '2')
        self.assertIn('Anotação pronta',texto)
        self.comando('prever',p,'--regra','nova'); r=self.comando('avaliar',p)
        for x in ('equipamento simulado','anotadores também são simulados','equipamento-simulado','concordância','Aguardam bancada real'): self.assertIn(x,r)
        with self.assertRaisesRegex(SystemExit,'Já existem previsões'): self.comando('conciliar',p)
        with self.assertRaisesRegex(SystemExit,'não está vazia'): self.comando('capturar',p,'--equipamento','simulado')

    def test_pasta_do_projeto(self):
        for c in (['capturar',etapas.RAIZ/'dados'/'x','--equipamento','simulado'],['anotar',etapas.RAIZ/'dados'/'x','--anotador',1],
                  ['calibrar','m.jsonl','--saida',etapas.RAIZ/'docs'/'campanha.json','--id','c','--validade-dias',30]):
            with self.assertRaisesRegex(SystemExit,'pública'): self.comando(*c)

    def test_calibrar(self):
        m=self.d/'m.jsonl'; m.write_text(''.join(json.dumps(dict(sku=s,peso_g=g))+'\n' for s,g in (('cafe',500.0),('arroz',1000.0)) for _ in range(30)),encoding='utf8')
        x=self.d/'x.json'; x.write_text(json.dumps(dict(marcadores=dict(E1='cafe'),equipamentos=[dict(id='b1',tipo='balanca',zona='A')])),encoding='utf8')
        c=self.d/'campanha.json'; args=['calibrar',m,'--saida',c,'--id','c1','--validade-dias',30,'--detalhes',x]
        self.assertIn('não separa 1 arroz de 2 cafe',self.comando(*args))
        d=json.loads(c.read_text(encoding='utf8')); self.assertEqual((d['simulada'],d['marcadores'],d['equipamentos'][0]['id']),(False,{'E1':'cafe'},'b1'))
        with self.assertRaisesRegex(SystemExit,'já existe'): self.comando(*args)
        m.write_text('{"sku":"cafe","peso_g":500.0}\n',encoding='utf8'); c.unlink()
        with self.assertRaisesRegex(SystemExit,'1 embalagens'): self.comando(*args)

    def test_sem_rede_nem_api(self):
        with patch('httpx.Client',side_effect=AssertionError('não chama a API')): self.comando('capturar',self.d/'r','--equipamento','simulado','--visitas',5)

if __name__=='__main__':
    unittest.main()
