# 03 • Especificação do supermercado 3D
## Geometria
Usar examples/loja.json. Um metro corresponde a uma unidade Three.js. Eixo Y vertical, piso em y=0. A origem é o canto superior esquerdo da planta. X cresce para a direita e Z em direção à entrada quando visto de cima. A loja tem 12 × 9 m. Piso centralizado em (6,0,4.5). Gôndolas de 1 × 4 m, com altura visual sugerida de 1,6 m e quatro níveis. Reservar vãos de entrada e saída de 1,5 m nas posições indicadas. Os marcadores de entrada e saída estão um metro para dentro da loja. Mostrar as câmeras C1 e C2 como dispositivos simulados.
 
| Zona | Centro X,Z | Conteúdo | Inicial | Mínimo |
|---|---|---|---:|---:|
| A | 3,4 | Café | 20 | 5 |
| B | 6,4 | Arroz | 12 | 3 |
| M | 9,4 | Prateleira mista de teste | Indefinido | Indefinido |

M mantém saldo desconhecido. Mostrar “sem contagem” em vez de zero. Preencher prateleiras com embalagens instanciadas, uma por unidade disponível nas zonas A e B. Alterar só a instância afetada. Etiquetas de texto em português com contraste suficiente e posicionamento que não esconda o cliente.

## Direção visual
Visão inicial em perspectiva elevada com a câmera voltada para o centro. Controle orbital com limite de inclinação para não atravessar o piso. Oferecer vista superior ortográfica, foco na seleção e botão de voltar à visão geral. Aplicar luz hemisférica, luz direcional e sombras simples. Corredores claros, prateleiras grafite e sinalização laranja. Manter os códigos de zona legíveis mesmo com mapa de calor. Não exigir texturas ou modelos externos.

## Motor de reprodução
Carregar o replay uma vez. Para cada instante t, buscar o maior índice i com t_ms ≤ t. Exibir estado e estoque de i. Interpolar apenas a posição entre i e i+1 pela fração do intervalo. No último quadro, manter posição e parar. Para pausar, congelar o tempo acumulado. Ao retomar, redefinir a âncora do relógio monotônico. Oferecer 0,5×, 1×, 2× e 4×. Em aba oculta, pausar e sinalizar ao operador. Ao arrastar a linha do tempo para trás, recompor diretamente do arquivo.

| Tempo | Ação | Café em A | Arroz em B | Centavos |
|---|---|---:|---:|---:|
| 0 | Abrir visita | 20 | 12 | 0 |
| 5 s | Pegar café | 19 | 12 | 2490 |
| 8,5 s | Devolver café | 20 | 12 | 0 |
| 17,5 s | Pegar arroz | 20 | 11 | 2990 |
| 27,5 s | Sair | 20 | 11 | 2990 |

Representar o visitante com avatar articulado, tronco, cabeça, braços e pernas proporcionais. Alternar braços e pernas conforme distância percorrida e apoiar os pés no piso. Ao alcançar a prateleira, orientar tronco e braço para o produto e transferir uma unidade entre prateleira e cesta no instante do evento. Durante a espera em A, não mover os pés. Identificar a visita por V01. Com redução de movimento, desligar transições de câmera e permitir avanço por evento.

## Simulação autônoma posterior
Configurar semente, número de clientes, distribuição de chegada, lista de compras e probabilidade de devolução. Separar verdade de referência do que a câmera virtual observa. Fixar passo de 50 ms e ordenar empates por instante e ID. Buscar caminhos em grade de 0,25 m com obstáculos dilatados pelo raio de 0,30 m. Reservar posições de interação e replanejar quando ocupadas. Simular oclusão, atraso e desvio de balança no canal de observação. Não propagar o ID verdadeiro como previsão de identidade.

Para várias sessões, calcular estoque por razão de movimentos confirmados, incluindo reposições. A fórmula do script atual usa um único carrinho e não serve para várias compras encerradas. Impedir venda de unidade indisponível em transação. Se uma interação ficar sem autoria, enviar para revisão e marcar a contagem como incerta.
