# Relatório da etapa 3 — modelos de previsão diária de TOH e TMP

Este relatório reúne **tudo o que foi feito na etapa 3**, na ordem em que foi feito: o que foi testado, por que, como e o que se concluiu em cada passo. Os relatórios parciais continuam disponíveis para quem quiser todas as tabelas por horizonte:

- [`RESULTADOS_JANELA_3_ANOS.md`](RESULTADOS_JANELA_3_ANOS.md): primeiro teste;
- [`RESULTADOS_HISTORICO_COMPLETO.md`](RESULTADOS_HISTORICO_COMPLETO.md): treino com todo o histórico;
- [`../02_analise/ANALISE_PERIODO_TREINO.md`](../02_analise/ANALISE_PERIODO_TREINO.md): análise das mudanças de comportamento, da pandemia e das datas especiais;
- [`RESULTADOS_PERIODO_TREINO.md`](RESULTADOS_PERIODO_TREINO.md): período de treino, pandemia, calendário, ajustes dos modelos e LightGBM;
- [`RESULTADOS_HORIZONTE_LONGO.md`](RESULTADOS_HORIZONTE_LONGO.md): o modelo usado longe do último dado, com previsões de até um ano;
- [`RESULTADOS_TRES_MODELOS.md`](RESULTADOS_TRES_MODELOS.md): **desenho final** com três modelos, sensibilidade do LightGBM, teste final em 2026 (uma origem e origem móvel) e combinação dos três modelos (passo 12).

> **Este relatório é o registro da exploração.** O desenho final do TCC usa só três modelos (DHR com `d = 1`, Prophet com tendência até 365 dias e LightGBM), todos com todo o histórico, e foi testado em 2026 com a escolha congelada antes. Ele está no passo 12 e em `RESULTADOS_TRES_MODELOS.md`. O veredito abaixo é o do passo 10, antes dessa simplificação.

## Sumário

- [Veredito](#veredito)
- [1. Objetivo e ponto de partida](#1-objetivo-e-ponto-de-partida)
- [2. O problema de previsão](#2-o-problema-de-previsão)
- [3. Os modelos](#3-os-modelos)
- [4. Como os modelos foram avaliados](#4-como-os-modelos-foram-avaliados)
- [5. Passo a passo dos experimentos](#5-passo-a-passo-dos-experimentos)
- [6. Catálogo dos experimentos](#6-catálogo-dos-experimentos)
- [7. Ressalvas e limitações](#7-ressalvas-e-limitações)
- [8. Próximos passos](#8-próximos-passos)
- [9. Reprodutibilidade](#9-reprodutibilidade)
- [10. Referências](#10-referências)
- [Apêndice A. Glossário](#apêndice-a-glossário)
- [Apêndice B. Especificações escolhidas](#apêndice-b-especificações-escolhidas)

---

## Veredito

**Configuração recomendada por série**, escolhida pela regra da seção 4.5 na validação de 2025, já com o modelo de aprendizado de máquina (passo 10):

| Série | Modelo | Treino | Calendário ampliado | Erro relativo | Winkler relativo | Cobertura 95% |
|---|---|---|---|---:|---:|---:|
| TOH do HUOC | LightGBM | Todo o histórico, sem a pandemia | não | 5,56% | 35,2 | 93% |
| TOH do PROCAPE | Regressão harmônica dinâmica | Todo o histórico, sem a pandemia | sim | 5,52% | 34,0 | 96% |
| TOH do CISAM | Regressão harmônica dinâmica | Desde 2023 | não | 4,96% | 31,7 | 99% |
| TMP do HUOC | Regressão harmônica dinâmica | Todo o histórico | sim | 10,90% | 61,7 | 95% |
| TMP do PROCAPE | LightGBM | Todo o histórico | sim | 10,08% | 72,3 | 94% |
| TMP do CISAM | LightGBM | Todo o histórico | não | 11,53% | 80,0 | 97% |

Erro e Winkler são médias dos horizontes, divididas pela média observada. "Sem a pandemia" quer dizer sem os dias de mar/2020 a dez/2022.

**Em resumo:**

1. **Dois modelos dividem as séries: a regressão harmônica dinâmica e o LightGBM.** O LightGBM, um modelo de aprendizado de máquina (*gradient boosting* com árvores de decisão), entrou no passo 10 e mudou a recomendação em quatro séries. Na ocupação do HUOC, erra 14% menos que a recomendação anterior (p = 0,02). No TMP do PROCAPE e do CISAM, substituiu o Prophet. Na ocupação do CISAM, a regra passou para a DHR desde 2023.
2. **Ocupação:** o erro vai de 3% a 8% conforme o horizonte. A recomendação erra de 5% a 50% menos que a melhor previsão ingênua; a exceção é o CISAM com 28 dias de antecedência (+3%).
3. **TMP:** a DHR no HUOC e o LightGBM no PROCAPE e no CISAM, com cobertura de 94% a 97% no intervalo de 95%.
4. **Uma alternativa quase sem escolhas: o LightGBM com todo o histórico em todas as séries.** Ele fica praticamente igual à recomendação em quatro séries e passa no Model Confidence Set em 11 de 12 casos. Perde no TMP do HUOC e no intervalo da ocupação do CISAM, que fica largo demais.
5. **Acertar o modelo pesa mais que o período de treino.** O período só importa quando o modelo "volta ao passado": a regressão harmônica dinâmica com `d = 0` ou o Prophet com a tendência travada nos primeiros 80% do treino. O LightGBM, que prevê o desvio em relação ao nível recente, quase não depende do período.
6. **O calendário ampliado é opcional.** Quando a especificação escolhida não muda, ele altera o erro médio em menos de 5%, para cima ou para baixo, e tende a ajudar nos dias especiais.
7. **O Model Confidence Set confirma a recomendação nos 12 casos** (6 séries × 2 critérios; seção 4.6 e passo 10).
8. **Longe do último dado, o erro cresce.** É o caso do SIH, que chega com meses de atraso. Na ocupação, o melhor modelo erra de 6% a 11% a 2–12 meses do último dado, e o LightGBM é o mais robusto (passo 11).

**Erro relativo por horizonte da configuração recomendada (%).** Na TOH, o horizonte é a antecedência em dias. No TMP, é a janela de k dias prevista. São valores de 2025, uma estimativa otimista (seção 7):

| Série | 1 | 3 | 7 | 14 | 28 |
|---|---:|---:|---:|---:|---:|
| TOH do HUOC | 4,0 | 5,1 | 5,7 | 6,5 | 6,6 |
| TOH do PROCAPE | 3,1 | 4,6 | 5,4 | 6,7 | 7,8 |
| TOH do CISAM | 3,0 | 4,5 | 5,0 | 6,1 | 6,1 |
| TMP do HUOC | | 14,4 | 13,9 | 9,2 | 6,1 |
| TMP do PROCAPE | | 16,0 | 9,7 | 7,9 | 6,6 |
| TMP do CISAM | | 19,1 | 13,1 | 8,7 | 5,3 |

As decisões que ficam para o orientador estão na seção 8.

---

## 1. Objetivo e ponto de partida

### 1.1 Objetivo

O TCC prevê dois indicadores hospitalares do Complexo Hospitalar da UPE, em Recife, para mostrar as previsões numa interface web com **intervalos de incerteza**. Os indicadores são previstos por dia em três hospitais:

| Hospital | Perfil |
|---|---|
| **HUOC** (Hospital Universitário Oswaldo Cruz) | hospital geral |
| **PROCAPE** (Pronto-Socorro Cardiológico de Pernambuco) | cardiologia |
| **CISAM** (Centro Integrado de Saúde Amaury de Medeiros) | maternidade |

Os dois indicadores seguem a Portaria SAS/MS nº 312/2002:

- **TOH** (taxa de ocupação hospitalar) = pacientes-dia ÷ leitos-dia × 100 (%);
- **TMP** (tempo médio de permanência) = dias de permanência ÷ saídas (dias).

A etapa 3 tem uma pergunta central: **qual modelo, treinado de que forma, prevê melhor cada indicador de cada hospital?** A resposta precisa valer tanto para o valor previsto quanto para o intervalo.

### 1.2 Por que previsão diária

O pré-projeto previa previsões mensais. A análise das séries mensais (etapa 2) mostrou que elas trazem pouca informação para a previsão. Além disso, o orientador pediu previsões **por dia**. A base passou a ser diária, e **não há mais previsão mensal** no trabalho.

### 1.3 Os dados (etapa 1)

A base diária é `dados/base_consolidada/series_diarias.csv`, montada por `01_coleta_dados/consolidar_diario.py`. A metodologia completa está em [`METODOLOGIA_DADOS.md`](../01_coleta_dados/METODOLOGIA_DADOS.md).

| Série | Fonte | Início | Dias sem registro (retirados) |
|---|---|---|---|
| TOH do HUOC e do PROCAPE | SIH/SUS (DATASUS): o censo diário é reconstruído a partir das datas de internação e de alta das AIHs, e os leitos vêm do CNES | jan/2008 | — |
| TOH do CISAM | Boletins diários do hospital (censo real dos setores de internação) | jan/2017 | 136 |
| TMP dos três hospitais | SIH/SUS: soma dos dias de permanência das altas do dia ÷ número de altas do dia | jan/2008 (CISAM: abr/2014) | 18 (PROCAPE) |

- **Os dias sem registro foram retirados, sem imputação**, por decisão tomada na etapa 1. Os modelos lidam com essas lacunas (seção 3).
- **Todos os dados vão até 31/12/2025.** A TOH do CISAM de jan a set/2026 (boletins) está **reservada para o teste final** e não foi usada em nenhum passo desta etapa.
- O Dashboard DCHU da UPE, que publica os indicadores anuais, foi usado só para conferir as séries reconstruídas.

### 1.4 O que veio da etapa 2

A [análise das séries diárias](../02_analise/ANALISE_SERIES_DIARIAS.md) definiu o que os modelos precisavam tratar:

| Característica da série | Consequência para o modelo |
|---|---|
| Duas sazonalidades: semana e ano | Modelos com sazonalidade múltipla |
| Efeitos fortes de feriado e de fim de ano (HUOC: −7,8 p.p. num feriado; −17 p.p. de 24 a 31/12 em todas as TOH) | Variáveis de calendário como regressores |
| TOH persistente, com nível que muda ao longo dos anos | ARIMA nos erros ou nível adaptativo |
| TMP do dia dominado por ruído: mesmo a melhor referência erra cerca de um terço do valor | Prever o TMP de uma janela de dias, não de um dia |
| Lacunas na TOH do CISAM | Modelos que aceitam lacunas |
| Hospitais independentes entre si (correlação dos resíduos ≤ 0,36) | **Cada série é modelada separadamente** |

Com isso, a etapa 2 indicou três modelos: regressão harmônica dinâmica, MSTL + ETS/ARIMA e Prophet. Ela citou também o *gradient boosting* como opção complementar, e um modelo dessa família, o LightGBM, entrou no passo 10.

---

## 2. O problema de previsão

### 2.1 Decisões de partida

Antes do primeiro teste, ficou definido:

- **horizontes de 1, 3, 7, 14 e 28 dias**;
- o TMP previsto **em janelas de 3, 7, 14 e 28 dias** (sem o TMP de um único dia);
- **sem previsão mensal**;
- **três famílias de modelos**, com cada hospital testado individualmente em cada modelo; só no fim se descobre qual modelo se encaixa melhor em cada hospital. Um quarto modelo, de aprendizado de máquina, entrou depois (passo 10);
- uma pasta própria para a etapa (`03_modelagem/`).

### 2.2 Os 15 alvos

Cada alvo é a série de **um** indicador de **um** hospital. Cada modelo é ajustado a cada alvo **isoladamente**.

| Alvo | O que é | Como é previsto |
|---|---|---|
| `<HOSPITAL>_TOH` | TOH do dia (%) | Na origem t, prevê a TOH dos dias t + 1, t + 3, t + 7, t + 14 e t + 28 |
| `<HOSPITAL>_TMP_<k>d`, com k = 3, 7, 14, 28 | TMP dos k dias que terminam na data: soma das permanências ÷ soma das altas | Na origem t, prevê o TMP dos k dias seguintes (t + 1 a t + k) |

São 3 alvos de TOH e 12 de TMP. **Por que o TMP em janelas:** o TMP de um único dia é a média de poucas altas, às vezes nenhuma, e oscila demais. Somar as altas de k dias estabiliza a média: na etapa 2, a referência ingênua errava 31–44% no TMP do dia e 13–21% no TMP de 7 dias.

---

## 3. Os modelos

Todos os modelos têm a mesma interface (`especificar` e `prever`, em `modelos/`) e devolvem, para cada dia futuro, o valor previsto e os intervalos de 80% e 95%.

### 3.1 Referências (não concorrem)

| Referência | Previsão |
|---|---|
| **Ingênuo** | O último valor observado. No TMP de k dias, o TMP dos k dias até a origem |
| **Ingênuo sazonal** (só TOH) | O valor do mesmo dia da semana na última semana |
| **Ingênuo anual** (só no horizonte longo, passo 11) | O valor do mesmo dia da semana 52 semanas antes da data prevista (104, se essa data ainda não tinha sido observada na origem) |

**Por quê:** são o patamar mínimo (FPP3, seção 5.2). Um modelo que não as supera não tem utilidade. O ingênuo sazonal também é a escala da MASE (seção 4.3).

### 3.2 Regressão harmônica dinâmica (DHR)

É uma regressão com erros ARIMA (FPP3, seções 10.5 e 12.1):

  y_t = β · x_t + η_t,  com η_t ~ ARIMA(p, d, q)

Os regressores x_t são:

- **dia da semana:** 6 variáveis indicadoras, com a segunda-feira como referência;
- **sazonalidade anual:** K pares de termos de Fourier, seno e cosseno de período 365,25 dias;
- **calendário:** feriado, véspera, dia seguinte, 24 a 31/12 e o período da Covid (mar/2020 a dez/2021). No calendário ampliado entram mais quatro variáveis (seção 3.5).

Nos alvos de janela, cada regressor é a média das k datas da janela (por exemplo, a fração de feriados nos 7 dias).

**Especificação**, escolhida **uma vez**, só com dados anteriores à validação:

1. `d` (diferenciação) pelo teste KPSS: a série é diferenciada até o teste não rejeitar a estacionariedade, como em `forecast::ndiffs` (Hyndman & Khandakar, 2008; Kwiatkowski et al., 1992);
2. K ∈ {2, 4, 6, 8} pelo AICc (Hurvich & Tsai, 1989), com erros ARIMA(1, d, 1);
3. p ≤ 3 e q ≤ 2 pelo AICc.

Com `d = 0`, o modelo tem uma constante e volta para a média do treino. Com `d = 1`, parte do nível mais recente. Em cada origem, só os parâmetros são reestimados. Se o otimizador não converge ou o intervalo sai infinito, o ajuste é refeito com o otimizador de Powell.

**Por quê:** é o único modelo clássico que trata **ao mesmo tempo** as duas sazonalidades e os efeitos de calendário. Ele aceita lacunas, porque o modelo de espaço de estados usa o filtro de Kalman.

**Implementação:** `SARIMAX` do statsmodels (Seabold & Perktold, 2010). Código em `modelos/dhr.py`.

### 3.3 MSTL + ETS e MSTL + ARIMA

O modelo é ajustado em quatro passos (FPP3, seção 12.1; Bandara, Hyndman & Bergmeir, 2025):

1. A **MSTL** separa do treino a sazonalidade semanal (período 7) e a anual (365). Ela aplica a STL (Cleveland et al., 1990) para cada período, na versão robusta. Nos alvos de janela de 7, 14 e 28 dias, só a anual é usada, porque o ciclo da semana some na janela.
2. **O componente anual é suavizado** por 4 pares de termos de Fourier.
3. A série sem sazonalidade é prevista por um **ETS** ou por um **ARIMA**:
   - o ETS é escolhido entre ANN, AAN e AAdN pelo AICc (Hyndman et al., 2008);
   - no ARIMA, `d` vem do KPSS e p e q vêm do AICc.
4. Na previsão, a sazonalidade semanal repete a última semana, e a anual sai dos termos de Fourier nas datas futuras.

Os intervalos vêm do ETS ou do ARIMA e tratam a sazonalidade como conhecida, como o `decomposition_model` do FPP3. Os dias sem registro são interpolados só para a decomposição.

**Por quê:** separa as duas sazonalidades e deixa o nível se adaptar sozinho pelo ETS ou ARIMA. Não usa feriados, o que serve de comparação com a DHR. Código em `modelos/mstl.py`.

### 3.4 Prophet

O Prophet (Taylor & Letham, 2018; FPP3, seção 12.2) é um modelo aditivo:

  y(t) = tendência(t) + sazonalidade semanal(t) + sazonalidade anual(t) + β · calendário(t) + erro

- **Tendência:** linear por partes. Por padrão, há 25 pontos de mudança, distribuídos pelos **primeiros 80% do treino**.
- **Sazonalidades:** séries de Fourier, de ordem 3 na semana e 10 no ano. A semanal é desligada nos alvos de janela de 7, 14 e 28 dias.
- **Calendário:** as mesmas variáveis da DHR, menos o dia da semana, que a sazonalidade semanal já cobre.
- **Intervalos:** quantis de 1.000 simulações, que incluem a incerteza da tendência e do ruído.
- **Lacunas:** os dias sem registro ficam de fora do treino, o que o Prophet aceita.

Os hiperparâmetros estão nos valores padrão, com uma exceção testada no passo 8 (a faixa dos pontos de mudança).

**Por quê:** o Prophet foi desenhado para séries diárias com sazonalidade semanal e anual, feriados e lacunas, o caso exato deste trabalho. Código em `modelos/prophet_modelo.py`.

### 3.5 Variáveis de calendário

| Grupo | Variáveis | Onde entra |
|---|---|---|
| **Base** (desde o primeiro teste) | Feriados nacionais, estaduais (PE) e municipais (Recife), pelo pacote `holidays` mais a lista municipal; segunda e terça de Carnaval; véspera e dia seguinte de feriado; 24 a 31/12; Covid (mar/2020 a dez/2021) | DHR, Prophet e LightGBM |
| **Calendário ampliado** (passo 6) | `carnaval`: sexta, sábado e domingo de Carnaval e Quarta-feira de Cinzas<br>`ponto_facultativo`: Quinta-feira Santa, Corpus Christi e Dia do Servidor Público (28/10)<br>`sao_joao`: 20 a 30/6<br>`inicio_janeiro`: 2 a 7/1 | DHR, Prophet e LightGBM, nos experimentos `_calendario` |

As datas ficam em `01_coleta_dados/consolidar_diario.py` (`feriados` e `datas_especiais`), para que a base e os modelos usem as mesmas definições.

### 3.6 LightGBM (aprendizado de máquina)

O LightGBM (Ke et al., 2017) é uma implementação de *gradient boosting* com árvores de decisão (Friedman, 2001): o modelo soma centenas de árvores pequenas, e cada uma corrige o erro das anteriores. Essa família venceu a competição M5 de previsão (Makridakis, Spiliotis & Assimakopoulos, 2022). Entrou no passo 10.

- **Um só modelo para todos os horizontes**, com o horizonte como variável (na classificação de Ben Taieb et al., 2012, a estratégia direta usaria um modelo por horizonte). Cada linha de treino é um par (dia s, horizonte h) do histórico, com as variáveis conhecidas no dia s e o valor observado em s + h. Só entram pares com s + h até a origem.
- **Alvo relativo ao nível:** árvores não extrapolam. Prevendo o valor, o modelo nunca passaria do maior nível do treino, e as séries mudam de nível. Por isso, o alvo é o **desvio em relação à média dos 28 dias até s**. A previsão volta à escala original somando a média dos 28 dias até a origem.
- **Variáveis:** o horizonte; o último valor e as médias de 7, 91 e 365 dias (menos a média de 28); o valor do último dia com o mesmo dia da semana da data prevista; a média de 7 dias em torno da mesma data do ano anterior; o dia da semana e o dia do ano da data prevista; e o calendário da seção 3.5. No TMP, o calendário é a média da janela, como na DHR.
- **Intervalos:** regressão quantílica, com um modelo para cada quantil (2,5%, 10%, 50%, 90% e 97,5%). O previsto é a mediana.
- **Calibração dos intervalos (CQR).** Sem ela, os intervalos saem estreitos demais, porque os quantis se ajustam ao treino e subestimam a incerteza fora dele. A regressão quantílica conformalizada (Romano, Patterson & Candès, 2019) corrige isso:
  1. em 4 cortes trimestrais do último ano de treino da especificação, os modelos dos quantis são treinados até o corte e preveem os 91 dias seguintes;
  2. o escore de cada previsão é quanto o valor observado fica fora do intervalo (negativo se fica dentro);
  3. a correção de cada nível e horizonte é um quantil desses escores, somado aos dois lados do intervalo.

  A previsão pontual não muda. A calibração foi incluída depois de ver a cobertura de 2025 (passo 10).
- **Especificação**, escolhida uma vez, com os dados anteriores à validação: hiperparâmetros fixos, sem ajuste fino (taxa de aprendizado 0,05, 31 folhas, pelo menos 40 linhas por folha); número de árvores por parada antecipada no último ano do treino; e as correções da calibração. Em cada origem, as árvores são treinadas de novo com os dados até ela.

**Por quê:** as séries são longas (de 3 mil a 6,5 mil dias), e os efeitos de calendário, dia da semana e época do ano se combinam. As árvores aprendem essas interações sem que elas precisem ser escritas no modelo. As redes neurais (LSTM e similares) ficaram de fora: com alguns milhares de dias por série, pedem muito ajuste fino e, nas competições de previsão com séries assim, não superaram as árvores.

**Implementação:** LightGBM 4.7.0, pela interface nativa (`lgb.train`). Código em `modelos/gbm.py`.

---

## 4. Como os modelos foram avaliados

### 4.1 Origem móvel

A validação simula o uso real (FPP3, seção 5.10; Tashman, 2000):

1. escolhe-se um dia de **origem**;
2. o modelo é **reajustado só com os dados até a origem**;
3. ele prevê os 28 dias seguintes;
4. cada previsão é comparada com o valor observado depois.

As origens ficam **a cada 6 dias**. Com um passo de 7, cada horizonte cairia sempre no mesmo dia da semana (o de 1 dia só às segundas, por exemplo). Com 6, as origens percorrem a semana inteira.

Em todos os experimentos, a **especificação** (ordem do ARIMA, termos de Fourier, tipo de ETS) é escolhida **uma vez**, com os dados anteriores à validação. Em cada origem, só os parâmetros são reestimados. Nenhum dado posterior à origem é usado.

### 4.2 Treino, validação e teste final

| Conjunto | Período | Uso |
|---|---|---|
| Treino | Do início do treino de cada experimento até cada origem | Ajustar os modelos |
| Escolha da especificação | Do início do treino até 31/12/2024 (no primeiro teste, 2021–2023) | Ordem do ARIMA, K, tipo de ETS |
| **Validação** | **2025**: 61 origens, de 31/12/2024 a 26/12/2025, com 57 a 61 previsões por horizonte | **Comparar modelos e configurações** |
| Teste final | TOH do CISAM, jan a set/2026 (reservada) | Confirmar o modelo escolhido sem escolher de novo (etapa seguinte). Uma única origem em 31/12/2025, com previsões até 30/09/2026. Já está preparado (`rodar_teste.py --teste-final` e `avaliar_teste_final.py`) e só roda depois de congelar a escolha |
| Horizonte longo | Origens em 2024, previsões de até 365 dias, valores observados até dez/2025 | Medir o erro longe do último dado (passo 11) |

**Conjunto comum:** todos os modelos são avaliados nas mesmas combinações de alvo, origem e horizonte. Se um modelo falha numa origem, ela sai da comparação de todos.

### 4.3 Métricas

| Métrica | Definição | Para que serve |
|---|---|---|
| **MAE** | Média de \|previsto − real\| | Erro na unidade do indicador (p.p. ou dias) |
| **RMSE** | Raiz da média de (previsto − real)² | Pesa mais os erros grandes |
| **MASE** | MAE ÷ MAE do ingênuo sazonal nos 3 anos anteriores à validação (Hyndman & Koehler, 2006) | Compara séries e horizontes diferentes. Abaixo de 1, o modelo é melhor que a referência |
| **Erro relativo** | MAE ÷ média do valor observado × 100 | Compara experimentos com escalas de MASE diferentes. É o critério pontual da escolha |
| **Redução sobre o ingênuo** | 1 − MAE do modelo ÷ MAE do ingênuo | Quanto o modelo ganha da referência |
| **Cobertura 80% / 95%** | % dos valores observados dentro do intervalo | Um intervalo de 95% deveria conter cerca de 95% dos valores |
| **Escore de Winkler** (Winkler, 1972) | W = (u − l) + (2/α)·(l − y)⁺ + (2/α)·(y − u)⁺, com α = 0,05 no intervalo de 95% | Avalia o intervalo: soma a largura a uma penalidade para cada valor fora dele. Pune tanto o intervalo largo demais quanto o estreito que erra. É uma regra de pontuação própria para intervalos (Gneiting & Raftery, 2007) |
| **Winkler relativo** | W médio ÷ média observada × 100 | Critério do intervalo na escolha |

O MAPE não foi usado porque há dias com TMP igual a zero.

### 4.4 Teste de Diebold-Mariano

Para saber se a diferença entre duas configurações é maior que o ruído, usa-se o teste de Diebold e Mariano (1995):

1. em cada origem, calcula-se a perda de cada configuração: o erro absoluto ou o escore de Winkler, dividido pela média observada do alvo no horizonte e, depois, com a média dos horizontes;
2. d_t = perda_A − perda_B; a hipótese nula é E[d_t] = 0;
3. a variância da média de d_t é estimada por **Newey-West com 4 defasagens** (Newey & West, 1987). As origens ficam a 6 dias uma da outra, e o horizonte vai até 28 dias, então as previsões de origens até 4 passos distantes se sobrepõem;
4. aplica-se a **correção de Harvey, Leybourne e Newbold** (1997) para amostras pequenas, com h = 5, e a estatística é comparada com uma t de n − 1 graus de liberdade.

Com 61 origens, o teste separa bem diferenças grandes, mas não diferenças de poucos por cento. Os p-valores não são corrigidos para comparações múltiplas (seção 7).

### 4.5 Regra de escolha da melhor configuração

Uma **configuração** é a combinação de modelo, período de treino e calendário. A regra, implementada em `recomendacao()` no script `comparar_inicio_treino.py`, é:

1. Só entram as configurações avaliadas em todos os horizontes da série.
2. São **candidatas** as que ficam até **10% acima da melhor nos dois critérios**: erro relativo e Winkler relativo. Por quê:
   - **dois critérios** porque a interface mostra o intervalo, e um modelo de erro baixo pode ter um intervalo ruim;
   - **margem de 10%** porque diferenças menores entre configurações parecidas são, em boa parte, sorte da seleção no próprio ano de validação.
3. Se nenhuma configuração da série fica dentro da margem nos dois critérios, fica a **mais equilibrada**: a de menor pior excesso entre os dois critérios.
4. Se uma configuração é candidata **nos três hospitais** de um indicador, ela vale para os três. Uma regra única é mais fácil de justificar e depende menos do acaso. Se não houver, cada série fica com a sua.
5. **Desempate:** a menor soma dos excessos sobre a melhor nos dois critérios. Quando uma variante dá resultado idêntico ao do modelo original (passo 8), fica o original.

A regra foi definida depois de ver os primeiros resultados de 2025 (passo 7). Ela é uma proposta, e não um critério fixado de antemão (seção 7).

### 4.6 Model Confidence Set

A margem de 10% da regra é uma escolha nossa, e o teste de Diebold-Mariano compara só pares de configurações. O **Model Confidence Set** (MCS; Hansen, Lunde & Nason, 2011) responde à pergunta da escolha de forma formal: quais configurações **não são significativamente piores que a melhor**, considerando todas as comparações ao mesmo tempo. O MCS foi usado para conferir a recomendação (passos 9 e 10), sem mudar a regra.

1. Para cada série e critério, entram as configurações distintas avaliadas em todos os horizontes: de 49 a 59 por série com o LightGBM, e de 40 a 49 antes dele. Uma variante idêntica ao modelo original entra uma vez só.
2. As perdas por origem são as mesmas do teste de Diebold-Mariano.
3. Testa-se a hipótese de que todas as configurações restantes têm a mesma perda esperada, com a estatística T_R: a maior diferença padronizada entre duas delas.
4. A variância e a distribuição da estatística vêm de um **bootstrap de blocos móveis** (Künsch, 1989), com blocos de 5 origens e 5.000 repetições. Os blocos preservam a correlação entre origens vizinhas, a mesma que motivou as 4 defasagens do teste de Diebold-Mariano.
5. Se a hipótese é rejeitada, sai a configuração de maior perda padronizada, e o teste se repete com as restantes.
6. O p-valor de cada configuração é o maior p-valor dos testes feitos até ela sair. Ficam no **conjunto de 90%** as que têm p-valor de pelo menos 0,10.

O MCS controla o acaso da comparação entre muitas configurações. Ele não resolve o otimismo de ter definido os ajustes e a regra depois de ver 2025: isso só o teste final resolve (seção 7). Implementação: `_mcs` e `conjunto_confianca` em `comparar_inicio_treino.py`; a tabela sai em `resultados/periodo_treino/tabelas/mcs.csv`.

---

## 5. Passo a passo dos experimentos

### Passo 1 — Primeiro teste: janela de treino de 3 anos

**Por quê:** era o desenho proposto na etapa 2. O treino usa os 3 anos anteriores a cada origem, para acompanhar o nível recente das séries. O teste foi em 2024–2025.

**Desenho:**

- 122 origens, de 31/12/2023 a 26/12/2025;
- especificação escolhida com 2021–2023;
- os quatro modelos e as duas referências em todos os 15 alvos.

**Resultados** (detalhes em [`RESULTADOS_JANELA_3_ANOS.md`](RESULTADOS_JANELA_3_ANOS.md)):

| Hospital | TOH | TMP |
|---|---|---|
| **HUOC** | DHR em todos os horizontes; erra 46% menos que o ingênuo, em média | DHR ≈ Prophet até 14 dias; em 28 dias, nenhum modelo bate o ingênuo |
| **PROCAPE** | DHR até 7 dias; Prophet em 14 e 28 dias | DHR em 3 e 7 dias; Prophet em 14 e 28 dias |
| **CISAM** | DHR, com ganho pequeno (6%) sobre o ingênuo; em 28 dias, o ingênuo vence | Prophet de 3 a 14 dias; em 28 dias, o ingênuo vence |

- **Intervalos:** a DHR e a MSTL ficam perto do nominal, com cobertura de 87% a 96% no intervalo de 95%. Os do Prophet são estreitos demais: no TMP de 28 dias, a cobertura cai para 50–67%.
- **A MSTL + ARIMA é melhor que a MSTL + ETS**, mas nenhuma das duas é a melhor em nenhuma série.

**Correções feitas durante o teste:**

1. **DHR:** 7 dos 1.830 ajustes não convergiram, e alguns deram previsões absurdas, da ordem de −7,9 × 10¹⁴. A partir daí, o ajuste passou a ser refeito com o otimizador de Powell quando falha.
2. **MSTL:** com 3 anos de treino, o componente anual sai "serrilhado", porque cada dia do ano é estimado com 3 valores. Repetir esse componente fazia a MSTL errar o dobro do ingênuo. Ele passou a ser suavizado por 4 pares de Fourier, e o erro de 1 dia na TOH do CISAM caiu de 12,2 para 3,2 p.p. *Ressalva:* esse diagnóstico usou origens do período de teste.
3. **Conjunto comum:** todos os modelos passaram a ser avaliados nas mesmas origens.

### Passo 2 — Treino com todo o histórico e 2025 separado para validação

**Por quê:** o primeiro teste treinava cada modelo só com os 3 anos anteriores e não separava um ano para a validação. A expectativa do trabalho era outra: treinar com **mais dados** e deixar um ano inteiro, como 2025, **separado para validar**. O experimento `historico_completo` foi criado com esse desenho e virou o experimento principal.

**Desenho:**

- treino com todo o histórico de cada série até cada origem: desde 2008 no HUOC e no PROCAPE, 2017 na TOH do CISAM e 2014 no TMP do CISAM;
- especificação escolhida com os dados até 2024;
- validação em 2025, com 61 origens.

Os dois experimentos foram comparados nas mesmas 61 origens de 2025.

**Resultados** (detalhes em [`RESULTADOS_HISTORICO_COMPLETO.md`](RESULTADOS_HISTORICO_COMPLETO.md)):

![Efeito do histórico completo](resultados/comparacao/figuras/01_efeito_historico_completo.png)

- **Mais dados não melhoram os modelos de forma geral.** O histórico completo erra menos em 57 das 108 combinações de modelo, alvo e horizonte. A maioria das diferenças fica em ±10%.
- **Duas pioras grandes, ambas no HUOC e pelo mesmo motivo:** a série mudou de patamar, e o histórico longo puxa o modelo para o nível antigo.
  - **DHR na TOH: erro de 26% a 65% maior.** Com 17 anos de dados, o KPSS escolheu `d = 0`, e o modelo volta para a média de 2008–2024, de cerca de 45%. Mas a ocupação de 2024–2025 está em 51%.
  - **Prophet no TMP: erro de 58% a 202% maior.** Os pontos de mudança só vão até 80% do treino, e o último fica em jan/2022. A tendência não acompanha o salto de 3,2 para 5,0 dias em 2025.
- **Melhoras:** Prophet na TOH do CISAM (−16% a −28% em 1, 7 e 14 dias) e MSTL no TMP de 28 dias do HUOC (−21%).
- **Correção:** a MSTL + ARIMA falhou em 1 dos 915 ajustes (erro numérico) e também passou a usar o otimizador de Powell como segunda tentativa.

**Conclusão do passo:** o período de treino funciona como **mais um parâmetro** do modelo. Usar todos os dados não é automaticamente melhor.

### Passo 3 — Análise do período de treino, da pandemia e das datas especiais

**Por quê:** o passo 2 mostrou que o comportamento dos hospitais muda ao longo dos anos. Faltava saber **a partir de quando o passado ainda ajuda a treinar** e se os modelos consideravam tudo o que muda o movimento dos hospitais: feriados, datas comemorativas, férias escolares e a pandemia. **Todas as conclusões deste passo usam só dados até 31/12/2024**, para não contaminar a validação de 2025. Detalhes em [`ANALISE_PERIODO_TREINO.md`](../02_analise/ANALISE_PERIODO_TREINO.md).

**3a. Mudanças de patamar.** Os regimes foram detectados por segmentação binária na média da série mensal dessazonalizada, com penalidade BIC e regimes de pelo menos 12 meses.

![Regimes de nível](../02_analise/resultados/periodo_treino/figuras/01_regimes_nivel.png)

| Série | Regime atual: desde | Média | Antes da pandemia |
|---|---|---:|---|
| HUOC TOH | nov/2023 | 51,1% | 46,2% |
| HUOC TMP | abr/2022 | 3,3 dias | 5,1–5,3 |
| PROCAPE TOH | mar/2022 | 70,1% | 89,7–90,2% |
| PROCAPE TMP | jan/2024 | 10,3 dias | 9,8 |
| CISAM TOH | abr/2023 | 86,1% | 109,6% |
| CISAM TMP | jan/2024 | 4,0 dias | 4,0–4,7 |

Em todas as séries, o regime atual começou entre 2022 e 2024. Na ocupação, nenhum hospital voltou ao nível de antes da pandemia.

**3b. Padrão semanal e de fim de ano.** Esses padrões também mudam:

- no HUOC, a diferença entre dias úteis e fim de semana passou de 6–7 p.p. para 8,8 p.p. em 2024;
- o CISAM, que não tinha ciclo semanal, passou a ter um a partir de 2023.

Um treino longo estima um efeito médio entre o hospital antigo e o atual.

**3c. Pandemia.** O efeito durou até 2022 na maioria das séries, e não só até 2021, como supõe a variável indicadora. Em quatro das seis séries, o "depois" não é a volta ao "antes". Daí vieram duas alternativas para testar:

- retirar mar/2020 a dez/2022 do treino;
- começar o treino depois da pandemia.

**3d. Datas especiais.** Cada data candidata foi testada numa regressão com efeito do mês, do dia da semana e dos feriados, com erros HAC, sobre 2008–2024. Na ocupação, em p.p. (\* = significativo a 5%):

| Data | HUOC | PROCAPE | CISAM |
|---|---:|---:|---:|
| Sexta a domingo de Carnaval e Quarta de Cinzas | −7,2\* | −5,7\* | 0,0 |
| Quinta-feira Santa | −9,0\* | −5,3\* | −1,6 |
| Corpus Christi | −3,9\* | −3,9\* | −3,9 |
| Dia do Servidor (28/10) | −2,1\* | −2,5 | −2,8 |
| São João (20 a 30/6) | −4,5\* | −1,3 | −3,3\* |
| Férias escolares de julho | −0,5 | −2,0\* | −0,2 |
| Primeira semana de janeiro | −8,0\* | −3,0\* | +0,4 |

Os pontos facultativos e as semanas de festa reduzem a ocupação do HUOC e do PROCAPE quase tanto quanto um feriado. O CISAM, uma maternidade, praticamente não reage a nenhuma dessas datas. As férias de julho ficaram de fora porque o efeito é pequeno. As outras viraram o **calendário ampliado** (seção 3.5).

**3e. As altas no mesmo dia mudam o TMP do HUOC.** A análise encontrou por que o TMP do HUOC saltou em 2025. As internações com alta no mesmo dia (`DIAS_PERM` = 0) entram no denominador do TMP, mas quase não somam dias:

![Altas no mesmo dia](../02_analise/resultados/periodo_treino/figuras/05_altas_mesmo_dia.png)

| Ano | Altas no mesmo dia (HUOC) | TMP | TMP sem essas altas |
|---|---:|---:|---:|
| 2010–2019 | 15–24% | 4,6–5,6 | 5,8–7,0 |
| 2024 | 48% | 3,2 | 6,1 |
| 2025 | 21% | 5,1 | 6,4 |

A queda do TMP do HUOC entre 2019 e 2024 e o salto de 2025 vêm da proporção dessas altas, e não de mudanças na permanência. O dashboard do hospital mostra o mesmo salto (3,0 → 4,9 dias), então **a série foi mantida**: o indicador oficial também conta essas altas. No PROCAPE e no CISAM, elas são poucas (2–8%).

### Passo 4 — Ano de início do treino

**Por quê:** testar a hipótese 3a, de que o passado distante atrapalha. Foram criados os experimentos `inicio_2017`, `inicio_2020`, `inicio_2022` e `inicio_2023`: o mesmo desenho do histórico completo, mas com o treino começando em 1º de janeiro do ano. A especificação é escolhida de novo em cada um.

![Erro por ano de início](resultados/periodo_treino/figuras/01_erro_por_inicio.png)

**Erro relativo em 2025 (%)**, para os dois modelos que mais mudam com o início:

| Série | Modelo | Completo | 2017 | 2020 | 2022 | 2023 | Sem pandemia | 3 anos |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| HUOC TOH | DHR | 9,35 | 6,71 | 7,10 | 6,06 | 6,28 | 6,46 | 6,05 |
| | Prophet | 7,36 | 7,36 | 7,78 | 7,03 | 7,42 | 7,04 | 7,04 |
| PROCAPE TOH | DHR | 5,82 | 6,25 | 6,55 | 5,71 | 5,45 | 5,57 | 6,23 |
| | Prophet | 7,24 | 6,94 | 7,24 | 7,00 | 6,34 | 9,95 | 6,68 |
| CISAM TOH | DHR | 4,92 | = | 5,00 | 4,95 | 4,96 | 4,76 | 4,83 |
| | Prophet | 5,85 | = | 6,57 | 6,23 | 7,22 | 5,44 | 6,94 |
| HUOC TMP | DHR | 11,47 | 11,53 | 11,78 | 16,19 | 15,73 | 11,76 | 12,15 |
| | Prophet | 24,36 | 17,98 | 12,70 | 11,40 | 11,32 | 32,72 | 11,58 |
| PROCAPE TMP | DHR | 12,07 | 11,92 | 11,93 | 11,27 | 11,98 | 11,77 | 11,38 |
| | Prophet | 11,99 | 10,55 | 10,42 | 10,77 | 11,44 | 10,59 | 10,65 |
| CISAM TMP | DHR | 16,19 | 16,50 | 14,61 | 17,37 | 17,15 | 16,10 | 16,34 |
| | Prophet | 12,77 | 13,27 | 14,05 | 15,13 | 14,33 | 12,83 | 13,91 |

"=": a TOH do CISAM começa em 2017, então o início em 2017 é o próprio histórico completo. A MSTL quase não muda com o início: no máximo 1,4 p.p. na versão com ETS e 3,7 p.p. na versão com ARIMA.

**O que se aprendeu:**

1. **Não existe um ano de início que seja o melhor para todas as séries.**
2. **Na DHR, o início age por meio de `d`.** O KPSS, que escolhe `d`, depende do trecho analisado:

   | Série (DHR) | Início | d | Erro relativo |
   |---|---|---:|---:|
   | HUOC TOH | completo | **0** | 9,35 |
   | | 2017, 2020, 2022, 2023, sem pandemia | 1 | 6,06–7,10 |
   | HUOC TMP de 3 dias | 2022, 2023 | **0** | 31,1 / 29,7 |
   | | os demais | 1 | 14,6–15,5 |
   | PROCAPE TOH | 2022, 2023 | **0** | 5,71 / 5,45 |
   | | os demais | 1 | 5,57–6,55 |

   - `d = 0` funciona quando a série fica no nível do treino, como no PROCAPE, que está em 70% desde 2022.
   - `d = 0` falha quando o nível muda, como na ocupação e no TMP do HUOC.
3. **No Prophet, o início age por meio dos pontos de mudança.** Começar mais tarde aproxima o último ponto de mudança da origem. No TMP do HUOC, isso derruba o erro de 24,4% para 11,4% (início em 2022, −53%, p < 0,001). No TMP do CISAM, que não mudou de nível, o histórico completo é o melhor.

### Passo 5 — Pandemia

**Por quê:** testar a hipótese 3c. Foram comparadas três formas de tratar a pandemia:

| Forma | Experimento | Como funciona |
|---|---|---|
| Variável indicadora | `historico_completo` | Um deslocamento de nível de mar/2020 a dez/2021 |
| Retirar o período | `historico_sem_pandemia` | Mar/2020 a dez/2022 viram dias sem registro, e a variável da Covid sai. A MSTL não roda, porque a decomposição não aceita a lacuna |
| Começar depois | `inicio_2022`, `inicio_2023` | A pandemia fica fora do treino |

| DHR, erro relativo (%) | Variável indicadora | Sem pandemia | Começar em 2022 |
|---|---:|---:|---:|
| HUOC TOH | 9,35 | 6,46 | 6,06 |
| PROCAPE TOH | 5,82 | 5,57 | 5,71 |
| CISAM TOH | 4,92 | 4,76 | 4,95 |
| HUOC TMP | 11,47 | 11,76 | 16,19 |
| PROCAPE TMP | 12,07 | 11,77 | 11,27 |
| CISAM TMP | 16,19 | 16,10 | 17,37 |

- **DHR:** retirar a pandemia é tão bom quanto começar depois dela e mantém os anos anteriores para estimar a sazonalidade anual. Sem a pandemia, a DHR fica perto do melhor resultado em todas as séries.
- **Prophet:** retirar a pandemia piora onde o nível mudou durante a lacuna: de 24,4% para 32,7% no TMP do HUOC e de 7,24% para 9,95% na ocupação do PROCAPE (p < 0,001). A tendência do Prophet é uma linha contínua e precisa ligar o nível de 2019 ao de 2023 atravessando a lacuna. Para o Prophet, é melhor começar o treino depois.

### Passo 6 — Calendário ampliado

**Por quê:** testar a hipótese 3d. O calendário ampliado foi testado na DHR e no Prophet, com o histórico completo, com o início em 2022 e sem a pandemia (`historico_completo_calendario`, `inicio_2022_calendario`, `historico_sem_pandemia_calendario`). A MSTL e as referências não usam calendário e foram copiadas dos experimentos-base.

![Calendário ampliado](resultados/periodo_treino/figuras/02_calendario_ampliado.png)

- **Na média, o calendário quase não muda o erro.** As variações ficam entre −4,4% e +1,7%, e nenhum ganho é significativo (p ≥ 0,06).
- **A única variação significativa é uma piora: +12% na DHR da ocupação do HUOC com o histórico completo** (p < 0,001). A causa não são as variáveis. Com elas, o AICc trocou o ARIMA(3,0,0) pelo ARIMA(1,0,2), e esse modelo, com `d = 0`, volta mais rápido à média antiga.
- **Nos dias especiais, o erro cai em 13 de 18 casos**, até −17%. Mas são só 16 previsões por série em 2025, então é um indício, não uma prova.
- **No CISAM, o efeito é nulo**, coerente com o passo 3d.

**Conclusão:** quando a especificação não muda, o calendário não piora o modelo e tende a ajudar nos dias para os quais foi pensado.

### Passo 7 — Critérios de escolha e primeira recomendação

**Por quê:** com dezenas de configurações por série, era preciso uma regra de escolha. O primeiro rascunho, só pelo erro, escolhia o Prophet desde 2023 no TMP do HUOC, com erro de 11,3%. Mas o intervalo de 95% desse modelo cobria só 59% dos valores. Por isso entraram o escore de Winkler (seção 4.3), o teste de Diebold-Mariano (seção 4.4) e a regra de escolha (seção 4.5).

**Primeira recomendação** (antes dos ajustes do passo 8):

| Série | Configuração | Erro (%) | Winkler (%) | Cobertura 95% |
|---|---|---:|---:|---:|
| TOH (os três hospitais) | DHR sem a pandemia | 4,76–6,46 | 33,5–47,0 | 94–99% |
| HUOC TMP | DHR, histórico completo, calendário | 10,90 | 61,7 | 95% |
| PROCAPE TMP | DHR desde 2022, calendário | 11,25 | 69,2 | 92% |
| CISAM TMP | Prophet, histórico completo, calendário | 12,52 | 97,9 | 94% |

Contra a melhor configuração do histórico completo, só dois ganhos foram significativos: o erro da ocupação do HUOC (−30% contra a DHR com o histórico completo) e o intervalo da ocupação do CISAM (−7%). A principal conclusão foi que **acertar o modelo pesa mais que o período de treino**.

### Passo 8 — Ajustes dos modelos: DHR com d = 1 e Prophet com tendência mais flexível

**Por quê:** os passos 4 e 5 mostraram que o período de treino importa por dois mecanismos, e não por "dados velhos" em si:

- **DHR:** em alguns trechos, o KPSS escolhe `d = 0`, e o modelo volta para a média do treino;
- **Prophet:** os pontos de mudança só vão até 80% do treino, e a tendência fica travada no passado.

O passo 7 concluiu que acertar o modelo pesa mais que o período. A pergunta deste passo é: **ajustando os modelos para neutralizar esses dois mecanismos, o período de treino deixa de importar? E a recomendação muda?**

**O que foi feito:**

| Ajuste | Como | Experimentos |
|---|---|---|
| **DHR com `d = 1`** | `d` fixo em 1, em vez do KPSS. K, p e q continuam escolhidos pelo AICc. Onde o KPSS já escolhia `d = 1`, o resultado é idêntico e foi copiado do experimento-base | `<período>_d1`, nos 7 períodos de treino |
| **Prophet com tendência flexível** | Os 25 pontos de mudança vão até **N dias antes da origem**, com N = 365 ou N = 90. Em cada origem, o `changepoint_range` do Prophet é a fração do treino anterior a (origem − N dias) | `<período>_tendencia365` e `<período>_tendencia90`, nos 7 períodos |

- **Por que uma regra em dias:** no padrão (80% do treino), a flexibilidade depende do tamanho do treino. Com o histórico completo, o último ponto de mudança fica cerca de 3,5 anos antes da origem; com 3 anos de treino, cerca de 7 meses. Com a regra em dias, ele fica sempre à mesma distância da origem.
  - Exemplo: na origem de 30/06/2025, no TMP de 7 dias do HUOC com o histórico completo, o último ponto de mudança passa de 31/12/2021 (padrão) para 29/06/2024 (365 dias) ou 31/03/2025 (90 dias).
- **Por que dois valores:** 365 dias é uma flexibilidade moderada, e 90 dias é alta. Testar os dois mostra se mais flexibilidade ajuda ou só faz o modelo seguir o ruído do fim do treino.

Foram 21 experimentos, com 18 tarefas da DHR (os casos em que o KPSS tinha escolhido `d = 0`) e 208 do Prophet. Levaram cerca de 9 horas de processamento, ou 52 minutos com as tarefas em paralelo. Detalhes em [`RESULTADOS_PERIODO_TREINO.md`](RESULTADOS_PERIODO_TREINO.md), seção 5.

![Ajustes dos modelos](resultados/periodo_treino/figuras/03_ajustes_dos_modelos.png)

**DHR com d = 1** (variação contra a DHR original no mesmo período de treino; só os casos em que `d` mudou):

| Série | Início | Erro | Winkler |
|---|---|---|---|
| HUOC TOH | completo | **−28%** (p < 0,001) | −19% (p = 0,13) |
| HUOC TMP | 2022 / 2023 | **−26%** / **−26%** (p < 0,001) | **−39%** / **−39%** (p < 0,01) |
| PROCAPE TOH | 2022 | **+13%** (p = 0,03) | +4% (p = 0,57) |
| | 2023 | **−8%** (p = 0,03) | **−26%** (p = 0,009) |
| PROCAPE TMP | 2023 | −5% (p = 0,03) | +3% (p = 0,61) |
| CISAM TMP | 2017, sem pandemia, 3 anos | −5% a +3% (p > 0,3) | +5% a +16% (p > 0,07) |

- **Com `d = 1`, a DHR quase deixa de depender do período de treino.** Entre os 7 períodos, o erro na ocupação do HUOC passa a variar de 6,05% a 7,10%, e não mais de 6,05% a 9,35%. No TMP do HUOC, de 11,5% a 12,2%, e não mais de 11,5% a 16,2%. A cobertura da ocupação do HUOC com o histórico completo sobe de 82% para 93%.
- **O custo aparece onde a série ficou estável e `d = 0` funcionava bem:** +13% na ocupação do PROCAPE desde 2022.

**Prophet com tendência flexível** (variação do erro contra o Prophet original no mesmo período; só os casos significativos):

| Série | Início | Até 365 dias | Até 90 dias |
|---|---|---|---|
| HUOC TMP | completo | **−40%** (p = 0,001) | **−43%** (p < 0,001) |
| | 2017 | **−23%** (p = 0,03) | **−29%** (p = 0,009) |
| | sem pandemia | **−54%** (p < 0,001) | **−57%** (p < 0,001) |
| PROCAPE TOH | completo | **−8%** (p = 0,03) | **−9%** (p = 0,03) |
| | sem pandemia | **−35%** (p < 0,001) | **−35%** (p < 0,001) |
| | 2020 | +1% (p = 0,23) | **+11%** (p = 0,001) |
| PROCAPE TMP | completo | **−13%** (p = 0,048) | **−14%** (p = 0,046) |
| CISAM TMP | completo | **+5%** (p = 0,048) | +5% (p = 0,14) |
| | 2023 | −2% (p = 0,51) | **+2%** (p = 0,03) |

- **A tendência flexível corrige os casos em que a tendência ficava travada**, isto é, treino longo ou com lacuna numa série que mudou de nível. No TMP do HUOC com o histórico completo e a tendência até 90 dias, o erro cai de 24,4% para 13,8% e o Winkler, de 318 para 136. Na ocupação do PROCAPE sem a pandemia, o erro cai de 9,95% para cerca de 6,4% nas duas versões.
- **Onde o padrão já funcionava, o ajuste muda pouco ou piora um pouco**, como no TMP do CISAM.
- **365 e 90 dias dão resultados parecidos.**
- **Os intervalos do Prophet continuam estreitos no TMP:** cobertura de 60% a 76% no HUOC e de 76% a 89% no PROCAPE, contra 95% do nominal.
- O Prophet com tendência até 90 dias desde 2017 passa a ter o menor erro do TMP do PROCAPE (9,95%), mas o Winkler dele fica 15% acima do melhor da série.

**Conclusão do passo:** os dois ajustes funcionam como esperado. Eles **tiram a dependência do período de treino**, mas **não entram na recomendação**, porque as configurações recomendadas já evitavam as duas armadilhas:

- a DHR recomendada já tinha `d = 1`;
- o Prophet é recomendado onde a tendência padrão não atrapalha.

O ganho deles é tornar a escolha do período de treino pouco crítica. É isso que permite a configuração quase sem escolhas do passo 9.

### Passo 9 — Primeiro veredito (antes do aprendizado de máquina)

**Por quê:** com todas as configurações testadas, falta aplicar a regra da seção 4.5 e verificar quanto o resultado depende da seleção.

**Aplicação da regra.** Para cada série, foram comparadas até 53 configurações. Este foi o veredito antes do LightGBM, revisto no passo 10:

| Série | Configuração | Erro (%) | Winkler (%) | Cobertura 95% |
|---|---|---:|---:|---:|
| TOH do HUOC | DHR sem a pandemia, calendário | 6,45 | 47,1 | 94% |
| TOH do PROCAPE | DHR sem a pandemia, calendário | 5,52 | 34,0 | 96% |
| TOH do CISAM | DHR sem a pandemia, calendário | 4,77 | 33,8 | 99,7% |
| TMP do HUOC | DHR, histórico completo, calendário | 10,90 | 61,7 | 95% |
| TMP do PROCAPE | Prophet sem a pandemia | 10,59 | 75,3 | 86% |
| TMP do CISAM | Prophet, histórico completo, calendário | 12,52 | 97,9 | 94% |

- **Ocupação:** a DHR sem a pandemia é a única configuração candidata nos três hospitais. Com e sem o calendário ampliado, o resultado é praticamente igual (diferença abaixo de 1%). A versão com calendário ficou na frente por uma diferença desprezível: o novo menor erro da ocupação do PROCAPE (DHR com `d = 1` desde 2023) deixou a versão sem calendário 0,02 ponto percentual acima da margem.
- **TMP do HUOC:** a DHR com o histórico completo e o calendário é a melhor nos dois critérios.
- **TMP do CISAM:** o Prophet com o histórico completo e o calendário é a melhor nos dois critérios.
- **TMP do PROCAPE:** nenhuma configuração ficou dentro da margem nos dois critérios. O menor erro e o menor Winkler estão em configurações muito diferentes. A regra ficou com a mais equilibrada, o Prophet sem a pandemia. Entre as três principais candidatas, nenhuma diferença é significativa (p ≥ 0,12):

  | Candidata | Erro (%) | Winkler (%) | Cobertura 95% |
  |---|---:|---:|---:|
  | Prophet sem a pandemia (escolhida) | 10,59 | 75,3 | 86% |
  | DHR desde 2022, com calendário | 11,25 | 69,2 | 92% |
  | Prophet com tendência até 90 dias, desde 2017 | 9,95 | 78,3 | 89% |

**Ganho sobre o histórico completo.** Cada recomendação foi comparada com a melhor configuração do histórico completo sem calendário (teste de Diebold-Mariano):

| Série | Erro | Winkler |
|---|---|---|
| TOH do HUOC | −12% (p = 0,09) | −22% (p = 0,10) |
| TOH do PROCAPE | −5% (p = 0,05) | −2% (p = 0,59) |
| TOH do CISAM | −3% (p = 0,36) | −7% (p < 0,001) |
| TMP do HUOC | −5% (p = 0,06) | −5% (p = 0,37) |
| TMP do PROCAPE | −12% (p = 0,01) | −4% (p = 0,67) |
| TMP do CISAM | −2% (p = 0,24) | −0,3% (p = 0,92) |

- Na ocupação do HUOC, a referência é o Prophet, que era a melhor configuração com o histórico completo. Contra a DHR com o histórico completo, o erro cai cerca de 30% (p < 0,001).
- Fora esse caso, a recomendação ganha pouco do histórico completo.

**Ganho sobre o ingênuo, por horizonte** (variação do erro contra a melhor das duas previsões ingênuas, %):

| Série | 1 | 3 | 7 | 14 | 28 |
|---|---:|---:|---:|---:|---:|
| TOH do HUOC | −48 | −36 | −30 | −29 | −44 |
| TOH do PROCAPE | −20 | −28 | −22 | −18 | −23 |
| TOH do CISAM | −10 | +1 | −12 | −15 | −9 |
| TMP do HUOC | | −40 | −17 | −18 | −2 |
| TMP do PROCAPE | | −38 | −21 | −21 | −23 |
| TMP do CISAM | | −24 | −38 | −42 | +1 |

A recomendação nunca erra mais que o ingênuo de forma relevante. Os empates são a ocupação do CISAM em 3 dias e o TMP do CISAM em 28 dias. Mesmo nesses casos, o modelo entrega o intervalo de previsão, que o ingênuo não tem.

**Cobertura do intervalo de 95%:**

- de 92% a 100% em todos os horizontes, menos no TMP do PROCAPE (83% a 92%);
- na ocupação do CISAM, entre 98% e 100%: o intervalo é mais largo que o necessário.

**Verificação de robustez: uma configuração quase sem escolhas.** Quanto da recomendação vem da seleção fina em 2025? Para responder, ela foi comparada com uma alternativa que só escolhe o modelo de cada série:

- todo o histórico em todas as séries;
- a DHR com `d = 1` em cinco séries;
- o Prophet no TMP do CISAM.

| Série | Simples: erro / Winkler | Perda contra a recomendação: erro / Winkler |
|---|---|---|
| TOH do HUOC | 6,65 / 48,6 | +3% (p = 0,006) / +3% (p = 0,15) |
| TOH do PROCAPE | 5,82 / 34,6 | +5% (p = 0,05) / +2% (p = 0,59) |
| TOH do CISAM | 4,92 / 36,4 | +3% (p = 0,36) / +7% (p < 0,001) |
| TMP do HUOC | 11,47 / 65,0 | +5% (p = 0,06) / +5% (p = 0,37) |
| TMP do PROCAPE | 12,07 / 78,4 | +13% (p = 0,049) / +4% (p = 0,67) |
| TMP do CISAM | 12,77 / 98,1 | +2% (p = 0,24) / 0% (p = 0,92) |

**Conclusão:** a recomendação é melhor, mas por pouco: de 2% a 5% no erro em cinco séries e 13% no TMP do PROCAPE. A configuração simples depende de uma única escolha feita em 2025, a do modelo de cada série. Por isso, deve repetir melhor no teste final o desempenho que mostrou aqui. As duas são opções defensáveis (seção 8).

**Verificação pelo Model Confidence Set** (seção 4.6). Conjunto de 90%, por série e critério:

| Série | Configurações distintas | No conjunto: erro | No conjunto: Winkler | Nos dois | p-valor da recomendação (erro / Winkler) | p-valor da simples (erro / Winkler) |
|---|---:|---:|---:|---:|---|---|
| TOH do HUOC | 47 | 24 | 35 | 23 | 0,41 / 0,99 | 0,09 / 0,54 |
| TOH do PROCAPE | 48 | 12 | 38 | 11 | 0,14 / 0,80 | 0,12 / 0,64 |
| TOH do CISAM | 40 | 26 | 5 | 2 | 0,94 / **0,01** | 0,80 / **0,00** |
| TMP do HUOC | 48 | 29 | 25 | 19 | 1,00 / 1,00 | 0,46 / 0,39 |
| TMP do PROCAPE | 47 | 41 | 44 | 40 | 0,87 / 0,96 | 0,34 / 0,73 |
| TMP do CISAM | 49 | 21 | 34 | 20 | 0,98 / 0,99 | 0,54 / 0,98 |

- **A recomendação fica no conjunto em 11 dos 12 casos** (6 séries × 2 critérios).
- **A exceção é o Winkler da TOH do CISAM.**
  - A DHR sem a pandemia tem intervalos largos demais, com 99,7% de cobertura. A DHR desde 2023 tem Winkler 6% menor (31,7 contra 33,8), com erro igual (4,96% contra 4,77%).
  - A diferença é pequena, mas aparece em quase todas as origens, e o MCS a considera significativa (p entre 0,004 e 0,02).
  - Só a DHR e a MSTL + ARIMA desde 2023 ficam no conjunto dos dois critérios nessa série.
- **A configuração simples fica no conjunto em 10 dos 12 casos.** Ela sai no Winkler da TOH do CISAM, pelo mesmo motivo. No erro da TOH do HUOC, fica no limite: p de 0,04 a 0,11, conforme o tamanho do bloco.
- **Os conjuntos são grandes.** Fora a TOH do CISAM, de 11 a 40 configurações ficam no conjunto dos dois critérios. Em 2025, a maioria delas não se distingue estatisticamente.
- **O que o MCS separa é sobretudo o modelo.** No TMP do CISAM, 18 das 20 configurações que ficam são do Prophet. Na TOH do PROCAPE, 8 de 11 são da DHR. Isso reforça a conclusão de que acertar o modelo pesa mais que o período de treino.
- **Uma regra única para a ocupação que passa no MCS nos três hospitais** seria a DHR com `d = 1` desde 2023 (erro de 6,28%, 5,06% e 4,96%). Mas a cobertura do intervalo de 95% fica em 91% no HUOC e 88% no PROCAPE, abaixo da recomendação, e o treino tem só de dois a três anos.
- **Sensibilidade:** com blocos de 3, 5 e 8 origens e três sementes, as conclusões se mantêm. As exceções são os dois casos no limite: a simples no erro da TOH do HUOC (p de 0,04 a 0,11) e a recomendação no erro da TOH do PROCAPE (p de 0,05 a 0,18).

### Passo 10 — Aprendizado de máquina: LightGBM

**Por quê:** os modelos dos passos anteriores são estatísticos, cada um com uma estrutura fixa. Faltava testar um modelo de aprendizado de máquina, que aprende a estrutura com os dados, inclusive as interações entre calendário, dia da semana e época do ano. A análise diária (etapa 2) já citava o *gradient boosting* como opção complementar. As perguntas do passo são: **um modelo de aprendizado de máquina compensa nestas séries? A recomendação muda?**

**O que foi feito:** o LightGBM (seção 3.6) rodou como mais um modelo nos 7 períodos de treino e nos 3 com calendário ampliado. Foram 149 tarefas e cerca de 2 horas de processamento, ou 20 minutos em paralelo. A regra de escolha, o teste de Diebold-Mariano e o MCS foram refeitos com ele entre as candidatas. Detalhes em [`RESULTADOS_PERIODO_TREINO.md`](RESULTADOS_PERIODO_TREINO.md), seções 6 e 7.

**Calibração dos intervalos.** Na primeira rodada, os intervalos do LightGBM saíram estreitos demais. Por isso, eles passaram a ser calibrados por CQR (seção 3.6), e o LightGBM rodou de novo. A previsão pontual não mudou. Cobertura do intervalo de 95% em 2025, com o histórico completo:

| Série | Sem calibração | Com calibração |
|---|---:|---:|
| TOH do HUOC | 86% | 92% |
| TOH do PROCAPE | 92% | 92% |
| TOH do CISAM | 97% | 98% |
| TMP do HUOC | 86% | 83% |
| TMP do PROCAPE | 83% | 94% |
| TMP do CISAM | 90% | 97% |

Na média, os intervalos ficam mais perto do nível nominal. O TMP do HUOC piorou: em 2024, ano da calibração, essa série estava estável e os intervalos sobravam; em 2025, ela saltou de nível (passo 3e). A calibração foi decidida depois de ver a cobertura de 2025 e não foi ajustada de novo depois (seção 7).

**Resultado do LightGBM com o histórico completo**, contra a melhor configuração dos outros modelos em qualquer período de treino:

| Série | LightGBM: erro (%) | Melhor dos outros: erro (%) |
|---|---:|---|
| TOH do HUOC | **5,58** | 6,05 (DHR, 3 anos) |
| TOH do PROCAPE | 5,48 | **5,06** (DHR com `d = 1`, desde 2023) |
| TOH do CISAM | 4,86 | **4,76** (DHR, sem a pandemia) |
| TMP do HUOC | 12,28 | **10,90** (DHR, completo + calendário) |
| TMP do PROCAPE | 10,08 | **9,95** (Prophet, tendência até 90 dias, desde 2017) |
| TMP do CISAM | **11,53** | 12,52 (Prophet, completo + calendário) |

- **Na previsão pontual, o LightGBM é o melhor ou fica perto do melhor em 5 das 6 séries**, mesmo usando só o histórico completo contra a melhor escolha dos outros. Os maiores ganhos são na ocupação do HUOC e no TMP do CISAM (−8% nos dois). A exceção é o TMP do HUOC, onde fica 13% acima da DHR.
- **Ele quase não depende do período de treino.** Entre os 7 períodos, o erro varia no máximo 0,9 ponto percentual. Como prevê o desvio em relação ao nível recente, o nível antigo das séries não o puxa para trás. Com o histórico completo, fica a até 2% do seu melhor período em cinco séries; no TMP do HUOC, a 8%.
- **O calendário ampliado não muda o LightGBM** (de −2,8% a +2,1% no erro).

**Nova aplicação da regra.** O LightGBM mudou a recomendação em quatro séries. Comparação com a recomendação do passo 9 (teste de Diebold-Mariano):

| Série | Passo 9 (erro / Winkler) | Agora (erro / Winkler) | Erro | Winkler |
|---|---|---|---|---|
| TOH do HUOC | DHR sem a pandemia + calendário (6,45 / 47,1) | LightGBM sem a pandemia (5,56 / 35,2) | **−14%** (p = 0,02) | −25% (p = 0,06) |
| TOH do CISAM | DHR sem a pandemia + calendário (4,77 / 33,8) | DHR desde 2023 (4,96 / 31,7) | +4% (p = 0,42) | **−6%** (p = 0,005) |
| TMP do PROCAPE | Prophet sem a pandemia (10,59 / 75,3) | LightGBM completo + calendário (10,08 / 72,3) | −5% (p = 0,40) | −4% (p = 0,75) |
| TMP do CISAM | Prophet completo + calendário (12,52 / 97,9) | LightGBM completo (11,53 / 80,0) | −8% (p = 0,19) | −18% (p = 0,12) |

- **A regra única da ocupação caiu.** Na ocupação do HUOC, nenhuma DHR fica dentro da margem nos dois critérios: a de menor erro (3 anos, 6,05%) tem Winkler 35% acima do melhor. Na do CISAM, o LightGBM também não fica, porque o intervalo dele é largo demais (Winkler 13% acima do melhor). Sem combinação comum aos três hospitais, cada um ficou com a sua:
  - **HUOC:** o LightGBM sem a pandemia, praticamente o melhor nos dois critérios;
  - **PROCAPE:** a mesma DHR sem a pandemia e com calendário. O LightGBM com todo o histórico e calendário ficou em empate técnico (5,50% / 34,3);
  - **CISAM:** a DHR desde 2023, a configuração que o MCS já apontava no passo 9 como a de melhor intervalo nessa série.
- **TMP do PROCAPE:** o empate técnico do passo 9 deixou de existir. O LightGBM com todo o histórico e calendário fica dentro da margem nos dois critérios, com cobertura de 94%, contra 86% do Prophet.
- **TMP do CISAM:** o LightGBM com todo o histórico tem o menor Winkler da série e erra 8% menos que o Prophet.
- **TMP do HUOC:** não muda. A DHR com todo o histórico e calendário continua a melhor nos dois critérios.

**Ganho sobre o histórico completo.** Cada recomendação contra a melhor configuração do histórico completo sem calendário (teste de Diebold-Mariano):

| Série | Erro | Winkler |
|---|---|---|
| TOH do HUOC | −0,5% (p = 0,95) | −2% (p = 0,65) |
| TOH do PROCAPE | +0,8% (p = 0,72) | −2% (p = 0,59) |
| TOH do CISAM | +2% (p = 0,95) | **−12%** (p < 0,001) |
| TMP do HUOC | −5% (p = 0,06) | −5% (p = 0,37) |
| TMP do PROCAPE | 0% (p = 1,00) | −1% (p = 0,35) |
| TMP do CISAM | é a própria | é a própria |

Com o LightGBM entre os modelos, a melhor configuração com todo o histórico é o próprio LightGBM em quatro séries e já fica a até 5% da recomendação. A única diferença significativa é o intervalo da ocupação do CISAM, que fica largo demais com muitos anos de treino.

**Ganho sobre o ingênuo, por horizonte** (variação do erro contra a melhor das duas previsões ingênuas, %):

| Série | 1 | 3 | 7 | 14 | 28 |
|---|---:|---:|---:|---:|---:|
| TOH do HUOC | −50 | −46 | −41 | −41 | −50 |
| TOH do PROCAPE | −20 | −28 | −22 | −18 | −23 |
| TOH do CISAM | −15 | −5 | −8 | −7 | +3 |
| TMP do HUOC | | −40 | −17 | −18 | −2 |
| TMP do PROCAPE | | −40 | −28 | −25 | −25 |
| TMP do CISAM | | −28 | −42 | −46 | −21 |

- A recomendação ganha do ingênuo em quase todos os casos. As exceções são a ocupação do CISAM em 28 dias (+3%) e o TMP do HUOC em 28 dias, onde ganha só 2%.
- O TMP do CISAM em 28 dias, que empatava com o ingênuo no passo 9, passou a ganhar dele (−21%).
- **Cobertura do intervalo de 95%:** de 88% a 100% por horizonte. A menor é a da ocupação do HUOC em 14 e 28 dias (88%). No CISAM, fica entre 95% e 100%: o intervalo é mais largo que o necessário.

**Configurações quase sem escolhas.** A recomendação foi comparada com duas alternativas que não escolhem período de treino nem calendário: a simples do passo 9 (DHR com `d = 1`, e o Prophet no TMP do CISAM) e o **LightGBM único**, com todo o histórico em todas as séries.

| Série | Simples do passo 9: erro / Winkler | Perda contra a recomendação | LightGBM único: erro / Winkler | Perda contra a recomendação |
|---|---|---|---|---|
| TOH do HUOC | 6,65 / 48,6 | **+19%** (p = 0,01) / +39% (p = 0,06) | 5,58 / 36,0 | 0% (p = 0,95) / +2% (p = 0,65) |
| TOH do PROCAPE | 5,82 / 34,6 | +5% (p = 0,05) / +2% (p = 0,59) | 5,48 / 36,0 | −1% (p = 0,72) / +4% (p = 0,58) |
| TOH do CISAM | 4,92 / 36,4 | 0% (p = 0,96) / **+15%** (p < 0,001) | 4,86 / 35,9 | 0% (p = 0,95) / **+14%** (p < 0,001) |
| TMP do HUOC | 11,47 / 65,0 | +5% (p = 0,06) / +5% (p = 0,37) | 12,28 / 83,2 | +13% (p = 0,27) / +36% (p = 0,16) |
| TMP do PROCAPE | 12,07 / 78,4 | **+18%** (p = 0,007) / +8% (p = 0,26) | 10,08 / 73,4 | 0% (p = 1,00) / +1% (p = 0,35) |
| TMP do CISAM | 12,77 / 98,1 | +13% (p = 0,15) / +21% (p = 0,14) | 11,53 / 80,0 | é a recomendação |

- **O LightGBM único fica praticamente igual à recomendação em quatro séries.** Perde no TMP do HUOC, sem significância, e no intervalo da ocupação do CISAM, largo demais.
- **A simples do passo 9 ficou para trás**: perde de 5% a 19% no erro em cinco séries.
- Um meio-termo seria o LightGBM com todo o histórico em todas as séries, menos o TMP do HUOC, onde fica a DHR com todo o histórico. São dois modelos e nenhuma escolha de período.

**Verificação pelo Model Confidence Set** (seção 4.6), agora com 49 a 59 configurações distintas por série:

| Série | No conjunto: erro | No conjunto: Winkler | Nos dois | p-valor (erro / Winkler): recomendação | Simples do passo 9 | LightGBM único |
|---|---:|---:|---:|---|---|---|
| TOH do HUOC | 21 | 42 | 20 | 0,92 / 1,00 | **0,08** / 0,34 | 0,88 / 0,85 |
| TOH do PROCAPE | 26 | 46 | 22 | 0,37 / 0,94 | 0,22 / 0,85 | 0,37 / 0,38 |
| TOH do CISAM | 35 | 6 | 3 | 0,94 / 1,00 | 0,93 / **0,00** | 0,94 / **0,003** |
| TMP do HUOC | 39 | 37 | 31 | 1,00 / 1,00 | 0,59 / 0,57 | 0,55 / 0,19 |
| TMP do PROCAPE | 46 | 54 | 46 | 1,00 / 0,99 | 0,20 / 0,83 | 1,00 / 0,97 |
| TMP do CISAM | 15 | 28 | 15 | 0,88 / 1,00 | 0,50 / 0,67 | 0,88 / 1,00 |

- **A recomendação fica no conjunto nos 12 casos.** No passo 9, eram 11.
- **O LightGBM único fica em 11 de 12.** Sai só no Winkler da ocupação do CISAM.
- **A simples do passo 9 fica em 10 de 12.** Sai no Winkler da ocupação do CISAM e no erro da ocupação do HUOC.
- **Na ocupação do CISAM, só ficam no conjunto dos dois critérios configurações com treino curto**: a DHR e a MSTL + ARIMA desde 2023 e o LightGBM com 3 anos móveis. Nessa série, treinar com muitos anos alarga o intervalo.
- **O LightGBM é o modelo mais presente nos conjuntos.** No TMP do CISAM, 10 das 15 configurações que ficam nos dois critérios são do LightGBM. Na ocupação do HUOC e do PROCAPE, 9 de 20 e 9 de 22.
- **Sensibilidade:** com blocos de 3, 5 e 8 origens e três sementes, as conclusões se mantêm. A recomendação fica no conjunto nas 9 combinações (p-valor mínimo de 0,25). Ficam no limite o LightGBM único no Winkler do TMP do HUOC (p de 0,11 a 0,21) e a simples do passo 9 no erro da ocupação do HUOC (p de 0,04 a 0,12).

**Conclusão do passo:** o modelo de aprendizado de máquina compensa. O LightGBM entra na recomendação em três séries, erra 14% menos na ocupação do HUOC e torna desnecessária a escolha do período de treino. Ele também abre uma alternativa quase sem escolhas, o LightGBM único, que fica perto da recomendação em quatro séries e passa no MCS em 11 de 12 casos.

### Passo 11 — Horizonte longo: o modelo longe do último dado

**Por quê:** a validação mede previsões de 1 a 28 dias a partir de dados até a véspera. Mas o SIH, de onde vêm a ocupação do HUOC e do PROCAPE e todo o TMP, chega com cerca de 6 a 7 meses de atraso: uns 3 meses para a publicação, e as AIHs entram em até 4 meses. E um modelo treinado até dezembro e consultado ao longo do ano seguinte prevê, em setembro, um dia a 9 meses do último dado. A pergunta é: **quanto cada modelo erra a centenas de dias do último dado?**

**O que foi feito:**

- experimentos `horizonte_longo` (todo o histórico), `horizonte_longo_sem_pandemia` e `horizonte_longo_d1` (a DHR com `d = 1`, idêntica à DHR, porque o KPSS já escolhia `d = 1` em todas as séries);
- 62 origens em 2024, a cada 6 dias, com a especificação escolhida até 31/12/2023. Em cada origem, o modelo é reajustado e prevê todas as distâncias de uma vez, sem dados novos;
- distâncias de 1, 3, 7, 14, 28, 60, 91, 182, 273 e 365 dias (no TMP, até o fim da janela). Os valores observados vão até 31/12/2025;
- uma referência a mais, o **ingênuo anual**: o valor do mesmo dia da semana 52 semanas antes da data prevista;
- 135 tarefas e cerca de 20 horas de processamento, ou pouco mais de 2 horas em paralelo.

Detalhes em [`RESULTADOS_HORIZONTE_LONGO.md`](RESULTADOS_HORIZONTE_LONGO.md).

![Erro por distância](resultados/horizonte_longo/figuras/01_erro_por_distancia.png)

**Erro relativo na ocupação (%)**, por faixa de distância:

| Modelo | HUOC 1–28 | 60–91 | 182–365 | PROCAPE 1–28 | 60–91 | 182–365 | CISAM 1–28 | 60–91 | 182–365 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DHR | 5,6 | 6,6 | 7,7 | 5,2 | 7,6 | 7,2 | **7,1** | 14,3 | 11,1 |
| DHR sem a pandemia | 7,2 | 12,1 | 12,3 | **5,0** | **6,3** | **6,5** | 7,2 | 13,8 | 10,8 |
| Prophet | 6,6 | 7,1 | 8,2 | 6,4 | **6,3** | 7,6 | 13,3 | 13,3 | 12,2 |
| LightGBM | **4,8** | **6,4** | **6,6** | 5,1 | 6,7 | **6,5** | 8,2 | **11,0** | 7,4 |
| LightGBM sem a pandemia | 5,3 | 7,4 | 7,4 | 5,4 | 7,1 | **6,5** | 8,1 | 11,2 | **6,8** |
| Ingênuo anual | 11,2 | 10,2 | 10,7 | 7,0 | 6,8 | 7,2 | 15,2 | 13,8 | 10,3 |

- **Na ocupação, o LightGBM é o modelo mais robusto longe do último dado.** É o melhor no HUOC em todas as faixas e no CISAM a partir de 2 meses. No PROCAPE, empata com a DHR sem a pandemia. Sempre ganha do ingênuo anual.
- **A DHR depende de novo de `d`.** Com a especificação escolhida até 2023, a DHR sem a pandemia da ocupação do HUOC ficou com `d = 0` e erra 12% a 2–12 meses, mais que o ingênuo anual.
- **No TMP de 7 dias, o LightGBM é o melhor no CISAM** em todas as faixas (13% a 15%, contra 18% a 19% do ingênuo). No PROCAPE, o Prophet sem a pandemia é o melhor longe do último dado, e o LightGBM vem em segundo.
- **Nenhum modelo prevê o salto do TMP do HUOC em 2025.** A partir de 6 meses, todos erram de 29% a 37%, como os ingênuos.
- **No TMP, os intervalos da DHR e da MSTL crescem sem limite** longe do último dado: cobrem 100% dos valores, mas ficam até 6 vezes maiores que o próprio TMP. Os do LightGBM e do Prophet crescem pouco.

**Conclusão do passo:** o erro cresce com a distância. Na ocupação, o melhor modelo erra cerca de 5% a até 28 dias e de 6% a 11% a 2–12 meses. Para o uso com o SIH atrasado, ou com um modelo treinado até dezembro, o LightGBM é a escolha mais segura na ocupação e no TMP de 7 dias do CISAM e do PROCAPE. O teste final (seção 4.2) reproduz exatamente esse uso, com uma origem em 31/12/2025.

### Passo 12 — Desenho final com três modelos, sensibilidade e teste final

**Por quê:** a exploração dos passos 1 a 11 ficou ampla demais para o tempo do TCC. O trabalho passou a se concentrar nos três modelos que funcionaram (DHR, Prophet e LightGBM), cada um numa configuração justificada pelas mudanças de nível que a etapa 2 encontrou, e a validar a escolha com dados que não entraram nela.

**O que foi feito:**

- **Desenho final** (`comparar_tres_modelos.py`): DHR com `d = 1`, Prophet com tendência até 365 dias antes da origem e LightGBM com intervalo calibrado, todos com todo o histórico e o calendário base. A MSTL saiu, porque não usa calendário e não foi a melhor em nenhuma série. Regra de escolha simplificada: o menor erro; empate se o teste de Diebold-Mariano não separa (p ≥ 0,05); desempate pelo Winkler. Resultado na validação de 2025: LightGBM na ocupação do HUOC e do CISAM e no TMP do PROCAPE e do CISAM; DHR na ocupação do PROCAPE (empate com o LightGBM) e no TMP do HUOC.
- **Horizonte longo do Prophet com tendência flexível** (`horizonte_longo_tendencia365`): ela degrada longe do último dado (ocupação do HUOC: 17,2% a 6–12 meses, contra 8,2% com a tendência padrão).
- **Sensibilidade do LightGBM** (`historico_completo_lgb_*`, quatro variantes de hiperparâmetros): o erro muda no máximo 2% em 23 de 24 casos.
- **Escolha congelada** em `configuracoes_congeladas.json` (commit 9f9e86c, 02/11/2026), antes de qualquer resultado de 2026.
- **Dados de 2026:** além da TOH do CISAM (boletins, jan–set), o SIH publicado até ago/2026 completa as altas até abril, o que permitiu testar também a ocupação do HUOC e do PROCAPE e o TMP dos três hospitais (jan–abr, `01_coleta_dados/METODOLOGIA_DADOS.md`, seção 5.3).
- **Teste final de uma origem:** uma única previsão por modelo, feita em 31/12/2025, contra os valores de 2026.
- **Teste final com origem móvel:** as mesmas configurações congeladas, reajustadas a cada 6 dias ao longo de 2026 e prevendo de 1 a 28 dias, como na validação (`rodar_teste.py --teste-final-movel`, `avaliar_teste_final.py --movel`). **Por quê:** o teste de uma origem mistura o desempenho dos modelos com o efeito de uma origem atípica e da distância até o último dado; com origem móvel, as duas coisas se separam.
- **Combinação dos três modelos** (média das previsões e dos limites; `comparar_tres_modelos.py`, função `combinar`), avaliada só com dados de antes de 2026 (validação de 2025 e horizonte longo). **Por quê:** o teste de uma origem mostrou a DHR frágil quando o último valor é atípico, e a combinação, menos dependente de um modelo só, era a alternativa natural para a interface. Avaliar com 2026 seria escolher com o teste final.

**Resultado do teste final:** o escolhido ganhou da melhor referência ingênua em 8 das 15 séries-alvo, empatou em 1 e perdeu em 6; na ocupação, o erro foi de 12,5% a 16,8%, duas a três vezes o da validação. O intervalo de 95% cobriu de 88% a 100% dos valores em 14 das 15 séries-alvo. As causas foram eventos de 2026 que o histórico não anuncia (queda de ~20 p.p. na ocupação do CISAM de janeiro a abril; alta de 3–5 p.p. no HUOC e no PROCAPE) e uma origem atípica: em 31/12/2025, a ocupação do PROCAPE e o TMP de 7 dias do HUOC estavam fora do padrão dos anos anteriores, e a DHR com `d = 1` carregou esses desvios. O Prophet, o pior na validação, foi o melhor dos três em 9 séries-alvo. A escolha não foi refeita.

**Resultado com origem móvel** (teste decidido depois de ver o de uma origem, como análise complementar): com os dados em dia, 2026 se parece com 2025. O escolhido ganhou do melhor ingênuo em 26 de 27 combinações de série e horizonte (na validação, 25 de 27; empate = até 2% de diferença), com erro de 5,2% a 8,8% na ocupação e de 9,4% a 15,0% no TMP, e o intervalo de 95% cobriu de 87% a 98%. O Prophet voltou a ser o pior na ocupação: o bom resultado dele no teste de uma origem veio daquela origem. As exceções foram a ocupação do CISAM (8,8%, por causa da queda de janeiro a abril; 7,6% com as origens de maio a setembro) e o TMP do HUOC, em que a DHR (15,0%) ficou atrás do Prophet (13,3%) e do LightGBM (13,9%), mas ainda ganhou do ingênuo.

**Resultado da combinação:** na validação de 2025, empatou com a escolha em cinco séries (na ocupação do HUOC, +8,5%, sem diferença significativa, p = 0,12) e foi pior em uma (TMP do CISAM +13,8%, p = 0,01); no horizonte longo, não foi a melhor em nenhuma faixa de distância na ocupação. Não se justifica, e a recomendação é manter a escolha também na interface.

**Conclusão do passo:** o desenho final é mais simples e cada decisão tem justificativa. Os modelos escolhidos continuam bons em 2026 quando os dados estão em dia; o erro maior do teste de uma origem vem da distância até o último dado e de uma origem atípica, que expôs uma fragilidade da DHR. **O erro que vale depende de quão recentes são os dados:** na ocupação do CISAM, que tem boletim diário, o da origem móvel (8,8%); no HUOC e no PROCAPE, com o SIH atrasado, o do horizonte longo (6,4% a 7,6% com o modelo escolhido) e o do teste de uma origem (12% a 14%). É esse o número que o texto do TCC apresenta como erro realista. Detalhes em [`RESULTADOS_TRES_MODELOS.md`](RESULTADOS_TRES_MODELOS.md), seções 5 a 7.

---

## 6. Catálogo dos experimentos

Todos os experimentos usam os mesmos 15 alvos, a mesma origem móvel e as mesmas métricas. Mudam o período de treino, o calendário ou um ajuste de modelo. A lista completa está em `configuracao.py`.

| Grupo | Experimentos | Treino | Modelos que rodam | Validação | Tarefas rodadas | Processamento |
|---|---|---|---|---|---:|---:|
| Primeiro teste (passo 1) | `janela_3_anos` | 3 anos antes de cada origem | Todos | 2024–2025 (122 origens) | 60 | 3,7 h |
| Principal (passo 2) | `historico_completo` | Todo o histórico | Todos | 2025 (61 origens) | 60 | 12,7 h |
| Início do treino (passo 4) | `inicio_2017`, `inicio_2020`, `inicio_2022`, `inicio_2023` | Desde 1º de janeiro do ano | Todos | 2025 | 236 | 18,2 h |
| Pandemia (passo 5) | `historico_sem_pandemia` | Todo o histórico, sem mar/2020–dez/2022 | Todos, menos a MSTL | 2025 | 45 | 7,8 h |
| Calendário (passo 6) | `historico_completo_calendario`, `inicio_2022_calendario`, `historico_sem_pandemia_calendario` | O do experimento-base | DHR e Prophet; MSTL e referências copiadas | 2025 | 90 | 21,7 h |
| DHR com d = 1 (passo 8) | `<período>_d1`, nos 7 períodos | O do experimento-base | DHR, onde `d` muda; o resto é copiado | A do experimento-base | 18 | 4,3 h |
| Prophet com tendência flexível (passo 8) | `<período>_tendencia365`, `<período>_tendencia90`, nos 7 períodos | O do experimento-base | Prophet | A do experimento-base | 208 | 4,5 h |
| LightGBM (passo 10) | Os 7 períodos e os 3 com calendário (mais um modelo em cada) | O do experimento | LightGBM | 2025 | 149 | 1,9 h |
| Horizonte longo (passo 11) | `horizonte_longo`, `horizonte_longo_sem_pandemia`, `horizonte_longo_d1` | Todo o histórico, com e sem a pandemia | Todos (sem a MSTL sem a pandemia; a DHR com `d = 1` foi copiada) | 62 origens em 2024, até 365 dias | 135 | 20,2 h |
| **Total** | **34 experimentos** | | | | **1.001** | **≈ 95 h** |

- Uma **tarefa** é um modelo num alvo, em todas as origens. A MSTL (ETS e ARIMA) e as referências (ingênuo e ingênuo sazonal) contam como uma tarefa cada.
- No total, foram cerca de **80 mil ajustes de modelo**, cada um seguido da previsão dos dias seguintes.
- A primeira rodada do LightGBM, sem a calibração dos intervalos, levou mais 1,8 h e foi substituída (passo 10).
- **Processamento** é a soma do tempo das tarefas. Com 14 a 16 tarefas em paralelo, cada experimento levou de poucos minutos a cerca de 1h30.
- **Nenhuma tarefa terminou com falha.**

---

## 7. Ressalvas e limitações

- **A escolha em 2025 é otimista.** Até 63 configurações por série foram comparadas no mesmo ano de validação, 59 delas distintas:
  - 5 modelos em 7 períodos de treino;
  - a DHR, o Prophet e o LightGBM com calendário em 3 períodos;
  - 3 variantes nos 7 períodos.

  A melhor delas tende a parecer melhor do que será no futuro. Os p-valores do teste de Diebold-Mariano não corrigem essas comparações múltiplas; o Model Confidence Set (seção 4.6) corrige, e confirma a recomendação nos 12 casos. A margem de 10%, a regra única por indicador, a comparação com a configuração simples e o MCS reduzem, mas não eliminam, esse otimismo. **O erro esperado do modelo escolhido deve vir do teste final**, com dados que não entraram na escolha.
- **Decisões tomadas depois de ver 2025.** O passo 3 usou só dados até 2024. Já os ajustes do passo 8, a calibração dos intervalos do LightGBM (passo 10) e a própria regra de escolha (seção 4.5) foram definidos depois de ver resultados de 2025. Isso precisa ser declarado no texto do TCC.
- **A regra depende do conjunto de candidatas.** A margem é relativa à melhor configuração de cada critério. Por isso, acrescentar uma configuração pode mudar a escolha de outra. No TMP do PROCAPE, a nova variante do Prophet com o menor erro tirou a DHR desde 2022 da margem. Na ocupação, o LightGBM tirou a DHR sem a pandemia da margem no HUOC, e a regra única dos três hospitais caiu.
- **61 origens por série.** O teste separa bem diferenças grandes, mas não diferenças de poucos por cento.
- **A suavização do componente anual da MSTL** foi diagnosticada com origens do período de teste do primeiro experimento (passo 1).
- **TOH do HUOC e do PROCAPE vem do SIH**, que é um registro de cobrança. Parte da queda de fim de ano pode ser administrativa. Na TOH do CISAM, o SIH ficou longe do dashboard, por isso foram usados os boletins do hospital.
- **O TMP do HUOC depende da proporção de altas no mesmo dia** (passo 3e). Se ela mudar de novo, o nível do TMP muda sem aviso no histórico. O SIH guardado no projeto não traz o procedimento das AIHs, então não dá para saber o que mudou em 2025.
- **Calendário:** as datas especiais têm poucos dias por ano (23 em 2025), e o efeito delas é medido com pouca precisão.
- **Intervalos:**
  - os do LightGBM dependem da calibração, feita num único ano (o último do treino). Quando a série muda de nível de um ano para o outro, a calibração erra: no TMP do HUOC, o intervalo de 95% cobre 83%;
  - os da ocupação do CISAM são largos demais quando o treino tem muitos anos (98% a 99,7% de cobertura);
  - longe do último dado, os intervalos da DHR e da MSTL no TMP crescem sem limite (passo 11);
  - os intervalos não incluem a incerteza da escolha do modelo.
- **Horizonte longo num ano só.** O passo 11 tem as origens todas em 2024. As previsões longas de origens vizinhas cobrem quase os mesmos dias e são muito correlacionadas, então os resultados são descritivos.
- **Modelos não testados:** a etapa 2 sugeriu também o TBATS (De Livera, Hyndman & Snyder, 2011), que não foi testado. Do aprendizado de máquina, só o LightGBM foi testado, com hiperparâmetros fixos; redes neurais ficaram de fora (seção 3.6).

---

## 8. Próximos passos

**Decisões para conversar com o orientador:**

1. **Qual configuração levar para o teste final:** a recomendada pela regra, que mistura dois modelos e três períodos de treino, ou o LightGBM único, que fica praticamente igual em quatro séries e depende só da escolha do modelo (passo 10). O meio-termo é o LightGBM em todas as séries menos o TMP do HUOC, onde fica a DHR. Também dá para registrar mais de uma antes do teste e reportar todas.
2. **Calibração do LightGBM:** a CQR foi incluída depois de ver 2025. Calibrar com mais de um ano ou recalibrar a cada origem seria outro ajuste feito depois de ver 2025.
3. **Calendário ampliado:** manter ou não. A diferença é pequena nos dois sentidos.
4. **`d = 1` na DHR:** na interface, fixar `d = 1` não muda as configurações recomendadas e protege o modelo de mudanças de nível futuras. Com o reajuste diário, o KPSS poderia passar a escolher `d = 0` em algum momento, como aconteceu no horizonte longo (passo 11).
5. **Critério de escolha:** a regra da seção 4.5 é uma proposta. Outras opções seriam escolher só pelo erro ou por horizonte. Escolher por horizonte multiplica as comparações e deixa a seleção ainda mais otimista.
6. **Fonte de dados para a interface:** o SIH chega com 6 a 7 meses de atraso, então a ocupação do HUOC e do PROCAPE e o TMP seriam previstos sempre longe do último dado (passo 11). Pedir o censo diário aos hospitais permitiria prever a partir de dados recentes, como já acontece na ocupação do CISAM.

**Próximas etapas:**

1. **Teste final** com as configurações escolhidas, **sem escolher de novo**. Antes, registrar a escolha em `configuracoes_congeladas.json` e fazer o commit. Os dados: a TOH do CISAM de jan a set/2026 (boletins reservados) e, se o orientador concordar, o SIH de 2026 no HUOC e no PROCAPE (as AIHs ficam completas com alguns meses de atraso, até cerca de mar/2026).
2. **Interface (até 17/11):** reajustar diariamente os modelos escolhidos e mostrar a previsão e os intervalos de 80% e 95% por hospital e horizonte.
3. **Perguntar ao HUOC** o que mudou nas altas no mesmo dia em 2025.

---

## 9. Reprodutibilidade

**Ambiente:**

- Python 3.14, statsmodels 0.15.0, Prophet 1.5.0, LightGBM 4.7.0, pandas 3.0.6, numpy 2.5.3, scipy 1.18.1, matplotlib 3.11.2 e holidays 0.107 (`requirements.txt`);
- computador com 16 núcleos.

**Dados:** os dados não são versionados. A base diária é gerada pelos scripts da etapa 1 (`01_coleta_dados/`). As previsões, as especificações e as tabelas de cada experimento também não são versionadas, porque os scripts as regeneram. As figuras sobem para o repositório.

**Comandos** (a partir da raiz do repositório):

```bash
# 1. Experimentos-base (o mais demorado, historico_completo, leva cerca de 1h30 com 14 processos)
python 03_modelagem/rodar_teste.py --experimento historico_completo
python 03_modelagem/rodar_teste.py --experimento janela_3_anos
for e in inicio_2017 inicio_2020 inicio_2022 inicio_2023 historico_sem_pandemia; do
  python 03_modelagem/rodar_teste.py --experimento $e
done

# 2. Experimentos derivados (só o modelo que muda roda; o resto é copiado do experimento-base)
for b in historico_completo inicio_2022 historico_sem_pandemia; do
  python 03_modelagem/rodar_teste.py --experimento ${b}_calendario
done
for b in historico_completo janela_3_anos inicio_2017 inicio_2020 inicio_2022 inicio_2023 historico_sem_pandemia; do
  for s in d1 tendencia365 tendencia90; do
    python 03_modelagem/rodar_teste.py --experimento ${b}_$s
  done
done

# 3. LightGBM nos experimentos já rodados (passo 10; cerca de 20 min com 14 processos)
for e in historico_completo janela_3_anos inicio_2017 inicio_2020 inicio_2022 inicio_2023 historico_sem_pandemia \
         historico_completo_calendario inicio_2022_calendario historico_sem_pandemia_calendario; do
  python 03_modelagem/rodar_teste.py --experimento $e --modelos lightgbm
done

# 4. Horizonte longo (passo 11; cerca de 2 h com 14 processos)
for e in horizonte_longo horizonte_longo_sem_pandemia horizonte_longo_d1; do
  python 03_modelagem/rodar_teste.py --experimento $e
done

# 5. Avaliação
python 03_modelagem/avaliar.py --experimento historico_completo   # métricas e figuras de um experimento
python 03_modelagem/avaliar.py --experimento janela_3_anos
python 03_modelagem/comparar_experimentos.py                       # passo 2
python 03_modelagem/comparar_inicio_treino.py                      # passos 4 a 10
python 03_modelagem/comparar_horizonte_longo.py                    # passo 11
python 02_analise/analise_periodo_treino.py                        # passo 3

# 6. Teste final: só depois de gravar configuracoes_congeladas.json e fazer o commit
python 03_modelagem/rodar_teste.py --teste-final --experimento <experimento> --modelos <módulo> --hospitais CISAM
python 03_modelagem/rodar_teste.py --teste-final --experimento historico_completo --modelos referencias --hospitais CISAM
python 03_modelagem/avaliar_teste_final.py
```

Tarefas já gravadas são puladas, então uma rodada interrompida pode ser retomada. A semente do Prophet é fixa (`np.random.seed(0)`) para as simulações dos intervalos. O LightGBM roda com semente fixa e uma linha de execução por processo, então dá sempre o mesmo resultado.

**Onde está cada parte:**

| Arquivo | Conteúdo |
|---|---|
| `configuracao.py` | Parâmetros do teste e a lista de experimentos |
| `dados.py` | Alvos e variáveis de calendário |
| `modelos/` | Um arquivo por modelo, todos com a mesma interface |
| `validacao.py` | Origem móvel de um modelo num alvo |
| `rodar_teste.py` | Executa as tarefas (alvo × modelo) em paralelo |
| `avaliar.py` | Métricas e figuras de um experimento |
| `comparar_experimentos.py` | Histórico completo × janela de 3 anos |
| `comparar_inicio_treino.py` | Período de treino, pandemia, calendário, ajustes, teste de Diebold-Mariano, recomendação e Model Confidence Set |
| `comparar_horizonte_longo.py` | Erro por distância até a data prevista (passo 11) |
| `avaliar_teste_final.py` | Avaliação do teste final, a partir de `configuracoes_congeladas.json` |

---

## 10. Referências

Formato ABNT. Entre colchetes, onde cada referência foi usada.

**Método de previsão e modelos**

- BANDARA, K.; HYNDMAN, R. J.; BERGMEIR, C. MSTL: a seasonal-trend decomposition algorithm for time series with multiple seasonal patterns. **International Journal of Operational Research**, v. 52, n. 1, p. 79-98, 2025. DOI: 10.1504/IJOR.2025.143957. [MSTL, seção 3.3]
- CLEVELAND, R. B.; CLEVELAND, W. S.; McRAE, J. E.; TERPENNING, I. STL: a seasonal-trend decomposition procedure based on loess. **Journal of Official Statistics**, v. 6, n. 1, p. 3-73, 1990. [decomposição STL, seções 3.3 e 5]
- DE LIVERA, A. M.; HYNDMAN, R. J.; SNYDER, R. D. Forecasting time series with complex seasonal patterns using exponential smoothing. **Journal of the American Statistical Association**, v. 106, n. 496, p. 1513-1527, 2011. [TBATS, sugerido na etapa 2 e não testado, seção 7]
- FRIEDMAN, J. H. Greedy function approximation: a gradient boosting machine. **The Annals of Statistics**, v. 29, n. 5, p. 1189-1232, 2001. [*gradient boosting*, seção 3.6]
- HYNDMAN, R. J.; ATHANASOPOULOS, G. **Forecasting**: principles and practice. 3. ed. Melbourne: OTexts, 2021. Disponível em: https://otexts.com/fpp3/. [referência metodológica geral: referências ingênuas (5.2), métricas (5.8, 5.9), origem móvel (5.10), regressão com erros ARIMA (10.5), sazonalidade complexa, DHR e MSTL (12.1), Prophet (12.2)]
- HYNDMAN, R. J.; KHANDAKAR, Y. Automatic time series forecasting: the forecast package for R. **Journal of Statistical Software**, v. 27, n. 3, p. 1-22, 2008. [escolha de `d` pelo KPSS e das ordens pelo critério de informação, seção 3.2]
- HYNDMAN, R. J.; KOEHLER, A. B.; ORD, J. K.; SNYDER, R. D. **Forecasting with exponential smoothing**: the state space approach. Berlin: Springer, 2008. [ETS, seção 3.3]
- HURVICH, C. M.; TSAI, C.-L. Regression and time series model selection in small samples. **Biometrika**, v. 76, n. 2, p. 297-307, 1989. [AICc, seções 3.2 e 3.3]
- KE, G.; MENG, Q.; FINLEY, T.; WANG, T.; CHEN, W.; MA, W.; YE, Q.; LIU, T.-Y. LightGBM: a highly efficient gradient boosting decision tree. In: ADVANCES IN NEURAL INFORMATION PROCESSING SYSTEMS, 30., 2017, Long Beach. **Proceedings** [...]. Red Hook: Curran Associates, 2017. p. 3146-3154. [LightGBM, seção 3.6 e passo 10]
- KWIATKOWSKI, D.; PHILLIPS, P. C. B.; SCHMIDT, P.; SHIN, Y. Testing the null hypothesis of stationarity against the alternative of a unit root: how sure are we that economic time series have a unit root? **Journal of Econometrics**, v. 54, n. 1-3, p. 159-178, 1992. [teste KPSS, seções 3.2 e 5]
- MAKRIDAKIS, S.; SPILIOTIS, E.; ASSIMAKOPOULOS, V. M5 accuracy competition: results, findings, and conclusions. **International Journal of Forecasting**, v. 38, n. 4, p. 1346-1364, 2022. [desempenho do *gradient boosting* em competições de previsão, seção 3.6]
- TAYLOR, S. J.; LETHAM, B. Forecasting at scale. **The American Statistician**, v. 72, n. 1, p. 37-45, 2018. [Prophet, seções 3.4 e 5]

**Avaliação e comparação**

- DIEBOLD, F. X.; MARIANO, R. S. Comparing predictive accuracy. **Journal of Business & Economic Statistics**, v. 13, n. 3, p. 253-263, 1995. [teste de Diebold-Mariano, seção 4.4]
- GNEITING, T.; RAFTERY, A. E. Strictly proper scoring rules, prediction, and estimation. **Journal of the American Statistical Association**, v. 102, n. 477, p. 359-378, 2007. [escore de intervalo, seção 4.3]
- HARVEY, D.; LEYBOURNE, S.; NEWBOLD, P. Testing the equality of prediction mean squared errors. **International Journal of Forecasting**, v. 13, n. 2, p. 281-291, 1997. [correção do teste de Diebold-Mariano para amostras pequenas, seção 4.4]
- HANSEN, P. R.; LUNDE, A.; NASON, J. M. The model confidence set. **Econometrica**, v. 79, n. 2, p. 453-497, 2011. [Model Confidence Set, seção 4.6 e passo 9]
- HYNDMAN, R. J.; KOEHLER, A. B. Another look at measures of forecast accuracy. **International Journal of Forecasting**, v. 22, n. 4, p. 679-688, 2006. [MASE, seção 4.3]
- KÜNSCH, H. R. The jackknife and the bootstrap for general stationary observations. **The Annals of Statistics**, v. 17, n. 3, p. 1217-1241, 1989. [bootstrap de blocos móveis no Model Confidence Set, seção 4.6]
- NEWEY, W. K.; WEST, K. D. A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance matrix. **Econometrica**, v. 55, n. 3, p. 703-708, 1987. [variância no teste de Diebold-Mariano e erros HAC na regressão das datas especiais, seções 4.4 e 5]
- ROMANO, Y.; PATTERSON, E.; CANDÈS, E. J. Conformalized quantile regression. In: ADVANCES IN NEURAL INFORMATION PROCESSING SYSTEMS, 32., 2019, Vancouver. **Proceedings** [...]. Red Hook: Curran Associates, 2019. p. 3543-3553. [calibração dos intervalos do LightGBM, seção 3.6 e passo 10]
- TASHMAN, L. J. Out-of-sample tests of forecasting accuracy: an analysis and review. **International Journal of Forecasting**, v. 16, n. 4, p. 437-450, 2000. [origem móvel, seção 4.1]
- TRUONG, C.; OUDRE, L.; VAYATIS, N. Selective review of offline change point detection methods. **Signal Processing**, v. 167, 107299, 2020. [segmentação binária com penalidade para os regimes de nível, passo 3a]
- WINKLER, R. L. A decision-theoretic approach to interval estimation. **Journal of the American Statistical Association**, v. 67, n. 337, p. 187-191, 1972. [escore de Winkler, seção 4.3]

**Dados e definições**

- BRASIL. Ministério da Saúde. Secretaria de Assistência à Saúde. Portaria nº 312, de 30 de abril de 2002. Estabelece a padronização da nomenclatura no censo hospitalar. **Diário Oficial da União**, Brasília, DF, 2 maio 2002. [definição de TOH e TMP, seção 1.1]
- BRASIL. Ministério da Saúde. DATASUS. **Sistema de Informações Hospitalares do SUS (SIH/SUS)** e **Cadastro Nacional de Estabelecimentos de Saúde (CNES)**: arquivos de dados. Disponível em: ftp://ftp.datasus.gov.br. Acesso em: out. 2026. [séries do HUOC e do PROCAPE e TMP do CISAM, seção 1.3]
- UNIVERSIDADE DE PERNAMBUCO. Complexo Hospitalar. **Dashboard DCHU**. Recife, 2025. Disponível em: https://upe.br/complexo-hospitalar/dashboard-dchu. [conferência das séries, seções 1.3 e 5]

**Software**

- SEABOLD, S.; PERKTOLD, J. Statsmodels: econometric and statistical modeling with Python. In: PYTHON IN SCIENCE CONFERENCE, 9., 2010, Austin. **Proceedings** [...]. Austin: SciPy, 2010. p. 92-96. [SARIMAX, ETS, ARIMA, MSTL e KPSS]
- Prophet, versão 1.5.0. Disponível em: https://facebook.github.io/prophet/.
- LightGBM, versão 4.7.0. Disponível em: https://lightgbm.readthedocs.io/.
- holidays, versão 0.107 (feriados nacionais e de Pernambuco). Disponível em: https://pypi.org/project/holidays/.

---

## Apêndice A. Glossário

| Termo | Significado |
|---|---|
| **Origem** | O dia em que a previsão é feita, com os dados disponíveis até ele |
| **Horizonte** | Quantos dias à frente da origem está o dia previsto |
| **Configuração** | Combinação de modelo, período de treino e calendário |
| **Especificação** | Escolhas de estrutura do modelo (ordem do ARIMA, K, tipo de ETS), feitas uma vez antes da validação |
| **d** | Número de diferenças do ARIMA. Com `d = 0`, o modelo volta para a média do treino; com `d = 1`, parte do último nível |
| **KPSS** | Teste cuja hipótese nula é que a série é estacionária; usado para escolher `d` |
| **AICc** | Critério de informação de Akaike corrigido para amostras pequenas; menor é melhor |
| **Termos de Fourier** | Pares de seno e cosseno que descrevem um padrão sazonal suave; K é o número de pares |
| **Ponto de mudança** | Data em que o Prophet permite que a inclinação da tendência mude |
| **Cobertura** | Percentual dos valores observados que caem dentro do intervalo de previsão |
| **Escore de Winkler** | Largura do intervalo mais uma penalidade para cada valor fora dele (menor é melhor) |
| **Diebold-Mariano** | Teste para saber se duas previsões têm, em média, a mesma perda |
| **Gradient boosting** | Modelo que soma muitas árvores de decisão pequenas, cada uma corrigindo o erro das anteriores; o LightGBM é uma implementação |
| **Regressão quantílica** | Modelo que prevê um quantil (por exemplo, o de 97,5%) em vez da média; dois quantis formam um intervalo |
| **CQR** | Regressão quantílica conformalizada: corrige a largura dos intervalos com os erros observados fora do treino |
| **Distância** | Dias entre o último dado usado e a data prevista; no horizonte longo, chega a 365 dias |

---

## Apêndice B. Especificações escolhidas

Especificações escolhidas com os dados até 31/12/2024. Os parâmetros são reestimados em cada origem.

**Configuração recomendada:**

| Série | Configuração | Especificação |
|---|---|---|
| TOH do HUOC | LightGBM sem a pandemia | 377 árvores |
| TOH do PROCAPE | DHR sem a pandemia, com calendário | ARIMA(2, 1, 2), K = 8 |
| TOH do CISAM | DHR desde 2023 | ARIMA(1, 1, 2), K = 2 |
| TMP do HUOC: 3, 7, 14 e 28 dias | DHR com todo o histórico, com calendário | ARIMA(3, 1, 2) com K = 2 nas janelas de 3, 7 e 14 dias; ARIMA(1, 1, 2) com K = 8 na de 28 |
| TMP do PROCAPE | LightGBM com todo o histórico, com calendário | 69, 50, 50 e 143 árvores (janelas de 3, 7, 14 e 28 dias) |
| TMP do CISAM | LightGBM com todo o histórico | 50, 88, 250 e 50 árvores |

No LightGBM, os hiperparâmetros são fixos (seção 3.6); o que muda por série é o número de árvores e a correção dos intervalos.

**LightGBM único (passo 10):** todo o histórico, sem calendário ampliado. Árvores: 307 (TOH do HUOC), 104 (TOH do PROCAPE), 50 (TOH do CISAM); no TMP de 3, 7, 14 e 28 dias, 197, 50, 50 e 50 (HUOC), 59, 60, 53 e 50 (PROCAPE) e 50, 88, 250 e 50 (CISAM).

**Configuração simples do passo 9:**

| Série | Especificação da DHR com `d = 1` e todo o histórico |
|---|---|
| TOH do HUOC | ARIMA(3, 1, 2), K = 8 |
| TOH do PROCAPE | ARIMA(2, 1, 2), K = 8 |
| TOH do CISAM | ARIMA(2, 1, 2), K = 2 |
| TMP do HUOC | ARIMA(3, 1, 2), K = 2 nas janelas de 3, 7 e 14 dias; ARIMA(2, 1, 2), K = 8 na de 28 |
| TMP do PROCAPE | ARIMA(3, 1, 2), K = 2 nas janelas de 3, 7 e 14 dias; ARIMA(1, 1, 1), K = 2 na de 28 |
| TMP do CISAM | Prophet com todo o histórico, padrão |

As especificações de todos os experimentos ficam em `resultados/<experimento>/especificacoes/`, que não é versionada.
