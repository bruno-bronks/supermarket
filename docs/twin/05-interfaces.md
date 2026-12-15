# 05 • Interfaces e experiência de uso
## S1 • Painel de reprodução
Desktop de referência 1440 × 900. Barra superior com marca Bronk’s IA, loja, modo e relógio. Cena ocupando aproximadamente dois terços da largura. Inspetor à direita, linha do tempo e eventos abaixo. Manter o valor atual visível ao selecionar uma zona. Em largura de 390 px, empilhar cena, controles, resumo e detalhe. Evitar rolagem horizontal do documento.

Componentes sugeridos — StoreScene, PlaybackBar, VisitCart, ShelfInspector, EventLog, AccessibleReplay. Usar fundo grafite #15171A, texto #F7F8FA, laranja #FF792F com texto escuro e realce de foco visível. Formatar BRL com Intl.NumberFormat e centavos inteiros. Toda cor de estado deve ter ícone e texto. Operar por teclado, manter ordem de foco, fornecer pausa e tabela de eventos quando WebGL falhar. Anunciar apenas transições relevantes em região acessível.

| Ação | Resultado | Caso de borda |
|---|---|---|
| Selecionar A ou B | Exibir SKU, saldo, mínimo e último movimento | Antes do primeiro movimento mostrar “sem movimentação” |
| Selecionar M | Exibir zona mista | Sem contagem, sem alerta de ruptura |
| Selecionar V01 | Exibir saldo por produto e linha temporal | Ocultar quantidade zero no carrinho, manter o histórico |
| Reiniciar | Posição inicial, total e seleção redefinidos | Sem requisição de escrita |
| Finalizar | Resumo da compra simulada e contagem de devoluções | Não exibir mensagem de pagamento real |

## Portais posteriores
| Tela | Entrada e tarefa | Ação permitida | Critério de aceite |
|---|---|---|---|
| Central de operações | Eventos recentes, estado dos sensores, filas | Filtrar loja, período e zona | Mostrar dados atrasados com hora da última leitura |
| Analytics | Sessões, SKU, visitas e períodos | Comparar amostras e exportar agregado | Exibir denominador e recusar divisão por zero |
| Revisão | Evidência, sequência e saldo anterior | Escolher pegar, devolver ou ignorar | Não resolver conflito duas vezes e registrar justificativa futura |
| Reposição | Saldo estimado e conferência | Reservar tarefa, contar e confirmar | Não elevar estoque antes da confirmação |
| Consumidor | QR fictício, cesta e resumo | Contestar item e pedir atendimento | Sem acesso a outras sessões |
| Administração | Empresas, lojas, dispositivos e perfis | Provisionar por escopo | Auditar alterações e negar leitura cruzada |
| Câmeras | Saúde do dispositivo e zona | Revisar calibração na bancada | Marcar indisponibilidade sem reproduzir imagem antiga como atual |

Mapa de calor futuro — escolher grade, janela e unidade em pessoa-segundos por célula. Unir intervalos sobrepostos da mesma visita antes de somar. Manter escala constante na comparação. O endpoint de zonas retorna agregados, insuficientes para inferir coordenadas. Se faltarem trajetórias, apresentar tabela por zona.
