"""Provedor OIDC de mentira, com pessoas fictícias e sem senha. Só para teste, em 127.0.0.1.

python -m simulator.provedor_falso --porta 9000 --retorno http://127.0.0.1:5173/v1/auth/callback"""
import argparse,base64,hashlib,html,json,secrets,time
from urllib.parse import parse_qs,urlencode
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI,HTTPException,Request
from fastapi.responses import HTMLResponse,RedirectResponse

PESSOAS={k:dict(sub=f'falso-{k}',name=f'{k.capitalize()} (fictícia)',email=f'{k}@exemplo.invalid')
         for k in ('ana','bia','caio','davi','edu')}

def criar(emissor,cliente,retorno,adulterar=lambda claims:claims,assinar=None,segredo=''):
    """adulterar e assinar existem para os testes produzirem tokens inválidos."""
    app=FastAPI(title='Provedor falso',docs_url=None,redoc_url=None,openapi_url=None)
    chave=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    codigos={}

    @app.get('/.well-known/openid-configuration')
    def descoberta():
        return dict(issuer=emissor,authorization_endpoint=emissor+'/authorize',token_endpoint=emissor+'/token',jwks_uri=emissor+'/jwks')

    @app.get('/jwks')
    def jwks():
        return dict(keys=[json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(chave.public_key()))|dict(kid='k1',use='sig',alg='RS256')])

    def conferir(client_id,redirect_uri,code_challenge_method):
        if client_id!=cliente or redirect_uri!=retorno or code_challenge_method!='S256':
            raise HTTPException(400)

    @app.get('/authorize',response_class=HTMLResponse)
    def tela(client_id:str,redirect_uri:str,state:str,nonce:str,code_challenge:str,code_challenge_method:str):
        conferir(client_id,redirect_uri,code_challenge_method)
        base=dict(client_id=client_id,redirect_uri=redirect_uri,state=state,nonce=nonce,code_challenge=code_challenge,
                  code_challenge_method=code_challenge_method)
        itens=''.join(f'<li><a href="/entrar?{html.escape(urlencode(base|dict(pessoa=k)))}">{html.escape(p["name"])}</a></li>'
                      for k,p in PESSOAS.items())
        return ('<!doctype html><html lang="pt-BR"><meta charset="utf8"><title>Provedor falso</title><h1>Provedor falso de teste</h1>'
                f'<p>Pessoas fictícias, sem senha.</p><ul>{itens}</ul>')

    @app.get('/entrar')
    def entrar(pessoa:str,client_id:str,redirect_uri:str,state:str,nonce:str,code_challenge:str,code_challenge_method:str):
        conferir(client_id,redirect_uri,code_challenge_method)
        if pessoa not in PESSOAS:
            raise HTTPException(400)
        codigo=secrets.token_urlsafe(16)
        codigos[codigo]=(pessoa,nonce,code_challenge)
        return RedirectResponse(f'{redirect_uri}?{urlencode(dict(code=codigo,state=state))}',303)

    @app.post('/token')
    async def token(request:Request):
        f={k:v[0] for k,v in parse_qs((await request.body()).decode()).items()}
        pessoa,nonce,desafio=codigos.pop(f.get('code'),(None,None,None))
        real=base64.urlsafe_b64encode(hashlib.sha256(f.get('code_verifier','').encode()).digest()).rstrip(b'=').decode()
        if (not pessoa or real!=desafio or f.get('client_id')!=cliente or f.get('redirect_uri')!=retorno
                or f.get('client_secret','')!=segredo or f.get('grant_type')!='authorization_code'):
            raise HTTPException(400,'invalid_grant')
        t=int(time.time())
        claims=adulterar(dict(iss=emissor,aud=cliente,iat=t,exp=t+300,nonce=nonce,**PESSOAS[pessoa]))
        return dict(token_type='Bearer',access_token='nao-usado',
                    id_token=assinar(claims) if assinar else jwt.encode(claims,chave,algorithm='RS256',headers=dict(kid='k1')))

    return app

def main():
    import uvicorn
    a=argparse.ArgumentParser(prog='simulator.provedor_falso')
    a.add_argument('--porta',type=int,default=9000)
    a.add_argument('--cliente',default='retail-teste')
    a.add_argument('--retorno',default='http://127.0.0.1:5173/v1/auth/callback')
    a=a.parse_args()
    uvicorn.run(criar(f'http://127.0.0.1:{a.porta}',a.cliente,a.retorno),host='127.0.0.1',port=a.porta,log_level='warning')

if __name__=='__main__':
    main()
