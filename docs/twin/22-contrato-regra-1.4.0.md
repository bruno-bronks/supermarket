# 22 • Contrato da regra 1.4.0: freio da câmera mais sensível
**Situação: aprovado em 24/12/2026; avaliado em 25/12/2026, aceite principal não cumprido, regra mantida por decisão de 25/12/2026.** Só simulação: nenhum equipamento é comprado nem ligado (decisão de 22/12/2026). `shadow.py`, a API, a captura, os formatos e as telas não mudam.

Requisito: RF10, pendente até a bancada real. Continua o [contrato da regra 1.3.0](20-contrato-regra-1.3.0.md) e o resultado das [condições da câmera virtual](21-contrato-condicoes-camera.md).

## Problema
Duas medições deixaram passar retiradas cobradas da pessoa errada com a regra 1.3.0:
- **Condições `dificil`**, contrato 21: 1 retirada errada em 794, na semente 1503.
- **Marcadores de 12/15 mm**, avaliação da 1.3.0: 5 retiradas erradas em 753, nas sementes 1401 a 1405.

Nos dois casos, a câmera lê bem no geral e perde a pulseira justamente no gesto, ao lado de outra pessoa.

## Diagnóstico
A tarefa da semente 1503 foi repetida fora da medição. Essa semente já tinha sido usada e não volta a ser avaliada.
- Aos 270 s, a visita C01-1 pegou 2 cafés na zona A, ao lado da C05-1.
- A mão cobriu a pulseira de C01-1. A câmera leu só a de C05-1, numa observação com uma pessoa vista, e C05-1 levou a cobrança.
- O produto e a quantidade estavam certos; só a pessoa estava errada. A outra retirada errada da 1.2.0 nessa semente foi igual.
- O freio não disparou. Nos 10 min anteriores houve 40 observações com a câmera ligada, e só 1 sem pulseira: 2,5%, abaixo do limite de 5%.
- A pulseira de C01-1 tinha sido lida na zona vizinha 5 s antes. A pessoa não estava invisível; ficou escondida por um instante.

## O que o protótipo mostrou
Sementes de ajuste 21 e 22, 60 visitas, câmera virtual e anotação perfeita. Cada célula traz retiradas certas • erradas • em revisão. O roteiro e os números estão em `evidence/s7/regra-1.4.0/prototipo.py` e `prototipo.jsonl`.

| Captura | Gestos sem pulseira | Regra 1.3.0 (5%) | A: limite 3% | A: limite 2% | B: outra pessoa nos 5 s anteriores |
|---|---|---|---|---|---|
| `ideal`, semente 21 | 0 de 168 | 106 • 0 • 62 | igual | igual | 42 • 0 • 126 |
| `ideal`, semente 22 | 0 de 138 | 95 • 0 • 43 | igual | igual | 53 • 0 • 85 |
| `sala`, semente 21 | 0 de 168 | 59 • 0 • 109 | igual | igual | 26 • 0 • 142 |
| `sala`, semente 22 | 0 de 138 | 68 • 0 • 70 | igual | igual | 37 • 0 • 101 |
| `ideal` com as seis falhas, duas sementes | 2 de 1.756 | 12 capturas | iguais | iguais | de 25% a 69% das certas perdidas |
| 12/15 mm, semente 21 | 6 de 168 | 90 • 0 • 78 | 46 • 0 • 122 | 33 • 0 • 135 | 36 • 0 • 132 |
| 12/15 mm, semente 22 | 4 de 138 | 72 • **1** • 65 | 32 • 0 • 106 | 17 • 0 • 121 | 46 • 0 • 92 |
| `dificil`, semente 21 | 7 de 168 | 10 • 0 • 158 | 2 • 0 • 166 | 2 • 0 • 166 | 2 • 0 • 166 |
| `dificil`, semente 22 | 11 de 138 | 8 • 0 • 130 | 0 • 0 • 138 | 0 • 0 • 138 | 5 • 0 • 133 |
| Diagnóstico, `dificil`, semente 1503 | 9 de 155 | 7 • **1** • 146 | 6 • **1** • 147 | 6 • 0 • 148 | não medido |

Três conclusões:
1. **A alternativa B não serve.** "Outra pessoa lida há pouco" acontece quase sempre numa bancada com três zonas. Com câmera boa, ela mandou para revisão de 25% a 69% das retiradas certas. É o mesmo motivo que descartou "alguém dentro da bancada" no contrato 20.
2. **A alternativa A não custa nada com câmera dentro da especificação.** Com `ideal`, `sala` e as seis falhas, nada mudou. Gesto sem pulseira só aparece quando a câmera está ruim.
3. **Só o limite de 2% pega o caso do diagnóstico.** O de 3% pegou o erro de 12/15 mm, mas não o da semente 1503. O preço do de 2%: com 12/15 mm, as certas caem para cerca de um terço.

**A evidência é pequena.** Nas sementes de ajuste, a 1.3.0 errou uma vez só. A avaliação única é que vai dizer se o ganho se repete.

## A ideia
A regra 1.4.0 é a 1.3.0 com o limite do freio em **2%**, no lugar de 5%. Janela, mínimo e motivo continuam os mesmos.

**O que isso quer dizer na prática.** Com o movimento da bancada, de 8 a 50 observações em 10 min, um único gesto sem pulseira já passa de 2%. A regra vira: "se a câmera perdeu alguma pulseira nos últimos 10 min, não atribua ninguém". Com câmera boa, isso não acontece. Com câmera mediana, a bancada para de cobrar por atribuição até a câmera ser corrigida.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D103 | Regra **1.4.0**: a 1.3.0 com o limite nominal do freio em **2%**. Janela de 10 min, mínimo de 8 observações e o motivo `câmera perdendo pulseiras` continuam | Pega o caso do diagnóstico e o erro de 12/15 mm do protótipo, sem custo com câmera dentro da especificação |
| D104 | A 1.3.0, com 5%, passa a ser a anterior de comparação. A 1.2.0 e a 1.1.0 seguem disponíveis | Comparar nos mesmos dados |
| D105 | A campanha continua podendo trocar o limite (D89). Uma campanha que já grava `freio_camera` mantém o próprio valor | O valor certo depende da câmera real |
| D106 | A alternativa B, outra pessoa por perto, fica registrada como descartada, com os números do protótipo | Não repetir o teste |
| D107 | Avaliação única, com os arquivos da regra congelados antes e sementes nunca usadas **1601 a 1605**, 60 visitas, anotação perfeita. Capturas: `ideal` com as sete falhas, `sala`, `dificil` e 12/15 mm | 1001 a 1505 já foram vistas; 11, 21 e 22 são de ajuste; 1503 serviu ao diagnóstico |
| D108 | A versão da bancada passa a 1.5.0 | A regra mudou |

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Regra 1.3.0 | Com o limite de 5%, os mesmos números da avaliação dela nas mesmas sementes |
| `ensaios`, 14 cenários, sementes 1301 a 1305 | 1.4.0 igual à 1.3.0 |
| Casos à mão | Um gesto sem pulseira entre 8 e 49 observações trava; 2% exatos não travam; campanha com o próprio limite é respeitada |
| `ideal` com as sete falhas e `sala`, sementes 1601 a 1605 | Nenhuma retirada errada a mais que a 1.3.0. Revisões novas relatadas; a expectativa é nenhuma |
| `dificil` e 12/15 mm, sementes 1601 a 1605 | Menos retiradas erradas que a 1.3.0, ou as mesmas se ela não errar, somadas as cinco sementes. Certas perdidas relatadas |
| Previsão sem acesso à anotação | Trocar a anotação não muda as previsões |
| Regressão | Toda a suíte Python nos dois bancos, com e sem OpenCV; frontend e integração aprovados |

Se a avaliação não cumprir o exigido, o resultado será relatado como está, sem trocar de sementes nem de valores. A avaliação deve levar de 2 a 3 horas, por causa do perfil `dificil`.

## Limites conhecidos
- **Pessoa escondida sem nenhum gesto perdido.** Se a câmera não perdeu nenhuma pulseira nos 10 min anteriores, o erro passa, como na 1.3.0.
- **Começo da sessão.** Com menos de 8 observações, a regra continua sem travar.
- **Câmera mediana.** Com 12/15 mm, a bancada deixa de atribuir cerca de dois terços das retiradas certas. Essa câmera está fora da especificação revista no contrato 21.
- **Outras causas na bancada real.** Um gesto sem pulseira por outro motivo, como a balança, também trava a regra por 10 min. Na simulação, a falha da balança gerou um gesto sem pulseira por semente e não mudou nenhuma decisão. Na bancada real, esse custo terá de ser medido.
- **Evidência pequena.** O ganho do protótipo é de um erro em duas sementes, mais o caso do diagnóstico.

## Implementação
| Parte | Conteúdo | Termina quando |
|---|---|---|
| 1. Regra e casos à mão | Limite nominal em 2%, a 1.3.0 como anterior, versões e testes. Só sementes de ajuste. O roteiro do diagnóstico vai para `evidence/s7/regra-1.4.0/` | Casos à mão, equivalência da 1.3.0 e `ensaios` iguais passam |
| 2. Avaliação única | Arquivos congelados, sementes 1601 a 1605 | Evidências em `evidence/s7/regra-1.4.0/` |

Registro: ADR-027 em [02-arquitetura.md](02-arquitetura.md), requisitos a partir de RF76 e resultado em STATUS.md.

## Fora deste contrato
- Achar a pessoa escondida por outro sinal, por imagem ou por outro sensor.
- Mudar a janela, o mínimo ou a leitura da câmera.
- Alterar `shadow.py`, a API, a captura, os formatos ou as telas.
- Definir a taxa de erro aceitável para uso real.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| Limite de 2%, de 3% ou nenhuma mudança? | 2%. É o único que pega o caso do diagnóstico, e com câmera dentro da especificação não custou nada. O de 3% pega só o erro de 12/15 mm. Sem mudança, a 1.3.0 continua com esses erros como limite conhecido | Início |
| Aceitar que uma câmera mediana, como a de 12/15 mm, perca cerca de dois terços das retiradas certas? | Sim. Erro silencioso cobra a pessoa errada; revisão só custa tempo. A câmera mediana está fora da especificação de qualquer jeito | Início |
| Avaliação de 2 a 3 horas, com o perfil `dificil`? | Sim. Roda em segundo plano, sem precisar de você | Parte 2 |

As três recomendações foram aprovadas em 24/12/2026, com o limite de 2%. Commit e envio continuam pedidos à parte.

## Detalhes da implementação
- **Duas conferências da câmera.** `camera` usa o limite nominal da 1.4.0, de 2%. `camera-1.3.0` usa o de 5% e só existe para a 1.3.0 de comparação. As duas juntas são recusadas.
- **Testes.** `test_regra_1_4_0.py` herda os casos da 1.3.0 que não dependem do limite e refaz os de limite com 2%. `test_freio_camera.py` passou a chamar a 1.3.0 explicitamente.
- **Diagnóstico.** `diagnostico.py` e `diagnostico.txt` reproduzem o caso da semente 1503.
- **Avaliação.** `avaliar.py` roda 56 tarefas em 4 processos: as capturas das sementes 1601 a 1605, a conferência da 1.3.0 em 12/15 mm nas sementes 1401 a 1405 e os `ensaios`.

## Resultado da avaliação • 25/12/2026
Rodada única, de 24/12/2026 16:45 a 25/12/2026 20:33, com os arquivos congelados antes e conferidos depois: iguais ao selo. O computador entrou em espera durante a rodada, e o tempo registrado das tarefas abertas inclui a pausa. Resultados em `avaliacao-regra-1.4.0.json` e `avaliacao.txt`.

| Aceite | Resultado | Cumprido |
|---|---|---|
| Regra 1.3.0 | 12/15 mm nas sementes 1401 a 1405: os mesmos números da avaliação dela, nas cinco | sim |
| `ensaios` | 1.4.0 igual à 1.3.0 nos 14 cenários, e a 1.3.0 repete a 1.2.0 nos 14 | sim |
| Casos à mão | `test_regra_1_4_0` | sim |
| `ideal` com as sete falhas e `sala` | Previsões com os mesmos números nas 40 capturas; nenhuma revisão pelo freio | sim |
| `dificil` e 12/15 mm | 2 retiradas erradas nas duas regras, somadas as cinco sementes | **não** |
| Previsão sem a anotação | `test_janela` | sim |
| Regressão | Ver docs/STATUS.md | ver STATUS |

Soma das cinco sementes, em retiradas certas • erradas • em revisão:

| Captura | Regra 1.3.0 | Regra 1.4.0 | Revisões pelo freio, 1.3.0 → 1.4.0 | Gestos sem pulseira |
|---|---|---|---|---|
| `ideal`, sem falha | 551 • 0 • 260 | igual | 0 → 0 | 0 de 811 |
| `ideal`, sete falhas | 2.834 • 8 • 2.024 | igual | 0 → 0 | 2 de 4.655 |
| `sala` | 367 • 0 • 444 | igual | 0 → 0 | 0 de 811 |
| `dificil` | 32 • **1** • 778 | 16 • **1** • 794 | 56 → 73 | 80 de 814 |
| 12/15 mm | 532 • **1** • 278 | 421 • **1** • 389 | 13 → 128 | 9 de 811 |
| 12/15 mm, conferência, 1401 a 1405 | 474 • **5** • 274 | 366 • **4** • 383 | 39 → 151 | 9 de 753 |

As 8 erradas com as falhas são da troca de pulseiras e aparecem nas duas regras.

**Por que os erros passaram** (`diagnostico-avaliacao.py`, sementes já avaliadas). Todos com outra pessoa ao lado; todos erram só a visita, menos o último:

| Erro | Observações anteriores | Gestos sem pulseira nelas | Motivo |
|---|---|---|---|
| 12/15 mm, semente 1603, aos 84 s | 7 | 1 | Começo da sessão: menos de 8 observações |
| 12/15 mm, semente 1404, aos 80 s | 5 | 2 | Começo da sessão |
| 12/15 mm, semente 1401, aos 272 s e 870 s | 42 e 111 | 0 e 0 | A câmera não tinha perdido nenhuma pulseira |
| 12/15 mm, semente 1405, aos 718 s | 101 | 1 | Abaixo de 2% |
| `dificil`, semente 1605, aos 75 s | 7 | 3 | Começo da sessão. Este erra a **quantidade**, não a visita: 1 café, com outra pessoa ao lado |

**O que isso diz.**
- O caso do diagnóstico, em que um limite menor bastava, era exceção. Na maior parte dos erros, ou a sessão estava começando, ou a câmera não tinha perdido pulseira nenhuma antes. Nenhum limite pega esses casos.
- Com câmera dentro da especificação, a 1.4.0 não custa nada. Com câmera ruim ou mediana, custa certas e não tirou erros nas sementes novas.
- O que sobra é o limite conhecido desde o contrato 17: a pessoa escondida no instante do gesto, sem sinal antes. Reduzir isso exige outro sinal, fora deste contrato.

**Decisão de 25/12/2026.** A 1.4.0 continua como regra nova: não custa nada com câmera dentro da especificação e nunca errou mais que a 1.3.0. O ganho é pequeno, 6 erros contra 7 nas dez sementes, e o aceite principal não foi cumprido.
