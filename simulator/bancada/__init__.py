"""Bancada virtual (S5): gera observações, prevê e avalia em arquivos. Contrato em docs/twin/11-contrato-s5.md.

Nada aqui escreve na API ou no banco. Nenhuma hipótese vira carrinho, estoque ou cobrança."""
VERSAO='1.10.0'   # 1.3.0: contagem de pessoas na janela e outra pessoa na anotação; 1.4.0: regra 1.3.0, freio da câmera; 1.5.0: regra 1.4.0; 1.6.0: regra 1.5.0; 1.7.0: trocas refeitas para a avaliação; 1.8.0: segunda câmera virtual; 1.9.0: regra 1.6.0, pessoas da câmera principal; 1.10.0: o que cada revisão evita, no relatório
