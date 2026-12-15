# 07 • Backlog para o Antigravity
Cada etapa termina com uma demonstração reproduzível, testes e atualização de docs/STATUS.md. Este plano rege o desenvolvimento do gêmeo digital. O roteiro de hardware em docs/roadmap.md serve como trilha posterior. A implantação comercial não é consequência automática de terminar as etapas.

| ID | Dependência | Trabalho | Condição de saída |
|---|---|---|---|
| S0 | Base 0.2 | Conferir API, planta e replay | 17 testes locais e exemplos válidos |
| S1 | S0 | Cena 3D de uma visita | Cinco eventos corretos, pausa e reinício, sem escrita, build local |
| S2 | S1 | Simulador conectado à API | Nova visita com IDs próprios, revisão humana e recuperação após retry |
| S3 | S2 | Clientes autônomos | Semente repetível, estoque compartilhado e eventos concorrentes sem saldo negativo |
| S4 | S3 | Operações e Analytics | Coortes separadas, fila por motivo, reposição, mapa com escala e fonte explícitas |
| S5 | S4 | Sensores virtuais e bancada | Comparar previsão com anotação independente, avaliar RF10 sem cobrança |
| S6 | S4 e autorização por loja | Assistente analítico | Avaliações obrigatórias aprovadas, rastreabilidade de leitura e custo |
| S7 | S5 e controles de acesso | Piloto em modo sombra | Aprovação registrada de operação, privacidade e qualidade |
| S8 | S7 | Integração PDV, fiscal e pagamentos | Homologação separada, conciliação, estorno, contingência e suporte |

## S1 • Ordem de implementação
1. DT01 — definir tipos de quadro e escrever testes para arquivo vazio, tempo regressivo e evento ausente em posições intermediárias. Carregar o JSON fornecido.
2. DT02 — implementar função pura de busca por tempo. Cobrir 4999, 5000, 8499, 8500, 17500 e 27500 ms. Não consultar a rede.
3. DT03 — criar vista de tabela e componentes do carrinho antes do renderizador. Validar centavos, quantidades e estado de encerramento.
4. DT04 — modelar ambiente e avatar, depois câmera, seleção, controles e descarte. Conferir colisões e posicionamento.
5. DT05 — medir fluidez, testar teclado, tela pequena, reinício e falha de WebGL. Documentar como iniciar web/ e rodar build.

## Prompts de retomada
**S2** — Leia o contrato de integração. Implemente modo conectado separado do replay, com execução identificada, um comando por vez e leitura dos retornos da API. Teste reenvio e revisão. Mantenha o replay somente leitura.

**S3** — Modele o relógio determinístico e clientes autônomos com compras concorrentes. Separe estoque global de carrinhos. Adicione cenário de última unidade disputada e compare duas execuções de mesma semente.

**S4** — Crie painel operacional com filtro de execução. Exiba métricas definidas no dicionário, divergências por motivo e contagem de reposições. Não misture dados de demonstração e dados conectados.

**S5** — Simule visão e peso independente da verdade de referência. Aplique os ensaios do piloto. Retorne matriz de acerto e abstenção com denominadores. Informe quais testes aguardam bancada real.
