# 10 • Contrato de S4
**Situação: aprovado e implementado em 15/12/2026** na API 0.4.0 (ADR-014). Código em runs.py, analytics.py, simulator/ e web/src/features/operations; formato exato em contracts/openapi.json.

Requisito: S4 em 07-entregas.md, portais Analytics, Revisão e Reposição em 05-interfaces.md, dicionário em 06-inteligencia.md e perfis em 01-produto.md.

## Problema
Na API 0.3.0, antes desta entrega:
- uma retirada sem saldo só pode ser ignorada, e a contagem fica `incerta` para sempre;
- uma pendência para a loja inteira, portanto nunca existe uma fila;
- o gestor recebe 403 em `/v1/runs` e só enxerga o funil de `/v1/events`, que soma todas as visitas do banco.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D7 | `pausa` na criação da execução: `execucao` (padrão, igual a S3) ou `visita` | Sem várias pendências simultâneas não há fila. O padrão preserva a repetibilidade por semente |
| D8 | Conferência e reposição entram no mesmo registro ordenado da execução, com cursor próprio | Uma única ordem explica todo saldo. O stream e a auditoria continuam completos |
| D9 | Uma única confirmação leva a contagem e as unidades repostas. Reservar a tarefa não muda saldo | 05-interfaces.md: não elevar estoque antes da confirmação |
| D10 | A contagem vale para o cursor em que foi feita. Movimento observado até ali já está incluído nela | Evita descontar duas vezes a unidade que aguardava revisão. Ver exemplo abaixo |
| D11 | Perfil novo `repositor`, que vê zonas e tarefas, nunca visitas | 01-produto.md: tarefas por zona sem histórico individual |
| D12 | Gestor recebe só agregados, sempre de uma execução. Comparar é lado a lado, nunca somar | Coortes separadas |
| D13 | Justificativa da revisão é uma lista fechada, sem texto livre | Evita dado pessoal e texto malicioso no registro |
| D14 | Mapa de calor em planta 2D, calculado no servidor a partir do trajeto do motor | Legível sem WebGL. O gestor não recebe trajetos individuais |

**Consequência de D7.** Com `pausa: visita`, os demais clientes continuam enquanto o revisor decide, e a demora dele muda o resultado. A mesma semente deixa de garantir o mesmo `resumo`. Os registros gravados continuam reconstruindo exatamente a mesma execução. O motor também não retoma com o mesmo `--id` nesse modo.

## Rotas
| Método e rota | Perfil | Uso |
|---|---|---|
| GET /v1/runs | + gestor, repositor | Cabeçalhos, sem visitas |
| GET /v1/runs/{run_id}/queue | revisor | Pendências abertas, da mais antiga para a mais nova |
| GET /v1/runs/{run_id}/shelf | repositor, revisor | Saldo, mínimo, contagem e tarefas por zona |
| POST /v1/runs/{run_id}/shelf | repositor | Reservar, liberar ou confirmar tarefa |
| GET /v1/runs/{run_id}/analytics | gestor | Agregados da execução |

As demais rotas de S3 mantêm perfis e formatos, com três acréscimos opcionais: `pausa` na criação, `justificativa` na revisão e registros de prateleira no stream. Execução de outra loja responde 404. API passa a 0.4.0.

### Fila de revisão
```json
{"cursor": 31, "pendencias": [
  {"sessao": "c004", "seq": 3, "cursor": 22, "motivo": "sem_saldo", "sku": "arroz", "zona": "B",
   "camera": "pegar", "balanca": "pegar", "confianca": 0.98,
   "saldo": 0, "no_carrinho": 0, "conferida": false, "aberta_em": "2026-12-15T16:20:05Z"}]}
```
`aberta_em` é o horário de gravação no servidor. `conferida` indica contagem posterior à leitura, o que libera a confirmação mesmo com saldo zero.

A decisão continua em `POST /events`, com `justificativa` ao lado do evento: `evidencia_conferida`, `contagem_fisica`, `leitura_invalida` ou `outro`. O campo é opcional na API, para não quebrar clientes de S3, e obrigatório na tela. Dois revisores na mesma pendência: o primeiro grava, o segundo recebe 409.

### Prateleira
```json
{"id": "t-01", "tipo": "reservar", "zona": "B"}
{"id": "t-02", "tipo": "confirmar", "tarefa": "t-01", "contado": 2, "reposto": 10, "base": 22}
{"id": "t-03", "tipo": "liberar", "tarefa": "t-01"}
```
- `contado`: unidades vistas na prateleira antes de repor. `reposto`: unidades acrescentadas, podendo ser 0. Ambos de 0 a 999.
- `base`: cursor exibido na tela no momento da contagem, e não o instante da cena 3D, que pode estar atrasada.
- `id` é a chave de idempotência, no mesmo espaço dos IDs de evento. Reenvio igual devolve o registro original; corpo diferente responde 409.
- Uma zona tem no máximo uma tarefa reservada. A zona M, sem contagem, responde 409.
- A leitura sugere tarefa quando `saldo < mínimo` ou a contagem está `incerta`. Nenhuma tarefa é reservada ou confirmada automaticamente.

No stream, o registro traz `operacao` no lugar de `evento`, `quadro` e `estado`. O `resumo` de execuções sem esses acréscimos não muda.

## Regras de estoque
Para cada produto:

saldo = contado + reposto + movimentos aceitos **observados** depois de `base`

O que define "depois" é o cursor da leitura do sensor, e não o da decisão do revisor. Antes da primeira contagem vale a regra de S3. Os totais precisam fechar sempre:

inicial + repostos + ajustes = prateleira + carrinhos

**Exemplo, arroz com 1 unidade no sistema**
| Passo | Saldo | Carrinhos | Repostos | Ajustes |
|---|---:|---:|---:|---:|
| c001 pega a última unidade | 0 | 1 | 0 | 0 |
| c002 pega outra; vai para revisão como `sem_saldo` no cursor 22 | 0 | 1 | 0 | 0 |
| Repositor conta 2 e repõe 10, com base 22 | 12 | 1 | 10 | +2 |
| Revisor confirma a retirada de c002 | 12 | 2 | 10 | +3 |

No último passo o saldo não cai: a unidade de c002 já tinha saído quando as 2 foram contadas. Havia 4 unidades reais, e não 1; daí o ajuste final de +3. Descontar de novo deixaria 11, uma a menos que a prateleira.

| Situação | Resultado |
|---|---|
| Confirmação válida | Saldo recalculado, contagem `confirmada`, tarefa concluída |
| Nova retirada `sem_saldo` depois de `base`, ainda aberta | Saldo recalculado, contagem segue `incerta` |
| Resultado negativo ou `base` maior que o cursor atual | 409, nada é gravado, contar de novo |
| Revisor confirma retirada com saldo 0 e sem conferência posterior | 409, como em S3 |
| `base` anterior à última confirmação da mesma zona | 409. A contagem não viu as unidades repostas depois dela |
| Execução encerrada | 409 em qualquer operação. Tarefa ainda reservada fica sem efeito |

## Agregados do gestor
`GET /analytics` aceita `de_ms`, `ate_ms` e `zona`. O período usa tempo virtual. A visita entra no funil se a **abertura** estiver no período; no mapa, contam os trechos dentro dele.

Toda resposta começa pela origem: `run_id`, modo, semente, parâmetros, pausa, situação, cursor, período e número de visitas abertas e encerradas. Cada taxa vem como `{"numerador": 3, "denominador": 8, "valor": 0.375}`; com denominador zero, `valor` é `null` e a tela mostra "sem amostra".

| Métrica | Cálculo |
|---|---|
| Retiradas e devoluções | Unidades aceitas por SKU, incluindo revisões. Só visitas encerradas |
| Conversão e desistência | Conforme 06-inteligencia.md, por SKU. Só visitas encerradas |
| Fração devolvida | Unidades devolvidas sobre retiradas, separada da conversão |
| Divergência | Leituras enviadas à revisão sobre leituras gravadas, total e por motivo |
| Fila | Pendências abertas agora, por motivo, e idade da mais antiga |
| Ruptura e abaixo do mínimo | Tempo virtual com saldo 0 ou abaixo do mínimo e contagem `confirmada`. Tempo `incerta` é informado à parte |
| Reposição | Tarefas concluídas, unidades repostas e diferença de contagem por SKU |
| Permanência | Pessoa-segundos e média por visita, por zona. Zona é o retângulo até 1 m de cada lado da gôndola |
| Mapa | Pessoa-segundos por célula de 0,5 m, em passos de 50 ms |

Revisões e operações de prateleira não têm instante virtual próprio; recebem o maior instante já gravado na execução. A sugestão de exposição usa a regra existente: 20 visitas ou mais e conversão abaixo de 50%.

O mapa informa célula, unidade, período, valor máximo e fonte ("trajeto gerado pelo simulador, não medido por câmera"). Ao comparar duas execuções, as duas usam a mesma escala. Com `pausa: visita`, a resposta avisa que a espera pelo revisor está incluída no tempo de permanência.

## Tela "Operações"
Quarta aba, com seletor de execução sempre visível e três áreas, cada uma usando só a chave do seu perfil:
1. **Fila:** pendências com filtro por motivo e zona, evidência, justificativa e decisão humana.
2. **Prateleiras:** saldo, mínimo, contagem e tarefa por zona; reservar, contar e confirmar.
3. **Analytics:** funil, divergência, reposição, mapa com tabela equivalente, comparação com uma segunda execução e exportação CSV com a origem em cada linha.

Fila e prateleiras consultam a API a cada 2 s e mostram a hora da última leitura. Se a consulta falhar, os dados ficam marcados como atrasados e as ações são bloqueadas.

As visitas avulsas de `/v1/insights` aparecem como coorte própria, sem soma com execuções. A amostra de 20 visitas de demo.py não aparece.

## Dados existentes
As tabelas de S3 recebem só colunas novas com valor padrão. Execuções já gravadas continuam legíveis com o mesmo `resumo`. A volta à API 0.3.0 é segura apenas para bancos sem registros de prateleira ou execuções com `pausa: visita`; por isso, copiar o banco antes de atualizar.

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Exemplo do arroz acima | Saldos e ajustes idênticos aos da tabela |
| Contagem com retirada aceita depois de `base` | Saldo desconta essa unidade uma única vez |
| Pendência observada depois de `base` e confirmada | Saldo desconta a unidade |
| Duas reservas paralelas da mesma zona | Uma aceita, outra 409 |
| Confirmação reenviada após resposta perdida | Uma única reposição |
| Reserva sem confirmação | Saldo inalterado |
| Cinquenta clientes com `pausa: visita`, revisões e reposições | Totais fecham em todo cursor, saldo nunca negativo |
| Execução de S3 com `pausa` padrão | Mesmo `resumo` de antes |
| Duas execuções com SKUs e visitas diferentes | Nenhum agregado mistura as duas |
| Funil e mapa de um caso pequeno | Iguais ao cálculo manual |
| Soma do mapa | Igual ao tempo total das visitas no período |
| Sem retirada do SKU | Conversão `null`, sem divisão por zero |
| Repositor e gestor em snapshot, stream e fila | 403 |
| Perfil sul em execução de rio | 404 em todas as rotas novas |
| Tela em 390 px, por teclado e sem WebGL | Utilizável, sem rolagem horizontal |
| Regressão | 44 testes Python, 107 de frontend e 8 de integração aprovados |

## Limites conhecidos
- A contagem é digitada por uma pessoa e não é comparada à verdade de referência do motor. Isso fica para S5.
- As chaves identificam perfis, não pessoas. O registro não diz quem contou nem quem revisou.
- Agregado de poucas visitas pode revelar uma visita individual. É aceitável com dados sintéticos; antes do piloto será preciso definir amostra mínima.
- Cada leitura reconstrói a execução, e o custo cresce com o histórico. A latência será medida com 50 clientes.

## Fora de S4
Iniciar execuções pela tela, tarefas com responsável nomeado, capacidade da gôndola, controle de estoque em `/v1/events`, sensores com ruído (S5), assistente de IA (S6) e autenticação real (S7).

## Ordem de implementação
1. Testes do exemplo do arroz e dos totais, depois as regras em `runs.py`.
2. Rotas de fila, prateleira e perfil `repositor`; contratos exportados.
3. Agregados em módulo próprio, conferidos com cálculo manual.
4. `pausa: visita` no motor e na cena.
5. Aba "Operações".
6. Integração, evidências, ADR-014, RF18 em diante e STATUS.
