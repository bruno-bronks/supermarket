# 18 • Contrato do leitor de marcadores
**Situação: aprovado em 22/12/2026.** Só bancada virtual, com imagens sintéticas. Nenhuma câmera é ligada. `shadow.py`, `fusao.py`, a captura, a API e as telas não mudam.

Requisito: S7B, item "Escolher o tipo de marcador e o programa que o lê na imagem" da [especificação dos equipamentos](../bancada/especificacao-equipamentos.md). O [contrato da S7](14-contrato-s7.md) (D41) decidiu que a câmera lê marcadores impressos, não rostos nem corpos, e deixou o programa para uma decisão própria.

## Problema
A captura recebe, a cada quadro da câmera, só códigos: cada embalagem vista, com a zona e o lugar (`prateleira` ou `mao`), e cada pulseira vista, com a zona. Hoje esses quadros só vêm do simulador de equipamentos. **Não existe programa que tire esses códigos de uma imagem.** Sem ele, a câmera comprada não serve para nada.

A especificação deixou duas estimativas sem prova: o marcador precisa de pelo menos 40 pixels de lado, e a exposição de até 2 ms basta contra o borrão. As duas decidem a escolha da câmera e o tamanho das pulseiras.

## A ideia
Um programa que recebe uma imagem, acha os marcadores, transforma cada um em código, zona e lugar, e **descarta a imagem na hora**. Ele usa o detector de marcadores do OpenCV, que não depende de modelo treinado.

Antes de existir câmera, o programa é testado com **imagens sintéticas** que ele mesmo gera: marcadores em tamanhos, ângulos, alturas, borrões e coberturas variados, sobre um fundo de prateleira. O resultado mede o programa e responde às duas estimativas sob essas hipóteses. Luz real, brilho da embalagem e qualidade da impressão só a bancada mede.

**Não há protótipo.** O OpenCV não está instalado nesta máquina, e instalá-lo é a primeira decisão abaixo.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D69 | Dependência nova só da bancada: `opencv-contrib-python-headless`, com versão fixada, em `requirements-bancada.txt`. A API não a usa. Os testes que precisam dela são pulados quando ela falta | Pacote gratuito, licença Apache 2.0, sem interface gráfica. Mantém a API com as dependências de hoje |
| D70 | Família de marcadores escolhida pelo teste sintético entre **AprilTag 36h11** e **ArUco 4x4**: primeiro, nenhum código errado; depois, o menor tamanho em pixels com 99% de leitura | 36h11 erra menos e tem 587 códigos; 4x4 tem quadrados maiores, que podem ser lidos menores. O teste decide, com a regra fixada antes |
| D71 | Uma **tabela de marcadores** liga o número de cada marcador ao código da embalagem (`E00001`) ou da pulseira (`P07`). A campanha continua ligando o código ao produto | Separa o que está impresso do que a regra usa. Reimprimir uma pulseira não muda a campanha |
| D72 | Quatro **marcadores de referência** fixos nos cantos da prateleira definem, na imagem, a área de cada zona. Se eles saírem do lugar além de uma tolerância, o programa para de entregar quadros e avisa | Sem quadros, a captura já manda as leituras para revisão. A câmera mexida não vira erro silencioso |
| D73 | **Lugar:** `prateleira` quando o marcador está dentro da área da zona e com tamanho aparente perto do medido na altura da prateleira; `mao` quando está fora dessa área ou parece maior, sinal de que foi levantado. A pulseira recebe a zona cujo alcance a contém | A câmera vê de cima: quem levanta a embalagem a aproxima da lente. O limite de tamanho é hipótese, medido no dia de calibração |
| D74 | Cada pulseira leva o marcador **repetido três vezes** ao redor do pulso; cada embalagem, um na face de cima e um na lateral | A pulseira gira e a embalagem inclina na mão |
| D75 | O programa entrega os quadros no formato que a captura já lê, com o instante do relógio do computador na chegada da imagem. O atraso da câmera é medido no dia de calibração, como o da balança | Um só relógio (contrato da S7). Nenhum formato muda |
| D76 | **Nenhuma imagem é gravada nem enviada.** O teste confere que o programa não escreve arquivo além dos códigos e não abre conexão de rede. Só o modo `enquadrar`, para apontar a câmera sem voluntários, mostra a imagem na tela, sem gravar | Privacidade (LGPD e rascunho de privacidade da bancada) |
| D77 | Nesta entrega, a imagem vem só do gerador sintético. Ler uma câmera de verdade fica para quando ela existir, com o modo `piloto` e as aprovações que a captura já exige | Nenhum equipamento é ligado agora |

## O que muda na prática
- **Programa novo:** `simulator/bancada/marcadores.py` lê a imagem e devolve o quadro. `simulator/bancada/cena_sintetica.py` desenha as imagens de teste.
- **Comandos:** `python -m simulator.bancada marcadores ficha` gera as folhas para imprimir no tamanho certo, com a tabela de marcadores. `python -m simulator.bancada marcadores ensaio` roda o teste sintético e escreve o relatório.
- **Cadeia inteira sem câmera:** cena do simulador de equipamentos, desenhada quadro a quadro, lida pelo programa, entregue à captura.
- **GitHub:** o teste instala a dependência da bancada em um passo próprio.
- **Especificação dos equipamentos:** as duas estimativas passam a ter o resultado do teste sintético ao lado.

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Códigos errados | Nenhum, em pelo menos 10.000 marcadores sintéticos por família. Com zero, o limite de 95% fica em cerca de 0,03% |
| Tamanho mínimo | Relatado por família, com e sem borrão: o menor lado em pixels com 99% de leitura |
| Borrão | Leitura relatada para borrões equivalentes a 1, 2 e 4 ms com a mão a 1 m/s, em câmeras 1080p e 4K |
| Lugar | Com a geometria das imagens sintéticas, `prateleira` e `mao` certos em pelo menos 99% dos marcadores lidos. Mede o código, não a luz real |
| Câmera mexida | Referências deslocadas além da tolerância param a entrega e geram aviso |
| Cadeia inteira | Com marcadores grandes e sem borrão, as mesmas observações de quando o simulador entrega os quadros direto. Com marcadores pequenos ou borrão, leituras perdidas vão para revisão, nunca para a pessoa ou o produto errados |
| Velocidade | Quadros lidos por segundo em 1080p e 4K nesta máquina, relatados com a carga da CPU. Exigido: 10 ou mais em 1080p |
| Sem imagem guardada | Nenhum arquivo além dos códigos e nenhuma conexão de rede durante o ensaio |
| Ficha | Marcadores impressos no tamanho pedido, com a tabela de marcadores conferida contra a campanha |
| Regressão | Toda a suíte Python nos dois bancos, com e sem a dependência nova; frontend e integração aprovados |

Se a família escolhida precisar de mais de 40 pixels, a especificação será corrigida com o número medido, sem mudar o teste.

## Limites conhecidos
- Imagens sintéticas e programa têm o mesmo autor: o resultado mede o programa, não a câmera.
- Brilho de embalagem plástica, papel amassado, sombra da mão e luz que muda não estão nas imagens.
- O lugar pelo tamanho aparente depende da altura da câmera e de quanto a pessoa levanta a embalagem. Só a bancada confirma o limite.
- Pessoa sem pulseira continua invisível para a câmera.

## Fora deste contrato
- Ligar uma câmera, inclusive a do notebook.
- Reconhecer produto sem marcador ou acompanhar pessoas sem pulseira. Isso exige modelo de visão, com decisão própria, antes de S7C.
- Os programas das balanças e dos leitores, que dependem do modelo comprado.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| Instalar `opencv-contrib-python-headless` (e o NumPy, que vem junto) como dependência só da bancada? | Sim. Sem ela, não há leitor | Início |
| Escolher a família de marcadores pela regra de D70, sem nova consulta? | Sim. A regra fica escrita antes do teste | Teste sintético |
| Permitir ver a imagem na tela só no modo `enquadrar`, sem voluntários? | Sim. Sem isso, não há como apontar a câmera | Parte final |
| Pulseira com marcador de 40 mm ou mais? | Sim, até o teste dizer o mínimo | Ficha |

As quatro recomendações foram aprovadas em 22/12/2026, com a instalação do OpenCV só para a bancada.

## Detalhes da implementação
- **Dependência:** `opencv-contrib-python-headless` 5.1.0.95 e NumPy 2.5.5, fixados em `requirements-bancada.txt`. No GitHub, a suíte roda primeiro sem eles e depois os testes da bancada com eles.
- **Formatos novos:** `contracts/bancada/vista.json` e `tabela.json`. A tabela liga código a número do marcador, para o JSON não depender de chave numérica. Os formatos existentes não mudaram.
- **Altura pela perspectiva:** o leitor projeta os cantos do marcador no plano da prateleira, compara o maior lado com o tamanho impresso e daí tira a altura. Com ela, corrige a posição: sem isso, uma pulseira a 22 cm de altura, perto da divisa, pareceria estar na zona vizinha.
- **Âncoras longe da borda da imagem:** o detector recusa marcador colado na borda. Na vista do ensaio, as quatro ficam nos cantos da faixa da prateleira.
- **Uma cópia por objeto no desenho:** a ficha imprime três cópias por pulseira e duas por embalagem (D74), e o leitor fica com a mais de frente para a lente. As imagens sintéticas desenham só uma, então o ensaio não mede o ganho das cópias.
- **Leitura repetida:** imagens idênticas, com os mesmos objetos e o mesmo ruído, são lidas uma vez na cadeia inteira. O resultado é o mesmo, e 3.566 quadros viram cerca de 200 leituras.
- **Três rodadas do ensaio,** todas guardadas em evidence/s7/marcadores/. A primeira tinha dois defeitos da bancada de teste: a grade da varredura encostava na borda da imagem, e a contagem das pulseiras somava código errado com zona errada. A segunda corrigiu isso. A terceira corrigiu os casos degradados, em que o desenho usava marcador menor que o declarado na vista, e acrescentou um caso de 12 e 10 mm. O código do leitor não mudou entre as rodadas.

## Resultado do ensaio • 22/12/2026
Terceira rodada, semente 1. Relatório completo em evidence/s7/marcadores/marcadores.md.

| Aceite | Resultado | Cumprido |
|---|---|---|
| Códigos errados | AprilTag 36h11: 0 em 10.368. ArUco 4x4: 1 em 10.368 | sim |
| Família | **AprilTag 36h11**, pela regra de D70. O ArUco 4x4 lê menores (16 px contra 20 px), mas teve um código errado | — |
| Tamanho mínimo, 99% de leitura | 20 px nítido, 20 px com borrão de 2 px, 24 px com 4 px; nenhum com 8 px | relatado |
| Borrão nas pulseiras | 1080p: 100% até 4 ms, de 30 a 50 mm. 4K: 100% até 2 ms; com 4 ms, 60% a 99%, e uma pulseira na zona vizinha | relatado |
| Lugar e zona | 100% das 672 embalagens lidas | sim |
| Câmera mexida | Para com 12 px e avisa; só volta depois de nova calibração | sim |
| Cadeia inteira | Igual à entrega direta nas sete falhas do simulador, sem objeto fora do desenho | sim |
| Marcador ilegível | Com 25 e 20 mm, 20 e 15 mm ou borrão de 4 ms: nenhum erro. Com 20 e 15 mm somados a 4 ms, as leituras perdidas foram para revisão. **Com 12 e 10 mm: 1 retirada para a visita errada** | **não** |
| Velocidade | 1080p: 60 quadros por segundo; 4K: 16. Na primeira rodada, com a CPU em 100% por outros programas, 4 em 1080p | sim |
| Sem imagem guardada | Teste com rede e gravação bloqueadas | sim |
| Ficha | Tamanhos conferidos na folha gerada; tabela conferida contra a campanha | sim |

**A retirada errada.** Duas pessoas pegaram café na zona A com menos de 1 s de diferença. A pulseira de 10 mm de uma delas não foi lida; a câmera viu só a outra, e a regra 1.2.0 atribuiu a retirada a ela. A balança juntou as duas retiradas, então a quantidade também saiu errada. Recebendo os quadros direto do simulador, a mesma observação tinha duas pessoas e foi para revisão. É o caso q = 1 do contrato 17: pulseira ilegível é pessoa invisível, e o leitor não tem como saber que ela estava lá. O tamanho da pulseira entra na especificação como requisito, não como economia.
