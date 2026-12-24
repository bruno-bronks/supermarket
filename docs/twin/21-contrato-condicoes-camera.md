# 21 • Contrato das condições da câmera virtual
**Situação: aprovado em 23/12/2026; medição feita em 24/12/2026.** Só simulação: nenhum equipamento é comprado nem ligado (decisão de 22/12/2026). `shadow.py`, `fusao.py`, a captura, a API e as telas não mudam.

Requisito: S7B sem equipamento. Continua a [câmera virtual](19-contrato-camera-virtual.md) e a [regra 1.3.0](20-contrato-regra-1.3.0.md). As duas terminam com o mesmo limite: "as imagens são ideais".

## Problema
As imagens da câmera virtual têm luz uniforme, papel e tinta perfeitos, ruído baixo, lente sem distorção, e nenhuma mão ou reflexo sobre os marcadores. Por isso, três números de hoje provavelmente são otimistas:
- **Tamanho dos marcadores.** A especificação pede pulseira de 40 mm e embalagem de 50 mm, com folga sobre os 20 mm em que a leitura começou a falhar. Essa folga foi medida em imagens ideais.
- **Códigos errados.** Nenhum em 10.368 marcadores lidos. Um código errado troca produto ou pessoa sem aviso, e imagens ruins são onde ele costuma aparecer.
- **Freio da regra 1.3.0.** Com câmera boa, nenhum gesto ficou sem pulseira, e o freio custou zero. Na bancada real, a mão de quem pega pode cobrir a própria pulseira. Se isso passar de 5% dos gestos, o freio trava uma câmera boa.

## A ideia
A câmera virtual ganha **condições de imagem**. São imperfeições desenhadas sobre a imagem sintética, antes do leitor, em três perfis fixos:
- `ideal`: a imagem de hoje, byte a byte;
- `sala`: uma sala comum com luz artificial;
- `dificil`: uma sala ruim.

Depois, os ensaios já existentes são repetidos com cada perfil: o do leitor (contrato 18) e o da bancada com as regras 1.2.0 e 1.3.0 (contrato 20). Nada no leitor nem nas regras muda neste contrato. O objetivo é medir, não corrigir. Se algo quebrar, a correção vira outro contrato, com os números deste.

## Condições
Os valores são fictícios, escolhidos antes de qualquer rodada. Eles representam situações plausíveis, não medidas.

| Condição | O que imita | `sala` | `dificil` |
|---|---|---|---|
| Luz | Brilho que muda de minuto a minuto, luz mais forte de um lado, cantos mais escuros | Brilho de 70% a 115%; ±20% de um lado ao outro; cantos 20% mais escuros | 45% a 125%; ±35%; 35% |
| Sombra da mão | Região mais escura em volta da mão, por cima da pulseira e da embalagem levantada | 25% mais escura | 45% |
| Mão cobrindo | Dedos ou palma sobre parte do marcador na mão. Sorteado por pulseira, a cada meio segundo | 20% dos quadros, cobrindo de 10% a 40% | 40% dos quadros, de 10% a 60% |
| Reflexo | Mancha branca saturada sobre a embalagem plástica. Fixa por embalagem e lugar, porque a lâmpada não se move | 30% das embalagens, cobrindo até 30% | 50%, até 50% |
| Impressão | Tinta menos preta e papel menos branco | Contraste 70% do ideal | 50% |
| Ruído do sensor | Imagem granulada, como em luz baixa | Desvio 6 (hoje 3) | 10 |
| Lente | Distorção em barril de lente grande-angular, **sem correção** no leitor | Leve (k1 = −0,05) | Forte (k1 = −0,12) |

Todas as condições são sorteadas pela semente: a mesma semente e o mesmo perfil geram as mesmas imagens.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D94 | `capturar --camera virtual` ganha `--condicoes ideal\|sala\|dificil`, padrão `ideal`. Com `ideal`, os arquivos não mudam | Mantém as evidências e os testes atuais |
| D95 | Os perfis têm os valores da tabela acima, fixados antes de qualquer rodada. Não há ajuste fino por linha de comando | Evita escolher o perfil pelo resultado. Valores diferentes exigem outro contrato |
| D96 | A lente não é corrigida no leitor. As âncoras continuam dando a vista, e o efeito da distorção na zona e no lugar fica medido | Corrigir exige calibrar a lente real. Primeiro, saber se faz falta |
| D97 | `captura.json` registra o perfil na seção `camera`, só quando não é `ideal`, com os mesmos contadores do contrato 19 e os códigos errados | A diferença entre cena e leitura fica medida por perfil |
| D98 | O comando `marcadores ensaio` ganha `--condicoes`. Ele relata leitura por tamanho, borrão e perfil, e os **códigos errados** separados | Responde se 40 e 50 mm bastam fora da imagem ideal |
| D99 | A leitura repetida (D83) continua para imagens idênticas. Com luz e mão variando, há menos repetição; o tempo é medido e relatado | Mantém o resultado; só o tempo muda |
| D100 | Medição única, com o código das condições congelado antes, sementes nunca usadas **1501 a 1505**, 60 visitas. A semente 11, de ajuste, serve só para conferir que o código funciona | As faixas de 1001 a 1405 já foram vistas |
| D101 | Se a especificação dos equipamentos ficar otimista diante dos resultados, ela é corrigida com os números medidos, como no contrato 18 | A especificação é o que será comprado um dia |
| D102 | A versão da bancada não muda: só entra uma opção nova, como no contrato 19 | Regras e formatos continuam os mesmos |

## O que será medido
Uma rodada, sementes 1501 a 1505, 60 visitas, câmera 1080p, 40 e 50 mm, sem borrão, anotação perfeita:

| Ensaio | Perfis | Relatado |
|---|---|---|
| Leitor, imagens soltas | `ideal`, `sala`, `dificil`, e cada condição sozinha no nível `dificil` | Leitura por tamanho (10 a 50 mm) e borrão (0 a 4 ms); códigos errados |
| Bancada sem falha do simulador | `ideal`, `sala`, `dificil`, e cada condição sozinha no nível `dificil` | Certas, erradas e revisão com as regras 1.2.0 e 1.3.0; gestos sem pulseira; revisões pelo freio |
| Bancada com as sete falhas | `sala` | O mesmo, comparado ao `ideal` da avaliação 1.3.0 |

Cada condição sozinha mostra quem causa cada efeito. A medição roda as duas regras sobre as mesmas capturas.

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Perfil `ideal` | Arquivos iguais byte a byte aos de hoje, na câmera virtual e no ensaio do leitor |
| Repetição | Mesma semente e mesmo perfil dão arquivos idênticos |
| Condições à mão | Para cada condição, um teste que confere a imagem: luz e sombra mudam o brilho onde devem, a mão cobre a fração sorteada, o reflexo fica na embalagem, a lente desloca mais os cantos que o centro |
| Sem imagem guardada | Nenhum arquivo novo além dos de hoje e nenhuma conexão de rede |
| Medição | Todos os números da tabela anterior, com denominadores, relatados como saírem. Sem trocar sementes, perfis ou valores depois de ver o resultado |
| Regressão | Toda a suíte Python nos dois bancos, com e sem OpenCV; frontend e integração aprovados |

Não há meta para os resultados: o contrato é de medição. Três resultados, porém, mudariam o plano, e serão destacados:
1. Algum **código errado**, em qualquer perfil.
2. Alguma **retirada errada** com `sala` e sem falha do simulador.
3. O **freio da 1.3.0** levando à revisão mais de 10% das hipóteses com `sala`, ou seja, travando uma câmera boa.

## Limites conhecidos
- **As condições são escolhas, não medidas.** Dizem como o programa reage a imagens piores, não como será a sala real.
- **Mesmo autor.** Imagens, condições, leitor e simulador continuam com o mesmo autor.
- **Tons de cinza.** Não há cor, foco nem compressão de vídeo.
- **Cópias impressas.** Continua desenhada uma cópia por objeto, e as três cópias da ficha (D74) podem compensar a mão cobrindo uma delas. Esse ganho não é medido.
- **Velocidade.** Com menos repetição de imagens, a medição pode levar horas. O tempo será relatado.

## Implementação
| Parte | Conteúdo | Termina quando |
|---|---|---|
| 1. Condições | Perfis em `cena_sintetica.py` e `camera_virtual.py`, opção nova nos comandos, testes à mão. Só a semente 11 | Perfil `ideal` byte a byte e testes das condições aprovados |
| 2. Medição única | Código congelado, sementes 1501 a 1505 | Evidências em `evidence/s7/condicoes-camera/` e especificação revista, se for o caso |

Registro: ADR-026 em [02-arquitetura.md](02-arquitetura.md), requisitos a partir de RF72 e resultado em STATUS.md.

### Detalhes da implementação
Escolhas feitas na parte 1, antes de congelar o código:
- **Perfis de uma condição.** Os perfis `dificil-luz`, `dificil-sombra`, `dificil-mao`, `dificil-reflexo`, `dificil-impressao`, `dificil-ruido` e `dificil-lente` aplicam um grupo do nível `dificil` e deixam o resto neutro. O comando `capturar --condicoes` aceita todos eles.
- **Comparação com falhas.** O `ideal` com as seis falhas também roda nas sementes 1501 a 1505. Assim a comparação com `sala` usa as mesmas visitas, em vez da avaliação 1.3.0, que usou outras sementes.
- **Processos.** A medição roda em 4 processos. Cada tarefa grava o próprio resultado, e o arquivo final é ordenado, sem depender da ordem de término.
- **Lente.** A distorção usa `f = 1/(1 + k1·r²)`, com `r` normalizado pela metade da largura da imagem. O leitor é calibrado na imagem do próprio perfil, já distorcida.
- **Velocidade.** Sombra e reflexo são borrados só na região em volta do objeto, com o mesmo resultado do borrão da imagem inteira e 9 vezes mais rápido.
- **Ensaio do leitor.** Usa a semente 1501, 10 imagens por combinação, tamanhos de 10 a 50 mm e borrões de 0, 2 e 4 ms. Cada imagem corresponde a um minuto diferente, para variar a luz.
- **Referência do `ideal`.** Antes de mudar o código, 140 arquivos do perfil `ideal` tiveram o hash gravado (`referencia-ideal.sha256`). Depois da mudança, os 140 continuam iguais.

## Resultado da medição
Rodada única, de 23/12/2026 16:14 a 24/12/2026 12:30, com o código congelado conferido depois: igual ao selo. Números completos em `evidence/s7/condicoes-camera/resumo.md` e `medicao.json`.

**Os três resultados que mudariam o plano: nenhum aconteceu.**

| Resultado | Medido |
|---|---|
| Código errado, em qualquer perfil | 0, nos 10 perfis do leitor (9.180 marcadores cada) e em todas as 120 tarefas |
| Retirada errada com `sala`, sem falha do simulador | 0 com a 1.2.0 e 0 com a 1.3.0, em 795 |
| Freio da 1.3.0 acima de 10% com `sala` | 0 de 345 hipóteses |

**Leitor, 1080p, sem borrão.** Com `sala`: pulseiras de 82% a 84%, embalagens de 64% a 67%. Com `dificil`: pulseiras de 33% a 43%, embalagens de 20% a 30%. No `ideal`, 100%. Cada condição sozinha, no nível `dificil`:
- **Reflexo:** leitura das embalagens em 58%.
- **Lente:** embalagens em 70% a 73%, com 1.044 leituras na zona ou no lugar errado.
- **Mão:** pulseiras em 65% a 66%.
- **Ruído:** embalagens em 97% a 99%.
- **Luz, sombra e impressão:** nenhuma perda.

**Bancada, sem falha do simulador**, cinco sementes, retiradas certas, erradas e em revisão:

| Perfil | Regra 1.2.0 | Regra 1.3.0 | Freio |
|---|---|---|---|
| `ideal` | 524 • 0 • 270 | 524 • 0 • 270 | 0 de 524 |
| `sala` | 345 • 0 • 449 | 345 • 0 • 449 | 0 de 345 |
| `dificil` | 93 • 2 • 698 | 25 • 1 • 767 | 71 de 95 |
| `dificil-reflexo` | 194 • 0 • 600 | 194 • 0 • 600 | 0 de 194 |
| `dificil-lente` | 362 • 0 • 431 | 362 • 0 • 431 | 0 de 362 |
| `dificil-mao` | 520 • 0 • 274 | 512 • 0 • 282 | 8 de 520 |

Luz, sombra, impressão e ruído deram o mesmo que o `ideal`, ou quase: o ruído deu 521 certas.

**Com as falhas do simulador**, `sala` não criou erro novo. As únicas erradas vieram da troca de pulseiras, já conhecida: 3 com `ideal` e 2 com `sala`, iguais nas duas regras. Câmera, balança, saída, deriva e pulseira: nenhuma errada; menos certas e mais revisão com `sala`.

**O que isso diz.**
- Imagem pior faz o programa decidir menos, não errar mais: as retiradas que a câmera não lê vão para revisão.
- A exceção é o `dificil` completo. Ele deixou passar 2 retiradas erradas com a 1.2.0 e 1 com a 1.3.0, na semente 1503. O freio levou à revisão 71 das 95 hipóteses, ou seja, percebeu a câmera ruim, mas não todas.
- Reflexo, lente e mão são o que pesa. A especificação dos equipamentos foi revista com esses números (D101).

**Tempo.** As tarefas levaram de 83 s a cerca de 1 h. O computador entrou em espera das 23:10 às 12:25, e o tempo registrado das quatro tarefas abertas nesse intervalo inclui a pausa, de 52.154 a 53.408 s. Os resultados não dependem do tempo.

## Fora deste contrato
- Corrigir o leitor, a lente ou as regras com base nos resultados.
- Mudar o limite do freio da 1.3.0.
- Cor, foco automático, compressão de vídeo e câmera real.
- Alterar `shadow.py`, `fusao.py`, a captura, a API ou as telas.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| Aceitar os valores fictícios dos perfis `sala` e `dificil`, fixados agora? | Sim. Fixar antes impede escolher o perfil pelo resultado | Início |
| Medir sem corrigir a lente nem mexer nas regras? | Sim. Primeiro saber o que quebra; a correção vem num contrato com os números | Início |
| Medição de várias horas, se for o caso? | Sim. Roda em segundo plano, sem precisar de você | Parte 2 |

As três recomendações foram aprovadas em 23/12/2026. Commit e envio continuam pedidos à parte.
