# Ensaio sintético do leitor de marcadores

Imagens geradas pelo próprio programa, com câmera ideal de cima, ruído leve e sem distorção de lente. Mede o programa, não uma câmera: luz real, brilho de embalagem e impressão não estão aqui (contrato 18).

OpenCV 5.1.0. Semente 1.

## Famílias de marcadores

10368 marcadores por família, com giro livre e inclinação de até 30°. Leitura: marcador achado com o número certo. Errado: número diferente no lugar, ou leitura onde não havia marcador.

| Família | Códigos errados | Menor lado com 99% de leitura, sem borrão | borrão de 2 px | 4 px | 8 px |
|---|---|---|---|---|---|
| `apriltag_36h11` | 0 em 10368 | 20 px | 20 px | 24 px | nenhum |
| `aruco_4x4_250` | 1 em 10368 | 16 px | 20 px | 24 px | nenhum |

**Escolhida pela regra de D70:** `apriltag_36h11`.

**Leitura por lado e borrão, `apriltag_36h11`**

| Lado | borrão 0 px | borrão 2 px | borrão 4 px | borrão 8 px |
|---|---|---|---|---|
| 10 px | 13,2% | 5,6% | 0,0% | 0,0% |
| 12 px | 73,3% | 47,6% | 1,4% | 0,0% |
| 14 px | 92,4% | 81,2% | 5,6% | 0,0% |
| 16 px | 97,9% | 95,5% | 23,3% | 0,0% |
| 20 px | 100,0% | 99,7% | 84,4% | 0,3% |
| 24 px | 100,0% | 100,0% | 99,3% | 1,0% |
| 32 px | 100,0% | 100,0% | 100,0% | 32,3% |
| 40 px | 100,0% | 100,0% | 100,0% | 84,4% |
| 48 px | 100,0% | 100,0% | 100,0% | 93,4% |

**Leitura por lado e borrão, `aruco_4x4_250`**

| Lado | borrão 0 px | borrão 2 px | borrão 4 px | borrão 8 px |
|---|---|---|---|---|
| 10 px | 60,8% | 40,6% | 1,0% | 0,0% |
| 12 px | 89,6% | 72,2% | 9,4% | 0,0% |
| 14 px | 97,2% | 94,4% | 30,9% | 0,0% |
| 16 px | 99,7% | 99,0% | 64,9% | 0,0% |
| 20 px | 100,0% | 99,3% | 94,1% | 1,0% |
| 24 px | 100,0% | 100,0% | 99,3% | 13,5% |
| 32 px | 100,0% | 100,0% | 99,7% | 54,2% |
| 40 px | 100,0% | 100,0% | 100,0% | 74,7% (1 errados) |
| 48 px | 100,0% | 100,0% | 100,0% | 82,3% |

## Pulseiras na altura da mão

Câmera a 1,2 m da prateleira, cobrindo 1,5 m; pulseira de 15 a 22 cm acima dela; mão a 1 m/s.

| Câmera | Pulseira | Lado na imagem | sem borrão | exposição 1 ms | exposição 2 ms | exposição 4 ms |
|---|---|---|---|---|---|---|
| 1080p | 30 mm | 45 px | 100,0% | 100,0% | 100,0% | 100,0% |
| 1080p | 40 mm | 61 px | 100,0% | 100,0% | 100,0% | 100,0% |
| 1080p | 50 mm | 76 px | 100,0% | 100,0% | 100,0% | 100,0% |
| 4K | 30 mm | 91 px | 100,0% | 100,0% | 100,0% | 60,2% |
| 4K | 40 mm | 121 px | 100,0% | 100,0% | 100,0% | 92,6% |
| 4K | 50 mm | 151 px | 100,0% | 100,0% | 100,0% | 99,1% (1 zona errada) |

Zona errada: código certo atribuído à zona vizinha, porque o borrão aumenta o lado aparente e o leitor supõe a pulseira mais alta. sem borrão: 0; 1 ms: 0; 2 ms: 0; 4 ms: 1.

## Lugar e zona das embalagens

Metade parada na prateleira, metade levantada de 15 a 22 cm e inclinada até 30°. A geometria das imagens é a mesma que o leitor supõe: confirma o código, não o limite real.

| Câmera | Colocadas | Lidas | Lugar e zona certos | Errados |
|---|---|---|---|---|
| 1080p | 480 | 480 | 100,0% | 0 |
| 4K | 192 | 192 | 100,0% | 0 |

## Câmera mexida

Tolerância de 4 px. Deslocada pela metade dela: segue lendo. Deslocada três vezes a tolerância: para e avisa ("câmera fora do lugar: âncora a 12 px"). De volta ao lugar, continua parada até nova calibração; recalibrada, volta a ler.

## Velocidade

| Câmera | Quadros por segundo | ms por quadro | CPU usada pelo leitor, em núcleos | Carga da máquina antes |
|---|---|---|---|---|
| 1080p | 60,4 | 17 | 2,90 de 8 | 51% |
| 4K | 15,6 | 64 | 2,71 de 8 | 83% |

## Cadeia inteira

Simulador de equipamentos, 20 visitas, semente 1: cada quadro vira imagem 1080p, o leitor a lê e a captura recebe o resultado. Imagens idênticas são lidas uma vez. "Igual": a captura dá as mesmas observações, saídas, entradas e referências de quando recebe os quadros direto do simulador.

| Falha | Quadros | Imagens lidas | Sem lugar no desenho | Quadros recusados | Igual |
|---|---|---|---|---|---|
| `nenhuma` | 3566 | 192 | 0 | 0 | sim |
| `camera` | 2675 | 137 | 0 | 0 | sim |
| `balanca` | 3566 | 324 | 0 | 0 | sim |
| `troca` | 3566 | 192 | 0 | 0 | sim |
| `saida` | 3566 | 192 | 0 | 0 | sim |
| `deriva` | 3566 | 192 | 0 | 0 | sim |
| `pulseira` | 3566 | 194 | 0 | 0 | sim |

**Marcadores pequenos ou borrados.** Regra 1.2.0 com anotação perfeita, contra a verdade do simulador.

| Caso | Certas, direto | lido | Erradas, direto | lido | Abstenções, direto | lido |
|---|---|---|---|---|---|---|
| marcadores de 25 e 20 mm | 31 | 31 | 0 | 0 | 8 | 8 |
| exposição de 4 ms | 31 | 31 | 0 | 0 | 8 | 8 |
| marcadores de 20 e 15 mm | 31 | 31 | 0 | 0 | 8 | 8 |
| 20 e 15 mm, exposição de 4 ms | 31 | 9 | 0 | 0 | 8 | 30 |
| marcadores de 12 e 10 mm | 31 | 13 | 0 | 1 | 8 | 25 |

## Aceite

| Item | Cumprido |
|---|---|
| Nenhum código errado, na varredura e nas pulseiras | sim |
| Pelo menos 10.000 marcadores na família escolhida | sim |
| Lugar e zona certos em 99% das embalagens lidas | sim |
| Câmera mexida para a entrega | sim |
| Cadeia igual com marcadores grandes, em todas as falhas | sim |
| Marcadores pequenos ou borrão não criam erro | **não** |
| 10 quadros por segundo ou mais em 1080p | sim |
