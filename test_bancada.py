import io,json,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from simulator.bancada.avaliador import julgar,resumir,wilson
import httpx
from demo import client,headers
from simulator.bancada import conferencia,ensaios,etapas,fisica,relatorio
from simulator.bancada.__main__ import main
from simulator.motor import Motor
from simulator.porta import Porta
from test_runs import Base,corpo
from simulator.bancada.modelos import Anotacao,Bruto,Entrada,Interacao,Observacao,Previsao,Referencia,Registro,Saida,Tabela,Vista
from simulator.bancada.campanha import Campanha
from simulator.bancada.previsor import prever
from simulator.bancada.sensores import CENARIOS,FALHAS,anotar,observar,rastros

def entrada(v,r,t=0): return Entrada(tipo='entrada',visita=v,rastro=r,t_ms=t)
def real(t,zona,visita,acao,unidades,sku): return Interacao(tipo='interacao',t_ms=t,zona=zona,visita=visita,acao=acao,unidades=unidades,sku=sku)
def hipotese(t,zona,rastro,acao,unidades,sku):
    return Previsao(id=f'o{t}',t_ms=t,previsto_ms=t+400,zona=zona,rastro=rastro,status='hipotese',motivos=[],sku=sku,acao=acao,unidades=unidades)
def revisao(t,zona,*motivos):
    return Previsao(id=f'o{t}',t_ms=t,previsto_ms=t+400,zona=zona,rastro=None,status='revisao',motivos=list(motivos),sku=None,acao=None,unidades=None)

class Avaliador(unittest.TestCase):
    """Caso pequeno calculado à mão: 5 visitas, 7 interações, 7 previsões."""
    def setUp(self):
        self.anotacao=[entrada(f'V{i}',r) for i,r in enumerate('abcde',1)]+[
            real(1000,'A','V1','pegar',1,'cafe'),     # certa
            real(5000,'B','V1','pegar',1,'arroz'),    # abstenção
            real(10000,'A','V2','pegar',2,'cafe'),    # errada: atribuída a V3
            real(20000,'B','V2','pegar',1,'arroz'),   # não detectada
            real(30000,'A','V3','pegar',1,'cafe'),    # certa
            real(35000,'B','V3','pegar',1,'arroz'),   # certa
            real(40000,'A','V3','devolver',1,'arroz')]# errada: vista como 2 cafés
        self.previsoes=[hipotese(1100,'A','a','pegar',1,'cafe'),revisao(5100,'B','visão inconclusiva'),
            hipotese(10100,'A','c','pegar',2,'cafe'),hipotese(30100,'A','c','pegar',1,'cafe'),
            hipotese(35100,'B','c','pegar',1,'arroz'),hipotese(40100,'A','c','devolver',2,'cafe'),
            hipotese(50000,'A','d','pegar',1,'cafe')]  # falsa

    def resumo(self,a=None,p=None): return resumir([julgar(a or self.anotacao,self.previsoes if p is None else p)])

    def test_contagens(self):
        r=self.resumo()
        self.assertEqual((r['visitas'],r['interacoes'],r['resultados'],r['falsas']),
                         (5,7,dict(certa=3,errada=2,abstencao=1,nao_detectada=1),1))
        self.assertEqual(r['erros_por_campo'],dict(visita=1,produto=1,acao=0,unidades=1))
        self.assertEqual(r['motivos'],{'visão inconclusiva':1})
        self.assertEqual(r['matriz'],dict(
            cafe=dict(cafe=3,arroz=0,abstencao=0,nao_detectada=0),
            arroz=dict(cafe=1,arroz=1,abstencao=1,nao_detectada=1),
            nenhum=dict(cafe=1,arroz=0,abstencao=0,nao_detectada=0)))

    def test_indicadores(self):
        i=self.resumo()['indicadores']
        f=lambda k:(i[k]['numerador'],i[k]['denominador'],i[k]['valor'])
        self.assertEqual(f('cobertura'),(5,7,.7143))
        self.assertEqual(f('acerto_quando_decide'),(3,6,.5))
        self.assertEqual(f('taxa_revisao'),(1,7,.1429))
        # V1 tem revisão. Sem revisão: V2 e V3 (arroz sobrando) e V4 errados, V5 vazio e certo.
        self.assertEqual(f('carrinho_completo'),(1,4,.25))
        self.assertEqual(f('erro_silencioso_por_mil'),(3,5,600))
        self.assertEqual(f('unidades_a_mais_por_mil'),(2,5,400))    # arroz em V3, café em V4
        self.assertEqual(f('unidades_omitidas_por_mil'),(3,5,600))  # 2 cafés e 1 arroz de V2
        self.assertEqual(self.resumo()['unidades_em_revisao'],1)
        self.assertEqual(i['atraso_p95_ms'],dict(amostra=6,valor=500))

    def test_wilson(self):
        for (k,n),esperado in {(5,7):(.3589,.9178),(3,6):(.1876,.8124),(0,10):(0,.2775)}.items():
            for a,b in zip(wilson(k,n),esperado): self.assertAlmostEqual(a,b,3)

    def test_intervalo_por_visita(self):
        # 100 de 1000 visitas com um erro: erro padrão de 9,49 por mil, intervalo perto de 81 a 119.
        a=[entrada(f'V{i}',f'r{i}') for i in range(1000)]
        p=[hipotese(i*9000,'A',f'r{i}','pegar',1,'cafe') for i in range(100)]
        x=self.resumo(a,p)['indicadores']['erro_silencioso_por_mil']
        self.assertEqual((x['numerador'],x['valor']),(100,100))
        self.assertTrue(77<x['ic95'][0]<86 and 114<x['ic95'][1]<123,x)
        # Nenhum erro observado não prova taxa zero.
        x=self.resumo(a,[])['indicadores']['erro_silencioso_por_mil']
        self.assertEqual((x['valor'],x['ic95']),(0,[0,3]))

    def test_sem_amostra(self):
        r=resumir([julgar([],[])])
        for k,x in r['indicadores'].items(): self.assertIsNone(x['valor'],k)

    def test_pareamento(self):
        um=[entrada('V1','a'),real(5000,'A','V1','pegar',1,'cafe')]
        soma=lambda p:self.resumo(um,p)
        h=lambda t,z='A':hipotese(t,z,'a','pegar',1,'cafe')
        self.assertEqual(soma([h(6000)])['resultados']['certa'],1)
        for p in ([h(6001)],[h(5000,'B')]):
            r=soma(p); self.assertEqual((r['resultados']['nao_detectada'],r['falsas']),(1,1))
        # Um para um: a mais próxima fica com a interação, mesmo que a outra acerte.
        r=soma([h(5500),revisao(5100,'A','x')])
        self.assertEqual((r['resultados']['abstencao'],r['falsas']),(1,1))

    def test_rastro_desconhecido_e_anotacao_invalida(self):
        a=[entrada('V1','a'),real(5000,'A','V1','pegar',1,'cafe')]
        r=self.resumo(a,[hipotese(5000,'A','zz','pegar',1,'cafe')])
        self.assertEqual((r['resultados']['errada'],r['erros_por_campo']['visita']),(1,1))
        x=r['indicadores']; self.assertEqual((x['unidades_a_mais_por_mil']['numerador'],x['unidades_omitidas_por_mil']['numerador']),(1,1))
        for ruim in (a+[entrada('V1','b')],a+[entrada('V2','a')],a+[real(1,'A','V9','pegar',1,'cafe')]):
            with self.assertRaises(ValueError): julgar(ruim,[])

def medir(verdade,falhas,semente=1001):
    return julgar(anotar(semente,verdade),prever(observar(semente,verdade,falhas)))

def rodar(cenario,visitas=300,semente=1001):
    c=CENARIOS[cenario]
    return medir(fisica.gerar(semente,visitas,c['situacoes']),c['falhas'],semente)

class Sensores(unittest.TestCase):
    def test_ideal(self):
        j=rodar('ideal')
        ab=[c for c in j['casos'] if c['zona'] in 'AB']
        self.assertGreater(len(ab),300)
        self.assertEqual({c['resultado'] for c in ab},{'certa'})
        # Na zona M, 1 arroz e 2 cafés têm o mesmo peso: a abstenção é da regra, não de falha de sensor.
        m=[c for c in j['casos'] if c['zona']=='M']
        self.assertEqual({c['resultado'] for c in m},{'certa','abstencao'})
        self.assertEqual({c['sku'] for c in m if c['resultado']=='certa'},{'cafe'})
        self.assertEqual({x for c in m for x in c['motivos']},{'peso ambíguo'})

    def test_verdade_fisica_coerente(self):
        for s in ({},CENARIOS['combinado']['situacoes']):
            v=fisica.gerar(7,400,s)
            self.assertEqual([x['t_ms'] for x in v['interacoes']],sorted(x['t_ms'] for x in v['interacoes']))
            entrou={x['visita']:x['t_ms'] for x in v['entradas']}
            maos,vez={},{}
            for x in v['interacoes']:
                self.assertGreater(x['t_ms'],entrou[x['visita']])
                self.assertGreaterEqual(x['t_ms']-vez.get(x['visita'],-9999),4000,'uma pessoa em dois lugares')
                vez[x['visita']]=x['t_ms']
                k=x['visita'],x['sku']
                maos[k]=maos.get(k,0)+x['unidades']*(1 if x['acao']=='pegar' else -1)
                self.assertGreaterEqual(maos[k],0,'devolveu o que não pegou')
            errada=any(x['acao']=='devolver' and fisica.CERTA[x['sku']]!=x['zona'] for x in v['interacoes'])
            self.assertEqual((errada,any(x['vizinho'] for x in v['interacoes'])),(bool(s),bool(s)))

    def test_uma_falha_nao_mexe_nas_outras(self):
        v=fisica.gerar(1001,300,CENARIOS['combinado']['situacoes'])
        copia=json.dumps(v)
        campos=dict(oclusao={'pessoas','sku_visual','acao','confianca','rastro','oclusao','desvio_ms','disponivel_ms'},
            ruido={'delta_g','estavel','desvio_ms'},deriva={'delta_g'},atraso={'desvio_ms','disponivel_ms'},
            confusao={'sku_visual','acao','confianca'},identidade={'rastro'},contagem={'pessoas','rastro','pessoas_janela'})
        self.assertEqual(set(campos)|{'saida'},set(FALHAS))
        # Sem a falha X, tudo que X não toca fica idêntico. Id e observações sem sinal algum ficam fora.
        por_t=lambda f:{(o.t_ms,o.zona):o.model_dump(exclude={'id'}) for o in observar(1001,v,f)}
        todas=por_t(FALHAS)
        self.assertEqual(por_t({k:p for k,p in FALHAS.items() if k!='saida'}),todas)  # o leitor da saída não toca nas observações
        for x in campos:
            sem=por_t({k:p for k,p in FALHAS.items() if k!=x})
            comum=todas.keys()&sem.keys()
            self.assertGreaterEqual(len(comum),len(todas)-2)
            mudou={c for k in comum for c in todas[k] if todas[k][c]!=sem[k][c]}
            self.assertTrue(mudou and mudou<=campos[x],(x,mudou))
        self.assertEqual(json.dumps(v),copia)

    def test_verdade_igual_em_todos_os_cenarios_de_sensor(self):
        base=fisica.gerar(1001,200)
        for n in ('oclusao','ruido','deriva','atraso','confusao','identidade'):
            self.assertEqual(fisica.gerar(1001,200,CENARIOS[n]['situacoes']),base)

    def test_cada_cenario_mostra_seu_efeito(self):
        erradas=lambda j:[c for c in j['casos'] if c['resultado']=='errada']
        for n in ('oclusao','ruido','deriva','atraso','confusao','prateleira_errada'):
            j=rodar(n); self.assertEqual(erradas(j),[],n)
            self.assertGreater(sum(c['resultado']=='abstencao' and c['zona']!='M' for c in j['casos']),0,n)
        for n in ('identidade','duas_pessoas'):
            self.assertIn('visita',{x for c in erradas(rodar(n)) for x in c['campos']},n)

    def test_rastro_nao_revela_visita(self):
        r=rastros(1001,[f'V{i:05d}' for i in range(1,301)])
        self.assertEqual(len(set(r.values())),300)
        self.assertLess(sum(v[1:]==x[1:] for v,x in r.items()),10)

class Ensaios(unittest.TestCase):
    def caso(self,**kw):
        """Uma interação de V1 vista pelos sensores, com a leitura da câmera forçada."""
        v=dict(entradas=[dict(visita='V1',t_ms=0),dict(visita='V2',t_ms=0)],interacoes=[fisica.interacao(9000,**kw['real'])],cruzamentos=[])
        r=rastros(1,['V1','V2'])
        o=[x.model_copy(update=kw.get('camera',{})) for x in observar(1,v,{})]
        if kw.get('rastro'): o=[x.model_copy(update=dict(rastro=r[kw['rastro']])) for x in o]
        return julgar(anotar(1,v),prever(o))['casos'][0]

    def test_erros_silenciosos_do_diagnostico(self):
        arroz=dict(zona='A',visita='V1',sku='arroz',acao='devolver',unidades=1)
        self.assertEqual(self.caso(real=arroz)['resultado'],'abstencao')
        c=self.caso(real=arroz,camera=dict(sku_visual='cafe'))
        self.assertEqual((c['resultado'],c['campos']),('errada',['produto','unidades']))
        dupla=dict(zona='A',visita='V1',sku='cafe',acao='pegar',unidades=1,vizinho='V2')
        self.assertEqual(self.caso(real=dupla)['resultado'],'abstencao')
        c=self.caso(real=dupla,camera=dict(pessoas=1),rastro='V2')
        self.assertEqual((c['resultado'],c['campos']),('errada',['visita']))
        # Achado novo: 2 cafés devolvidos em B pesam 1 arroz.
        dois=dict(zona='B',visita='V1',sku='cafe',acao='devolver',unidades=2)
        self.assertEqual(self.caso(real=dois)['resultado'],'abstencao')
        self.assertEqual(self.caso(real=dois,camera=dict(sku_visual='arroz'))['resultado'],'errada')
        self.assertEqual(self.caso(real=dois|dict(unidades=1),camera=dict(sku_visual='arroz'))['resultado'],'abstencao')

    def test_rf10_com_camera_correta(self):
        for nome,caso in fisica.RF10.items():
            r=resumir([medir(fisica.ensaio_rf10(1001,caso,200),{})])
            self.assertEqual((r['resultados']['certa'],r['resultados']['errada'],r['falsas']),(0,0,0),nome)
            self.assertGreater(r['resultados']['abstencao'],0)

class Arquivos(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.d=Path(d.name)

    def comando(self,*a):
        with redirect_stdout(io.StringIO()) as s: main([str(x) for x in a])
        return s.getvalue()

    def gerar(self,nome,semente=1001):
        self.comando('gerar','--cenario','combinado','--semente',semente,'--visitas',60,'--saida',self.d/nome)
        return self.d/nome

    def test_mesma_semente_mesmos_arquivos(self):
        a,b,c=self.gerar('a'),self.gerar('b'),self.gerar('c',1002)
        for p in (a,b,c): self.comando('prever',p); self.comando('avaliar',p)
        nomes={x.name for x in a.iterdir()}
        self.assertEqual(nomes,{'observacoes.jsonl','saidas.jsonl','referencias.jsonl','campanha.json','previsoes.jsonl','regra.json','anotacao.jsonl','cenario.json','relatorio.json','relatorio.md'})
        for n in nomes: self.assertEqual((a/n).read_bytes(),(b/n).read_bytes(),n)
        self.assertNotEqual((a/'previsoes.jsonl').read_bytes(),(c/'previsoes.jsonl').read_bytes())

    def test_previsao_nao_depende_da_anotacao(self):
        a=self.gerar('a'); self.comando('prever',a)
        antes=(a/'previsoes.jsonl').read_bytes()
        (a/'anotacao.jsonl').write_text('trocada',encoding='utf8'); (a/'cenario.json').unlink()
        self.comando('prever',a)
        self.assertEqual((a/'previsoes.jsonl').read_bytes(),antes)
        self.assertFalse({'visita','unidades'}&set(json.loads((a/'observacoes.jsonl').read_text(encoding='utf8').splitlines()[0])))

    def test_bancada_real_sem_cenario(self):
        a=self.gerar('a'); (a/'cenario.json').unlink()
        self.comando('prever',a)
        self.assertIn('origem dos dados não informada',self.comando('avaliar',a))

    def test_recusas(self):
        a=self.gerar('a')
        with self.assertRaises(SystemExit): self.gerar('a')
        with self.assertRaises(SystemExit): self.comando('avaliar',a)
        (a/'observacoes.jsonl').write_text('{}\n',encoding='utf8')
        with self.assertRaisesRegex(SystemExit,'linha 1'): self.comando('prever',a)
        with self.assertRaises(SystemExit): self.comando('conferir','../x')

    def test_ensaios_sem_api(self):
        with patch('httpx.Client',side_effect=AssertionError('bancada não chama a API')):
            d=ensaios.rodar([1001,1002],40,30,self.d)
        self.assertTrue(all(x['igual'] for x in d['piloto']))
        self.assertEqual(set(d['cenarios']),set(CENARIOS))
        for x in d['cenarios'].values():
            self.assertEqual(sum(x['resultados'].values()),x['interacoes'])
            self.assertEqual(x['visitas'],80)
            self.assertEqual(sum(x['matriz'][k][c] for k in ('cafe','arroz') for c in x['matriz'][k]),x['interacoes'])
        texto=relatorio.ensaios(d)
        for x in relatorio.AGUARDAM: self.assertIn(x,texto)
        with self.assertRaises(ValueError): ensaios.rodar([1],1,1,self.d)

    def test_relatorio(self):
        vazio=relatorio.uma_avaliacao(dict(cenario=None,**resumir([julgar([],[])])))
        self.assertEqual(vazio.count('Sem amostra'),8)
        # Arredondar não pode esconder um erro.
        self.assertEqual([relatorio.porcento(x) for x in (1,.9997,.5,.0003,0)],['100,0%','99,97%','50,0%','0,03%','0,0%'])

    def test_contratos(self):
        for m in (Observacao,Anotacao,Previsao,Saida,Campanha,Referencia,Bruto,Registro,Vista,Tabela):
            self.assertEqual(json.loads(Path(f'contracts/bancada/{m.__name__.lower()}.json').read_text(encoding='utf8')),m.model_json_schema())
        self.assertFalse(set(etapas.AJUSTE)&set(etapas.AVALIACAO))

class Conferencia(Base):
    def rodar(self,id,fisico={},ao_enviar=None,**parametros):
        http=httpx.Client(base_url=self.servidor(),timeout=10,trust_env=False); self.addCleanup(http.close)
        class Observada(Porta):
            n=0
            def enviar(self,*a):
                r=super().enviar(*a); self.n+=1
                if ao_enviar: ao_enviar(self)
                return r
        p=Observada(http)
        c=corpo(id=id,**(dict(clientes=6,itens_por_cliente=2,prob_devolucao=.3)|parametros))
        r=p.criar(c)
        verdade=[dict(fisico=fisico)] if fisico else []
        p.motor=Motor(r['planta'],42,c['parametros'],p,verdade.append,fisico=fisico)
        p.motor.rodar()
        p.encerrar()
        metodos=[]
        with httpx.Client(base_url=http.base_url,timeout=10,trust_env=False,
                          event_hooks=dict(request=[lambda q:metodos.append(q.method)])) as leitura:
            snap,registros=conferencia.buscar(leitura,r['run_id'])
        self.assertEqual(set(metodos),{'GET'})
        return snap,conferencia.conferir(snap,registros,verdade),verdade,p

    def test_sem_estoque_fisico(self):
        _,c,v,_=self.rodar('x')
        self.assertEqual((c['iguais'],c['a_mais'],c['omitidas'],c['desistencias']),(6,0,0,0))
        self.assertIsNone(c['estoque']['cafe']['real'])
        self.assertNotIn('fisico',json.dumps(v))

    def test_prateleira_vazia_e_contagem_errada(self):
        real=[]
        def repor(p):
            if p.n==12:
                real.append(p.motor.fisico['cafe'])
                for o in (dict(id='t1',tipo='reservar',zona='A'),
                          dict(id='t2',tipo='confirmar',tarefa='t1',contado=real[0]+2,reposto=3,base=p.cursor)):
                    client.post(f'/v1/runs/{p.run}/shelf',headers=headers('rio-repositor'),json=o).raise_for_status()
        snap,c,v,p=self.rodar('f',dict(cafe=2),repor,clientes=12)
        self.assertGreater(c['desistencias'],0)
        self.assertEqual([(x['contado'],x['real'],x['diferenca']) for x in c['contagens']],[(real[0]+2,real[0],2)])
        self.assertEqual(c['estoque']['cafe'],dict(saldo=snap['estoque']['cafe']['saldo'],real=p.motor.fisico['cafe']+3))
        self.assertEqual(c['estoque']['cafe']['saldo']-c['estoque']['cafe']['real'],2)
        self.assertGreaterEqual(c['estoque']['cafe']['real'],0)
        self.assertIsNone(c['estoque']['arroz']['real'])
        self.assertEqual(c['iguais'],len(c['visitas']))
        self.assertIn('| +2 |',conferencia.texto(c))
        # O estoque físico não vai para a API.
        self.assertNotIn('fisico',json.dumps(snap))

    def test_revisor_ignora_retirada_real(self):
        class Ignora(Porta):
            def esperar_revisao(self,sessao):
                s=client.get(f'/v1/runs/{self.run}',headers=headers('rio-revisor')).json()['sessoes'][sessao]
                return client.post(f'/v1/runs/{self.run}/events',headers=headers('rio-revisor'),json=dict(evento=dict(
                    id=f"{sessao}-{s['seq']+1}",session=sessao,seq=s['seq']+1,kind='revisar',decisao='ignorar'))).json()['estado']
        with patch.object(Porta,'esperar_revisao',Ignora.esperar_revisao):
            _,c,_,_=self.rodar('i',clientes=2,itens_por_cliente=1,prob_devolucao=0,prob_divergencia=1)
        self.assertEqual((c['iguais'],c['a_mais'],c['omitidas']),(0,0,2))

    def test_execucao_aberta_ou_verdade_incompleta(self):
        run=self.criar(id='aberta')
        with self.assertRaises(conferencia.SemDados): conferencia.buscar(client,run)
        snap=dict(run_id='r',id='x',sessoes={},estoque={})
        with self.assertRaises(conferencia.SemDados):
            conferencia.conferir(snap,[dict(cursor=1,evento=dict(id='c1-1',kind='abrir'))],[])

if __name__=='__main__':
    unittest.main()
