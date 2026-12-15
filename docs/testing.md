# Testes e critérios
A suíte unittest usa FastAPI TestClient e SQLite temporário. Ver evidence/tests.txt. O teste de contrato detecta divergência com os arquivos exportados, sem provar compatibilidade com consumidores externos. Próximas alterações devem começar por cenário que falha, correção mínima e refatoração.

Metas propostas da SuperCana para uma futura liberação: todos os cenários obrigatórios aprovados, cobertura de linhas geral ≥90% e crítica ≥95%, mutação ≥80% no núcleo e zero vulnerabilidades altas ou críticas sem tratamento. Não foram medidas nesta entrega. Acrescentar Hypothesis para sequências, testes simultâneos de reenvio, restauração, falha de energia e contrato com consumidor real. Versionar dados de validação e separar teste físico do simulado.
