"""Ligação do motor com a API: repetição segura, espera do revisor e leitura do stream."""
import json,threading,time
import httpx

ESPERAS_S=(.5,1.5)

class Recusa(Exception):
    """Resposta que impede continuar (4xx) ou API sem retorno após três tentativas."""

class Porta:
    def __init__(self,http,chave='rio-edge',dormir=time.sleep,avisar=lambda texto:None):
        self.http,self.h,self.dormir,self.avisar=http,{'X-Demo-Key':chave},dormir,avisar
        self.run=None
        self.cursor=0
        # Pausa por visita: uma thread lê o stream e entrega as decisões ao motor.
        self.pausa='execucao'
        self.chegou=threading.Condition()
        self.decisoes_lidas={}
        self.reposicoes={}  # SKU -> unidades repostas já vistas no stream
        self.falha=None
        self.leitor=None

    def pedir(self,metodo,rota,corpo=None):
        dados=None if corpo is None else json.dumps(corpo)
        for n in range(3):
            if n:
                self.dormir(ESPERAS_S[n-1])
            try:
                r=self.http.request(metodo,rota,headers=self.h|{'Content-Type':'application/json'},content=dados)
            except httpx.TransportError as e:
                falha=f'sem resposta ({type(e).__name__})'
                continue
            if r.status_code<400:
                return r.json()
            falha=f'HTTP {r.status_code}: {r.text}'
            if r.status_code<500 and r.status_code not in (408,429):
                break
        raise Recusa(f'{metodo} {rota} • {falha}')

    def criar(self,corpo):
        r=self.pedir('POST','/v1/runs',corpo)
        self.run=r['run_id']
        self.pausa=corpo.get('pausa','execucao')
        return r

    def enviar(self,evento,quadro):
        r=self.pedir('POST',f'/v1/runs/{self.run}/events',dict(evento=evento,quadro=quadro))
        self.cursor=r['cursor']
        estado=r['estado']
        if estado['pending'] and self.pausa=='visita':
            self.avisar(f"{evento['session']} entrou na fila de revisão: {estado['pending']['motivo']}")
            return estado
        while estado['pending']:
            self.avisar(f"{evento['session']} aguarda o revisor: {estado['pending']['motivo']}")
            estado=self.esperar_revisao(evento['session'])
        return estado

    def decisao(self,sessao,esperando,bloquear):
        """Pausa por visita: estado após a revisão, ou None se ela ainda não chegou."""
        self.ler_stream()
        with self.chegou:
            while bloquear and not self.falha and not self.decisoes_lidas.keys()&esperando:
                self.chegou.wait(.5)  # curto, para Ctrl+C funcionar no Windows
            if self.falha:
                raise self.falha
            return self.decisoes_lidas.pop(sessao,None)

    def ler_stream(self):
        if self.leitor is None:
            self.leitor=threading.Thread(target=self._ler_decisoes,daemon=True)
            self.leitor.start()

    def reposto(self,sku):
        """Unidades que a reposição já pôs na prateleira, para o motor com estoque físico."""
        self.ler_stream()
        with self.chegou:
            if self.falha:
                raise self.falha
            return self.reposicoes.get(sku,0)

    def _ler_decisoes(self):
        cursor=0
        try:
            while True:
                try:
                    with self.http.stream('GET',f'/v1/runs/{self.run}/stream',headers=self.h|{'Last-Event-ID':str(cursor)},
                                          timeout=httpx.Timeout(10,read=45)) as r:
                        if 400<=r.status_code<500:
                            raise Recusa(f'stream • HTTP {r.status_code}')
                        for linha in r.iter_lines():
                            if linha=='event: fim':
                                return
                            if linha.startswith('data: '):
                                m=json.loads(linha[6:])
                                cursor=m['cursor']
                                o=m.get('operacao',{})
                                if o.get('tipo')=='confirmar':
                                    with self.chegou:
                                        self.reposicoes[o['sku']]=self.reposicoes.get(o['sku'],0)+o['reposto']
                                if m.get('evento',{}).get('kind')=='revisar':
                                    with self.chegou:
                                        self.decisoes_lidas[m['evento']['session']]=m['estado']
                                        self.chegou.notify_all()
                except httpx.TransportError:
                    pass
                time.sleep(1)
        except (Recusa,RuntimeError) as e:  # RuntimeError: cliente HTTP fechado ao terminar
            with self.chegou:
                self.falha=e if isinstance(e,Recusa) else Recusa(str(e))
                self.chegou.notify_all()

    def esperar_revisao(self,sessao):
        """Com a pausa global, o registro seguinte à pendência é sempre a decisão do revisor."""
        caiu=False
        while True:
            try:
                with self.http.stream('GET',f'/v1/runs/{self.run}/stream',headers=self.h|{'Last-Event-ID':str(self.cursor)},
                                      timeout=httpx.Timeout(10,read=45)) as r:
                    if 400<=r.status_code<500:
                        raise Recusa(f'stream • HTTP {r.status_code}')
                    if r.status_code==200 and caiu:
                        caiu=False
                        self.avisar('API de volta.')
                    for linha in r.iter_lines():
                        if linha.startswith('data: ') and 'evento' in (m:=json.loads(linha[6:])):
                            if m['evento']['session']!=sessao:
                                raise Recusa(f"registro {m['cursor']} inesperado durante a revisão")
                            self.cursor=m['cursor']
                            return m['estado']
            except httpx.TransportError:
                if not caiu:
                    caiu=True
                    self.avisar('Sem conexão com a API. Tentando de novo a cada segundo.')
            self.dormir(1)

    def encerrar(self):
        return self.pedir('POST',f'/v1/runs/{self.run}/finish')
