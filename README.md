# Bronk’s IA • RetailSense
**Kit de desenvolvimento para Antigravity | Edição 1 | Base Python 0.2.0**

Comece por [START.md](START.md). O [índice técnico](docs/INDEX.md) reúne o projeto. [PROMPT_INICIAL.txt](PROMPT_INICIAL.txt) contém a primeira tarefa pronta para colar.

## O que já existe
FastAPI, carrinho por sessão, eventos SQLite, revisão com papéis simulados, funil, análise de peso em modo sombra, permanência por zona, contratos exportados e simuladores locais. A edição inclui uma planta e uma visita reproduzível de 27,5 segundos com respostas reais da API local sobre dados fictícios. O arquivo examples/replay.json pode ser usado diretamente pelo frontend, mesmo antes de instalar Python.

## O que será construído
O primeiro incremento é o supermercado 3D em React, TypeScript e Three.js. A especificação cobre a reprodução, a simulação autônoma, o painel gerencial, revisão, reposição e integrações futuras. A demonstração anterior em [RetailSense web](https://retailsense-bronks.brunobronks.chatgpt.site) é uma referência visual privada e independente. O código do site hospedado não integra este pacote.

## Rotas de leitura
| Objetivo | Documento |
|---|---|
| Entender o produto e os limites de cada módulo | [Produto](docs/twin/01-produto.md) |
| Projetar serviços, armazenamento e eventos | [Arquitetura](docs/twin/02-arquitetura.md) e [Integração](docs/twin/04-integracao.md) |
| Construir e demonstrar a loja | [Cena 3D](docs/twin/03-cena.md) e [Telas](docs/twin/05-interfaces.md) |
| Preparar dados, agentes e piloto | [Inteligência](docs/twin/06-inteligencia.md) e [Bancada](docs/piloto.md) |
| Planejar e aceitar entregas | [Plano](docs/twin/07-entregas.md) e [Validação](docs/twin/08-validacao.md) |
| Consultar a base anterior | [Laboratório](LABORATORIO.md) |

O sistema é experimental. Não usar credenciais reais, rostos, cartões ou dados de clientes neste ambiente. A pasta evidence inclui falhas históricas identificadas pelo prefixo before e resultados atuais em antigravity-tests.txt.
