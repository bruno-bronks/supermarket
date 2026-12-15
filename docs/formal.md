# Invariantes preliminares
Para loja L, sessão S e produto P, q é o número de retiradas aceitas menos devoluções aceitas. q ≥ 0. Total = Σ q(P) × preço(P) em centavos, usando tabela congelada na abertura da sessão. Sequência aceita = sequência anterior + 1. A chave (L,id) identifica um evento imutável pela API.

Abertura → ativa. Observação concordante com confiança ≥ 0,95 → aplicar ação. Sinal ausente de uma fonte, divergência ou baixa confiança → pendente com saldo preservado. Pendente → somente revisão pegar, devolver ou ignorar. Saída de ativa → encerrada. Evento inválido preserva estado. Reenvio idêntico não cria transição.

Modelo descritivo sem prova formal. Os testes exercitam exemplos. A origem e a calibração da confiança ainda precisam ser validadas.
