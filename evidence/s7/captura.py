"""Captura com equipamento simulado e anotação sem enganos: cada defeito, nas duas regras. Uso, na raiz: python evidence/s7/captura.py"""
import sys
from collections import Counter
sys.path.insert(0,'.')
from simulator.bancada import captura,conciliacao,equipamentos,fusao,previsor
from simulator.bancada.avaliador import julgar,resumir
from simulator.bancada.modelos import Marco,Visto

def perfeito(verdade,marcos):
    return ([Marco(tipo='marco',id=f'm{i}',t_ms=t+5000) for i,t in enumerate(marcos)]+
            [Visto(tipo='interacao',id=f'i{i}',**x|dict(t_ms=x['t_ms']+5000)) for i,x in enumerate(verdade)])

print('Sementes de ajuste 101 a 103, 120 visitas cada. As duas regras usam os pesos da campanha.')
print('| Defeito | Regra | Interações | Certas | Erradas | Abstenções | Não detectadas |\n|---|---|---|---|---|---|---|')
for falha in equipamentos.FALHAS:
    soma=dict(atual=Counter(),nova=Counter())
    for s in (101,102,103):
        eventos,c,verdade=equipamentos.simular(s,120,falha); r=captura.montar(eventos,c)
        a=conciliacao.conciliar([perfeito(verdade,r['marcos'])]*2,r['marcos'],r['entradas'],[])[1]
        for nome,ps in (('atual',previsor.prever(r['observacoes'],c.regra())),
                        ('nova',fusao.prever(r['observacoes'],r['saidas'],campanha=c,referencias=r['referencias']))):
            soma[nome].update(resumir([julgar(a,ps,c.tolerancia_pareamento_ms)])['resultados'])
    for nome,x in soma.items():
        print(f"| {falha} | {nome} | {x.total()} | {x['certa']} | {x['errada']} | {x['abstencao']} | {x['nao_detectada']} |")
