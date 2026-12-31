# 27 • Contrato da regra 1.7.0: a embalagem lida desempata o peso
**Situação: aprovado em 30/12/2026; encerrado em 30/12/2026 sem adotar a regra, porque o protótipo não cumpriu o aceite. A regra continua a 1.6.0.** Só simulação: nada é comprado nem ligado (decisão de 22/12/2026). `shadow.py`, a API e as telas não mudam.

Requisito: RF10, pendente até a bancada real. Continua o [contrato da regra 1.6.0](26-contrato-regra-1.6.0.md).

## Problema
Com câmera boa e sem falha, cerca de 28% das retiradas vão para revisão: 216 de 768 em `ideal`, sementes 1901 a 1905, no contrato 26. Revisão não é erro, mas é trabalho para uma pessoa e uma compra que não fecha sozinha.

As avaliações contam os motivos das revisões, mas não dizem se elas evitaram algum erro. Uma revisão apaga o produto e as unidades, e o avaliador não tem como comparar.

## O que o diagnóstico mostrou
Sementes de ajuste 11, 21 e 22, câmera `ideal`, sem falha, uma câmera, regra 1.6.0, 60 visitas. Cada revisão foi comparada com a verdade da simulação, pelo peso lido antes e depois da correção do ganho e pelo produto que a câmera leu na embalagem. O roteiro ficou fora do repositório; a parte 1 o refaz em `evidence/s7/regra-1.7.0/`.

| Motivo | Revisões | O que aconteceu de verdade | Câmera leu o produto certo |
|---|---|---|---|
| `atribuição incerta` (2 pessoas), sozinho ou com outros | 80 | Em 36, outra retirada na mesma zona a até 2 s; nas outras, alguém perto sem pegar nada | — |
| `peso ambíguo` | 26 | Zona M: 1 arroz pesa o mesmo que 2 cafés (1.031 g e 2 × 517 g), e 3 arroz o mesmo que 6 cafés | **26 de 26** |
| `produto incompatível` e `peso incompatível` | 31 | Devolução na prateleira errada (arroz em A, café em B) | 31 de 31 |
| `peso de outro produto` | 11 | Devolução de arroz em B, depois de uma revisão do mesmo rastro | 11 de 11 |
| `devolução sem retirada` | 1 | Devolução de café em A | 1 de 1 |

- **`peso ambíguo` não protege de nada com câmera boa.** A balança não separa os dois produtos, mas a câmera leu a embalagem, e ela acertou todas. É a ambiguidade que `campanha.ambiguidades` já lista e que a bancada previa reproduzir (contrato 14).
- **As outras revisões são honestas.** Duas pessoas perto, ou um produto devolvido no lugar errado: a revisão é o resultado certo, e este contrato não mexe nelas.
- Nas sementes 1901 a 1905, `peso ambíguo` sozinho mandou 41 retiradas para revisão em `ideal` sem falha, 39 em `sala` e 41 em 12/15 mm.

## A ideia
**Quando só o peso está em dúvida, a embalagem lida decide.**

A regra 1.7.0 é a 1.6.0 com uma correção a mais, `embalagem`. Ela age só quando todas as condições abaixo valem:
- o único motivo da revisão é `peso ambíguo`;
- uma pessoa vista, sem oclusão, com a câmera e a balança em sincronia e o peso estável: senão, haveria outros motivos;
- a câmera leu um produto, e o peso corrigido cabe em **um único** candidato desse produto.

Nesse caso, a revisão volta a ser hipótese, com o produto lido, as unidades desse candidato e a ação do gesto. Depois disso, ela passa por todas as conferências de sempre: janela, freio da câmera, câmera principal, histórico e saída.

**Na prática:**
- Zona M, −1.031 g, câmera leu arroz: hipótese de 1 arroz. Antes, era revisão.
- Zona M, −1.031 g, câmera não leu embalagem, ou leu duas: continua revisão.
- Zona A ou B: nada muda, porque lá só há um produto e o peso não é ambíguo.
- Duas pessoas, devolução na prateleira errada, histórico em dúvida: nada muda.

**A mudança de princípio.** Até a 1.6.0, cada correção só trocava hipótese por revisão ou corrigia o peso. A 1.7.0 é a primeira que troca revisão por hipótese, e só nesse caso. A hipótese continua sem escrever no carrinho: só fica definitiva na saída, como hoje.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D137 | Regra **1.7.0**: a 1.6.0 mais a correção `embalagem`. Revisão cujo único motivo é `peso ambíguo` vira hipótese quando a embalagem lida tem um único candidato de peso | A balança não separa os produtos da zona M, e a câmera leu certo em 26 de 26 casos |
| D138 | A correção roda logo depois de `shadow.assess` e antes de todas as conferências | Assim a hipótese nova passa por janela, freio, câmera principal, histórico e saída |
| D139 | A correção pode trocar revisão por hipótese, e é a única que faz isso. As outras continuam só no sentido contrário | Mudança de princípio registrada em ADR-032; a hipótese segue sem escrever no carrinho |
| D140 | `shadow.py` não muda: o `peso ambíguo` do piloto continua revisão em `shadow.assess` | A tabela do piloto e a API dependem dele |
| D141 | Protótipo rápido antes de congelar: sementes de ajuste 11, 21 e 22 na bancada, e `ensaios` com as sementes de ajuste 101 a 105, incluindo a falha `confusao` | Nos `ensaios`, a câmera erra o produto com confiança alta; é o único lugar da simulação onde a embalagem lida pode mentir |
| D142 | Avaliação única, com os arquivos congelados antes e sementes nunca usadas **2001 a 2005**, 60 visitas, anotação perfeita, uma câmera: `ideal` com as sete falhas, `sala`, `dificil` e 12/15 mm. A 1.6.0 e a 1.7.0 rodam sobre a mesma captura | A regra não depende do número de câmeras; uma câmera é mais barata e cobre os casos |
| D143 | A versão da bancada passa a 1.10.0. A 1.6.0 passa a ser a anterior de comparação | A regra mudou |

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Casos à mão | Zona M, `peso ambíguo` e embalagem lida com um candidato: hipótese com o produto lido. Sem embalagem, com duas embalagens, com outro motivo junto ou com dois candidatos do mesmo produto: revisão. Zonas A e B: nada muda |
| Conferências depois | Hipótese nova com duas pessoas na janela, câmera perdendo pulseiras ou histórico em dúvida volta para revisão pelo motivo de cada conferência |
| Piloto | Tabela do piloto igual, com `M, −1000 g` em revisão |
| Protótipo | Nenhuma errada a mais que a 1.6.0, na bancada e nos `ensaios` de ajuste. Se aparecer, o contrato para e volta para você antes de congelar |
| `ensaios`, sementes 1301 a 1305 | Nenhuma errada a mais que a 1.6.0 em nenhum dos 14 cenários. Cenários diferentes da 1.6.0 relatados, com a causa |
| Bancada, sementes 2001 a 2005 | Nenhuma errada a mais que a 1.6.0 em nenhuma captura. Certas ganhas e revisões a menos relatadas por captura |
| Previsão | `shadow.py` sem mudança; a previsão não importa a câmera virtual nem a verdade |
| Regressão | Toda a suíte Python nos dois bancos, com e sem OpenCV; frontend e integração aprovados, rodando pelo `acordado.py` |

Se a avaliação não cumprir o exigido, o resultado será relatado como está, sem trocar de sementes nem de condições. A avaliação deve levar umas 2 horas.

## Limites conhecidos
- **A embalagem lida é um marcador.** Na bancada simulada, o produto vem de um marcador impresso na embalagem: ou é lido certo, ou não é lido. Por isso a câmera acertou todas. Numa loja real, sem marcador, o produto viria de um classificador de imagem, que erra. O risco desse erro só aparece nos `ensaios`, com a falha `confusao`.
- **Embalagem trocada.** Um produto com o marcador de outro passaria como o outro. A bancada real precisa de um cenário para isso.
- **Ganho só na zona M.** O desempate só existe onde dois produtos dividem a prateleira e os pesos coincidem. Em outro sortimento, o ganho pode ser maior ou nenhum.
- **Mesmo autor.** As imagens, as condições, o simulador e os pesos têm o mesmo autor.

## Implementação
| Parte | Conteúdo | Termina quando |
|---|---|---|
| 1. Regra e protótipo | Correção `embalagem`, versões, testes, ADR-032, requisitos a partir de RF91. Diagnóstico refeito em `evidence/s7/regra-1.7.0/`, protótipo nas sementes de ajuste | Casos à mão aprovados e protótipo sem errada a mais |
| 2. Avaliação única | Arquivos congelados, sementes 2001 a 2005 | Evidências em `evidence/s7/regra-1.7.0/` e regressão completa |

Registro: ADR-032 em [02-arquitetura.md](02-arquitetura.md), requisitos a partir de RF91 e resultado em STATUS.md.

## Fora deste contrato
- Mudar `shadow.py`, o piloto, a API ou as telas.
- Desempatar `atribuição incerta`: com duas pessoas, a dúvida é de quem pegou, e a embalagem não responde.
- Tratar a devolução na prateleira errada, que pede um procedimento de reposição, e não uma regra.
- Mudar `peso de outro produto` no histórico.
- Mudar a câmera virtual, as condições ou as falhas do simulador.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| A embalagem lida desempata o `peso ambíguo` (regra 1.7.0)? | Sim. Tira de revisão umas 40 retiradas por 768 com câmera boa, e nenhuma delas era erro evitado | Início |
| Aceitar a primeira correção que troca revisão por hipótese? | Sim, só nesse caso. A hipótese continua passando por todas as conferências e só fica definitiva na saída | Início |
| Protótipo nas sementes de ajuste antes de congelar, parando se aparecer errada a mais? | Sim. Leva uns 15 minutos e testa a câmera que erra, nos `ensaios` | Parte 1 |
| Avaliação com sementes 2001 a 2005, uma câmera, umas 2 horas? | Sim. A regra não depende do número de câmeras | Parte 2 |

As quatro recomendações foram aprovadas em 30/12/2026. Commit e envio continuam pedidos à parte.

## Protótipo • 30/12/2026
`evidence/s7/regra-1.7.0/prototipo.py` e `prototipo.txt`. Os números da tabela do diagnóstico foram refeitos em `diagnostico.py` e `diagnostico.txt`.

| Ensaio | 1.6.0: certas • erradas • revisão | 1.7.0 | Cumpre |
|---|---|---|---|
| Bancada, sementes 11, 21 e 22, sete falhas, câmera do simulador | 1.837 • 0 • 1.306 | 2.014 • 0 • 1.129 | sim |
| `ensaios` `confusao`, sementes 101 a 105, 1000 visitas | 9.051 • 0 • 3.351 | 9.833 • **22** • 2.547 | **não** |
| `ensaios` `prateleira_confusao` | 8.328 • 0 • 4.074 | 9.064 • **22** • 3.316 | **não** |
| `ensaios` `combinado` | 4.513 • 7 • 8.180 | 4.904 • **28** • 7.768 | **não** |
| `ensaios` `embalagem_combinado` | 4.863 • 9 • 7.828 | 5.299 • **32** • 7.369 | **não** |
| `ensaios` `duas_pessoas` | 8.948 • 24 • 3.732 | 9.761 • **26** • 2.917 | **não** |
| Os outros 9 cenários dos `ensaios` | — | Mais certas, os mesmos erros | sim |

- **Na bancada, nenhum custo.** O produto vem de um marcador impresso: ou é lido certo, ou não é lido. As 177 retiradas a mais incluem as desempatadas e algumas devoluções que deixaram de cair no histórico em dúvida.
- **Com a câmera errando o produto, o erro aparece.** Em `confusao`, a câmera erra o produto em 5% dos gestos, e em 70% desses erros a confiança continua alta. Na zona M, a revisão por `peso ambíguo` era a única proteção contra esse erro, e a 1.7.0 a tirou.
- **Em `duas_pessoas`, 2 erradas a mais.** A revisão por peso também segurava algumas atribuições duvidosas. A causa exata não foi investigada.

**Conferência do roteiro.** Depois do encerramento, o código da regra saiu de `fusao.py`, e a correção testada passou para dentro do `prototipo.py`. O protótipo rodou de novo assim para conferir que os números continuam os mesmos. A primeira tentativa de conferência tinha um erro no roteiro: os `ensaios` comparavam a 1.7.0 com ela mesma. A bancada saiu igual, e o erro foi corrigido antes da rodada final.

## Encerramento • 30/12/2026
**Decisão de 30/12/2026.** A regra 1.7.0 não é adotada, e a 1.6.0 continua. A avaliação única não foi feita: as sementes 2001 a 2005 continuam sem uso.

- **O que isso diz.** A revisão por `peso ambíguo` não é inútil: ela protege contra erro de produto da câmera, que a bancada simulada não tem como mostrar. O ganho do desempate depende de a identificação do produto ser perfeita, e na loja real não será.
- **O que fica.** O diagnóstico das revisões com câmera boa e o protótipo, em `evidence/s7/regra-1.7.0/`. ADR-032 registra a decisão. As correções da regra continuam só trocando hipótese por revisão ou corrigindo o peso.
- **O que saiu.** A correção `embalagem`, a versão 1.10.0 da bancada, `test_regra_1_7_0.py`, o roteiro da avaliação e os requisitos RF91 a RF93 previstos. `shadow.py`, a API e as telas não mudaram em nenhum momento.
- **Para a bancada real.** Ficam duas perguntas: quantas vezes a câmera erra o produto, e quantas retiradas caem em pesos ambíguos no sortimento real.
