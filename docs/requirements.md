# Rastreabilidade
| ID | Cenário e aceite | Teste ou entrega |
|---|---|---|
| RF01 | Reenvio não duplica item. Mesmo ID alterado gera conflito | test_replay |
| RF02 | Discordância bloqueia saída. Apenas revisor decide | test_divergencia |
| RF03 | Sinal único ou confiança baixa exige revisão | test_baixa |
| RF04 | Impedir saldo negativo, salto de sequência e alteração após saída | test_ordem |
| RF05 | Lojas isoladas e sessões abertas fora do funil | test_escopo |
| RF06 | Rejeitar loja fornecida no corpo e confiança fora de faixa | test_campos |
| RF07 | Vinte sessões, oito com café e uma sugestão | test_funil |
| RF08 | Schemas exportados iguais aos da aplicação | test_contrato |
| RF09 | Alterar catálogo não modifica histórico | test_preco_historico |
| RF10 | Duas pessoas, retirada cruzada e devolução em outra prateleira exigem evidência independente | Piloto futuro |
| RF11 | Estimar unidades por peso e exigir hipótese única com sinais alinhados | test_shadow |
| RF12 | Consolidar permanência sem duplicar intervalos sobrepostos | test_shadow |
| RF13 | Reenvios simultâneos e backup preservam catálogo | test_retail |
