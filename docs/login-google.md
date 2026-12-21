# Login com Google
Passo a passo para trocar o provedor falso pelo login com contas Google, inclusive Gmail pessoal. Nenhum valor desta página vai para o repositório, que é público.

O RetailSense só recebe do Google **quem é a pessoa**. Loja e papel continuam definidos aqui, pelo vínculo (D37).

> **Qualquer conta Google consegue se identificar.** A lista de usuários de teste do Google não barra ninguém neste caso, porque o aplicativo pede só nome e e-mail. Quem entra sem vínculo não vê nada e é apagado após 7 dias. A proteção é conferir bem a pessoa antes de criar o vínculo.

## 1. Registrar o aplicativo
Entre em https://console.cloud.google.com com a conta que ficará responsável pelo aplicativo e crie um projeto só para ele. Na área de autenticação do Google (Google Auth Platform), registre o aplicativo:

| Campo | Valor |
|---|---|
| Nome | RetailSense piloto, ou outro que as pessoas reconheçam |
| E-mail de suporte e contato | Um e-mail seu. O de suporte aparece para quem entra |
| Público | **Externo**. "Interno" exige uma organização do Google Cloud |
| Situação | **Teste**. Não é preciso publicar |

Não escolha o tipo pessoal, se ele aparecer: só a conta que criou o aplicativo entraria, e a escolha não pode ser desfeita.

Não acrescente escopos. O RetailSense pede só `openid`, `profile` e `email`. Nenhuma API do Google precisa ser ativada. A documentação consultada não pede cartão para o login; se a tela pedir cobrança, pare e confira.

## 2. Criar o cliente
Em **Clientes**, crie um cliente do tipo **Aplicativo da Web**:

| Campo | Valor |
|---|---|
| Origens JavaScript | Deixe vazio |
| URI de redirecionamento | `http://127.0.0.1:5173/v1/auth/callback` |

O endereço precisa ser idêntico ao que `python -m acesso conferir` mostra. O Google aceita `http` só em endereço local. Uma mudança pode levar de 5 minutos a algumas horas para valer.

Ao criar, o Google mostra o **ID do cliente** e a **chave secreta**. A chave aparece inteira **uma única vez**.

- Guarde-a em um cofre de senhas, nunca na pasta do projeto, em e-mail ou em mensagem. Se baixar o arquivo JSON, apague-o depois de guardar a chave.
- Se a chave vazar, crie outra no mesmo cliente, troque-a na máquina e desative a antiga.
- Um cliente sem uso por 6 meses é apagado pelo Google, com aviso 30 dias antes.

## 3. Configurar a máquina
Com as variáveis do modo piloto de [operations.md](operations.md), troque as do provedor falso:

```powershell
$env:OIDC_EMISSOR="https://accounts.google.com"
$env:OIDC_CLIENTE="ID-DO-CLIENTE.apps.googleusercontent.com"
$s = Read-Host 'Chave secreta do Google' -AsSecureString
$env:OIDC_SEGREDO = [Net.NetworkCredential]::new('', $s).Password
Remove-Item Env:RETAIL_PROVEDOR_TESTE -ErrorAction SilentlyContinue
$env:RETAIL_DB="$HOME\retail-piloto\piloto-google.sqlite"
```

- O emissor não tem barra no fim. Outra forma é recusada ao iniciar.
- A chave digitada assim não fica no histórico e vale só para aquele terminal.
- Use um **banco novo**. Pessoas que entraram com o provedor falso não viram contas do Google.

## 4. Conferir e entrar
```powershell
.\.venv\Scripts\python.exe -m acesso conferir
.\.venv\Scripts\python.exe -m acesso conferir --provedor
```
O primeiro só lê a configuração e nunca mostra a chave. O segundo consulta o Google pela internet e confirma o emissor e as chaves de assinatura. Ele não testa o ID do cliente nem a chave secreta: isso só o primeiro login confirma.

Depois, inicie a API e o frontend, entre em http://127.0.0.1:5173/?modo=acesso e crie o primeiro administrador pelo comando `acesso vincular`.

## 5. Dar acesso às pessoas
1. Combine antes, por outro meio, qual e-mail a pessoa vai usar.
2. Peça que ela ative a verificação em duas etapas na conta Google. O RetailSense não consegue conferir se está ativa.
3. A pessoa entra uma vez e aparece sem acesso.
4. Compare o **e-mail** com o combinado e só então crie o vínculo. O nome não serve de prova: cada um escolhe o seu.

Se a tela mostrar "sem e-mail", o Google não o declarou verificado. Não crie o vínculo.

## O que muda em relação ao provedor falso
| Assunto | Comportamento |
|---|---|
| Código da pessoa | Um código do Google, único e nunca reutilizado. Trocar o e-mail da conta não muda a pessoa |
| Conta perdida ou invadida | Retire o vínculo: vale na chamada seguinte. Não há empresa que bloqueie a conta por você |
| Sair | Encerra a sessão no RetailSense, não na conta Google |
| Sem internet | Ninguém entra. Sessões abertas seguem até expirar |
| Aprovações | Só valem sem `RETAIL_PROVEDOR_TESTE`, com o provedor real |

## Quem faz o quê
| Passo | Responsável |
|---|---|
| 1 e 2, no Google | O dono da conta responsável pelo aplicativo |
| 3 e 4, na máquina | Quem opera o piloto |
| 5, vínculos | Administrador da loja |
| Primeira conexão real (`--provedor` ou login) | Só depois de autorização explícita: é a primeira ligação do RetailSense com um serviço externo |

## Fontes
Documentação pública do Google lida em 21/12/2026. Os nomes dos menus podem variar.
- [OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect)
- [Público do aplicativo](https://support.google.com/cloud/answer/15549945)
- [Clientes OAuth](https://support.google.com/cloud/answer/15549257)
