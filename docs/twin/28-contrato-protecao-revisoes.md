# 28 • Contrato: o que cada revisão evita
**Situação: aprovado em 31/12/2026; implementado.** Só simulação: nada é comprado nem ligado (decisão de 22/12/2026). A regra continua a 1.6.0. `shadow.py`, a regra, a API e as telas não mudam.

Requisito: RF10, pendente até a bancada real. Continua o [contrato da regra 1.7.0](27-contrato-regra-1.7.0.md).

## Problema
O contrato 27 mostrou que as avaliações não dizem se uma revisão evitou algum erro. Uma revisão apaga o produto e as unidades, e o avaliador só conta que ela aconteceu.

A 1.7.0 caiu por isso. O diagnóstico, feito só na bancada com câmera boa, dizia que o `peso ambíguo` não evitava nada, porque lá a câmera nunca erra o produto. Nos `ensaios` com a falha `confusao`, essa revisão era a única proteção contra o erro de produto na zona M. Só o protótipo mostrou isso, e o contrato parou.

Qualquer regra nova que tire retiradas da revisão vai esbarrar na mesma pergunta: o que essa revisão evitava? Hoje ela só é respondida caso a caso, com um roteiro fora do código.

## A ideia
**Medir, para cada motivo de revisão, quantas vezes decidir no lugar dela teria dado errado.** É só uma medição: a regra não muda, e nada do que se mede volta para a previsão.

Para cada revisão, o avaliador monta um **palpite**, a decisão que uma regra sem aquela revisão tomaria:
- **produto:** o que a câmera leu. Se ela não leu nenhum, vale o único produto da zona que cabe no peso. Se não houver um só, não há palpite;
- **unidades:** o candidato de peso desse produto mais perto do peso corrigido pelo ganho, de 1 a 6;
- **ação:** pelo sinal do peso. Sem peso, não há palpite, porque também não há unidades;
- **visita:** a do rastro da observação. Sem rastro, não há palpite.

O palpite é julgado contra a anotação, como uma hipótese. Cada revisão termina em uma de três classes:

| Classe | Quer dizer |
|---|---|
| **evitou erro** | o palpite estaria errado: a revisão protegeu |
| **custou** | o palpite estaria certo: a revisão foi trabalho sem ganho |
| **sem palpite** | faltava produto, peso ou rastro para decidir |

O relatório conta essas classes por motivo, separando a revisão com um motivo só da que tem vários, e por campo errado: visita, produto, ação ou unidades. A contagem sai por cenário dos `ensaios` e por condição da bancada.

**Na prática, com o que o contrato 27 já mediu:**
- `peso ambíguo` sozinho, câmera boa: tudo deveria sair como **custou**.
- `peso ambíguo` sozinho, `confusao`: uma parte deveria sair como **evitou erro**, em produto. É o erro que derrubou a 1.7.0.
- `atribuição incerta` com duas pessoas: ainda não se sabe. É a pergunta mais útil para uma regra futura.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D144 | Medição nova, **o que cada revisão evita**, em módulo próprio da bancada. A regra 1.6.0 não muda | A pergunta que derrubou a 1.7.0 passa a ter resposta antes do protótipo |
| D145 | O palpite segue as regras de produto, unidades, ação e visita descritas acima, e é julgado como hipótese pelo avaliador | Sem o palpite, a revisão não tem com o que ser comparada |
| D146 | O palpite fica só no relatório. Ele não entra em `prever`, nas conferências nem no carrinho, e a previsão continua sem importar a anotação | A medição usa a verdade, e a regra não pode usá-la (D16, D17) |
| D147 | As rodadas usam só as sementes de ajuste: 11, 21 e 22 na bancada, e 101 a 105 nos `ensaios`. As sementes 2001 a 2005 continuam reservadas | Não há regra para aceitar. As sementes novas ficam para a próxima regra, que pode ser desenhada a partir desta medição |
| D148 | O relatório da bancada ganha a seção **o que cada revisão evita**, só relatada, sem critério de aceite. A versão da bancada passa a 1.10.0 | Na bancada real, a medição sai junto com as outras, sem roteiro à parte |

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Casos à mão | Revisão por `peso ambíguo` com a câmera lendo o produto certo: **custou**. Com a câmera lendo o produto errado: **evitou erro**, com o campo produto. Sem rastro, ou sem produto e com peso que cabe em dois: **sem palpite**. Hipótese não entra na contagem |
| Conferência com o contrato 27 | Nas sementes de ajuste, `peso ambíguo` sozinho com câmera boa sai todo como **custou**, como no diagnóstico. Em `confusao`, as revisões **evitou erro** desse motivo são relatadas ao lado das 22 erradas a mais do protótipo da 1.7.0, com a explicação da diferença, que vem das conferências que rodam depois |
| Previsão sem mudança | Mesmas previsões, byte a byte, nos 14 cenários dos `ensaios` e na bancada, antes e depois. `shadow.py` sem mudança, e a tabela do piloto igual |
| Isolamento | O módulo de previsão não importa o da medição, a anotação nem a verdade. Teste que confere os imports |
| Relatório | Seção nova presente, com denominadores, nas rodadas de ajuste. As outras seções iguais às da versão 1.9.0 |
| Regressão | Toda a suíte Python nos dois bancos, com e sem OpenCV; frontend e integração aprovados, rodando pelo `acordado.py` |

As rodadas devem levar uns 30 minutos.

## Limites conhecidos
- **O palpite é uma regra possível, não a única.** Outra forma de decidir no lugar da revisão teria outros números. A medição diz o que essa revisão evitava contra esse palpite.
- **A embalagem lida é um marcador.** Na bancada, a câmera acerta o produto ou não lê. O erro de produto só aparece nos `ensaios`, com a falha `confusao`, e a taxa dele (5% dos gestos) é inventada.
- **Sementes de ajuste.** Os números servem para desenhar regras, não para aceitá-las. A próxima regra ainda precisa da avaliação única com sementes novas.
- **Mesmo autor.** As imagens, as condições, o simulador, os pesos e o palpite têm o mesmo autor.

## Implementação
| Parte | Conteúdo | Termina quando |
|---|---|---|
| 1. Medição | Módulo da medição, testes dos casos à mão e do isolamento, ADR-033, requisitos a partir de RF91 | Casos à mão aprovados e previsões iguais byte a byte |
| 2. Rodadas e relatório | Seção no relatório da bancada, versão 1.10.0, rodadas de ajuste e a conferência com o contrato 27 em `evidence/s7/protecao-revisoes/` | Evidências gravadas e regressão completa |

Registro: ADR-033 em [02-arquitetura.md](02-arquitetura.md), requisitos a partir de RF91 e resultado em STATUS.md.

## Fora deste contrato
- Mudar a regra, `shadow.py`, o piloto, a API ou as telas.
- Propor uma regra nova a partir dos números. Isso fica para outro contrato, com avaliação única e sementes novas.
- Mudar a câmera virtual, as condições ou as falhas do simulador, inclusive a taxa da `confusao`.
- Usar as sementes 2001 a 2005.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| Medir o que cada revisão evita, sem mudar a regra? | Sim. É a pergunta que derrubou a 1.7.0 e que toda regra futura vai fazer | Início |
| O palpite segue a câmera para o produto e o peso para as unidades e a ação? | Sim. É o que uma regra sem a revisão faria com os dados que tem | Início |
| Só sementes de ajuste, guardando as 2001 a 2005? | Sim. Não há regra para aceitar, e as sementes novas valem mais para a próxima regra | Parte 2 |
| A seção entra no relatório da bancada, com a versão 1.10.0? | Sim. Na bancada real, a medição sai sem roteiro à parte | Parte 2 |

As quatro recomendações foram aprovadas em 31/12/2026. Commit e envio continuam pedidos à parte.

**Ajuste na implementação.** A proposta dizia que, sem peso, a ação viria da câmera. Sem peso também não há unidades, então o palpite não existe: a revisão conta como sem palpite.

## Resultado • 31/12/2026
`evidence/s7/protecao-revisoes/rodadas.py`, `rodadas.txt` e `rodadas.json`. Regra 1.6.0, só sementes de ajuste. O roteiro rodou duas vezes, com os mesmos números: a primeira quebrou ao escrever o texto, depois de gravar o JSON, porque a soma da bancada perdia as contagens zeradas.

**Previsões sem mudança.** As três conferências deram certo: a bancada com a câmera do simulador e os `ensaios` repetem os resultados da 1.6.0 no protótipo do contrato 27, e a câmera virtual `ideal` repete as revisões do diagnóstico. Nos `ensaios`, as previsões ficaram intactas depois da medição.

**Conferência com o contrato 27.** `peso ambíguo` sozinho, revisões que evitaram erro ao lado das erradas a mais da 1.7.0:

| Cenário | Evitou erro | Erradas a mais na 1.7.0 |
|---|---|---|
| `confusao` | 22 | 22 |
| `prateleira_confusao` | 22 | 22 |
| `combinado` | 61 | 21 |
| `embalagem_combinado` | 65 | 23 |
| `identidade` | 39 | 0 |
| `duas_pessoas` | 6 | 2 |
| os outros 8 cenários | 0 | 0 |

Com câmera boa, na bancada, o `peso ambíguo` sozinho só custou, como no diagnóstico. Onde a medição conta mais que a 1.7.0 errou, os erros a mais são de visita, e as conferências que rodam depois da correção, sobretudo a saída, os pegaram. A 1.7.0 também só desempatava com um único candidato de peso.

**O que cada motivo evita**, sozinho:

| Motivo | Onde | Revisões | Evitou erro | Custou |
|---|---|---|---|---|
| `atribuição incerta` | bancada, câmera virtual `ideal` | 63 | 32 | 31 |
| `atribuição incerta` | bancada, câmera do simulador, sete falhas | 405 | 207 | 198 |
| `rastro trocado` | bancada, câmera do simulador, sete falhas | 102 | 67 | 35 |
| `rastro trocado` | `ensaios` `identidade` | 653 | 413 | 240 |
| `produto incompatível` | `ensaios` `confusao` | 414 | 414 | 0 |
| `produto incompatível` | `ensaios` `prateleira_errada` | 718 | 0 | 718 |
| `câmera perdendo pulseiras` | bancada, câmeras virtuais | 286 | 3 | 283 |
| `saída não lida` | bancada e `ensaios` | 977 | 0 | 977 |

- **As revisões de atribuição protegem.** `atribuição incerta` e `rastro trocado` evitam erro de visita em metade a dois terços das vezes. Uma regra que as tire teria de saber quem pegou.
- **Algumas só custaram nestas sementes.** `peso ambíguo` com câmera boa, `saída não lida`, e `outra pessoa na janela` e `peso de outro produto` nos `ensaios` sem falha. `câmera perdendo pulseiras` evitou 3 erros em 286 revisões.
- **Custar aqui não quer dizer inútil.** O `peso ambíguo` também só custava na bancada, e protegia nos `ensaios` com a câmera errando o produto. Qualquer regra que parta destes números precisa do protótipo nos `ensaios` e da avaliação única com sementes novas.

O aceite foi cumprido: casos à mão, previsões sem mudança, isolamento, relatório e conferência com o contrato 27. A regressão está em STATUS.md.
