# Piloto de gôndola • v0.2
Decisão ADR-006 — executar a nova fusão em modo sombra. A API /v1/events anterior continua aceitando uma unidade por observação sintética. Nenhuma rota shadow chama esse fluxo. Uma hipótese de duas unidades ainda precisa ser comparada ao registro manual. O retorno revisao é um sinal ao chamador, sem fila persistente.

## Bancada proposta
Uma zona A de café, B de arroz e M mista. Separar fisicamente zonas de pesagem. Registrar peso bruto da embalagem e dispersão por lote. Câmera superior com visão da área de alcance, célula de carga com conversor, computador local e relógios alinhados são componentes previstos. Testar oclusão e reorganização da gôndola antes de avaliar necessidade de câmera adicional. Começar com participantes e itens de teste.

Em /docs abra POST /v1/shadow/fusion, use rio-edge e envie

```json
{"zona":"A","pessoas":1,"sku_visual":"cafe","acao":"pegar","confianca":0.99,"delta_g":-1000,"desvio_ms":150,"estavel":true,"oclusao":false}
```

pessoas conta candidatos à interação. delta_g = peso estável depois menos antes. desvio_ms representa diferença temporal entre os sinais. A camada anterior precisa produzir esses atributos. Não há análise de vídeo. Os limites de laboratório são 500 ms, confiança mínima 0,95, tolerância absoluta de 15 g e 1 a 6 unidades de um único SKU. As massas brutas fictícias são 500 g e 1000 g. Não usar esses valores como calibração de campo.

| Variação | Resultado esperado | Critério |
|---|---|---|
| A, −1000 g | Hipótese de 2 cafés | Apenas café previsto |
| M, −1000 g | Revisão | Dois cafés ou um arroz |
| B, −1000 g, câmera aponta café | Revisão | Produto incompatível |
| A, duas pessoas | Revisão | Atribuição incerta |
| A, +500 g e ação devolver | Hipótese de devolução de 1 | Conferir saldo separadamente |
| Padaria | Revisão | Necessita fluxo de peso variável |

As hipóteses ignoram combinações de SKUs, troca simultânea de itens e planograma desatualizado. A saída não identifica quem pegou o produto. Para testar RF10, anotar em paralelo sessão correta, SKU, quantidade, horário e zona. Medir falsos acréscimos, omissões, taxa de revisão e atraso. Separar amostra de calibração e dia de teste.

A bancada virtual de S5 simula esses ensaios e mede acertos, erros e abstenções com erros fictícios. Rode `python -m simulator.bancada ensaios` e veja o [contrato](twin/11-contrato-s5.md). Para a bancada real, o caminho é `calibrar`, `capturar`, `anotar`, `conciliar`, `prever` e `avaliar`, descrito em [operação](operations.md). Hoje `capturar` só aceita equipamento simulado. A [regra corrigida](twin/13-contrato-fusao.md) (`prever --regra nova`) também precisa de `saidas.jsonl`, com a leitura da saída. Dois pesos coincidem e podem enganar a regra se a câmera também errar o produto: 1 arroz devolvido em A parece 2 cafés, e 2 cafés devolvidos em B parecem 1 arroz.

## Permanência
POST /v1/shadow/zones com rio-gestor recebe um lote da mesma loja e do mesmo dia em segundos desde meia-noite. Usar identificadores temporários sintéticos.

```json
[{"visita":"V1","zona":"A","inicio":1,"fim":11},{"visita":"V1","zona":"A","inicio":6,"fim":16},{"visita":"V2","zona":"A","inicio":1,"fim":11}]
```

V1 soma 15 segundos após unir sobreposições. V2 soma 10. A média é 12,5 segundos. O serviço não guarda o lote, não reconcilia zonas distintas nem produz mapa espacial. Um cliente pode permanecer na zona sem olhar o rótulo. Compare exposição e retirada com controle de disponibilidade antes de propor mudança.

## Fluxo alvo e contingência
1. Entrada futura por QR ou token de provedor, com vínculo separado entre pagamento e sessão efêmera. A associação entre trilha e sessão requer validação. Tratar a trilha como potencialmente identificável.
2. Edge futuro calcula observações, mantém fila local durável e usa ID estável para reenvio. Com perda de câmera, balança ou sincronização, suspender atribuição automática e solicitar conferência.
3. Em queda de energia ou rede, disponibilizar atendimento convencional. Testar recuperação do banco e reconciliação dos eventos antes da retomada. Nenhuma falha financeira deve bloquear a saída física.
4. Em projeto posterior, separar fechamento, autorização, captura, emissão fiscal, envio de recibo e estorno. Em timeout consultar o estado do provedor antes de repetir. Nenhuma dessas integrações está ativa.
5. Para estimar custo, cotar por zona câmeras, pesagem, instalação, rede, energia reserva, computador e calibração. Somar custos comuns uma só vez e medir horas mensais de revisão, suporte e manutenção. O investimento citado no relato não foi verificado e não fundamenta orçamento.
