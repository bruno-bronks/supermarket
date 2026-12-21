# Login com Microsoft Entra
> Alternativa. Desde 21/12/2026, o provedor escolhido é o [Google](login-google.md). Use esta página se uma empresa com Microsoft Entra adotar o piloto.

Passo a passo para trocar o provedor falso pelo login da empresa. Quem faz o registro precisa de acesso administrativo ao Microsoft Entra da organização. Nenhum valor desta página vai para o repositório, que é público.

O RetailSense só recebe do Microsoft **quem é a pessoa**. Loja e papel continuam definidos aqui, pelo vínculo (D37). Entrar com uma conta da empresa, sem vínculo, não dá acesso a nada.

## 1. Registrar o aplicativo
No centro de administração do Microsoft Entra, abra **Registros de aplicativo** e escolha **Novo registro**.

| Campo | Valor |
|---|---|
| Nome | RetailSense piloto, ou outro que a equipe reconheça |
| Tipos de conta | Somente contas deste diretório organizacional (um locatário) |
| URI de redirecionamento | Plataforma **Web**, endereço `http://127.0.0.1:5173/v1/auth/callback` |

O endereço precisa ser idêntico ao que `python -m acesso conferir` mostra. O Entra só aceita `http` em endereço local. Se o portal recusar `127.0.0.1`, use `http://localhost:5173/v1/auth/callback` e defina `RETAIL_ORIGEM=http://localhost:5173`.

Na página do aplicativo, anote dois valores: o **ID do aplicativo (cliente)** e o **ID do diretório (locatário)**. Eles não são secretos, mas também não vão para o repositório.

## 2. Criar o segredo
Em **Certificados e segredos**, crie um **novo segredo do cliente**, com validade curta, como 6 meses. Copie a coluna **Valor**, e não a "ID do segredo". O valor aparece uma única vez.

- Guarde-o em um cofre de senhas, nunca em arquivo da pasta do projeto, e-mail ou mensagem.
- Anote quando ele vence. Vencido, ninguém entra, e as sessões abertas acabam em até 8 horas.
- Se o segredo vazar, apague-o no portal e crie outro.

## 3. Limitar quem pode entrar
Em **Aplicativos empresariais**, abra o mesmo aplicativo:
1. Em **Propriedades**, ative **Atribuição obrigatória**.
2. Em **Usuários e grupos**, adicione só quem participa do piloto.

Assim, as outras contas da empresa são barradas no próprio Microsoft, antes de chegar ao RetailSense.

Permissões: o aplicativo usa só `openid`, `profile` e `email`, que servem para identificar a pessoa. Não acrescente permissões ao Microsoft Graph. Se o portal pedir consentimento do administrador, conceda apenas essas três.

## 4. Configurar a máquina
Com as variáveis do modo piloto de [operations.md](operations.md), troque as do provedor falso:

```powershell
$env:OIDC_EMISSOR="https://login.microsoftonline.com/ID-DO-LOCATARIO/v2.0"
$env:OIDC_CLIENTE="ID-DO-APLICATIVO"
$s = Read-Host 'Segredo do Microsoft' -AsSecureString
$env:OIDC_SEGREDO = [Net.NetworkCredential]::new('', $s).Password
Remove-Item Env:RETAIL_PROVEDOR_TESTE -ErrorAction SilentlyContinue
$env:RETAIL_DB="$HOME\retail-piloto\piloto-microsoft.sqlite"
```

- Use o ID numérico do locatário. `common`, `organizations` ou o nome do domínio são recusados, porque o token traria outro emissor e o login falharia sempre.
- O segredo digitado assim não fica no histórico do terminal. Ele vale só para aquele terminal.
- Use um **banco novo**. Pessoas que entraram com o provedor falso não viram contas do Microsoft.

## 5. Conferir e entrar
```powershell
.\.venv\Scripts\python.exe -m acesso conferir
.\.venv\Scripts\python.exe -m acesso conferir --provedor
```
O primeiro só lê a configuração e nunca mostra o segredo. O segundo consulta o Microsoft pela internet e confirma o emissor e as chaves de assinatura. Ele termina em "Pronto" quando não há pendência.

Depois, inicie a API e o frontend, entre em http://127.0.0.1:5173/?modo=acesso e crie o primeiro administrador pelo comando `acesso vincular`.

## O que muda em relação ao provedor falso
| Assunto | Comportamento |
|---|---|
| Código da pessoa | O Microsoft dá a cada pessoa um código próprio deste aplicativo. Apagar o registro e criar outro muda todos os códigos, e os vínculos precisam ser refeitos |
| E-mail | Pode não vir. Nesse caso, a tela mostra o nome de usuário da conta, que serve só para reconhecer a pessoa e nunca para dar acesso |
| Sair | Encerra a sessão no RetailSense, não na conta Microsoft |
| Sem internet | Ninguém entra. Sessões abertas seguem até expirar |
| Aprovações | Só valem sem `RETAIL_PROVEDOR_TESTE`, com o provedor real |

## Quem faz o quê
| Passo | Responsável |
|---|---|
| 1 a 3, no portal do Microsoft | Administrador do Microsoft Entra da empresa |
| 4 e 5, na máquina | Quem opera o piloto |
| Primeiro login real e conferência | Só depois de autorização explícita: é a primeira conexão do RetailSense com um serviço externo |
