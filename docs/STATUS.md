# Estado do kit para Antigravity
Base 0.2.0 preservada. Edição documental 1 com cenário executável, sem alteração no número de versão da API. Próximo trabalho S1 em docs/twin/07-entregas.md. O roteiro de aplicação está em PROMPT_INICIAL.txt.

Foram adicionados replay_twin.py, test_twin.py, examples/, contracts/twin/, documentação 3D e organização .agents/. A validação local inclui a suíte anterior, uma projeção de compra via API temporária e amostragem do trajeto contra a geometria de referência. Evidência atual em evidence/antigravity-tests.txt. O replay é uma visita fixa, não um motor de clientes autônomos. O ambiente Antigravity, o build web e hardware não foram executados. A demonstração web anterior é independente.

## Histórico • 14/12/2026
v0.2 local. Implementados RF01 a RF09 no escopo sintético. Ver evidence/tests.txt e evidence/demo.json. Testes executados com Python 3.12.16 no ambiente disponível. O cliente de teste emite aviso de descontinuação de httpx com Starlette. Planejar migração para httpx2 após validação. Dependências diretas fixadas, sem lock completo ou instalação limpa verificada. CI remota não executada.

Sem hardware, treinamento, painel próprio, agentes em execução, Graphify, autenticação real, cobrança ou implantação externa. RF09 corrigido após falha reproduzida em evidence/before-price.txt. Concorrência e cópia SQLite testadas na v0.2. Registrar commit, arquivos, comandos, resultados, custos e riscos na retomada.

RF11–13 testados localmente com dados fictícios. python -m unittest -v aprovou 15 testes. python demo.py mantém a saída anterior. python shadow_demo.py gera evidence/shadow.jsonl. RF10 físico pendente. A nova análise é independente do fluxo de compras.

## Entrega S1 • 15/12/2026 — cena 3D de uma visita, somente leitura
Requisito: docs/twin/07-entregas.md S1 (DT01–DT05), cena em 03-cena.md, contrato em 04-integracao.md, interface em 05-interfaces.md. Decisão registrada em docs/twin/02-arquitetura.md (ADR-011). API v0.2 e arquivos Python inalterados.

**Ambiente executado.** Windows 11, Node 24.14.1, npm 11.11.0, Python 3.13.13 (3.12 indisponível na máquina; `.venv` criado com 3.13). Chrome local para capturas via playwright-core instalado fora do projeto (scratchpad), sem download de navegadores.

**S0 conferido.** `PYTHONUTF8=1 .venv\Scripts\python.exe -m unittest -v` → 17 testes OK (evidence/s1/python-tests.txt). Sem `PYTHONUTF8=1`, `test_contrato` falha no Windows porque `Path.read_text()` sem encoding lê `contracts/openapi.json` em cp1252 e corrompe “•” (evidence/s1/python-test_contrato-sem-utf8.txt). Incompatibilidade de ambiente registrada, teste não alterado. `replay_twin.py` reproduz exatamente examples/replay.json (2990 centavos, arroz 11). `demo.py` mantém a amostra de 20 visitas, que não é lida pelo frontend.

**Arquivos novos em web/.** package.json + package-lock.json (react 19.3.1, three 0.187.0, ajv 8.20.0; vite 8.4.3, vitest 5.1.2, typescript 7.0.2, jsdom 29.1.1 — jsdom 31 exige Node ≥ 24.15). `src/replay/` tipos, leitor com validação (frame.schema.json e event.json via Ajv 2020, ordem, IDs, sequência, loja, limites da planta), busca por tempo pura, relógio de reprodução puro, formatação BRL. `src/components/` VisitCart, ShelfInspector, PlaybackBar, EventLog, AccessibleReplay, SummaryPanel. `src/scene/` SceneEngine (Three.js: piso 12 × 9 m, gôndolas com embalagens instanciadas, câmeras C1/C2, avatar articulado com passada por distância e alcance no evento, órbita limitada, vista superior ortográfica, foco, visão geral, seleção por raycast, descarte), pose pura testada. Outros arquivos alterados: .gitignore (web/node_modules, web/dist, tsbuildinfo), docs/twin/02-arquitetura.md (ADR-011).

**Comandos e resultados (em web/).**
- `npm test` → 6 arquivos, 59 testes aprovados: leitor (vazio, tempo regressivo e repetido, evento ausente intermediário, schema, contrato de evento, ID repetido, sequência, planta, loja, SKU), busca em 0/4999/5000/8499/8500/17500/27500 ms, pausa e âncora, cinco estados do carrinho, inspetor A/B/M/V01, tabela, resumo oculto até o encerramento, App sem fetch/XHR/WebSocket, reinício e teclado, pose do avatar.
- `npm run typecheck` → 0 erros. `npm run build` → aprovado; Three.js em chunk separado (587 kB, 147 kB gzip).
- Navegador (Chrome headless, SwiftShader), evidence/s1/browser-report.json e browser-report-2.json: totais por evento R$ 0,00 → 24,90 → 0,00 → 29,90 → 29,90 com “Encerrada” no último; inspetor A/B/M/V01 corretos; pausa congela o tempo (3400 = 3400 ms após 1,5 s); → antes do 1º evento leva a R$ 24,90; Espaço alterna; reinício volta a 0; 390 × 844 sem rolagem horizontal (scrollWidth 390) e ordem cena → controles → resumo/detalhe → eventos → tabela; `?webgl=0` mostra aviso e tabela com 10 quadros. Nenhuma requisição não-GET ou para /v1. Console final sem erros (o 404 inicial era o favicon, corrigido com ícone embutido). O dev server nega leitura de app.py e evidence/demo.json via /@fs (403).

**Falhas reproduzidas e corrigidas.** (1) Pool de workers do Vitest com “Timeout waiting for worker to respond” (prazo fixo de 60 s) quando a máquina está carregada: pool `threads`, `maxWorkers: 1`, `testTimeout` 30 s. (2) Capturas mostraram rótulos C1/C2 sobre os das gôndolas, embalagens escondidas pela câmera inicial e loja cortada em tela retrato: câmera inicial a sudoeste, enquadramento pelo aspecto, rótulos das câmeras ao lado e ocultos abaixo de 600 px, faixa laranja só na face do corredor.

**Limitações.** FPS medido só em SwiftShader (≈ 6 fps, não representa GPU real); fluidez em hardware gráfico não medida. Capturas desktop-evento-3/5, desktop-sel-*, desktop-vista-superior, desktop-reproduzindo e mobile-01/-evento-3 são da 1ª rodada, anterior às correções visuais; as demais refletem a versão final. Seleção por clique na cena (raycast) não foi exercitada automaticamente, só pelos botões. Troca órbita ↔ superior é instantânea. Embalagens só na face −X. Indicadores do replay referem-se a uma visita e não são combinados com a amostra de 20 visitas. Scripts de captura (evidence/s1/s1*.mjs) dependem de playwright-core fora do projeto. Sem commit (pasta não é repositório git), sem CI, sem publicação, sem hardware e sem serviços pagos.

**Executar localmente.**
```powershell
cd web
npm ci
npm test
npm run typecheck
npm run build
npm run dev      # http://127.0.0.1:5173/  (?webgl=0 força a tabela)
```
Atalhos: Espaço reproduz/pausa, ← → navegam por evento. Para os testes Python no Windows use `$env:PYTHONUTF8=1`. Continuação na seção S2 abaixo.

## Entrega S2 • 15/12/2026 — simulador conectado à API
Requisito: docs/twin/07-entregas.md S2 (“nova visita com IDs próprios, revisão humana e recuperação após retry”) e docs/twin/04-integracao.md. Decisão em ADR-012. API v0.2, contratos, exemplos e arquivos Python inalterados. Replay S1 mantido somente leitura.

**Arquivos.** Novos em web/: `src/Root.tsx` (alternância de modo, `?modo=conectado`), `src/services/retailApi.ts` (cliente REST, retry, perda simulada de retorno), `src/features/connected/` (roteiro, execução, percurso, painéis, tela), `src/components/TopBar.tsx` e `SceneBoundary.tsx` (extraídos de App.tsx), `src/motion.ts`, `vitest.integration.config.ts`. Alterados: App.tsx, main.tsx, VisitCart.tsx, StoreScene.tsx e engine.ts (rótulo do avatar), styles.css, index.html (título), package.json (script), tsconfig.json, vite.config.ts (proxy /v1 e leitura de examples/visita.json).

**Comandos e resultados.**
- Raiz: `python -m unittest` com `PYTHONUTF8=1` → 17 testes OK.
- `npm test` → 10 arquivos, 90 testes aprovados (59 de S1 e 31 novos). `npm run typecheck` → 0 erros. `npm run build` → aprovado; chaves de laboratório e rota /v1/events só no chunk ConnectedApp.
- `npm run test:integration` contra a API real em banco descartável → 7 testes aprovados: retorno perdido sem unidade duplicada no carrinho e no funil, três perdas e recuperação, três decisões de revisão com saída bloqueada (409), dois revisores concorrentes, sessão invisível para a loja sul (404).
- Chrome headless (evidence/s2/s2.mjs, browser-report.json): visita com divergência, revisão e encerramento em R$ 29,90; API desligada de fato no meio da visita → três envios idênticos, fora de sincronia, API religada e mesmo corpo aceito; retorno perdido na saída → “já gravado”; 0 POST no replay e ao criar a execução; celular 390 px sem rolagem horizontal, operado por teclado; `?webgl=0` utilizável. Os únicos erros de console são os três 502 da queda provocada.

**Falhas encontradas e corrigidas.** Contador de tentativas ignorava o reenvio manual. Leitura de baixa confiança aparecia como “Pegou arroz” antes da revisão. Avatar rotulado V01 fora do replay. Mensagem repetia o código HTTP.

**Limitações.** Recarregar a página perde a execução na tela; a sessão fica aberta no banco e fora do funil, que só conta encerradas. Trocar de modo preserva a execução. Estoque não é compartilhado entre visitas (S3). Simulador e revisor estão na mesma tela e as chaves não autenticam uma pessoa. A API não registra justificativa da revisão. O funil soma todas as visitas encerradas do banco em uso. O job `integration` do workflow executa test:integration contra a API real.

**Executar localmente.** Dois terminais, a partir da raiz:
```powershell
$env:RETAIL_DB="s2-lab.sqlite"; .\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
cd web; npm ci; npm run dev      # http://127.0.0.1:5173/?modo=conectado
```
Com a API no ar, `npm run test:integration` grava visitas no banco indicado em RETAIL_DB. Use um banco descartável. Para outra porta, defina RETAIL_API_PORT no terminal do Vite.

## Entrega S3 • 15/12/2026 — vários clientes e estoque compartilhado
Requisito: docs/twin/07-entregas.md S3 (“semente repetível, estoque compartilhado e eventos concorrentes sem saldo negativo”). Contrato aprovado em docs/twin/09-contrato-s3.md, decisão em ADR-013, requisitos RF14 a RF17. API 0.3.0: cinco rotas novas em `/v1/runs`; rotas e schemas anteriores idênticos em contracts/openapi.json.

**Arquivos.** Novos: `runs.py`, `simulator/`, `test_runs.py`, `test_simulator.py`, `web/src/features/runs/`. Alterados: `app.py` (registro das rotas e versão), `contracts/openapi.json` (gerado por export.py), `.gitignore`, e no frontend Root, TopBar, retailApi, StoreScene, engine (vários avatares) e styles.

**Comandos e resultados** (evidence/s3/).
- `python -m unittest` com `PYTHONUTF8=1` → 44 testes OK (17 anteriores e 27 novos). Antes do código, 16 de 16 de test_runs falhavam (before-runs.txt). `demo.py` mantém a saída anterior.
- `npm test` → 13 arquivos, 107 testes. Tipos e build sem erros. `npm run test:integration` → 8 testes contra a API real.
- Chrome headless com o build de produção (s3.mjs, browser-report.json): 8 clientes disputando 1 arroz; API desligada de fato com pendência aberta, motor e tela retomaram sozinhos; 40 registros e tela igual ao snapshot; segunda execução sem queda e em outra velocidade com o mesmo resumo; até 22 clientes simultâneos na cena entre os 50 simulados; celular de 390 px sem rolagem horizontal; clique direto na cena selecionou gôndolas e clientes. Os erros de console são os 502 da queda provocada. A única escrita do navegador é a decisão do revisor.

**Lacuna comprovada antes.** A v0.2 vendeu 13 pacotes de uma prateleira com 12. `/v1/events` continua sem estoque, por compatibilidade; a proteção vale em `/v1/runs`.

**Desempenho.** Cada gravação reconstrói a execução: 26 ms nas 50 primeiras e 119 ms nas 50 últimas de uma execução de 668 registros (50 clientes, 6 itens), p95 de 168 ms nesta máquina. FPS em placa de vídeo não medido.

**Limitações.** Uma pendência pausa toda a simulação (D4). Sem saldo, o revisor só pode ignorar a leitura, e a contagem segue incerta até existir conferência (S4). A cena pode parar um pouco antes do instante da pendência, enquanto o painel do revisor já mostra o caso. Clientes podem se cruzar fora dos pontos de interação. A tela não inicia execuções. Iniciar o motor com outra versão ou outros parâmetros e o mesmo `--id` responde 409. Só a loja rio tem planta.

**Executar localmente.** Com API e Vite no ar como em S2, em outro terminal na raiz:
```powershell
.\.venv\Scripts\python.exe -m simulator --semente 42 --clientes 8 --arroz 1
```
Acompanhe em http://127.0.0.1:5173/?modo=clientes. Use `--help` para as opções. Repetir o comando com o mesmo `--id` retoma uma execução interrompida.

## Entrega S4 • 15/12/2026 — operações e analytics
Requisito: docs/twin/07-entregas.md S4 (“coortes separadas, fila por motivo, reposição, mapa com escala e fonte explícitas”). Contrato aprovado em docs/twin/10-contrato-s4.md, decisão em ADR-014, requisitos RF18 a RF22. API 0.4.0: quatro operações novas em `/v1/runs/{run_id}` (queue, shelf em GET e POST, analytics). Nenhuma rota anterior mudou; `pausa` e `justificativa` são campos opcionais novos.

**Arquivos.** Novos: `analytics.py`, `test_ops.py`, `web/src/features/operations/`, `web/src/features/runs/Decisao.tsx`. Alterados: `runs.py`, `app.py` (versão e perfil), `simulator/` (versão 1.1.0, `--pausa`), `contracts/openapi.json` (gerado) e, no frontend, Root, TopBar, retailApi, styles e a aba “Vários clientes”, que agora entende várias pendências e registros de prateleira.

**Comandos e resultados** (evidence/s4/).
- `python -m unittest` com `PYTHONUTF8=1` → 68 testes OK (44 anteriores e 24 novos). Antes do código, 22 dos 24 novos falhavam (before-ops.txt). `demo.py` mantém a saída anterior.
- Compatibilidade: uma execução feita na API 0.3.0 antes das mudanças tem o mesmo resumo na 0.4.0, e um banco sem as colunas novas é lido sem alteração de resumo.
- `npm test` → 14 arquivos, 119 testes. Tipos e build sem erros. `npm run test:integration` → 9 testes contra a API real.
- Chrome headless com o build de produção (s4.mjs, browser-report.json): motor com `--pausa visita`, fila com várias pendências, retirada sem saldo bloqueada até a contagem, saldo 0 → 12 com 10 repostos e +2 de ajuste, totais de café e arroz fechados, cena igual ao snapshot, comparação de duas execuções, CSV, 390 px sem rolagem horizontal, troca de área por teclado e telas utilizáveis sem WebGL. Nenhum erro de console.

**Desempenho** (latencia.txt, 50 clientes e 6 itens, 453 gravações, nesta máquina). Gravação: 21 ms nas 50 primeiras e 72 ms nas 50 últimas, p95 de 86 ms. Mediana de leitura ao final: fila 64 ms, prateleiras 86 ms, analytics 143 ms.

**Falhas encontradas e corrigidas.** Depois de uma revisão com pausa por visita, o trajeto do cliente ficaria parado no instante da pendência e faria o relógio da cena voltar; ele agora conta como parado até a decisão. Tabela de comparação cortada em três colunas. Aviso de espera sem indicar a execução.

**Limitações.** A contagem é digitada e não é comparada à verdade do motor (S5). As chaves identificam perfis, não pessoas: qualquer repositor pode confirmar a tarefa reservada por outro. Com `--pausa visita`, a semente não garante o mesmo resumo e a execução não pode ser retomada. A diferença de contagem nos agregados é a do momento da confirmação; correções posteriores, feitas ao decidir uma revisão já contada, aparecem nos ajustes da prateleira. Agregado de poucas visitas pode revelar uma visita; definir amostra mínima antes do piloto. A tela não inicia execuções. FPS em placa de vídeo não medido.

**Executar localmente.** Com API e Vite no ar como em S2, em outro terminal na raiz:
```powershell
.\.venv\Scripts\python.exe -m simulator --clientes 12 --divergencia 0.3 --arroz 4 --pausa visita
```
Acompanhe em http://127.0.0.1:5173/?modo=operacoes. Antes de abrir um banco anterior com a API 0.4.0, faça uma cópia do arquivo.

## Entrega S5 • 16/12/2026 — sensores virtuais e bancada
Requisito: docs/twin/07-entregas.md S5 (“comparar previsão com anotação independente, avaliar RF10 sem cobrança”). Contrato aprovado em docs/twin/11-contrato-s5.md, decisão em ADR-015, requisitos RF23 a RF26. A API segue em 0.4.0, sem mudança, e `shadow.py` não foi alterado.

**Arquivos.** Novos: `simulator/bancada/`, `test_bancada.py`, `contracts/bancada/` (gerado por export.py). Alterados: `simulator/` (versão 1.2.0, `--fisico-cafe` e `--fisico-arroz`) e `export.py`.

**Comandos e resultados** (evidence/s5/).
- `python -m unittest` com `PYTHONUTF8=1` → 94 testes OK (68 anteriores e 26 novos). `demo.py` mantém a saída anterior.
- `npm test` → 119 testes. Tipos e build sem erros. `npm run test:integration` → 9 testes contra a API real.
- Compatibilidade (compatibilidade.txt): o motor da S4 e o atual geram os mesmos resumos em duas execuções sem as opções novas.
- `python -m simulator.bancada ensaios` → ensaios.md, com 5 sementes e 1000 visitas em cada uma, por cenário. As seis variações do piloto saíram como esperado.
- `conferir` em uma execução real de 12 clientes (conferencia.md): 12 de 12 carrinhos iguais, 11 desistências por prateleira vazia e a contagem digitada com 1 unidade a mais foi apontada.

**O que os ensaios mostraram, sob erros fictícios.**
- Oclusão, ruído, deriva, atraso, confusão de produto e devolução em outra prateleira, cada um sozinho, não causaram erro silencioso; viraram revisão. A deriva de até 3% levou 53,0% das interações à revisão.
- Troca de identidade foi a maior fonte de erro silencioso: 106,8 por mil visitas. A regra não tem como perceber que o rastro mudou de pessoa.
- Duas pessoas com falha de contagem: 21,8 por mil visitas.
- Com tudo ligado: 37,8 erros por mil visitas e 77,3% em revisão. O número de erros cai em relação à troca de identidade sozinha porque a regra quase não decide.
- Achado novo: 2 cafés devolvidos em B passam como 1 arroz se a câmera confundir o produto, o inverso do caso já conhecido em A.

**Limitações.** As taxas de erro são inventadas; os números comparam causas, não preveem desempenho. RF10 continua pendente até a bancada com anotação humana, e o relatório lista o que falta. Hipóteses falsas não aparecem nos cenários, porque nenhum deles cria leitura sem interação; o avaliador as conta e isso foi testado à mão. Pegar e devolver na mesma janela da balança, pela mesma pessoa, não é simulado. Os intervalos supõem visitas independentes. Execuções com `--fisico-*` não podem ser retomadas.

**Executar localmente.** Não precisa da API, exceto `conferir`:
```powershell
.\.venv\Scripts\python.exe -m simulator.bancada ensaios
.\.venv\Scripts\python.exe -m simulator --clientes 12 --itens 3 --fisico-cafe 4
.\.venv\Scripts\python.exe -m simulator.bancada conferir r-…
```
O identificador `r-…` aparece ao fim da simulação.

## Entrega S6 • 16/12/2026 — assistente analítico
Requisito: docs/twin/07-entregas.md S6 (“avaliações obrigatórias aprovadas, rastreabilidade de leitura e custo”). Contrato aprovado em docs/twin/12-contrato-s6.md, decisão em ADR-016, requisitos RF27 a RF30. API 0.5.0: `POST /v1/assistant` e `GET /v1/assistant/log`; nenhuma rota anterior mudou.

**Arquivos.** Novos: `assistant.py`, `test_assistant.py`, `examples/assistente/`, `web/src/features/operations/Assistente.tsx` e seu teste. Alterados: `runs.py` (leitura dos agregados compartilhada), `app.py`, `contracts/openapi.json` (gerado) e, no frontend, OperacoesApp, contrato, styles e o teste de integração.

**Comandos e resultados** (evidence/s6/).
- `python -m unittest` com `PYTHONUTF8=1` → 110 testes OK (94 anteriores e 16 novos). `demo.py` mantém a saída anterior.
- `npm test` → 15 arquivos, 124 testes. Tipos e build sem erros. `npm run test:integration` → 10 testes contra a API real.
- Casos obrigatórios: todos aprovados. O caso da API fora do ar é verificado na tela.
- Chrome headless com o build de produção (s6.mjs, browser-report.json): oito perguntas, número igual ao do Analytics, nenhuma requisição externa, 390 px sem rolagem horizontal, uso por teclado e até 0,1 s por pergunta nesta máquina.

**Avaliação do interpretador** (`python evidence/s6/avaliar.py avaliacao confirmacao`).

| Conjunto | Regra | Certas | Pediu esclarecimento | Recusou indevidamente | Respondeu à pergunta errada |
|---|---|---|---|---|---|
| Perguntas comuns | 1.0.0 | 51 de 51 | 0 | 0 | 0 |
| Armadilhas | 1.0.0 | 11 de 42 | 3 | 1 | **27** |
| Armadilhas | 1.1.0 | 27 de 42 | 14 | 1 | 0 |
| Perguntas comuns | 1.1.0 | 51 de 51 | 0 | 0 | 0 |
| Confirmação, inédita para a regra | 1.1.0 | 30 de 38 (63,6% a 88,9%) | 7 | 1 | 0 (até 9,2%) |

O primeiro resultado, 51 de 51, era enganoso: perguntas e regras tinham o mesmo autor. As armadilhas revelaram que palavras desconhecidas eram ignoradas; a regra 1.1.0 corrigiu isso com vocabulário fechado. A linha de confirmação é a medida mais confiável, com a ressalva de que também foi escrita pelo autor das regras.

**Limitações.** Não é conversa livre: cada pergunta é independente, e frases fora do vocabulário pedem esclarecimento, inclusive algumas legítimas, como “Quantas unidades de arroz restam?”. Nenhuma pergunta veio de gestor real. A identidade é a chave de laboratório (login real em S7). Agregado de poucas visitas ainda pode revelar uma visita. A auditoria é uma tabela local, alterável por quem tem o arquivo.

**Executar localmente.** Com API e Vite no ar como em S2, abra http://127.0.0.1:5173/?modo=operacoes&area=assistente e escolha uma execução.

## Correção da fusão • 16/12/2026
Requisito: correção prevista em D17 de S5, antes do piloto em modo sombra. Contrato aprovado em docs/twin/13-contrato-fusao.md, decisão em ADR-017, requisitos RF31 a RF34. Só a bancada virtual mudou (versão 1.1.0): a API segue em 0.5.0 e `shadow.py` não foi alterado.

**Arquivos.** Novos: `simulator/bancada/fusao.py`, `test_fusao.py`, `contracts/bancada/saida.json` (gerado). Alterados: `simulator/bancada/`, `export.py` e `test_bancada.py` (arquivos e falha novos).

**Comandos e resultados** (evidence/fusao/).
- `python -m unittest` com `PYTHONUTF8=1` → 131 testes OK (110 anteriores e 21 novos). `demo.py` executa sem erro.
- `npm test` → 124 testes. `npm run test:integration` → 10 testes contra a API real.
- Regra atual: resultados iguais aos de evidence/s5/ensaios.json nos dez cenários, no piloto e no RF10 simulado (compatibilidade.txt).
- `python -m simulator.bancada ensaios --comparar avaliacao --relatorio evidence/fusao` → avaliação única da regra 1.0.0, congelada antes (regra-congelada.sha256). Todos os critérios do contrato cumpridos.
- Troca de identidade: 123,4 → 0,6 erros silenciosos por mil visitas, com a revisão de 6,5% para 17,9%. Tudo ligado: 43,4 → 6,6, com a revisão de 75,3% para 60,2%.

**Limitações.** As taxas são inventadas, e a regra e o simulador têm o mesmo autor: o resultado vale para essas hipóteses, não para uma loja. Duas pessoas com falha de contagem seguem sem melhora demonstrada (16,2 → 14,2, com intervalos sobrepostos). Sem falha alguma, a revisão sobe de 6,5% para 10,7%. A regra depende de um leitor na saída, que não existe. A trava de avaliação única vale por pasta de relatório; é um lembrete, não uma proteção.

**Executar localmente.** Não precisa da API:
```powershell
.\.venv\Scripts\python.exe -m simulator.bancada gerar --cenario combinado --semente 7 --saida teste
.\.venv\Scripts\python.exe -m simulator.bancada prever teste --regra nova
.\.venv\Scripts\python.exe -m simulator.bancada avaliar teste
```

## Entrega S7A • 17/12/2026 — acesso e aprovações
Requisito: primeira parte de S7 em docs/twin/07-entregas.md. Contrato aprovado em docs/twin/14-contrato-s7.md, decisão em ADR-018, requisitos RF35 a RF39. API 0.6.0. **S7 continua aberta:** faltam a bancada (S7B) e a loja (S7C).

**Arquivos.** Novos: `acesso.py`, `aprovacoes.py`, `simulator/provedor_falso.py`, `test_acesso.py`, `web/src/features/access/` e `web/src/services/sessao.ts`. Alterados: `app.py`, `runs.py`, `assistant.py` (código da pessoa no histórico e fim do acompanhamento), `requirements.txt`, `contracts/openapi.json` (gerado) e, no frontend, Root, TopBar, OperacoesApp, retailApi e styles.

**Comandos e resultados** (evidence/s7/).
- `python -m unittest` com `PYTHONUTF8=1` → 158 testes OK (131 anteriores e 27 novos). `demo.py` executa sem erro.
- `npm test` → 16 arquivos, 134 testes. Tipos e build sem erros. `npm run test:integration` → 10 testes contra a API real em modo laboratorio.
- Contrato da API comparado ao da 0.5.0 (compatibilidade.txt): só rotas novas, e `X-Demo-Key` passou a opcional no esquema.
- Chrome com o build de produção (s7a.mjs, browser-report.json): login, vínculo pela tela, aprovação pelo teclado em 390 px, retirada do acesso, escrita de outra origem recusada e provedor fora do ar. Nenhuma requisição externa, e a chave pública não foi enviada.

**O que não foi testado.** Nenhum provedor real. O login foi verificado só com o provedor falso, escrito pelo mesmo autor. Cookie `Secure` em endereço local foi conferido só no Chrome.

**Limitações.** Sem equipamento, o modo piloto não recebe execuções e as telas de operação ficam vazias. Quem administra a máquina pode alterar o banco. Outros programas no mesmo computador e endereço local compartilham os cookies. Sair não encerra a conta no provedor. Os documentos a aprovar ainda não existem; seus rascunhos fazem parte do que falta em S7.

**Executar localmente.** Comandos em docs/operations.md, seção “Modo piloto”. Sem variáveis, tudo funciona como antes.

## Entrega S7B, software • 17/12/2026 — bancada com equipamento simulado
Requisito: segunda parte de S7. Contrato em docs/twin/14-contrato-s7.md, decisão em ADR-019, requisitos RF40 a RF45. **O ensaio real não foi feito.** Não houve equipamento, pessoas, compra ou provedor real.

**Arquivos.** Novos em `simulator/bancada/`: `campanha.py`, `captura.py`, `equipamentos.py`, `anotar.py`, `anotar.html` e `conciliacao.py`. Novos na raiz: `test_campanha.py` e `test_captura.py`. Rascunhos em `docs/bancada/`. Alterados: `shadow.py` (pesos opcionais), `fusao.py` (regra 1.1.0), `aprovacoes.py` (campanha e captura no hash, recusa de rascunho), a tela de aprovações e os contratos em `contracts/bancada/`.

**Comandos e resultados** (evidence/s7/).
- `python -m unittest` com `PYTHONUTF8=1` → 188 testes OK (python-tests-s7b.txt).
- `npm test` → 134 testes. Tipos e build sem erros. `npm run test:integration` → 10 testes contra a API real em modo laboratorio.
- Regra 1.1.0 congelada (regra-congelada.sha256) e avaliada uma única vez nas sementes 1201 a 1205: todos os critérios cumpridos. A regra atual deu os mesmos resultados da S5 (regra-1.1.0/compatibilidade.txt).
- Captura com equipamento simulado (captura.py, captura.txt): com câmera, balança ou leitor em falha, nenhuma decisão errada; as leituras foram para revisão. Com pulseiras trocadas, 149 erros na regra atual e 8 na nova, em 968 interações.
- Chrome: tela do anotador em 390 px, pelo teclado, com recarga e queda do servidor (s7b.mjs, browser-report-s7b.json); fluxo de aprovação da S7A repetido (s7a.mjs).

**Falhas encontradas e corrigidas.** Um teste do frontend falhava com a máquina ocupada, porque a tela sob demanda passava do prazo padrão de 1 s. É a provável causa da falha não identificada na S7A. O prazo agora é de 10 s (`web/src/test-setup.ts`). Depois de congelar a regra, `campanha.py` recebeu um acréscimo; ele foi movido para `etapas.py`, e os hashes voltaram a conferir.

**Limitações.** Equipamento, anotadores e captura têm o mesmo autor: o resultado mede o programa, não a bancada. Duas trocas de pulseira que se desfazem antes da saída continuam sem aviso; `duas_pessoas` segue sem melhora demonstrada. Os rascunhos precisam de revisão jurídica. Aprovações registradas antes desta entrega perdem efeito, porque o hash mudou.

**Para o ensaio real faltam** (em 18/12/2026 não há equipamento; desde 21/12/2026, o login escolhido é Google): escolher e cotar uma balança e uma câmera, escrever o programa que lê cada uma, registrar o aplicativo no Google e ligar o login, preencher e aprovar os três documentos e criar a campanha.

**Executar localmente.** Comandos em docs/operations.md, seção “Bancada com equipamento simulado”.

## Preparação do login Microsoft • 18/12/2026
> Decisão substituída em 21/12/2026 pelo Google. O código e o guia continuam válidos como alternativa.

Requisito: decisão de usar Microsoft Entra, registrada no contrato da S7. **O Microsoft não foi contatado.** Nada foi registrado no portal, e nenhuma conta real entrou.

**Mudanças.** `acesso.py` recusa emissor genérico do Microsoft (`common`, `organizations`, `consumers` ou nome do domínio), mostra o nome de usuário quando o token não traz e-mail e ganhou `python -m acesso conferir`, que lista o que falta sem imprimir o segredo; com `--provedor`, consulta o emissor e as chaves pela internet. Guia em docs/login-microsoft.md.

**Comandos e resultados.** `python -m unittest test_acesso` → 33 testes OK (30 anteriores e 3 novos), inclusive um token no formato do Entra, sem e-mail e sem `azp`. O formato foi reproduzido pelo provedor falso, não obtido do Microsoft.

**Falta.** O registro no portal, feito pelo administrador do Entra, e uma autorização para o primeiro login real. A forma exata dos menus e se o portal aceita `127.0.0.1` como retorno só serão confirmadas no registro.

## Troca do login para Google • 21/12/2026
Requisito: decisão de usar contas pessoais do Google no lugar do Microsoft Entra, registrada no contrato da S7. **O login do Google não foi contatado.** Só a documentação pública foi lida. Nada foi registrado, e nenhuma conta real entrou.

**Mudanças.** `acesso.py` recusa emissor do Google diferente de `https://accounts.google.com`, aceita no token as duas formas que o Google documenta para ele e grava as duas como a mesma pessoa. Um e-mail que o provedor declara não verificado deixa de aparecer, porque é por ele que o administrador reconhece quem vai receber o vínculo. Guia em docs/login-google.md.

**Comandos e resultados.** `python -m unittest test_acesso` → 36 testes OK (3 novos). `python -m unittest` → 194 testes OK. `python demo.py` OK. O frontend não mudou, e os testes dele não foram repetidos. O formato do token foi reproduzido pelo provedor falso, não obtido do Google.

**Limitação.** Qualquer conta Google consegue se identificar, mesmo fora da lista de usuários de teste do Google, porque o aplicativo pede só nome e e-mail. Sem vínculo, não vê nada. Não há como conferir se a pessoa ativou a verificação em duas etapas.

**Falta.** O registro no Google, feito por quem será responsável pelo aplicativo, e uma autorização para a primeira conexão real.

## PostgreSQL com isolamento por loja • 21/12/2026
Requisito: contrato em docs/twin/15-contrato-postgresql.md, aprovado em 21/12/2026 (D45 a D54, ADR-020, RF46 a RF51). Só dados sintéticos, nesta máquina.

**Mudanças.** `banco.py` escolhe entre SQLite, que segue padrão, e PostgreSQL 18.7. No PostgreSQL, o próprio banco filtra por loja, a conta da API só inclui e lê o histórico, e a gravação trava só a execução ou visita. As tabelas ficam em `migracoes/`. Telas, rotas e esquema exportado não mudaram. Novos: resposta 503 com o banco fora do ar e 422 para justificativa com caractere nulo.

**Comandos e resultados.**
- SQLite, `python -m unittest -v`: 219 testes, 196 aprovados e 23 pulados por exigirem PostgreSQL. Os 194 anteriores continuam aprovados.
- PostgreSQL, comando em docs/operations.md: 141 testes, 138 aprovados e 3 pulados, por tratarem de arquivos do SQLite.
- O resumo de referência da versão 0.3.0 é o mesmo nos dois bancos.
- Consulta sem filtro de loja: só linhas da própria loja, em todas as tabelas com loja. Sem loja informada: nenhuma.
- Vinte gravações disputando a última unidade: uma reserva e cursor sem falhas. Queda do banco durante gravações: 503, nenhum evento confirmado perdido e nenhum duplicado.
- Cópia e restauração conferidas pelo teste e pelos comandos do guia.
- Evidências em evidence/postgresql/. O frontend não mudou, e os testes dele não foram repetidos nesta máquina.

**Falha encontrada e corrigida.** Ao entregar uma função à conta interna, o PostgreSQL transfere também a permissão do dono; 22 testes falharam até a permissão ser concedida depois da entrega.

**Latência: não conclusiva.** A máquina estava com a CPU ocupada por outros programas. O p95 com uma execução foi de 690 e 449 ms no SQLite e de 1743 e 242 ms no PostgreSQL. A variação entre voltas do mesmo banco é maior que a diferença entre eles, e os valores não se comparam aos 86 ms de S4. Repetir com a máquina livre.

**Limitações.** É a API que informa a loja ao banco: o isolamento protege contra consulta errada, não contra quem controle a API inteira. Quem administra o banco ou a máquina ainda altera tudo. A gravação continua reconstruindo a execução inteira.

## Gravação mais rápida • 21/12/2026
Requisito: contrato em docs/twin/16-contrato-gravacao.md, aprovado em 21/12/2026 (D55 a D60, ADR-021, RF52 a RF54). Só dados sintéticos, nesta máquina.

**Mudanças.** Antes, cada gravação e cada leitura de fila, prateleiras e analytics reaplicava todo o histórico da execução. Agora `runs.py` guarda na memória o estado de até 16 execuções recentes. O banco confere esse estado em cada pedido e aplica só os registros novos. Qualquer erro descarta o estado. A gravação devolve o estado à memória só depois de o banco confirmar. `RETAIL_ATALHO=0` desliga o atalho. Rotas, telas, dados gravados, esquema exportado e a versão 0.6.0 não mudaram. Novo: `test_atalho.py`. No GitHub, os testes de execução rodam também com o atalho desligado.

**Comandos e resultados** (evidence/gravacao/).
- Antes do código (antes.txt): dos 9 ensaios novos que rodam no SQLite, os 5 de comportamento passaram com o código antigo, servindo de referência. Os 4 que conferem o próprio atalho falharam, porque ele não existia.
- SQLite, `python -m unittest`: 229 testes, 205 aprovados e 24 pulados por exigirem PostgreSQL. Com `RETAIL_ATALHO=0`: 202 aprovados e 27 pulados, sendo 3 ensaios que só valem com o atalho.
- PostgreSQL, módulos do guia mais `test_atalho`: 151 testes, 148 aprovados e 3 pulados. Com o atalho desligado: 145 aprovados e 6 pulados. A queda do banco e o atalho foram repetidos depois de o ensaio de queda ganhar a comparação: 12 aprovados.
- Ensaios: as mesmas respostas, passo a passo, com e sem o atalho, em um roteiro com recusa, reenvio, sem saldo, contagem, revisão justificada e encerramento. A regra recusada não deixa estado pela metade. O banco que desfaz a gravação não deixa o atalho adiantado. O atalho incorpora gravações de outro processo e descarta histórico diferente no mesmo cursor. Execução com o mesmo identificador em `sul` não vê nada de `rio`. A leitura em fotografia mostra o instante dela.

**Latência** (latencia.py e latencia.txt). Roteiro de S4, 453 gravações por execução, com e sem atalho alternados nos dois bancos, em duas voltas. O processador estava entre 40% e 80% ocupado por outros programas.

| Banco, volta | Média das 50 últimas, sem atalho | Com atalho | Razão últimas/primeiras, com atalho |
|---|---|---|---|
| SQLite, 1 | 80 ms | 37 ms | 0,94 |
| PostgreSQL, 1 | 58 ms | 24 ms | 0,95 |
| SQLite, 2 | 125 ms | 63 ms | 1,21 |
| PostgreSQL, 2 | 185 ms | 31 ms | 1,26 |

A meta foi atingida nos quatro casos: a razão ficou até 1,5 e a média das últimas, menor que sem atalho. Sem atalho, a razão foi de 1,55 a 8,01. A mediana das leituras ao final caiu de 59 a 121 ms para 9 a 27 ms na fila e nas prateleiras, e de 77 a 203 ms para 38 a 89 ms em analytics. As oito execuções tiveram o mesmo resumo. Os p95 e máximos variaram com a carga da máquina: no PostgreSQL com atalho, volta 1, o p95 foi de 98 ms e o máximo de 549 ms, acima dos 62 ms sem atalho, com a média menor.

**Limitações.** O estado fica na memória de um processo: reiniciar a API recomeça pela reconstrução completa, uma por execução. Duas consultas simultâneas da mesma execução não dividem o estado, e a segunda reconstrói. Analytics continua recalculando os agregados do histórico a cada consulta.

## Duas pessoas na gôndola • 22/12/2026
Requisito: contrato em docs/twin/17-contrato-duas-pessoas.md, aprovado em 21/12/2026 (D61 a D68, ADR-022, RF55 a RF58). A janela de 1,5 s, no lugar dos 3 s propostos, foi aprovada durante a implementação. Só dados sintéticos, nesta máquina.

**Mudanças.** A observação da bancada ganha `pessoas_janela`, as pulseiras vistas de 1,5 s antes a 1,5 s depois da variação de peso. A regra 1.2.0 de `simulator/bancada/fusao.py` manda à revisão, com o motivo `outra pessoa na janela`, a hipótese em que essa contagem não é 1. Sem o campo, ela age como a 1.1.0, que continua disponível. A captura calcula a contagem larga e a campanha pode mudar a janela (`janela_pessoas_ms`). A anotação e a página do anotador ganham "outra pessoa ao alcance", usada só para medir q e f. A conciliação não bloqueia quando os anotadores divergem nisso. Os equipamentos simulados ganham a falha `pulseira`. Bancada versão 1.3.0, com esquemas regenerados (só acréscimos) e rascunhos de operação e qualidade atualizados. `shadow.py`, a API v0.2 e as telas não mudaram. Novo: `test_janela.py`.

**Comandos e resultados** (evidence/s7/regra-1.2.0/).
- `python evidence/s7/regra-1.2.0/reproducao.py`: com o código novo, a regra original e a 1.1.0 dão os números da avaliação anterior em 28 de 28 comparações.
- `python -m simulator.bancada ensaios --comparar avaliacao --relatorio evidence/s7/regra-1.2.0`: rodada única, com os arquivos da regra congelados antes, sementes 1301 a 1305. Em `duas_pessoas`, os erros silenciosos por mil visitas caíram de 17,8 (14,2 a 21,6) para 5,6 (3,6 a 7,6). Em `combinado`, de 9,6 (6,8 a 12,4) para 2,8 (1,4 a 4,4), sem sobreposição dos intervalos nos dois casos. Nos demais, não aumentaram. Sem falha alguma, a revisão subiu de 10,7% para 15,3%. Os dois critérios exigidos foram cumpridos.
- Compatibilidade (compatibilidade.txt): piloto, RF10 e cenários da regra original iguais aos da avaliação 1.1.0.
- Página do anotador no navegador (anotador.mjs, browser-report.json, celular-anotador.png): não grava sem a resposta nova, sem erros no console nem pedidos externos, alvos de 44 px e sem rolagem lateral.
- `python -m unittest` no SQLite: 246 testes, 222 aprovados e 24 pulados por exigirem PostgreSQL. Módulos de PostgreSQL do GitHub, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados. Frontend: 134 testes e verificação de tipos sem erro. Integração contra a API local: 10 de 10 (regressao.txt).

**Limitações.** q (0,3) e f (0,05) são inventados: os erros que restam vêm todos da pessoa escondida na janela inteira, e a revisão cresce com f. No simulador de equipamentos, 3 s viram um passante em 45% das retiradas, então f depende da janela e do movimento da loja. Só a bancada real mede q e f, com a anotação nova. Pessoas sem pulseira continuam fora do escopo.

## Leitor de marcadores • 22/12/2026
Requisito: contrato em docs/twin/18-contrato-marcadores.md, aprovado em 22/12/2026 (D69 a D77, ADR-023, RF59 a RF63), com a instalação do OpenCV só para a bancada. Só imagens sintéticas: nenhuma câmera foi ligada.

**Mudanças.** `simulator/bancada/marcadores.py` lê a imagem e entrega os quadros no formato que a captura já recebe: embalagem com zona e lugar, pulseira com zona. Quatro âncoras na prateleira dão a vista e param a entrega se a câmera mexer. A altura vem do tamanho aparente e corrige a posição. A imagem não é gravada. `cena_sintetica.py` desenha as imagens de teste, e `marcadores_ensaio.py` mede. Comandos `marcadores ensaio` e `marcadores ficha`. Formatos novos: `vista.json` e `tabela.json`; os demais não mudaram. Dependência em `requirements-bancada.txt` (OpenCV 5.1.0.95, NumPy 2.5.5). A API, a captura e a regra não mudaram. A especificação dos equipamentos foi corrigida com os números medidos. Novo: `test_marcadores.py`.

**Comandos e resultados** (evidence/s7/marcadores/).
- `python -m simulator.bancada marcadores ensaio --pasta evidence/s7/marcadores`, três rodadas, todas guardadas. A primeira e a segunda tinham defeitos na bancada de teste, explicados no contrato; o código do leitor não mudou entre elas.
- Família escolhida pela regra de D70: **AprilTag 36h11**, sem nenhum código errado em 10.368 marcadores. O ArUco 4x4 teve um. Leitura de 99% a partir de 20 px, ou 24 px com borrão de 4 px.
- Pulseiras na altura da mão: em 1080p, todas lidas até 4 ms de exposição; em 4K, até 2 ms. Lugar e zona certos nas 672 embalagens lidas. A câmera mexida para a entrega.
- Cadeia inteira (simulador → imagem → leitor → captura): igual à entrega direta nas sete falhas do simulador.
- **Critério não cumprido:** com marcadores de 12 e 10 mm, ilegíveis, uma retirada foi para a visita errada. A pulseira de quem estava ao lado não foi lida, e a regra viu uma pessoa só. Com 20 mm ou mais, nenhum erro. A especificação passa a tratar o tamanho da pulseira como requisito.
- Velocidade: 60 quadros por segundo em 1080p e 16 em 4K, com a CPU em 51% e 83% antes da medida. Na primeira rodada, com a CPU em 100% por testes de outro projeto, 4 em 1080p.
- `python -m unittest`: 259 testes, 235 aprovados e 24 pulados por exigirem PostgreSQL. Sem o OpenCV: 225 aprovados e 34 pulados, os 10 a mais são do leitor. PostgreSQL, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados. Frontend: 134 testes, tipos sem erro. Integração: 10 de 10.
- Ficha de exemplo em `ficha-exemplo/`, com a vista fictícia.

**Limitações.** As imagens e o leitor têm o mesmo autor: o ensaio mede o programa, não uma câmera. Luz, brilho de embalagem, impressão e lente reais não estão nas imagens. O desenho usa uma cópia do marcador por objeto, e o ganho das cópias impressas não foi medido. Com borrão forte em 4K, uma pulseira foi para a zona vizinha. Ler uma câmera de verdade fica para quando ela existir.

## Câmera virtual • 22/12/2026
Requisito: contrato em docs/twin/19-contrato-camera-virtual.md, aprovado em 22/12/2026 (D78 a D85, ADR-024, RF64 a RF67). Só simulação: nenhum equipamento foi comprado nem ligado.

**Mudanças.** `simulator/bancada/camera_virtual.py` transforma cada quadro do simulador numa imagem sintética. O leitor de marcadores lê a imagem, e a captura recebe o quadro lido. `capturar` ganhou `--camera direta|virtual`, `--resolucao`, `--exposicao`, `--lado-pulseira` e `--lado-embalagem`. Com a câmera direta, padrão, os arquivos não mudam. Com a virtual, `bruto.jsonl` guarda os quadros lidos, e `captura.json` ganha a seção `camera`, com a diferença entre cena e leitura. O relatório de avaliação mostra a câmera. O ensaio do contrato 18 passou a usar o mesmo módulo. A API, a captura, a regra e as telas não mudaram. Novo: `test_camera_virtual.py`. No GitHub, a suíte roda sem o OpenCV e, depois, os testes da bancada com ele.

**Comandos e resultados** (evidence/s7/camera-virtual/).
- `python evidence/s7/camera-virtual/comparar.py`, com semente 11 e 60 visitas:
  - **Sete falhas do simulador:** observações, saídas, entradas e referências iguais às da câmera direta. Nenhum quadro diferiu da cena.
  - **Câmera direta:** arquivos iguais byte a byte aos de antes da mudança (`referencia-direta.sha256`).
  - **Tempo para 60 visitas:** 38 s em 1080p e 122 s em 4K, com a CPU em 15% e 13% antes.
  - **Câmera ruim (pulseira de 10 mm e embalagem de 12 mm):**

    | Entrega | Certas | Erradas | Revisão |
    |---|---|---|---|
    | Direta | 99 | 0 | 44 |
    | Câmera virtual ruim | 53 | 5 | 85 |

    As cinco erram só a visita. Na direta, foram para revisão por atribuição incerta, com duas pessoas na zona. A pulseira ilegível escondeu uma delas. É o mesmo mecanismo do contrato 18.
- **`python -m unittest`:**
  - Com o OpenCV: 266 testes, 242 aprovados e 24 pulados por exigirem PostgreSQL.
  - Sem o OpenCV: 228 aprovados e 38 pulados.
  - PostgreSQL, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados.
- **Frontend:** 134 testes, tipos sem erro.
- **Integração:** 10 de 10, com a API na porta 8765.

**Ocorrências na regressão.** Na primeira rodada, a máquina suspendeu no meio. A integração expirou por tempo num teste, e `test_captura.Tela.test_so_a_propria_pagina` falhou com "conexão anulada" nas duas suítes Python. A causa provável é uma corrida que já existia: a página de anotação responde 403 sem ler o corpo do pedido, e o Windows pode derrubar a conexão. Os arquivos da página e do teste não mudaram neste contrato. Sozinho e na segunda rodada, o teste passou. Só os registros da segunda rodada foram guardados. A correção fica para outro trabalho.

**Limitações.** As imagens são tão ideais quanto as do contrato 18: sem luz irregular, brilho, lente real ou mão cobrindo o marcador. A vista é fictícia. Imagens, leitor e simulador têm o mesmo autor: o ensaio mede o programa, não uma câmera.

## Regra 1.3.0: câmera perdendo pulseiras • 23/12/2026
Requisito: contrato em docs/twin/20-contrato-regra-1.3.0.md, aprovado em 23/12/2026 (D86 a D93, ADR-025, RF68 a RF71). Só simulação.

**Mudanças.** `fusao.py` ganhou a conferência `camera`. Se mais de 5% das observações dos 10 min anteriores, com a câmera ligada e ao menos 8 delas, não leram pulseira nenhuma, a hipótese vai à revisão com o motivo `câmera perdendo pulseiras`. A pessoa com pulseira ilegível não tem como ser achada; a regra percebe que a câmera não é confiável. A campanha aceita o campo opcional `freio_camera`, que não é gravado quando ausente. `prever --regra` aceita `1.1.0` e `1.2.0` para comparação. `regra.json` e o relatório mostram os gestos sem pulseira e o efeito do freio. Versão da bancada 1.4.0. `shadow.py`, a API, a captura e as telas não mudaram. Novo: `test_freio_camera.py`.

**Comandos e resultados** (evidence/s7/regra-1.3.0/).
- **Protótipo**, sementes de ajuste 21 e 22: `prototipo.py` e `prototipo.jsonl`.
- **Avaliação única**: `python evidence/s7/regra-1.3.0/avaliar.py congelar`, depois `rodar`, com sementes 1401 a 1405, 60 visitas, câmera virtual e anotação perfeita:
  - **Câmera padrão, sete falhas:** previsões iguais às da 1.2.0, sem nenhuma revisão nova.
  - **Câmera ruim:**

    | Câmera | Erradas na 1.2.0 | Erradas na 1.3.0 | Certas na 1.2.0 | Certas na 1.3.0 |
    |---|---|---|---|---|
    | 10/12 mm | 23 | 0 | 217 | 12 |
    | 15/20 mm com 4 ms | 18 | 0 | 117 | 6 |

  - **12/15 mm:** as 5 erradas continuaram, e 39 certas viraram revisão.
  - **`ensaios`, 14 cenários, sementes 1301 a 1305:** 1.3.0 igual à 1.2.0, e a 1.2.0 repete a avaliação dela.
- **`python -m unittest`:**
  - Com o OpenCV: 277 testes, 253 aprovados e 24 pulados por exigirem PostgreSQL.
  - Sem o OpenCV: 238 aprovados e 39 pulados.
  - PostgreSQL, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados.
- **Frontend:** 134 testes, tipos sem erro.
- **Integração:** 10 de 10, com a API na porta 8765.

**Limitações.** Não acha a pessoa invisível: com câmera boa e uma pulseira escondida por acaso, a 1.3.0 erra como a 1.2.0. No começo da sessão e na faixa intermediária, como 12/15 mm, os erros passam. Com câmera ruim, quase nada é atribuído. Os valores de 5%, 10 min e 8 observações são fictícios, e as imagens são ideais.

## Correção da página de anotação • 23/12/2026
Requisito: falha intermitente registrada em "Câmera virtual" e "Regra 1.3.0": `test_captura.Tela.test_so_a_propria_pagina` falhava às vezes com "conexão anulada".

**Causa, reproduzida antes da correção.** A página respondia 403, 404 ou 413 sem ler o corpo do pedido. No Windows, fechar a conexão com bytes não lidos derruba a resposta. Um roteiro com 600 recusas seguidas teve 18 falhas.

**Mudança.** `simulator/bancada/anotar.py` lê o corpo, até 64 KiB, antes de recusar. Um corpo anunciado maior que isso é recusado sem ser lido, e a conexão é encerrada com `Connection: close`. Um pedido que anuncia um corpo e não o envia é abandonado em 10 s. Respostas e regras de acesso não mudaram. Novo teste: `test_captura.Tela.test_recusa_le_o_corpo`.

**Comandos e resultados.**
- O mesmo roteiro de 600 recusas, depois da correção: nenhuma falha, em duas rodadas.
- `python -m unittest test_captura.Tela`, 40 vezes seguidas: todas aprovadas. Uma primeira versão do teste novo enviava o corpo grande demais e falhou 5 vezes em 30, pelo mesmo motivo; passou a só anunciá-lo.
- `python -m unittest`: 278 testes, 254 aprovados e 24 pulados por exigirem PostgreSQL. O PostgreSQL, o frontend e a integração não foram repetidos, porque a página de anotação não é usada por eles.

## Condições da câmera virtual • 24/12/2026
Requisito: contrato em docs/twin/21-contrato-condicoes-camera.md, aprovado em 23/12/2026 (D94 a D102, ADR-026, RF72 a RF75). Só simulação.

**Mudanças.**
- `cena_sintetica.py` e `camera_virtual.py` ganharam perfis de imagem:
  - `ideal`: igual ao de antes, byte a byte;
  - `sala` e `dificil`;
  - `dificil-<condição>`: uma condição só, para luz, sombra, mão, reflexo, impressão, ruído ou lente.
- `capturar` e `marcadores ensaio` ganharam `--condicoes`.
- Fora do `ideal`, `captura.json` e o relatório mostram o perfil e os códigos lidos que não estavam na cena.
- Leitor, captura, regras, `shadow.py`, a API e as telas não mudaram.
- Novo: `test_condicoes.py`, com 10 testes, também no workflow.
- A especificação dos equipamentos foi revista com os resultados (D101). Ela ganhou três requisitos: marcadores foscos, lente com pouca distorção ou corrigida, e pulseira que a mão não cubra.

**Comandos e resultados** (evidence/s7/condicoes-camera/).
- **Referência do `ideal`:** `referencia.py gravar` antes da mudança e `conferir` depois. Os 140 arquivos ficaram iguais.
- **Medição única:**
  - Rodada com `medir.py congelar` e depois `rodar`, mais `resumo.py`: sementes 1501 a 1505, 60 visitas, 120 tarefas.
  - O código congelado foi conferido depois da rodada: igual ao selo.
  - **Os três resultados que mudariam o plano não aconteceram:**
    - nenhum código errado;
    - nenhuma retirada errada com `sala` sem falha do simulador;
    - freio da 1.3.0 em 0 de 345 hipóteses com `sala`.
  - **Leitor:** com `sala`, leu de 82% a 84% das pulseiras e de 64% a 67% das embalagens, contra 100% no `ideal`.
  - **Bancada:** com `sala`, 345 retiradas certas, 0 erradas e 449 em revisão, em 794 ou 795, contra 524, 0 e 270 no `ideal`.
  - **Efeito de cada condição:** reflexo, lente e mão são o que pesa; luz, sombra e impressão, sozinhas, não mudaram nada.
  - **Perfil `dificil`:** 2 retiradas erradas com a 1.2.0 e 1 com a 1.3.0. O freio levou à revisão 71 das 95 hipóteses.
- **`python -m unittest`:**
  - Com o OpenCV: 288 testes, 264 aprovados e 24 pulados por exigirem PostgreSQL.
  - Sem o OpenCV: 240 aprovados e 48 pulados.
  - PostgreSQL, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados.
- **Frontend:** 134 testes, tipos sem erro.
- **Integração:** 10 de 10, com a API na porta 8765.

**Limitações.** As condições são escolhas, não medidas de uma sala, e imagens, condições, leitor e simulador têm o mesmo autor. Não há cor, foco nem compressão de vídeo. As três cópias do marcador na ficha podem compensar a mão, e esse ganho não foi medido. O computador entrou em espera durante a rodada, e o tempo registrado de quatro tarefas inclui a pausa. Com o `dificil` completo, uma retirada errada passou pela 1.3.0.

## Regra 1.4.0: freio da câmera mais sensível • 25/12/2026
Requisito: contrato em docs/twin/22-contrato-regra-1.4.0.md, aprovado em 24/12/2026 (D103 a D108, ADR-027, RF76 a RF78). Só simulação.

**Mudanças.**
- `fusao.py`: regra 1.4.0, a 1.3.0 com o limite nominal do freio em 2%. A 1.3.0, com 5%, continua como anterior de comparação, pela conferência `camera-1.3.0`.
- `campanha.py`: dois limites nominais. Um limite gravado na campanha vale nas duas regras.
- Versão da bancada: 1.5.0.
- `prever --regra` aceita `1.3.0`.
- Novo: `test_regra_1_4_0.py`. `test_freio_camera.py` passou a testar a 1.3.0 explicitamente.
- `shadow.py`, a API, a captura, os formatos e as telas não mudaram.

**Comandos e resultados** (evidence/s7/regra-1.4.0/).
- **Diagnóstico:** `diagnostico.py`, semente 1503. A retirada errada do contrato 21 foi cobrada de quem estava ao lado, com 1 gesto sem pulseira em 40 observações.
- **Protótipo:** `prototipo.py` e `prototipo.jsonl`, sementes de ajuste 21 e 22. "Outra pessoa por perto" foi descartada: com câmera boa, perdeu de 25% a 69% das certas.
- **Avaliação única:**
  - Rodada com `avaliar.py congelar` e depois `rodar`: sementes 1601 a 1605, 56 tarefas.
  - Os arquivos congelados foram conferidos depois: iguais ao selo.
  - **Câmera dentro da especificação:** `ideal`, as sete falhas e `sala` deram números idênticos nas duas regras, sem nenhuma revisão pelo freio.
  - **Câmera ruim ou mediana:** em `dificil` e 12/15 mm, 2 retiradas erradas nas duas regras, e a 1.4.0 perdeu 127 certas. **O aceite principal não foi cumprido.**
  - **Conferência da 1.3.0:** em 12/15 mm nas sementes 1401 a 1405, repetiu exatamente a avaliação dela. A 1.4.0 errou 4 vezes, contra 5.
  - **`ensaios`:** iguais nos 14 cenários.
  - **Por que os erros passaram** (`diagnostico-avaliacao.py`): três no começo da sessão, com menos de 8 observações; dois sem nenhum gesto perdido antes; um com 1 gesto em 101. O da semente 1605 erra a quantidade, não a visita.
- **`python -m unittest`:**
  - Com o OpenCV: 296 testes, 272 aprovados e 24 pulados por exigirem PostgreSQL.
  - Sem o OpenCV: 248 aprovados e 48 pulados.
  - PostgreSQL, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados.
- **Frontend:** 134 testes, tipos sem erro.
- **Integração:** 10 de 10, com a API na porta 8765.

**Decisão de 25/12/2026:** a 1.4.0 continua como regra nova, mesmo sem cumprir o aceite principal. Com câmera boa ela não custa nada e nunca errou mais que a 1.3.0; com câmera ruim, a revisão a mais só custa tempo.

**Limitações.** A pessoa escondida no instante do gesto, sem gesto perdido antes, continua passando, assim como os erros do começo da sessão. A evidência a favor da 1.4.0 é pequena: 7 erros da 1.3.0 contra 6 da 1.4.0, somadas as dez sementes. As imagens, as condições e o simulador têm o mesmo autor.

## Regra 1.5.0: freio da câmera desde o começo da sessão • 27/12/2026
Requisito: contrato em docs/twin/23-contrato-regra-1.5.0.md, aprovado em 26/12/2026 (D109 a D114, ADR-028, RF79 a RF81). Só simulação.

**Mudanças.**
- `fusao.py`: regra 1.5.0, a 1.4.0 com o mínimo nominal do freio em 1 observação, no lugar de 8. A 1.4.0 continua como anterior de comparação, pela conferência `camera-1.4.0`; a 1.3.0 segue pela `camera-1.3.0`.
- `campanha.py`: três freios nominais. Um mínimo gravado na campanha vale em todas as versões.
- Versão da bancada: 1.6.0.
- `prever --regra` aceita `1.4.0`.
- Novo: `test_regra_1_5_0.py`. `test_regra_1_4_0.py` passou a testar a 1.4.0 explicitamente.
- `shadow.py`, a API, a captura, os formatos e as telas não mudaram.

**Comandos e resultados** (evidence/s7/regra-1.5.0/).
- **Protótipo:** `prototipo.py` e `prototipo.jsonl`, sementes de ajuste 21 e 22 e a captura da semente 1503. Mínimo de 1, 4 ou 8 deu números idênticos nas 21 capturas. O "aquecimento", nenhuma atribuição antes de 8 observações, foi descartado: perdia até 7 certas por sessão, também com câmera boa.
- **Avaliação única:**
  - Rodada com `avaliar.py congelar` e depois `rodar`: sementes 1701 a 1720, 20 visitas cada, 206 tarefas, de 26/12/2026 13:09 a 14:41.
  - Os arquivos congelados foram conferidos depois: iguais ao selo.
  - **Câmera dentro da especificação:** `ideal`, as sete falhas e `sala` deram números idênticos nas duas regras, sem nenhuma revisão nova.
  - **Câmera ruim ou mediana:** em `dificil` e 12/15 mm, a 1.4.0 não errou nenhuma retirada. **Sem caso para medir**, como o contrato previa. A 1.5.0 perdeu 1 certa, na semente 1718 com `dificil`.
  - **Conferência da 1.4.0:** em 12/15 mm nas sementes 1601 a 1605, repetiu exatamente a avaliação dela. Nessas sementes já usadas, a 1.5.0 tirou o erro da 1603 e perdeu 6 certas.
  - **`ensaios`:** iguais nos 14 cenários.
- **`python -m unittest`:**
  - Com o OpenCV: 305 testes, 281 aprovados e 24 pulados por exigirem PostgreSQL.
  - Sem o OpenCV: 257 aprovados e 48 pulados.
  - PostgreSQL, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados. A primeira tentativa travou porque o computador entrou em espera e o contêiner perdeu as conexões; foi parada e repetida do zero.
- **Frontend:** 134 testes, tipos sem erro.
- **Integração:** 10 de 10, com a API na porta 8765.

**Decisão de 27/12/2026:** a 1.5.0 continua como regra nova. Com câmera dentro da especificação não custa nada; com câmera ruim custou 1 certa em 40 sessões novas.

**Limitações.** O ganho só foi visto no caso do diagnóstico, em semente já usada: nas 40 sessões novas com câmera ruim ou mediana, nenhum erro aconteceu no começo da sessão. A pessoa escondida no instante do gesto, sem gesto perdido antes, continua passando. As imagens, as condições e o simulador têm o mesmo autor.

## Troca que se desfaz • 29/12/2026
Requisito: contrato em docs/twin/24-contrato-troca-desfeita.md, aprovado em 27/12/2026 (D115 a D121, ADR-029, RF82 a RF84). Só simulação. A regra continua a 1.5.0.

**Mudanças.**
- `equipamentos.py`: o sorteio das trocas virou função própria. Novas `trocas(semente, visitas)`, que refaz as trocas de uma simulação, e `entre_trocas`, que diz se uma retirada caiu entre duas trocas do mesmo par. Só os roteiros de avaliação as usam. A saída de `simular` ficou idêntica nos 28 casos conferidos.
- Versão da bancada: 1.7.0.
- `acordado.py`: roda um comando com o Windows acordado, sistema e tela, e devolve o pedido no fim. Não muda a configuração de energia; fora do Windows não faz nada.
- `docs/bancada/bancada-operacao.md`: cenário **Troca desfeita**; o total passou de 600 para 660 retiradas.
- `docs/operations.md`: a troca desfeita e a seção "Rodadas longas".
- Novos: `test_troca_desfeita.py` e `test_acordado.py`. A versão da bancada saiu de `test_regra_1_5_0.py`.
- A regra, `shadow.py`, a API, a captura, os formatos e as telas não mudaram.

**Comandos e resultados** (evidence/s7/troca-desfeita/).
- **Diagnóstico:** `diagnostico.py`. As 9 retiradas erradas com a falha `troca` (8 em 1601 a 1605, 1 em 1711) caíram entre duas trocas do mesmo par. Nenhum sinal testado as separa das certas.
- **Conferência:** `conferir.py`, pelo `acordado.py`, nas 25 sementes já avaliadas, sem sementes novas.
  - As trocas refeitas explicam a pulseira lida nas 700 saídas.
  - As 9 erradas foram contadas como troca desfeita, nas regras 1.4.0 e 1.5.0; nenhuma de outra causa.
  - As duas regras repetiram as avaliações dos contratos 22 e 23.
  - Duas tentativas anteriores não gravaram nada: uma parou com o fim da sessão de trabalho, outra esbarrou num erro do utilitário com caminho relativo, corrigido e testado.
- **`python -m unittest`,** tudo pelo `acordado.py`:
  - Com o OpenCV: 319 testes, 295 aprovados e 24 pulados por exigirem PostgreSQL.
  - Sem o OpenCV: na primeira rodada, 1 falha em `test_assistant.test_divergencias`. O teste procura o texto `c2` na resposta, e o identificador sorteado da rodada saiu `r-4c91c2c1ef71`. É um defeito antigo do teste, fora deste contrato. A repetição deu 271 aprovados e 48 pulados; os dois registros ficam na evidência.
  - PostgreSQL, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados.
- **Frontend:** 134 testes, tipos sem erro.
- **Integração:** 10 de 10, com a API na porta 8765.
- O computador não entrou em espera em nenhuma rodada.

**Limitações.** O erro continua: o contrato mede e documenta, não tira nenhuma retirada errada. A chance de troca e de troca de volta é inventada pelo simulador; só a bancada real dirá se isso acontece numa loja. O teste `test_divergencias` ainda falha por acaso em cerca de 4% das rodadas.

## Segunda câmera virtual • 29/12/2026
Requisito: contrato em docs/twin/25-contrato-segunda-camera.md, aprovado em 29/12/2026 (D122 a D129, ADR-030, RF85 a RF87). Só simulação: nenhuma câmera foi ligada nem comprada. A regra continua a 1.5.0.

**Mudanças.**
- `cena_sintetica.py`: a câmera ganhou inclinação (com 0, a projeção é a de antes), e as condições podem ser sorteadas para a câmera 2, com a chance `cobre_nas_duas` de repetir a cobertura da câmera 1.
- `camera_virtual.py`: `ler(..., cameras=2)` desenha e lê cada quadro pelas duas câmeras e junta as leituras antes da captura. O resumo registra o que cada câmera leu, as pulseiras que só a câmera 2 achou e os desencontros. Com uma câmera, a saída ficou idêntica nos 7 casos conferidos.
- Versão da bancada: 1.8.0.
- Novo: `test_segunda_camera.py`. A versão da bancada saiu de `test_troca_desfeita.py`.
- A regra, `shadow.py`, a API, a captura, os formatos da previsão e as telas não mudaram.

**Comandos e resultados** (evidence/s7/segunda-camera/).
- **Protótipo:** `prototipo.py`, sementes de ajuste 21 e 22. Escolhida a câmera 2 a 27°; em `dificil`, os gestos sem pulseira caíram de 18 para 6. Apareceu 1 retirada errada nova, explicada em `diagnostico.py`: quem pegou estava invisível para as duas câmeras, e a câmera 2 viu outra pessoa; a observação passou de 0 para 1 pessoa e saiu da revisão.
- **Avaliação única:** `avaliar.py`, pelo `acordado.py`, arquivos congelados antes, sementes nunca usadas 1801 a 1805, 60 visitas, das 16:15 às 20:11. Resumo por `resumo.py` em `avaliacao.txt`:
  - `dificil`: sem pulseira 54 → 38; certas 39 → 93; erradas 0 → 0.
  - 12/15 mm: sem pulseira 11 → 6; certas 318 → 408; erradas 1 → 1, a mesma retirada.
  - `sala`: certas 329 → 453; erradas 0 → 0.
  - `ideal` com as sete falhas: resultados iguais com uma e duas câmeras.
  - Nenhuma revisão nova: todas as mudanças foram de revisão para certa. O caminho de 0 para 1 pessoa não apareceu.
- **`python -m unittest`,** tudo pelo `acordado.py`:
  - Com o OpenCV: 332 testes, 308 aprovados e 24 pulados por exigirem PostgreSQL.
  - Sem o OpenCV: 332 testes, 273 aprovados e 59 pulados.
  - PostgreSQL, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados.
- **Frontend:** 134 testes, tipos sem erro.
- **Integração:** 10 de 10, com a API na porta 8765.

**Limitações.** O ganho depende de valores inventados: `cobre_nas_duas` (no protótipo, 0 deixou 3 gestos sem pulseira e 1 deixou 10), as condições e a posição da câmera 2. A pessoa escondida das duas câmeras continua passando, e pode virar cobrança errada quando a câmera 2 vê outra pessoa. As imagens, as condições, o simulador e a segunda câmera têm o mesmo autor. O resultado é uma pergunta para a bancada real, quando ela existir, e não uma compra.

## Regra 1.6.0 • 30/12/2026
Requisito: contrato em docs/twin/26-contrato-regra-1.6.0.md, aprovado em 30/12/2026 (D130 a D136, ADR-031, RF86 revisto, RF88 a RF90). Só simulação: nenhuma câmera foi ligada nem comprada. Regra 1.6.0 mantida por decisão de 30/12/2026.

**Mudanças.**
- `modelos.py`: `Quadro.so_auxiliar` e `Observacao.pessoas_principal`, opcionais e fora do arquivo quando nulos. Com uma câmera, os arquivos ficaram byte a byte como antes.
- `camera_virtual.juntar`: marca as pulseiras que só a câmera 2 leu.
- `captura.py`: conta `pessoas_principal` na mesma janela de `pessoas`, sem as pulseiras marcadas.
- `fusao.py`: regra 1.6.0, a 1.5.0 mais a conferência `principal`. Hipótese sem ninguém visto pela câmera principal vai para revisão com o motivo `só a câmera auxiliar viu`, antes do histórico. A 1.5.0 passou a ser a anterior.
- Versão da bancada: 1.9.0. Schemas `observacao.json` e `bruto.json` regenerados.
- Novo: `test_regra_1_6_0.py`. As versões saíram de `test_regra_1_5_0.py`, `test_troca_desfeita.py` e `test_segunda_camera.py`.
- `shadow.py`, a API e as telas não mudaram.

**Comandos e resultados** (evidence/s7/regra-1.6.0/).
- **Caso do protótipo:** `caso.py`, semente de ajuste 21, `dificil`, duas câmeras. A errada dos 372 s foi para revisão; 1 certa virou revisão.
- **Avaliação única:** `avaliar.py`, pelo `acordado.py`, arquivos congelados antes e conferidos depois, sementes nunca usadas 1901 a 1905, 60 visitas, duas câmeras, das 13:37 às 16:04. Uma primeira rodada, iniciada às 10:10, parou com o fim da sessão sem gravar nenhum resultado e foi repetida com as mesmas sementes. Resumo por `resumo.py` em `avaliacao.txt`:
  - `ideal` com as sete falhas e `sala`: os mesmos números nas duas regras.
  - `dificil`: certas 73 → 71; erradas 0 → 0.
  - 12/15 mm: certas 538 → 534; erradas 1 → 1, a mesma retirada.
  - A 1.5.0 não errou nenhuma retirada de 0 para 1 pessoa: **sem caso para medir**.
  - `ensaios`, com uma câmera: 14 de 14 cenários iguais à 1.5.0.
- **`python -m unittest`,** tudo pelo `acordado.py`:
  - Com o OpenCV: 344 testes, 320 aprovados e 24 pulados por exigirem PostgreSQL.
  - Sem o OpenCV: 344 testes, 284 aprovados e 60 pulados.
  - PostgreSQL, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados.
- **Frontend:** 134 testes, tipos sem erro.
- **Integração:** 10 de 10, com a API na porta 8765.

**Limitações.** O erro que a regra fecha não apareceu nas sementes novas; o ganho só foi visto na semente de ajuste 21. O custo medido foi de 6 certas em 10 sessões com câmera ruim, e nenhum com câmera boa. A câmera 1 é a principal por construção. As imagens, as condições, o simulador e as duas câmeras têm o mesmo autor.

## Regra 1.7.0, não adotada • 30/12/2026
Requisito: contrato em docs/twin/27-contrato-regra-1.7.0.md, aprovado em 30/12/2026 (D137 a D143) e encerrado no mesmo dia sem adotar a regra (ADR-032). Só simulação. A regra continua a 1.6.0.

**Mudanças.** Nenhuma no código da bancada, na regra, em `shadow.py`, na API ou nas telas. A correção `embalagem` foi implementada e testada durante o contrato e depois retirada; ela ficou só dentro do roteiro do protótipo. Ficaram o contrato, ADR-032, a entrada no índice e as evidências.

**Comandos e resultados** (evidence/s7/regra-1.7.0/).
- **Diagnóstico:** `diagnostico.py`, sementes de ajuste 11, 21 e 22, câmera `ideal`, sem falha. Das 149 revisões, 26 eram `peso ambíguo` na zona M, e a câmera leu o produto certo nas 26. As outras eram duas pessoas perto (80), devolução na prateleira errada (31) ou histórico em dúvida (12).
- **Protótipo:** `prototipo.py`, a 1.6.0 contra a 1.7.0.
  - Bancada, sementes 11, 21 e 22, sete falhas: certas 1.837 → 2.014, erradas 0 → 0.
  - `ensaios`, sementes 101 a 105: erros a mais em 5 dos 14 cenários (`confusao` 0 → 22, `prateleira_confusao` 0 → 22, `combinado` 7 → 28, `embalagem_combinado` 9 → 32, `duas_pessoas` 24 → 26).
  - O aceite não foi cumprido, e o contrato parou antes de congelar. As sementes 2001 a 2005 não foram usadas.
  - O protótipo rodou de novo depois da retirada do código, com a correção dentro do roteiro: saída idêntica.
- **`python -m unittest`,** tudo pelo `acordado.py`:
  - Com o OpenCV: 344 testes, 320 aprovados e 24 pulados por exigirem PostgreSQL.
  - Sem o OpenCV: 344 testes, 284 aprovados e 60 pulados.
  - PostgreSQL, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados.
- **Frontend:** 134 testes, tipos sem erro.
- **Integração:** 10 de 10, com a API na porta 8765.

**Limitações.** A câmera que erra o produto só existe nos `ensaios`; quanto a câmera real erraria, só a bancada real vai dizer. A causa das 2 erradas a mais em `duas_pessoas` não foi investigada.

## O que cada revisão evita • 31/12/2026
Requisito: contrato em docs/twin/28-contrato-protecao-revisoes.md, aprovado em 31/12/2026 (D144 a D148), ADR-033, RF91 a RF93. Só simulação. A regra continua a 1.6.0; `shadow.py`, a API e as telas não mudaram.

**Mudanças.** `simulator/bancada/protecao.py` monta, para cada revisão, o palpite que uma regra sem ela tomaria e o julga contra a anotação: evitou erro, custou ou sem palpite. `etapas.etapa_avaliar` grava a medição em `relatorio.json`, e `relatorio.py` acrescenta a seção "O que cada revisão evita". A bancada passa a 1.10.0. Testes em `test_protecao.py`; `test_regra_1_6_0` passa a esperar a 1.10.0. Na implementação, a revisão sem peso ficou como sem palpite, porque sem peso não há unidades.

**Comandos e resultados** (evidence/s7/protecao-revisoes/).
- **Rodadas:** `rodadas.py`, regra 1.6.0, só sementes de ajuste: bancada 11, 21 e 22 com uma câmera, `ensaios` 101 a 105 com 1000 visitas. Rodou duas vezes, com os mesmos números.
  - Previsões iguais às de antes do contrato: bancada e `ensaios` contra o protótipo do contrato 27, câmera virtual `ideal` contra o diagnóstico do contrato 27.
  - `peso ambíguo` sozinho que evitou erro, ao lado das erradas a mais da 1.7.0: `confusao` 22 e 22, `prateleira_confusao` 22 e 22, `combinado` 61 e 21, `embalagem_combinado` 65 e 23, `identidade` 39 e 0, `duas_pessoas` 6 e 2. Nos outros 8 cenários, 0 e 0. Onde a medição conta mais, as conferências que rodam depois pegaram os erros de visita.
  - `atribuição incerta` sozinha evitou erro em 32 de 63 revisões na câmera virtual `ideal` e em 207 de 405 com a câmera do simulador e as sete falhas, quase sempre de visita. `rastro trocado` evitou em 67 de 102 na bancada e em 413 de 653 em `identidade`.
  - Só custaram nas sementes de ajuste: `peso ambíguo` com câmera boa, `saída não lida`, e `outra pessoa na janela` e `peso de outro produto` nos `ensaios` sem falha. `câmera perdendo pulseiras` evitou 3 erros em 286 revisões nas câmeras virtuais.
- **`python -m unittest`,** tudo pelo `acordado.py`:
  - Com o OpenCV: 355 testes, 331 aprovados e 24 pulados por exigirem PostgreSQL.
  - Sem o OpenCV: 355 testes, 295 aprovados e 60 pulados.
  - PostgreSQL, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados.
- **Frontend:** 134 testes, tipos sem erro.
- **Integração:** 10 de 10, com a API na porta 8765.

**Limitações.** O palpite é uma regra possível, não a única. Os números vêm de sementes de ajuste: servem para desenhar uma regra, não para aceitá-la, e as sementes 2001 a 2005 continuam reservadas. O erro de produto da câmera só existe nos `ensaios`, com taxa inventada. As imagens, as condições, o simulador e o palpite têm o mesmo autor.
