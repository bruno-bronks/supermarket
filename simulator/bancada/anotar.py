"""Tela de um anotador, só nesta máquina. Abre apenas o arquivo dele: não lê observações, previsões nem o outro anotador."""
import json,secrets,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from pydantic import ValidationError
from .modelos import Anular,Registro

LIMITE=4096
PAGINA=Path(__file__).with_name('anotar.html')

class Caderno:
    """Arquivo só de acréscimo. Anular é um registro novo; nada é apagado."""
    def __init__(self,pasta,n):
        self.arquivo=pasta/f'anotador-{n}.jsonl'; self.trava=threading.Lock(); self.linhas=[]
        if self.arquivo.exists():
            self.linhas=[Registro.model_validate_json(x).root for x in self.arquivo.read_text(encoding='utf8').splitlines() if x.strip()]

    def gravar(self,r):
        with self.trava:
            igual=next((x for x in self.linhas if x.id==r.id),None)
            if igual:
                return igual==r   # reenvio do mesmo registro
            if isinstance(r,Anular) and all(x.id!=r.alvo or isinstance(x,Anular) for x in self.linhas):
                return False
            with self.arquivo.open('a',encoding='utf8',newline='\n') as f:
                f.write(json.dumps(r.model_dump(),ensure_ascii=False)+'\n')
            self.linhas.append(r)
            return True

def servidor(pasta,n,porta):
    """Servidor pronto para serve_forever. Porta 0 escolhe uma livre."""
    caderno=Caderno(pasta,n)

    class Tela(BaseHTTPRequestHandler):
        def log_message(self,*a):
            pass

        def responder(self,codigo,corpo=b'',tipo='application/json',**cabecalhos):
            self.send_response(codigo)
            for k,v in {'Content-Type':tipo+'; charset=utf-8','Content-Length':str(len(corpo)),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
                        'Referrer-Policy':'no-referrer'}.items()|cabecalhos.items():
                self.send_header(k,v)
            self.end_headers(); self.wfile.write(corpo)

        def local(self):
            """Outra página aberta no navegador não pode ler nem gravar aqui."""
            return self.headers.get('Host') in {f'{h}:{self.server.server_port}' for h in ('127.0.0.1','localhost')}

        def do_GET(self):
            if not self.local():
                return self.responder(403)
            if self.path=='/':
                nonce=secrets.token_urlsafe(16)
                html=PAGINA.read_text(encoding='utf8').replace('{{nonce}}',nonce).replace('{{n}}',str(n)).encode()
                return self.responder(200,html,'text/html',**{'Content-Security-Policy':
                    f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"})
            if self.path=='/registros':
                return self.responder(200,json.dumps([r.model_dump() for r in caderno.linhas],ensure_ascii=False).encode())
            self.responder(404)

        def do_POST(self):
            tamanho=self.headers.get('Content-Length','')
            if not self.local() or self.headers.get('Origin')!=f"http://{self.headers.get('Host')}":
                return self.responder(403)
            if self.path!='/registros':
                return self.responder(404)
            if self.headers.get('Content-Type')!='application/json' or not tamanho.isdigit() or int(tamanho)>LIMITE:
                return self.responder(413)
            try:
                r=Registro.model_validate_json(self.rfile.read(int(tamanho))).root
            except ValidationError:
                return self.responder(422)
            self.responder(200 if caderno.gravar(r) else 409)

    return ThreadingHTTPServer(('127.0.0.1',porta),Tela)
