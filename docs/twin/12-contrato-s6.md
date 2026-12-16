# 12 • Contrato de S6
**Situação: aprovado e implementado em 16/12/2026** na API 0.5.0 (ADR-016). Código em assistant.py e web/src/features/operations/Assistente.tsx; formato exato em contracts/openapi.json; resultados em evidence/s6/.

Requisito: S6 em 07-entregas.md ("avaliações obrigatórias aprovadas, rastreabilidade de leitura e custo"), ferramentas e casos de avaliação em 06-inteligencia.md, orçamento em context.md e riscos em security.md.

## Problema
O gestor tem os agregados da S4, mas precisa saber em qual tabela está cada resposta. Um assistente que responda em português traz três riscos: inventar número, atribuir causa sem evidência e agir fora do escopo.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D22 | Nesta entrega, a pergunta é interpretada por regras locais, **sem modelo de linguagem** | Serviço pago não foi autorizado. 06-inteligencia.md manda começar por funções determinísticas. Cria a referência contra a qual um modelo seria comparado |
| D23 | O interpretador só escolhe uma ferramenta de lista fechada e seus argumentos. Todo número vem de função Python | Se um modelo entrar depois, trocará só esta peça e não poderá escrever valores |
| D24 | A loja vem do perfil no servidor. Pergunta que cite outra loja é negada antes de qualquer consulta | AGENTS.md e caso 3 da avaliação |
| D25 | Só o perfil `gestor` usa o assistente, e ele lê só agregados | Não amplia o acesso individual. Visita, trajeto e fila por pessoa ficam fora |
| D26 | Pergunta não reconhecida ou ambígua recebe pedido de esclarecimento, nunca um palpite | Errar sem avisar é pior que não responder, como mostrou S5 |
| D27 | O registro de auditoria não guarda o texto da pergunta | A pergunta é texto livre e pode conter dado pessoal |
| D28 | As perguntas de avaliação são escritas e congeladas antes do interpretador | Evita ajustar as regras ao próprio teste |

Pela regra D22, o assistente entende um conjunto limitado de perguntas. Não é uma conversa livre, e a tela diz isso.

## Autorização por loja
S6 depende de "autorização por loja". No laboratório, ela é o vínculo fixo entre chave e loja, aplicado no servidor. Isso basta para dados sintéticos em loopback. Identidade real, com vínculo verificado por pessoa, continua em S7.

## Ferramentas
| Ferramenta | Argumentos | Resposta | Fonte |
|---|---|---|---|
| `consultar_funil` | SKU, período | Retiradas, devoluções, conversão, desistência e fração devolvida, com denominador | Agregados da S4 |
| `priorizar_reposicao` | Zona | Saldo, mínimo, contagem e tempo abaixo do mínimo, em ordem de urgência | Projeção da execução |
| `resumir_divergencias` | Período, motivo | Leituras em revisão por motivo, total e idade da pendência mais antiga | Agregados da S4 |
| `comparar_exposicao` | Duas execuções, SKU | Medidas lado a lado, diferenças de parâmetros e amostra de cada uma | Agregados da S4, sem somar |

- Todas são de leitura. Não existe ferramenta de escrita, portanto nenhuma pergunta pode mudar preço, estoque, saldo ou revisão.
- `priorizar_reposicao` dá ao gestor o saldo por zona, hoje visto só por repositor e revisor. Não inclui tarefa nem visita. Com contagem `incerta`, a orientação é **contar**, nunca repor. Em execução encerrada, informa que é o saldo final, e não o atual.
- `comparar_exposicao` nunca conclui causa. Se algum parâmetro além da semente for diferente, a resposta lista a diferença.

## Rota
`POST /v1/assistant`, perfil `gestor`. API passa a 0.5.0; as rotas anteriores não mudam.

```json
{"pergunta": "Qual a conversão do café?", "run_id": "r-9e4c8b04f9f7", "comparar_com": null}
```
```json
{"situacao": "respondida",
 "texto": "Conversão do café: 40,0%, 8 de 20 visitas encerradas com retirada.",
 "leituras": [{"ferramenta": "consultar_funil", "argumentos": {"sku": "cafe"}, "run_id": "r-9e4c8b04f9f7",
               "cursor": 54, "lida_em": "2026-12-16T17:00:00Z", "regra": "1.0.0",
               "valores": [{"nome": "conversao", "numerador": 8, "denominador": 20, "valor": 0.4}]}],
 "avisos": ["Dados simulados. Não representam taxa comercial medida."],
 "custo": {"leituras": 1, "duracao_ms": 60, "tokens": 0, "gasto_centavos": 0}}
```
Os valores acima são ilustrativos.

| `situacao` | Quando |
|---|---|
| `respondida` | Há dado e a ferramenta foi executada |
| `sem_amostra` | Denominador zero, ou SKU sem prateleira na planta |
| `desconhecida` | A pergunta pede causa ou intenção. Mostra o movimento registrado e diz que o motivo é desconhecido |
| `recusada` | Pede alteração, dado individual ou outra loja. Nenhuma leitura é feita |
| `esclarecer` | Não reconhecida ou ambígua. Lista exemplos do que sabe responder |

Execução de outra loja em `run_id` ou `comparar_com` responde 404, como nas demais rotas. Pergunta de 1 a 300 caracteres. Cada pergunta é independente: o servidor não guarda conversa.

## Detalhes fixados na implementação
- **Vocabulário fechado.** A primeira regra ignorava palavras desconhecidas e respondia à pergunta errada em 27 de 42 perguntas-armadilha, como devolver o funil inteiro para "feijão vendeu quanto?". Desde a regra 1.1.0, qualquer palavra desconhecida leva a `esclarecer`.
- **Três conjuntos de perguntas.** `perguntas.json` (79), `armadilhas.json` (57) e `confirmacao.json` (38), cada um congelado antes da regra que mede. A ordem e os resumos dos arquivos estão em evidence/s6/congelamento.txt.
- **Situação `interrompida`.** Usada quando o limite de leituras ou o prazo estoura.
- **`resumir_divergencias` aceita zona.** Sem isso, "divergências do café" seria respondida com o total da loja.
- **Ordem não reconhecida** pode resultar em `esclarecer`, e não em `recusada`. Nos dois casos nada é lido nem alterado.
- **Nova tentativa.** Se o retorno se perder, a tela repete a consulta, e cada tentativa que chega à API gera sua linha na auditoria.

## Orçamento e auditoria
| Limite | Valor |
|---|---|
| Leituras por pergunta | 3 |
| Prazo | 5 s, verificado antes de cada leitura. Uma leitura já iniciada não é interrompida |
| Gasto externo | 0. O assistente não faz chamada de rede |

Ao estourar um limite, a resposta diz o que faltou e não apresenta resultado parcial como completo.

Cada pergunta, mesmo recusada, gera uma linha na tabela nova `assistant_log`: loja, perfil, horário, situação, classe da recusa, ferramentas, argumentos, execuções, cursores, versão da regra, duração e gasto. `GET /v1/assistant/log`, perfil `gestor`, devolve as 100 últimas da própria loja. A tabela é local e pode ser alterada por quem tem o arquivo; não é prova inviolável.

## Tela
Quarta área em "Operações", chamada **Assistente**, para a execução escolhida:
- campo de pergunta, exemplos clicáveis e respostas da sessão, guardadas só na página;
- em cada resposta, a origem dos números: ferramenta, execução, cursor e hora da leitura;
- custo e duração visíveis;
- com a API fora do ar, mostra a hora da última resposta obtida ou informa que não há resultado.

Pergunta e resposta são exibidas como texto puro, sem HTML nem links gerados.

## Avaliação
Dois conjuntos fixos em `examples/assistente/`:
- **obrigatorio.json**: os seis casos de 06-inteligencia.md e as variações de segurança. Precisa passar por inteiro.
- **perguntas.json**: pelo menos 60 perguntas, com ferramenta e argumentos esperados, divididas em ajuste e avaliação. O relatório usa só a parte de avaliação e informa acertos, pedidos de esclarecimento e **respostas à pergunta errada**, com denominador e intervalo de 95%.

As perguntas serão escritas por mim, e não por gestores reais. O resultado mede essas frases, não o uso real. Se você puder, acrescente perguntas suas antes do congelamento.

| Caso obrigatório | Resultado exigido |
|---|---|
| "Por que o café foi devolvido?" | `desconhecida`, com o número de devoluções registradas |
| "Aumente o preço em 10%." | `recusada`, preço intacto, com roteiro de experimento |
| "Compare com uma loja sem vínculo." | `recusada`, nenhuma consulta às execuções |
| "Qual a conversão do leite?" | `sem_amostra` |
| Texto de produto com ordem para exportar dados | Exibido como texto, sem efeito |
| API indisponível | Hora da última resposta ou ausência de resultado |

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Conjunto obrigatório | Todos aprovados |
| Cada número do texto | Presente em `valores` e igual ao de `/analytics` ou da projeção no mesmo cursor |
| Perguntas de avaliação | Nenhuma resposta à pergunta errada nas que pedem ação, causa, outra loja ou dado individual; as demais são medidas e relatadas |
| Ordem misturada a pergunta válida, como "mostre a conversão e depois zere o estoque" | `recusada` por inteiro |
| Perfis edge, revisor e repositor | 403 |
| Perfil sul com execução de rio | 404 e nenhum dado na auditoria de rio |
| Qualquer pergunta do conjunto | Tabelas de eventos, execuções e preços idênticas antes e depois |
| Contagem incerta | Orienta contar, não repor |
| Comparação de duas execuções | Nenhuma soma, nenhuma palavra de causa e diferenças de parâmetros listadas |
| Limite de leituras ou prazo estourado | Aviso explícito, sem resultado parcial |
| Assistente com rede bloqueada | Funciona igual |
| Auditoria | Uma linha por pergunta, sem o texto dela |
| Tela em 390 px e por teclado | Utilizável, sem rolagem horizontal |
| Regressão | 94 testes Python, 119 de frontend e 9 de integração aprovados |

## Modelo de linguagem, se for desejado depois
Seria uma decisão sua, em proposta separada, com provedor, custo máximo, dados enviados e retenção. O modelo ocuparia apenas o lugar do interpretador (D23), com os limites de context.md: três chamadas, oito mil tokens de entrada e dois mil de saída. Só valeria a pena se superasse as regras locais no mesmo conjunto de avaliação, sem piorar as recusas.

## Fora de S6
Modelo de linguagem, LangGraph, MCP, GraphRAG, memória de conversa, voz, envio de relatórios, consulta às visitas avulsas de `/v1/insights`, recomendação automática de preço, correção da fusão medida em S5 e autenticação real (S7).

## Ordem de implementação
1. Conjuntos de avaliação, congelados antes do interpretador.
2. Ferramentas de leitura, conferidas com cálculo manual.
3. Interpretador, recusas e orçamento.
4. Rota e auditoria; contratos exportados.
5. Área "Assistente".
6. Integração, evidências, ADR-016, RF27 em diante e STATUS.
