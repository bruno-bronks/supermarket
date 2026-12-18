"""Aplica shadow.assess a cada observação. Este módulo não conhece a anotação (D16, D17)."""
from shadow import Sample,assess
from .modelos import Observacao,Previsao

def prever(observacoes:list[Observacao],regra={}):
    """regra: pesos, tolerância e zonas de uma campanha; vazio usa os valores de shadow.py."""
    saida=[]
    for o in observacoes:
        amostra=Sample(**{k:getattr(o,k) for k in Sample.model_fields})
        r=assess(amostra,**regra)
        decidiu=r['status']=='hipotese'
        saida.append(Previsao(id=o.id,t_ms=o.t_ms,previsto_ms=o.disponivel_ms,zona=o.zona,rastro=o.rastro,
            status=r['status'],motivos=r['motivos'],unidades=r['unidades'],
            sku=o.sku_visual if decidiu else None,acao=o.acao if decidiu else None))
    return saida
