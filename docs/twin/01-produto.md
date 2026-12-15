# 01 • Visão de produto
O supermercado virtual deve responder a três perguntas. O que ocorreu na prateleira? Como isso afetou a visita? Há evidência suficiente para atualizar o carrinho? A demonstração é bem-sucedida quando um operador consegue explicar uma devolução, uma compra simulada e uma divergência usando os eventos correspondentes.

| Produto | Quem usa | Decisão apoiada | Medida |
|---|---|---|---|
| Twin | Operações e engenharia | Reproduzir visita e inspecionar gôndola | Igualdade do estado final após replay |
| Analytics | Gerente e marketing | Escolher exposição para teste | Conversão por sessão e SKU, com amostra |
| Shelf | Repositor | Priorizar falta de item | Tempo abaixo do mínimo e diferença de contagem |
| Go | Cliente e atendimento | Conferir carrinho e corrigir divergências | Itens adicionais indevidos e omissões por mil visitas |

## Jornada de referência
O cliente entra, caminha até A, pega café, devolve, passa por B, pega arroz e sai. O operador pausa a reprodução e seleciona a gôndola. A interface mostra unidade, saldo, movimento e instante. No encerramento, apenas o arroz compõe o total. Preservar o registro da interação com o café. Não inferir por que ocorreu a devolução.

## Escopo por etapa
A primeira cena usa catálogo fixo, uma sessão e câmera virtual. A segunda integra o simulador com o backend. A terceira introduz várias visitas, falhas e fila humana. Somente depois vêm câmera física, balança e comparação com PDV. Compra real, emissão fiscal, autenticação corporativa e operação em mais de uma loja física exigem projetos de integração específicos.

## Perfis e segregação alvo
O cliente vê apenas sua visita. O atendimento revisa pendências da loja e registra justificativa. O repositor recebe tarefas por zona sem histórico individual. O gerente acessa agregados e autoriza mudanças comerciais. O administrador da plataforma provisiona organizações e equipamentos, sem acesso implícito ao conteúdo das visitas. O auditor consulta decisões e versões com escopo limitado. Hoje o laboratório tem apenas edge, revisor e gestor simulados.
