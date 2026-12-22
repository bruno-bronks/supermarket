# 17 • Contrato de duas pessoas na gôndola
**Situação: proposta, aguardando aprovação.** Só bancada virtual. `shadow.py`, a API e as telas não mudam.

Requisito: RF10, pendente até a bancada real. Ponto apontado nos limites do [contrato da correção da fusão](13-contrato-fusao.md) ("pessoa não contada pela câmera continua sem solução por regra") e no item 4 de [architecture.md](../architecture.md) ("se duas pessoas alcançarem o mesmo item, abster-se até revisão").

## Problema
Com a regra 1.1.0, o cenário `duas_pessoas` é o que mais erra sem avisar: **19,8 erros silenciosos por mil visitas** (16,0 a 23,4), contra zero ou quase zero nos outros cenários de uma falha só. Na avaliação com as sementes 1001 a 1005, sem as correções da fusão, 98 dos 109 erros desse cenário foram para a **visita errada**.

A causa é uma só. Quando há outra pessoa ao alcance, a única defesa é a câmera contar duas. Se ela conta uma, a regra atribui a retirada a quem viu, e metade das vezes é a pessoa errada. Peso, histórico e saída não percebem isso.

## A ideia
A pulseira escondida no instante da retirada costuma aparecer pouco antes ou pouco depois. O programa de captura da bancada já conta pulseiras numa janela curta: de 0,5 s antes do início da variação de peso até 0,5 s depois do fim. A proposta acrescenta uma **segunda contagem, com janela maior**, da mesma câmera. Se ela vir mais de uma pessoa, a observação vai para revisão.

Não é um equipamento novo. O que se ganha depende de quanto tempo a pulseira de quem está ao lado fica escondida, e isso **só a bancada real pode medir**.

## O que o protótipo mostrou
Sementes de ajuste 101 a 105, 5.000 visitas por cenário, taxas de falha **fictícias**. Cada célula traz erros silenciosos por mil visitas, com intervalo de 95%, e a parcela das interações enviada à revisão. Os números da regra 1.1.0 coincidem com os do protótipo da fusão nas mesmas sementes.

- **q**: das pessoas não contadas no instante, a parcela que continua escondida a janela inteira. Com q = 1, a janela não ajuda.
- **f**: das retiradas sem segunda pessoa, a parcela em que a janela vê alguém só de passagem. Gera revisão sem necessidade.

| Cenário | Regra 1.1.0 | q 0,5 e f 0 | q 0,2 e f 0 | q 0 e f 0 | q 0,2 e f 0,05 | q 0,2 e f 0,15 |
|---|---|---|---|---|---|---|
| Sem falhas | 0 • 11,1% | 0 • 11,1% | 0 • 11,1% | 0 • 11,1% | 0 • 16,3% | 0 • 25,7% |
| Duas pessoas | 15,4 (12,2 a 18,6) • 23,6% | 7,0 (4,8 a 9,4) • 24,2% | 3,0 (1,6 a 4,6) • 24,5% | 0 (até 0,6) • 24,7% | 3,2 (1,8 a 5,0) • 28,7% | 3,2 (1,8 a 5,0) • 36,1% |
| Troca de identidade | 1,2 • 17,0% | 1,2 • 17,0% | 1,2 • 17,0% | 1,2 • 17,0% | 1,2 • 21,9% | 1,0 • 30,7% |
| Oclusão | 0 • 20,7% | 0 • 20,7% | 0 • 20,7% | 0 • 20,7% | 0 • 25,4% | 0 • 33,7% |
| Tudo ligado | 6,6 (4,4 a 9,0) • 60,5% | 3,0 (1,4 a 4,6) • 60,7% | 1,4 (0,4 a 2,6) • 60,9% | 0 (até 0,6) • 61,0% | 1,4 (0,4 a 2,6) • 62,7% | 1,4 (0,4 a 2,6) • 66,2% |

Três conclusões:
1. **Os erros caem na proporção de q.** Se a pulseira escondida quase sempre aparece na janela, o erro some. Se ela fica escondida, nada muda.
2. **O custo vem de f.** Cada ponto de f vira cerca de um ponto de revisão em todo cenário, inclusive sem falha alguma.
3. **Nenhum dos dois valores é conhecido.** O protótipo mostra o mecanismo, não o ganho. O ganho real sai da bancada.

## Decisões
| # | Decisão | Motivo |
|---|---|---|
| D61 | Regra **1.2.0** em `fusao.py`, que segue chamando `shadow.assess` sem mudá-la. A 1.1.0 continua disponível para comparação | Preserva a API v0.2 e permite comparar as regras nos mesmos dados |
| D62 | A observação ganha `pessoas_janela`: pulseiras distintas vistas na zona de 1,5 s antes do início a 1,5 s depois do fim da variação de peso (proposta: 3 s; ver Detalhes da implementação). O campo `pessoas` continua como hoje | Duas contagens permitem medir separadamente o que a janela acrescenta |
| D63 | `pessoas_janela` diferente de 1 leva a observação à revisão, com o motivo novo `outra pessoa na janela`. A verificação vem antes de histórico e saída | Nunca reatribui a retirada (D34). Um motivo próprio mostra o custo da regra |
| D64 | A janela de 1,5 s é um valor fictício. A campanha de calibração pode trocá-lo, como pesos e tolerância (D43) | O tempo certo depende do gesto real e do ângulo da câmera |
| D65 | Na simulação, `contagem` ganha `escondida_na_janela` (q) e a câmera ganha `passante_na_janela` (f), com geradores próprios que não alteram os sorteios existentes. Valores fictícios para a avaliação: **q 0,3 e f 0,05**, em todos os cenários | Valores intermediários, nem otimistas nem a ponto de anular a regra. A tabela completa de q e f também será relatada |
| D66 | Sem `pessoas_janela`, por exemplo em arquivos antigos, a regra 1.2.0 age como a 1.1.0, e o relatório conta essas observações | Evidências antigas continuam avaliáveis, e a falta do campo fica visível em vez de silenciosa |
| D67 | Avaliação única com sementes nunca usadas, **1301 a 1305** | 1001 a 1005, 1101 a 1105 e 1201 a 1205 já foram vistas |
| D68 | A anotação da bancada real ganha, por retirada ou devolução, **outra pessoa ao alcance** (sim ou não) | Sem isso, q e f não podem ser medidos no ensaio real |

## O que muda na prática
- **Programa de captura:** passa a calcular as duas contagens com as mesmas leituras da câmera. Nada muda no equipamento.
- **Formatos:** `observacao.json` ganha `pessoas_janela`, opcional. A interação de `anotacao.json` ganha `outra_pessoa`, opcional. Arquivos antigos continuam válidos.
- **Tela do anotador:** um campo a mais por interação, com duas opções.
- **Comando:** `prever --regra nova` passa a usar a 1.2.0. Relatório e `ensaios` comparam 1.1.0 e 1.2.0 e trazem a tabela de q e f.
- **Ensaio real:** no roteiro do dia de teste, entram retiradas com um voluntário ao lado, de pulseira visível e escondida, para medir q e f.

## Aceite
| Ensaio | Resultado exigido |
|---|---|
| Regra 1.1.0 | Mesmos resultados das evidências em `evidence/s7/regra-1.1.0/`, com as mesmas sementes |
| Casos à mão: pessoa escondida no instante e vista na janela, escondida nos dois, passante na janela, campo ausente | Resultado esperado em cada um, com o motivo certo |
| Simulação com q 1 e f 0 | Regra 1.2.0 igual à 1.1.0 |
| Novos sorteios | Os cenários sem as falhas novas geram as mesmas observações de antes, exceto o campo novo |
| Captura | Com os equipamentos simulados, a contagem larga vê a pulseira que a curta perdeu, e a curta continua igual à de hoje |
| Regra 1.2.0, sementes 1301 a 1305, `duas_pessoas` e `combinado` | Menos erros silenciosos que a 1.1.0, com intervalos de 95% que não se sobrepõem |
| Regra 1.2.0 nos demais cenários | Erros silenciosos não maiores que os da 1.1.0 nas mesmas sementes |
| Custo | Revisão causada por `outra pessoa na janela` medida e relatada em cada cenário |
| Previsão sem acesso à anotação | Trocar a anotação, inclusive `outra_pessoa`, não muda as previsões |
| Regressão | Toda a suíte Python nos dois bancos, testes de frontend e de integração aprovados |

Se a avaliação não cumprir o exigido, o resultado será relatado como está, sem trocar de sementes nem de valores.

## Limites conhecidos
- **Com q e f inventados, o resultado mostra só o mecanismo.** Se, na bancada, a pulseira escondida também ficar escondida na janela, o ganho desaparece.
- **Pessoa sem pulseira continua invisível**, na janela ou fora dela. Em loja não haverá pulseira; a contagem de pessoas terá de ser feita de outro jeito, assunto de S7C.
- **Retirada cruzada a menos de 1 s:** a balança junta as duas retiradas em uma leitura. A janela manda essa leitura à revisão, mas a outra retirada continua contando como não detectada.
- Mais revisão significa mais trabalho para quem revisa. O volume aparece na taxa de revisão.

## Implementação
| Parte | Conteúdo | Termina quando |
|---|---|---|
| 1. Casos à mão e simulação | Falhas novas, campo novo e regra 1.2.0, só com sementes de ajuste | Casos à mão e equivalência com a 1.1.0 passam |
| 2. Captura e anotação | Contagem larga em `captura.py`, campo na tela do anotador e nos formatos | Ensaio com equipamentos simulados passa |
| 3. Avaliação única | Versão congelada e sementes 1301 a 1305 | Evidências em `evidence/s7/regra-1.2.0/` |

Registro: ADR-022 em [02-arquitetura.md](02-arquitetura.md), requisitos a partir de RF55 e resultado em STATUS.md.

## Fora deste contrato
- Alterar `shadow.py`, a API ou as telas da loja.
- Reconhecer pessoas por imagem, comprar equipamento ou mudar a câmera.
- Reatribuir compras entre visitas.
- Definir a taxa de erro aceitável para uso real.
- Contar pessoas sem pulseira.

## Decisões que dependem de você
| Pergunta | Recomendação | Trava |
|---|---|---|
| Aceitar mais revisão em troca de menos erro silencioso? Com f 0,05, cerca de 5 pontos a mais em todo cenário | Sim. Erro silencioso cobra a pessoa errada; revisão só custa tempo | Início |
| Avaliar com q 0,3 e f 0,05, fictícios, e relatar a tabela completa? | Sim | Avaliação |
| Janela de 3 s antes e depois? | Sim, até a bancada medir o gesto real | Início |
| Acrescentar o campo "outra pessoa ao alcance" na anotação da bancada real? | Sim. Sem ele, o ensaio real não mede o que esta regra promete | Parte 2 |

As quatro recomendações foram aprovadas em 21/12/2026. Durante a implementação, a janela passou a 1,5 s, também com sua aprovação, pelo motivo abaixo. Commit e envio continuam pedidos à parte.

## Detalhes da implementação
- **Janela de 1,5 s, e não 3 s.** No simulador de equipamentos, em que a próxima pessoa chega à mesma zona cerca de 4 s depois da anterior, a janela de 3 s viu alguém de passagem em 45% das retiradas sem segunda pessoa, contra os 5% supostos. Com 1,5 s, foram 0%, e a janela ainda achou a pulseira escondida no ensaio. f não é fixo: cresce com a janela e com o movimento. A tabela de sensibilidade inclui f 0,45 para mostrar esse custo. Como a captura dá sempre o mesmo resultado para os mesmos sinais, a bancada real pode medir q e f com várias janelas sobre a mesma gravação.
- **Medida de q e f na avaliação.** O relatório de cada bancada traz q e f calculados da anotação, sempre que houver "outra pessoa" anotada e as duas contagens. No simulador, a medida recupera os valores com que ele foi feito.
- **"Outra pessoa" não bloqueia a conciliação.** Se os dois anotadores divergem só nisso, a interação é aceita e o campo fica desconhecido; o relatório da conciliação conta esses casos.
- **Falha nova no equipamento simulado,** `pulseira`: a de quem está ao lado some da câmera de 1 s antes a 1,5 s depois do gesto, em metade dos casos. Serve só para testar a captura.
- **A contagem larga fica pronta até 1,5 s depois.** O instante em que a observação fica pronta não mudou: a hipótese da regra nova só fica definitiva na saída, então esse atraso não muda nenhuma decisão.
- **Versão da bancada 1.3.0** e motivo novo `outra pessoa na janela`. Com o código novo, a regra original e a 1.1.0 dão os mesmos números da avaliação anterior em 28 de 28 comparações (evidence/s7/regra-1.2.0/reproducao.txt).

## Resultado da avaliação • 22/12/2026
Uma única rodada, com os arquivos da regra congelados antes (evidence/s7/regra-1.2.0/regra-congelada.sha256), sementes 1301 a 1305, 1000 visitas em cada, q 0,3 e f 0,05. Relatório completo em evidence/s7/regra-1.2.0/ensaios.md.

| Cenário | Erros silenciosos por mil, 1.1.0 | 1.2.0 | Taxa de revisão, 1.1.0 | 1.2.0 | Exigido | Cumprido |
|---|---|---|---|---|---|---|
| `duas_pessoas` | 17,8 (14,2 a 21,6) | 5,6 (3,6 a 7,6) | 23,8% | 28,2% | menor, sem sobreposição | sim |
| `combinado` | 9,6 (6,8 a 12,4) | 2,8 (1,4 a 4,4) | 59,7% | 62,1% | menor, sem sobreposição | sim |
| `embalagem_combinado` | 11,0 (8,0 a 14,0) | 3,8 (2,0 a 5,6) | 56,4% | 59,0% | não maior | sim |
| Os outros 11 cenários | iguais nas duas regras: 0,0, e 0,4 em `identidade` | | | | não maior | sim |

- **Custo.** Sem falha alguma, a revisão subiu de 10,7% para 15,3%: 560 interações (4,4%) com o motivo `outra pessoa na janela`, todas de passantes sorteados com f 0,05. Nos demais cenários, a alta ficou entre 2,4 e 4,6 pontos. Carrinho completo sem revisão e espera até ficar definitiva não pioraram.
- **O que sobra de erro.** Na tabela de sensibilidade, com q 0 os erros de `duas_pessoas` e `combinado` vão a zero, e com q 1 voltam exatamente aos da 1.1.0, com a mesma revisão quando f é 0. Todo erro que resta vem da pessoa que continua escondida na janela inteira.
- **Compatibilidade.** Piloto, RF10 e os cenários da regra original, nas sementes 1001 a 1005, deram os mesmos números da avaliação anterior; só a descrição dos cenários ganhou o parâmetro novo (evidence/s7/regra-1.2.0/compatibilidade.txt).
- **Regressão.** Suíte Python no SQLite: 246 testes, 222 aprovados e 24 pulados por exigirem PostgreSQL. Módulos de PostgreSQL do GitHub, em contêiner temporário já removido: 151 testes, 148 aprovados e 3 pulados. Frontend: 134 testes, verificação de tipos sem erro. Integração contra a API local: 10 de 10.

Os números valem para os erros inventados do simulador. q e f reais só a bancada mede, com a anotação de "outra pessoa ao alcance".
