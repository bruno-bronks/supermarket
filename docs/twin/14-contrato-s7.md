# 14 • Contrato de S7
**Situação: aprovado em 17/12/2026. S7A implementada** na API 0.6.0 (ADR-018), com provedor de login falso. **Software da S7B implementado** com equipamento simulado (ADR-019). Nenhum provedor ou equipamento real foi ligado, nenhuma pessoa participou de ensaio, e nada foi comprado ou contratado.

Requisito: S7 em [07-entregas.md](07-entregas.md) ("aprovação registrada de operação, privacidade e qualidade"), controles "antes do piloto" de [security.md](../security.md) e bancada proposta em [piloto.md](../piloto.md).

## Problema
Três coisas impedem medir a fusão com equipamento real:
1. **Qualquer pessoa é qualquer perfil.** As chaves `rio-gestor` e similares são públicas e estão no código do navegador.
2. **Ninguém pode aprovar formalmente.** Não há registro de quem autorizou o quê, com base em qual versão.
3. **Faltam peças entre o equipamento e a regra.** Não existe programa que transforme imagem em observação (produto, ação, pessoas, rastro). E os pesos da regra são fixos, 500 g e 1000 g, que nenhuma embalagem real terá.

## Divisão em três partes
| Parte | O que é | Depende de | Este contrato |
|---|---|---|---|
| **S7A • Acesso e aprovações** | Login por pessoa, vínculo com loja e registro de aprovações. Dados sintéticos, em uma máquina | Só desta aprovação | Autoriza a implementação |
| **S7B • Bancada** | Câmera, balanças e leitores em sala fechada, com voluntários e produtos de teste | Equipamentos, voluntários e aprovações de operação e privacidade | Autoriza o software; a execução com pessoas depende das aprovações |
| **S7C • Sombra em loja** | Comparar com o PDV, sem cobrar | Resultado de S7B e três aprovações | **Não autoriza.** Exige contrato próprio, escrito com os números de S7B |

S7 só termina com S7C. Concluir S7A ou S7B não autoriza uso em loja.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D36 | Login pelo padrão OpenID Connect (OIDC), com o provedor definido por configuração. O projeto não guarda senhas | Evita cuidar de senha, recuperação e segundo fator. Trocar de provedor não muda o código |
| D37 | O provedor só diz **quem** é a pessoa. Loja e papel ficam no nosso banco, e quem não tem vínculo não acessa nada | O acesso não pode depender do navegador nem do provedor |
| D38 | Dois modos, definidos ao iniciar a API: `laboratorio` (padrão, como hoje) e `piloto` (só login). O modo `piloto` recusa as chaves públicas e usa banco separado | Preserva a API v0.2 e os testes, sem misturar dados sintéticos e reais |
| D39 | Aprovação é ato de uma pessoa identificada, sobre uma versão exata dos documentos. Mudou o documento ou a regra, a aprovação deixa de valer | Evita usar autorização antiga para algo diferente |
| D40 | Nenhum programa ou modelo aprova, renova ou sugere aprovação. O sistema só registra e confere | AGENTS.md |
| D41 | Na bancada, a câmera lê **marcadores impressos** nos produtos e em pulseiras dos voluntários, e não rostos ou corpos | Dispensa treinar um modelo e biometria. Permite medir balança, sincronia e regra primeiro |
| D42 | Imagem processada na memória e descartada. Sem gravação. Duas pessoas anotam ao vivo, sem ver as previsões | Menor coleta possível. Gravar exigiria aprovação específica |
| D43 | Pesos e tolerâncias passam a vir de um arquivo de campanha de calibração. Sem ele, valem os valores atuais | Os pesos fictícios não servem para embalagens reais |
| D44 | Dados de bancada, nomes e segredos ficam fora da pasta do projeto | O repositório é público |

## S7A • Acesso
### Opções de login
| Opção | Vantagem | Desvantagem |
|---|---|---|
| **Conta que a equipe já usa, Google ou Microsoft (recomendada)** | Sem senha nova; segundo fator do próprio provedor | Você precisa registrar o aplicativo no provedor; login exige internet |
| Servidor próprio, como Keycloak | Controle total, sem terceiro | Mais um sistema para instalar, atualizar e proteger |
| Usuário e senha no RetailSense | Funciona sem internet | Senha, recuperação e segundo fator passam a ser responsabilidade nossa. Não atende D36 |

A implementação é a mesma nas duas primeiras. Os testes usam um provedor falso local, portanto **S7A pode ser feita antes de escolher**. A ligação ao provedor real é um passo separado, feito por você ou com sua autorização.

### Funcionamento
- A API conduz o login (código de autorização com PKCE) e entrega ao navegador só um cookie de sessão `HttpOnly`, `Secure` e `SameSite=Lax`. Nenhum token fica acessível à página.
- A sessão expira após 30 minutos sem uso ou 8 horas no total. Escritas conferem a origem da requisição.
- Pessoa com vários vínculos escolhe um; o servidor confere a escolha a cada chamada.
- Retirar o vínculo vale na chamada seguinte e encerra acompanhamentos abertos em até 15 s.
- O primeiro vínculo é criado por comando na máquina do servidor, não por tela.
- O histórico passa a registrar, além do papel, um identificador opaco da pessoa. Nome e e-mail ficam em tabela separada, para poderem ser excluídos sem alterar eventos.
- O modo `piloto` continua atendendo só em `127.0.0.1`. Abrir para a rede exige HTTPS e decisão própria.

| Papel | Pode |
|---|---|
| `gestor`, `revisor`, `repositor` | O mesmo de hoje, só na loja do vínculo |
| `administrador` | Criar e retirar vínculos. Não vê visitas nem aprova |
| `aprovador` | Aprovar ou recusar apenas na área indicada no vínculo: operação, privacidade ou qualidade |

`edge` deixa de ser papel de pessoa. No modo `piloto`, ele fica desativado até S7C definir a identidade de cada equipamento.

### Aprovações
Cada registro guarda área, escopo (`bancada` ou `loja`), decisão, justificativa, pessoa, data, validade de até 90 dias e o hash de cada documento e da regra de fusão. O registro não é editado nem apagado; uma decisão nova substitui a anterior.

| Área | O que a pessoa afirma ter avaliado | Bancada | Loja |
|---|---|---|---|
| Operação | Roteiro, responsável presente, contingência e interrupção | Exigida | Exigida |
| Privacidade | Finalidade, dados coletados, termo, acesso e descarte | Exigida | Exigida |
| Qualidade | Critérios fixados antes do ensaio e, depois, o resultado | Só os critérios | Exigida |

Um verificador responde se o escopo está liberado e o que falta. Vencimento, recusa ou mudança de documento bloqueia o início.

Rotas novas, sem mudar as anteriores (API 0.6.0): `/v1/auth/*` para entrar, sair, ver a sessão e escolher o vínculo; `/v1/access` para vínculos; `/v1/approvals` para registrar e consultar. O frontend ganha as telas de entrada, vínculos e aprovações.

### Detalhes definidos na implementação
- Código em `acesso.py` e `aprovacoes.py`; telas em `web/src/features/access/`; provedor falso em `simulator/provedor_falso.py`.
- A pessoa entra primeiro e recebe um código, como `p-014a2756936a`. O vínculo é dado a esse código, e não a um e-mail, que o provedor pode não garantir. Quem entra e não recebe vínculo é apagado após 7 dias, no próximo login de alguém.
- Ninguém altera os próprios vínculos.
- As telas se atualizam sozinhas. Só toque ou tecla recente conta como uso da sessão.
- Com o provedor falso, a tela avisa, e nenhuma aprovação libera a bancada, mesmo com as três registradas.
- Os documentos a aprovar ficam em `RETAIL_DOCUMENTOS`, com os nomes `bancada-operacao.md`, `bancada-privacidade.md` e `bancada-qualidade.md`. Enquanto não existirem, o escopo fica bloqueado.
- Aprovações para `loja` são recusadas até S7C ter contrato.
- Retirar o vínculo de quem aprovou não anula o que a pessoa já aprovou; outra decisão da mesma área substitui.
- No esquema da API, o cabeçalho `X-Demo-Key` passou a opcional, porque no modo `piloto` ele é proibido. No modo `laboratorio`, a ausência continua respondendo 422.
- Sem `edge`, o modo `piloto` ainda não recebe execuções: as telas de operação abrem vazias.
- Provedor escolhido em 21/12/2026: Google, com contas pessoais. Substitui o Microsoft Entra, escolhido em 18/12/2026, porque não há conta corporativa. Passo a passo em [login-google.md](../login-google.md); `python -m acesso conferir` confere a configuração.
- No Google, qualquer conta consegue se identificar: não há empresa que filtre antes. A barreira é o vínculo (D37). Um e-mail que o provedor declara não verificado não aparece na tela.
- O Microsoft Entra continua possível, com um locatário e atribuição obrigatória. Emissor genérico (`common`) é recusado ao iniciar. Sem e-mail no token, a tela mostra o nome de usuário. Guia em [login-microsoft.md](../login-microsoft.md).

## S7B • Bancada
### Equipamentos
Requisitos derivados da regra atual. **Não há preços aqui:** é preciso cotar.

| Item | Quantidade | Requisito |
|---|---|---|
| Balança por zona (A, B e M) | 3 | Saída digital contínua. Erro total de até 5 g, porque a regra tolera 15 g somando embalagem, balança e deriva. Capacidade para o estoque da zona mais a plataforma |
| Peso padrão de massa conhecida | 1 | Confere a deriva durante o ensaio |
| Câmera superior USB | 1 | Vê as três zonas, de modo a ler os marcadores na altura das mãos |
| Câmera ou leitor na entrada e na saída | 2 | Lê o código do voluntário. É exigido pela [regra nova](13-contrato-fusao.md) (D30) |
| Computador local | 1 | Recebe todos os sinais com um só relógio |
| Marcadores impressos, pulseiras e produtos de teste | — | Produtos com peso próximo do múltiplo um do outro, para reproduzir a ambiguidade |

Antes de comprar o conjunto, recomendo testar **uma balança e uma câmera**. Se o atraso entre elas passar de 500 ms ou o erro de 5 g, o restante da compra precisa mudar.

### Software
- `captura`: lê equipamentos e grava `observacoes.jsonl` e `saidas.jsonl` nos formatos já existentes. É testada com equipamentos simulados.
- `campanha.json`: pesos, dispersão, tolerância, zonas, equipamentos e validade da calibração. `shadow.assess` recebe os pesos como opção; sem ela, o resultado é idêntico ao atual.
- `anotar`: tela simples para cada anotador gravar o que viu, sem acesso às previsões.
- Comparação entre os dois anotadores antes de calcular qualquer acerto. Divergências são contadas e resolvidas por uma terceira pessoa.
- A correção da balança deixa de depender de múltiplos de 500 g e passa a usar o peso padrão. É uma **versão nova da regra**, avaliada uma vez nas sementes 1201 a 1205.

### Ensaio
1. **Dia de calibração:** peso de 30 embalagens por produto, deriva com peso padrão e atraso entre sinais.
2. **Congelamento:** campanha, regra, critérios e roteiro recebem hash e aprovação.
3. **Dia de teste, diferente do primeiro:** roteiro sorteado, com as situações do RF10, troca de rastro provocada e saída não lida.

| Repetições de uma situação, sem nenhum erro | O que se pode afirmar, com 95% de confiança |
|---|---|
| 30 | Erro de até cerca de 10% |
| 60 | Erro de até cerca de 5% |
| 300 | Erro de até cerca de 1% |

Proponho **60 repetições por situação**. Isso mostra se a regra falha de modo grosseiro, mas não autoriza cobrança. A taxa máxima aceitável é decisão de quem aprova qualidade, registrada antes do teste.

### Pessoas e privacidade
- Voluntários adultos, com termo escrito e direito de sair a qualquer momento sem prejuízo. Evitar subordinados de quem conduz o ensaio: o consentimento pode não ser livre.
- Pulseira com número sorteado por sessão. A lista que liga nome a número fica em papel ou arquivo separado e é destruída ao fim do ensaio; o termo assinado segue o prazo definido pelo jurídico.
- Mesmo sem gravação, filmar pessoas identificáveis é tratamento de dados pessoais sujeito à LGPD. Vou preparar **rascunhos** do termo, do aviso, do inventário de dados e do relatório de impacto. Eles precisam de revisão jurídica e do encarregado; não são parecer.

### Detalhes definidos na implementação
**Campanha** (`simulator/bancada/campanha.py`)
- A tolerância sai das medidas: 5 g da balança mais três desvios de 6 embalagens. Com menos de 30 embalagens por produto, a campanha é recusada.
- `calibrar` avisa quais quantidades a balança não consegue separar.
- A campanha entra no hash da aprovação. Sem campanha real e dentro da validade, a bancada fica bloqueada.

**Regra 1.1.0.** O peso padrão é pesado a cada 10 minutos, e uma pesagem vale por 30. Sem pesagem recente, o peso fica como foi lido. Avaliação única nas sementes 1201 a 1205, com 5.000 visitas por cenário; todos os critérios foram cumpridos:

| Cenário | Erros silenciosos por mil, atual | nova | Revisão, atual | nova |
|---|---|---|---|---|
| `identidade` | 113,0 | 0,4 | 6,3% | 16,8% |
| `combinado` | 43,4 | 10,8 | 74,7% | 59,7% |
| `deriva` | 0 | 0 | 50,0% | 10,6% |
| `embalagem`, com pesos que não são 500 e 1000 g | 0 | 0 | 93,5% | 10,6% |
| `duas_pessoas` | 21,0 | 19,8 | 18,3% | 22,7% |
| `ideal` | 0 | 0 | 6,3% | 10,6% |

Em `duas_pessoas` os intervalos se sobrepõem: não há melhora demonstrada. Intervalos e demais cenários em [evidence/s7/regra-1.1.0](../../evidence/s7/regra-1.1.0/ensaios.md).

**Captura** (`captura.py`)
- Recebe só números e códigos: peso, marcadores lidos, leitores e avisos do operador. Nenhuma imagem chega a ela.
- Sinal ausente vira campo nulo e a leitura vai para revisão. Uma embalagem que sumiu por mais de 1,5 s não gera movimento, porque o instante é desconhecido.
- O cartão identifica a visita e nunca vai para a previsão. A pulseira é o rastro.
- Equipamento real exige modo `piloto`, aprovações válidas e pasta fora do projeto. Mesmo com tudo isso, o comando recusa: não há modelo escolhido nem programa para lê-lo.

**Anotação** (`anotar.py`, `conciliacao.py`)
- Cada anotador usa um computador. O toque guarda o instante, e os detalhes são preenchidos depois.
- Marcos em intervalos irregulares acertam os relógios. São necessários três em comum, com encaixe único.
- A concordância é calculada antes das decisões e não muda com elas.
- A previsão é recusada antes da conciliação, e a conciliação é recusada depois da previsão. Isso evita engano, não má-fé: quem tem acesso à pasta pode apagar arquivos.

**Rascunhos** em [docs/bancada](../bancada/LEIA-ME.md). Enquanto houver um campo `[PREENCHER]`, a aprovação é recusada.

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Modo `laboratorio` | Todas as rotas e testes atuais sem mudança |
| Modo `piloto` com chave pública | Recusado em todas as rotas |
| Login com assinatura, emissor, destinatário, prazo ou `nonce` inválido | Recusado em cada caso |
| Pessoa autenticada sem vínculo, ou pedindo outra loja | Sem dado algum |
| Vínculo retirado | Próxima chamada recusada e acompanhamento encerrado em até 15 s |
| Escrita vinda de outra origem | Recusada |
| Banco de laboratório aberto no modo `piloto` | A API não inicia |
| Aprovação por pessoa sem a área, ou por administrador | Recusada |
| Documento ou regra alterados, ou prazo vencido | Escopo volta a ficar bloqueado, com o motivo |
| `captura` sem aprovação de bancada | Não aceita equipamento real; aceita simulado |
| Captura, com falha de um equipamento | Sem sinal inventado: a leitura vai para revisão |
| `shadow.assess` sem campanha | Mesmo resultado de hoje |
| Segredos, nomes e dados de bancada | Nenhum na pasta do projeto, no pacote do navegador ou nos registros |
| Regressão | 131 testes Python, 124 de frontend e 10 de integração aprovados |

## Decisões que dependem de você
| Pergunta | Recomendação | Trava | Resposta |
|---|---|---|---|
| Qual provedor de login? | O que a equipe já usa, Google ou Microsoft | Só a ligação real | **Google**, em 21/12/2026. Antes, Microsoft, em 18/12/2026. Falta registrar o aplicativo |
| Marcadores impressos na bancada (D41)? | Sim | S7B | — |
| Ensaio sem gravação (D42)? | Sim | S7B | — |
| Quem aprova operação, privacidade e qualidade? | Pessoas diferentes; qualidade, por quem não escreveu a regra | Execução de S7B | — |
| Verba e local da bancada? | Começar com uma balança e uma câmera | Execução de S7B | **Sem equipamento por ora**, em 18/12/2026. O ensaio real fica parado |

Se uma só pessoa acumular áreas, o sistema permitirá, mas mostrará isso no registro.

## Limites conhecidos
- Marcadores facilitam a leitura. O resultado da bancada **não mede** reconhecimento de produto real nem acompanhamento de pessoas sem pulseira. Isso exigirá um modelo de visão, em decisão própria, antes de S7C.
- SQLite continua, por ser uma máquina. PostgreSQL com isolamento por loja é condição para S7C; está pronto, com dados sintéticos, em [15-contrato-postgresql.md](15-contrato-postgresql.md).
- Quem administra a máquina ainda pode alterar o banco. O registro de aprovações não é inviolável.
- A câmera só conta pessoas com pulseira. Alguém sem ela ao lado da gôndola passa despercebido.
- Os dois anotadores simulados e o equipamento simulado foram escritos por quem escreveu a captura. Os limites dela, como 25 g para detectar movimento e 3 s para assentar, precisam ser conferidos com equipamento real.
- Dois anotadores podem deixar de ver a mesma ação. Ela aparece no resultado como leitura sem interação ou hipótese falsa.
- Sem internet ninguém entra no modo `piloto` com provedor externo; sessões abertas seguem até expirar.

## Fora deste contrato
Operar em loja; conectar PDV; cobrar; comprar ou contratar; reconhecer rosto; gravar imagens; expor a API em rede; tornar o repositório privado; e aprovar em nome de alguém.

## Ordem de implementação
1. Modos, login com provedor falso, vínculos e testes de recusa.
2. Aprovações e verificador de escopo.
3. Telas de entrada, vínculos e aprovações.
4. Campanha, pesos opcionais e versão nova da regra, com avaliação única.
5. Captura com equipamentos simulados e anotação dupla.
6. Rascunhos dos documentos, ADR-018, requisitos RF35 em diante e STATUS.
7. **Parada:** provedor real, equipamentos e aprovações humanas.
