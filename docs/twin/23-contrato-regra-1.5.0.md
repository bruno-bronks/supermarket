# 23 • Contrato da regra 1.5.0: freio da câmera desde o começo da sessão
**Situação: aprovado em 26/12/2026; avaliado em 26/12/2026, sem caso para medir nas sementes novas; regra mantida por decisão de 27/12/2026.** Só simulação: nenhum equipamento é comprado nem ligado (decisão de 22/12/2026). `shadow.py`, a API, a captura, os formatos e as telas não mudam.

Requisito: RF10, pendente até a bancada real. Continua o [contrato da regra 1.4.0](22-contrato-regra-1.4.0.md).

## Problema
Na avaliação da 1.4.0, sobraram 6 retiradas erradas com câmera ruim ou mediana. Metade aconteceu no começo da sessão, antes de o freio ter as 8 observações de que precisa para agir:

| Erro | Observações anteriores | Gestos sem pulseira nelas | O que errou |
|---|---|---|---|
| 12/15 mm, semente 1603, aos 84 s | 7 | 1 | A visita |
| 12/15 mm, semente 1404, aos 80 s | 5 | 2 | A visita |
| `dificil`, semente 1605, aos 75 s | 7 | 3 | A quantidade |

Nos três, **a câmera já tinha perdido pulseiras** antes do erro: a parcela era de 14% a 43%, muito acima dos 2%. O freio só não agiu por causa do mínimo.

Os outros três erros não têm esse sinal: em dois, nenhum gesto foi perdido antes; no terceiro, foi 1 em 101. Ficam fora deste contrato.

## A ideia
A regra 1.5.0 é a 1.4.0 com o **mínimo do freio em 1 observação**, no lugar de 8. Limite de 2%, janela de 10 min e motivo `câmera perdendo pulseiras` continuam.

**O que isso quer dizer na prática.** No começo da sessão, um gesto sem pulseira já leva as hipóteses seguintes à revisão, até a parcela cair abaixo de 2% dentro da janela. Com câmera boa, não há gesto perdido e nada muda. Como o freio manda a hipótese inteira para revisão, ele também pega o erro de quantidade da semente 1605.

## O que o protótipo mostrou
Sementes de ajuste 21 e 22, 60 visitas, câmera virtual e anotação perfeita, mais a captura do diagnóstico da semente 1503. O roteiro e os números estão em `evidence/s7/regra-1.5.0/prototipo.py` e `prototipo.jsonl`.

| Comparação | Resultado nas 21 capturas |
|---|---|
| Mínimo de 1, 4 ou 8 | Números idênticos em todas: `ideal`, as seis falhas, `sala`, `dificil` e 12/15 mm |
| Alternativa descartada: nenhuma hipótese atribuída antes de 8 observações | De 0 a 7 retiradas certas a menos por sessão, também com câmera boa |

**O ponto fraco.** As sementes de ajuste não tiveram nenhum erro no começo da sessão. O protótipo mostra que a mudança não custa nada; o ganho vem só do diagnóstico, feito em sementes já usadas. A avaliação única é que vai dizer se ele existe.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D109 | Regra **1.5.0**: a 1.4.0 com o mínimo nominal do freio em **1**. Limite, janela e motivo continuam | Os três erros do começo da sessão tinham gestos perdidos antes; o mínimo era o que impedia o freio |
| D110 | A 1.4.0, com mínimo 8, passa a ser a anterior de comparação. A 1.3.0, a 1.2.0 e a 1.1.0 seguem disponíveis | Comparar nos mesmos dados |
| D111 | A campanha continua podendo trocar o mínimo (D89, D105). Um valor gravado nela vale em todas as versões | O valor certo depende da câmera real |
| D112 | O "aquecimento", nenhuma atribuição antes de 8 observações, fica registrado como descartado, com os números do protótipo | Custa certas também com câmera boa |
| D113 | Avaliação única, com os arquivos da regra congelados antes, sementes nunca usadas **1701 a 1720**, **20 visitas** cada, anotação perfeita. Capturas: `ideal` com as sete falhas, `sala`, `dificil` e 12/15 mm | Erro no começo da sessão é raro: 3 em 15 sessões. Vinte sessões curtas dão 20 começos por perfil, contra 5 nas de 60 visitas |
| D114 | A versão da bancada passa a 1.6.0 | A regra mudou |

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Regra 1.4.0 | Com mínimo 8, os mesmos números da avaliação dela em 12/15 mm, sementes 1601 a 1605 |
| `ensaios`, 14 cenários, sementes 1301 a 1305 | 1.5.0 igual à 1.4.0 |
| Casos à mão | Um gesto sem pulseira como primeira observação trava; nenhum gesto perdido não trava; o mínimo da campanha é respeitado; uma observação futura não muda a decisão |
| `ideal` com as sete falhas e `sala`, sementes 1701 a 1720 | Nenhuma retirada errada a mais que a 1.4.0. Revisões novas relatadas; a expectativa é nenhuma |
| `dificil` e 12/15 mm, sementes 1701 a 1720 | Menos retiradas erradas que a 1.4.0, somadas as vinte sementes, se a 1.4.0 errar no começo de alguma sessão com gesto perdido antes. Se ela não errar assim, o resultado é relatado como **sem caso para medir**. Certas perdidas relatadas |
| Previsão sem acesso à anotação | Trocar a anotação não muda as previsões |
| Regressão | Toda a suíte Python nos dois bancos, com e sem OpenCV; frontend e integração aprovados |

Se a avaliação não cumprir o exigido, o resultado será relatado como está, sem trocar de sementes nem de valores. A avaliação deve levar umas 2 horas.

## Limites conhecidos
- **Pessoa escondida sem gesto perdido antes.** Continua passando, como nas 1.3.0 e 1.4.0.
- **Primeiro gesto da sessão.** Se o primeiro erro vier antes de qualquer gesto perdido, nada o pega.
- **Gesto perdido isolado.** Logo no começo da sessão, um único gesto sem pulseira por outro motivo trava as hipóteses seguintes até a parcela cair abaixo de 2%. Na simulação, isso não apareceu com câmera boa. Na bancada real, esse custo terá de ser medido.
- **Evidência pequena.** O ganho esperado vem de três casos em sementes já usadas.

## Implementação
| Parte | Conteúdo | Termina quando |
|---|---|---|
| 1. Regra e casos à mão | Mínimo nominal em 1, a 1.4.0 como anterior, versões e testes. Só sementes de ajuste | Casos à mão, equivalência da 1.4.0 e `ensaios` iguais passam |
| 2. Avaliação única | Arquivos congelados, sementes 1701 a 1720 | Evidências em `evidence/s7/regra-1.5.0/` |

Registro: ADR-028 em [02-arquitetura.md](02-arquitetura.md), requisitos a partir de RF79 e resultado em STATUS.md.

## Fora deste contrato
- Achar a pessoa escondida sem gesto perdido antes, por outro sinal.
- Mudar o limite ou a janela.
- Corrigir o erro de quantidade por outro caminho que não o freio.
- Alterar `shadow.py`, a API, a captura, os formatos ou as telas.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| Mínimo de 1 observação? | Sim. Não custou nada no protótipo, e os três erros do começo da sessão tinham gestos perdidos antes | Início |
| Avaliar com 20 sessões de 20 visitas, em vez de 5 de 60? | Sim. Erro no começo da sessão é raro, e assim há quatro vezes mais começos para medir | Início |
| Aceitar "sem caso para medir" como resultado possível? | Sim. Se nenhuma sessão nova tiver esse erro, o contrato diz isso em vez de declarar ganho | Início |

As três recomendações foram aprovadas em 26/12/2026. Commit e envio continuam pedidos à parte.

## Detalhes da implementação
- **Três conferências da câmera.** `camera` usa o mínimo nominal da 1.5.0, de 1 observação. `camera-1.4.0` (mínimo 8, limite 2%) e `camera-1.3.0` (mínimo 8, limite 5%) só existem para as regras de comparação. Duas delas juntas são recusadas.
- **Testes.** `test_regra_1_5_0.py` herda os casos da 1.4.0 e refaz o de poucas observações: com 1, 3 ou 7 observações e um gesto perdido, a hipótese vai à revisão; a 1.4.0, com 7, não. `test_regra_1_4_0.py` passou a chamar a 1.4.0 explicitamente.
- **Protótipo.** `prototipo.py` e `prototipo.jsonl`, sementes de ajuste.
- **Avaliação.** `avaliar.py` roda 206 tarefas em 4 processos: as capturas das sementes 1701 a 1720, a conferência da 1.4.0 em 12/15 mm nas sementes 1601 a 1605 e os `ensaios`. Cada retirada errada registra quantas observações vieram antes dela e quantas ficaram sem pulseira.

## Resultado da avaliação • 26/12/2026
Rodada única, de 26/12/2026 13:09 a 14:41, com os arquivos congelados antes e conferidos depois: iguais ao selo. Resultados em `avaliacao-regra-1.5.0.json` e `avaliacao.txt`.

| Aceite | Resultado | Cumprido |
|---|---|---|
| Regra 1.4.0 | 12/15 mm nas sementes 1601 a 1605: os mesmos números da avaliação dela, nas cinco | sim |
| `ensaios` | 1.5.0 igual à 1.4.0 nos 14 cenários, e a 1.4.0 repete a 1.2.0 nos 14 | sim |
| Casos à mão | `test_regra_1_5_0` | sim |
| `ideal` com as sete falhas e `sala` | Os mesmos números nas 160 capturas; nenhuma revisão nova | sim |
| `dificil` e 12/15 mm | A 1.4.0 não errou nenhuma retirada nas 40 capturas: **sem caso para medir**. A 1.5.0 perdeu 1 certa | sem caso |
| Previsão sem a anotação | `test_janela` | sim |
| Regressão | Ver docs/STATUS.md | ver STATUS |

Soma das vinte sementes, em retiradas certas • erradas • em revisão:

| Captura | Regra 1.4.0 | Regra 1.5.0 | Revisões pelo freio, 1.4.0 → 1.5.0 | Gestos sem pulseira |
|---|---|---|---|---|
| `ideal`, sem falha | 725 • 0 • 354 | igual | 0 → 0 | 0 de 1.079 |
| `ideal`, seis falhas | 3.508 • 1 • 2.962 | igual | 155 → 155 | 13 de 6.156 |
| `sala` | 444 • 0 • 634 | igual | 15 → 15 | 2 de 1.078 |
| `dificil` | 55 • 0 • 1.022 | 54 • 0 • 1.023 | 77 → 78 | 126 de 1.078 |
| 12/15 mm | 677 • 0 • 402 | igual | 46 → 46 | 8 de 1.079 |
| 12/15 mm, conferência, 1601 a 1605 | 421 • **1** • 389 | 415 • **0** • 396 | 128 → 137 | 9 de 811 |

- A única errada nas sementes novas vem da troca de pulseiras, na semente 1711, aos 168 s, com 27 observações antes e nenhum gesto perdido. Aparece nas duas regras.
- A única captura nova que mudou foi `dificil` na semente 1718: uma revisão a mais e uma certa a menos.
- **Conferência, em sementes já usadas.** A 1.5.0 tirou o erro da semente 1603, aos 84 s, que tinha 7 observações e 1 gesto perdido antes, e perdeu 6 certas (2 na 1603, 4 na 1604). É o caso que motivou o contrato, e não conta como evidência independente.

**O que isso diz.**
- Em 40 sessões novas com câmera ruim ou mediana, 23 com algum gesto perdido, nenhuma teve erro no começo da sessão. O erro que a 1.5.0 pega é mais raro do que os 3 em 15 sessões da avaliação anterior sugeriam.
- Com câmera dentro da especificação, a 1.5.0 não custa nada. Com câmera ruim, o custo medido foi 1 certa em 40 sessões novas e 6 nas cinco da conferência.
- O ganho medido existe só no caso do diagnóstico.

**Decisão de 27/12/2026.** A 1.5.0 continua como regra nova: com câmera dentro da especificação não custa nada, e com câmera ruim custou 1 certa em 40 sessões novas. O ganho só foi visto no caso do diagnóstico, em semente já usada.
