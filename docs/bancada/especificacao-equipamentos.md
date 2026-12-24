# Especificação da balança, da câmera e dos leitores
Data: 22/12/2026. Serve para escolher, cotar e comprar o equipamento da bancada (S7B). **Nada foi comprado nem cotado com fornecedor.** Os preços abaixo vieram de páginas públicas, sem contato com ninguém. Eles mudam, e os de fora do Brasil não incluem impostos nem frete.

Os requisitos saem do que o programa já faz: `simulator/bancada/captura.py`, `campanha.py` e o contrato da S7 ([14-contrato-s7.md](../twin/14-contrato-s7.md)). Se um valor daqui mudar, a captura ou a regra muda junto.

## Resumo
| Item | Quantidade | Comprar primeiro, para o teste |
|---|---|---|
| Balança por zona (A, B e M) | 3 | 1 |
| Peso padrão de 2 kg | 1 | 1 |
| Câmera superior | 1 | 1 |
| Leitor de entrada e de saída | 2 | 1 |
| Computador local | 1 | 1, pode ser um que já exista |
| Marcadores, pulseiras e cartões impressos | — | Para uma zona |

O contrato recomenda testar **uma balança e uma câmera** antes do resto. Se o atraso entre elas passar de 500 ms ou o erro da balança passar de 5 g, a compra das outras peças muda.

## Balança
### O que é exigido
| Requisito | Valor | De onde vem |
|---|---|---|
| Erro total | Até 5 g, somando repetição, linearidade e excentricidade | A regra tolera 15 g: 5 g da balança mais três desvios das embalagens (`campanha.py`) |
| Resolução | 1 g ou melhor | Sem isso, o erro de 5 g não pode ser medido nem garantido |
| Leituras por segundo | 10 ou mais, sem o computador precisar pedir cada uma | A captura procura 5 leituras seguidas para achar o peso parado, e considera a balança em falha depois de 500 ms sem leitura |
| Ruído com o peso parado | Menos de 10 g entre a maior e a menor de 5 leituras seguidas | Acima disso, a captura não reconhece peso parado |
| Assentamento | O peso para em menos de 3 s depois de tirar ou pôr um produto | Depois de 3 s sem parar, a leitura vai para revisão |
| Capacidade | 15 kg | Até 10 embalagens de 1 kg na zona M, mais a plataforma e folga. O estoque por zona ainda não foi definido |
| Saída | Serial RS-232, USB que aparece como porta serial, ou USB HID com protocolo documentado | O programa que lê a balança ainda não existe; o protocolo precisa estar no manual |
| Prato | Do tamanho da zona da prateleira, ou plataforma que caiba sob ela | Os produtos ficam sobre a balança |
| Aprovação do INMETRO | Não é exigida para a bancada | Não há venda. A balança só registra variações para comparar com a anotação |

### Opções encontradas
| Opção | O que se sabe | O que falta confirmar | Preço público |
|---|---|---|---|
| **Balança de bancada com 0,5 g, como a Ohaus Ranger 3000 R31P15** | 15 kg com leitura de 0,5 g; RS-232 incluído, USB vendido à parte | A versão vendida no Brasil (R31P15BR) é a aprovada pelo INMETRO, com 5 g. A de 0,5 g é outra versão: pedir ao revendedor. Confirmar envio contínuo a 10 leituras por segundo | Cerca de 609 € na Europa e 641 a 886 dólares nos EUA e no México. Sem preço em reais |
| **Balança comercial comum, como a Toledo Prix 3 Fit 15 kg** | Barata e fácil de achar, com cabo serial e conversor USB | Divisão de 2 g até 6 kg e de 5 g acima disso: **não cumpre** o erro de 5 g com folga. A saída nativa é TTL, e em ao menos um protocolo a balança só envia o peso quando o computador pede | A partir de cerca de R$ 1.100 com cabo serial e USB |
| **Célula de carga montada sob a zona, com conversor e placa USB** | A mais barata e a que melhor se encaixa sob a prateleira. Kits de 20 kg anunciam acerto de 1 g depois de calibrados. O conversor HX711 lê 10 ou 80 vezes por segundo | Ruído e deriva reais dependem da montagem e da célula. Exige montar, calibrar e escrever o programa da placa. Uma célula de ponto único industrial, como a Mettler Toledo MT1022 20 kg, tende a ser mais estável que a dos kits | Kits sem preço em reais nas páginas encontradas |

**Recomendação.** Para a primeira balança, a Ranger 3000 de 0,5 g, se o revendedor confirmar essa versão e o envio contínuo. Ela tem leitura dez vezes melhor que o exigido e manual com protocolo. Se o preço ou o prazo não servir, montar uma célula de ponto único de 20 kg com conversor, sabendo que o teste de calibração decide se ela serve. A balança comercial comum não é recomendada.

## Peso padrão
| Requisito | Valor | De onde vem |
|---|---|---|
| Massa | 2 kg | `peso_padrao_g` da campanha. Pode mudar para outro valor entre 100 g e 20 kg |
| Classe | M1 (erro de até 100 mg em 2 kg) ou melhor | Muito abaixo dos 5 g da balança. A captura recusa como peso padrão leituras fora de 10% da massa |
| Certificado | De preferência com calibração rastreável (RBC) | Ele sustenta a correção de deriva da regra 1.1.0 |

Opções: blocos de 2 kg M1 em aço inox da Mettler Toledo e da Kern. Cerca de 266 a 295 € sem imposto na Europa; sem preço em reais. O bloco da Mettler Toledo sem certificado aparece no site brasileiro. Com certificado RBC, pedir orçamento.

## Câmera superior
A câmera não reconhece pessoas nem produtos: ela só lê **marcadores impressos** nas embalagens e nas pulseiras (D41). A imagem não sai do computador. O programa que transforma a imagem em códigos lidos ainda não existe e precisa de decisão própria.

### O que é exigido
| Requisito | Valor | De onde vem |
|---|---|---|
| Conexão | USB compatível com UVC, sem programa do fabricante | Funciona com bibliotecas comuns, no Windows e no Linux |
| Sem nuvem | Sem Wi-Fi, conta, aplicativo ou gravação na própria câmera | Privacidade (LGPD) e a regra de não usar serviço externo |
| Controles manuais | Exposição, foco e balanço de branco fixos, que não voltam ao automático | Com ajuste automático, a leitura dos marcadores muda durante o ensaio |
| Quadros por segundo | 30 capturados; 10 ou mais lidos pelo programa | A captura exige 2 quadros seguidos para aceitar que uma embalagem mudou de lugar. A 10 por segundo, isso leva 200 ms |
| Campo de visão | As três zonas inteiras, na altura das mãos, de cima | Uma câmera só para as três zonas (contrato). Enquadrar mãos e prateleira, não rostos |
| Densidade | Marcador com pelo menos 24 pixels de lado na imagem; 40 ou mais dá folga | Ensaio sintético (contrato 18): AprilTag 36h11 lido em 99% a partir de 20 px nítido e de 24 px com borrão de 4 px. Era hipótese de 40 px; conferir no dia de calibração com os marcadores reais |
| Borrão | Exposição de até 2 ms, com luz forte e constante | Ensaio sintético: até 2 ms, todas as pulseiras lidas nas duas câmeras. Com 4 ms em 4K (borrão de 12 px), a de 30 mm caiu para 60% e uma de 50 mm foi para a zona vizinha |
| Atraso | Até 500 ms entre o gesto e o quadro chegar, junto com a balança | Limite do contrato para o par balança e câmera |
| Marcadores foscos | Etiquetas e embalagens sem brilho onde fica o marcador, e luz que não reflita direto na lente | Contrato 21: com reflexo do nível `dificil`, a leitura das embalagens caiu para 58% e as retiradas automáticas de 524 para 194, em 794 |
| Lente | Distorção baixa nos cantos, ou corrigida por calibração | Contrato 21: com a lente do nível `dificil`, sem correção, 30% das embalagens deixaram de ser lidas e 9.368 leituras foram para o lugar vizinho |
| Pulseira à vista | Pulseira que a mão não cubra ao pegar, como no pulso e não na palma | Contrato 21: com a mão cobrindo, a leitura das pulseiras caiu para 66% |

**Conta da densidade.** Pixels por milímetro = largura da imagem em pixels ÷ largura coberta. Supondo 1,5 m para as três zonas com margem:

| Câmera | Pixels por mm | Marcador de 30 mm (pulseira) | Marcador de 50 mm (embalagem) |
|---|---|---|---|
| 1080p (1920 px) | 1,3 | 38 px | 64 px |
| 4K (3840 px) | 2,6 | 77 px | 128 px |

Com a imagem ideal do ensaio sintético, 1080p basta: a pulseira de 30 mm, na altura da mão, fica com 45 px, e foi lida em todos os casos até 4 ms de exposição. Com 4K, o mesmo gesto dá o dobro de pixels de borrão, então a exposição precisa ficar em até 2 ms. O leitor fez 26 a 60 quadros por segundo em 1080p e 8 a 16 em 4K nesta máquina, com a CPU de 40% a 83% ocupada antes da medida; com ela em 100%, por testes de outro projeto, caiu para 4 em 1080p.

**Com imagem pior, a leitura cai, mas sem erro de código (contrato 21).** O ensaio repetido com condições fictícias de uma sala comum (luz desigual, sombra, mão, reflexo, impressão fraca, ruído e lente) leu, em 1080p sem borrão, 82% das pulseiras e 65% das embalagens, contra 100% na imagem ideal. Na bancada simulada, as retiradas automáticas caíram de 524 para 345, em 794, e o resto foi para revisão: nenhuma retirada errada e nenhum código lido que não estava na imagem. Os maiores efeitos vieram do reflexo, da lente e da mão; luz desigual, sombra e impressão fraca, sozinhas, não mudaram nada. Com todas as condições no nível `dificil`, houve 2 retiradas erradas em 794 com a regra 1.2.0 e 1 com a 1.3.0. As condições são escolhas, não medidas da sala: o dia de calibração decide quanto disso acontece.

**Pulseira ilegível é pessoa invisível.** Com marcadores de 10 mm, a câmera deixou de ver quem estava ao lado, e uma retirada foi para a visita errada, como no caso das duas pessoas (contrato 17). O tamanho da pulseira não é economia: com 20 mm ou mais, nenhum erro.

### Opções encontradas
| Opção | O que se sabe | O que falta confirmar | Preço público |
|---|---|---|---|
| **Webcam 4K, como a Logitech Brio** | 4K, USB, foco manual pelo aplicativo da marca | Não encontrei confirmação de exposição manual pela interface UVC. Tem microfones, que precisam ficar desligados. Obturador comum: imagem torta em movimento rápido | Cerca de R$ 800 a R$ 1.000 em comparador de preços; a MX Brio, mais nova, cerca de R$ 1.700 |
| **Câmera USB com obturador global, como a Arducam B0578** | 1080p a 90 quadros por segundo, UVC, obturador global: mão rápida sai sem distorção | Lente e campo de visão para 1,5 m; prazo de importação | Sem preço em reais. Outros modelos da marca com obturador global, de 72 a 700 dólares lá fora |
| Webcam 1080p comum, como a Logitech C920 | Barata. A exposição manual funciona, mas há relatos de voltar ao automático | Estabilidade dos controles por um dia inteiro | Não pesquisado |

**Recomendação.** Para o teste, uma câmera com obturador global e exposição manual garantida, como a Arducam B0578, com marcadores AprilTag 36h11 de 40 mm na pulseira e 50 mm na embalagem, os tamanhos do ensaio. A Brio 4K é a alternativa se a importação demorar. Nesse caso, conferir no primeiro dia se a exposição fica fixa.

## Leitores de entrada e saída
| Requisito | Valor | De onde vem |
|---|---|---|
| Lê | QR ou código de barras 2D no cartão e na pulseira | O leitor registra cartão e pulseira na entrada e na saída (D30) |
| Conexão | USB, de preferência em modo porta serial | No modo teclado, o código vai para a janela que estiver em foco, e uma janela trocada perde a leitura |
| Tipo | De mesa, leitura automática ao aproximar | O voluntário mostra o cartão e a pulseira sem apertar botão |

Opções: leitores 2D de mesa vendidos para PDV. Cerca de R$ 140 a R$ 200 nos mais simples, R$ 320 a R$ 560 nos intermediários (C3tech LB-D100, Zebra DS2208) e acima de R$ 950 nos profissionais. Antes de comprar, confirmar no manual se o modelo tem modo porta serial.

## Computador local
- Recebe todos os sinais com **um só relógio**: nenhuma balança ou câmera marca a própria hora.
- Portas USB 3 para a câmera, se ela for 4K ou de muitos quadros por segundo, e uma porta para cada balança e leitor.
- Processador capaz de ler os marcadores em 10 quadros por segundo na resolução escolhida. Medir no teste, antes de comprar outro computador.
- Funciona sem internet durante o ensaio. As imagens não são gravadas.

## O que o dia de calibração confere
1. Erro da balança com o peso padrão e com 30 embalagens de cada produto: até 5 g.
2. Leituras por segundo e lacunas: 10 ou mais por segundo, nenhuma lacuna acima de 500 ms.
3. Atraso entre balança e câmera, com um gesto marcado: até 500 ms.
4. Tamanho dos marcadores na imagem, na pior posição da prateleira, e quantos são lidos com a mão em movimento.
5. Se a exposição e o foco continuam fixos depois de horas ligados.
6. Quantos marcadores são lidos com a luz da sala, nas embalagens com brilho e nos cantos da imagem, comparados ao centro (contrato 21).

## O que ainda falta além da compra
- Programas que leem cada equipamento e entregam os sinais no formato da captura (`peso`, `quadro` e `leitor`).
- Ligar o leitor de marcadores (contrato 18) à câmera comprada. A família, AprilTag 36h11, e o programa já existem e foram testados com imagens sintéticas.
- Definir o estoque de cada zona, que confirma a capacidade de 15 kg.

## Fontes
- Ohaus Ranger 3000: [página brasileira](https://br.ohaus.com/pt-br/products/balances-scales/bench-scales/ranger-3000), [página nos EUA](https://us.ohaus.com/en-us/ranger3000), [Vetek](https://www.vetek.com/en/article/bench-scale-15kg-0-5g-ohaus-ranger-3000), [Discount Scales](https://discountscales.com/products/ohaus-r31p15-ranger-3000-scale-15000-g-capacity-0-5-g-readability), [Masterlab2](https://masterlab2.com/producto/masa/basculas-contadoras/ohaus-ranger-3000-r31p15-bascula-de-mesa/)
- Toledo Prix 3 Fit: [manual do usuário, rev. 16](https://saportalcorporativoprd.blob.core.windows.net/blobappportalc63534e8570/wp-content/uploads/2024/08/MU-3-Fit-10-25-Rev.16.pdf), [anúncio com cabo serial](https://produto.mercadolivre.com.br/MLB-1607851632-balanca-prix-3-fit-com-cabo-conversor-toledo-serial-inmetro-_JM), [Magazine Luiza](https://www.magazineluiza.com.br/balanca-de-bancada-toledo-prix-3-fit-15kg-toledo-prix/p/gj1cakj2dk/cp/bala/)
- Células de carga: [kit HX711 20 kg](https://www.banggood.com/hu/HX711-Module-+-20kg-Aluminum-Alloy-Scale-Weighing-Sensor-Load-Cell-Kit-reviews-p1112121.html), [Mettler Toledo MT1022](https://www.mt.com/br/pt/home/products/Industrial_Weighing_Solutions/load-cell-and-weigh-module/single-point-load-cell/load-cell-mt1022-20kg-1m-71201830.html), [conversor HX711, Seeed](https://wiki.seeedstudio.com/pt-br/grove_adc_for_load_cell_hx711/)
- Peso padrão: [Mettler Toledo 2 kg M1](https://www.mt.com/br/pt/home/products/Industrial_Weighing_Solutions/weights/grip-handle-test-weights/weight-block-2kg-m1-st-steel-30013626.html), [Kern 2 kg M1, RS](https://es.rs-online.com/web/p/pesas-patron/0920484)
- Câmeras: [Logitech Brio](https://www.logitech.com/pt-br/products/webcams/brio-4k-hdr-webcam.960-001105.html), [MX Brio no Brasil](https://www.hardware.com.br/noticias/logitech-lanca-no-brasil-a-webcam-ultra-hd-4k-mx-brio/amp/), [Arducam B0578](https://my.avnet.com/ebv/products/new-products/npi/2026/arducam-b0578-uvc-gs-camera-for-robotics/), [controles manuais da C920](https://kurokesu.com/main/2016/01/16/manual-usb-camera-settings-in-linux)
- Leitores: [C3tech LB-D100](https://www.kabum.com.br/produto/422010/leitor-de-codigo-de-barras-de-mesa-c3tech-lb-d100wh-usb-1d-2d-300-scans-seg-sensor-cmos), [busca no Magazine Luiza](https://m.magazineluiza.com.br/busca/leitor+de+codigo+de+barra+e+qr+code/)
