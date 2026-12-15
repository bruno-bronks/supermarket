# Arquitetura e decisões
## C4 • Contexto
O simulador representa o dispositivo da loja. O revisor resolve evidências discordantes. O gestor consulta indicadores agregados. O comprador é representado por uma sessão sintética. A fronteira financeira permanece fora do sistema.

## C4 • Contêineres e componentes locais
```mermaid
flowchart TD
 E[Simulador] --> A[FastAPI]
 R[Revisor] --> A
 G[Gestor] --> A
 A --> D[Domínio do carrinho]
 A --> B[(SQLite por instalação)]
 A --> I[Análise por loja]
 I --> D
```
app.py valida perfil e filtra por loja. Na escrita, BEGIN IMMEDIATE serializa a consulta de duplicidade, reconstrução e inclusão. domain.py aplica transições sem rede. insights.py recebe apenas históricos da loja selecionada. O agregado relê todos os eventos. Essa escolha simplifica a auditoria e aumenta a latência com histórico longo.

## ADRs
1. Monólito modular Python e SQLite para uma instalação local. Medir contenção de escrita e p95. Migrar para PostgreSQL com políticas por loja antes de acesso compartilhado real.
2. Preservar eventos e derivar o estado. Preços congelados por sessão. Antes do piloto, versionar também as regras. Criar snapshots se o replay exceder o orçamento medido.
3. Resolver desacordo por revisão humana. Se a ordem falhar, rejeitar sem gravar. Dispositivo futuro deverá manter fila durável e reenviar em sequência.
4. Manter visão computacional no edge e transmitir eventos mínimos no piloto. Avaliar correlação temporal de mão, zona, SKU e variação de peso. Se duas pessoas alcançarem o mesmo item, abster-se até revisão.
5. Começar sem LLM. Interface React/TypeScript, MQTT, outbox, OpenTelemetry e Docker Compose entram após o contrato físico. Kubernetes depende de demanda medida.
