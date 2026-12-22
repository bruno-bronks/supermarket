# Documentos da bancada
**São rascunhos, não aprovados.** Três precisam de decisão antes de qualquer ensaio com pessoas:

| Documento | Quem decide | Precisa antes |
|---|---|---|
| [bancada-operacao.md](bancada-operacao.md) | Aprovador de operação | Local, responsável e datas |
| [bancada-privacidade.md](bancada-privacidade.md) | Aprovador de privacidade | Revisão jurídica e do encarregado |
| [bancada-qualidade.md](bancada-qualidade.md) | Aprovador de qualidade, de preferência alguém que não escreveu a regra | Taxas máximas aceitas |

O equipamento a escolher e cotar está em [especificacao-equipamentos.md](especificacao-equipamentos.md).

## Como preencher
1. Copie os três arquivos para a pasta de `RETAIL_DOCUMENTOS`, **fora deste projeto**. O repositório é público: não preencha nomes aqui.
2. Troque cada `[PREENCHER: ...]`. Enquanto restar um, o sistema recusa a aprovação.
3. Coloque na mesma pasta o `campanha.json` criado por `python -m simulator.bancada calibrar`.
4. Cada aprovador lê e decide na tela de acesso. Mudar um documento, a campanha ou a regra exige decidir de novo.
