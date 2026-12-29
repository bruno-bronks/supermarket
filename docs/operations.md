# Operação
Para reiniciar o laboratório, pare o servidor e use RETAIL_DB apontando para um arquivo novo. Para restaurar, copie o banco com o servidor parado, abra a cópia em caminho isolado e compare os saldos de sessões conhecidas e os agregados. Não substitua o original antes da validação.

Em divergência de saldo interrompa o uso da projeção afetada, preserve a trilha, reproduza a sequência e confira versão de catálogo e regra. Nunca edite o histórico para ocultar anomalias. Em indisponibilidade no futuro piloto, encaminhe a atendimento convencional.

CI fornecida para testes e demo. Evolução prevista: Ruff, mypy, cobertura, análise estática, dependências, segredos, SBOM, imagem sem root, assinatura, homologação e aprovação humana. Instrumentar p95, fila pendente, conflitos e reenvios com OpenTelemetry. Não usar sessão como etiqueta de métrica.

## Modo piloto
Só nesta máquina. Banco e documentos ficam fora da pasta do projeto. Para experimentar com o provedor falso, use três terminais na raiz:

```powershell
.\.venv\Scripts\python.exe -m simulator.provedor_falso --porta 9000
```
```powershell
New-Item -ItemType Directory -Force "$HOME\retail-piloto\docs"
$env:PYTHONUTF8=1
$env:RETAIL_MODO="piloto"
$env:RETAIL_DB="$HOME\retail-piloto\piloto.sqlite"
$env:RETAIL_DOCUMENTOS="$HOME\retail-piloto\docs"
$env:RETAIL_ORIGEM="http://127.0.0.1:5173"
$env:OIDC_EMISSOR="http://127.0.0.1:9000"
$env:OIDC_CLIENTE="retail-teste"
$env:RETAIL_PROVEDOR_TESTE="1"
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```
```powershell
cd web; npm run dev
```
Abra http://127.0.0.1:5173/?modo=acesso, entre e anote o código da pessoa. O primeiro administrador é criado na máquina, em um terminal com as mesmas variáveis:

```powershell
.\.venv\Scripts\python.exe -m acesso listar
.\.venv\Scripts\python.exe -m acesso vincular p-CODIGO rio administrador
.\.venv\Scripts\python.exe -m aprovacoes rio bancada
```
`acesso excluir` apaga nome, e-mail e acesso de uma pessoa; o histórico fica só com o código. `aprovacoes` apenas confere se o escopo está liberado. Para liberar a bancada, a pasta de documentos também precisa de um `campanha.json` real e válido.

O provedor escolhido é o Google: siga [login-google.md](login-google.md). Para uma empresa com Microsoft Entra, há [login-microsoft.md](login-microsoft.md). `python -m acesso conferir` mostra o que falta, sem revelar o segredo. Nunca grave o segredo na pasta do projeto.

## PostgreSQL, opcional
O laboratório e a bancada usam SQLite e não precisam disto. O PostgreSQL será exigido só no piloto em loja (S7C). Contrato em [15-contrato-postgresql.md](twin/15-contrato-postgresql.md).

**1. Ligar o banco.** Com o Docker Desktop aberto. Se a porta 55432 estiver ocupada, troque o primeiro número aqui e em `RETAIL_PG`.

```powershell
$s = Read-Host 'Senha nova da conta administradora' -AsSecureString
$env:POSTGRES_PASSWORD = [Net.NetworkCredential]::new('', $s).Password
docker run -d --name retail-pg -p 127.0.0.1:55432:5432 -e POSTGRES_PASSWORD -v retail-pg:/var/lib/postgresql postgres:18.7-alpine
```

**2. Criar contas e tabelas.** `preparar` pergunta duas senhas novas, a do dono e a da API. Guarde as três em um cofre de senhas.

```powershell
$env:RETAIL_MODO="laboratorio"   # ou piloto; fica gravado no banco e não muda
Remove-Item Env:RETAIL_DB -ErrorAction SilentlyContinue
$env:PGPASSWORD = $env:POSTGRES_PASSWORD
$env:RETAIL_PG="host=127.0.0.1 port=55432 dbname=retail user=postgres"
.\.venv\Scripts\python.exe -m banco preparar
Remove-Item Env:POSTGRES_PASSWORD

$s = Read-Host 'Senha de retail_dono' -AsSecureString
$env:PGPASSWORD = [Net.NetworkCredential]::new('', $s).Password
$env:RETAIL_PG="host=127.0.0.1 port=55432 dbname=retail user=retail_dono"
.\.venv\Scripts\python.exe -m banco migrar
```

**3. Iniciar a API**, em outro terminal, só com a senha da API.

```powershell
$s = Read-Host 'Senha de retail_api' -AsSecureString
$env:PGPASSWORD = [Net.NetworkCredential]::new('', $s).Password
$env:RETAIL_PG="host=127.0.0.1 port=55432 dbname=retail user=retail_api"
.\.venv\Scripts\python.exe -m banco conferir
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```
No modo `piloto`, use as demais variáveis da seção anterior, sem `RETAIL_DB`. Para diagnóstico, `$env:RETAIL_ATALHO="0"` faz a API reconstruir cada execução do banco a cada pedido, como antes de 21/12/2026; o resultado é o mesmo, só mais lento. Os comandos `acesso listar`, `vincular`, `retirar` e `excluir` usam a conta `retail_dono`; `aprovacoes`, a `retail_api`.

**Atualizar o programa.** Pare a API, faça uma cópia, execute `banco migrar` e inicie de novo. A API recusa tabelas de outra versão.

**Copiar e restaurar.** Grave o arquivo dentro do contêiner e depois traga: o `>` do PowerShell altera o conteúdo. No modo `piloto`, a cópia tem nomes e e-mails e fica fora da pasta do projeto.

```powershell
docker exec retail-pg pg_dump -U postgres -Fc -f /tmp/retail.dump retail
docker cp retail-pg:/tmp/retail.dump "$HOME\retail-piloto\retail.dump"
```
Para restaurar, execute `banco preparar` com outro `dbname`, e então:

```powershell
docker cp "$HOME\retail-piloto\retail.dump" retail-pg:/tmp/retail.dump
docker exec retail-pg pg_restore -U postgres --exit-on-error --single-transaction -d retail_restaurado /tmp/retail.dump
```

**Testes.** Use um contêiner só para isso: eles trocam as senhas das contas e apagam bancos `rt_*`.

```powershell
$env:POSTGRES_PASSWORD = [guid]::NewGuid().ToString()
docker run -d --name retail-pg-teste -p 127.0.0.1:55433:5432 -e POSTGRES_PASSWORD --tmpfs /var/lib/postgresql postgres:18.7-alpine
$env:RETAIL_TESTE_PG="host=127.0.0.1 port=55433 dbname=postgres user=postgres"
$env:RETAIL_TESTE_PG_SENHA=$env:POSTGRES_PASSWORD
$env:RETAIL_TESTE_PG_PROGRAMAS="docker exec -i retail-pg-teste"
.\.venv\Scripts\python.exe -m unittest test_banco test_retail test_runs test_ops test_assistant test_simulator test_twin test_acesso
```

## Bancada com equipamento simulado
Na raiz. O nome `ensaio` cria uma pasta em `simulator/saida/`, que não vai para o Git.

```powershell
$env:PYTHONUTF8=1
.\.venv\Scripts\python.exe -m simulator.bancada capturar ensaio --equipamento simulado --falha troca --anotadores
.\.venv\Scripts\python.exe -m simulator.bancada conciliar ensaio
.\.venv\Scripts\python.exe -m simulator.bancada resolver ensaio CODIGO --escolha 1
.\.venv\Scripts\python.exe -m simulator.bancada prever ensaio --regra nova
.\.venv\Scripts\python.exe -m simulator.bancada avaliar ensaio
```
Repita `resolver` para cada divergência listada. Defeitos disponíveis: `nenhuma`, `camera`, `balanca`, `troca`, `saida` e `deriva`.

Com `troca`, o mesmo par pode trocar de novo antes de sair. Essa troca que se desfaz passa pela saída sem ser vista, e a retirada feita entre as duas trocas pode ir para quem é dono da pulseira: é um limite conhecido, não um defeito da regra (contrato 24). Para separar esses erros numa avaliação, `equipamentos.trocas(semente, visitas)` refaz as trocas da simulação, e `equipamentos.entre_trocas` diz se uma retirada errada caiu entre duas trocas do mesmo par. As duas usam a verdade da simulação: servem só para roteiros de avaliação, nunca para a previsão. O exemplo está em `evidence/s7/troca-desfeita/conferir.py`.

Para ver a tela de um anotador, use `anotar teste --anotador 1` e abra http://127.0.0.1:8010. Para criar uma campanha com embalagens pesadas à mão, veja `calibrar --help`; o arquivo precisa ficar fora do projeto.

### Rodadas longas
Avaliações, `ensaios` e a regressão completa levam horas. Para o Windows não entrar em espera no meio, rode pelo `acordado.py`:

```powershell
.\.venv\Scripts\python.exe acordado.py -- .\.venv\Scripts\python.exe -m unittest discover -p "test_*.py"
```
O pedido vale só enquanto o comando roda, e o código de saída é o do comando. A tela fica ligada, porque nos computadores com espera moderna a espera começa quando ela apaga. A configuração de energia não muda, e fechar a tampa ou mandar suspender continua funcionando. Fora do Windows, o comando roda sem pedido.

### Leitor de marcadores
Precisa da dependência só da bancada, que a API não usa:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-bancada.txt
.\.venv\Scripts\python.exe -m simulator.bancada marcadores ensaio --pasta marcadores
.\.venv\Scripts\python.exe -m simulator.bancada marcadores ficha --pasta ficha --embalagens 200
```
`ensaio` gera imagens sintéticas e grava `marcadores.md` e `marcadores.json`; nenhuma câmera é ligada. `ficha` grava as folhas para imprimir em 300 dpi, sem ajustar à página, a `tabela.json` e, sem `--vista`, a vista fictícia do ensaio. Com `--campanha`, usa os marcadores da campanha e confere a tabela. Uma tabela existente não é sobrescrita: reimprimir trocaria os números.

### Câmera virtual
Com a mesma dependência, `capturar` passa cada quadro do simulador por imagem sintética e pelo leitor. Para comparar duas câmeras, capture com a mesma semente em pastas diferentes e siga o fluxo acima em cada uma:

```powershell
.\.venv\Scripts\python.exe -m simulator.bancada capturar boa --equipamento simulado --camera virtual --anotadores
.\.venv\Scripts\python.exe -m simulator.bancada capturar ruim --equipamento simulado --camera virtual --lado-pulseira 10 --lado-embalagem 12 --anotadores
```
Opções: `--resolucao` (`1080p` ou `4K`), `--exposicao` em ms, `--lado-pulseira` e `--lado-embalagem` em mm. O padrão é 1080p, sem borrão, 40 e 50 mm. `captura.json` traz a seção `camera`, com quanto a leitura difere da cena, e `avaliar` a mostra na origem. Sem `--camera virtual`, os arquivos são os mesmos de antes.

Com a regra nova (1.5.0), `avaliar` também mostra quantos gestos ficaram sem pulseira com a câmera ligada e quantas hipóteses foram à revisão por `câmera perdendo pulseiras`. Se esse motivo aparecer na bancada, a câmera ou os marcadores precisam de ajuste antes de seguir: enquanto ele durar, a bancada não atribui retiradas. Na 1.5.0, um único gesto sem pulseira nos 10 min anteriores já basta, quando há até 49 observações nesse intervalo, inclusive no começo da sessão. Para comparar com a regra anterior, que só age depois de 8 observações, use `prever --regra 1.4.0`; com o limite de 5%, `prever --regra 1.3.0`.

Para imagens menos ideais (contrato 21), acrescente `--condicoes sala` ou `--condicoes dificil` à captura com câmera virtual. `--condicoes dificil-luz`, `dificil-sombra`, `dificil-mao`, `dificil-reflexo`, `dificil-impressao`, `dificil-ruido` ou `dificil-lente` aplica só uma condição. Com imperfeições, a captura leva alguns minutos a mais. `captura.json` e `avaliar` mostram o perfil e os códigos lidos que não estavam na cena. A leitura por tamanho com cada perfil sai de `python -m simulator.bancada marcadores ensaio --pasta leitura --condicoes ideal,sala,dificil`, que grava só `condicoes.json` e `condicoes.md`. Os perfis são escolhas, não medidas de uma sala real.
