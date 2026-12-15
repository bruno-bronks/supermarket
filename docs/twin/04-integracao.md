# 04 • Contratos e integração
## Entrega S1, somente leitura
O arquivo examples/replay.json é uma resposta de referência. Loja contém dimensões e produtos. Frames contêm o tempo em ms, par XZ, evento opcional, estado e estoque. Indicadores representam o resultado final e devem ficar ocultos até o encerramento ou ser rotulados como resultado esperado. Validar cada quadro com contracts/twin/frame.schema.json e cada evento presente com contracts/event.json. Checar ordem, IDs únicos, limites da planta e continuidade por sessão. Em erro, mostrar o nome do arquivo, índice e motivo e interromper a reprodução.

Use importação local no build ou cópia automática no pré-build limitada aos JSON de exemplo. Nunca sirva a pasta inteira do projeto. Mantenha apenas uma fonte de verdade. Alterações na regra de preço exigem revisão explícita do resultado esperado. O teste compara a projeção contra o arquivo armazenado.

## Entrega S2, API existente
| Método e rota | X-Demo-Key em laboratório | Uso |
|---|---|---|
| POST /v1/events | rio-edge | abrir, observar uma unidade ou sair |
| POST /v1/events | rio-revisor | resolver uma pendência |
| GET /v1/sessions/V01 | rio-revisor | consultar estado |
| GET /v1/insights | rio-gestor | agregar sessões encerradas |
| POST /v1/shadow/fusion | rio-edge | obter hipótese ou revisão sem escrita |
| POST /v1/shadow/zones | rio-gestor | resumir um lote de permanência |

Consultar contracts/openapi.json e docs/api.md. Para desenvolvimento, configurar proxy Vite de /v1 para http://127.0.0.1:8000. Manter os dois processos em loopback. As chaves são demonstrativas. Não embutir credenciais de produção no bundle.

```mermaid
sequenceDiagram
  participant S as Simulador
  participant A as API
  participant R as Revisor
  participant P as Painel
  S->>A: Abrir sessão
  S->>A: Observar unidade com conflito
  A-->>S: Estado pendente
  R->>A: Consultar evidências
  R->>A: Revisar com próxima sequência
  A-->>R: Saldo atualizado
  S->>A: Encerrar sessão após revisão
  P->>A: Consultar indicadores
  A-->>P: Funil da loja
```

O simulador envia apenas o conteúdo de evento. Os campos t_ms, zona e xz pertencem ao quadro. Ao iniciar uma nova execução com escrita, gerar prefixo exclusivo e curto para sessão e IDs respeitando o padrão do contrato. Repetir o mesmo evento com ID idêntico apenas em retry. O retorno duplicado contém estado atual, possivelmente posterior à ação. Nunca somar a unidade novamente.

| Condição | Comportamento do cliente |
|---|---|
| 403 ou 404 | Encerrar ação e preservar isolamento. Não testar outro perfil automaticamente |
| 409 | Suspender sequência, reconciliar ID e pendência, solicitar revisão se necessário |
| 422 | Apontar campo inválido, sem nova tentativa automática |
| Falha transitória | Repetir corpo imutável até três tentativas com espera progressiva. Depois sinalizar fora de sincronia |

## Evolução contratual proposta
Antes de S3 especificar criação de execução com run_id, seed, loja resolvida no servidor, versão de planta, versão do motor e modo. Adicionar leitura de snapshot e stream SSE com cursor monotônico por execução, autorização, retomada por Last-Event-ID e deduplicação. Se houver lacuna, ressincronizar snapshot. Não atribuir às rotas atuais suporte a stream, quantidade múltipla ou acesso por run_id.

Um evento físico futuro deverá carregar dispositivo, instante capturado, incerteza do relógio, campanha de calibração, versão de modelo, evidências e ID de correlação. Publicar schema versionado e AsyncAPI antes do broker. Nunca converter automaticamente uma hipótese do modo sombra em várias cobranças unitárias.
