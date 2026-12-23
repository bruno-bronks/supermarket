# 20 • Contrato da regra 1.3.0: câmera perdendo pulseiras
**Situação: aprovado em 23/12/2026.** Só simulação: nenhum equipamento é comprado nem ligado (decisão de 22/12/2026). `shadow.py`, a API, a captura, os formatos e as telas não mudam.

Requisito: RF10, pendente até a bancada real. Continua o [contrato de duas pessoas na gôndola](17-contrato-duas-pessoas.md) e o resultado da [câmera virtual](19-contrato-camera-virtual.md), que deixou de fora o "aviso de pessoa possivelmente invisível".

## Problema
Com pulseiras pequenas, a regra 1.2.0 cobra a pessoa errada sem avisar. Na câmera virtual com 10 e 12 mm, semente 11 e 60 visitas, houve **5 retiradas para a visita errada**, contra nenhuma na entrega direta. As cinco erram só a visita. Na direta, as mesmas retiradas iam para revisão, porque havia duas pessoas na zona. Com a câmera ruim, a pulseira de quem pegou não foi lida, e a regra viu só quem estava ao lado.

## O que não dá para fazer
**Achar a pessoa invisível.** O contrato 17 mostrou que, se a pulseira fica ilegível durante toda a janela (q = 1), nenhuma contagem da câmera a percebe. O protótipo deste contrato testou outro sinal: os leitores de entrada e saída sabem quem está na bancada. Ele não serve. Chega uma pessoa a cada 15 s, e cada visita dura de 20 a 60 s. Quase sempre há mais alguém dentro, e quase tudo iria para revisão.

## A ideia
Dá para perceber que **a câmera está perdendo pulseiras**. Toda retirada ou devolução tem alguém fazendo o gesto. Uma observação com a câmera funcionando e nenhuma pulseira lida (`pessoas` 0, sem `oclusao`) é um gesto cuja pulseira se perdeu. A 1.2.0 já manda essa observação para revisão. O que muda: se isso acontece com frequência, "uma pessoa vista" também deixa de ser confiável, porque pode ser uma de duas.

A regra 1.3.0 olha as observações recentes. Se a parcela de gestos sem pulseira passa de um limite, as hipóteses seguintes vão para revisão, com o motivo novo `câmera perdendo pulseiras`. Quando a câmera volta a ler, a parcela cai e a regra volta a atribuir.

É um freio de qualidade, não um detector: com câmera ruim, a bancada para de cobrar por atribuição em vez de errar.

## O que o protótipo mostrou
Sementes de ajuste 21 e 22, 60 visitas, câmera virtual e anotação perfeita. A janela usada foi de 10 min, com pelo menos 8 observações anteriores. Cada célula traz retiradas certas, erradas e em revisão.

| Câmera | Gestos sem pulseira | Regra 1.2.0 | 1.3.0, limite 2% | 1.3.0, limite 5% | 1.3.0, limite 10% |
|---|---|---|---|---|---|
| Padrão, 20/25 mm e 15/20 mm | 0% | igual nas duas sementes: 106 • 0 • 62 e 95 • 0 • 43 | igual | igual | igual |
| 12/15 mm, semente 21 | 3,6% | 102 • 0 • 66 | 33 • 0 • 135 | 91 • 0 • 77 | 102 • 0 • 66 |
| 12/15 mm, semente 22 | 2,9% | 95 • **1** • 42 | 17 • 0 • 121 | 72 • **1** • 65 | 95 • **1** • 42 |
| 15/20 mm com 4 ms, semente 21 | 61% | 36 • **11** • 121 | 5 • **1** • 162 | 5 • **1** • 162 | 5 • **1** • 162 |
| 15/20 mm com 4 ms, semente 22 | 75% | 26 • **2** • 110 | 0 • 0 • 138 | 0 • 0 • 138 | 0 • 0 • 138 |
| 10/12 mm, semente 21 | 61% | 40 • **9** • 119 | 5 • 0 • 163 | 5 • 0 • 163 | 5 • 0 • 163 |
| 10/12 mm, semente 22 | 49% | 42 • **6** • 90 | 4 • 0 • 134 | 4 • 0 • 134 | 4 • 0 • 134 |

Três conclusões:
1. **Com câmera boa, custo zero.** Nenhum gesto sem pulseira, nenhuma revisão a mais.
2. **Com câmera ruim, os erros quase somem, e as certas também.** Quase tudo vai para revisão. É o comportamento desejado: a câmera precisa ser corrigida, e a regra não deve cobrar ninguém enquanto isso.
3. **Na faixa intermediária, o limite decide.** Com 12/15 mm, a parcela fica perto de 3%: o limite de 2% já trava muito, e o de 10% não trava nada. O erro que sobrou com 12/15 mm e com 15/20 mm a 4 ms aconteceu sem a regra nova travar. Provavelmente foi no começo da sessão, antes de haver 8 observações anteriores; isso será conferido na implementação.

A 15/20 mm com 4 ms errou mais que a de 10 mm: o borrão apaga a pulseira em movimento, mas não a parada. Esse caso entra na avaliação.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D86 | Regra **1.3.0** em `fusao.py`, com a conferência nova `camera`, depois da janela e antes do histórico. `shadow.assess` não muda. A 1.2.0 passa a ser a anterior de comparação, e a 1.1.0 segue disponível pelas correções | Preserva a API v0.2 e permite comparar nos mesmos dados |
| D87 | Gesto sem pulseira: observação com `pessoas` 0 e sem `oclusao`. Para cada hipótese, conta-se a parcela entre as observações prontas (`disponivel_ms`) nos 10 min anteriores ao instante dela | Usa só campos que a observação já tem e só o passado, como uma bancada em operação |
| D88 | Acima de **5%**, com pelo menos **8** observações na janela, a hipótese vai para revisão com o motivo `câmera perdendo pulseiras`. Com menos de 8, nada muda | O limite de 5% não trava câmera boa e trava as ruins do protótipo. Exigir 8 evita travar por um gesto isolado |
| D89 | Janela, mínimo e limite são valores fictícios. A campanha de calibração pode trocá-los, como a janela de pessoas (D64) | O valor certo depende da câmera e da montagem reais |
| D90 | A revisão por este motivo também deixa o rastro em dúvida no histórico, como as demais | Mantém a conferência do histórico coerente |
| D91 | O relatório de avaliação mostra a parcela de gestos sem pulseira e quantas hipóteses o motivo novo levou à revisão | Quem lê sabe se a câmera travou a bancada |
| D92 | Avaliação única, com os arquivos da regra congelados antes, sementes nunca usadas **1401 a 1405**, 60 visitas, câmera virtual e anotação perfeita | 1001 a 1005, 1101 a 1105, 1201 a 1205 e 1301 a 1305 já foram vistas; 11, 21 e 22 são de ajuste |
| D93 | A versão da bancada passa a 1.4.0 | A regra mudou |

## O que muda na prática
- **Comando:** `prever --regra nova` passa a usar a 1.3.0. `ensaios` e o relatório comparam 1.2.0 e 1.3.0.
- **Formatos, captura e telas:** nada muda. A regra usa campos que a observação já tem.
- **Relatório:** uma linha com a parcela de gestos sem pulseira e o efeito do motivo novo.
- **Ensaio real:** se a bancada travar por este motivo, a câmera ou os marcadores precisam de ajuste antes de seguir. O guia de operação passa a dizer isso.

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Regra 1.2.0 | Mesmos números das evidências em `evidence/s7/regra-1.2.0/`, nas mesmas sementes |
| `ensaios`, 14 cenários, sementes 1301 a 1305 | 1.3.0 igual à 1.2.0: nesses cenários, gesto sem pulseira sempre vem com oclusão |
| Casos à mão | Abaixo e acima do limite, menos de 8 observações, só observações com oclusão e uma observação futura que não pode mudar a decisão. Cada caso com o resultado e o motivo esperados |
| Bancada, câmera padrão, sete falhas, sementes 1401 a 1405 | 1.3.0 igual à 1.2.0, sem nenhuma revisão pelo motivo novo |
| Bancada, câmera ruim (10/12 mm e 15/20 mm com 4 ms), sementes 1401 a 1405 | Menos retiradas erradas que a 1.2.0, somadas as cinco sementes. Certas perdidas relatadas |
| Bancada, 12/15 mm, sementes 1401 a 1405 | Relatado como está, com certas, erradas e revisão das duas regras |
| Previsão sem acesso à anotação | Trocar a anotação não muda as previsões |
| Regressão | Toda a suíte Python nos dois bancos, com e sem OpenCV; frontend e integração aprovados |

Se a avaliação não cumprir o exigido, o resultado será relatado como está, sem trocar de sementes nem de valores.

## Limites conhecidos
- **Não acha a pessoa invisível.** Com câmera boa e uma pulseira escondida por acaso, a 1.3.0 erra como a 1.2.0. Esse é o q do contrato 17.
- **Começo da sessão:** antes de 8 observações, a regra não sabe se a câmera está boa e não trava.
- **Câmera que piora aos poucos:** entre o primeiro gesto sem pulseira e o limite, alguns erros podem passar.
- **Imagens ideais:** o protótipo e a avaliação usam a câmera virtual, tão otimista quanto o contrato 18. Na bancada real, gestos sem pulseira podem ter outras causas, como a mão cobrindo o marcador, e o limite terá de ser medido.
- Em loja não haverá pulseira, e este freio não se aplica como está.

## Implementação
| Parte | Conteúdo | Termina quando |
|---|---|---|
| 1. Regra e casos à mão | Conferência `camera` em `fusao.py`, motivo novo e relatório, só com sementes de ajuste | Casos à mão, equivalência com a 1.2.0 e `ensaios` iguais passam |
| 2. Avaliação única | Arquivos congelados, sementes 1401 a 1405 | Evidências em `evidence/s7/regra-1.3.0/` |

Registro: ADR-025 em [02-arquitetura.md](02-arquitetura.md), requisitos a partir de RF68 e resultado em STATUS.md. O script e os números do protótipo já estão em `evidence/s7/regra-1.3.0/prototipo.py` e `prototipo.jsonl`.

## Fora deste contrato
- Achar a pessoa invisível, por imagem ou por outro sensor.
- Alterar `shadow.py`, a API, a captura, os formatos ou as telas.
- Parar a captura ou avisar o operador em tempo real: a regra só decide o que vai para revisão.
- Definir a taxa de erro aceitável para uso real.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| Aceitar que, com câmera ruim, quase tudo vá para revisão? | Sim. Erro silencioso cobra a pessoa errada; revisão só custa tempo, e a câmera ruim precisa de conserto de qualquer jeito | Início |
| Limite de 5%, janela de 10 min e mínimo de 8 observações? | Sim, até a bancada real medir | Início |
| Mudar o foco de "achar a pessoa invisível" para "perceber a câmera ruim"? | Sim. O primeiro não tem sinal na simulação; o segundo tem, e custa zero com câmera boa | Início |

As três recomendações foram aprovadas em 23/12/2026. Commit e envio continuam pedidos à parte.

## Detalhes da implementação
- **Campo da campanha:** D89 pede que a campanha possa trocar janela, mínimo e limite. O esquema `contracts/bancada/campanha.json` ganhou o campo opcional `freio_camera`. Quando ausente, ele não é gravado, e `campanha.json` sai byte a byte como antes. É a única mudança de formato, e só acrescenta um campo.
- **Versão da bancada 1.4.0 (D93):** muda o número em `captura.json` e `cenario.json`. O teste da câmera direta troca esse número pelo da referência e confere o resto byte a byte.
- **Regras disponíveis:** `prever --regra` aceita `atual`, `1.1.0`, `1.2.0` e `nova`. `ensaios` compara 1.2.0 e 1.3.0 e exige resultado igual em todos os cenários.
- **`regra.json`** ganha a seção `camera`: gestos com a câmera ligada, quantos sem pulseira e quantas hipóteses o freio levou à revisão.
- **O erro que sobrou no protótipo:** com 15/20 mm a 4 ms (semente 21), as únicas hipóteses que sobraram são dos primeiros 33 s da sessão, com menos de 8 observações anteriores. O erro é do começo da sessão, como suposto. Com 12/15 mm (semente 22), não: a parcela ficou em torno de 4,4%, abaixo do limite, e a regra não travou.

## Resultado da avaliação • 23/12/2026
Uma única rodada, das 13h04 às 13h50, com os arquivos congelados antes (evidence/s7/regra-1.3.0/regra-congelada.sha256). Sementes 1401 a 1405, 60 visitas, câmera virtual e anotação perfeita. Resultados em `avaliacao-regra-1.3.0.json` e `avaliacao.txt`.

| Aceite | Resultado | Cumprido |
|---|---|---|
| Regra 1.2.0 | Nos 14 cenários de `ensaios`, sementes 1301 a 1305, os mesmos números da avaliação da 1.2.0 | sim |
| `ensaios` | 1.3.0 igual à 1.2.0 nos 14 cenários | sim |
| Casos à mão | `test_freio_camera`: limite, mínimo, oclusão, janela, passado, campanha e histórico | sim |
| Câmera padrão, sete falhas | Previsões iguais nas 35 rodadas; nenhuma revisão pelo motivo novo | sim |
| Câmera ruim | Menos erradas nas duas configurações, ver abaixo | sim |
| 12/15 mm | Relatado abaixo | relatado |
| Previsão sem a anotação | `test_janela`: trocar a anotação não muda as previsões | sim |
| Regressão | Ver docs/STATUS.md | sim |

Soma das cinco sementes, em retiradas:

| Câmera | Regra | Certas | Erradas | Revisão | Gestos sem pulseira |
|---|---|---|---|---|---|
| Padrão, sete falhas | 1.2.0 e 1.3.0 | 3.170 | 4 | 2.096 | 4 de 5.072 |
| 10/12 mm | 1.2.0 | 217 | **23** | 513 | |
| | 1.3.0 | 12 | **0** | 741 | 420 de 754 |
| 15/20 mm com 4 ms | 1.2.0 | 117 | **18** | 618 | |
| | 1.3.0 | 6 | **0** | 747 | 557 de 754 |
| 12/15 mm | 1.2.0 | 513 | 5 | 235 | |
| | 1.3.0 | 474 | 5 | 274 | 9 de 753 |

- **Câmera boa:** nada muda. As 4 erradas são da falha `troca`, em que dois voluntários trocam as pulseiras, e aparecem nas duas regras. Os 4 gestos sem pulseira, um por semente, são da falha `balanca`; nenhum chegou ao limite.
- **Câmera ruim:** as 41 retiradas erradas da 1.2.0 viraram revisão. O preço foi o esperado: das 334 certas, sobraram 18. A bancada para de atribuir até a câmera ser corrigida.
- **12/15 mm, a faixa intermediária:** a regra não ajudou. As 5 erradas continuaram, e 39 certas viraram revisão, 38 delas na semente 1404, em que poucos gestos sem pulseira se juntaram e passaram de 5% por alguns minutos. Nas outras quatro sementes, o freio quase não agiu. É o limite do contrato: entre o primeiro gesto sem pulseira e o limite, os erros passam.

Os números valem para a câmera virtual, com imagens ideais. O limite real só a bancada mede.
