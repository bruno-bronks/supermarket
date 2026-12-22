# Critérios de qualidade da bancada • rascunho
Os critérios são fixados **antes** do dia de teste. Mudar um depois de ver o resultado invalida o ensaio.

Esta aprovação vale só para fazer o ensaio. Ela não aprova o resultado nem o uso em loja.

## O que será medido
| Medida | O que significa | Limite |
|---|---|---|
| Erro silencioso | O sistema decidiu sozinho e errou pessoa, produto, ação ou quantidade | [PREENCHER: taxa máxima, medida pelo limite superior de 95%] |
| Taxa de revisão | Parte das ações que o sistema deixou para uma pessoa | [PREENCHER: taxa máxima] |
| Não detectada | Ação anotada sem nenhuma leitura | [PREENCHER: taxa máxima] |
| Concordância dos anotadores | Parte das ações que os dois registraram igual, antes da terceira pessoa | [PREENCHER: mínimo] |
| Erro da balança | Diferença para o peso padrão | Até 5 g |
| Atraso entre balança e câmera | Diferença entre os dois sinais | Até 500 ms |
| Pessoa ao lado não vista (q) | Com outra pessoa anotada e a câmera contando uma no instante, quantas vezes a janela também não a viu | Só relatado, por tamanho de janela |
| Pessoa de passagem (f) | Sem outra pessoa anotada, quantas vezes a janela viu alguém | Só relatado, por tamanho de janela |

Toda taxa sai com contagem, total e intervalo de 95%. O resultado de cada situação é mostrado separado: uma média boa não esconde uma situação ruim.

## Quanto o ensaio pode provar
| Repetições de uma situação, sem nenhum erro | O que se pode afirmar, com 95% de confiança |
|---|---|
| 30 | Erro de até cerca de 10% |
| 60, o proposto | Erro de até cerca de 5% |
| 300 | Erro de até cerca de 1% |

Com 60 repetições, um limite abaixo de 5% **não pode ser demonstrado**. Se o limite escolhido for menor, aumente as repetições.

As repetições são feitas por poucas pessoas e não são totalmente independentes. Os intervalos podem ser estreitos demais.

## Regras do ensaio
1. Campanha, regra e roteiro congelados antes do dia de teste. O sistema guarda o hash da campanha, da regra e do documento.
2. Dados do dia de calibração não entram no resultado.
3. Anotação conciliada antes da previsão. O programa recusa a ordem contrária.
4. Uma só avaliação por versão da regra. Se a regra mudar, é preciso outro dia de teste.
5. Todo período de falha e toda repetição excluída aparecem no relatório, com o motivo.
6. Se a concordância ficar abaixo do mínimo, o ensaio não mede a regra e precisa ser refeito.

## O que o ensaio não mede
- Reconhecimento do produto sem marcador impresso.
- Acompanhamento de pessoas sem pulseira.
- Pessoa sem pulseira ao lado da gôndola: a câmera não a conta.
- Loja cheia, reposição, temperatura e iluminação reais.
- Ações que os dois anotadores deixaram de ver.

Responsável pelos critérios: [PREENCHER: nome]. Participou da escrita da regra? [PREENCHER: sim ou não].
