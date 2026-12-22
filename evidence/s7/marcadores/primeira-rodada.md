# Ensaio sintético do leitor de marcadores

Imagens geradas pelo próprio programa, com câmera ideal de cima, ruído leve e sem distorção de lente. Mede o programa, não uma câmera: luz real, brilho de embalagem e impressão não estão aqui (contrato 18).

OpenCV 5.1.0. Semente 1.

## Famílias de marcadores

10368 marcadores por família, com giro livre e inclinação de até 30°. Leitura: marcador achado com o número certo. Errado: número diferente no lugar, ou leitura onde não havia marcador.

| Família | Códigos errados | Menor lado com 99% de leitura, sem borrão | borrão de 2 px | 4 px | 8 px |
|---|---|---|---|---|---|
| `apriltag_36h11` | 0 em 10368 | 20 px | 20 px | 32 px | nenhum |
| `aruco_4x4_250` | 1 em 10368 | nenhum | 48 px | nenhum | nenhum |

**Escolhida pela regra de D70:** `apriltag_36h11`.

**Leitura por lado e borrão, `apriltag_36h11`**

| Lado | borrão 0 px | borrão 2 px | borrão 4 px | borrão 8 px |
|---|---|---|---|---|
| 10 px | 13,9% | 5,2% | 0,0% | 0,0% |
| 12 px | 74,3% | 47,2% | 1,0% | 0,0% |
| 14 px | 92,7% | 80,2% | 5,6% | 0,0% |
| 16 px | 97,9% | 95,5% | 20,8% | 0,0% |
| 20 px | 100,0% | 99,7% | 83,0% | 1,0% |
| 24 px | 100,0% | 100,0% | 98,6% | 0,7% |
| 32 px | 99,3% | 100,0% | 100,0% | 33,3% |
| 40 px | 100,0% | 100,0% | 100,0% | 84,7% |
| 48 px | 100,0% | 100,0% | 100,0% | 92,4% |

**Leitura por lado e borrão, `aruco_4x4_250`**

| Lado | borrão 0 px | borrão 2 px | borrão 4 px | borrão 8 px |
|---|---|---|---|---|
| 10 px | 61,1% | 38,2% | 1,4% | 0,0% |
| 12 px | 88,5% | 71,9% | 6,6% | 0,0% |
| 14 px | 97,6% | 95,8% | 33,7% | 0,0% |
| 16 px | 99,7% | 98,6% | 63,5% | 0,0% |
| 20 px | 100,0% | 99,3% | 92,7% | 0,7% |
| 24 px | 100,0% | 100,0% | 98,6% | 12,2% |
| 32 px | 100,0% | 100,0% | 100,0% | 56,9% |
| 40 px | 98,3% | 99,0% | 99,7% | 73,6% |
| 48 px | 99,0% | 99,7% | 99,0% | 81,6% (1 errados) |

## Pulseiras na altura da mão

Câmera a 1,2 m da prateleira, cobrindo 1,5 m; pulseira de 15 a 22 cm acima dela; mão a 1 m/s.

| Câmera | Pulseira | Lado na imagem | sem borrão | exposição 1 ms | exposição 2 ms | exposição 4 ms |
|---|---|---|---|---|---|---|
| 1080p | 30 mm | 45 px | 100,0% | 100,0% | 100,0% | 100,0% |
| 1080p | 40 mm | 61 px | 100,0% | 100,0% | 100,0% | 100,0% |
| 1080p | 50 mm | 76 px | 100,0% | 100,0% | 100,0% | 100,0% |
| 4K | 30 mm | 91 px | 100,0% | 100,0% | 100,0% | 60,2% |
| 4K | 40 mm | 121 px | 100,0% | 100,0% | 100,0% | 92,6% |
| 4K | 50 mm | 151 px | 100,0% | 100,0% | 100,0% | 99,1% (1 errados) |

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
| 1080p | 4,3 | 231 | 0,54 de 8 | — |
| 4K | 1,9 | 528 | 0,77 de 8 | — |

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
| marcadores de 25 e 20 mm | 31 | 6 | 0 | 0 | 8 | 33 |
| exposição de 4 ms | 31 | 31 | 0 | 0 | 8 | 8 |
| marcadores de 20 e 15 mm | 31 | 0 | 0 | 0 | 8 | 39 |
| 20 e 15 mm, exposição de 4 ms | 31 | 0 | 0 | 0 | 8 | 39 |

## Aceite

| Item | Cumprido |
|---|---|
| Nenhum código errado, na varredura e nas pulseiras | **não** |
| Pelo menos 10.000 marcadores na família escolhida | sim |
| Lugar e zona certos em 99% das embalagens lidas | sim |
| Câmera mexida para a entrega | sim |
| Cadeia igual com marcadores grandes, em todas as falhas | sim |
| Marcadores pequenos ou borrão não criam erro | sim |
| 10 quadros por segundo ou mais em 1080p | **não** |
