# 13 • Contrato da correção da fusão
**Situação: aprovado e implementado em 16/12/2026, só na bancada virtual.** Regra 1.0.0 em `simulator/bancada/fusao.py`. `shadow.py` e a API não foram alterados. Resultado da avaliação no fim deste documento.

Requisito: correção prevista em D17 do [contrato de S5](11-contrato-s5.md), antes do piloto em modo sombra (S7). Não é uma nova etapa do backlog.

## Problema
A fusão atual olha uma leitura por vez. Com isso, não percebe que o rastro mudou de pessoa, que a devolução não combina com o que foi retirado nem que a balança está derivando.

## O que o protótipo mostrou
Sementes de ajuste 101 a 105, 5.000 visitas por cenário, com taxas de falha **fictícias**. Cada célula traz erros silenciosos por mil visitas e a parcela das interações enviada à revisão.

| Cenário | Regra atual | Só balança (G) | Só histórico (Q) | Só saída (S) | Proposta (G+Q+S) |
|---|---|---|---|---|---|
| Sem falhas | 0 • 6,7% | 0 • 6,7% | 0 • 11,1% | 0 • 6,7% | 0 • **11,1%** |
| Deriva da balança | 0 • 52,3% | 0 • 7,0% | 0 • 54,3% | 0 • 52,3% | 0 • **11,4%** |
| Troca de identidade | 106,4 • 6,7% | 106,4 • 6,7% | 89,2 • 11,4% | 1,4 • 13,0% | **1,2** • 17,0% |
| Duas pessoas | 18,2 • 18,8% | 18,2 • 18,8% | 15,4 • 23,6% | 18,2 • 18,8% | **15,4** • 23,6% |
| Prateleira errada com confusão de produto | 4,6 • 26,2% | 4,6 • 26,2% | 0 • 28,9% | 4,6 • 26,2% | **0** • 28,9% |
| Tudo ligado | 36,8 • 77,0% | **79,2** • 52,3% | 30,6 • 78,0% | 2,8 • 79,1% | **6,8** • 58,6% |

Três conclusões:
1. **A troca de identidade não se resolve só com regra.** O histórico reduz pouco. O que resolve é conferir, na saída, se o rastro ainda é o da entrada.
2. **Compensar a balança sozinha piora.** Os erros no cenário combinado sobem de 36,8 para 79,2, porque a regra passa a decidir mais sem saber quem é quem. As correções só podem entrar juntas.
3. **Duas pessoas continua quase igual.** Se a câmera não conta alguém, nem peso nem histórico revelam isso.

Foi descartada a alternativa sem equipamento de saída, que põe em dúvida todo rastro que passou perto de outro. Ela zera o erro de troca, mas envia 60,6% das interações à revisão mesmo sem falha alguma.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D29 | A regra nova fica em módulo próprio, `fusao.py`, e chama `shadow.assess` sem mudá-la. A rota `/v1/shadow/fusion` continua igual | Permite comparar as duas regras nos mesmos dados e preserva a API v0.2 |
| D30 | **Conferência na saída (S):** a visita se identifica de novo ao sair. Se o rastro não for o da entrada, tudo que foi atribuído aos dois rastros vai para revisão | Maior redução de erro medida. Exige um leitor na saída |
| D31 | Toda hipótese é **provisória** até a saída. Saída não lida envia a visita para revisão | Sem a conferência, a atribuição não tem evidência |
| D32 | **Histórico do rastro (Q):** devolver mais do que pegou vai para revisão. Peso que também serve a outro produto vai para revisão, salvo se o histórico resolver | Elimina os casos de 1 arroz e 2 cafés |
| D33 | **Ganho da balança (G):** corrigido pela mediana das 15 leituras anteriores da zona, e só quando S estiver ativa | Sozinha, aumenta o erro |
| D34 | Nenhuma correção reatribui uma compra automaticamente. Só muda hipótese para revisão ou corrige o peso lido | 04-integracao.md: não converter hipótese em cobrança |
| D35 | A avaliação final usa sementes nunca executadas, 1101 a 1105, uma única vez por versão da regra | As sementes 1001 a 1005 já foram vistas em S5 |

## O que muda na prática
A conferência na saída é uma **decisão de processo**, não só de código: o cliente apresentaria o mesmo código da entrada (QR ou token) ao sair. Dois efeitos:
- o carrinho só fica definitivo na saída, e não a cada retirada;
- uma leitura que falhe leva a visita à revisão, e nunca bloqueia a saída física.

Se você não quiser um leitor na saída, a proposta perde o ganho principal. Restaria só Q: os erros por troca de identidade cairiam de 106,4 para 89,2, e a balança não poderia ser corrigida sem risco.

## Dados e comandos
- Arquivo novo na bancada, `saidas.jsonl`: `{"t_ms": 64000, "rastro_entrada": "r00012", "rastro_saida": "r00047"}`. `rastro_saida` nulo indica leitura que falhou. Não traz a visita, para a previsão não receber a resposta.
- Falha simulada nova, `saida` (leitura que falha), com gerador próprio. Ela não altera os sorteios das existentes.
- `python -m simulator.bancada prever pasta --regra atual|nova`; o padrão continua `atual`.
- `ensaios` passa a comparar as duas regras lado a lado e mantém a tabela da regra atual.
- Motivos novos: `rastro trocado`, `saída não lida`, `devolução sem retirada` e `peso de outro produto`.

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Regra `atual` | Mesmos resultados de evidence/s5/ensaios.json com as mesmas sementes |
| Casos à mão: troca detectada, troca desfeita, devolução sem retirada, 1 arroz em A, 2 cafés em B | Resultado esperado em cada um |
| Saída não lida | Visita inteira em revisão |
| Ganho da balança com S desligada | Recusado pelo comando |
| Correção do ganho | Usa só leituras anteriores; trocar leituras futuras não muda as passadas |
| Regra nova, sementes 1101 a 1105, `identidade` e `combinado` | Menos erros silenciosos que a atual, com intervalos de 95% que não se sobrepõem |
| Regra nova nos demais cenários | Erros silenciosos não maiores que os da atual nas mesmas sementes |
| Custo no cenário `ideal` | Medido e relatado, com a parcela da revisão causada por cada motivo |
| Previsão sem acesso à anotação | Trocar a anotação não muda as previsões |
| Regressão | 110 testes Python, 124 de frontend e 10 de integração aprovados |

Se a avaliação final não cumprir o exigido, o resultado será relatado como está, sem trocar de sementes. Uma nova tentativa exigiria outra versão da regra e outra faixa.

## Limites conhecidos
- As taxas de falha são inventadas. A comparação mostra que a regra melhora **nessas hipóteses**, não quanto melhorará em loja.
- Duas trocas que se desfazem antes da saída passam sem aviso; são o erro restante no cenário de identidade.
- Pessoa não contada pela câmera continua sem solução por regra. Depende de câmera, ângulo ou barreira física, a medir na bancada.
- A correção do ganho aproveita que os pesos fictícios são múltiplos de 500 g. Embalagens reais exigirão outra referência, como pesagem periódica com peso conhecido.
- Em revisão, a visita com troca depende de uma pessoa decidir. O volume aparece na taxa de revisão.

## Fora deste contrato
Alterar `shadow.py`, a API ou a tela; reconhecer pessoas por imagem; comprar leitor; reatribuir compras entre visitas; e definir a taxa de erro aceitável para uso real.

## Resultado da avaliação única
Regra 1.0.0, sementes 1101 a 1105, 5.000 visitas por cenário, com taxas **fictícias**. Todos os critérios foram cumpridos. Tabela completa em evidence/fusao/ensaios.md.

| Cenário | Erros silenciosos por mil: atual → nova | Revisão: atual → nova |
|---|---|---|
| Sem falhas | 0 → 0 (até 0,6) | 6,5% → 10,7% |
| Deriva da balança | 0 → 0 (até 0,6) | 50,6% → 11,0% |
| Troca de identidade | 123,4 (108,0 a 138,4) → 0,6 (0,0 a 1,4) | 6,5% → 17,9% |
| Saída não lida em 5% das visitas | 0 → 0 (até 0,6) | 6,5% → 15,3% |
| Duas pessoas | 16,2 (12,8 a 20,0) → 14,2 (10,8 a 17,8) | 18,3% → 22,9% |
| Prateleira errada com confusão de produto | 2,6 (1,2 a 4,0) → 0 (até 0,6) | 25,7% → 28,5% |
| Tudo ligado | 43,4 (37,0 a 49,6) → 6,6 (4,4 a 9,0) | 75,3% → 60,2% |

- Em “Duas pessoas” os intervalos se sobrepõem: não há melhora demonstrada.
- Sem falhas, todo o aumento de revisão (4,2 pontos) vem de `peso de outro produto`.

## Detalhes definidos na implementação
- `saida` falha em 5% das leituras, valor fictício. O protótipo supunha leitor perfeito; por isso “Tudo ligado” tem mais revisão do que ele previa.
- Um rastro sem registro de saída é tratado como saída não lida.
- `previsto_ms` da hipótese passa a ser o instante da saída. A espera p95 vai de 0,7 s para 34,5 s na simulação, por causa de D31.
- Cenários novos: `saida` e `prateleira_confusao`. `prever` grava `regra.json`, para o relatório dizer qual regra foi usada.
- `ensaios` compara as regras nas sementes 101 a 105. `--comparar avaliacao` usa 1101 a 1105 e se recusa a repetir a mesma versão na mesma pasta.

## Ordem de implementação
1. Casos à mão e `fusao.py`, com as três correções separadas.
2. Saídas na bancada e falha de leitura.
3. Opção `--regra` e relatório comparativo, usando só sementes de ajuste.
4. Versão da regra congelada e avaliação única nas sementes 1101 a 1105.
5. Schema de `saidas.jsonl`, ADR-017, requisitos RF31 em diante e STATUS.
