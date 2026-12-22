# Ensaios da bancada virtual

Simulação com erros fictícios. Mede a regra de `shadow.py` sob essas hipóteses, não a qualidade de um equipamento. Nenhum valor serve como meta ou calibração de campo.

Versão 1.3.0. Sementes de avaliação 1001, 1002, 1003, 1004, 1005, com 1000 visitas em cada uma.

## Seis variações do piloto

| Variação | Esperado | Obtido | Igual |
|---|---|---|---|
| A, −1000 g | hipótese, 2 un. | hipótese, 2 un. | sim |
| M, −1000 g | revisão, peso ambíguo | revisão, peso ambíguo | sim |
| B, −1000 g, câmera aponta café | revisão, produto incompatível | revisão, produto incompatível | sim |
| A, duas pessoas | revisão, atribuição incerta | revisão, atribuição incerta | sim |
| A, +500 g e ação devolver | hipótese, 1 un. | hipótese, 1 un. | sim |
| Padaria | revisão, peso variável fora do escopo | revisão, peso variável fora do escopo | sim |

## RF10 simulado

2000 repetições por linha. Na coluna com falha, a câmera erra com as taxas do cenário `combinado`. RF10 continua pendente até a bancada real.

| Situação | Câmera | Interações | Certas | Erradas | Abstenções | Não detectadas | Erradas sobre interações |
|---|---|---|---|---|---|---|---|
| Duas pessoas, uma retira | correta | 2000 | 0 | 0 | 2000 | 0 | 0,0% (0,0% a 0,2%) |
| Duas pessoas, uma retira | com falha | 2000 | 95 | 103 | 1802 | 0 | 5,1% (4,3% a 6,2%) |
| Retirada cruzada entre duas pessoas | correta | 4000 | 0 | 0 | 2858 | 1142 | 0,0% (0,0% a 0,1%) |
| Retirada cruzada entre duas pessoas | com falha | 4000 | 85 | 174 | 2599 | 1142 | 4,3% (3,8% a 5,0%) |
| Arroz devolvido em A | correta | 2000 | 0 | 0 | 2000 | 0 | 0,0% (0,0% a 0,2%) |
| Arroz devolvido em A | com falha | 2000 | 0 | 71 | 1929 | 0 | 3,5% (2,8% a 4,5%) |
| 1 café devolvido em B | correta | 2000 | 0 | 0 | 2000 | 0 | 0,0% (0,0% a 0,2%) |
| 1 café devolvido em B | com falha | 2000 | 0 | 0 | 2000 | 0 | 0,0% (0,0% a 0,2%) |
| 2 cafés devolvidos em B | correta | 2000 | 0 | 0 | 2000 | 0 | 0,0% (0,0% a 0,2%) |
| 2 cafés devolvidos em B | com falha | 2000 | 0 | 71 | 1929 | 0 | 3,5% (2,8% a 4,5%) |

Na retirada cruzada, a balança junta as duas pessoas em uma só leitura quando elas estão a menos de 1 s: uma interação recebe essa leitura e a outra conta como não detectada. As unidades desta entram em omitidas, mesmo que a leitura conjunta tenha ido para revisão.

## Cenários

| Cenário | Interações | Certas | Erradas | Abstenções | Não detectadas | Acerto quando decide | Erros silenciosos por mil visitas | Taxa de revisão |
|---|---|---|---|---|---|---|---|---|
| `ideal` | 12633 | 11750 | 0 | 883 | 0 | 100,0% (99,97% a 100,0%) | 0,0 (0,0 a 0,6) | 7,0% (6,6% a 7,4%) |
| `oclusao` | 12633 | 10586 | 0 | 2047 | 0 | 100,0% (99,96% a 100,0%) | 0,0 (0,0 a 0,6) | 16,2% (15,6% a 16,9%) |
| `ruido` | 12633 | 10721 | 0 | 1912 | 0 | 100,0% (99,96% a 100,0%) | 0,0 (0,0 a 0,6) | 15,1% (14,5% a 15,8%) |
| `deriva` | 12633 | 5940 | 0 | 6693 | 0 | 100,0% (99,9% a 100,0%) | 0,0 (0,0 a 0,6) | 53,0% (52,1% a 53,8%) |
| `atraso` | 12633 | 10628 | 0 | 2005 | 0 | 100,0% (99,96% a 100,0%) | 0,0 (0,0 a 0,6) | 15,9% (15,2% a 16,5%) |
| `confusao` | 12633 | 10402 | 0 | 2231 | 0 | 100,0% (99,96% a 100,0%) | 0,0 (0,0 a 0,6) | 17,7% (17,0% a 18,3%) |
| `identidade` | 12633 | 11216 | 534 | 883 | 0 | 95,5% (95,1% a 95,8%) | 106,8 (93,8 a 120,4) | 7,0% (6,6% a 7,4%) |
| `saida` | 12633 | 11750 | 0 | 883 | 0 | 100,0% (99,97% a 100,0%) | 0,0 (0,0 a 0,6) | 7,0% (6,6% a 7,4%) |
| `duas_pessoas` | 13297 | 10237 | 109 | 2581 | 370 | 99,0% (98,7% a 99,1%) | 21,8 (17,6 a 26,2) | 19,4% (18,8% a 20,1%) |
| `prateleira_errada` | 12633 | 10468 | 0 | 2165 | 0 | 100,0% (99,96% a 100,0%) | 0,0 (0,0 a 0,6) | 17,1% (16,5% a 17,8%) |
| `prateleira_confusao` | 12633 | 9262 | 19 | 3352 | 0 | 99,8% (99,7% a 99,9%) | 3,8 (2,2 a 5,4) | 26,5% (25,8% a 27,3%) |
| `combinado` | 13302 | 2453 | 189 | 10283 | 377 | 92,8% (91,8% a 93,8%) | 37,8 (32,0 a 44,0) | 77,3% (76,6% a 78,0%) |
| `embalagem` | 12633 | 793 | 0 | 11840 | 0 | 100,0% (99,5% a 100,0%) | 0,0 (0,0 a 0,6) | 93,7% (93,3% a 94,1%) |
| `embalagem_combinado` | 13302 | 2144 | 167 | 10614 | 377 | 92,8% (91,6% a 93,8%) | 33,4 (27,4 a 39,4) | 79,8% (79,1% a 80,5%) |

Sem falha alguma, a regra já se abstém na zona M quando o peso serve para 1 arroz ou 2 cafés. Esse custo está em todos os cenários.

## Regra 1.1.0 × regra 1.2.0

Mesmas observações. Sementes de avaliação 1301, 1302, 1303, 1304, 1305, 1000 visitas em cada uma.

| Cenário | Erros silenciosos por mil, 1.1.0 | 1.2.0 | Taxa de revisão, 1.1.0 | 1.2.0 | Exigido para os erros | Cumprido |
|---|---|---|---|---|---|---|
| `ideal` | 0,0 (0,0 a 0,6) | 0,0 (0,0 a 0,6) | 10,7% (10,2% a 11,3%) | 15,3% (14,7% a 16,0%) | não maior | sim |
| `oclusao` | 0,0 (0,0 a 0,6) | 0,0 (0,0 a 0,6) | 20,2% (19,6% a 21,0%) | 24,3% (23,6% a 25,1%) | não maior | sim |
| `ruido` | 0,0 (0,0 a 0,6) | 0,0 (0,0 a 0,6) | 20,2% (19,5% a 20,9%) | 24,2% (23,5% a 25,0%) | não maior | sim |
| `deriva` | 0,0 (0,0 a 0,6) | 0,0 (0,0 a 0,6) | 10,7% (10,2% a 11,3%) | 15,3% (14,7% a 16,0%) | não maior | sim |
| `atraso` | 0,0 (0,0 a 0,6) | 0,0 (0,0 a 0,6) | 20,1% (19,4% a 20,8%) | 24,3% (23,5% a 25,0%) | não maior | sim |
| `confusao` | 0,0 (0,0 a 0,6) | 0,0 (0,0 a 0,6) | 22,0% (21,3% a 22,7%) | 25,9% (25,2% a 26,7%) | não maior | sim |
| `identidade` | 0,4 (0,0 a 1,0) | 0,4 (0,0 a 1,0) | 16,2% (15,6% a 16,9%) | 20,6% (19,9% a 21,3%) | não maior | sim |
| `saida` | 0,0 (0,0 a 0,6) | 0,0 (0,0 a 0,6) | 15,1% (14,5% a 15,7%) | 19,5% (18,8% a 20,2%) | não maior | sim |
| `duas_pessoas` | 17,8 (14,2 a 21,6) | 5,6 (3,6 a 7,6) | 23,8% (23,0% a 24,5%) | 28,2% (27,5% a 29,0%) | menor, sem sobreposição dos intervalos | sim |
| `prateleira_errada` | 0,0 (0,0 a 0,6) | 0,0 (0,0 a 0,6) | 18,6% (18,0% a 19,3%) | 22,7% (21,9% a 23,4%) | não maior | sim |
| `prateleira_confusao` | 0,0 (0,0 a 0,6) | 0,0 (0,0 a 0,6) | 28,4% (27,6% a 29,2%) | 31,9% (31,1% a 32,7%) | não maior | sim |
| `combinado` | 9,6 (6,8 a 12,4) | 2,8 (1,4 a 4,4) | 59,7% (58,9% a 60,5%) | 62,1% (61,3% a 62,9%) | menor, sem sobreposição dos intervalos | sim |
| `embalagem` | 0,0 (0,0 a 0,6) | 0,0 (0,0 a 0,6) | 10,7% (10,2% a 11,3%) | 15,3% (14,7% a 16,0%) | não maior | sim |
| `embalagem_combinado` | 11,0 (8,0 a 14,0) | 3,8 (2,0 a 5,6) | 56,4% (55,6% a 57,3%) | 59,0% (58,2% a 59,9%) | não maior | sim |

**Custo sem falha alguma: motivos de revisão no cenário `ideal`, sobre todas as interações**

| Motivo | 1.1.0 | 1.2.0 |
|---|---|---|
| outra pessoa na janela | 0 (0,0%) | 560 (4,4%) |
| peso ambíguo | 788 (6,2%) | 788 (6,2%) |
| peso de outro produto | 563 (4,5%) | 586 (4,6%) |

**Motivos de revisão no cenário `duas_pessoas`**

| Motivo | 1.1.0 | 1.2.0 |
|---|---|---|
| atribuição incerta | 1823 (13,7%) | 1823 (13,7%) |
| devolução sem retirada | 21 (0,2%) | 12 (0,1%) |
| outra pessoa na janela | 0 (0,0%) | 616 (4,6%) |
| peso ambíguo | 797 (6,0%) | 797 (6,0%) |
| peso de outro produto | 624 (4,7%) | 616 (4,6%) |
| peso incompatível | 48 (0,4%) | 48 (0,4%) |
| produto incompatível | 6 (0,05%) | 6 (0,05%) |
| sentido divergente | 31 (0,2%) | 31 (0,2%) |

**Outros efeitos**

| Cenário | Carrinho completo sem revisão, 1.1.0 | 1.2.0 | Espera p95 até ficar definitiva, 1.1.0 | 1.2.0 |
|---|---|---|---|---|
| `ideal` | 100,0% (99,9% a 100,0%) | 100,0% (99,9% a 100,0%) | 35,3 s | 35,2 s |
| `oclusao` | 100,0% (99,9% a 100,0%) | 100,0% (99,9% a 100,0%) | 34,5 s | 34,3 s |
| `ruido` | 100,0% (99,9% a 100,0%) | 100,0% (99,9% a 100,0%) | 34,6 s | 34,3 s |
| `deriva` | 100,0% (99,9% a 100,0%) | 100,0% (99,9% a 100,0%) | 35,3 s | 35,2 s |
| `atraso` | 100,0% (99,9% a 100,0%) | 100,0% (99,9% a 100,0%) | 34,5 s | 34,3 s |
| `confusao` | 100,0% (99,9% a 100,0%) | 100,0% (99,9% a 100,0%) | 34,4 s | 34,1 s |
| `identidade` | 99,95% (99,8% a 99,99%) | 99,97% (99,8% a 99,99%) | 34,9 s | 34,7 s |
| `saida` | 100,0% (99,9% a 100,0%) | 100,0% (99,9% a 100,0%) | 35,3 s | 35,2 s |
| `duas_pessoas` | 91,4% (90,3% a 92,4%) | 92,3% (91,2% a 93,3%) | 35,6 s | 35,2 s |
| `prateleira_errada` | 100,0% (99,9% a 100,0%) | 100,0% (99,9% a 100,0%) | 34,9 s | 34,5 s |
| `prateleira_confusao` | 100,0% (99,8% a 100,0%) | 100,0% (99,8% a 100,0%) | 33,9 s | 33,7 s |
| `combinado` | 89,7% (87,7% a 91,4%) | 90,1% (88,1% a 91,8%) | 30,0 s | 29,4 s |
| `embalagem` | 100,0% (99,9% a 100,0%) | 100,0% (99,9% a 100,0%) | 35,3 s | 35,2 s |
| `embalagem_combinado` | 90,3% (88,5% a 91,8%) | 90,7% (88,8% a 92,3%) | 30,9 s | 30,2 s |

**Sensibilidade da regra 1.2.0.** q: parcela das pessoas não contadas no instante que continua escondida na janela. f: parcela das retiradas sem segunda pessoa em que a janela vê alguém de passagem. Valores inventados; só a bancada real os mede.

| Cenário | q | f | Erros silenciosos por mil | Taxa de revisão |
|---|---|---|---|---|
| `ideal` | 0,00 | 0,00 | 0,0 (0,0 a 0,6) | 10,7% (10,2% a 11,3%) |
| `ideal` | 0,00 | 0,05 | 0,0 (0,0 a 0,6) | 15,3% (14,7% a 16,0%) |
| `ideal` | 0,00 | 0,15 | 0,0 (0,0 a 0,6) | 25,4% (24,7% a 26,2%) |
| `ideal` | 0,00 | 0,45 | 0,0 (0,0 a 0,6) | 53,1% (52,3% a 54,0%) |
| `ideal` | 0,30 | 0,00 | 0,0 (0,0 a 0,6) | 10,7% (10,2% a 11,3%) |
| `ideal` | 0,30 | 0,05 | 0,0 (0,0 a 0,6) | 15,3% (14,7% a 16,0%) |
| `ideal` | 0,30 | 0,15 | 0,0 (0,0 a 0,6) | 25,4% (24,7% a 26,2%) |
| `ideal` | 0,30 | 0,45 | 0,0 (0,0 a 0,6) | 53,1% (52,3% a 54,0%) |
| `ideal` | 0,50 | 0,00 | 0,0 (0,0 a 0,6) | 10,7% (10,2% a 11,3%) |
| `ideal` | 0,50 | 0,05 | 0,0 (0,0 a 0,6) | 15,3% (14,7% a 16,0%) |
| `ideal` | 0,50 | 0,15 | 0,0 (0,0 a 0,6) | 25,4% (24,7% a 26,2%) |
| `ideal` | 0,50 | 0,45 | 0,0 (0,0 a 0,6) | 53,1% (52,3% a 54,0%) |
| `ideal` | 1,00 | 0,00 | 0,0 (0,0 a 0,6) | 10,7% (10,2% a 11,3%) |
| `ideal` | 1,00 | 0,05 | 0,0 (0,0 a 0,6) | 15,3% (14,7% a 16,0%) |
| `ideal` | 1,00 | 0,15 | 0,0 (0,0 a 0,6) | 25,4% (24,7% a 26,2%) |
| `ideal` | 1,00 | 0,45 | 0,0 (0,0 a 0,6) | 53,1% (52,3% a 54,0%) |
| `duas_pessoas` | 0,00 | 0,00 | 0,0 (0,0 a 0,6) | 24,9% (24,2% a 25,7%) |
| `duas_pessoas` | 0,00 | 0,05 | 0,0 (0,0 a 0,6) | 28,6% (27,8% a 29,3%) |
| `duas_pessoas` | 0,00 | 0,15 | 0,0 (0,0 a 0,6) | 36,6% (35,8% a 37,4%) |
| `duas_pessoas` | 0,00 | 0,45 | 0,0 (0,0 a 0,6) | 59,2% (58,4% a 60,1%) |
| `duas_pessoas` | 0,30 | 0,00 | 5,6 (3,6 a 7,6) | 24,6% (23,9% a 25,4%) |
| `duas_pessoas` | 0,30 | 0,05 | 5,6 (3,6 a 7,6) | 28,2% (27,5% a 29,0%) |
| `duas_pessoas` | 0,30 | 0,15 | 5,6 (3,6 a 7,6) | 36,3% (35,5% a 37,1%) |
| `duas_pessoas` | 0,30 | 0,45 | 5,6 (3,6 a 7,6) | 58,9% (58,1% a 59,7%) |
| `duas_pessoas` | 0,50 | 0,00 | 9,4 (6,8 a 12,0) | 24,4% (23,6% a 25,1%) |
| `duas_pessoas` | 0,50 | 0,05 | 9,4 (6,8 a 12,0) | 28,0% (27,2% a 28,8%) |
| `duas_pessoas` | 0,50 | 0,15 | 9,4 (6,8 a 12,0) | 36,0% (35,2% a 36,9%) |
| `duas_pessoas` | 0,50 | 0,45 | 9,4 (6,8 a 12,0) | 58,7% (57,8% a 59,5%) |
| `duas_pessoas` | 1,00 | 0,00 | 17,8 (14,2 a 21,6) | 23,8% (23,0% a 24,5%) |
| `duas_pessoas` | 1,00 | 0,05 | 17,8 (14,2 a 21,6) | 27,4% (26,6% a 28,1%) |
| `duas_pessoas` | 1,00 | 0,15 | 17,8 (14,2 a 21,6) | 35,4% (34,6% a 36,2%) |
| `duas_pessoas` | 1,00 | 0,45 | 17,8 (14,2 a 21,6) | 58,1% (57,2% a 58,9%) |
| `combinado` | 0,00 | 0,00 | 0,0 (0,0 a 0,6) | 60,3% (59,5% a 61,1%) |
| `combinado` | 0,00 | 0,05 | 0,0 (0,0 a 0,6) | 62,3% (61,5% a 63,1%) |
| `combinado` | 0,00 | 0,15 | 0,0 (0,0 a 0,6) | 66,1% (65,2% a 66,9%) |
| `combinado` | 0,00 | 0,45 | 0,0 (0,0 a 0,6) | 77,3% (76,6% a 78,0%) |
| `combinado` | 0,30 | 0,00 | 2,8 (1,4 a 4,4) | 60,1% (59,3% a 61,0%) |
| `combinado` | 0,30 | 0,05 | 2,8 (1,4 a 4,4) | 62,1% (61,3% a 62,9%) |
| `combinado` | 0,30 | 0,15 | 2,8 (1,4 a 4,4) | 65,9% (65,1% a 66,7%) |
| `combinado` | 0,30 | 0,45 | 2,8 (1,4 a 4,4) | 77,1% (76,4% a 77,8%) |
| `combinado` | 0,50 | 0,00 | 3,8 (2,2 a 5,6) | 60,0% (59,2% a 60,9%) |
| `combinado` | 0,50 | 0,05 | 3,8 (2,2 a 5,6) | 62,0% (61,2% a 62,8%) |
| `combinado` | 0,50 | 0,15 | 3,8 (2,2 a 5,6) | 65,8% (65,0% a 66,6%) |
| `combinado` | 0,50 | 0,45 | 3,8 (2,2 a 5,6) | 77,0% (76,3% a 77,8%) |
| `combinado` | 1,00 | 0,00 | 9,6 (6,8 a 12,4) | 59,7% (58,9% a 60,5%) |
| `combinado` | 1,00 | 0,05 | 9,6 (6,8 a 12,4) | 61,7% (60,9% a 62,5%) |
| `combinado` | 1,00 | 0,15 | 9,6 (6,8 a 12,4) | 65,5% (64,6% a 66,3%) |
| `combinado` | 1,00 | 0,45 | 9,6 (6,8 a 12,4) | 76,7% (76,0% a 77,4%) |

**Como ler.** Par formado por zona e horário, até 1 s de diferença se a campanha não disser outra, sem olhar o conteúdo. Proporções usam o intervalo de Wilson; taxas por mil visitas, reamostragem por visita. Com zero casos, o limite superior é 3 dividido pelo número de visitas. Os intervalos supõem visitas independentes, e uma troca de identidade afeta duas: nesses cenários eles podem ser estreitos demais. Na conta de unidades, o que foi para revisão fica fora, e erros opostos na mesma visita podem se cancelar.

## Cenário `ideal`

Erros simulados: nenhuma falha.

5000 visitas e 12633 interações: 11750 certas, 0 erradas, 883 abstenções e 0 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 1533.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 93,0% | 11750 de 12633 | 92,5% a 93,4% |
| Acerto quando decide | 100,0% | 11750 de 11750 | 99,97% a 100,0% |
| Carrinho completo, visitas sem revisão | 100,0% | 4166 de 4166 | 99,9% a 100,0% |
| Taxa de revisão | 7,0% | 883 de 12633 | 6,6% a 7,4% |
| Erros silenciosos por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades a mais por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades omitidas por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Atraso p95, tempo virtual | 664 ms | 12633 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 6930 | 0 | 224 | 0 |
| arroz | 0 | 4820 | 659 | 0 |
| nenhuma interação | 0 | 0 | — | — |

Motivos das abstenções (uma pode ter vários): peso ambíguo 883.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 6498 | 0 | 0 | 0 |
| B | 4820 | 0 | 0 | 0 |
| M | 432 | 0 | 883 | 0 |

## Cenário `oclusao`

Erros simulados: oclusao (parcial 0.08, total 0.02).

5000 visitas e 12633 interações: 10586 certas, 0 erradas, 2047 abstenções e 0 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 3434.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 83,8% | 10586 de 12633 | 83,1% a 84,4% |
| Acerto quando decide | 100,0% | 10586 de 10586 | 99,96% a 100,0% |
| Carrinho completo, visitas sem revisão | 100,0% | 3259 de 3259 | 99,9% a 100,0% |
| Taxa de revisão | 16,2% | 2047 de 12633 | 15,6% a 16,9% |
| Erros silenciosos por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades a mais por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades omitidas por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Atraso p95, tempo virtual | 664 ms | 12633 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 6250 | 0 | 904 | 0 |
| arroz | 0 | 4336 | 1143 | 0 |
| nenhuma interação | 0 | 0 | — | — |

Motivos das abstenções (uma pode ter vários): atribuição incerta 1249, peso ambíguo 883, sentido divergente 264, sincronia insuficiente 264, visão inconclusiva 264, produto incompatível 242.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 5856 | 0 | 642 | 0 |
| B | 4336 | 0 | 484 | 0 |
| M | 394 | 0 | 921 | 0 |

## Cenário `ruido`

Erros simulados: ruido (desvio_padrao_g 8, instavel 0.03, ausente 0.01).

5000 visitas e 12633 interações: 10721 certas, 0 erradas, 1912 abstenções e 0 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 3170.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 84,9% | 10721 de 12633 | 84,2% a 85,5% |
| Acerto quando decide | 100,0% | 10721 de 10721 | 99,96% a 100,0% |
| Carrinho completo, visitas sem revisão | 100,0% | 3360 de 3360 | 99,9% a 100,0% |
| Taxa de revisão | 15,1% | 1912 de 12633 | 14,5% a 15,8% |
| Erros silenciosos por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades a mais por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades omitidas por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Atraso p95, tempo virtual | 664 ms | 12633 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 6290 | 0 | 864 | 0 |
| arroz | 0 | 4431 | 1048 | 0 |
| nenhuma interação | 0 | 0 | — | — |

Motivos das abstenções (uma pode ter vários): peso ambíguo 838, peso incompatível 655, peso indisponível ou instável 462, sincronia insuficiente 117.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 5901 | 0 | 597 | 0 |
| B | 4431 | 0 | 389 | 0 |
| M | 389 | 0 | 926 | 0 |

## Cenário `deriva`

Erros simulados: deriva (amplitude 0.03).

5000 visitas e 12633 interações: 5940 certas, 0 erradas, 6693 abstenções e 0 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 12917.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 47,0% | 5940 de 12633 | 46,2% a 47,9% |
| Acerto quando decide | 100,0% | 5940 de 5940 | 99,9% a 100,0% |
| Carrinho completo, visitas sem revisão | 100,0% | 1361 de 1361 | 99,7% a 100,0% |
| Taxa de revisão | 53,0% | 6693 de 12633 | 52,1% a 53,8% |
| Erros silenciosos por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades a mais por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades omitidas por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Atraso p95, tempo virtual | 664 ms | 12633 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 4739 | 0 | 2415 | 0 |
| arroz | 0 | 1201 | 4278 | 0 |
| nenhuma interação | 0 | 0 | — | — |

Motivos das abstenções (uma pode ter vários): peso incompatível 6480, peso ambíguo 213.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 4396 | 0 | 2102 | 0 |
| B | 1201 | 0 | 3619 | 0 |
| M | 343 | 0 | 972 | 0 |

## Cenário `atraso`

Erros simulados: atraso (fixo_ms 250, desvio_padrao_ms 150).

5000 visitas e 12633 interações: 10628 certas, 0 erradas, 2005 abstenções e 0 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 3370.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 84,1% | 10628 de 12633 | 83,5% a 84,8% |
| Acerto quando decide | 100,0% | 10628 de 10628 | 99,96% a 100,0% |
| Carrinho completo, visitas sem revisão | 100,0% | 3258 de 3258 | 99,9% a 100,0% |
| Taxa de revisão | 15,9% | 2005 de 12633 | 15,2% a 16,5% |
| Erros silenciosos por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades a mais por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades omitidas por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Atraso p95, tempo virtual | 1071 ms | 12633 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 6248 | 0 | 906 | 0 |
| arroz | 0 | 4380 | 1099 | 0 |
| nenhuma interação | 0 | 0 | — | — |

Motivos das abstenções (uma pode ter vários): sincronia insuficiente 1205, peso ambíguo 883.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 5853 | 0 | 645 | 0 |
| B | 4380 | 0 | 440 | 0 |
| M | 395 | 0 | 920 | 0 |

## Cenário `confusao`

Erros simulados: confusao (produto 0.05, acao 0.02, confianca_alta_no_erro 0.7, confianca_baixa_no_acerto 0.05).

5000 visitas e 12633 interações: 10402 certas, 0 erradas, 2231 abstenções e 0 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 3714.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 82,3% | 10402 de 12633 | 81,7% a 83,0% |
| Acerto quando decide | 100,0% | 10402 de 10402 | 99,96% a 100,0% |
| Carrinho completo, visitas sem revisão | 100,0% | 3103 de 3103 | 99,9% a 100,0% |
| Taxa de revisão | 17,7% | 2231 de 12633 | 17,0% a 18,3% |
| Erros silenciosos por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades a mais por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades omitidas por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Atraso p95, tempo virtual | 664 ms | 12633 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 6151 | 0 | 1003 | 0 |
| arroz | 0 | 4251 | 1228 | 0 |
| nenhuma interação | 0 | 0 | — | — |

Motivos das abstenções (uma pode ter vários): peso ambíguo 883, visão inconclusiva 863, produto incompatível 559, sentido divergente 251.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 5764 | 0 | 734 | 0 |
| B | 4251 | 0 | 569 | 0 |
| M | 387 | 0 | 928 | 0 |

## Cenário `identidade`

Erros simulados: identidade (troca_ao_cruzar 0.05).

5000 visitas e 12633 interações: 11216 certas, 534 erradas, 883 abstenções e 0 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 1533.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 93,0% | 11750 de 12633 | 92,5% a 93,4% |
| Acerto quando decide | 95,5% | 11216 de 11750 | 95,1% a 95,8% |
| Carrinho completo, visitas sem revisão | 94,8% | 3949 de 4166 | 94,1% a 95,4% |
| Taxa de revisão | 7,0% | 883 de 12633 | 6,6% a 7,4% |
| Erros silenciosos por mil visitas | 106,8 | 534 de 5000 | 93,8 a 120,4 |
| Unidades a mais por mil visitas | 82,8 | 414 de 5000 | 67,4 a 98,0 |
| Unidades omitidas por mil visitas | 82,8 | 414 de 5000 | 68,8 a 98,4 |
| Atraso p95, tempo virtual | 664 ms | 12633 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 6930 | 0 | 224 | 0 |
| arroz | 0 | 4820 | 659 | 0 |
| nenhuma interação | 0 | 0 | — | — |

Campos incorretos nas erradas (uma pode ter vários): visita 534, produto 0, acao 0, unidades 0.

Motivos das abstenções (uma pode ter vários): peso ambíguo 883.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 6202 | 296 | 0 | 0 |
| B | 4602 | 218 | 0 | 0 |
| M | 412 | 20 | 883 | 0 |

## Cenário `saida`

Erros simulados: saida (nao_lida 0.05).

5000 visitas e 12633 interações: 11750 certas, 0 erradas, 883 abstenções e 0 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 1533.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 93,0% | 11750 de 12633 | 92,5% a 93,4% |
| Acerto quando decide | 100,0% | 11750 de 11750 | 99,97% a 100,0% |
| Carrinho completo, visitas sem revisão | 100,0% | 4166 de 4166 | 99,9% a 100,0% |
| Taxa de revisão | 7,0% | 883 de 12633 | 6,6% a 7,4% |
| Erros silenciosos por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades a mais por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades omitidas por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Atraso p95, tempo virtual | 664 ms | 12633 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 6930 | 0 | 224 | 0 |
| arroz | 0 | 4820 | 659 | 0 |
| nenhuma interação | 0 | 0 | — | — |

Motivos das abstenções (uma pode ter vários): peso ambíguo 883.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 6498 | 0 | 0 | 0 |
| B | 4820 | 0 | 0 | 0 |
| M | 432 | 0 | 883 | 0 |

## Cenário `duas_pessoas`

Erros simulados: duas_pessoas 0.3; contagem (pessoa_nao_contada 0.1, escondida_na_janela 0.3).

5000 visitas e 13297 interações: 10237 certas, 109 erradas, 2581 abstenções e 370 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 4322.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 77,8% | 10346 de 13297 | 77,1% a 78,5% |
| Acerto quando decide | 99,0% | 10237 de 10346 | 98,7% a 99,1% |
| Carrinho completo, visitas sem revisão | 91,3% | 2781 de 3047 | 90,2% a 92,2% |
| Taxa de revisão | 19,4% | 2581 de 13297 | 18,8% a 20,1% |
| Erros silenciosos por mil visitas | 21,8 | 109 de 5000 | 17,6 a 26,2 |
| Unidades a mais por mil visitas | 59,2 | 296 de 5000 | 49,4 a 69,4 |
| Unidades omitidas por mil visitas | 123,4 | 617 de 5000 | 109,8 a 137,2 |
| Atraso p95, tempo virtual | 664 ms | 12927 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 6091 | 0 | 1236 | 227 |
| arroz | 1 | 4254 | 1345 | 143 |
| nenhuma interação | 0 | 0 | — | — |

Campos incorretos nas erradas (uma pode ter vários): visita 98, produto 1, acao 0, unidades 24.

Motivos das abstenções (uma pode ter vários): atribuição incerta 1767, peso ambíguo 897, peso incompatível 45, sentido divergente 24, produto incompatível 5.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 5641 | 65 | 952 | 205 |
| B | 4215 | 39 | 670 | 133 |
| M | 381 | 5 | 959 | 32 |

## Cenário `prateleira_errada`

Erros simulados: prateleira_errada 0.5.

5000 visitas e 12633 interações: 10468 certas, 0 erradas, 2165 abstenções e 0 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 3290.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 82,9% | 10468 de 12633 | 82,2% a 83,5% |
| Acerto quando decide | 100,0% | 10468 de 10468 | 99,96% a 100,0% |
| Carrinho completo, visitas sem revisão | 100,0% | 3235 de 3235 | 99,9% a 100,0% |
| Taxa de revisão | 17,1% | 2165 de 12633 | 16,5% a 17,8% |
| Erros silenciosos por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades a mais por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades omitidas por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Atraso p95, tempo virtual | 664 ms | 12633 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 6187 | 0 | 967 | 0 |
| arroz | 0 | 4281 | 1198 | 0 |
| nenhuma interação | 0 | 0 | — | — |

Motivos das abstenções (uma pode ter vários): peso ambíguo 883, produto incompatível 701, peso incompatível 581.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 5755 | 0 | 539 | 0 |
| B | 4281 | 0 | 743 | 0 |
| M | 432 | 0 | 883 | 0 |

## Cenário `prateleira_confusao`

Erros simulados: prateleira_errada 0.5; confusao (produto 0.05, acao 0.02, confianca_alta_no_erro 0.7, confianca_baixa_no_acerto 0.05).

5000 visitas e 12633 interações: 9262 certas, 19 erradas, 3352 abstenções e 0 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 5235.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 73,5% | 9281 de 12633 | 72,7% a 74,2% |
| Acerto quando decide | 99,8% | 9262 de 9281 | 99,7% a 99,9% |
| Carrinho completo, visitas sem revisão | 99,6% | 2463 de 2474 | 99,2% a 99,8% |
| Taxa de revisão | 26,5% | 3352 de 12633 | 25,8% a 27,3% |
| Erros silenciosos por mil visitas | 3,8 | 19 de 5000 | 2,2 a 5,4 |
| Unidades a mais por mil visitas | 6,2 | 31 de 5000 | 3,6 a 9,0 |
| Unidades omitidas por mil visitas | 8,2 | 41 de 5000 | 4,4 a 12,6 |
| Atraso p95, tempo virtual | 664 ms | 12633 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 5489 | 7 | 1658 | 0 |
| arroz | 12 | 3773 | 1694 | 0 |
| nenhuma interação | 0 | 0 | — | — |

Campos incorretos nas erradas (uma pode ter vários): visita 0, produto 19, acao 0, unidades 19.

Motivos das abstenções (uma pode ter vários): produto incompatível 1187, peso ambíguo 883, visão inconclusiva 863, peso incompatível 581, sentido divergente 251.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 5102 | 12 | 1180 | 0 |
| B | 3773 | 7 | 1244 | 0 |
| M | 387 | 0 | 928 | 0 |

## Cenário `combinado`

Erros simulados: duas_pessoas 0.3; prateleira_errada 0.5; oclusao (parcial 0.08, total 0.02); ruido (desvio_padrao_g 8, instavel 0.03, ausente 0.01); deriva (amplitude 0.03); atraso (fixo_ms 250, desvio_padrao_ms 150); confusao (produto 0.05, acao 0.02, confianca_alta_no_erro 0.7, confianca_baixa_no_acerto 0.05); identidade (troca_ao_cruzar 0.05); contagem (pessoa_nao_contada 0.1, escondida_na_janela 0.3); saida (nao_lida 0.05).

5000 visitas e 13302 interações: 2453 certas, 189 erradas, 10283 abstenções e 377 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 17283.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 19,9% | 2642 de 13302 | 19,2% a 20,5% |
| Acerto quando decide | 92,8% | 2453 de 2642 | 91,8% a 93,8% |
| Carrinho completo, visitas sem revisão | 84,9% | 378 de 445 | 81,3% a 88,0% |
| Taxa de revisão | 77,3% | 10283 de 13302 | 76,6% a 78,0% |
| Erros silenciosos por mil visitas | 37,8 | 189 de 5000 | 32,0 a 44,0 |
| Unidades a mais por mil visitas | 60,6 | 303 de 5000 | 50,2 a 70,2 |
| Unidades omitidas por mil visitas | 134,4 | 672 de 5000 | 119,4 a 149,4 |
| Atraso p95, tempo virtual | 1072 ms | 12925 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 1978 | 1 | 5334 | 233 |
| arroz | 4 | 659 | 4949 | 144 |
| nenhuma interação | 0 | 0 | — | — |

Campos incorretos nas erradas (uma pode ter vários): visita 181, produto 5, acao 0, unidades 11.

Motivos das abstenções (uma pode ter vários): peso incompatível 7932, atribuição incerta 2860, sincronia insuficiente 1581, visão inconclusiva 1151, sentido divergente 558, produto incompatível 509, peso indisponível ou instável 468, peso ambíguo 250.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 1698 | 132 | 4617 | 204 |
| B | 610 | 50 | 4475 | 139 |
| M | 145 | 7 | 1191 | 34 |

## Cenário `embalagem`

Erros simulados: pesos da campanha ficticia.

5000 visitas e 12633 interações: 793 certas, 0 erradas, 11840 abstenções e 0 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 19562.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 6,3% | 793 de 12633 | 5,9% a 6,7% |
| Acerto quando decide | 100,0% | 793 de 793 | 99,5% a 100,0% |
| Carrinho completo, visitas sem revisão | 100,0% | 88 de 88 | 95,8% a 100,0% |
| Taxa de revisão | 93,7% | 11840 de 12633 | 93,3% a 94,1% |
| Erros silenciosos por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades a mais por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Unidades omitidas por mil visitas | 0,0 | 0 de 5000 | 0,0 a 0,6 |
| Atraso p95, tempo virtual | 664 ms | 12633 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 793 | 0 | 6361 | 0 |
| arroz | 0 | 0 | 5479 | 0 |
| nenhuma interação | 0 | 0 | — | — |

Motivos das abstenções (uma pode ter vários): peso incompatível 11840.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 733 | 0 | 5765 | 0 |
| B | 0 | 0 | 4820 | 0 |
| M | 60 | 0 | 1255 | 0 |

## Cenário `embalagem_combinado`

Erros simulados: duas_pessoas 0.3; prateleira_errada 0.5; oclusao (parcial 0.08, total 0.02); ruido (desvio_padrao_g 8, instavel 0.03, ausente 0.01); deriva (amplitude 0.03); atraso (fixo_ms 250, desvio_padrao_ms 150); confusao (produto 0.05, acao 0.02, confianca_alta_no_erro 0.7, confianca_baixa_no_acerto 0.05); identidade (troca_ao_cruzar 0.05); contagem (pessoa_nao_contada 0.1, escondida_na_janela 0.3); saida (nao_lida 0.05); pesos da campanha ficticia.

5000 visitas e 13302 interações: 2144 certas, 167 erradas, 10614 abstenções e 377 não detectadas. Fora delas, 0 hipóteses falsas e 0 revisões sem interação. Unidades em revisão: 17525.

| Indicador | Valor | Contagem | Intervalo de 95% |
|---|---|---|---|
| Cobertura | 17,4% | 2311 de 13302 | 16,7% a 18,0% |
| Acerto quando decide | 92,8% | 2144 de 2311 | 91,6% a 93,8% |
| Carrinho completo, visitas sem revisão | 82,6% | 346 de 419 | 78,6% a 85,9% |
| Taxa de revisão | 79,8% | 10614 de 13302 | 79,1% a 80,5% |
| Erros silenciosos por mil visitas | 33,4 | 167 de 5000 | 27,4 a 39,4 |
| Unidades a mais por mil visitas | 62,4 | 312 de 5000 | 52,8 a 73,0 |
| Unidades omitidas por mil visitas | 138,0 | 690 de 5000 | 122,8 a 153,8 |
| Atraso p95, tempo virtual | 1072 ms | 12925 pareadas | — |

**Produto real × previsto, em interações**

| Real ↓ / previsto → | café | arroz | abstenção | não detectada |
|---|---|---|---|---|
| café | 1460 | 1 | 5852 | 233 |
| arroz | 6 | 844 | 4762 | 144 |
| nenhuma interação | 0 | 0 | — | — |

Campos incorretos nas erradas (uma pode ter vários): visita 156, produto 7, acao 1, unidades 12.

Motivos das abstenções (uma pode ter vários): peso incompatível 8572, atribuição incerta 2860, sincronia insuficiente 1581, visão inconclusiva 1151, sentido divergente 558, peso indisponível ou instável 468, produto incompatível 435, peso ambíguo 221.

| Zona | certas | erradas | abstenções | não detectadas |
|---|---|---|---|---|
| A | 1258 | 100 | 5089 | 204 |
| B | 785 | 60 | 4290 | 139 |
| M | 101 | 7 | 1235 | 34 |

## Aguardam bancada real
Nenhum destes ensaios foi executado:
- Calibração e peso bruto por embalagem
- Deriva por temperatura
- Sincronia entre dispositivos
- Oclusão com pessoas reais
- Acerto e calibração da confiança da câmera
- Troca de identidade
- Reorganização da gôndola
- Concordância entre dois anotadores
