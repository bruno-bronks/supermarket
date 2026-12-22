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

**ADR-012 • Entrega S2, modo conectado (15/12/2026).** O simulador que grava fica separado do replay, em web/src/features/connected e web/src/services, num chunk carregado só ao escolher “Simulador conectado”. O replay continua sem rede. O roteiro vem de examples/visita.json, sem seus IDs; cada execução gera um `run_id` local `s2-` + 10 caracteres, usado como sessão e prefixo dos eventos. Não é o run_id de servidor previsto para S3. Há um comando em voo por vez, com corpo serializado uma única vez e reenviado idêntico em até três tentativas (esperas de 500 e 1500 ms, prazo de 5 s). Sem retorno confiável, a execução fica fora de sincronia e só aceita o mesmo comando. 409 suspende e exige reconciliação por leitura; 403, 404 e 422 interrompem sem tentar outro perfil. Estado, carrinho e total vêm sempre da API. O saldo de prateleira é projeção visual por execução (planta menos carrinho confirmado, regra de replay_twin.py), pois a v0.2 não guarda estoque. A revisão só sai por clique ou tecla de uma pessoa, após ler a evidência na API. As chaves no bundle são as públicas do laboratório; o modo não deve ser publicado com credenciais reais. O proxy /v1 aponta sempre para 127.0.0.1 e só a porta muda, com RETAIL_API_PORT. Nenhuma mudança de domínio ou contrato.

**ADR-013 • Entrega S3, estoque compartilhado e clientes autônomos (15/12/2026).** Contrato e decisões D1 a D6 em 09-contrato-s3.md. A API 0.3.0 acrescenta `/v1/runs` com tabelas próprias (`runs`, `run_records`), sem alterar rotas, schemas ou dados da v0.2. Cada escrita reconstrói a execução inteira em ordem de cursor dentro de `BEGIN IMMEDIATE`; é simples e auditável, e o custo cresce com o histórico. O motor fica em simulator/, envia em série e recebe a verdade de referência só em arquivo local. O stream é SSE lido por `fetch`, com consulta ao SQLite a cada 250 ms por conexão. O navegador mostra o estado que veio em cada registro, não recalcula, e compara o resultado com o snapshot ao final. A cena avança só até onde o trajeto de todos os clientes é conhecido, porque o trajeto chega junto com o evento seguinte.

**ADR-014 • Entrega S4, operações e analytics (15/12/2026).** Contrato e decisões D7 a D14 em 10-contrato-s4.md. A API 0.4.0 acrescenta fila, prateleiras e agregados às execuções, e o perfil `repositor`. Operações de prateleira entram em `run_records`, na mesma ordem dos eventos, com a coluna nova `tipo`; a coluna `justificativa` guarda o motivo da revisão. A migração é automática e só acrescenta colunas. Cada movimento guarda o cursor da leitura do sensor, e a contagem física vale até o cursor em que foi feita; o que a contagem já viu vira ajuste, não novo desconto. `pausa: visita` permite fila real, ao custo da repetibilidade por semente; o padrão continua sendo a pausa global. Os agregados ficam em analytics.py, em funções puras, e o gestor nunca recebe visita nem trajeto. No navegador, cada área usa só a chave do seu perfil e consulta a API periodicamente; o mapa é SVG em planta 2D e não depende de WebGL.

**ADR-015 • Entrega S5, sensores virtuais e bancada (16/12/2026).** Contrato e decisões D15 a D21 em 11-contrato-s5.md. A bancada fica em simulator/bancada/, roda em linha de comando e troca arquivos JSONL com formato em contracts/bancada/, o mesmo previsto para a bancada real. Gerar, prever e avaliar são etapas separadas: a previsão chama `shadow.assess` sem mudança e não conhece a anotação. Previsão e anotação são pareadas só por zona e horário. Cada falha de sensor tem gerador próprio. A API não mudou. O motor 1.2.0 aceita um estoque físico que fica só no arquivo local; `conferir` usa esse arquivo e apenas rotas de leitura. Erros encontrados na regra de fusão ficam medidos, não corrigidos, para não ajustar a regra com os dados que a avaliam.

**ADR-016 • Entrega S6, assistente analítico (16/12/2026).** Contrato e decisões D22 a D28 em 12-contrato-s6.md. A API 0.5.0 acrescenta `/v1/assistant` e a tabela `assistant_log`, sem mudar rotas anteriores. Regras locais escolhem uma entre quatro ferramentas de leitura; os números vêm das mesmas funções de `/analytics`, no mesmo cursor. Não há modelo de linguagem nem chamada de rede. O vocabulário é fechado: palavra desconhecida leva a pedido de esclarecimento, porque ignorá-la produzia respostas à pergunta errada. O leitor usa sempre a loja do perfil e limita leituras e prazo. Um modelo futuro poderia substituir apenas o interpretador e teria de superar as regras nos mesmos conjuntos.

**ADR-017 • Correção da fusão (16/12/2026).** Contrato e decisões D29 a D35 em 13-contrato-fusao.md. A regra nova fica em simulator/bancada/fusao.py e chama `shadow.assess` sem mudança; a rota `/v1/shadow/fusion` e a regra padrão da bancada continuam as anteriores. Ela soma três correções: ganho da balança por leituras passadas, histórico do rastro e conferência do rastro na saída. O ganho exige a conferência, porque sozinho aumentou os erros. Nenhuma correção reatribui compra: só envia à revisão ou ajusta o peso lido. A hipótese fica provisória até a saída, e uma leitura que falha leva a visita à revisão. Adotar a regra na loja exige um leitor na saída e nova medição na bancada real.

**ADR-018 • Entrega S7A, acesso e aprovações (17/12/2026).** Contrato e decisões D36 a D44 em 14-contrato-s7.md. A API 0.6.0 tem dois modos: `laboratorio`, com as chaves públicas e o comportamento anterior, e `piloto`, só com login OIDC. Cada banco é marcado com seu modo e não abre no outro. O provedor informa apenas quem é a pessoa; loja e papel vêm da tabela de vínculos e são conferidos a cada chamada. O navegador recebe só um cookie `HttpOnly`; o banco guarda o hash dele. No piloto, a API atende só a própria máquina e recusa escrita de outra origem. O histórico ganhou um código opaco da pessoa, separado do nome. Aprovações valem para o hash do documento e da regra de fusão, e o banco impede editá-las pela aplicação. Novas dependências: PyJWT e cryptography, para conferir a assinatura do provedor.

**ADR-019 • Software da S7B, bancada sem equipamento (17/12/2026).** Detalhes em 14-contrato-s7.md. `shadow.assess` aceita pesos, tolerância e zonas de uma campanha; sem ela, o resultado é o mesmo, e a rota `/v1/shadow/assess` não mudou. A regra de fusão 1.1.0 corrige a balança pelo peso padrão, e não mais por múltiplos de 500 g. A captura é uma função pura sobre sinais no mesmo relógio: não recebe imagem e transforma ausência em revisão. A anotação usa um servidor próprio em `127.0.0.1`, separado da API, que só abre o arquivo do anotador. A ordem conciliar, depois prever, é conferida pelos comandos. O hash das aprovações passou a incluir a captura e a campanha, o que invalida aprovações anteriores. Não existe programa para equipamento real.

**ADR-020 • PostgreSQL opcional (21/12/2026).** Contrato e decisões D45 a D54 em 15-contrato-postgresql.md. `banco.py` oferece a mesma conexão para SQLite, que segue padrão, e PostgreSQL, escolhido por `RETAIL_PG`. No PostgreSQL, a loja é informada em cada transação e as políticas por linha filtram tudo; a conta da API não é dona das tabelas e só inclui e lê o histórico. As tabelas vêm de `migracoes/`, aplicadas por outra conta. A gravação trava por execução, visita, evento, área de aprovação ou acesso, antes da primeira leitura. Ao abrir o banco, a API confere conta, versão, modo e isolamento e recusa o que não estiver certo. Desvios do ADR-010: sem organização e sem fila transacional, porque nada os usa. Não há conversão de bancos SQLite.

**ADR-021 • Estado guardado das execuções (21/12/2026).** Contrato e decisões D55 a D60 em 16-contrato-gravacao.md. `runs.Atalho` guarda na memória do processo a projeção e os registros de até 16 execuções recentes, por loja e execução. Cada rota toma o estado, confere no banco, com o isolamento da loja, o identificador gravado no cursor guardado, aplica só os registros novos com o mesmo `avancar` da reconstrução e devolve o estado depois de montar a resposta; a gravação devolve só após a confirmação no banco. Qualquer erro descarta o estado, e divergência ou estado à frente da transação levam à reconstrução completa. O banco segue como única fonte: nada do atalho é gravado. `RETAIL_ATALHO=0` desliga o atalho. Analytics continua recalculando os agregados a cada consulta; o acompanhamento ao vivo já era incremental e não mudou.

**ADR-022 • Janela de pessoas na fusão (21/12/2026).** Contrato e decisões D61 a D68 em 17-contrato-duas-pessoas.md. A observação da bancada ganha `pessoas_janela`, pulseiras distintas vistas na zona de 1,5 s antes a 1,5 s depois da variação de peso; a campanha pode mudar a janela. A regra 1.2.0 de `fusao.py` manda à revisão, com o motivo `outra pessoa na janela`, toda hipótese em que essa contagem não seja 1, antes de histórico e saída; sem o campo, age como a 1.1.0, que segue disponível por `--regra 1.1.0`. `shadow.py`, a API e as telas não mudaram. A anotação ganha "outra pessoa ao alcance", que só serve para medir q e f; a conciliação não bloqueia quando os anotadores divergem nisso. A janela começou proposta com 3 s e passou a 1,5 s depois de o simulador de equipamentos mostrar que 3 s alcançam o próximo cliente da mesma zona.

**ADR-023 • Leitor de marcadores (22/12/2026).** Contrato e decisões D69 a D77 em 18-contrato-marcadores.md. `simulator/bancada/marcadores.py` transforma a imagem nos quadros que a captura já lê, com o detector de marcadores do OpenCV, sem modelo treinado. Quatro âncoras na prateleira dão a vista e denunciam câmera mexida; o lugar sai da área da zona e do tamanho aparente, porque a embalagem levantada fica mais perto da lente. A imagem não é gravada. A dependência fica em `requirements-bancada.txt`, fora da API; sem ela, os testes do leitor são pulados e o comando explica o que falta. Nesta entrega, a imagem vem só de `cena_sintetica.py`; ler uma câmera fica para quando ela existir.

## Migração e recuperação propostas
Manter histórico original somente para leitura durante migração. Validar unicidade das chaves, preço congelado, contagem por loja, totais por sessão e hashes das projeções em cópia. Isolar sessões legadas sem catálogo para conferência. Ensaiar reversão para o banco anterior antes de abrir escrita. Depois de iniciar novas gravações, reconciliar o delta antes de qualquer reversão. Não ativar dois escritores sem protocolo explícito.
