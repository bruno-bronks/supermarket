# Três grafos previstos
1. Código — imports e chamadas de app, domain e insights. Validar identidade, licença, versão, telemetria e acesso do Graphify antes de indexar. Nenhuma instalação realizada.
2. Domínio — Loja contém Gôndola, Gôndola expõe SKU, Evento referencia SKU e Revisão resolve Evento. Cada relação leva loja, versão e origem. Uma devolução não cria aresta causal com preço.
3. Execução — LangGraph opcional para consultas analíticas com autorização, recuperação, verificação e aprovação. A máquina de estados de compra continua independente.

Experimento GraphRAG sugerido para investigar exposição por gôndola. Filtrar loja antes da expansão, limitar a dois saltos e vinte evidências. Comparar com SQL em casos com ciclo, SKU ambíguo, loja diferente e evidência ausente. Adotar apenas se melhorar respostas verificáveis.
