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
`acesso excluir` apaga nome, e-mail e acesso de uma pessoa; o histórico fica só com o código. `aprovacoes` apenas confere se o escopo está liberado.

Com provedor real, registre o aplicativo nele com o retorno `RETAIL_ORIGEM` + `/v1/auth/callback`, remova `RETAIL_PROVEDOR_TESTE`, use um banco novo e informe `OIDC_SEGREDO` só como variável de ambiente. Nunca grave o segredo na pasta do projeto. No Microsoft Entra, use o emissor da sua organização, e não `common`.
