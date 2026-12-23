# 19 • Contrato da câmera virtual
**Situação: aprovado em 22/12/2026.** Só simulação: nenhum equipamento é comprado nem ligado (decisão de 22/12/2026). `shadow.py`, `fusao.py`, a captura, o leitor, a API e as telas não mudam.

Requisito: S7B sem equipamento. Continua o [contrato do leitor de marcadores](18-contrato-marcadores.md), que deixou o leitor só dentro do ensaio sintético.

## Problema
O comando `capturar --equipamento simulado` entrega à captura os quadros da câmera **já como códigos**, direto do simulador de equipamentos. O leitor de marcadores existe, mas fica fora desse caminho. Por isso, a bancada virtual não mostra o que muda na avaliação final (certas, erradas, revisão) quando se troca resolução, exposição ou tamanho dos marcadores.

O ensaio do contrato 18 provou que, com marcadores grandes, as duas entregas dão o mesmo resultado, e que com pulseira de 10 mm uma retirada foi para a visita errada. Mas isso ficou num relatório à parte, com 20 visitas, sem conciliação nem anotadores.

## A ideia
Uma opção `--camera virtual` em `capturar`. Cada quadro do simulador vira uma imagem sintética, o leitor a lê, e a captura recebe o que o leitor entregou, como receberia de uma câmera real. Todo o resto da bancada segue igual: anotação, conciliação, previsão e avaliação. A opção `--camera direta`, padrão, é a de hoje.

## O que já se sabe
Do ensaio do contrato 18, com 20 visitas e semente 1:

| Configuração | Comparado à entrega direta |
|---|---|
| 1080p, pulseira de 40 mm, embalagem de 50 mm, sem borrão | Mesmas observações nas sete falhas do simulador |
| Pulseira de 20 mm e embalagem de 25 mm, ou exposição de 4 ms | Mesmas retiradas certas, nenhum erro |
| Pulseira de 15 mm e embalagem de 20 mm, com 4 ms | 22 retiradas certas viraram revisão, nenhum erro |
| Pulseira de 10 mm e embalagem de 12 mm | Das 31 retiradas certas, 17 viraram revisão e **uma foi para a visita errada** |

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D78 | `capturar` ganha `--camera direta` (padrão, a de hoje) e `--camera virtual`. Com `direta`, os arquivos gravados não mudam | Mantém as evidências e os testes atuais |
| D79 | Na câmera virtual, as opções são resolução (`1080p` ou `4K`), exposição em ms, lado da pulseira e lado da embalagem em mm. Padrão: 1080p, 0 ms, 40 e 50 mm, os tamanhos da especificação. A família é a do leitor, AprilTag 36h11 | Permite comparar escolhas de câmera e de impressão na mesma bancada |
| D80 | A vista fictícia declara os tamanhos escolhidos | Na terceira rodada do contrato 18, vista e impressão com tamanhos diferentes confundiram o leitor |
| D81 | `bruto.jsonl` grava os quadros que o leitor entregou: é o que a captura recebeu. `captura.json` ganha a seção `camera`, com as opções, quadros lidos, quadros recusados, marcadores sem lugar no desenho, marcadores desconhecidos e quanto o lido difere da cena: embalagens perdidas, lugar trocado e pulseiras perdidas ou a mais | A diferença entre cena e leitura fica medida, não só o efeito final |
| D82 | O relatório de avaliação mostra a câmera na origem dos dados | Quem lê a avaliação sabe que câmera produziu aqueles números |
| D83 | Imagens idênticas, com os mesmos objetos e o mesmo ruído, são lidas uma vez. Nenhuma imagem é gravada (D76) | O resultado é o mesmo e o comando fica em minutos, não em horas |
| D84 | Sem a dependência da bancada, `--camera virtual` recusa com a instrução de instalação; `--camera direta` funciona | A API e a bancada atual não passam a depender do OpenCV |
| D85 | `ensaios`, que avalia as regras com observações sorteadas, não muda | Avaliações já feitas continuam reproduzíveis |

## O que muda na prática
- **Comando:** `python -m simulator.bancada capturar ensaio --equipamento simulado --camera virtual --anotadores`, com `--resolucao`, `--exposicao`, `--lado-pulseira` e `--lado-embalagem`.
- **Arquivos:** os mesmos de hoje; `captura.json` ganha a seção `camera`.
- **Relatório:** `avaliar` mostra a câmera e a diferença entre cena e leitura.
- **Guia de operação:** exemplo de comparação entre duas configurações de câmera.

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Câmera direta | Mesmos arquivos de hoje, byte a byte, para a mesma semente |
| Câmera virtual, padrão | Observações, saídas, entradas e referências iguais às da direta, com 60 visitas, nas sete falhas do simulador |
| Fluxo completo | Capturar com câmera virtual e anotadores, conciliar, prever com a regra 1.2.0 e avaliar, sem erro; o relatório mostra a câmera |
| Formato | `bruto.jsonl` válido pelo esquema atual; `captura.json` com a seção `camera` |
| Repetição | Duas capturas com a mesma semente e as mesmas opções dão arquivos idênticos |
| Câmera ruim | Com pulseira de 10 mm, `captura.json` conta as pulseiras perdidas, e a avaliação é relatada ao lado da direta, como está |
| Sem imagem guardada | Nenhum arquivo além dos de hoje e nenhuma conexão de rede |
| Sem a dependência | `--camera virtual` recusa com a instrução; `--camera direta` funciona |
| Tempo | Medido e relatado para 60 visitas em 1080p e 4K, com a carga da máquina |
| Regressão | Toda a suíte Python nos dois bancos, com e sem a dependência; frontend e integração aprovados |

## Limites conhecidos
- A câmera virtual é tão ideal quanto as imagens do contrato 18: sem luz irregular, brilho, distorção de lente ou mão cobrindo o marcador. Tornar as imagens menos otimistas é outro trabalho.
- A vista é fictícia. A montagem real terá outra geometria.
- Imagens, leitor e simulador têm o mesmo autor: mede o programa, não a bancada.

## Fora deste contrato
- Imagens mais realistas.
- Aviso de pessoa possivelmente invisível, que muda a regra.
- Câmera real.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| Padrão da câmera virtual: 1080p, sem borrão, pulseira de 40 mm e embalagem de 50 mm? | Sim, os valores da especificação | Início |
| `bruto.jsonl` com os quadros lidos, e não com os da cena? | Sim. É o que a captura recebeu, como seria com câmera real | Início |

## Detalhes da implementação
- **Módulo:** `simulator/bancada/camera_virtual.py`. Para cada quadro do simulador, ele desenha a imagem com `cena_sintetica.py`, a lê com o leitor do contrato 18 e devolve o quadro lido com o mesmo instante. A vista fictícia recebe os tamanhos escolhidos (D80). O leitor é calibrado uma vez, com a prateleira vazia.
- **Quadro recusado:** quando o leitor não entrega nada (âncoras cobertas ou câmera mexida), o quadro não chega à captura e é contado em `recusados`.
- **Diferença entre cena e leitura:** cada quadro lido é comparado ao quadro do simulador. Contam embalagens perdidas, com lugar trocado ou a mais, e pulseiras perdidas ou a mais.
- **Comando:** `capturar` ganhou `--camera`, `--resolucao`, `--exposicao`, `--lado-pulseira` e `--lado-embalagem`. As quatro últimas só valem com `--camera virtual`, e só com o equipamento simulado. Os lados vão de 10 a 200 mm, como na vista, e a exposição de 0 a 50 ms.
- **Ensaio do contrato 18:** a cadeia do ensaio passou a usar o mesmo módulo. Os números da terceira rodada se repetem.
- **GitHub:** a suíte roda primeiro sem o OpenCV. Depois, com a dependência da bancada, roda `test_marcadores`, `test_camera_virtual`, `test_bancada` e `test_captura`.

## Resultado • 22/12/2026
Semente 11, 60 visitas. Script em evidence/s7/camera-virtual/comparar.py, e resultados em `comparar.txt` e `comparar.json`.

| Aceite | Resultado | Cumprido |
|---|---|---|
| Câmera direta | Arquivos iguais byte a byte aos de antes da mudança, conferidos por hash (`referencia-direta.sha256`) | sim |
| Câmera virtual, padrão | Nas sete falhas, observações, saídas, entradas e referências iguais às da direta. Nenhum dos 9.491 quadros (7.118 com a falha da câmera) diferiu da cena | sim |
| Fluxo completo | Capturar em 4K com anotadores, conciliar, prever com a regra 1.2.0 e avaliar; o relatório mostra a câmera e a diferença | sim |
| Formato | `bruto.jsonl` válido pelo esquema de hoje; `captura.json` com a seção `camera` | sim |
| Repetição | Duas capturas iguais, arquivo por arquivo | sim |
| Câmera ruim | Ver abaixo: contada e relatada ao lado da direta | relatado |
| Sem imagem guardada | Teste com a rede bloqueada; a pasta tem os mesmos arquivos da direta, e nenhum outro | sim |
| Sem a dependência | `--camera virtual` recusa com a instrução de instalação; `--camera direta` funciona, sem o OpenCV | sim |
| Tempo | 60 visitas: 38 s em 1080p e 122 s em 4K, com a CPU em 15% e 13% antes. Nas sete falhas, de 34 a 85 s, com carga de 13% a 69% por outros programas | relatado |
| Regressão | Ver docs/STATUS.md | sim |

**Câmera ruim.** Pulseira de 10 mm e embalagem de 12 mm, em 1080p, avaliadas com anotação perfeita. Dos 9.491 quadros, 2.549 diferiram da cena: 2.468 pulseiras e 694 embalagens perdidas, sem nada trocado ou a mais.

| Entrega | Certas | Erradas | Revisão | Não detectadas |
|---|---|---|---|---|
| Direta | 99 | 0 | 44 | 2 |
| Câmera virtual ruim | 53 | **5** | 85 | 2 |

As cinco erradas erram só a visita. Produto, ação e quantidade estão certos. Na entrega direta, as mesmas retiradas foram para revisão por atribuição incerta, porque havia outra pessoa na zona. Com a pulseira de 10 mm ilegível, a câmera viu uma pessoa só. É o mesmo mecanismo do contrato 18, agora em 60 visitas: pulseira ilegível vira pessoa invisível. Com o padrão de 40 mm, não houve diferença nenhuma.
