from domain import PRICE,replay

def funnel(sessions):
    rows=[]
    finished=[s for s in (replay(events,prices) for events,prices in sessions) if s[0]['closed']]
    for sku in PRICE:
        sample=[(s,c) for s,c in finished if c[sku,'pegar']]
        n=len(sample)
        sold=sum(s['cart'].get(sku,0)>0 for s,c in sample)
        rows.append(dict(sku=sku,sessoes_com_retirada=n,
                         retiradas=sum(c[sku,'pegar'] for s,c in sample),
                         devolucoes=sum(c[sku,'devolver'] for s,c in sample),
                         sessoes_com_compra_simulada=sold,
                         conversao=round(sold/n,4) if n else None))
    return rows

def suggest(rows):
    return [dict(sku=r['sku'],amostra=r['sessoes_com_retirada'],
                 acao='Conferir etiqueta e exposição. Testar uma alteração por vez.')
            for r in rows if r['sessoes_com_retirada']>=20 and r['conversao']<0.5]
