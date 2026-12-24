# Medição das condições da câmera virtual

Contrato 21. Rodada única de 2026-12-23 16:14 a 2026-12-24 12:30, 4 processos, OpenCV 5.1.0. Bancada: sementes 1501 a 1505, 60 visitas, 1080p, 40 e 50 mm, sem borrão, anotação perfeita. Leitor: semente 1501.

Os perfis são escolhas fixadas antes da rodada, não medidas de uma sala. O resultado mede o programa, não uma câmera.

## Leitor, imagens soltas

Leitura sem borrão, em % dos marcadores colocados; entre parênteses, com 4 ms. Errados: código que não estava na imagem.

| Perfil | Pulseira 20 mm | 30 mm | 40 mm | Embalagem 20 mm | 30 mm | 50 mm | Códigos errados | Zona ou lugar errado |
|---|---|---|---|---|---|---|---|---|
| `ideal` | 100,0% (78,1%) | 100,0% (100,0%) | 100,0% (100,0%) | 100,0% (87,5%) | 100,0% (99,6%) | 100,0% (100,0%) | 0 em 9.180 | 0 |
| `sala` | 82,6% (50,7%) | 83,7% (80,7%) | 81,5% (81,5%) | 64,2% (49,6%) | 65,8% (65,4%) | 66,7% (66,7%) | 0 em 9.180 | 60 |
| `dificil` | 33,3% (7,0%) | 43,0% (24,8%) | 42,2% (33,0%) | 20,4% (10,8%) | 30,0% (23,3%) | 28,8% (25,4%) | 0 em 9.180 | 510 |
| `dificil-luz` | 100,0% (75,6%) | 100,0% (100,0%) | 100,0% (100,0%) | 100,0% (85,4%) | 100,0% (99,2%) | 100,0% (100,0%) | 0 em 9.180 | 0 |
| `dificil-sombra` | 100,0% (75,9%) | 100,0% (100,0%) | 100,0% (100,0%) | 100,0% (87,9%) | 100,0% (99,6%) | 100,0% (100,0%) | 0 em 9.180 | 0 |
| `dificil-mao` | 65,2% (47,4%) | 65,9% (60,4%) | 65,9% (61,5%) | 100,0% (87,5%) | 100,0% (99,6%) | 100,0% (100,0%) | 0 em 9.180 | 0 |
| `dificil-reflexo` | 100,0% (78,1%) | 100,0% (100,0%) | 100,0% (100,0%) | 58,3% (49,2%) | 58,3% (58,3%) | 58,3% (58,3%) | 0 em 9.180 | 0 |
| `dificil-impressao` | 100,0% (75,2%) | 100,0% (100,0%) | 100,0% (100,0%) | 100,0% (87,5%) | 100,0% (99,6%) | 100,0% (100,0%) | 0 em 9.180 | 0 |
| `dificil-ruido` | 100,0% (75,9%) | 100,0% (100,0%) | 100,0% (100,0%) | 99,2% (83,3%) | 97,5% (97,1%) | 99,2% (99,2%) | 0 em 9.180 | 51 |
| `dificil-lente` | 100,0% (79,6%) | 100,0% (100,0%) | 100,0% (100,0%) | 69,6% (59,6%) | 72,5% (72,1%) | 71,2% (71,2%) | 0 em 9.180 | 1044 |

## Bancada sem falha do simulador

Soma das cinco sementes, em retiradas: certas • erradas • revisão. Freio: hipóteses da 1.2.0 que a 1.3.0 levou à revisão por `câmera perdendo pulseiras`.

| Perfil | Regra 1.2.0 | Regra 1.3.0 | Gestos sem pulseira | Freio | Códigos errados | Pulseiras perdidas | Embalagens perdidas | Lugar trocado |
|---|---|---|---|---|---|---|---|---|
| `ideal` | 524 • 0 • 270 | 524 • 0 • 270 | 0 de 794 (0,0%) | 0 de 524 (0,0%) | 0 | 0 | 0 | 0 |
| `sala` | 345 • 0 • 449 | 345 • 0 • 449 | 0 de 795 (0,0%) | 0 de 345 (0,0%) | 0 | 4.808 | 10.920 | 18 |
| `dificil` | 93 • 2 • 698 | 25 • 1 • 767 | 97 de 794 (12,2%) | 71 de 95 (74,7%) | 0 | 13.517 | 21.210 | 5.087 |
| `dificil-luz` | 524 • 0 • 270 | 524 • 0 • 270 | 0 de 794 (0,0%) | 0 de 524 (0,0%) | 0 | 0 | 0 | 0 |
| `dificil-sombra` | 524 • 0 • 270 | 524 • 0 • 270 | 0 de 794 (0,0%) | 0 de 524 (0,0%) | 0 | 0 | 0 | 0 |
| `dificil-mao` | 520 • 0 • 274 | 512 • 0 • 282 | 5 de 794 (0,6%) | 8 de 520 (1,5%) | 0 | 9.352 | 0 | 0 |
| `dificil-reflexo` | 194 • 0 • 600 | 194 • 0 • 600 | 0 de 794 (0,0%) | 0 de 194 (0,0%) | 0 | 0 | 18.611 | 0 |
| `dificil-impressao` | 524 • 0 • 270 | 524 • 0 • 270 | 0 de 794 (0,0%) | 0 de 524 (0,0%) | 0 | 0 | 0 | 0 |
| `dificil-ruido` | 521 • 0 • 273 | 521 • 0 • 273 | 0 de 794 (0,0%) | 0 de 521 (0,0%) | 0 | 0 | 0 | 168 |
| `dificil-lente` | 362 • 0 • 431 | 362 • 0 • 431 | 0 de 793 (0,0%) | 0 de 362 (0,0%) | 0 | 0 | 0 | 9.368 |

## Bancada com as falhas do simulador, `ideal` e `sala`

| Falha | Perfil | Regra 1.2.0 | Regra 1.3.0 | Freio | Códigos errados |
|---|---|---|---|---|---|
| `camera` | `ideal` | 389 • 0 • 405 | 389 • 0 • 405 | 0 de 389 (0,0%) | 0 |
| `camera` | `sala` | 255 • 0 • 539 | 255 • 0 • 539 | 0 de 255 (0,0%) | 0 |
| `balanca` | `ideal` | 453 • 0 • 339 | 453 • 0 • 339 | 0 de 453 (0,0%) | 0 |
| `balanca` | `sala` | 298 • 0 • 460 | 298 • 0 • 460 | 0 de 298 (0,0%) | 0 |
| `troca` | `ideal` | 328 • 3 • 463 | 328 • 3 • 463 | 0 de 331 (0,0%) | 0 |
| `troca` | `sala` | 226 • 2 • 566 | 226 • 2 • 566 | 0 de 228 (0,0%) | 0 |
| `saida` | `ideal` | 480 • 0 • 314 | 480 • 0 • 314 | 0 de 480 (0,0%) | 0 |
| `saida` | `sala` | 318 • 0 • 476 | 318 • 0 • 476 | 0 de 318 (0,0%) | 0 |
| `deriva` | `ideal` | 513 • 0 • 281 | 513 • 0 • 281 | 0 de 513 (0,0%) | 0 |
| `deriva` | `sala` | 341 • 0 • 453 | 341 • 0 • 453 | 0 de 341 (0,0%) | 0 |
| `pulseira` | `ideal` | 526 • 0 • 268 | 526 • 0 • 268 | 0 de 526 (0,0%) | 0 |
| `pulseira` | `sala` | 347 • 0 • 447 | 347 • 0 • 447 | 0 de 347 (0,0%) | 0 |

## Os três resultados que mudariam o plano

| Resultado | Medido | Aconteceu |
|---|---|---|
| Código errado, em qualquer perfil | 0 | não |
| Retirada errada com `sala`, sem falha do simulador | 1.2.0: 0; 1.3.0: 0 | não |
| Freio da 1.3.0 acima de 10% das hipóteses com `sala` | 0,0% | não |

Tempo por tarefa: 83 a 53408 s.
