# 09 • Contrato de S3
**Situação: aprovado e implementado em 15/12/2026** na API 0.3.0 (ADR-013). Código em runs.py e simulator/; formato exato em contracts/openapi.json.

Requisito: S3 em 07-entregas.md, “Evolução contratual proposta” em 04-integracao.md, “Simulação autônoma posterior” em 03-cena.md e ensaio de concorrência em 08-validacao.md.

## Problema
A API v0.2 conhece carrinhos, não prateleiras. Em banco temporário, duas visitas encerraram com 7 e 6 pacotes de arroz, 13 no total, sendo 12 o estoque da planta. As duas respostas foram 200. O saldo mostrado em S2 é uma projeção do navegador para uma única visita.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D1 | Rotas novas em `/v1/runs`, com tabelas próprias. Rotas, modelo `Event` e dados da v0.2 ficam iguais | S2 continua funcionando. `/v1/insights` não mistura visitas simuladas em lote com as demais |
| D2 | O motor é um processo Python em `simulator/`, cliente da API como qualquer dispositivo. O navegador só assiste e revisa | Roda e é testado sem navegador. Serve de base para os sensores virtuais de S5 |
| D3 | O motor envia um comando por vez, em ordem de instante virtual e ID | Envio paralelo tornaria a disputa dependente da rede, e a mesma semente daria resultados diferentes |
| D4 | Pendência aberta pausa o relógio virtual de toda a execução | O resultado depende só de semente, parâmetros e decisões humanas, não da demora do revisor |
| D5 | Retirada com saldo zero não é recusada. É gravada e vai para revisão com motivo `sem_saldo` | Alguém pegou algo que o sistema julgava não existir. A evidência precisa ser preservada (08-validacao.md) |
| D6 | O trajeto viaja ao lado do evento, em `quadro`, e nunca influencia o domínio | A cena precisa de posições, mas `t_ms` e `xz` não pertencem ao evento |

A pausa global de D4 serve à simulação. Uma loja real não para, e a fila de revisão com várias pendências fica em S4.

## Rotas
| Método e rota | Perfil | Uso |
|---|---|---|
| POST /v1/runs | edge | Criar execução |
| GET /v1/runs | edge, revisor | Listar execuções da loja |
| GET /v1/runs/{run_id} | edge, revisor | Snapshot no cursor atual |
| POST /v1/runs/{run_id}/events | edge; revisor só para `revisar` | Gravar evento |
| GET /v1/runs/{run_id}/stream | edge, revisor | SSE a partir de um cursor |
| POST /v1/runs/{run_id}/finish | edge | Encerrar a execução |

A loja vem sempre do perfil. Execução de outra loja responde 404. O gestor fica sem acesso até os agregados de S4, pois o snapshot contém visitas individuais.

### Criar execução
```json
{
  "id": "exec-2026-a",
  "semente": 42,
  "modo": "simulado",
  "motor_versao": "1.0.0",
  "parametros": {
    "clientes": 8,
    "intervalo_chegada_ms": 4000,
    "itens_por_cliente": 2,
    "prob_devolucao": 0.2,
    "prob_divergencia": 0.0,
    "estoque_inicial": {"arroz": 1}
  }
}
```
`id` é a chave de idempotência do cliente. Reenvio igual devolve a mesma execução com `duplicado: true`; corpo diferente responde 409. `clientes` vai de 1 a 50. `estoque_inicial` é opcional e só pode reduzir o saldo da planta.

O servidor responde com `run_id`, `loja`, `planta` (cópia congelada), `planta_versao`, `estoque` e `cursor: 0`. Só a loja rio tem planta no laboratório; para sul, a criação responde 409.

### Gravar evento
```json
{
  "evento": {"id": "c003-2", "session": "c003", "seq": 2, "kind": "observar",
             "sku": "arroz", "camera": "pegar", "balanca": "pegar", "confianca": 0.99},
  "quadro": {"zona": "B", "caminho": [[12000, 1, 8], [14500, 5, 7], [16500, 5, 4]]}
}
```
`evento` usa o modelo atual, sem campos novos. `caminho` lista pontos `[t_ms, x, z]` desde o evento anterior da visita. `quadro` é obrigatório para edge e proibido em `revisar`. IDs e sessões são únicos dentro da execução; assim, duas execuções da mesma semente usam os mesmos nomes e podem ser comparadas.

Resposta: `{"duplicado": false, "cursor": 17, "estado": {…}, "estoque": {…}}`. No reenvio, `duplicado` é `true` e os demais campos são os do registro original, não os atuais. Isso difere de `/v1/events` e permite ao motor retomar uma execução interrompida repetindo o mesmo comando. `estado` é o da v0.2. Quando há pendência, `pending` recebe também `motivo`: `divergencia`, `sinal_unico`, `confianca` ou `sem_saldo`.

### Snapshot
```json
{
  "run_id": "r-7f3k2m9q4x", "situacao": "aberta", "cursor": 17, "semente": 42,
  "motor_versao": "1.0.0", "planta_versao": 1,
  "estoque": {"cafe": {"saldo": 18, "contagem": "confirmada"},
              "arroz": {"saldo": 0, "contagem": "incerta"}},
  "sessoes": {"c003": {"seq": 2, "cart": {}, "pending": {"motivo": "sem_saldo"},
                       "closed": false, "total_centavos": 0}},
  "resumo": "sha256:…"
}
```
O exemplo abrevia `pending`. `resumo` é o hash dos registros em ordem de cursor, com evento, quadro, estado e estoque, sem horários nem `run_id`. Duas execuções são iguais quando os resumos são iguais.

### Stream
Cada registro gravado vira uma mensagem. O cursor começa em 1 e cresce de um em um dentro da execução.
```text
id: 17
event: registro
data: {"cursor":17,"perfil":"edge","evento":{…},"quadro":{…},"estado":{…},"estoque":{…}}
```
- **Retomada:** `Last-Event-ID: 17` continua em 18. Sem o cabeçalho, começa em 1.
- **Duplicata:** cursor já visto é descartado pelo cliente.
- **Lacuna:** se o próximo não for o atual + 1, o cliente para, lê o snapshot e reabre o stream do último cursor aplicado.
- **Fim:** `event: fim` após `finish`. Comentário de atividade a cada 15 s.
- **Navegador:** usa `fetch` com leitura contínua, porque `EventSource` não envia `X-Demo-Key`. A chave não vai na URL.

## Regras de estoque
Para execução R e produto P: saldo = inicial − retiradas aceitas + devoluções aceitas, e saldo ≥ 0 sempre. O item de uma visita encerrada não volta à prateleira.

| Situação | Resultado |
|---|---|
| Retirada aceita com saldo ≥ 1 | Carrinho +1 e saldo −1 na mesma transação |
| Retirada aceita com saldo 0 | Pendência `sem_saldo`; carrinho e saldo mantidos; contagem do SKU vira `incerta` |
| Revisor decide `pegar` com saldo 0 | 409; a pendência continua aberta |
| Revisor decide `ignorar` | Pendência resolvida sem movimento; contagem segue `incerta` até uma conferência (S4) |
| Devolução aceita | Carrinho −1 e saldo +1; sem unidade no carrinho, 409 como hoje |
| SKU sem prateleira na planta, como leite | 409, nada é gravado |

A escrita usa `BEGIN IMMEDIATE`, como a v0.2. O estado é reconstruído dos registros em ordem de cursor, e o preço continua congelado na abertura de cada visita.

## Erros
Valem as regras de S2: 403 e 404 encerram, 409 suspende, 422 aponta o campo, e falha transitória repete o mesmo corpo até três vezes. Novos casos de 409: execução encerrada, `finish` com visita aberta e outra visita com pendência (D4).

## Motor determinístico
Passo de 50 ms e empates por instante e ID do cliente. Cada cliente recebe um gerador próprio derivado da semente e do seu número, de modo que aumentar `clientes` não altera os sorteios dos anteriores. Caminhos em grade de 0,25 m, com gôndolas dilatadas em 0,30 m. Cada ponto de interação atende um cliente por vez; quem chega depois espera ou busca outro. Fora desses pontos, os clientes podem se cruzar: não há desvio entre pessoas. O motor registra a verdade de referência em arquivo local e nunca a envia à API.

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Mesma semente, parâmetros e decisões, duas vezes | `resumo` idêntico |
| Semente diferente | `resumo` diferente |
| Última unidade, dois clientes | Uma reserva, outra em revisão, saldo 0 |
| Seis escritas paralelas pela última unidade, fora do motor | Uma reserva, saldo nunca negativo |
| Cinquenta clientes | Sem colisão com gôndola; inicial = prateleira + carrinhos |
| Resposta perdida e reenvio | Um único movimento de estoque |
| Queda do stream e retomada | Mesmo estado do snapshot, sem lacuna nem repetição |
| Perfil sul na execução de rio | 404 |
| Regressão | 17 testes Python, 90 de frontend e 7 de integração aprovados |

## Fora de S3
Reposição e conferência de contagem (S4), várias pendências simultâneas (S4), oclusão, atraso e ruído de balança (S5), identidade trocada entre clientes (RF10).

## Ordem de implementação
1. Estoque e registros em `runs.py`, com testes da última unidade antes do código.
2. Rotas, contratos exportados e stream.
3. Motor em `simulator/` e comparação por semente.
4. Terceira aba no frontend, “Vários clientes”, com cena, estoque, visitas e revisão.
5. Integração no workflow, evidências, ADR-013 e STATUS.
