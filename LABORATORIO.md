# Bronk’s IA • RetailSense
[Novo na v0.2 — piloto de fusão e permanência](docs/piloto.md). Execute também `python shadow_demo.py`. As análises são independentes do carrinho.

Laboratório v0.2 para testar carrinho sem caixa e análise de retiradas na prateleira. Nome provisório. Dados inteiramente sintéticos. Sem cobrança, vídeo, cadastro ou serviços pagos.

## Execução local
Na pasta que contém app.py, com Python 3.12 e ambiente virtual ativo, execute

```bash
python -m pip install -r requirements.txt
python -m unittest -v
python demo.py
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Abra http://127.0.0.1:8000/docs e siga [o exemplo](docs/api.md). A demonstração usa banco temporário independente. A API começa vazia e usa demo.sqlite. As chaves são públicas e servem só para simulação local.

A demonstração produz 20 visitas com retirada de café, 12 devoluções e 8 carrinhos finais com café. Os 40% medem conversão simulada entre sessões com retirada. Esse número foi definido pelo cenário e não estima comportamento do mercado.

[Guia de desenvolvimento](START.md) · [Índice](docs/INDEX.md) · [Comparação com a SuperCana](docs/origem.md) · [Resultados](evidence/tests.txt)
