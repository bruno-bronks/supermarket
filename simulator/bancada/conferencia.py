"""Compara uma execução encerrada de S3/S4 com a verdade que o motor guardou. Só lê: nenhuma rota de escrita é chamada."""
import json
from collections import Counter
from .relatorio import tabela

class SemDados(Exception):
    """Falta a execução, o encerramento ou o arquivo da verdade."""

def buscar(http,run,chave='rio-edge'):
    h={'X-Demo-Key':chave}
    r=http.get(f'/v1/runs/{run}',headers=h)
    if r.status_code!=200:
        raise SemDados(f'Execução {run}: HTTP {r.status_code}')
    snap=r.json()
    if snap['situacao']!='encerrada':
        raise SemDados('A execução ainda está aberta. Confira depois do encerramento')
    registros=[]
    with http.stream('GET',f'/v1/runs/{run}/stream',headers=h) as s:
        for linha in s.iter_lines():
            if linha.startswith('data: ') and 'estoque' in (m:=json.loads(linha[6:])):
                registros.append(m)
    if len(registros)!=snap['cursor']:
        raise SemDados('O histórico veio incompleto. Tente de novo')
    return snap,registros

def conferir(snap,registros,verdade):
    fisico=next((x['fisico'] for x in verdade if 'fisico' in x),{})
    reais={x['evento']:x for x in verdade if x.get('evento')}
    sinal=dict(pegar=1,devolver=-1)
    maos,fora=Counter(),Counter()   # fora: unidades que saíram da prateleira
    faltam=[r['evento']['id'] for r in registros if 'evento' in r and r['evento']['kind']!='revisar' and r['evento']['id'] not in reais]
    if faltam:
        raise SemDados(f'{len(faltam)} eventos da execução não estão no arquivo da verdade')
    saidas,contagens,repostos=[],[],Counter()
    for r in registros:
        if 'evento' in r:
            x=reais.get(r['evento']['id'])
            if x and x['acao_real'] in sinal:
                n=sinal[x['acao_real']]
                maos[x['cliente'],x['sku']]+=n
                saidas.append((r['cursor'],x['sku'],n))
        elif r['operacao']['tipo']=='confirmar':
            o=r['operacao']
            sku=o['sku']
            real=None
            if sku in fisico:
                # A contagem vale até o cursor em que foi feita, antes de repor.
                real=fisico[sku]+repostos[sku]-sum(n for c,s,n in saidas if s==sku and c<=o['base'])
            repostos[sku]+=o['reposto']
            contagens.append(dict(cursor=r['cursor'],zona=o['zona'],sku=sku,contado=o['contado'],real=real,
                                  diferenca=None if real is None else o['contado']-real))
    for _,s,n in saidas:
        fora[s]+=n
    visitas=[]
    for v,e in sorted(snap['sessoes'].items()):
        real={s:maos[v,s] for s in sorted(snap['estoque']) if maos[v,s]}
        carrinho={k:n for k,n in sorted(e['cart'].items()) if n}
        visitas.append(dict(visita=v,real=real,carrinho=carrinho,igual=real==carrinho))
    estoque={s:dict(saldo=e['saldo'],real=fisico[s]+repostos[s]-fora[s] if s in fisico else None) for s,e in snap['estoque'].items()}
    dif=[x['carrinho'].get(s,0)-x['real'].get(s,0) for x in visitas for s in snap['estoque']]
    return dict(run_id=snap['run_id'],id=snap['id'],visitas=visitas,contagens=contagens,estoque=estoque,
                iguais=sum(x['igual'] for x in visitas),a_mais=sum(d for d in dif if d>0),omitidas=-sum(d for d in dif if d<0),
                desistencias=sum(x.get('acao_real')=='desistir' for x in verdade))

def texto(c):
    itens=lambda d:', '.join(f'{k} {v}' for k,v in d.items()) or 'vazio'
    ref=lambda v:'sem referência' if v is None else v
    partes=[f"# Conferência de {c['id']} ({c['run_id']})",
        f"Carrinhos iguais ao que saiu da prateleira: {c['iguais']} de {len(c['visitas'])}. Unidades a mais: {c['a_mais']}. "
        f"Omitidas: {c['omitidas']}. Desistências por prateleira vazia: {c['desistencias']}."]
    if dif:=[x for x in c['visitas'] if not x['igual']]:
        partes+=['## Visitas com diferença',tabela(['Visita','Real','Carrinho'],[[x['visita'],itens(x['real']),itens(x['carrinho'])] for x in dif])]
    partes+=['## Contagens digitadas',tabela(['Registro','Zona','Produto','Contado','Real','Diferença'],
        [[x['cursor'],x['zona'],x['sku'],x['contado'],ref(x['real']),'—' if x['diferenca'] is None else f"{x['diferenca']:+d}"] for x in c['contagens']])
        if c['contagens'] else 'Nenhuma contagem nesta execução.']
    partes+=['## Estoque ao final',tabela(['Produto','Saldo na API','Prateleira física'],[[s,e['saldo'],ref(e['real'])] for s,e in c['estoque'].items()])]
    return '\n\n'.join(partes)+'\n'
