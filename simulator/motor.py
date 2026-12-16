"""Motor determinístico: o resultado depende só de semente, parâmetros, planta e respostas da API.

Um evento é enviado por vez, em ordem de instante virtual e número do cliente. Como o motor
espera a resposta, uma pendência pausa todos os clientes (D4 do contrato). Com pausa='visita'
(D7 de S4), só o cliente em revisão para, e o resultado passa a depender da demora do revisor."""
import hashlib,heapq,random
from math import ceil
from .grade import Grade,distancia

PASSO_MS=50
VELOCIDADE_M_S=1.2
ESCOLHA_MS=800
ESPERA_VAGA_MS=500
ESPERA_REVISAO_MS=500

def em_passos(ms):
    return ceil(ms/PASSO_MS-1e-9)*PASSO_MS

def gerador(semente,i):
    """Gerador próprio por cliente: acrescentar clientes não altera os sorteios dos anteriores."""
    return random.Random(int.from_bytes(hashlib.sha256(f'{semente}:{i}'.encode()).digest()[:8],'big'))

class Motor:
    def __init__(self,planta,semente,parametros,porta,verdade=lambda linha:None,ritmo=lambda t:None,pausa='execucao',fisico={}):
        """porta.enviar(evento,quadro) devolve o estado confirmado da visita, já sem pendência. Com pausa='visita',
        ele pode voltar pendente, e a decisão vem depois por porta.decisao(sessao,esperando,bloquear).
        fisico: unidades reais por SKU, que a API não conhece. Com a prateleira vazia, o cliente desiste do item."""
        self.fisico=dict(fisico)
        self.pausa=pausa
        self.revisando=set()
        self.sem_vaga=set()
        self.planta,self.semente,self.p=planta,semente,parametros
        self.porta,self.verdade,self.ritmo=porta,verdade,ritmo
        self.grade=Grade(planta)
        self.gondolas={g['sku']:g for g in planta['gondolas'] if g['sku']}
        self.vagas={sku:self._pontos(g) for sku,g in self.gondolas.items()}
        self.ocupadas={}

    def _pontos(self,g):
        """Cinco pontos por face, o mais perto que o corpo chega da gôndola."""
        x,z=g['centro']
        pontos=[]
        for lado in (-1,1):
            borda=x+lado*(g['largura']/2+.3)
            px=(borda//.25)*.25 if lado<0 else -((-borda)//.25)*.25
            for k in (-2,-1,0,1,2):
                p=(px,z+k*.75)
                if self.grade.cabe(*p):
                    pontos.append(p)
        return pontos

    def rodar(self):
        fila=[]
        visitas=[self._visita(i) for i in range(1,self.p['clientes']+1)]
        for i,v in enumerate(visitas):
            heapq.heappush(fila,(next(v),i))
        self.ativas=len(visitas)
        while fila:
            t,i=heapq.heappop(fila)
            self.ritmo(t)
            try:
                heapq.heappush(fila,(visitas[i].send(t),i))
            except StopIteration:
                self.ativas-=1

    def _visita(self,i):
        """Corrotina: cede o próximo instante em que precisa agir e recebe a vez nesse instante."""
        rng=gerador(self.semente,i)
        sorteio=lambda n:int(rng.random()*n)
        sessao=f'c{i:03d}'
        # Todos os sorteios saem antes das respostas, para não dependerem delas.
        chegada=em_passos((i-1)*self.p['intervalo_chegada_ms']+sorteio(self.p['intervalo_chegada_ms']))
        skus=list(self.gondolas)
        lista=[dict(sku=skus[sorteio(len(skus))],devolve=rng.random()<self.p['prob_devolucao'],
                    reflete=em_passos(1500+sorteio(1500)),confianca=[.97,.98,.99][sorteio(3)],
                    ruido=[rng.random()<self.p['prob_divergencia'] for _ in range(2)])
               for _ in range(self.p['itens_por_cliente'])]
        pos=list(self.planta['entrada'])
        trecho=[]
        estado=dict(seq=0,cart={})

        def emitir(t,kind,zona=None,real=None,**campos):
            nonlocal trecho,estado
            if trecho[-1]!=[t,*pos]:
                trecho.append([t,*pos])
            seq=estado['seq']+1
            evento=dict(id=f'{sessao}-{seq}',session=sessao,seq=seq,kind=kind,**campos)
            self.verdade(dict(t_ms=t,evento=evento['id'],cliente=sessao,acao_real=real or kind,sku=campos.get('sku')))
            estado=self.porta.enviar(evento,dict(zona=zona,caminho=trecho))
            trecho=[[t,*pos]]

        def andar(t,destino):
            nonlocal pos
            pontos=self.grade.caminho(pos,destino)
            if trecho[-1]!=[t,*pos]:
                trecho.append([t,*pos])
            percorrido=0
            for a,b in zip(pontos,pontos[1:]):
                percorrido+=distancia(a,b)
                trecho.append([t+em_passos(percorrido/VELOCIDADE_M_S*1000),*b])
            pos=list(destino)
            return trecho[-1][0]

        def observar(t,item,acao,ruido):
            outra='devolver' if acao=='pegar' else 'pegar'
            emitir(t,'observar',self.gondolas[item['sku']]['id'],acao,sku=item['sku'],camera=acao,
                   balanca=outra if ruido else acao,confianca=item['confianca'])

        def aguardar(t):
            """Com pausa por visita, espera parado a decisão enquanto os outros clientes seguem."""
            nonlocal estado
            while self.pausa=='visita' and estado['pending']:
                self.revisando.add(sessao)
                # Se ninguém mais pode andar, o relógio virtual também espera.
                r=self.porta.decisao(sessao,self.revisando,len(self.revisando|self.sem_vaga)==self.ativas)
                if r:
                    estado=r
                    self.revisando.discard(sessao)
                else:
                    t=yield t+ESPERA_REVISAO_MS
            return t

        t=yield chegada
        trecho=[[t,*pos]]
        emitir(t,'abrir')
        for item in lista:
            while True:
                livres=[v for v in self.vagas[item['sku']] if v not in self.ocupadas]
                if livres:
                    break
                self.sem_vaga.add(sessao)
                t=yield t+ESPERA_VAGA_MS
            self.sem_vaga.discard(sessao)
            vaga=min(livres,key=lambda v:(distancia(pos,v),v))
            self.ocupadas[vaga]=sessao
            t=yield andar(t,vaga)+ESCOLHA_MS
            if item['sku'] in self.fisico:
                if self.fisico[item['sku']]+self.porta.reposto(item['sku'])<1:
                    self.verdade(dict(t_ms=t,evento=None,cliente=sessao,acao_real='desistir',sku=item['sku']))
                    del self.ocupadas[vaga]
                    continue
                self.fisico[item['sku']]-=1
            antes=estado['cart'].get(item['sku'],0)
            observar(t,item,'pegar',item['ruido'][0])
            t=yield from aguardar(t)
            # Só devolve o que a API confirmou no carrinho.
            if item['devolve'] and estado['cart'].get(item['sku'],0)>antes:
                t=yield t+item['reflete']
                if item['sku'] in self.fisico:
                    self.fisico[item['sku']]+=1
                observar(t,item,'devolver',item['ruido'][1])
                t=yield from aguardar(t)
            del self.ocupadas[vaga]
        t=yield andar(t,self.planta['saida'])
        emitir(t,'sair')
