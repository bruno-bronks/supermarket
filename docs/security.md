# Fronteiras de confiança
| Risco | Controle local | Antes do piloto |
|---|---|---|
| Troca de loja | Perfil predefinido e filtro antes do cálculo. No modo piloto, login OIDC e vínculo verificado pelo servidor | Ligar o provedor real. RLS e testes de isolamento no banco |
| Evento forjado | Validação estrutural, sequência e idempotência | Identidade por dispositivo, assinatura, controle de relógio e revogação |
| Revisor indevido | Papel específico. No modo piloto, pessoa identificada por código em cada decisão | Auditoria protegida contra quem administra a máquina |
| Exposição de imagens | Sem mídia no contrato. A captura da bancada recebe só códigos e pesos, e recusa gravar na pasta do projeto | Avaliar finalidade, acesso, necessidade, retenção e descarte antes de qualquer captura |
| Texto malicioso no catálogo | SKU enumerado, sem LLM. O assistente trata a pergunta como dado e só tem ferramentas de leitura | Conteúdo sem autoridade e ferramentas somente de leitura |
| Sobrecarga | Limites básicos de campos | Limitar requisições e corpo, paginar agregados e testar saturação |

No modo laboratorio, qualquer pessoa com acesso à API local pode escolher os perfis de demonstração. Não expor em rede. SQLite pode ser alterado fora da aplicação. Não há garantia de auditoria inviolável.
