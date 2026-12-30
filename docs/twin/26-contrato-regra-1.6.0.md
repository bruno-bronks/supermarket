# 26 • Contrato da regra 1.6.0: a segunda câmera não atribui sozinha
**Situação: aprovado em 30/12/2026; avaliado em 30/12/2026, sem caso para medir nas sementes novas; regra mantida por decisão de 30/12/2026.** Só simulação: nada é comprado nem ligado (decisão de 22/12/2026). `shadow.py`, a API e as telas não mudam.

Requisito: RF10, pendente até a bancada real. Continua o [contrato da segunda câmera virtual](25-contrato-segunda-camera.md).

## Problema
No protótipo do contrato 25 apareceu um caminho de erro novo. Semente de ajuste 21, `dificil`, aos 372 s, na zona A:
- havia duas pessoas na zona: quem pegou, com a pulseira P15, e outra, com a P22;
- nenhuma câmera leu a P15;
- com uma câmera, a observação ficou com 0 pessoas e foi para revisão;
- com duas, a câmera 2 leu a P22, a observação ficou com 1 pessoa, e a retirada foi cobrada da P22.

A junção das leituras só aumenta as pessoas vistas. De 1 para 2, protege, porque manda para revisão. **De 0 para 1, a câmera 2 cria sozinha uma atribuição** que a câmera principal não fez. Quando quem pegou está escondido das duas, essa atribuição vai para a pessoa errada.

A regra não tem como ver isso: a captura entrega só o total de pessoas.

## O que os dados já gravados mostram
A avaliação do contrato 25 (sementes 1801 a 1805) guardou, para cada retirada, o resultado e as pessoas vistas com uma e com duas câmeras.

| Captura | Revisão → certa com duas câmeras | Dessas, com 0 pessoas numa câmera só | Erradas de 0 para 1 pessoa |
|---|---|---|---|
| `dificil` | 54 | 0 | 0 |
| 12/15 mm | 90 | **4** | 0 |
| `sala` | 124 | 0 | 0 |

- **O ganho da câmera 2 não vem de criar atribuições.** Em 264 das 268 retiradas que viraram certas, a câmera principal sozinha já via 1 pessoa. O ganho veio de outras partes da leitura; a avaliação não gravou os motivos para dizer quais. As candidatas são as embalagens que só a câmera 2 leu e os gestos sem pulseira a menos, que soltam o freio. Em `sala`, sem gesto sem pulseira nenhum, só sobra a primeira. Este contrato não toca nisso.
- **Só 4 certas, em 12/15 mm, dependeram da câmera 2 ter visto alguém** que a principal não viu. É o custo que se espera da regra nova.
- **O erro de 0 para 1 não apareceu** nas sementes novas. Ele é raro: 1 caso nas sementes de ajuste, nenhum em 1801 a 1805.

## A ideia
**A segunda câmera soma dúvida, mas não cria atribuição sozinha.**
- **Captura:** com duas câmeras, cada observação ganha `pessoas_principal`, as pessoas que a câmera principal viu na mesma janela do gesto. Com uma câmera, o campo fica nulo.
- **Regra 1.6.0:** é a 1.5.0 com uma conferência a mais. Se a câmera principal não viu ninguém, a hipótese vai para revisão com o motivo `só a câmera auxiliar viu`.

**Na prática:**
- **Com uma câmera, nada muda.** O campo é nulo, e as previsões são as da 1.5.0.
- **Com duas, a câmera 2 continua a servir.** Uma pessoa a mais vista por ela ainda manda para revisão, e as embalagens que ela lê ainda contam.
- **O que muda:** uma pessoa vista só pela câmera 2 deixa de bastar para atribuir.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D130 | Regra **1.6.0**: a 1.5.0 mais a conferência da câmera principal. Hipótese sem ninguém visto pela câmera principal vai para revisão com o motivo `só a câmera auxiliar viu` | A câmera 2 criou sozinha a atribuição errada do protótipo; nos dados gravados, isso só pesou em 4 certas |
| D131 | Com duas câmeras, a captura conta `pessoas_principal` na mesma janela e do mesmo jeito que `pessoas`. Para isso, o quadro marca as pulseiras que só a câmera 2 leu. Com uma câmera, o campo é nulo | A regra precisa do dado, e não da câmera virtual. Uma bancada real com duas câmeras daria o mesmo campo |
| D132 | A conferência roda antes do histórico, como a janela e o freio | Uma revisão também deixa o rastro em dúvida (D90) |
| D133 | A 1.5.0 passa a ser a anterior de comparação. As outras seguem disponíveis | Comparar nos mesmos dados |
| D134 | Sem protótipo. O custo foi estimado nos dados já gravados do contrato 25, e o caso da semente 21 vira um ensaio da regra | O que o protótipo mediria já está medido; não há valor a ajustar |
| D135 | Avaliação única, com os arquivos congelados antes e sementes nunca usadas **1901 a 1905**, 60 visitas, anotação perfeita. Capturas com duas câmeras: `ideal` com as sete falhas, `sala`, `dificil` e 12/15 mm. A 1.5.0 e a 1.6.0 rodam sobre a mesma captura | Com uma câmera, nada muda por construção; isso é conferido nos `ensaios` |
| D136 | A versão da bancada passa a 1.9.0, e RF86 é revisto: a previsão continua sem importar a câmera virtual, mas recebe `pessoas_principal` | A regra e a captura mudaram |

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Uma câmera | `pessoas_principal` nulo e previsões da 1.6.0 iguais às da 1.5.0 nos 14 cenários de `ensaios`, sementes 1301 a 1305 |
| Casos à mão | Principal sem ninguém e câmera 2 com uma pessoa: revisão. Principal com uma pessoa: nada muda. Campo nulo: nada muda |
| Caso do protótipo | Semente 21, `dificil`, duas câmeras: a errada dos 372 s vai para revisão com o motivo novo. As outras mudanças são relatadas |
| `ideal` com as sete falhas e `sala`, sementes 1901 a 1905 | Nenhuma retirada errada a mais que a 1.5.0. Revisões novas relatadas; a expectativa é nenhuma |
| `dificil` e 12/15 mm, sementes 1901 a 1905 | Nenhuma errada a mais que a 1.5.0. Se a 1.5.0 errar de 0 para 1 pessoa, a 1.6.0 tem de pegar. Se não errar assim, o resultado é **sem caso para medir**. Certas perdidas relatadas; a expectativa, pelos dados de 1801 a 1805, é de poucas, em 12/15 mm |
| Previsão | `shadow.py` sem mudança; a previsão não importa a câmera virtual |
| Regressão | Toda a suíte Python nos dois bancos, com e sem OpenCV; frontend e integração aprovados, rodando pelo `acordado.py` |

Se a avaliação não cumprir o exigido, o resultado será relatado como está, sem trocar de sementes nem de valores. A avaliação deve levar umas 3 horas.

## Limites conhecidos
- **Sem caso para medir, provavelmente.** O erro de 0 para 1 foi visto uma vez, numa semente de ajuste. É bem possível que as sementes novas não tenham nenhum, como no contrato 23.
- **Papéis fixos.** A câmera 1 é a principal. Onde ela vê mal e a câmera 2 vê bem, a câmera 2 não atribui sozinha, e essas retiradas vão para revisão. Na bancada real, qual câmera é a principal será uma decisão.
- **Pessoa escondida das duas, com outra pessoa vista pela principal.** Continua passando, como com uma câmera só.
- **Mesmo autor.** As imagens, as condições, o simulador e as duas câmeras têm o mesmo autor.

## Implementação
| Parte | Conteúdo | Termina quando |
|---|---|---|
| 1. Captura e regra | Marca das pulseiras só da câmera 2, `pessoas_principal`, conferência nova, versões e testes. Caso da semente 21 e `ensaios` | Casos à mão, uma câmera igual à 1.5.0 e caso do protótipo aprovados |
| 2. Avaliação única | Arquivos congelados, sementes 1901 a 1905 | Evidências em `evidence/s7/regra-1.6.0/` e regressão completa |

Registro: ADR-031 em [02-arquitetura.md](02-arquitetura.md), requisitos a partir de RF88 e resultado em STATUS.md.

## Fora deste contrato
- Mudar a câmera 2, `cobre_nas_duas`, as condições ou as falhas do simulador.
- Contar os gestos sem pulseira do freio por câmera.
- Sinais para uma câmera só, como pulseira lida em poucos quadros do gesto.
- Especificar, cotar ou comprar uma segunda câmera real.
- Mudar `shadow.py`, a API ou as telas.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| A câmera 2 deixa de atribuir sozinha (regra 1.6.0)? | Sim. Fecha o caminho de erro do protótipo, e nos dados gravados custaria 4 certas de 408 em 12/15 mm e nenhuma em `dificil` e `sala` | Início |
| Sem protótipo, com o custo estimado nos dados do contrato 25? | Sim. Não há valor a ajustar, e o caso da semente 21 vira ensaio | Início |
| Avaliação com sementes 1901 a 1905, só com duas câmeras, umas 3 horas? | Sim. Com uma câmera, a regra é igual por construção, e os `ensaios` conferem | Parte 2 |
| Aceitar "sem caso para medir" como resultado possível? | Sim. Se nenhuma sessão nova tiver o erro, o contrato diz isso em vez de declarar ganho | Início |

As quatro recomendações foram aprovadas em 30/12/2026. Commit e envio continuam pedidos à parte.

## Detalhes da implementação
- **Formatos.** `Quadro` ganhou `so_auxiliar` e `Observacao` ganhou `pessoas_principal`, os dois opcionais. Quando nulos, ficam fora do arquivo. Por isso, com uma câmera, `bruto`, `observacoes` e `captura.json` continuam byte a byte como antes: o teste de `test_camera_virtual` que compara os arquivos de captura com os de antes do contrato 19 continua passando. Os schemas em `contracts/bancada/` ganharam os dois campos.
- **Junção.** `camera_virtual.juntar` marca as pulseiras que a câmera 1 não leu. Quadro recusado pela câmera 1 tem todas as pulseiras marcadas; recusado pela câmera 2, nenhuma.
- **Captura.** `pessoas_principal` conta as pulseiras distintas da zona na janela de `pessoas`, sem as marcadas naquele quadro. Uma pulseira lida pela principal em qualquer quadro da janela conta.
- **Regra.** A conferência `principal` roda depois do freio e antes do histórico. A revisão nunca muda o rastro.
- **Testes.** `test_regra_1_6_0.py`: os casos à mão, a dúvida no histórico, a contagem na captura com quadros montados à mão, o formato sem os campos nulos e as versões. `test_regra_1_5_0.py` passou a chamar a 1.5.0 explicitamente; as versões saíram de `test_regra_1_5_0`, `test_troca_desfeita` e `test_segunda_camera`.

## Caso do protótipo • 30/12/2026
`evidence/s7/regra-1.6.0/caso.py` e `caso.txt`: semente de ajuste 21, `dificil`, duas câmeras, 60 visitas, as duas regras sobre a mesma captura.

| Regra | Certas • erradas • revisão | Revisões por `só a câmera auxiliar viu` |
|---|---|---|
| 1.5.0 | 32 • 1 • 135 | 0 |
| 1.6.0 | 31 • **0** • 137 | 2 |

- A errada dos 372 s foi para revisão com o motivo novo: o aceite deste ensaio foi cumprido.
- A outra mudança foi uma certa que virou revisão, aos 131 s, na zona B. A principal não viu ninguém, e a câmera 2 viu quem pegou. É o custo esperado.
- Das 168 observações, 6 tinham alguém visto só pela câmera 2.

## Resultado da avaliação • 30/12/2026
Rodada única, de 30/12/2026 13:37 a 16:04, com os arquivos congelados às 10:10 e conferidos antes e depois: iguais ao selo. Resultados em `avaliacao-regra-1.6.0.json`, `avaliacao.txt` e `avaliacao.log`.

**Primeira tentativa.** Uma rodada começou às 10:10 com as mesmas sementes e o mesmo selo, e parou quando a sessão que a rodava terminou. Ela só escreveu a linha "51 tarefas, 4 processos", sem nenhum resultado. Como nada das sementes novas foi visto, a rodada das 13:37 repetiu as mesmas sementes, como no contrato 24.

| Aceite | Resultado | Cumprido |
|---|---|---|
| Uma câmera | 1.6.0 igual à 1.5.0 nos 14 cenários de `ensaios` | sim |
| Casos à mão | `test_regra_1_6_0` | sim |
| Caso do protótipo | Semente 21: a errada dos 372 s foi para revisão com o motivo novo | sim |
| `ideal` com as sete falhas e `sala` | Os mesmos números nas 40 capturas; nenhuma revisão nova | sim |
| `dificil` e 12/15 mm | Nenhuma errada a mais. A 1.5.0 não errou nenhuma retirada de 0 para 1 pessoa: **sem caso para medir**. A 1.6.0 perdeu 6 certas | sem caso |
| Previsão | `shadow.py` sem mudança, no selo | sim |
| Regressão | Ver docs/STATUS.md | ver STATUS |

Soma das cinco sementes, em retiradas certas • erradas • em revisão, as duas regras sobre a mesma captura com duas câmeras:

| Captura | Regra 1.5.0 | Regra 1.6.0 | Revisões por `só a câmera auxiliar viu` | Observações com a principal sem ninguém |
|---|---|---|---|---|
| `ideal`, sem falha | 539 • 0 • 216 | igual | 0 | 0 |
| `ideal`, seis falhas | 2.744 • 6 • 1.780 | igual | 0 | 0 |
| `sala` | 504 • 0 • 251 | igual | 0 | 0 |
| `dificil` | 73 • 0 • 682 | 71 • 0 • 684 | 2 | 22 |
| 12/15 mm | 538 • 1 • 216 | 534 • 1 • 220 | 4 | 5 |

- As seis mudanças foram certas que viraram revisão, todas com 1 pessoa vista e nenhuma pela principal: 12/15 mm nas sementes 1901 (caso 98), 1902 (casos 80 e 84) e 1904 (caso 70); `dificil` na 1901 (casos 57 e 110).
- A errada de 12/15 mm, na semente 1904, aparece nas duas regras: a principal via alguém.
- As seis erradas de `ideal` com troca de pulseiras também aparecem nas duas, como nos contratos anteriores.

**O que isso diz.**
- Em 25 sessões novas com duas câmeras, a câmera auxiliar não criou nenhuma atribuição errada sozinha. O erro do protótipo é raro, como o do contrato 23.
- Com câmera dentro da especificação e em `sala`, a 1.6.0 não custa nada. Com câmera ruim, custou 6 certas em 10 sessões: 4 de 538 em 12/15 mm e 2 de 73 em `dificil`.
- O ganho medido existe só no caso do protótipo, em semente de ajuste.

**Decisão de 30/12/2026.** A 1.6.0 continua como regra nova: com câmera dentro da especificação e em `sala` não custa nada, e com câmera ruim custou 6 certas em 10 sessões novas. Ela fecha um caminho de erro conhecido, embora o ganho só tenha sido visto no caso do protótipo, em semente de ajuste.
