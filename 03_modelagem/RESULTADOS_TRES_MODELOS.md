# Resultados — desenho final com três modelos

Este é o desenho final da etapa 3: **três modelos, uma configuração cada, todos com todo o histórico e o calendário base**. A exploração anterior (períodos de treino, pandemia, calendário ampliado, MSTL, variantes e Model Confidence Set) está em [`RELATORIO_ETAPA_3.md`](RELATORIO_ETAPA_3.md) e serve de evidência para as escolhas abaixo. A versão completa, no formato de monografia, está no documento [Previsão diária de TOH e TMP com DHR, Prophet e LightGBM](https://claude.ai/artifact/CJ2e2Pdg9aSpZW1GimqgiQ).

Script: [`comparar_tres_modelos.py`](comparar_tres_modelos.py) (validação, horizonte longo, sensibilidade e combinação) e [`avaliar_teste_final.py`](avaliar_teste_final.py) (teste final; `--movel` para a origem móvel). Figuras em `resultados/tres_modelos/figuras/` e `resultados/teste_final/figuras/`.

---

## 1. Os três modelos e por que cada configuração

| Modelo | Configuração | Por quê | Alternativa descartada |
|---|---|---|---|
| **Regressão harmônica dinâmica (DHR)** | `d = 1` fixo; K e (p, q) pelo AICc | As séries mudaram de nível entre 2022 e 2024. Com `d = 1`, a previsão parte do último nível; o KPSS já indicava `d = 1` em 5 das 6 séries na etapa 2 | `d` pelo KPSS: escolheu `d = 0` na ocupação do HUOC com todo o histórico, e a previsão voltava à média antiga (erro de 9,35% contra 6,65%) |
| **Prophet** | Tendência podendo mudar até 365 dias antes da origem | No padrão (80% do treino), o último ponto de mudança fica ~3,5 anos antes da origem. Com 365 dias, o último trecho da tendência cobre um ano inteiro e não absorve a sazonalidade anual | Padrão: no TMP do HUOC, erro de 24,4% (14,5% com 365 dias). 90 dias: resultado parecido, menos conservador |
| **LightGBM** | Um só modelo para todos os horizontes, com o horizonte como variável (na classificação de Ben Taieb et al., 2012, a estratégia direta usaria um modelo por horizonte); alvo = desvio em relação à média de 28 dias; hiperparâmetros fixos; árvores por parada antecipada; intervalos por regressão quantílica calibrada (CQR) | Árvores não extrapolam, e as séries mudam de nível; 28 dias = 4 semanas inteiras. Sem calibração, o intervalo de 95% cobria 77–89% em metade das séries | Valor bruto (não passaria do maior nível do treino); busca de hiperparâmetros na validação (vantagem que os outros não têm) |

Comum aos três: todo o histórico (cada feriado estimado com até 18 ocorrências), a pandemia como variável indicadora, o calendário base e a especificação escolhida uma vez com os dados até 31/12/2024. O d = 1, a tendência até 365 dias e a calibração foram decididos depois de ver os primeiros resultados de 2025; por isso, o erro de 2025 é otimista, e o teste final (seção 5) é a medida definitiva.

A MSTL ficou de fora: não usa variáveis de calendário e não foi a melhor em nenhuma série.

---

## 2. Validação em 2025

![Erro por horizonte](resultados/tres_modelos/figuras/01_erro_por_horizonte.png)

**Erro relativo e escore de Winkler relativo (intervalo de 95%), em %, na média dos horizontes:**

| Série | Erro DHR | Erro Prophet | Erro LightGBM | Melhor ingênuo | Winkler DHR | Winkler Prophet | Winkler LightGBM |
|---|---:|---:|---:|---:|---:|---:|---:|
| TOH do HUOC | 6,65 | 7,53 | **5,58** | 10,62 | 48,6 | 56,2 | **36,0** |
| TOH do PROCAPE | 5,82 | 6,61 | **5,48** | 7,14 | **34,6** | 42,1 | 36,0 |
| TOH do CISAM | 4,92 | 5,80 | **4,86** | 5,26 | 36,4 | 41,3 | **35,9** |
| TMP do HUOC | **11,47** | 14,50 | 12,28 | 14,55 | **65,0** | 153,5 | 83,2 |
| TMP do PROCAPE | 12,07 | 10,27 | **10,08** | 14,85 | 78,4 | 84,8 | **73,4** |
| TMP do CISAM | 16,19 | 13,49 | **11,53** | 17,91 | 116,8 | 97,3 | **80,0** |

![Cobertura](resultados/tres_modelos/figuras/02_cobertura.png)

**Regra de escolha:** o menor erro; os modelos que não diferem dele no erro pelo teste de Diebold-Mariano (p ≥ 0,05) empatam; entre os empatados, fica o de menor Winkler.

| Série | Menor erro | Empatados (p ≥ 0,05) | Escolhido | Erro | Winkler | Cobertura 95% |
|---|---|---|---|---:|---:|---:|
| TOH do HUOC | LightGBM | — | **LightGBM** | 5,58 | 36,0 | 92% |
| TOH do PROCAPE | LightGBM | DHR (p = 0,09) | **DHR** | 5,82 | 34,6 | 97% |
| TOH do CISAM | LightGBM | DHR (p = 0,99) | **LightGBM** | 4,86 | 35,9 | 98% |
| TMP do HUOC | DHR | Prophet (p = 0,15), LightGBM (p = 0,45) | **DHR** | 11,47 | 65,0 | 94% |
| TMP do PROCAPE | LightGBM | Prophet (p = 0,68) | **LightGBM** | 10,08 | 73,4 | 94% |
| TMP do CISAM | LightGBM | — | **LightGBM** | 11,53 | 80,0 | 97% |

- O LightGBM tem o menor erro em 5 das 6 séries; os maiores ganhos são na ocupação do HUOC (−16% contra a DHR, p = 0,01) e no TMP do CISAM (−15% contra o Prophet, p = 0,02).
- O Prophet fica atrás nas ocupações, sobretudo a curto prazo (5–7% de erro com 1 dia, contra 3–4%): prevê pela tendência e pelas sazonalidades, sem usar o valor de ontem.
- O modelo escolhido ganha do melhor ingênuo em 25 de 27 combinações de série e horizonte; empata na ocupação do CISAM com 1 dia (−0,9%) e perde na ocupação do CISAM com 3 dias (+3,4%). Empate = erro até 2% acima ou abaixo do ingênuo, a mesma margem do teste final (`avaliar_teste_final.py`). No TMP de 28 dias do HUOC, a DHR fica 2,02% abaixo do ingênuo, uma vitória por pouco (antes arredondada para −2% e contada como empate).
- A DHR tem os intervalos mais confiáveis (90–99% no de 95%). Os do LightGBM ficam em 92–98% em cinco séries, mas em 83% no TMP do HUOC, que mudou de nível em 2025.

![Previsões de 2025](resultados/tres_modelos/figuras/03_previsoes_2025.png)

---

## 3. Horizonte longo

Origens em 2024, previsões de até 365 dias, sem dados novos depois da origem. É o uso real com o SIH, que chega com 6 a 7 meses de atraso.

![Erro por distância](resultados/tres_modelos/figuras/04_erro_por_distancia.png)

**Erro relativo na ocupação (%):**

| Modelo | HUOC 1–28 | 60–91 | 182–365 | PROCAPE 1–28 | 60–91 | 182–365 | CISAM 1–28 | 60–91 | 182–365 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DHR | 5,6 | 6,6 | 7,7 | 5,2 | 7,6 | 7,2 | **7,1** | 14,3 | 11,1 |
| Prophet | 6,9 | 8,8 | 17,2 | 6,3 | 6,9 | 7,3 | 13,2 | 14,0 | 14,7 |
| LightGBM | **4,8** | **6,4** | **6,6** | **5,1** | **6,7** | **6,5** | 8,2 | **11,0** | **7,4** |
| Ingênuo | 11,1 | 16,4 | 13,3 | 6,3 | 10,5 | 9,2 | 7,5 | 13,0 | 11,4 |
| Ingênuo anual | 11,2 | 10,2 | 10,7 | 7,0 | 6,8 | 7,2 | 15,2 | 13,8 | 10,3 |

- O LightGBM é o mais robusto longe do último dado: o melhor na ocupação do HUOC e do PROCAPE em todas as faixas, no CISAM a partir de 2 meses e no TMP de 7 dias do CISAM e do PROCAPE.
- O Prophet com tendência flexível degrada: na ocupação do HUOC, 17,2% a 6–12 meses, acima do ingênuo anual (10,7%). Com a tendência padrão, errava 8,2% nessa distância. A flexibilidade que ajuda a curto prazo atrapalha a longo prazo.
- No TMP de 7 e 28 dias da DHR, os intervalos crescem sem limite longe do último dado (100% de cobertura, até 6 vezes o próprio TMP).
- Nenhum modelo prevê o salto do TMP do HUOC em 2025 (29% a 33% de erro a partir de 6 meses, como os ingênuos).

**A regra de escolha aplicada ao uso longe do último dado.** A regra da seção 2 usa o erro de 1 a 28 dias, mas no HUOC e no PROCAPE, com o SIH atrasado, a interface é usada a 6–7 meses do último dado. Aplicando a mesma regra (menor erro; empate pelo Diebold-Mariano; desempate pelo Winkler) às distâncias de 182, 273 e 365 dias do horizonte longo, só com dados de antes de 2026 (`comparar_tres_modelos.py`, tabela `escolha_longe_do_ultimo_dado.csv`):

| Série | Escolha congelada (1–28 dias) | Escolha a 6–12 meses | Erro do escolhido a 6–12 meses | Ingênuo anual |
|---|---|---|---:|---:|
| TOH do HUOC | LightGBM | LightGBM | 6,6 | 10,7 |
| TOH do PROCAPE | DHR | **LightGBM** (DHR: 7,2) | 6,5 | 7,2 |
| TOH do CISAM | LightGBM | LightGBM | 7,4 | 10,3 |
| TMP do HUOC | DHR | DHR (empate com o Prophet) | 30,7 | 31,2 |
| TMP do PROCAPE | LightGBM | LightGBM (empate com a DHR) | 12,0 | 14,9 |
| TMP do CISAM | LightGBM | LightGBM | 14,4 | 19,9 |

Só a ocupação do PROCAPE mudaria: a 6–12 meses, a DHR empata com o ingênuo anual, e o LightGBM erra menos. No TMP do HUOC, nenhum modelo ganha do ingênuo anual longe do último dado. A escolha congelada não muda (mudá-la agora seria escolher com o que se viu em 2026). Fica registrada a regra por situação de uso para o próximo ciclo de reprocessamento: no CISAM, com o boletim, a validação de 1 a 28 dias; nas séries do SIH, a de 6 a 12 meses.

---

## 4. Sensibilidade do LightGBM aos hiperparâmetros

Os hiperparâmetros foram fixados sem ajuste fino. Para saber se o resultado depende deles, o LightGBM rodou de novo na validação de 2025 com quatro alternativas (`configuracao.LGB_VARIANTES`, experimentos `historico_completo_lgb_*`). O número de árvores e a calibração são escolhidos do mesmo jeito. As variantes não mudam a escolha congelada.

| Variante | O que muda |
|---|---|
| Padrão do LightGBM | Taxa de aprendizado 0,1, ≥ 20 linhas por folha, sem subamostragem e sem L2 |
| Árvores menores | 15 folhas, ≥ 80 linhas por folha |
| Árvores maiores | 63 folhas, ≥ 20 linhas por folha |
| Sem subamostragem | Todas as linhas e variáveis em cada árvore |

**Erro relativo em 2025 (%):**

| Série | Desenho final | Padrão | Árvores menores | Árvores maiores | Sem subamostragem |
|---|---:|---:|---:|---:|---:|
| TOH do HUOC | 5,58 | 5,56 | 5,61 | 5,59 | 5,64 |
| TOH do PROCAPE | 5,48 | 5,59 | 5,57 | 5,50 | 5,60 |
| TOH do CISAM | 4,86 | 4,88 | 4,83 | 4,90 | 4,82 |
| TMP do HUOC | 12,28 | 13,15 | 12,14 | 12,45 | 12,48 |
| TMP do PROCAPE | 10,08 | 10,13 | 10,04 | 10,14 | 10,10 |
| TMP do CISAM | 11,53 | 11,55 | 11,47 | 11,69 | 11,62 |

- O erro muda no máximo 2% em 23 dos 24 casos. A exceção é o padrão do LightGBM no TMP do HUOC: +6,8% no erro (p = 0,006) e +21,5% no Winkler (p = 0,04).
- Nenhuma variante é melhor de forma consistente. As árvores menores têm o menor erro em três séries, por menos de 1,5% e sem diferença significativa.
- A escolha não mudaria em nenhuma série, exceto na ocupação do PROCAPE, que já era empate: com árvores menores, o Winkler do LightGBM (33,7) ficaria abaixo do da DHR (34,6).

---

## 5. Teste final

**Desenho.** A escolha da seção 2 foi registrada em [`configuracoes_congeladas.json`](configuracoes_congeladas.json) e commitada (9f9e86c, 02/11/2026) antes de olhar qualquer resultado de 2026. Cada modelo foi ajustado uma única vez, com os dados até 31/12/2025, e previu cada dia seguinte; a especificação é escolhida de novo com os dados até 2025, pelo mesmo procedimento. Os outros dois modelos foram previstos só para comparação. O plano registrado (`avaliar_teste_final.py` no commit 9f9e86c) avaliava o erro por faixa de distância (1–28, 29–91, 92–182 e 183–273 dias). **A métrica do período todo, a contagem contra o ingênuo e o teste com origem móvel (seção 6) foram definidos depois de ver este resultado**, como análises complementares.

| Série | Dados de 2026 | Fonte |
|---|---|---|
| TOH do CISAM | jan a set (259 dias) | Boletins diários, reservados desde a etapa 1 |
| TOH do HUOC e do PROCAPE; TMP dos três | jan a abr (120 dias) | SIH até a competência de ago/2026; as altas ficam completas até abril (`01_coleta_dados/METODOLOGIA_DADOS.md`, seção 5.3) |

![Previsões de 2026](resultados/teste_final/figuras/01_previsoes_2026.png)

**Erro relativo (%) no período todo de 2026** (em negrito, o menor da linha):

| Série | Escolhido | DHR | Prophet | LightGBM | Ingênuo | Ingênuo anual | Cobertura 95% do escolhido |
|---|---|---:|---:|---:|---:|---:|---:|
| TOH do HUOC | LightGBM | 16,5 | **10,6** | 12,5 | 60,2 | 17,0 | 88% |
| TOH do PROCAPE | DHR | 14,0 | 10,1 | 11,7 | 39,1 | **8,6** | 88% |
| TOH do CISAM | LightGBM | 14,9 | 19,6 | 16,8 | **13,1** | 21,3 | 63% |
| TMP de 7 dias do HUOC | DHR | 43,0 | **11,4** | 12,7 | 60,3 | 21,1 | 88% |
| TMP de 7 dias do PROCAPE | LightGBM | 23,6 | **9,9** | 11,4 | 19,4 | 14,1 | 96% |
| TMP de 7 dias do CISAM | LightGBM | 17,9 | 15,8 | **14,0** | 15,5 | 16,7 | 96% |
| TMP de 28 dias do HUOC | DHR | 8,6 | 11,7 | 11,0 | **5,9** | 16,9 | 100% |
| TMP de 28 dias do PROCAPE | LightGBM | 5,7 | **3,2** | 4,6 | 4,8 | 4,6 | 100% |
| TMP de 28 dias do CISAM | LightGBM | 14,8 | 5,8 | 8,3 | **4,8** | 6,5 | 96% |

**Erro relativo (%) do escolhido por faixa de distância, como no plano registrado** (no TMP, média das janelas):

| Série | 1–28 dias | 29–91 | 92–182 | 183–273 | Período todo | Validação 2025 |
|---|---:|---:|---:|---:|---:|---:|
| TOH do HUOC | 7,4 | 13,1 | 15,0 | – | 12,5 | 5,6 |
| TOH do PROCAPE | 13,1 | 14,3 | 14,1 | – | 14,0 | 5,8 |
| TOH do CISAM | 30,0 | 27,1 | 17,3 | 5,5 | 16,8 | 4,9 |
| TMP do HUOC | 30,5 | 17,3 | 16,8 | – | 19,3 | 11,5 |
| TMP do PROCAPE | 8,3 | 8,4 | 14,6 | – | 10,2 | 10,1 |
| TMP do CISAM | 17,6 | 13,0 | 10,9 | – | 13,1 | 11,5 |

Na faixa de 1 a 28 dias, a mais comparável à validação, o erro foi maior que o de 2025 em cinco das seis séries; só o TMP do PROCAPE ficou abaixo (8,3% contra 10,1%). A TOH do CISAM (30,0%) reflete a queda de janeiro. As tabelas completas, com o TMP de 3 e 14 dias, ficam em `resultados/teste_final/tabelas/`.

- **Nas 15 séries-alvo, o escolhido ganhou da melhor referência ingênua em 8, empatou em 1 e perdeu em 6** (empate = até 2% de diferença). Na ocupação, os erros foram de duas a três vezes os da validação (12,5% a 16,8%).
- **Entre os três modelos, o Prophet teve o menor erro em 9 séries-alvo,** a DHR em 4 e o LightGBM em 2, quase o inverso da validação.
- **O intervalo de 95% do escolhido cobriu de 88% a 100% dos valores em 14 das 15 séries-alvo.** A exceção é a ocupação do CISAM (63%).

**O que explica o resultado:**

1. **Eventos de 2026 que o histórico não anuncia.** A ocupação do CISAM caiu cerca de 20 p.p. de janeiro a abril (de ~87% para ~65%) e voltou em maio; a queda aparece nos boletins e nas altas do SIH (−33%), então é real. De julho a setembro, com o nível de volta, o LightGBM errou 5,5%, perto da validação, contra 10,8–11,4% dos ingênuos. As ocupações do HUOC e do PROCAPE subiram de 3 a 5 p.p. em março e abril (61% e 77%). Os leitos do CNES não mudaram, então não é efeito do denominador.
2. **Uma única previsão, feita num dia atípico.** A origem, 31/12/2025, está no fundo da queda de fim de ano, e o fim de 2025 foi mais extremo que o dos anos anteriores: a ocupação do PROCAPE estava em 46% (49–53% em 2022–2024), e o TMP de 7 dias do HUOC, em 9,2 dias (3,4–5,1). A DHR com `d = 1` parte do último valor e carregou esses desvios para o ano todo (ocupação do PROCAPE ~10 p.p. abaixo; TMP do HUOC ~2 dias acima). O LightGBM (que parte da média de 28 dias) e o Prophet (que parte da tendência) foram menos afetados. Nas origens de fim de ano da validação (31/12/2024) e do horizonte longo (31/12/2023), a DHR não teve esse problema na ocupação do PROCAPE (2,8% e 4,8% até 28 dias): o problema vem de o fim de 2025 ter sido atípico.
3. **Uma origem só é um sorteio.** A validação, com 61 origens, mede o desempenho médio; o teste final mede um único uso. Ele mostra o tamanho realista do erro e onde cada modelo é frágil, mas não serve para reordenar os modelos.

**A escolha não foi refeita.** Reescolher com os dados de 2026 deixaria o teste final tão otimista quanto a validação. Para separar o efeito da origem do desempenho dos modelos, o teste foi repetido com origem móvel (seção 6). Para a interface, a combinação dos três modelos, menos sensível a um último valor atípico, foi avaliada com os dados de antes de 2026 (seção 7).

---

## 6. Teste final com origem móvel

**Por que foi feito.** Este teste não fazia parte do desenho registrado: foi decidido depois de ver o resultado da seção 5, como análise complementar. O teste da seção 5 tem uma única origem, num 31/12 atípico, e mede o uso a meses do último dado. Com ele, não dá para saber se o erro maior veio dos modelos ou da origem e da distância. Para separar as duas coisas, o teste foi repetido como a validação: com as mesmas configurações congeladas, sem reescolher nada, reajustadas a cada 6 dias ao longo de 2026 e prevendo de 1 a 28 dias.

**Desenho.** A especificação de cada modelo é a escolhida com os dados até 31/12/2025, e só os parâmetros são reestimados em cada origem (como na validação, seção 2). A TOH do CISAM tem 46 origens, de janeiro a setembro. As séries do SIH têm 20 origens na TOH e 18 no TMP, de janeiro a abril. Nas séries do SIH, o teste supõe dados em dia, o que não acontece com o SIH. Ele mede a qualidade dos modelos em 2026, e não o uso com o atraso.

Como rodar: `rodar_teste.py --teste-final-movel` (resultados em `resultados/teste_final_movel/`) e `avaliar_teste_final.py --movel` (tabelas em `resultados/teste_final_movel/tabelas/`). A última origem é a anterior ao último dado observado, para que todo horizonte tenha pelo menos um valor a comparar.

**Erro relativo médio dos horizontes (%), com o modelo escolhido:**

| Série | Escolhido | Validação 2025 | 2026, origem móvel | Melhor ingênuo em 2026 | Cobertura 95% em 2026 |
|---|---|---:|---:|---:|---:|
| TOH do HUOC | LightGBM | 5,58 | 6,45 | 12,43 | 91% |
| TOH do PROCAPE | DHR | 5,82 | 5,22 | 6,92 | 98% |
| TOH do CISAM | LightGBM | 4,86 | 8,82 | 9,17 | 87% |
| TMP do HUOC | DHR | 11,47 | 14,97 | 17,29 | 88% |
| TMP do PROCAPE | LightGBM | 10,08 | 9,44 | 14,65 | 96% |
| TMP do CISAM | LightGBM | 11,53 | 11,21 | 18,52 | 96% |

**Os três modelos em 2026, com origem móvel (erro relativo médio dos horizontes, %):**

| Série | DHR | Prophet | LightGBM | Combinação (só informação, seção 7) |
|---|---:|---:|---:|---:|
| TOH do HUOC | 7,58 | 9,11 | **6,45** | 7,08 |
| TOH do PROCAPE | 5,22 | 7,79 | **4,74** | 5,32 |
| TOH do CISAM | **8,62** | 18,12 | 8,82 | 10,13 |
| TMP do HUOC | 14,97 | 13,29 | 13,88 | **12,42** |
| TMP do PROCAPE | 12,43 | **8,98** | 9,44 | 9,94 |
| TMP do CISAM | 14,99 | **10,88** | 11,21 | 11,53 |

- **Com dados em dia, 2026 se parece com 2025.** Em três séries, o erro de 2026 é igual ou menor que o da validação; na ocupação do HUOC, fica 16% acima. O modelo escolhido ganha do melhor ingênuo em 26 de 27 combinações de série e horizonte (na validação, 25 de 27) e só perde na ocupação do CISAM com 1 dia.
- **As duas exceções têm causa conhecida.** Na ocupação do CISAM, pesa a queda de janeiro a abril: com as origens desse período, o LightGBM erra 10,4%; com as de maio a setembro, 7,6%. No TMP do HUOC, a DHR erra 15,0%, contra 13,3% do Prophet e 13,9% do LightGBM. É a série em que a escolha ficou atrás dos outros dois em 2026, embora ainda ganhe do ingênuo em todos os horizontes.
- **O Prophet volta a ser o pior na ocupação** (7,8% a 18,1%), como na validação. O bom resultado dele no teste de uma origem veio daquela origem atípica, e não de um desempenho melhor em 2026.
- **Os intervalos de 95% cobrem de 87% a 98%**, perto do que cobriam em 2025.

**Conclusão.** Os modelos escolhidos continuam bons em 2026 quando os dados estão em dia. O erro maior do teste de uma origem vem da distância até o último dado e de a previsão ter partido de um fim de ano atípico. Por isso, **o erro que vale para a interface depende de quão recentes são os dados**:

| Série | Validação 2025 | 2026, dados em dia (origem móvel) | 2026, uma previsão feita em 31/12/2025 |
|---|---:|---:|---:|
| TOH do HUOC | 5,6 | 6,4 | 12,5 |
| TOH do PROCAPE | 5,8 | 5,2 | 14,0 |
| TOH do CISAM | 4,9 | 8,8 | 16,8 |
| TMP do HUOC | 11,5 | 15,0 | 19,3 |
| TMP do PROCAPE | 10,1 | 9,4 | 10,2 |
| TMP do CISAM | 11,5 | 11,2 | 13,1 |

(No TMP, a média das janelas de 3, 7, 14 e 28 dias.) Na ocupação do CISAM, que tem boletim diário, vale a coluna da origem móvel. No HUOC e no PROCAPE, com o SIH atrasado, valem o horizonte longo (seção 3: 6,4% a 7,6% na ocupação, com o modelo escolhido) e o teste de uma origem (12% a 14%). É esse o número que o texto do TCC apresenta como erro realista. Se o HUOC e o PROCAPE passarem a enviar o censo diário, o erro esperado cai para o da origem móvel.

---

## 7. Combinação dos três modelos (opção para a interface)

**Por que foi testada.** O teste final mostrou que a DHR é frágil quando o último dado é atípico, e o Prophet, o pior na validação, foi o melhor em 2026. Combinar modelos (a média das previsões) é uma prática comum para reduzir o risco de depender de um modelo só (FPP3, seção 13.4). A pergunta é se a combinação deveria substituir a escolha **na interface**. A escolha congelada continua valendo para a avaliação do TCC.

**Como foi avaliada.** Só com dados de antes de 2026, para não escolher com o teste final: a validação de 2025 e o horizonte longo (origens em 2024). A combinação é a média simples das previsões dos três modelos, e cada limite dos intervalos é a média dos limites (média de quantis). Sem pesos estimados, ela não usa os dados de avaliação para nada (`comparar_tres_modelos.py`, função `combinar`).

**Validação de 2025, contra o modelo escolhido:**

| Série | Escolhido | Erro do escolhido | Erro da combinação | Variação do erro | Winkler: escolhido / combinação | Cobertura 95% da combinação |
|---|---|---:|---:|---|---|---:|
| TOH do HUOC | LightGBM | 5,58 | 6,06 | +8,5% (p = 0,12) | 36,0 / 41,3 | 95% |
| TOH do PROCAPE | DHR | 5,82 | 5,62 | −3,1% (p = 0,34) | 34,6 / 35,4 | 97% |
| TOH do CISAM | LightGBM | 4,86 | 4,74 | −2,3% (p = 0,31) | 35,9 / 37,2 | 100% |
| TMP do HUOC | DHR | 11,47 | 11,72 | +1,8% (p = 0,82) | 65,0 / 74,3 | 89% |
| TMP do PROCAPE | LightGBM | 10,08 | 10,19 | +0,9% (p = 0,74) | 73,4 / 71,4 | 93% |
| TMP do CISAM | LightGBM | 11,53 | 12,95 | **+13,8%** (p = 0,01) | 80,0 / 93,2 | 97% |

**Horizonte longo:** na ocupação, a combinação não é a melhor em nenhuma faixa de distância. A 6–12 meses, erra 8,7% no HUOC, contra 6,6% do LightGBM, porque o Prophet degrada longe do último dado e puxa a média.

**Conclusão:** pelos dados de antes de 2026, a combinação **não se justifica**. Pela regra de empate do trabalho (p ≥ 0,05), ela empata com a escolha em cinco séries, inclusive na ocupação do HUOC (8,5% pior, p = 0,12), e é pior em uma, de forma significativa: o TMP do CISAM, porque o Prophet puxa a média para cima onde é fraco. Ela não é melhor em nenhuma. A recomendação é manter a escolha congelada também na interface. Adotar a combinação só por causa do teste final seria escolher com os dados de 2026.

**Em 2026, só como informação:** no teste com origem móvel (seção 6), a combinação só se destacou no TMP do HUOC (12,4% contra 15,0% da DHR) e ficou atrás do escolhido nas outras cinco séries. Esse dado fica registrado, mas não é usado para decidir.
