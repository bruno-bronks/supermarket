"""A regra atual dá os mesmos resultados de S5? Uso, na raiz: python evidence/fusao/compatibilidade.py ENSAIOS_NOVO"""
import json,sys
ler=lambda p:json.load(open(p,encoding='utf8'))
a,b=ler('evidence/s5/ensaios.json'),ler(sys.argv[1])
ok=True
for k in ('sementes','visitas','repeticoes_rf10','piloto','rf10'):
    igual=a[k]==b[k]; ok&=igual; print(f"{k}: {'igual' if igual else 'DIFERENTE'}")
for n,x in a['cenarios'].items():
    y=b['cenarios'][n]
    dif=[k for k in x if x[k]!=y[k] and k!='falhas']; ok&=not dif
    novas=sorted(set(y['falhas'])-set(x['falhas']))
    print(f"cenário {n}: {'igual' if not dif else 'DIFERENTE em '+', '.join(dif)}{' (falha nova nos parâmetros: '+', '.join(novas)+')' if novas else ''}")
print('Cenários novos:',', '.join(sorted(set(b['cenarios'])-set(a['cenarios']))))
sys.exit(not ok)
