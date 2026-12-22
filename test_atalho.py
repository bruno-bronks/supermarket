"""Estado guardado das execuções (D55 a D60): mesmo resultado com e sem o atalho. Contrato em docs/twin/16-contrato-gravacao.md.

Rodam nos dois bancos, como test_runs. RETAIL_ATALHO=0 desliga o atalho."""
import os,unittest
from contextlib import closing,contextmanager
from unittest.mock import patch
import banco,runs
from banco_teste import PG,bruto
from demo import client,headers
from test_runs import Base,corpo

servidor=unittest.skipUnless(PG,'precisa de RETAIL_TESTE_PG')
guardando=unittest.skipUnless(runs.Atalho.ligado(),'confere o próprio atalho, desligado por RETAIL_ATALHO=0')
LEITURAS=(('','rio-revisor'),('/queue','rio-revisor'),('/shelf','rio-repositor'),('/analytics','rio-gestor'))

@contextmanager
def desligado():
    with patch.dict(os.environ,RETAIL_ATALHO='0'): yield

def limpo(x,ids=()):
    """Sem o que muda a cada leitura ou execução: horário da leitura e identificadores da execução."""
    if isinstance(x,dict):
        return {k:limpo(v,ids) for k,v in x.items() if k not in ('lida_em','run_id') and not (k=='id' and v in ids)}
    if isinstance(x,list):
        return [limpo(v,ids) for v in x]
    return x

def cru(sql,*valores):
    """Altera o banco do teste por fora da API, como outro processo ou uma restauração."""
    with bruto() as con:
        con.execute(sql.replace('?','%s') if PG else sql,valores)
        if not PG: con.commit()

class Atalho(Base):
    def leituras(self,run):
        return [limpo(client.get(f'/v1/runs/{run}{r}',headers=headers(p)).json()) for r,p in LEITURAS]

    def conferir(self,run):
        """Cada leitura com o atalho é igual à reconstrução completa."""
        com=self.leituras(run)
        with desligado(): sem=self.leituras(run)
        self.assertEqual(com,sem)
        return com[0]

    def guardado(self,run):
        return next((p for (_,r,*_),(p,_) in runs.ATALHO.guardados.items() if r==run),None)

class Equivalencia(Atalho):
    def roteiro(self,id):
        """Recusas, reenvio, sem saldo, contagem, revisão justificada e encerramento. Devolve as respostas e confere cada passo."""
        self.t={}
        r=client.post('/v1/runs',headers=headers('rio-edge'),json=corpo(id,clientes=3,estoque_inicial=dict(arroz=1))).json()
        run,saida=r['run_id'],[limpo(r,(id,))]
        zona=next(z['zona'] for z in client.get(f'/v1/runs/{run}/shelf',headers=headers('rio-repositor')).json()['zonas'] if z['sku']=='arroz')
        def passo(resposta):
            saida.append((resposta.status_code,limpo(resposta.json())))
            self.conferir(run)
        def prateleira(**c):
            passo(client.post(f'/v1/runs/{run}/shelf',headers=headers('rio-repositor'),json=c))
        for s in ('c1','c2'): passo(self.enviar(run,s,1,'abrir'))
        passo(self.obs(run,'c1',2))
        passo(self.obs(run,'c2',2,'devolver'))   # recusa da regra
        passo(self.obs(run,'c2',2))              # sem saldo: pendência
        passo(self.obs(run,'c1',3,sku='cafe'))   # outra visita aguarda revisão
        passo(self.obs(run,'c2',2))              # reenvio
        prateleira(id='t1',tipo='reservar',zona=zona)
        prateleira(id='t1',tipo='reservar',zona=zona)   # reenvio
        cursor=client.get(f'/v1/runs/{run}',headers=headers('rio-revisor')).json()['cursor']
        prateleira(id='t2',tipo='confirmar',tarefa='t1',contado=0,reposto=5,base=cursor)
        passo(client.post(f'/v1/runs/{run}/events',headers=headers('rio-revisor'),json=dict(
            evento=dict(id='c2-3',session='c2',seq=3,kind='revisar',decisao='pegar'),justificativa='contagem_fisica')))
        passo(self.obs(run,'c1',3,sku='cafe'))
        for s,q in (('c1',4),('c2',4)): passo(self.enviar(run,s,q,'sair'))
        passo(client.post(f'/v1/runs/{run}/finish',headers=headers('rio-edge')))
        saida[-1][1].pop('id')
        return saida

    def test_mesmas_respostas_com_e_sem_atalho(self):
        com=self.roteiro('e1')
        with desligado(): sem=self.roteiro('e2')
        self.assertEqual(com,sem)
        self.assertEqual([c for c,_ in com[1:]],[200]*3+[409,200,409]+[200]*9)
        self.assertEqual(com[-1][1]['resumo'],sem[-1][1]['resumo'])

    @guardando
    def test_atalho_e_usado(self):
        n=runs.ATALHO.reconstrucoes
        run=self.criar(clientes=6)
        self.abrir(run,*[f'c{i}' for i in range(6)])
        for i in range(6):
            self.obs(run,f'c{i}',2,sku='cafe').raise_for_status()
            for rota,papel in LEITURAS: client.get(f'/v1/runs/{run}{rota}',headers=headers(papel)).raise_for_status()
        self.assertEqual(runs.ATALHO.reconstrucoes-n,1)
        self.assertEqual(self.guardado(run).cursor,12)

    def test_desligado_nao_guarda(self):
        with desligado():
            run=self.criar(); self.abrir(run,'c1'); self.ler(run).raise_for_status()
        self.assertIsNone(self.guardado(run))

class Falhas(Atalho):
    def test_recusa_nao_deixa_estado_pela_metade(self):
        run=self.criar(); self.abrir(run,'c1'); self.ler(run)
        # A recusa acontece depois de a regra anotar o instante do trajeto.
        self.t[run,'c1',2]=5000
        self.assertEqual(self.obs(run,'c1',2,'devolver').status_code,409)
        self.t[run,'c1',2]=3000
        self.assertEqual(self.obs(run,'c1',2).status_code,200)
        self.conferir(run)

    def test_banco_desfaz_a_gravacao(self):
        run=self.criar(); self.abrir(run,'c1'); self.ler(run)
        if PG:
            cru("CREATE FUNCTION falha() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN IF NEW.event_id='c1-2' THEN RAISE EXCEPTION 'falha simulada'; END IF; RETURN NEW; END$$")
            cru('CREATE TRIGGER falha BEFORE INSERT ON run_records FOR EACH ROW EXECUTE FUNCTION falha()')
        else:
            cru("CREATE TRIGGER falha BEFORE INSERT ON run_records WHEN NEW.event_id='c1-2' BEGIN SELECT RAISE(ABORT,'falha simulada'); END")
        with self.assertRaises(Exception):
            self.obs(run,'c1',2)
        cru('DROP TRIGGER falha ON run_records' if PG else 'DROP TRIGGER falha')
        self.assertEqual(self.conferir(run)['cursor'],1)
        r=self.obs(run,'c1',2).json()
        self.assertEqual((r['cursor'],r['duplicado']),(2,False))

    @guardando
    def test_gravacao_de_outro_processo(self):
        run=self.criar(); self.abrir(run,'c1'); self.ler(run)
        with desligado(): self.abrir(run,'c2')
        self.assertEqual(self.guardado(run).cursor,1)
        s=self.conferir(run)
        self.assertEqual((s['cursor'],sorted(s['sessoes'])),(2,['c1','c2']))

    def test_historico_diferente_no_mesmo_cursor(self):
        run=self.criar(); self.abrir(run,'c1','c2'); self.ler(run)
        cru('DELETE FROM run_records WHERE run_id=? AND cursor=2',run)
        with desligado(): self.abrir(run,'c3')
        s=self.conferir(run)
        self.assertEqual((s['cursor'],sorted(s['sessoes'])),(2,['c1','c3']))

    def test_mesma_execucao_em_duas_lojas(self):
        run=self.criar(); self.abrir(run,'c1'); self.ler(run)
        cru("INSERT INTO runs(store,run_id,client_id,corpo,planta,inicial,situacao,ts) SELECT 'sul',run_id,client_id,corpo,planta,inicial,situacao,ts FROM runs WHERE store='rio' AND run_id=?",run)
        sul=client.get(f'/v1/runs/{run}',headers=headers('sul-revisor')).json()
        self.assertEqual((sul['cursor'],sul['sessoes']),(0,{}))
        self.assertEqual(self.ler(run).json()['cursor'],1)

    @guardando
    def test_limite_de_execucoes(self):
        execucoes=[self.criar(id=f'x{i}') for i in range(runs.LIMITE_ATALHO+1)]
        for r in execucoes: self.abrir(r,'c1')
        self.assertLessEqual(len(runs.ATALHO.guardados),runs.LIMITE_ATALHO)
        self.assertIsNone(self.guardado(execucoes[0]))
        self.assertTrue(all(self.guardado(r) for r in execucoes[1:]))
        self.assertEqual(self.conferir(execucoes[0])['cursor'],1)

@servidor
class Fotografia(Atalho):
    def test_leitura_anterior_a_gravacao(self):
        run=self.criar(); self.abrir(run,'c1'); self.ler(run)
        with closing(banco.abrir(None,'rio')) as con:
            con.fotografar()
            row=con.execute('SELECT * FROM runs WHERE store=? AND run_id=?',('rio',run)).fetchone()
            self.abrir(run,'c2')
            p,registros=runs.ATALHO.tomar(con,row)
            self.assertEqual((p.cursor,len(registros),list(p.sessoes)),(1,1,['c1']))
            runs.ATALHO.devolver(row,p,registros)
        self.assertEqual(self.conferir(run)['cursor'],2)

if __name__=='__main__':
    unittest.main()
