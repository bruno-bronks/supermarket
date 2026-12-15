"""Ligação do motor com a API: repetição segura, espera do revisor e leitura do stream."""
import json,time
import httpx

ESPERAS_S=(.5,1.5)

class Recusa(Exception):
    """Resposta que impede continuar (4xx) ou API sem retorno após três tentativas."""

class Porta:
    def __init__(self,http,chave='rio-edge',dormir=time.sleep,avisar=lambda texto:None):
        self.http,self.h,self.dormir,self.avisar=http,{'X-Demo-Key':chave},dormir,avisar
        self.run=None
        self.cursor=0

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
        return r

    def enviar(self,evento,quadro):
        r=self.pedir('POST',f'/v1/runs/{self.run}/events',dict(evento=evento,quadro=quadro))
        self.cursor=r['cursor']
        estado=r['estado']
        while estado['pending']:
            self.avisar(f"{evento['session']} aguarda o revisor: {estado['pending']['motivo']}")
            estado=self.esperar_revisao(evento['session'])
        return estado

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
