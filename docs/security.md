# Fronteiras de confiança
| Risco | Controle local | Antes do piloto |
|---|---|---|
| Troca de loja | Perfil predefinido e filtro antes do cálculo | Substituir chaves públicas por OIDC, vínculo verificado pelo servidor, RLS e testes de isolamento no banco |
| Evento forjado | Validação estrutural, sequência e idempotência | Identidade por dispositivo, assinatura, controle de relógio e revogação |
| Revisor indevido | Papel específico | Autenticação individual, justificativa e auditoria protegida |
| Exposição de imagens | Sem mídia no contrato | Avaliar finalidade, acesso, necessidade, retenção e descarte antes de qualquer captura |
| Texto malicioso no catálogo | SKU enumerado, sem LLM. O assistente trata a pergunta como dado e só tem ferramentas de leitura | Conteúdo sem autoridade e ferramentas somente de leitura |
| Sobrecarga | Limites básicos de campos | Limitar requisições e corpo, paginar agregados e testar saturação |

Qualquer pessoa com acesso à API local pode escolher os perfis de demonstração. Não expor em rede. SQLite pode ser alterado fora da aplicação. Não há garantia de auditoria inviolável.
