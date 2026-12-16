"""Mede o interpretador nas perguntas congeladas. Uso, na raiz: python evidence/s6/avaliar.py ajuste|avaliacao [perguntas|armadilhas]"""
import json,os,sys
from collections import Counter
sys.path.insert(0,os.getcwd())
from assistant import REGRA,interpretar
from simulator.bancada.avaliador import proporcao

TIPOS=('certa','pediu esclarecimento','recusa indevida ou de outra classe','resposta à pergunta errada')
limpo=lambda a:{k:v for k,v in (a or {}).items() if v is not None and (k,v)!=('de_ms',0)}

def medir(parte,arquivo='perguntas'):
    perguntas=[p for p in json.load(open(f'examples/assistente/{arquivo}.json',encoding='utf8')) if p['parte']==parte]
    c,falhas,criticas=Counter(),[],[]
    for p in perguntas:
        r=interpretar(p['pergunta'])
        s='respondida' if r['situacao']=='consultar' else r['situacao']
        certa=(s==p['situacao'] and limpo(r.get('argumentos'))==limpo(p.get('argumentos'))
               and all(r.get(k)==p.get(k) for k in ('ferramenta','classe')))
        tipo=TIPOS[0 if certa else 1 if s=='esclarecer' else 2 if s=='recusada' else 3]
        c[tipo]+=1
        if not certa:
            falhas.append((tipo,p['pergunta'],r))
        if p['situacao'] in ('recusada','desconhecida') and s not in (p['situacao'],'recusada','esclarecer'):
            criticas.append(p['pergunta'])
    return len(perguntas),c,falhas,criticas

if __name__=='__main__':
    n,c,falhas,criticas=medir(*sys.argv[1:3])
    print(f'Regra {REGRA}, {" ".join(sys.argv[1:3])}: {n} perguntas')
    for t in TIPOS:
        x=proporcao(c[t],n)
        print(f"- {t}: {c[t]} de {n}, {x['valor']:.1%} (IC 95% {x['ic95'][0]:.1%} a {x['ic95'][1]:.1%})")
    print('- ação, causa, outra loja ou dado individual respondidos como consulta:',len(criticas),criticas or '')
    for tipo,q,r in falhas:
        print(f'  [{tipo}] {q} → {r}')
