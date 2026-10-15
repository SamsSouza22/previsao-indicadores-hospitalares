# Análise das séries temporais

Esta etapa atende ao **objetivo específico 1** do pré-projeto:

> *"Analisar as séries temporais mensais da Taxa de Ocupação Hospitalar e do Tempo Médio de Permanência, no período disponibilizado, identificando tendências, variações, padrões sazonais e diferenças no comportamento dos indicadores entre as unidades."*

Ela também prepara a **meta 3**: *"implementar no mínimo dois modelos de previsão por indicador, **adequados às características das séries temporais**"*. Por isso, cada característica analisada termina com a sua consequência para a escolha dos modelos (seção 10).

O roteiro segue a referência metodológica do pré-projeto, Hyndman & Athanasopoulos, *Forecasting: Principles and Practice* (3ª ed., 2021). Tudo é gerado pelo script [`analise_series.py`](analise_series.py) a partir de `dados/base_consolidada/series_mensais.csv`. As figuras ficam em `resultados/figuras/`. As tabelas ficam em `resultados/tabelas/`, que não é versionada; os números delas estão reproduzidos neste relatório.

---

## 1. Visão geral

![Séries temporais](resultados/figuras/01_series_temporais.png)

| Série | Período | Meses | Média | DP | CV | Mínimo | Máximo |
|---|---|---:|---:|---:|---:|---|---|
| HUOC TOH (%) | 04/2008–12/2025 | 213 | 45,7 | 6,1 | 13% | 29,4 (06/2020) | 59,5 (05/2010) |
| PROCAPE TOH (%) | 04/2008–12/2025 | 213 | 81,2 | 11,5 | 14% | 43,9 (04/2020) | 111,8 (07/2008) |
| CISAM TOH (%) | 01/2017–12/2025 | 108 | 98,4 | 12,0 | 12% | 70,0 (07/2022) | 121,2 (04/2020) |
| HUOC TMP (dias) | 01/2008–12/2025 | 216 | 4,88 | 0,96 | 20% | 2,85 (10/2024) | 7,06 (01/2008) |
| PROCAPE TMP (dias) | 01/2008–12/2025 | 216 | 8,97 | 1,02 | 11% | 6,72 (12/2009) | 11,59 (04/2024) |
| CISAM TMP (dias) | 04/2014–12/2025 | 141 | 4,25 | 0,42 | 10% | 3,33 (02/2015) | 5,33 (12/2020) |

O que o gráfico mostra, série por série:

- **HUOC TOH:** é a ocupação mais baixa do complexo, em torno de 45%. Caiu na pandemia (mínimo de 29% em jun/2020) e sobe desde 2023, chegando a cerca de 51% em 2024–2025.
- **PROCAPE TOH:** ficou estável em torno de 90% entre 2013 e 2019. Despencou para 44% em abril/2020 e se estabilizou num **novo patamar, perto de 70%, sem voltar ao nível anterior**.
- **CISAM TOH:** é a ocupação mais alta, acima de 100% até 2020 (o censo conta leitos extras). Desde então cai em degraus: cerca de 109% → 95% → 87%.
- **HUOC TMP:** caiu de forma contínua de 7 para 3 dias entre 2008 e 2024. **Em 2025 subiu abruptamente** (média de 3,2 dias em 2024 contra cerca de 5,2 de fev a dez/2025), junto com a queda pela metade no número de altas. A mesma queda aparece na Tabela 8 do dashboard, então é uma mudança real.
- **PROCAPE TMP:** é o maior TMP do complexo (unidade cardiológica, casos complexos). Subiu de cerca de 8 para cerca de 10 dias, com um degrau em 2015.
- **CISAM TMP:** é a série mais estável (CV de 10%), em torno de 4,2 dias, com leve queda para 3,9 em 2024–2025.

---

## 2. Tendência

A decomposição STL (sazonal e de tendência por LOESS, versão robusta, período de 12 meses) separa cada série em tendência, sazonalidade e resíduo. Os gráficos estão em `resultados/figuras/03_stl_*.png`.

A **força da tendência** (FPP3, seção 4.3) varia de 0 a 1 e mede quanto da variação vem da tendência em comparação com o resíduo:

| Série | Força da tendência |
|---|---:|
| HUOC TOH | 0,61 |
| HUOC TMP | 0,90 |
| PROCAPE TOH | 0,75 |
| PROCAPE TMP | 0,82 |
| CISAM TOH | 0,61 |
| CISAM TMP | 0,52 |

Em todas as séries, **a maior parte da variação vem de mudanças lentas de nível**, e não do vai-e-vem mensal.

Essas mudanças **não são uma tendência linear**. São períodos estáveis separados por mudanças de patamar (seção 7). Uma reta ajustada sobre 2008–2025 extrapolaria movimentos que já se inverteram, como a queda do TMP do HUOC até 2024.

**Consequência para os modelos:** preferir modelos com **nível adaptativo** (suavização exponencial, ARIMA com diferenciação) a modelos com tendência determinística. Se houver componente de tendência, ela deve ser **amortecida**.

---

## 3. Sazonalidade

![Perfil sazonal](resultados/figuras/02_perfil_sazonal.png)

![Gráficos sazonais por ano](resultados/figuras/05_graficos_sazonais_por_ano.png)

| Série | Força da sazonalidade | Amplitude média | Pico | Vale | Kruskal-Wallis (p) |
|---|---:|---:|---|---|---:|
| HUOC TOH | **0,46** | 10,5 p.p. | mai | dez | < 0,001 |
| PROCAPE TOH | 0,15 | 7,1 p.p. | jul | dez | < 0,001 |
| CISAM TOH | 0,18 | 10,1 p.p. | abr | jul | 0,007 |
| HUOC TMP | 0,17 | 0,42 dia | dez | ago | 0,003 |
| PROCAPE TMP | 0,30 | 0,59 dia | abr | ago | 0,001 |
| CISAM TMP | 0,35 | 0,40 dia | dez | mar | 0,12 |

- **Existe sazonalidade.** O teste de Kruskal-Wallis compara os desvios em relação à tendência entre os 12 meses do ano e confirma diferença significativa em 5 das 6 séries. A exceção é o TMP do CISAM.
- **A sazonalidade é fraca a moderada.** A força fica entre 0,15 e 0,46, sempre abaixo de 0,64, o limiar usado pelo FPP3 para indicar diferenciação sazonal. A variação de nível ao longo dos anos pesa mais que o padrão do mês.
- **O padrão mais claro é a queda de dezembro** na ocupação do HUOC (−6,8 p.p.) e do PROCAPE (−5,6 p.p.). No HUOC há também uma subida de janeiro até maio. O efeito se repete ano após ano (figura 05) e é compatível com a redução de internações eletivas no fim do ano.
- **O CISAM tem calendário próprio:** pico em abril–maio e vale em julho. É coerente com uma maternidade, cujo volume depende do calendário de nascimentos e não do de cirurgias eletivas.
- **No TMP, a sazonalidade é pequena:** 0,4–0,6 dia, ou 5–7% do nível.

**Consequência para os modelos:**
- incluir sazonalidade de forma **parcimoniosa** (componente sazonal aditivo na suavização exponencial, termos de Fourier ou termos sazonais de baixa ordem no ARIMA);
- **não** aplicar diferenciação sazonal;
- comparar sempre com a versão sem sazonalidade, porque na maioria das séries ela pode não compensar os parâmetros extras (seção 9).

---

## 4. Autocorrelação

![ACF e PACF](resultados/figuras/04_acf_pacf.png)

- **Forte persistência:** a autocorrelação de lag 1 vai de 0,55 (CISAM TMP) a 0,90 (HUOC TMP). Um mês alto tende a ser seguido por outro mês alto.
- **Decaimento lento da ACF** no TMP do HUOC, no TMP do PROCAPE e na TOH do PROCAPE. É o padrão típico de série não estacionária, com nível que muda ao longo do tempo.
- **PACF com um pico dominante no lag 1** em todas as séries, típico de um processo autorregressivo de ordem 1. Há picos menores no lag 2 (TMP de HUOC e PROCAPE).
- Nas séries de TOH há **picos no lag 12** da ACF (HUOC) e **picos negativos nos lags 13–14** da PACF (HUOC e PROCAPE). É a assinatura da sazonalidade anual.
- O teste de **Ljung-Box** rejeita ruído branco em todas as séries (p < 0,001 no lag 24). Há estrutura temporal a ser modelada.

**Consequência para os modelos:** a estrutura sugere ARIMA de ordem baixa (p ≤ 2, q ≤ 2), possivelmente com um termo sazonal (P ou Q = 1).

---

## 5. Estacionariedade

Foram aplicados dois testes com hipóteses opostas:

- **ADF:** a hipótese nula é que a série **não** é estacionária.
- **KPSS:** a hipótese nula é que a série **é** estacionária.

O número de diferenças (`ndiffs`) segue o procedimento do FPP3: diferenciar até o KPSS não rejeitar a estacionariedade.

| Série | ADF (p) | KPSS nível (p) | Diferenças (d) | Diferenças sazonais (D) |
|---|---:|---:|:---:|:---:|
| HUOC TOH | 0,026 | > 0,10 | **0** | 0 |
| HUOC TMP | 0,32 | < 0,01 | **1** | 0 |
| PROCAPE TOH | 0,34 | < 0,01 | **1** | 0 |
| PROCAPE TMP | 0,47 | < 0,01 | **1** | 0 |
| CISAM TOH | 0,44 | < 0,01 | **1** | 0 |
| CISAM TMP | 0,003 | > 0,10 | **0** | 0 |

Os testes concordam em todas as séries. **A TOH do HUOC e o TMP do CISAM oscilam em torno de uma média estável. As outras quatro precisam de uma diferença.** Nenhuma precisa de diferenciação sazonal.

**Consequência para os modelos:** este é o ponto de partida da ordem do ARIMA (d = 0 ou 1, D = 0). Para as séries com d = 0 vale testar também d = 1, porque mudanças recentes de patamar (seção 7) podem tornar a média histórica um mau ponto de referência.

---

## 6. Variância e transformação

O lambda de Box-Cox estimado pelo método de Guerrero fica instável entre as séries (de −0,03 a 2,0) e sem padrão. Além disso:

- todas as séries variam numa faixa estreita em relação ao seu nível (CV de 10% a 20%);
- não há sinal de que a variância cresça com o nível. Os períodos mais voláteis (PROCAPE 2008–2013, pandemia) se explicam por eventos, não pelo nível da série.

**Consequência para os modelos:** trabalhar na **escala original**, sem transformação. Isso simplifica a interpretação e mantém os intervalos de previsão diretamente na unidade do indicador (% ou dias).

---

## 7. Mudanças de nível e valores atípicos

As mudanças de patamar foram detectadas por **segmentação binária na média** da série dessazonalizada, com penalidade BIC e segmentos de pelo menos 24 meses (tabela `03_regimes_nivel.csv`):

| Série | Regimes (média em cada período) |
|---|---|
| HUOC TOH | 04/2008–05/2011: 45,6 → 06/2011–02/2020: 46,2 → **03/2020–10/2023: 41,3** → **11/2023–12/2025: 51,2** |
| PROCAPE TOH | 04/2008–04/2013: 85,0 → 05/2013–03/2020: 89,8 → **04/2020–03/2022: 62,8** → **04/2022–12/2025: 70,2** |
| CISAM TOH | 01/2017–09/2020: 108,7 → **10/2020–03/2023: 95,2** → **04/2023–12/2025: 87,1** |
| HUOC TMP | 2008–03/2011: 6,0 → 04/2011–03/2016: 5,3 → 04/2016–02/2019: 5,1 → **03/2019–12/2025: 3,9** ⚠️ |
| PROCAPE TMP | 2008–02/2010: 8,1 → 03/2010–05/2015: 8,0 → **06/2015–02/2023: 9,5** → **03/2023–12/2025: 10,0** |
| CISAM TMP | 04/2014–09/2019: 4,2 → 10/2019–12/2023: 4,5 → **01/2024–12/2025: 3,9** |

⚠️ **O TMP do HUOC muda de novo em 2025** (de cerca de 3,2 para cerca de 5,2 dias). Como são só 12 meses, o algoritmo não separa esse período (exige 24). É a mudança mais recente e mais brusca de toda a base, e cai bem no período de teste.

Principais pontos:

- **A pandemia é a quebra comum a todas as séries de TOH**, mas cada hospital saiu dela de um jeito:
  - **PROCAPE:** perdeu cerca de 20 p.p. de forma permanente;
  - **HUOC:** se recuperou e passou do nível anterior a partir do fim de 2023;
  - **CISAM:** seguiu caindo em degraus.
- **Os regimes mais recentes são relativamente curtos:**
  - PROCAPE TOH: 45 meses desde abr/2022;
  - CISAM TOH: 33 meses desde abr/2023;
  - HUOC TOH: 26 meses desde nov/2023;
  - HUOC TMP: 11 meses no padrão de 2025.
- **Valores atípicos** são resíduos STL acima de 3 intervalos interquartis. Eles se concentram em três situações:
  - a pandemia (2020);
  - os primeiros anos muito voláteis do PROCAPE (2008–2013);
  - quedas pontuais do CISAM (jun–ago/2022 e jan–mar/2024, quando a TOH chegou a cerca de 70%).

  São eventos reais, não erros de dado. Por isso **não foram removidos**.

**Consequência para os modelos:**

1. **Janela de treino:** um modelo ajustado em 2008–2025 aprende uma série que mudou de comportamento várias vezes. Vale comparar na validação, como fator experimental:
   - **(a)** o histórico completo com uma **variável indicadora da pandemia**;
   - **(b)** apenas o regime mais recente.
2. **Robustez:** modelos de nível adaptativo (ETS, ARIMA com d = 1) se reajustam sozinhos depois de uma mudança de patamar. Modelos de média fixa, não.
3. **Expectativa realista:** nenhum modelo univariado antecipa uma mudança como a do TMP do HUOC em 2025, que vem de uma mudança de perfil do hospital. O erro nesse período deve ser relatado e discutido como limitação.

---

## 8. Diferenças entre as unidades

| | HUOC | PROCAPE | CISAM |
|---|---|---|---|
| Perfil | Hospital geral universitário | Cardiologia (alta complexidade) | Maternidade e neonatologia |
| TOH típica (recente) | ~51% | ~70% | ~87% |
| TMP típico (recente) | ~5,2 dias (2025) | ~10 dias | ~3,9 dias |
| Sazonalidade da TOH | Mais forte; sobe até maio, cai em dezembro | Fraca; cai em dezembro | Fraca; pico em abril–maio, vale em julho |
| Mudança na pandemia | Caiu e recuperou, acima do nível anterior | Caiu e não recuperou (novo patamar) | Queda contínua em degraus |
| Fonte da TOH | SIH (censo reconstruído) | SIH (censo reconstruído) | Boletim diário (censo real) |

As variações mensais têm **correlação fraca** no período comum, 2017–2025 (tabela `04_correlacao_variacoes.csv`):

- o maior valor é **0,35**, entre a TOH do HUOC e a do PROCAPE;
- todos os outros pares ficam abaixo de |0,25|;
- a TOH e o TMP de um mesmo hospital também quase não se correlacionam.

**As unidades se movem de forma independente.** Isso é coerente com perfis assistenciais muito diferentes.

**Consequência para os modelos:**
- modelar **cada série separadamente** (univariada);
- não há ganho esperado em modelos multivariados (VAR) nem em usar a série de um hospital para prever outro;
- os modelos devem ser escolhidos **por série**, como prevê a meta 5 do pré-projeto ("definir o modelo de melhor desempenho para cada série").

---

## 9. Previsibilidade: referências simples

Três previsões ingênuas, um passo à frente, nos últimos 36 meses (2023–2025), mostram quão difícil é cada série e qual é o patamar mínimo que os modelos precisam superar:

| Série | MAE ingênuo (mês anterior) | MAE ingênuo sazonal (mesmo mês do ano anterior) | MAE média dos últimos 12 meses | MAPE do ingênuo |
|---|---:|---:|---:|---:|
| HUOC TOH | **2,95** | 4,68 | 4,24 | 6,1% |
| PROCAPE TOH | 3,79 | **2,40** | 3,20 | 5,5% |
| CISAM TOH | **4,78** | 8,21 | 6,30 | 5,6% |
| HUOC TMP | **0,27** | 0,88 | 0,56 | 7,3% |
| PROCAPE TMP | 0,63 | 0,67 | **0,55** | 6,5% |
| CISAM TMP | **0,24** | 0,33 | 0,26 | 5,9% |

- Repetir o mês anterior já erra só 5–7% em média, efeito da forte persistência.
- O ingênuo sazonal só ganha na **TOH do PROCAPE**. Nas demais séries, as mudanças de nível pesam mais que o padrão do mês, o que confirma que a sazonalidade é secundária.
- No TMP do PROCAPE, a média dos últimos 12 meses ganha: a série oscila bastante em torno de um nível que muda devagar.

**Consequência para os modelos:** essas três referências entram na etapa 3 como **benchmarks obrigatórios** (FPP3, seção 5.2). Um modelo só é útil se superá-las. A métrica **MASE** (erro dividido pelo erro do ingênuo) permite comparar séries de escalas diferentes.

---

## 10. Síntese: modelos indicados para a etapa 3

### Características que orientam a escolha

| Característica | Evidência | Implicação |
|---|---|---|
| Nível que muda com o tempo, sem tendência linear | Força da tendência 0,52–0,90; regimes da seção 7 | Nível adaptativo; tendência, se houver, amortecida |
| Sazonalidade anual fraca a moderada | Força da sazonalidade 0,15–0,46; KW significativo em 5/6 | Sazonalidade parcimoniosa e opcional; sem diferenciação sazonal |
| Persistência forte, estrutura AR(1) | ACF lag 1 de 0,55 a 0,90; PACF com corte no lag 1 | ARIMA de ordem baixa |
| 4 séries não estacionárias | KPSS: d = 1 em 4 séries; D = 0 em todas | Diferenciação simples |
| Variância estável | Lambda de Guerrero instável; CV 10–20% | Escala original |
| Quebras (pandemia e regimes recentes) | Segmentação; resíduos atípicos em 2020 | Variável indicadora e/ou janela recente; modelos robustos |
| Séries independentes entre si | Correlação das variações ≤ 0,35 | Modelos univariados, escolhidos série a série |
| Séries curtas a médias (108–216 meses) | — | Modelos estatísticos clássicos; poucos parâmetros |

### Modelos propostos

| | Modelo | Por que se aplica a estas séries | Intervalo de incerteza |
|---|---|---|---|
| **Referências** | Ingênuo, ingênuo sazonal, média dos últimos 12 meses | Patamar mínimo de desempenho (seção 9) e base da MASE | Empírico |
| **Modelo 1** | **Suavização exponencial (ETS)**, com seleção automática por AICc entre erro aditivo, tendência nenhuma ou aditiva amortecida, e sazonalidade nenhuma ou aditiva | Nível adaptativo que se reajusta após quebras; sazonalidade incluída só se o AICc favorecer | Analítico (modelo em espaço de estados) |
| **Modelo 2** | **ARIMA / SARIMA**, ordens por AICc com d da seção 5, D = 0, p, q ≤ 3, P, Q ≤ 1 | Estrutura AR de ordem baixa e picos sazonais em torno do lag 12 (seção 4) | Analítico |
| **Modelo 3** | **Regressão harmônica dinâmica**: ARIMA com termos de Fourier (K = 1 a 3) e variável indicadora da pandemia | Representa a sazonalidade fraca com poucos parâmetros e trata a quebra de 2020 explicitamente | Analítico |
| Complementar | **Theta** ou **STL + ETS** (decomposição) | Métodos simples e robustos, com bom histórico em competições de séries mensais (M3) | Analítico / simulação |

Com isso, cada indicador terá **pelo menos três modelos além das referências**, acima do mínimo de dois exigido pela meta 3.

**Não recomendados como modelo principal:**
- **Redes neurais (LSTM) e gradient boosting:** com 108–216 observações por série, tendem a sobreajustar. A literatura de séries mensais curtas (competições M3/M4) mostra os métodos estatísticos com desempenho igual ou melhor. Podem entrar como experimento adicional, se houver tempo.
- **Prophet:** foi pensado para séries diárias com sazonalidades fortes e múltiplas, o que não é o caso aqui.

### Desenho da validação (proposta para a etapa 3)

- **Validação temporal com origem móvel**, janela de treino expansiva (FPP3, seção 5.10).
  - **Origens de teste:** os meses de jan/2024 a dez/2025.
  - **Horizontes:** 1 a 6 meses. A precisão é reportada em h = 1, 3 e 6.
- **Métricas pontuais:** MAE e RMSE na unidade do indicador, e **MASE** para comparar séries entre si. Isso atende à exigência de "no mínimo duas métricas" da meta 4.
- **Métricas dos intervalos:** cobertura dos intervalos de 80% e 95%, e Winkler score. O pré-projeto exige previsões com incerteza, então é preciso verificar se os intervalos são confiáveis.
- **Fator experimental:** janela de treino completa (com indicadora da pandemia) contra janela recente, nas séries com quebra recente.
- **Teste final fora da amostra:** a TOH do CISAM de jan–set/2026, reservada na etapa 1, comparada com as previsões feitas com dados até dez/2025.

---

## Limitações desta análise

- A TOH do CISAM é a série mais curta (108 meses, 9 ciclos anuais), com 11 meses parciais e 2 imputados. As estimativas de sazonalidade dessa série são as menos precisas.
- A segmentação de nível exige regimes de pelo menos 24 meses. Mudanças mais curtas, como o TMP do HUOC em 2025, foram identificadas visualmente.
- A ausência de transformação e a escolha de sazonalidade parcimoniosa são indicações desta análise e serão confirmadas pela validação na etapa 3.
