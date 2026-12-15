# 08 • Plano de validação e operação
## Evidência mínima por entrega
Registrar data, versão, ambiente, requisito, comando, resultado esperado e observado, falhas, correção, artefato e pendência. Não registrar dados pessoais. Guardar capturas com cenário e instante da tela. O arquivo evidence/antigravity-tests.txt cobre Python. O workflow entregue executa os testes Python e demo.py. Incluir CI do frontend a partir de S1.

| Ensaio | Procedimento | Resultado |
|---|---|---|
| Regressão | python -m unittest -v | Sem regressões. Referência inicial com 17 testes |
| Estado | Pausar no café e arrastar até a devolução | R$ 24,90 passa para R$ 0,00 sem comando |
| Replay reverso | Voltar de 27,5 para 5 s | Arroz 12, café 19, total 2490 e visita ativa |
| Rede | Bloquear API em modo replay | Cena local segue íntegra |
| Conexão | Perder retorno após gravar e reenviar mesmo ID | Nenhuma unidade duplicada |
| Revisão | Simular visão e balança divergentes | Saldo mantido, saída rejeitada até decisão |
| Concorrência | Duas visitas tentam pegar a última unidade | Apenas uma reserva confirmada, outra em revisão |
| Acessibilidade | Desligar WebGL e usar teclado | Tabela, seleção e controles utilizáveis |
| Isolamento | Consultar sessão da loja rio pelo perfil sul | Sem dados da outra loja |
| Restauração | Restaurar cópia em destino separado | Eventos, preços e saldos equivalentes |

Metas propostas para S1 — em equipamento documentado, medir após aquecimento por 60 s, inclusive reinícios. Almejar pelo menos 30 FPS no cenário inicial, registrar tempo de quadro p95, quantidade de objetos e uso de memória após dez reinícios. Verificar 1440 × 900 e 390 × 844. As metas não constituem resultados medidos.

## Da bancada à operação
Manter contadores de eventos aceitos, duplicados, rejeitados, atraso de ingestão, percentual revisado e idade da fila. Correlacionar traces por requisição. Evitar IDs de visitas em etiquetas de métricas. No piloto definir disponibilidade, retenção, RPO e RTO com o operador. Antes de dados reais, definir finalidade, minimização, responsáveis, controle de acesso, prazo de descarte e tratamento de solicitações dos titulares.

Se o saldo divergir, congelar a projeção impactada, preservar evidência, registrar versão do catálogo, reprocessar em cópia e reconciliar com conferente. Se a visão falhar, marcar zona degradada. Se o dispositivo ficar offline, registrar última leitura e usar fila durável no futuro adaptador. Se o pagamento futuro ficar incerto, consultar o provedor antes de repetir e oferecer atendimento. Nenhum incidente deve impedir a saída física.

## Portões de entrega
Para S1, executar em web/ os scripts de teste, typecheck e build definidos no package.json, além da suíte Python na raiz. Avaliar dependências, arquivos sensíveis e licenças de ativos. Para promoção futura, adicionar análise estática, verificação de dependências, SBOM, build reproduzível, homologação e plano de reversão. Não considerar a presença de um arquivo de workflow como execução remota.
