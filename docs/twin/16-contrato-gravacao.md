# 16 • Contrato da gravação mais rápida
**Situação: aprovado e implementado em 21/12/2026** (ADR-021), só com dados sintéticos e nesta máquina. Diferenças entre o proposto e o feito em [Detalhes da implementação](#detalhes-da-implementação).

Requisito: custo apontado no ADR-013 ("cada escrita reconstrói a execução inteira... o custo cresce com o histórico"), no [contrato de S4](10-contrato-s4.md) e deixado de fora do [contrato do PostgreSQL](15-contrato-postgresql.md) ("trocar o banco não resolve isso").

## Problema
Toda gravação, e toda leitura de fila, prateleiras e analytics, relê do banco **todos** os registros da execução e reaplica as regras um a um, para saber o estado atual. Com 50 clientes:

| Medida (21/12/2026, nesta máquina, API no mesmo processo, SQLite) | Valor |
|---|---|
| Gravação, média das 50 primeiras | 35 ms |
| Gravação, média das 50 últimas | 68 ms |
| Reenvio ao fim da execução (457 registros) | 114 ms |
| Parte desse reenvio gasta em reconstruir a execução | 103 ms (90%) |
| Parte da reconstrução gasta em copiar o estoque a cada registro | cerca de metade |

O tempo cresce com o movimento: uma execução de um dia inteiro numa loja ficaria lenta, e a trava de gravação seguraria cada execução pelo mesmo tempo.

## O que muda para quem usa
Nada nas telas, nas rotas, nos dados gravados nem nos resumos. A API continua na versão 0.6.0, sem tabela nova nem migração.

## Proposta
Guardar na memória da API o estado já calculado de cada execução recente, com o cursor até onde ele vale. A próxima requisição aplica só os registros novos, com o mesmo código de hoje. É o que o acompanhamento ao vivo (stream) já faz para cada tela aberta.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D55 | **O banco continua sendo a única fonte de verdade.** O estado guardado é só um atalho, descartável a qualquer momento, e nunca é gravado | Mantém uma fonte de verdade. Reiniciar a API, ou desligar o atalho, dá o mesmo resultado de hoje |
| D56 | O atalho é aplicado com **o mesmo código** da reconstrução (`avancar`), e não com uma versão própria | Duas implementações da regra poderiam divergir em silêncio |
| D57 | Antes de usar o atalho, a requisição lê a execução no banco, **com o filtro e o isolamento da loja**, e confere o último cursor e o identificador do último registro. Se não baterem, aplica o que falta; se o atalho estiver à frente ou diferente, ele é descartado e a execução é reconstruída | O atalho fica fora do banco e fora da segurança por linha. Nenhuma resposta sai dele sem o banco confirmar a loja e a posição |
| D58 | A gravação **retira** o estado do atalho antes de aplicar o evento e só o devolve depois que o banco confirmar a gravação. Regra recusada (409), erro ou banco fora do ar descartam o estado | Hoje uma regra recusada pode deixar a projeção pela metade, e um banco que desfaz a gravação deixaria o atalho à frente do banco |
| D59 | A chave do atalho é a loja do vínculo mais a execução. Leituras usam o atalho só se ele não estiver à frente do instante lido; senão reconstroem, como hoje | Uma leitura em fotografia (`REPEATABLE READ`) pode ver um instante anterior ao de uma gravação recém-feita, e o estado não volta atrás |
| D60 | Até 16 execuções por processo; a menos usada sai primeiro. Uma variável de ambiente desliga o atalho | Limita a memória. Desligar serve para diagnóstico e para comparar os dois caminhos nos testes |

O cálculo de analytics (mapa, funil e tempos) continua refeito a cada consulta, porque depende do período e da zona pedidos. Só a parte da reconstrução sai dele.

## Onde se aplica
| Rota | Hoje | Com o atalho |
|---|---|---|
| Gravar evento e operação de prateleira | Reconstrói tudo | Aplica só o registro novo |
| Reenvio com o mesmo identificador | Reconstrói tudo para devolver o registro antigo | Devolve do atalho |
| Ler execução, encerrar, fila, prateleiras, analytics e assistente | Reconstrói tudo | Aplica só o que falta |
| Acompanhamento ao vivo | Já é incremental por conexão | Sem mudança |
| Rotas da v0.2, acesso e aprovações | Não reconstroem | Sem mudança |

## Alternativas consideradas
| Alternativa | Por que não agora |
|---|---|
| Só copiar menos o estoque | Corta cerca de metade, mas o tempo continua crescendo com o histórico |
| Gravar o estado calculado em tabela | Exige migração, dá à API poder de alterar dados que hoje ela só inclui (D49) e cria uma segunda fonte de verdade. Fica para quando houver vários servidores ou execuções muito longas |

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Testes atuais, SQLite e PostgreSQL | Os mesmos resultados de hoje: 219 e 141 |
| Toda a suíte de execuções com o atalho desligado | Os mesmos resultados |
| Mesma execução com e sem atalho, incluindo regra recusada, reenvio, revisão, contagem e encerramento | Respostas e resumo idênticos, byte a byte, inclusive o de referência da versão 0.3.0 |
| Regra recusada no meio da gravação | A próxima gravação vê o estado de antes da recusa |
| Banco desfaz a gravação (falha simulada e PostgreSQL derrubado) | O atalho não fica à frente do banco; a próxima resposta é a mesma que sem atalho |
| Registro gravado por outro processo ou conexão | Incorporado na próxima requisição |
| Leitura em fotografia anterior a uma gravação | Mostra o instante da fotografia, sem misturar |
| Mesmo identificador de execução em `rio` e `sul`, e vínculo retirado | Nada de uma loja aparece na outra; o acesso retirado é recusado como hoje |
| Mais de 16 execuções | A mais antiga sai, e o resultado não muda |
| Latência com o roteiro de S4 (50 clientes), nos dois bancos, antes e depois na mesma sessão | Média das 50 últimas gravações até 1,5 vez a das 50 primeiras, e menor que a de hoje |

**Sobre a meta.** Ela é relativa porque a medição de 21/12 mostrou esta máquina com o processador ocupado e números instáveis. Antes e depois serão medidos em sequência, na mesma sessão, e repetidos se a máquina estiver ocupada. Se a meta não for atingida, o resultado é registrado com a causa.

## Implementação
| Parte | Conteúdo | Termina quando |
|---|---|---|
| 1. Testes primeiro | Ensaios de equivalência e de falha acima, rodando com o atalho desligado | Passam sem o atalho, como referência |
| 2. Atalho | Módulo pequeno em `runs.py`, D55 a D60 | Toda a suíte passa nos dois bancos, com e sem atalho |
| 3. Medida | Roteiro de latência antes e depois | Evidências em `evidence/gravacao/` |

Registro: ADR-021 em [02-arquitetura.md](02-arquitetura.md), requisitos RF52 a RF54 e resultado em STATUS.md.

## Fora deste contrato
- Mudança de regra, de dados gravados, de rotas ou de telas.
- Gravar o estado calculado no banco, vários servidores e cache compartilhado entre máquinas.
- Tornar analytics incremental.
- O acompanhamento ao vivo, que já é incremental.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| Guardar o estado na memória, com o banco como fonte (D55)? | Sim | Início |
| Usar o atalho também nas leituras, e não só nas gravações? | Sim. Fila e prateleiras têm o mesmo custo e o mesmo risco tratado | Início |
| Limite de 16 execuções por processo e chave para desligar (D60)? | Sim | Início |
| Meta relativa de latência, em vez de número fixo? | Sim, pelo motivo acima | Aceite |

As quatro recomendações foram aprovadas em 21/12/2026. Commit e envio continuam pedidos à parte.

## Detalhes da implementação
- **Leituras também tomam o estado com exclusividade.** Duas consultas simultâneas da mesma execução não dividem o estado: a segunda reconstrói. Assim, ninguém altera um estado enquanto outro o lê.
- **As respostas levam cópias** do estoque e das visitas, porque o estado volta para a memória antes de a resposta ser enviada.
- **Resultado do aceite:** todos os ensaios passaram nos dois bancos, com e sem atalho, e a meta de latência foi atingida nas quatro medidas. Números em STATUS.md e evidence/gravacao/.
- **Três ensaios só valem com o atalho ligado** e são pulados com `RETAIL_ATALHO=0`: conferem que ele guarda, que respeita o limite e que incorpora gravações de outro processo.
