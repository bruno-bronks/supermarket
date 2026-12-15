# Dados e proveniência
events armazena loja, id, sessão, sequência, JSON normalizado, papel e horário de ingestão UTC. A chave alternativa é loja + sessão + sequência. O timestamp local não representa o instante físico. A sessão é opaca e deve ser nova por visita. O SKU já vem atribuído. Os sinais representam ações inferidas, sem pesos brutos ou imagens.

A tabela catalogs guarda uma cópia dos preços em centavos na abertura, na mesma transação. Sessões antigas sem catálogo bloqueiam a leitura até conferência. Nunca preencher com preços atuais por inferência.

No piloto acrescentar versão de modelo, versão do catálogo e planograma, dispositivo, horário da captura com desvio medido, unidade física, referência de evidência e política de descarte. Separar identidade do revisor de dados de marketing. A projeção deve poder ser reconstruída com a mesma versão da regra.
