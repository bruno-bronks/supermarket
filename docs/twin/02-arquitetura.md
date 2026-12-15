# 02 • Arquitetura de referência
## Contexto e contêineres propostos
O operador utiliza o painel. A loja envia observações do simulador ou de dispositivos. Sistemas de catálogo e PDV permanecem externos. O domínio de carrinho decide transições. A análise recebe projeções com autorização.

```mermaid
flowchart TD
  Sim[Simulador] --> In[Adaptador de observações]
  Edge[Dispositivos da loja] --> In
  In --> Fusion[Fusão em modo sombra]
  In --> Core[API de eventos confirmados]
  Rev[Revisor] --> Core
  Core --> DB[(Eventos e catálogo)]
  DB --> Read[Projeções por loja]
  Read --> UI[Painel e cena 3D]
  Fusion --> Compare[Comparação com referência]
  Read --> Compare
  Read --> IA[Análise assistida]
```

## Organização prevista
| Local | Responsabilidade |
|---|---|
| app.py, domain.py, insights.py, shadow.py | Núcleo atual. Manter importações e contratos durante S1 |
| web/src/scene | Geometria, câmera, instâncias, animação, descarte de recursos |
| web/src/replay | Tipos, validação, relógio, interpolação, projeção pura |
| web/src/features | Painel, seleção de zona, revisão, carrinho, relatórios |
| web/src/services | Adaptadores para arquivos estáticos, REST e fluxo de leitura |
| simulator/ | Futuro motor de agentes virtuais, semente, agenda e falhas |
| adapters/edge | Futuro receptor de amostras físicas e sincronização de relógios |
| contracts/ e examples/ | Acordos, planta, roteiro e resultado esperado |

## Decisões
**ADR-007 • Relógios separados.** Usar tempo virtual inteiro em milissegundos para o roteiro. O tempo de renderização varia com a máquina. O servidor registra horário de ingestão de forma independente.
 
**ADR-008 • Estado autoritativo.** Em reprodução, ler o último quadro confirmado. Em modo integrado, usar o resultado de uma transação da API. A camada visual não altera saldos. Ao voltar no tempo, reconstruir a leitura sem reenviar comandos.

**ADR-009 • Cenário de referência local.** Começar com a geometria em JSON e primitivas 3D para rodar sem CDN. Introduzir GLB com licença e atribuição registradas somente após verificar o orçamento de renderização.

**ADR-010 • Escala.** Manter FastAPI modular e SQLite na bancada. Antes de operação simultânea real, migrar para PostgreSQL com isolamento por organização e loja e fila transacional. Indexar por loja, sessão e sequência. Medir contenção e latência antes de separar serviços. MQTT fica restrito ao transporte futuro do edge. Redis não é fonte de verdade.

**ADR-011 • Entrega S1 em web/ (14/12/2026).** Os JSON de examples/ e os contratos são importados no build pelo Vite (fonte única, sem cópia). O servidor de desenvolvimento libera em `server.fs.allow` apenas web/ e esses quatro arquivos. O leitor valida quadros com contracts/twin/frame.schema.json e eventos com contracts/event.json via Ajv 2020, além de ordem, IDs, sequência, loja e limites da planta; em erro mostra arquivo, índice e motivo e não reproduz. O replay não faz fetch, POST nem proxy para /v1; o proxy entra em S2. Three.js fica num chunk carregado sob demanda para que a tabela acessível funcione mesmo sem WebGL. Desvio da organização prevista: componentes de painel em web/src/components (não web/src/features) e sem web/src/services enquanto não houver leitura remota.

## Migração e recuperação propostas
Manter histórico original somente para leitura durante migração. Validar unicidade das chaves, preço congelado, contagem por loja, totais por sessão e hashes das projeções em cópia. Isolar sessões legadas sem catálogo para conferência. Ensaiar reversão para o banco anterior antes de abrir escrita. Depois de iniciar novas gravações, reconciliar o delta antes de qualquer reversão. Não ativar dois escritores sem protocolo explícito.
