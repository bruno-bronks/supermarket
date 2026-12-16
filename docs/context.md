# Contexto e custo
Hoje o cálculo roda em Python sem inferência paga. Para consultas futuras, usar primeiro métricas exatas e só recuperar trechos pertinentes. Cache deve incluir loja, permissões, versão do catálogo, versão da regra e último evento processado. Invalidar na mudança de qualquer chave.

Proposta herdada da SuperCana para uma tarefa assistida: até três chamadas, oito mil tokens de entrada por chamada, dois mil de saída, dez passos e gasto externo zero por padrão. Interromper em orçamento esgotado. Registrar custo, latência e acerto com e sem recuperação. Nenhum controlador de LLM está ativo. O assistente da S6 usa regras locais, com até três leituras, prazo de 5 s e gasto zero registrado por pergunta.
