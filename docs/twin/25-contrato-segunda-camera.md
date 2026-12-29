# 25 • Contrato da segunda câmera virtual
**Situação: aprovado em 29/12/2026.** Só simulação: a segunda câmera é virtual, e nada é comprado nem ligado (decisão de 22/12/2026). Este contrato não é proposta de compra. A regra, `shadow.py`, a API, os formatos da previsão e as telas não mudam.

Requisito: RF10, pendente até a bancada real. Continua o [contrato da troca que se desfaz](24-contrato-troca-desfeita.md) e o limite registrado desde o [contrato 17](17-contrato-duas-pessoas.md).

## Problema
Com câmera ruim ou mediana, a regra 1.5.0 ainda tem dois problemas, ambos vindos de uma única câmera vista de cima:
- **Pessoa escondida no instante do gesto.** A mão cobre a pulseira de quem pega, a câmera lê só a de quem está ao lado, e a retirada vai para a pessoa errada. Nas avaliações dos contratos 22 e 23, os erros de `dificil` e de 12/15 mm foram todos assim, menos um, que errou a quantidade.
- **Retiradas certas perdidas para a revisão.** Cada gesto sem pulseira trava as atribuições por 10 min. Na avaliação da 1.4.0, com `dificil`, foram 16 certas em 811 retiradas, porque 80 gestos ficaram sem pulseira. Com 12/15 mm, foram 421 certas.

Com câmera dentro da especificação, `ideal` e `sala`, nenhum dos dois acontece.

## A ideia
Uma **segunda câmera virtual** olha a mesma bancada de outro ponto. Cada quadro do simulador é desenhado e lido duas vezes, uma por câmera, e a captura junta as duas leituras antes da regra:
- uma pulseira lida por qualquer uma das câmeras conta como vista;
- uma embalagem lida pelas duas em lugares diferentes, prateleira numa e mão na outra, vale o que a câmera 1 leu, e o desencontro é contado.

A regra recebe as observações como hoje e não sabe quantas câmeras houve. Se a câmera 2 achar a pulseira escondida, a observação passa a ter duas pessoas e vai para revisão, em vez de cobrar a errada. Se diminuir os gestos sem pulseira, o freio trava menos e sobram mais certas.

**O que a segunda câmera não resolve.** A troca que se desfaz: a pulseira está no pulso errado, e as duas câmeras a leem certo. A pessoa escondida das duas câmeras ao mesmo tempo também passa.

## O ponto fraco do modelo
Na câmera virtual, a mão cobre uma fração do marcador, sorteada a cada 0,5 s. Na vida real, a mão que cobre a pulseira para a câmera de cima pode cobri-la também para a outra. O quanto as duas coberturas andam juntas é inventado, como o q do contrato 17:
- **cobre_nas_duas**: chance de a pulseira coberta na câmera 1 também estar coberta na câmera 2.
  - Com 1, a câmera 2 só ajuda pela geometria: outro ângulo e outra distância.
  - Com 0, as coberturas são independentes, o caso mais otimista.

Só a bancada real mede esse valor, e ela continua sem equipamento.

**Posição da câmera 2.** A câmera de hoje fica a 1,2 m, sobre o centro da prateleira, e a imagem mal cabe a bancada: deslocá-la deixa as âncoras e a prateleira para fora. A câmera 2 precisa de lente mais aberta, o que deixa cada marcador com menos pixels. A posição e a lente são fixadas no protótipo, antes da avaliação, com uma condição: enxergar as quatro âncoras e as três zonas.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D122 | `camera_virtual.ler` ganha a opção de duas câmeras. Com uma, a saída e `captura.json` ficam idênticos aos de hoje | As avaliações anteriores continuam valendo e comparáveis |
| D123 | As leituras se juntam por quadro, antes da regra: pulseira vista por qualquer câmera conta; embalagem em desencontro vale a da câmera 1, e o desencontro é contado | A regra e os formatos da previsão não mudam |
| D124 | A câmera 2 tem vista própria, com posição e lente fictícias, fixadas no protótipo com as sementes de ajuste 21 e 22 e registradas antes da avaliação | A câmera de hoje não tem folga para ser deslocada |
| D125 | `cobre_nas_duas` vale **0,5** na avaliação. No protótipo, também 0 e 1 | Valor intermediário. Com 1, o ganho é só o da geometria |
| D126 | O protótipo decide se a avaliação acontece: se, com `cobre_nas_duas` 0,5, a câmera 2 não diminuir os gestos sem pulseira em `dificil` nas sementes de ajuste, o contrato para ali e o resultado é relatado | Não gastar sementes novas com uma ideia que não funciona nem no ajuste |
| D127 | Avaliação única, com os arquivos congelados antes, sementes nunca usadas **1801 a 1805**, 60 visitas, anotação perfeita, regra 1.5.0. Capturas `ideal` com as sete falhas, `sala`, `dificil` e 12/15 mm, cada uma com uma e com duas câmeras | 1001 a 1720 já foram usadas; comparar uma e duas câmeras nos mesmos quadros |
| D128 | `captura.json` registra, com duas câmeras, o que cada uma leu, as pulseiras que só a câmera 2 achou e os desencontros | Saber de onde veio o ganho |
| D129 | A versão da bancada passa a 1.8.0 | Captura nova |

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Uma câmera | Saída de `camera_virtual.ler` idêntica à de hoje, nas capturas das sementes de ajuste e nos 14 cenários de `ensaios` |
| Junção à mão | Pulseira lida só pela câmera 2 entra; embalagem em desencontro fica com a leitura da câmera 1 e é contada; quadro recusado por uma câmera usa a outra |
| `cobre_nas_duas` 1 com a câmera 2 na mesma posição e lente da 1 | Mesmo resultado que uma câmera só: confere que o ganho medido vem do que é diferente na câmera 2 |
| `ideal` com as sete falhas e `sala`, sementes 1801 a 1805 | Nenhuma retirada errada a mais com duas câmeras. Revisões novas relatadas |
| `dificil` e 12/15 mm, sementes 1801 a 1805 | **Menos gestos sem pulseira com duas câmeras**, somadas as cinco sementes, e nenhuma retirada errada a mais. Certas e erradas relatadas |
| Previsão | A regra, `shadow.py` e os formatos da previsão sem mudança; a previsão não importa a câmera virtual |
| Regressão | Toda a suíte Python nos dois bancos, com e sem OpenCV; frontend e integração aprovados, rodando pelo `acordado.py` |

Se a avaliação não cumprir o exigido, o resultado será relatado como está, sem trocar de sementes nem de valores. A avaliação deve levar de 4 a 6 horas, porque `dificil` com duas câmeras lê o dobro de imagens. Ela roda pelo `acordado.py`, sem precisar de você.

## Limites conhecidos
- **Valor inventado.** O ganho depende de `cobre_nas_duas`, que só a bancada real mede. Com 1, sobra só o efeito da geometria.
- **Sem caso de erro para medir, de novo.** Nas avaliações das 1.4.0 e 1.5.0, as retiradas erradas com câmera ruim foram poucas: 1 a 2 em cinco sementes. Por isso o aceite principal são os gestos sem pulseira, que acontecem dezenas de vezes por semente, e não as erradas.
- **Mais revisão possível.** Uma pulseira a mais vista pela câmera 2 manda a observação para revisão. Isso protege contra a cobrança errada, mas pode tirar certas.
- **Código errado lido em dobro.** Com `dificil`, a câmera às vezes lê um código que não está na cena. Com duas câmeras, isso pode acontecer em qualquer uma delas.
- **Mesmo autor.** As imagens, as condições, o simulador e a segunda câmera têm o mesmo autor.
- **Sem decisão de compra.** Se a câmera 2 ajudar na simulação, isso vira uma pergunta para a bancada real, quando ela existir; não uma compra.

## Implementação
| Parte | Conteúdo | Termina quando |
|---|---|---|
| 1. Câmera 2 e protótipo | Vista da câmera 2, junção das leituras, `cobre_nas_duas`, testes de equivalência e da junção. Protótipo com as sementes de ajuste 21 e 22 em `evidence/s7/segunda-camera/` | Equivalência com uma câmera aprovada, e posição e lente registradas. Se D126 parar o contrato, termina aqui |
| 2. Avaliação única | Arquivos congelados, sementes 1801 a 1805 | Evidências em `evidence/s7/segunda-camera/` e regressão completa |

Registro: ADR-030 em [02-arquitetura.md](02-arquitetura.md), requisitos a partir de RF85 e resultado em STATUS.md.

## Fora deste contrato
- Qualquer mudança na regra, inclusive usar a discordância entre as câmeras como sinal próprio.
- Mudar a câmera 1, as condições `sala` e `dificil` ou as falhas do simulador.
- Especificar, cotar ou comprar uma segunda câmera real.
- Mudar `shadow.py`, a API, os formatos da previsão ou as telas.
- A troca que se desfaz, registrada no contrato 24.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| Juntar as leituras na captura, sem mudar a regra? | Sim. A regra continua a 1.5.0, e o efeito da câmera 2 fica medido sozinho. Usar a discordância como sinal seria outra regra, para depois | Início |
| `cobre_nas_duas` em 0,5 na avaliação, com 0 e 1 só no protótipo? | Sim. 0 seria otimista demais; 1 mede só a geometria e entra no protótipo | Início |
| Parar depois do protótipo se a câmera 2 não diminuir os gestos sem pulseira no ajuste? | Sim. Evita gastar as sementes 1801 a 1805 com uma ideia que não funciona | Parte 2 |
| Avaliação de 4 a 6 horas? | Sim. Roda em segundo plano pelo `acordado.py` | Parte 2 |

As quatro recomendações foram aprovadas em 29/12/2026. Commit e envio continuam pedidos à parte.

## Detalhes da implementação
- **Câmera inclinada.** Deslocada e olhando reto para baixo, a câmera 2 só cabe a bancada com lente bem mais aberta: a pulseira de 12 mm cairia de 18 para 12 px. Por isso `cena_sintetica.Camera` ganhou inclinação. Com 0, a projeção é a de antes. O leitor não mudou: ele situa o marcador pelo ponto da prateleira logo abaixo da lente, o que vale com a lente inclinada.
- **`cobre_nas_duas`.** Com essa chance, a câmera 2 repete a cobertura da câmera 1, com a mesma fração e o mesmo lado; senão, sorteia a própria. Assim, 1 dá coberturas iguais, 0 dá coberturas independentes, e a chance de cobrir em cada câmera continua a do perfil. O reflexo da câmera 2 é sempre sorteio próprio. Por isso o ensaio "câmera 2 igual à 1" usa `ideal` e `dificil-mao`, perfis sem reflexo.
- **Uma câmera.** A saída e o resumo de `camera_virtual.ler` ficaram idênticos aos de antes da mudança em 7 casos: `ideal`, as falhas `pulseira` e `troca`, `sala`, `dificil`, `dificil-mao` e 12/15 mm.
- **Testes.** `test_segunda_camera.py`: a junção à mão, a câmera 2 igual à 1, o resumo, as coberturas nos extremos, a projeção sem inclinação e que a previsão não importa a câmera virtual.

## Resultado do protótipo • 29/12/2026
Sementes de ajuste 21 e 22, 60 visitas, anotação perfeita, regra 1.5.0. Roteiro e números em `evidence/s7/segunda-camera/prototipo.py`, `prototipo.txt` e `prototipo.jsonl`. As três candidatas usam a lente da câmera 1 e miram a prateleira do lado do corredor. Somadas as duas sementes, em gestos sem pulseira e retiradas certas • erradas • em revisão:

| Captura | Uma câmera | Câmera 2 a 18° | Câmera 2 a 27° | Câmera 2 a 28°, mais alta |
|---|---|---|---|---|
| `dificil`, cobre_nas_duas 0,5 | 18; 2 • 0 • 304 | 7; 45 • 0 • 261 | 6; 41 • **1** • 264 | 9; 32 • 0 • 274 |
| 12/15 mm | 10; 50 • 0 • 256 | 8; 78 • 0 • 228 | 8; 78 • 0 • 228 | 9; 64 • 0 • 242 |
| `dificil` a 27°, cobre_nas_duas 0 e 1 | | | 0: 3; 72 • **1** • 233. 1: 10; 26 • **1** • 279 | |

- **Escolha, pelo critério fixado antes:** a de 27°, com 6 gestos sem pulseira em `dificil`, contra 7 da de 18°.
- **Parada (D126):** não se aplica. Em `dificil`, os gestos sem pulseira caíram de 18 para 6.
- **O valor inventado pesa:** com `cobre_nas_duas` 0, sobram 3 gestos sem pulseira; com 1, 10.

**A retirada errada nova** (`diagnostico.py` e `diagnostico.txt`), semente 21, `dificil`, aos 372 s, na zona A:
- Havia duas pessoas na zona: quem pegou, com a pulseira P15, e outra pessoa, com a P22.
- A P15 não foi lida por nenhuma das câmeras nos 3 s em volta do gesto.
- Com uma câmera, a P22 também quase não foi lida: a observação ficou com 0 pessoas e foi para revisão.
- Com duas câmeras, a câmera 2 leu a P22: a observação ficou com 1 pessoa, e a retirada foi cobrada dela.

**O que isso diz.** A junção só aumenta as pessoas vistas:
- de 1 para 2, protege, porque manda para revisão;
- de 0 para 1, quando quem pegou está invisível para as duas câmeras, troca uma revisão por uma cobrança errada.

É a pessoa escondida das duas câmeras, prevista nos limites, mas por um caminho que a proposta não tinha previsto. Os 215 desencontros de embalagem da semente 21 são iguais nos três valores de `cobre_nas_duas`; não entram nesse erro.

## Resultado da avaliação • 29/12/2026
Sementes 1801 a 1805, nunca usadas, 60 visitas, anotação perfeita, regra 1.5.0, câmera 2 a 27°, `cobre_nas_duas` 0,5. Arquivos congelados em `camera-congelada.sha256` antes de rodar; 100 tarefas, das 16:15 às 20:11. Números em `evidence/s7/segunda-camera/avaliacao-segunda-camera.json`, resumo em `avaliacao.txt` (feito por `resumo.py`) e andamento em `avaliacao.log`. Somadas as cinco sementes:

| Captura | Uma câmera: sem pulseira; certa • errada • revisão | Duas câmeras | Aceite |
|---|---|---|---|
| `dificil` | 54; 39 • 0 • 747 | **38**; 93 • 0 • 693 | Cumpre |
| 12/15 mm | 11; 318 • 1 • 467 | **6**; 408 • 1 • 377 | Cumpre |
| `sala` | 0; 329 • 0 • 457 | 0; 453 • 0 • 333 | Cumpre |
| `ideal`, sete falhas | iguais com uma e duas câmeras; 6 erradas na falha `troca`, nas duas | | Cumpre |

- **Gestos sem pulseira:** caíram de 54 para 38 em `dificil` (−30%) e de 11 para 6 em 12/15 mm.
- **Retiradas erradas:** nenhuma a mais. As 7 erradas com duas câmeras são as mesmas retiradas, com o mesmo resultado e 1 pessoa vista, da captura de uma câmera: a de 12/15 mm e as 6 da troca que se desfaz (contrato 24). Nenhuma errada de uma câmera deixou de ser errada.
- **Revisões novas:** nenhuma. Todas as mudanças, caso a caso, foram de revisão para certa: 54 em `dificil`, 90 em 12/15 mm e 124 em `sala`.
- **O caminho de 0 para 1 pessoa**, visto no protótipo, não apareceu nas sementes novas. Ele continua possível; a avaliação só mostra que não é frequente.
- **Em `ideal`**, a câmera 2 registra 32 desencontros de embalagem, sem mudar nenhum resultado.

| Aceite | Resultado | Cumprido |
|---|---|---|
| Uma câmera | Saída idêntica à de antes nos 7 casos conferidos; `test_segunda_camera` | sim |
| Junção à mão | `test_segunda_camera.Juntar` | sim |
| Câmera 2 igual à 1 | Mesma leitura com `cobre_nas_duas` 1, em `ideal` e `dificil-mao`; `test_segunda_camera.DuasCameras` | sim |
| `ideal` e `sala` | Nenhuma errada a mais; nenhuma revisão nova | sim |
| `dificil` e 12/15 mm | Sem pulseira 54 → 38 e 11 → 6; nenhuma errada a mais | sim |
| Previsão | Regra 1.5.0 e `shadow.py` sem mudança; a previsão não importa a câmera virtual (`test_segunda_camera.Versoes`) | sim |
| Regressão | Suíte Python nos dois bancos, com e sem OpenCV, frontend e integração aprovados, todos pelo `acordado.py`; detalhes em docs/STATUS.md | sim |

**O que isso permite dizer.** Na simulação, a segunda câmera reduz os gestos sem pulseira e troca revisões por retiradas certas sem cobrança errada a mais. Os números dependem de valores inventados (`cobre_nas_duas`, as condições e a posição da câmera 2), todos do mesmo autor. Isso vira uma pergunta para a bancada real, quando ela existir, e não uma compra.
