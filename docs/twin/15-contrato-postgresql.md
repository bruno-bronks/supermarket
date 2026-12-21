# 15 • Contrato do PostgreSQL
**Situação: aprovado e implementado em 21/12/2026** (ADR-020), só com dados sintéticos e nesta máquina. Diferenças entre o proposto e o feito em [Detalhes da implementação](#detalhes-da-implementação).

Requisito: ADR-010 em [02-arquitetura.md](02-arquitetura.md), linha "Troca de loja" de [security.md](../security.md) ("RLS e testes de isolamento no banco") e condição para S7C no [contrato de S7](14-contrato-s7.md).

## Problema
1. **O isolamento entre lojas depende de cada consulta.** Toda leitura precisa lembrar de filtrar pela loja. Se uma esquecer, o banco entrega os dados da outra, sem erro.
2. **Só uma gravação por vez.** O SQLite trava o banco inteiro: uma loja espera a outra, mesmo sem dados em comum.
3. **O programa pode alterar o histórico.** Só as aprovações têm trava. Um defeito na API poderia apagar ou mudar eventos.

## O que muda para quem usa
Nada nas telas, nas rotas nem no laboratório, que continua abrindo sem instalar banco. O PostgreSQL passa a ser uma opção de inicialização, e será exigido só em S7C.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D45 | **Os dois bancos convivem.** SQLite segue padrão no `laboratorio` e aceito no `piloto` da bancada. S7C exigirá PostgreSQL | O laboratório roda sem instalação, e a bancada usa uma só máquina. O custo é manter dois bancos testados |
| D46 | PostgreSQL 18, com a versão exata fixada na implementação | Suporte até 11/2030. A 19 saiu em 19/11/2026 e ainda não teve correção |
| D47 | O isolamento fica **no banco** (segurança por linha, RLS), e o filtro atual das consultas continua | Duas barreiras: um esquecimento em uma não expõe dados |
| D48 | A loja é informada ao banco dentro de cada transação, a partir do vínculo já conferido. Sem loja informada, o banco não devolve linha alguma | Falha fechada. A informação some ao fim da transação e não passa para a próxima requisição |
| D49 | A API usa uma conta que não é dona das tabelas, não ignora o isolamento e só pode **incluir e ler** em eventos, registros, auditoria e aprovações | Um defeito na API não altera o histórico |
| D50 | As tabelas mudam só por arquivos SQL numerados, aplicados por comando com outra conta. A API confere a versão e nunca cria tabela no PostgreSQL | Hoje as tabelas são criadas a cada conexão, o que exigiria dar à API poder sobre elas |
| D51 | A trava de gravação passa a ser por execução ou visita, e não do banco inteiro | Lojas e execuções diferentes gravam ao mesmo tempo. A ordem dentro da execução continua única |
| D52 | O texto dos eventos é guardado como texto, sem conversão para JSON do banco | Repetição de envio e resumo da execução comparam o conteúdo original |
| D53 | Sem conversão de bancos existentes. Cada banco PostgreSQL começa vazio | Só há dados sintéticos. Aprovações de bancada não valem para loja e não devem ser levadas |
| D54 | Uma organização por banco, sem fila transacional nesta etapa | Só há uma organização e nada consome fila. É um **desvio do ADR-010**, que pede os dois |

## Isolamento
### Contas do banco
| Conta | Quem usa | Pode |
|---|---|---|
| `retail_dono` | Pessoa que administra a máquina, nos comandos `banco migrar` e `acesso` | Criar tabelas e administrar pessoas e vínculos das duas lojas |
| `retail_api` | A API e o comando de leitura `aprovacoes` | Só a loja informada na transação |
| `retail_interno` | Ninguém entra com ela | Executar quatro funções fixas, descritas abaixo |

A senha do dono nunca é dada à API. O administrador do próprio PostgreSQL só é usado para criar as contas e fazer cópias.

### Regra por tabela
| Tabela | O que `retail_api` enxerga |
|---|---|
| `events`, `catalogs`, `runs`, `run_records`, `assistant_log`, `aprovacoes` | Linhas da loja da transação. Gravar com outra loja é recusado |
| `vinculos` | Os da loja, mais os da própria pessoa, para ela escolher onde entrar |
| `pessoas` | A própria, quem tem ou teve vínculo na loja e quem ainda não tem vínculo algum |
| `sessoes`, `logins` | Sem loja: existem antes de ela ser conhecida. Guardam só hashes, códigos e valores temporários do login |

Quatro casos precisam olhar além da loja: reconhecer quem volta a entrar, saber se um código de pessoa existe, saber se alguém não tem vínculo em **nenhuma** loja e apagar após 7 dias quem nunca recebeu vínculo. Eles ficam em quatro funções fixas do banco, que não revelam a loja de ninguém.

### Conferência ao iniciar
A API **não inicia** se a conta dela for administradora, dona das tabelas ou puder ignorar o isolamento; se alguma tabela com loja estiver sem a regra; se a versão das tabelas for outra; ou se o modo do banco não for o da API.

### O que isso não cobre
- A API é quem diz ao banco qual é a loja. O isolamento protege contra consulta errada, e **não contra alguém que controle a API inteira**.
- Quem administra o PostgreSQL ou a máquina ainda pode ler e alterar tudo. A auditoria continua sem ser inviolável.

## Diferenças entre os bancos que exigem cuidado
| Ponto no código atual | No PostgreSQL |
|---|---|
| `BEGIN IMMEDIATE` em toda gravação | Trava por execução, visita, evento ou aprovações da loja, e uma só para login e vínculos, obtida **antes** da primeira leitura |
| O mesmo identificador em duas visitas simultâneas | A segunda esbarra na chave única. Precisa responder duplicado ou 409, nunca erro 500 |
| `BEGIN` nas leituras de fila, prateleira e acompanhamento | Leitura em fotografia única (`REPEATABLE READ`), para saldo e cursor serem do mesmo instante |
| Lista de execuções ordenada por `rowid` | Coluna de ordem própria |
| Data gravada como texto | Data com fuso, devolvida no mesmo formato de hoje |
| Ordem de texto por bytes | Comparação `C`, para a ordem não depender do idioma da máquina |
| Justificativa ou nome com o caractere nulo | O PostgreSQL recusa. A justificativa precisa responder 422, e o nome precisa ser limpo |
| Uma conexão por requisição | Conjunto pequeno de conexões reaproveitadas |
| Banco fora do ar | Resposta 503 sem detalhe interno. O envio pode ser repetido com o mesmo identificador |

## Onde roda
| Lugar | Como |
|---|---|
| Esta máquina | Contêiner oficial do PostgreSQL no Docker Desktop, que já está instalado e hoje está desligado. Porta aberta só para `127.0.0.1` |
| GitHub | O mesmo contêiner nos testes automáticos, com banco descartável |

- Custo: nenhum previsto. O Docker Desktop é gratuito para uso pessoal e para empresas com menos de 250 pessoas **e** menos de US$ 10 milhões de receita anual. O repositório é público.
- Nenhum serviço de banco na nuvem. Endereço fora da máquina é recusado; mudar isso é assunto de S7C, com conexão cifrada.
- Dependências novas: `psycopg` e `psycopg-pool`, com versão fixa. O `psycopg` declara suporte a Windows e às versões de Python usadas aqui.
- A senha é digitada no terminal, como o segredo do login. Não vai para arquivo do projeto, mensagem de erro ou lista de processos.

## Cópia e recuperação
- `pg_dump` com a conta administradora do banco. Com a conta do dono, a cópia **falha** em vez de sair incompleta, porque o isolamento também vale para ele.
- Ensaio obrigatório: copiar, restaurar em outro banco e comparar quantidade por tabela, resumo de cada execução, preços congelados e situação das aprovações.
- A cópia contém nomes e e-mails no modo `piloto`: fica fora da pasta do projeto. Frequência, prazo de guarda e tempo aceitável de parada são decisões de S7C.
- Não há volta para o SQLite com dados. Como nada é convertido, voltar é reiniciar a API apontando para o banco anterior.

## Implementação
| Parte | Conteúdo | Termina quando |
|---|---|---|
| 1. Base | Módulo `banco.py`, tabelas numeradas, contas, comandos `banco migrar` e `banco conferir` | Os testes da API passam nos dois bancos |
| 2. Isolamento e concorrência | Regras por linha, travas, conferência ao iniciar e testes abaixo | Todos os ensaios de aceite passam |
| 3. Recuperação e medida | Ensaio de cópia, queda do banco e latência | Evidências em `evidence/postgresql/` |

O SQLite continua com as mesmas tabelas. As rotas e a versão 0.6.0 da API não mudam, salvo a resposta 503 no esquema exportado, se necessário.

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Testes atuais com SQLite | Os 194 sem mudança de resultado |
| Testes da API com PostgreSQL | Os mesmos resultados. Testes próprios do SQLite têm equivalente ou são listados com o motivo |
| Mesma execução nos dois bancos | Mesmo resumo, byte a byte, inclusive o de referência da versão 0.3.0 |
| Consulta **sem** o filtro de loja, em cada tabela | Só linhas da loja da transação |
| Consulta sem loja informada | Zero linhas nas tabelas com loja |
| Gravação com a loja trocada | Recusada pelo banco |
| Mesma conexão usada por `rio` e depois por `sul` | Nada de `rio` aparece, inclusive após erro no meio da primeira |
| Tabela nova com loja e sem regra | O teste falha e a API não inicia |
| API alterando ou apagando evento, registro, auditoria ou aprovação | Recusado pelo banco |
| API com conta administradora ou dona | Não inicia |
| 20 gravações simultâneas na mesma execução, disputando a última unidade | Uma reserva; cursor sem falha nem repetição |
| Reenvio simultâneo do mesmo identificador | Uma gravação; nenhum erro 500 |
| Gravação longa em uma loja | A outra loja grava sem esperar |
| Vínculo retirado | Mesmo comportamento atual: próxima chamada recusada e acompanhamento encerrado em até 15 s |
| Banco derrubado durante gravações | 503. Após voltar, todo evento confirmado existe, e o reenvio não duplica |
| Cópia restaurada | Contagens, resumos, preços e aprovações iguais |
| Senhas | Nenhuma no repositório, nos registros ou nas mensagens |

**Latência.** Medida nos dois bancos com o mesmo roteiro de 50 clientes, uma loja e depois duas ao mesmo tempo. A referência atual é p95 de 86 ms por gravação. Não proponho meta agora: o custo principal é reconstruir a execução a cada gravação, e trocar o banco **não resolve isso**. Se o resultado for pior, ele será registrado e a causa apontada.

## Fora deste contrato
- S7C, dados reais, acesso pela rede ou por outra máquina e serviço na nuvem.
- Fila transacional, várias organizações, réplica e alta disponibilidade.
- Deixar de reconstruir a execução a cada gravação.
- Cadastro de lojas novas: `rio` e `sul` continuam fixas no código.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| Manter SQLite e PostgreSQL (D45)? | Sim | Início |
| Ligar o Docker Desktop e baixar a imagem oficial do PostgreSQL e os dois pacotes Python? | Sim. Baixa programas da internet, sem cadastro nem custo previsto | Testes nesta máquina |
| Rodar os testes com PostgreSQL também no GitHub? | Sim, em etapa separada | Conferência a cada envio |
| Deixar fila e várias organizações para depois (D54)? | Sim | Início |

As quatro recomendações foram aprovadas em 21/12/2026. Commit e envio continuam pedidos à parte.

## Detalhes da implementação
- **Quatro funções internas, e não duas.** Quem entra é procurado pelo código do provedor antes de a loja ser conhecida, e o administrador pode dar vínculo a quem só trabalha em outra loja, se tiver o código. Foi preciso manter os dois casos.
- **Uma trava só para login, vínculo e exclusão de pessoa.** São ações raras e dependem umas das outras.
- **A API também recusa iniciar** se a conta dela puder alterar o histórico ou assumir outra conta, ou se o banco não usar ordenação `C`.
- **Até 40 conexões**, o mesmo limite de requisições simultâneas do servidor. Com menos, quem espera uma trava em uma loja poderia ocupar todas e parar a outra.
- **Prazos:** 5 s para conseguir conexão, 10 s para uma trava e 30 s por consulta. Passado o prazo, a resposta é 503.
- **A senha das contas é cifrada antes de ir ao banco** e não aparece nos registros dele.
- **Resposta 503** existe em todas as rotas, mas não foi acrescentada ao esquema exportado, que não mudou.
- **Duas lojas na medição de latência:** só `rio` tem planta cadastrada, então foram medidas duas execuções simultâneas nela. O ensaio de uma loja não esperar a outra usa as rotas de visita do `sul`.
- Os três testes que não rodam no PostgreSQL tratam de arquivos do SQLite: cópia, mistura de bancos e migração de S3. Os dois primeiros têm equivalente em `test_banco.py`; o terceiro não se aplica.

## Fontes
Lidas em 21/12/2026.
- [Versões do PostgreSQL](https://www.postgresql.org/support/versioning/)
- [Segurança por linha](https://www.postgresql.org/docs/18/ddl-rowsecurity.html)
- [pg_dump](https://www.postgresql.org/docs/18/app-pgdump.html)
- [Instalação do psycopg](https://www.psycopg.org/psycopg3/docs/basic/install.html)
- [Licença do Docker Desktop](https://docs.docker.com/subscription/desktop-license/)
