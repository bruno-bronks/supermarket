# 11 • Contrato de S5
**Situação: aprovado e implementado em 16/12/2026** (ADR-015). Código em simulator/bancada/, testes em test_bancada.py e resultados em evidence/s5/ensaios.md. O diagnóstico anterior à entrega está em evidence/s5/lacunas.txt.

Requisito: S5 em 07-entregas.md, RF10 em requirements.md, ensaios em piloto.md, protocolo em science.md e canal de observação em 03-cena.md.

## Problema
O simulador atual envia a ação já interpretada, e a câmera nunca erra sozinha. Por isso, nada mede quanto a fusão de `shadow.py` acerta. Um diagnóstico com a regra atual mostrou:

| Caso | Resposta da fusão | Certo? |
|---|---|---|
| Arroz devolvido em A, câmera confunde com café | Hipótese: 2 cafés devolvidos | **Não.** 1 arroz e 2 cafés pesam 1000 g |
| Duas pessoas no alcance, câmera conta uma | Hipótese de 1 unidade | **Incerto.** Pode ser da outra pessoa |
| Os mesmos casos, câmera correta | Revisão | Sim |
| Balança com desvio padrão de 10 g, retirada de 1 café | 11,9% em revisão | Sim, mas com custo de revisão |

Os dois primeiros são os mais perigosos: erram sem avisar. S5 mede com que frequência isso acontece em condições conhecidas.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D15 | A bancada virtual roda em linha de comando, com arquivos, sem API e sem banco | Nenhuma hipótese pode virar carrinho, estoque ou cobrança |
| D16 | Três etapas separadas: gerar, prever e avaliar. A previsão recebe só as observações | A previsão não pode consultar a resposta. As mesmas etapas servirão à bancada real |
| D17 | `shadow.py` é medido como está. Nenhum limite é ajustado nesta entrega | Corrigir a regra com os mesmos dados que a avaliam esconderia o erro. A correção vira proposta separada |
| D18 | Sementes de ajuste e de avaliação são faixas distintas e fixas | science.md: separar ajuste e avaliação |
| D19 | Previsão e anotação são pareadas por zona e horário, nunca por um ID comum | Um ID compartilhado entregaria a resposta e não existirá na bancada real |
| D20 | Todo resultado mostra numerador, denominador e intervalo de 95% | science.md e dicionário de 06-inteligencia.md |
| D21 | Os parâmetros de erro são fictícios e aparecem no relatório | Simulação mede a regra sob hipóteses, não a qualidade de um equipamento |

## Etapas
```powershell
python -m simulator.bancada gerar   --cenario combinado --semente 1001 --visitas 1000 --saida pasta
python -m simulator.bancada prever  pasta
python -m simulator.bancada avaliar pasta
python -m simulator.bancada ensaios
```
| Arquivo | Conteúdo | Lido por |
|---|---|---|
| observacoes.jsonl | O que câmera e balança informaram | prever |
| previsoes.jsonl | Hipótese ou revisão, com motivos | avaliar |
| anotacao.jsonl | O que aconteceu: visita, produto, ação, unidades, zona e instante | avaliar |
| cenario.json | Semente, versão e parâmetros de erro | avaliar, só para o relatório |
| relatorio.json e relatorio.md | Matriz e indicadores | pessoas |

`ensaios` roda a tabela fixa e todos os cenários com as sementes de avaliação. Os arquivos ficam em `simulator/saida/`, ignorada pelo Git; só os relatórios finais vão para evidence/s5/. Observação e anotação terão schema em `contracts/bancada/`, o mesmo formato a preencher na bancada real.

## Modelo dos sensores
A verdade física inclui de 1 a 3 unidades por interação, duas pessoas na mesma gôndola, retirada cruzada, devolução em outra prateleira e produtos na zona M.

| Canal | Falhas simuladas |
|---|---|
| Câmera | Oclusão, pessoa não contada, produto ou ação trocados, confiança alta em leitura errada, troca de identidade entre pessoas próximas |
| Balança | Ruído, deriva lenta, leitura instável ou ausente, duas interações somadas na mesma janela |
| Relógio | Atraso fixo e variação entre câmera e balança |

Cada falha usa um gerador próprio derivado da semente. Assim, ligar uma falha não altera os sorteios das outras. A câmera informa um rastro anônimo, não a visita verdadeira.

**Cenários:** `ideal`, `oclusao`, `ruido`, `deriva`, `atraso`, `confusao`, `identidade`, `duas_pessoas`, `prateleira_errada` e `combinado`. Os oito intermediários ligam uma falha por vez, para mostrar de onde vem o erro.

## Avaliação
Cada interação anotada recebe exatamente um resultado:

| Resultado | Condição |
|---|---|
| Certa | Hipótese com visita, produto, ação e unidades corretos |
| Errada | Hipótese com ao menos um desses campos incorreto; o relatório separa por campo |
| Abstenção | Enviada à revisão, com motivo |
| Não detectada | Nenhuma observação pareada |

Hipótese sem interação correspondente conta como **falsa**, à parte. O pareamento é um para um, na mesma zona, com tolerância de 1 s.

| Indicador | Cálculo |
|---|---|
| Cobertura | Hipóteses pareadas sobre interações |
| Acerto quando decide | Certas sobre hipóteses, incluindo as falsas |
| Erro silencioso | Erradas e falsas por mil visitas |
| Unidades a mais e omitidas | Por mil visitas; unidades em revisão são informadas à parte |
| Carrinho completo | Visitas sem revisão com carrinho idêntico sobre visitas sem revisão |
| Taxa de revisão | Abstenções sobre interações, total e por motivo |
| Atraso | p95 entre a interação e a previsão, em tempo virtual |

O relatório traz ainda a matriz produto real × produto previsto, com coluna de abstenção. Os intervalos usam Wilson para proporções; as taxas por mil visitas usam reamostragem por visita com semente fixa.

## RF10
| Ensaio | Câmera correta | Câmera com falha |
|---|---|---|
| Duas pessoas, uma retira | Revisão | Medir atribuição errada |
| Retirada cruzada entre duas pessoas | Revisão | Medir atribuição errada |
| Arroz devolvido em A | Revisão | Medir confusão com 2 cafés |
| 1 café devolvido em B | Revisão | Revisão, pelo peso incompatível |
| 2 cafés devolvidos em B | Revisão | Medir confusão com 1 arroz |

A última linha foi acrescentada na implementação: o contrato aprovado previa revisão para todo café devolvido em B, mas 2 cafés pesam o mesmo que 1 arroz.

S5 entrega a parte simulada. **RF10 continua pendente** até haver bancada com anotação humana independente.

## Conferência das execuções de S3 e S4
`python -m simulator.bancada conferir r-…` lê uma execução encerrada pela API, sem gravar nada, e compara com a verdade que o motor guardou:
- carrinho de cada visita contra as unidades realmente retiradas;
- cada contagem digitada contra a prateleira física naquele momento.

Para isso, o motor ganha `--fisico-cafe` e `--fisico-arroz`, o estoque real, que pode diferir do informado à API e fica só no arquivo local. Com a prateleira física vazia, o cliente desiste do item. Sem essas opções, o motor se comporta como hoje e a contagem aparece como "sem referência".

## Detalhes fixados na implementação
- **Visita prevista.** A anotação registra, na entrada, o rastro que a câmera deu a cada visita. O avaliador usa esse vínculo; a previsão não o recebe.
- **Cenário `duas_pessoas`.** Liga também a falha de contagem de pessoas, que só tem efeito nessa situação. `duas_pessoas` e `prateleira_errada` mudam o que acontece na loja; os demais cenários mantêm a mesma verdade física do `ideal`.
- **Zona M.** Aparece em todos os cenários. O aceite do `ideal` vale para A e B.
- **Nenhum erro observado.** O limite superior do intervalo é 3 dividido pelo número de visitas, porque a reamostragem daria zero.
- **Retomada.** Execuções com `--fisico-*` não podem ser retomadas, porque o momento da reposição muda o que o cliente encontra.

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Seis variações da tabela de piloto.md | Iguais ao resultado esperado do documento |
| Cenário `ideal`, uma pessoa, zonas A e B | Todas certas, nenhuma abstenção |
| Os dois erros silenciosos do diagnóstico | Classificados como errados, nunca como certos |
| Mesma semente, duas vezes | Arquivos idênticos |
| Ligar uma falha | Verdade física e sorteios das outras falhas inalterados |
| Trocar toda a anotação | Previsões idênticas |
| Caso pequeno calculado à mão | Mesma matriz, indicadores e intervalos |
| Soma de certas, erradas, abstenções e não detectadas | Igual ao número de interações |
| Denominador zero | "Sem amostra" |
| Nenhuma etapa de bancada | Sem chamada à API, exceto `conferir`, que só lê |
| Motor sem as opções novas | Mesmo `resumo` de antes |
| Regressão | 68 testes Python, 119 de frontend e 9 de integração aprovados |

O aceite exige medição correta, não um percentual mínimo. Os limites de qualidade para uso real devem ser definidos por você e pelo operador antes da bancada.

## O que aguarda bancada real
Calibração e peso bruto por embalagem, deriva por temperatura, sincronia entre dispositivos, oclusão com pessoas reais, acerto e calibração da confiança da câmera, troca de identidade, reorganização da gôndola e concordância entre dois anotadores. O relatório repete esta lista e marca todos como não executados.

## Fora de S5
Processar imagem ou vídeo, treinar modelo, comprar ou conectar equipamento, alterar `shadow.py` ou a API, tela de resultados no navegador e peso variável (padaria).

## Ordem de implementação
1. Avaliador, testado com o caso calculado à mão.
2. Verdade física, sensores e previsão, com os ensaios fixos.
3. Cenários e relatório.
4. Estoque físico no motor e comando `conferir`.
5. Schemas, evidências, ADR-015, requisitos e STATUS.
