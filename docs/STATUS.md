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
Atalhos: Espaço reproduz/pausa, ← → navegam por evento. Para os testes Python no Windows use `$env:PYTHONUTF8=1`. S2 (modo conectado, proxy /v1) ainda não iniciado.
