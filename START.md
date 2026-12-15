# Comece aqui
1. Extraia o ZIP inteiro em uma pasta de trabalho. No Antigravity, abra a pasta RetailSense-Antigravity que contém app.py, AGENTS.md e .agents. Evite abrir apenas docs ou o arquivo compactado.
2. Abra PROMPT_INICIAL.txt e cole seu conteúdo na conversa do agente. Caso o editor não mostre pastas ocultas, os documentos de entrada continuam disponíveis na raiz. Use o índice em docs/INDEX.md para apontar explicitamente os arquivos ao agente.
3. Para conferir a base antes de programar, use Python 3.12 no terminal da raiz. A primeira instalação depende de acesso ao repositório de pacotes. Nenhum serviço de IA é necessário para rodar os exemplos.

## Windows • PowerShell
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe replay_twin.py
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

## Linux ou macOS
```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -v
.venv/bin/python replay_twin.py
.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

O servidor mantém o terminal ocupado. Abra http://127.0.0.1:8000/docs para testar a API. Ctrl+C encerra o servidor. O caminho / não serve o painel. O exemplo em docs/api.md usa chaves públicas exclusivas do laboratório. O replay usa TestClient com banco temporário e não preenche o servidor. Não é necessário manter o Uvicorn ativo para rodar os testes.

## Conferência
Espere 17 testes aprovados antes das alterações. No replay, o total final é 2990 centavos e o saldo de arroz é 11. O comando demo.py representa outra amostra, de 20 visitas. shadow_demo.py produz quatro exemplos de fusão. Não combine as amostras em um indicador.
Se faltar uma biblioteca, confirme que o executável é o do ambiente virtual. Se a porta estiver ocupada, escolha outra e ajuste o proxy local do frontend. Não apague um banco existente para contornar erro de sequência. Use outro identificador de sessão ou RETAIL_DB em um novo caminho.

O projeto inclui instruções locais em .agents/rules e .agents/skills. Consulte [descoberta de configurações](https://antigravity.google/docs/customization-discovery/) e [skills](https://antigravity.google/docs/skills/) para diferenças entre instalações. Não é preciso cadastrar token, instalar plugin de terceiros ou configurar MCP para a primeira entrega.
