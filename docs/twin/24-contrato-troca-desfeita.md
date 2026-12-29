# 24 • Contrato da troca que se desfaz
**Situação: aprovado em 27/12/2026; conferido em 29/12/2026.** Só simulação: nenhum equipamento é comprado nem ligado (decisão de 22/12/2026). A regra, `shadow.py`, a API, a captura, os formatos e as telas não mudam.

Requisito: RF10, pendente até a bancada real. Continua o [contrato da regra 1.5.0](23-contrato-regra-1.5.0.md).

## Problema
A troca de pulseiras é a maior fonte de retiradas erradas que sobra na simulação. Na avaliação da 1.4.0 (contrato 22), foram 8 nas sementes 1601 a 1605. Na da 1.5.0 (contrato 23), sobrou 1, na semente 1711.

As 9 têm a mesma causa: **duas pessoas trocam as pulseiras e destrocam antes da saída.** Entre as duas trocas, cada uma usa a pulseira da outra:
- a câmera lê a pulseira certa, só que ela está no pulso errado;
- na saída, cada uma passa com a própria pulseira, e a conferência da saída não vê nada;
- a retirada vai para quem é dono da pulseira e fica confirmada.

Quando a troca não se desfaz, a saída percebe, e as hipóteses das duas pessoas vão para revisão com o motivo `rastro trocado`, como já acontece hoje.

## O que o diagnóstico mostrou
Sementes já usadas, 1601 a 1605, e de ajuste, 21 e 22, com a falha `troca`, câmera `ideal`, 60 visitas e a regra 1.5.0. O roteiro e os números estão em `evidence/s7/troca-desfeita/diagnostico.py` e `diagnostico.txt`.

| O que se mediu | Resultado |
|---|---|
| Pessoas que saíram com a própria pulseira depois de trocar | De 0 a 7 por sessão |
| Retiradas erradas | 8, todas entre duas trocas do mesmo par; as sementes de ajuste não têm nenhuma |
| Quando veio o gesto errado | De 2 a 13 s depois da primeira troca, que acontece no corredor, fora da câmera |
| Onde estava o rastro antes | Em 5 casos, na mesma zona; nos outros 3, era a primeira observação dele |

**Os sinais testados não servem:**

| Sinal | Por que não serve |
|---|---|
| Pulseira que "salta" entre zonas mais rápido do que se anda | Nenhuma errada saltou: todas vieram da mesma zona ou da primeira observação. E o limite seria a velocidade de andar que o próprio simulador inventa |
| Outra pessoa por perto | Já descartado no contrato 22: perdia de 25% a 69% das certas, também com câmera boa |
| Conferência na saída | A troca já se desfez quando a pessoa sai |

**Conclusão.** Com o que a regra recebe, pulseiras lidas na gôndola e leitores na entrada e na saída, a troca que se desfaz não deixa rastro. Nenhuma regra nova é proposta.

## A ideia
Em vez de mudar a regra, o contrato faz três coisas:
1. Registra o limite.
2. Separa esses erros na medição, para não parecerem defeito da regra.
3. Leva o cenário à bancada real, para medir lá com que frequência ele acontece.

Junto, entra um ajuste pedido no contrato 23: as rodadas longas mantêm o Windows acordado.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D115 | A regra não muda. A troca que se desfaz fica registrada como **limite conhecido**, ao lado da pessoa escondida | Nenhum sinal nos dados que a regra recebe; os testados falharam ou custam caro |
| D116 | `equipamentos` ganha uma função que refaz as trocas de uma simulação, com o mesmo sorteio. Só os roteiros de avaliação a usam; a previsão nunca a recebe | Classificar os erros pela causa exige a verdade, que só existe na simulação |
| D117 | As avaliações passam a contar à parte as retiradas erradas entre duas trocas do mesmo par | Saber quanto do erro é deste limite e quanto é da regra |
| D118 | `docs/bancada/bancada-operacao.md` ganha o cenário **Troca desfeita**: dois voluntários trocam as pulseiras e destrocam antes de sair. O resultado esperado diz que retiradas erradas são possíveis | A bancada real precisa medir a frequência e o efeito; na simulação, a troca de volta é sorteada |
| D119 | Rodadas longas (avaliações, `ensaios` e regressão) pedem ao Windows para não entrar em espera enquanto rodam, por um utilitário no projeto. A configuração do computador não muda. Fora do Windows, nada acontece | A espera distorceu os tempos dos contratos 21 e 22 e travou a regressão do contrato 23 |
| D120 | Sem avaliação com sementes novas: a regra não muda. A classificação é conferida nas sementes 1601 a 1605 e 1701 a 1720, já avaliadas | Nada a medir de novo; sementes novas ficam para a próxima mudança de regra |
| D121 | A versão da bancada passa a 1.7.0 | Função e medição novas |

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Trocas refeitas | Em 1601 a 1605, as mesmas trocas que a simulação aplicou, conferidas pelas pulseiras lidas na saída |
| Classificação | Das 8 erradas com a falha `troca` em 1601 a 1605, as 8 contadas como troca desfeita. Em 1701 a 1720, a 1 errada também |
| Regra | Previsões idênticas às da 1.5.0 em todas as capturas conferidas |
| Previsão sem a verdade | A previsão não importa nem recebe a função das trocas |
| Utilitário de espera | Testado com o pedido ao Windows simulado; um comando que falha devolve o erro dele |
| Regressão | Toda a suíte Python nos dois bancos, com e sem OpenCV; frontend e integração aprovados, rodando pelo utilitário |

## Limites conhecidos
- **O erro continua.** Este contrato mede e documenta; não tira nenhuma retirada errada.
- **Frequência inventada.** Na simulação, cada encontro no corredor tem 30% de chance de troca, e o mesmo par pode trocar de novo por acaso. Na loja real, a troca de volta deve ser bem mais rara; só a bancada vai dizer.
- **Saída da bancada.** Se a bancada real mostrar que a troca desfeita acontece, a solução provavelmente não está na regra. Pode estar no procedimento (pulseira presa ao cartão na entrada, por exemplo), e isso é decisão para depois da bancada.

## Implementação
| Parte | Conteúdo | Termina quando |
|---|---|---|
| 1. Medição e registro | Função das trocas, contagem à parte, cenário na operação da bancada, testes e documentos | Trocas refeitas e classificação conferidas |
| 2. Utilitário de espera | Utilitário, testes e regressão rodando por ele | Regressão completa aprovada |

Registro: ADR-029 em [02-arquitetura.md](02-arquitetura.md), requisitos a partir de RF82 e resultado em STATUS.md.

## Fora deste contrato
- Qualquer mudança na regra.
- Mudar a falha `troca` do simulador, ou a chance de troca: as avaliações anteriores continuam comparáveis.
- A segunda câmera virtual, para a pessoa escondida.
- Pulseira presa ao cartão ou outra mudança de equipamento.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| Aceitar que a regra não muda e o contrato só mede e documenta? | Sim. O diagnóstico não achou sinal, e uma regra às cegas repetiria o custo de "outra pessoa por perto" | Início |
| Conferir a classificação só em sementes já avaliadas, sem sementes novas? | Sim. A regra não muda, então não há o que avaliar de novo | Início |
| Incluir o utilitário de espera neste contrato? | Sim. É pequeno e protege as próximas rodadas longas | Parte 2 |

As três recomendações foram aprovadas em 27/12/2026. Commit e envio continuam pedidos à parte.

## Detalhes da implementação
- **Trocas refeitas.** O sorteio das trocas saiu de `simular` para uma função própria, que `simular` e `equipamentos.trocas` usam. A saída de `simular` foi conferida antes e depois da mudança, em 4 sementes com as 7 falhas: idêntica nos 28 casos.
- **Classificação.** `equipamentos.entre_trocas(trocas, quem, dono, t_ms)` diz se a retirada de `quem`, atribuída à pulseira de `dono`, caiu entre duas trocas do mesmo par.
- **Testes.** `test_troca_desfeita.py`: as trocas explicam a pulseira lida em cada saída, o caso da semente 1711, os limites de `entre_trocas` e que nenhum arquivo da previsão importa o simulador de equipamentos. A versão da bancada passou a ser conferida aqui, e não mais no teste da 1.5.0.
- **Utilitário.** `acordado.py` pede ao Windows sistema e tela acordados e devolve o pedido no fim, até se o comando falhar. Acha o programa como o terminal acharia, inclusive por caminho relativo; se não achar, sai com o código 127 sem rodar nada. Este computador usa a espera moderna, que começa quando a tela apaga; por isso a tela entra no pedido. O Windows aceitou o pedido real. `test_acordado.py` simula o pedido.
- **Conferência.** `evidence/s7/troca-desfeita/conferir.py` roda pelo `acordado.py`. Duas tentativas não gravaram nada:
  - a primeira, ainda sem o utilitário, parou quando a sessão de trabalho terminou;
  - a segunda não chegou a começar, porque o utilitário ainda não achava programa por caminho relativo. Isso foi corrigido e testado antes da rodada que vale.

## Resultado da conferência • 29/12/2026
Falha `troca`, câmera `ideal`, anotação perfeita, nas 25 sementes já avaliadas. Resultados em `conferencia.json` e `conferencia.txt`.

| Aceite | Resultado | Cumprido |
|---|---|---|
| Trocas refeitas | Explicam a pulseira lida nas 700 saídas: 300 em 1601 a 1605 e 400 em 1701 a 1720 | sim |
| Classificação | As 8 erradas de 1601 a 1605 e a 1 de 1701 a 1720 contadas como troca desfeita, nas duas regras; nenhuma de outra causa | sim |
| Regra | 1.4.0 igual à avaliação do contrato 22 em 1601 a 1605; 1.4.0 e 1.5.0 iguais à avaliação do contrato 23 em 1701 a 1720. As duas regras dão os mesmos números nas 25 sementes | sim |
| Previsão sem a verdade | `test_troca_desfeita` | sim |
| Utilitário de espera | `test_acordado` | sim |
| Regressão | Suíte Python nos dois bancos, com e sem OpenCV, frontend e integração aprovados, todos pelo utilitário; detalhes em docs/STATUS.md | sim |

A última linha de `conferencia.txt` soma as duas regras: as 18 erradas são as mesmas 9 contadas uma vez para a 1.4.0 e outra para a 1.5.0.

**O que isso diz.** Com a falha `troca` e câmera boa, todas as retiradas erradas nas sementes já avaliadas são a troca que se desfaz. A regra não erra por outro motivo nesses casos.
