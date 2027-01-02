# Rastreabilidade
| ID | Cenário e aceite | Teste ou entrega |
|---|---|---|
| RF01 | Reenvio não duplica item. Mesmo ID alterado gera conflito | test_replay |
| RF02 | Discordância bloqueia saída. Apenas revisor decide | test_divergencia |
| RF03 | Sinal único ou confiança baixa exige revisão | test_baixa |
| RF04 | Impedir saldo negativo, salto de sequência e alteração após saída | test_ordem |
| RF05 | Lojas isoladas e sessões abertas fora do funil | test_escopo |
| RF06 | Rejeitar loja fornecida no corpo e confiança fora de faixa | test_campos |
| RF07 | Vinte sessões, oito com café e uma sugestão | test_funil |
| RF08 | Schemas exportados iguais aos da aplicação | test_contrato |
| RF09 | Alterar catálogo não modifica histórico | test_preco_historico |
| RF10 | Duas pessoas, retirada cruzada e devolução em outra prateleira exigem evidência independente | Simulado em test_bancada.Ensaios; bancada real pendente |
| RF11 | Estimar unidades por peso e exigir hipótese única com sinais alinhados | test_shadow |
| RF12 | Consolidar permanência sem duplicar intervalos sobrepostos | test_shadow |
| RF13 | Reenvios simultâneos e backup preservam catálogo | test_retail |
| RF14 | Estoque compartilhado por execução, sem saldo negativo, inclusive com escritas paralelas | test_runs.Estoque |
| RF15 | Retirada sem saldo preserva a evidência, vai para revisão e torna a contagem incerta | test_ultima_unidade |
| RF16 | Mesma semente, parâmetros e decisões produzem o mesmo resumo | test_simulator |
| RF17 | Stream retoma do cursor, sem lacuna nem repetição, e confere com o snapshot | test_runs.Stream, acompanhamento.test.ts, runs.integration.ts |
| RF18 | Contagem física vale para o cursor em que foi feita e não desconta duas vezes a unidade em revisão | test_ops.Prateleira |
| RF19 | Reservar não muda saldo. Uma tarefa por zona e reposição única após reenvio | test_reservas_paralelas, test_reenvio |
| RF20 | Várias pendências por execução, com motivo, idade e justificativa de lista fechada | test_ops.Fila, test_ops.PausaPorVisita |
| RF21 | Agregados com denominador, de uma só execução e iguais ao cálculo manual | test_ops.Agregados |
| RF22 | Repositor e gestor sem acesso a visitas individuais. Loja isolada em todas as rotas | test_ops.Acesso |
| RF23 | A previsão da bancada recebe só observações, sem ID comum com a anotação | test_bancada.Arquivos, test_rastro_nao_revela_visita |
| RF24 | Cada interação anotada recebe um só resultado; toda taxa traz numerador, denominador e intervalo | test_bancada.Avaliador |
| RF25 | Falhas de sensor independentes e repetíveis por semente; verdade física inalterada | test_bancada.Sensores |
| RF26 | Conferir carrinhos e contagens de uma execução com a verdade do motor, sem escrever na API | test_bancada.Conferencia |
| RF27 | O assistente responde só com leitura e dados agregados da loja do perfil | test_assistant.test_perfis_e_isolamento, test_nada_muda_e_sem_rede |
| RF28 | Todo número da resposta tem origem, denominador e cursor | test_assistant.test_numeros_tem_origem |
| RF29 | Ação, causa, outra loja ou dado individual nunca recebem resposta como consulta comum. Palavra desconhecida pede esclarecimento | test_assistant.Interpretador, test_obrigatorios |
| RF30 | Cada pergunta gera auditoria com leituras, duração e gasto, sem o texto dela | test_assistant.test_auditoria_sem_texto, test_orcamento |
| RF31 | Na regra nova, a hipótese só fica definitiva na saída; rastro trocado ou saída não lida vai para revisão | test_fusao.NaSaida |
| RF32 | Devolução que não combina com o histórico do rastro vai para revisão | test_fusao.Historico |
| RF33 | O ganho da balança vem da última pesagem do peso padrão, anterior à leitura, e exige a conferência na saída | test_fusao.Ganho, test_regra_escolhida |
| RF34 | Nenhuma correção da fusão reatribui compra; cada versão da regra é avaliada uma vez em sementes inéditas | test_fusao.test_nunca_reatribui, test_avaliacao_unica_por_versao |
| RF35 | No modo piloto, só entra quem passou pelo provedor, e a chave pública é recusada em todas as rotas. No Google, só com o emissor exato; no Microsoft Entra, só com o do locatário | test_acesso.Login, test_chave_publica_recusada_em_todas_as_rotas, test_acesso.Configuracao |
| RF36 | Loja e papel vêm do servidor; vínculo retirado vale na chamada seguinte e encerra o acompanhamento | test_acesso.Vinculos |
| RF37 | Banco de laboratório e de piloto não se misturam | test_acesso.test_bancos_nao_se_misturam |
| RF38 | Aprovação é de uma pessoa, por área, e perde efeito se o documento, a regra, a campanha ou o prazo mudar | test_acesso.Aprovacoes |
| RF39 | O histórico guarda só o código da pessoa; nome e e-mail podem ser apagados | test_historico_guarda_so_o_codigo |
| RF40 | Sem campanha, `shadow.assess` dá o mesmo resultado de antes; campanha real exige 30 embalagens por produto e validade | test_campanha |
| RF41 | Sinal ausente na captura vira revisão, nunca um valor suposto | test_captura.Captura, test_cada_falha |
| RF42 | Equipamento real recusado sem modo piloto, aprovações válidas e pasta fora do projeto | test_acesso.test_equipamento_real, test_pasta_do_projeto |
| RF43 | O anotador só abre o próprio arquivo, e só a tela local grava nele | test_captura.Tela |
| RF44 | Concordância calculada antes da terceira pessoa; conciliar vem antes de prever | test_captura.Conciliacao, test_do_inicio_ao_fim |
| RF45 | Documento com campo a preencher não pode ser aprovado | test_rascunho_nao_e_aprovado |
| RF46 | No PostgreSQL, o banco só mostra e grava linhas da loja da transação; sem loja, nenhuma | test_banco.Isolamento |
| RF47 | A API não inicia com conta de poder demais, tabela sem isolamento, versão diferente ou banco do outro modo | test_banco.Inicio |
| RF48 | A conta da API não altera nem apaga eventos, registros, auditoria e aprovações | test_historico_so_inclui_e_le |
| RF49 | Gravações simultâneas mantêm uma reserva por unidade e um cursor sem falhas, e uma loja não espera a outra | test_banco.Concorrencia |
| RF50 | Banco fora do ar responde 503, e o reenvio não duplica nem perde evento confirmado | test_banco.Queda |
| RF51 | A cópia restaurada tem os mesmos registros, resumos e aprovações | test_banco.Copia |
| RF52 | Com ou sem o estado guardado na memória, as respostas e o resumo da execução são idênticos | test_atalho.Equivalencia |
| RF53 | Regra recusada, banco que desfaz a gravação, gravação de outro processo ou histórico diferente não deixam estado guardado errado | test_atalho.Falhas, test_banco.Queda |
| RF54 | O estado guardado só é usado depois de o banco confirmar a loja e a posição da execução, e não passa de uma loja para outra | test_mesma_execucao_em_duas_lojas, test_atalho.Fotografia |
| RF55 | Outra pessoa vista na janela de pessoas leva a retirada à revisão, sem mudar quem pegou; sem a contagem, a regra age como a anterior | test_janela.Regra |
| RF56 | A contagem larga da captura não muda as demais leituras e vê a pulseira que a contagem curta perdeu | test_janela.Captura |
| RF57 | "Outra pessoa ao alcance" é anotada, conciliada sem bloquear e usada só para medir q e f, nunca pela previsão | test_janela.Anotacao, test_regra_anterior_e_campo_ausente |
| RF58 | Com o código novo, as regras anteriores dão os mesmos números já avaliados | evidence/s7/regra-1.2.0/reproducao.txt |
| RF59 | O leitor transforma a imagem em códigos de embalagem, com zona e lugar, e de pulseira, com zona, no formato que a captura já lê | test_marcadores.Leitura, test_marcadores.Cadeia |
| RF60 | Câmera mexida além da tolerância para a entrega até nova calibração; marcador desconhecido é ignorado e contado | test_marcadores.Leitura.test_camera_mexida, test_ancoras_e_desconhecidos |
| RF61 | Ler uma imagem não grava arquivo nem abre conexão | test_marcadores.Leitura.test_sem_imagem_guardada_nem_rede |
| RF62 | Marcador ilegível vira revisão, nunca atribuição errada | test_marcadores.Cadeia.test_marcador_ilegivel_vai_para_revisao |
| RF63 | A ficha imprime os marcadores no tamanho pedido e a tabela confere com a campanha; sem a dependência, o comando diz o que falta | test_marcadores.Ficha, test_marcadores.Formatos |
| RF64 | Sem `--camera virtual`, capturar grava os mesmos arquivos de antes, byte a byte | test_camera_virtual.Direta |
| RF65 | Com a câmera virtual padrão, a captura dá as mesmas observações, saídas, entradas e referências da direta | test_camera_virtual.Virtual.test_igual_a_direta, evidence/s7/camera-virtual/comparar.txt |
| RF66 | `captura.json` registra a câmera e quanto a leitura difere da cena, e a avaliação mostra isso na origem | test_camera_virtual.Virtual.test_camera_ruim, test_fluxo_completo |
| RF67 | A câmera virtual repete o resultado, não grava imagem nem abre conexão, e recusa sem a dependência | test_camera_virtual.Virtual.test_repeticao_e_sem_arquivo_ou_rede, Direta.test_sem_opencv |
| RF68 | Com muitos gestos sem pulseira nos minutos anteriores, a regra nova leva a hipótese à revisão, sem mudar quem estava, olhando só o passado | test_freio_camera.Regra |
| RF69 | Com câmera que não perde pulseira, a regra 1.3.0 dá as mesmas previsões da 1.2.0, na bancada e em `ensaios` | test_freio_camera.Bancada.test_camera_boa_igual_a_anterior, test_camera_virtual.Virtual.test_regra_nova_com_camera_ruim, evidence/s7/regra-1.3.0/ |
| RF70 | A campanha pode trocar janela, mínimo e limite; ausente, `campanha.json` fica como antes | test_freio_camera.Regra.test_campanha_troca_os_valores, Bancada.test_campanha_gravada_como_antes |
| RF71 | O relatório de avaliação mostra os gestos sem pulseira e quantas hipóteses o freio levou à revisão | test_freio_camera.Bancada.test_relatorio |
| RF72 | A câmera virtual desenha luz, sombra, mão, reflexo, impressão, ruído e lente conforme o perfil escolhido, com a mesma imagem para a mesma semente | test_condicoes.Imagem, test_condicoes.Captura.test_ideal_como_antes_e_sala_repetivel |
| RF73 | Com o perfil `ideal`, imagens e arquivos são os de antes do contrato 21 | test_condicoes.Captura.test_ideal_como_antes_e_sala_repetivel, evidence/s7/condicoes-camera/referencia.py |
| RF74 | Fora do perfil `ideal`, `captura.json` e o relatório mostram o perfil e os códigos lidos que não estavam na cena | test_condicoes.Captura.test_ideal_como_antes_e_sala_repetivel |
| RF75 | O ensaio do leitor mede a leitura por tamanho, borrão e perfil, com os códigos errados à parte | test_condicoes.Captura.test_ensaio_do_leitor |
| RF76 | Regra 1.4.0: com mais de 2% de gestos sem pulseira nos 10 min anteriores e ao menos 8 observações, a hipótese vai à revisão por `câmera perdendo pulseiras` | test_regra_1_4_0.Regra |
| RF77 | A regra 1.3.0, com 5%, continua disponível para comparação, e um limite gravado na campanha vale nas duas | test_regra_1_4_0.Regra.test_versoes, test_regra_1_4_0.Regra.test_campanha_troca_os_valores |
| RF78 | Avaliação única da 1.4.0 contra a 1.3.0 nas mesmas capturas, com a 1.3.0 conferida contra a avaliação dela | evidence/s7/regra-1.4.0/avaliar.py |
| RF79 | Regra 1.5.0: o freio da câmera vale desde a primeira observação; sem gesto perdido, nada muda | test_regra_1_5_0.Regra |
| RF80 | A 1.4.0, com mínimo 8, continua disponível para comparação, e um mínimo gravado na campanha vale em todas as versões | test_regra_1_5_0.Regra.test_versoes, test_regra_1_5_0.Regra.test_campanha_troca_os_valores |
| RF81 | Avaliação única da 1.5.0 contra a 1.4.0, com cada retirada errada acompanhada das observações e gestos sem pulseira anteriores | evidence/s7/regra-1.5.0/avaliar.py |
| RF82 | A troca de pulseiras que se desfaz antes da saída é limite conhecido: a regra não muda, e a previsão não recebe as trocas da simulação | test_troca_desfeita.Trocas.test_previsao_nao_recebe_a_verdade |
| RF83 | As trocas da simulação podem ser refeitas para a avaliação, e uma retirada errada entre duas trocas do mesmo par é contada à parte | test_troca_desfeita.Trocas, evidence/s7/troca-desfeita/conferir.py |
| RF84 | Rodadas longas pedem ao Windows para não entrar em espera só enquanto rodam, sem mudar a configuração de energia | test_acordado.Acordado |
| RF85 | A câmera virtual pode ler cada quadro com uma segunda câmera, e as leituras se juntam antes da captura; com uma câmera, a saída é a de antes | test_segunda_camera.Juntar, test_segunda_camera.DuasCameras, test_camera_virtual |
| RF86 | A previsão não importa a câmera virtual: recebe das câmeras só as contagens da observação, inclusive `pessoas_principal` desde o contrato 26; `shadow.py` e os formatos da previsão não mudam | test_segunda_camera.Versoes.test_previsao_nao_usa_a_camera_virtual |
| RF87 | Com duas câmeras, `captura.json` registra o que cada uma leu, as pulseiras que só a câmera 2 achou e os desencontros | test_segunda_camera.DuasCameras.test_resumo_de_duas_cameras |
| RF88 | Com duas câmeras, o quadro junto marca as pulseiras que só a câmera 2 leu, e a observação traz `pessoas_principal`; com uma câmera, os dois ficam nulos e fora dos arquivos | test_regra_1_6_0.Captura, test_regra_1_6_0.Formato, test_segunda_camera.Juntar, test_camera_virtual |
| RF89 | Na regra 1.6.0, hipótese sem ninguém visto pela câmera principal vai para revisão com o motivo `só a câmera auxiliar viu`, sem mudar quem estava; com o campo nulo, nada muda | test_regra_1_6_0.Regra, evidence/s7/regra-1.6.0/caso.py |
| RF90 | A 1.5.0 continua disponível como regra anterior de comparação | test_regra_1_5_0, test_regra_1_6_0.Regra.test_versoes |
| RF91 | Cada revisão recebe um palpite, com o produto lido pela câmera (ou o único que cabe no peso), as unidades e a ação pelo peso corrigido e a visita pelo rastro, e é classificada como evitou erro, custou ou sem palpite | test_protecao.Palpite, test_protecao.Resumo |
| RF92 | O palpite fica só no relatório: a previsão não importa a medição, a anotação nem a verdade, e as previsões não mudam | test_protecao.Isolamento, test_protecao.Relatorio, evidence/s7/protecao-revisoes/rodadas.py |
| RF93 | O relatório da bancada traz a seção "O que cada revisão evita", por combinação de motivos, só relatada; a bancada passa a 1.10.0 | test_protecao.Relatorio, test_regra_1_6_0.Regra.test_versoes |
