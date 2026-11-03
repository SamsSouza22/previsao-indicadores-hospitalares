# Etapa 2 — Análise das séries

Análise exploratória das seis séries mensais da base consolidada. Atende ao objetivo específico 1 do pré-projeto (tendências, variações, padrões sazonais e diferenças entre unidades) e fundamenta a escolha dos modelos da etapa 3.

📄 **Resultados e interpretação:**
- base mensal: [`ANALISE_SERIES.md`](ANALISE_SERIES.md)
- base diária: [`ANALISE_SERIES_DIARIAS.md`](ANALISE_SERIES_DIARIAS.md)
- período de treino, pandemia e datas especiais (feita durante a etapa 3): [`ANALISE_PERIODO_TREINO.md`](ANALISE_PERIODO_TREINO.md)

## Script

### `analise_series.py`

Lê `dados/base_consolidada/series_mensais.csv` (gerado na etapa 1) e segue o roteiro do FPP3 (Hyndman & Athanasopoulos, 3ª ed.):

| Análise | Método | Saída |
|---|---|---|
| Descritivas | média, DP, CV, mínimo, máximo; médias antes, durante e depois da pandemia | `tabelas/01_descritivas.csv` |
| Gráfico temporal | valor mensal + média móvel de 12 meses | `figuras/01_series_temporais.png` |
| Sazonalidade | desvio em relação à tendência por mês; gráfico sazonal por ano; teste de Kruskal-Wallis | `figuras/02_perfil_sazonal.png`, `figuras/05_graficos_sazonais_por_ano.png` |
| Decomposição | STL robusta (período 12); força da tendência e da sazonalidade | `figuras/03_stl_<série>.png`, `tabelas/02_caracteristicas.csv` |
| Autocorrelação | ACF/PACF até o lag 36; Ljung-Box | `figuras/04_acf_pacf.png`, `tabelas/02_caracteristicas.csv` |
| Estacionariedade | ADF, KPSS; número de diferenças (ndiffs/nsdiffs) | `tabelas/02_caracteristicas.csv` |
| Transformação | lambda de Box-Cox (Guerrero) | `tabelas/02_caracteristicas.csv` |
| Quebras e atípicos | segmentação binária na média (BIC); resíduo STL > 3 IQR | `tabelas/03_regimes_nivel.csv`, `tabelas/02_caracteristicas.csv` |
| Diferenças entre unidades | correlação das variações mensais (2017+) | `tabelas/04_correlacao_variacoes.csv` |
| Previsibilidade | MAE do ingênuo, do ingênuo sazonal e da média de 12 meses (últimos 36 meses) | `tabelas/05_previsibilidade_referencias.csv` |

As saídas ficam em `02_analise/resultados/`. Só as figuras vão para o repositório: as tabelas são geradas localmente ao rodar o script, e os números delas já estão em `ANALISE_SERIES.md`.

### `analise_series_diarias.py`

Lê `dados/base_consolidada/series_diarias.csv` e aplica o mesmo roteiro à base diária, com as adaptações para duas sazonalidades (semana e ano) e efeitos de calendário (FPP3, seções 7.4 e 12.1):

| Análise | Método | Saída |
|---|---|---|
| Três escalas | desvio padrão no dia, na janela de 7 dias e no mês; gráfico de 2024–2025 | `diaria/tabelas/01_descritivas.csv`, `diaria/figuras/01_series_2024_2025.png` |
| Decomposição | MSTL robusta (períodos 7 e 365); força da tendência e das duas sazonalidades | `diaria/figuras/04_mstl_<série>.png`, `diaria/tabelas/02_caracteristicas.csv` |
| Sazonalidade semanal | desvio por dia da semana, antes e depois da Covid; Kruskal-Wallis | `diaria/figuras/02_perfil_semanal.png` |
| Efeitos de calendário | regressão com feriado, véspera, dia seguinte e 24–31/12 (efeitos de mês e dia da semana; erros HAC) | `diaria/figuras/03_efeitos_calendario.png`, `diaria/tabelas/03_efeitos_calendario.csv` |
| Autocorrelação | ACF/PACF até o lag 42 e ACF até 1 ano; Ljung-Box | `diaria/figuras/05_acf_pacf.png` |
| Estacionariedade | ADF, KPSS, ndiffs; diferenciação sazonal semanal pela força semanal | `diaria/tabelas/02_caracteristicas.csv` |
| Variância do TMP | resíduo nos dias com poucas e com muitas altas | `diaria/tabelas/02_caracteristicas.csv` |
| Diferenças entre unidades | correlação dos resíduos da MSTL (2017+) | `diaria/tabelas/04_correlacao_residuos.csv` |
| Previsibilidade | erro relativo de referências ingênuas no dia e na janela de 7 dias (2023–2025) | `diaria/tabelas/05_previsibilidade_referencias.csv` |

As saídas ficam em `02_analise/resultados/diaria/`. Também aqui só as figuras vão para o repositório.

### `analise_periodo_treino.py`

Feita durante a etapa 3, para escolher a partir de quando treinar os modelos. Usa só dados até 2024 (2025 é o ano de validação):

| Análise | Método | Saída |
|---|---|---|
| Regimes de nível | segmentação binária na média da série mensal dessazonalizada (BIC, regimes de 12 meses ou mais) | `periodo_treino/figuras/01_regimes_nivel.png`, `periodo_treino/tabelas/01_regimes_nivel.csv` |
| Comportamento por ano | nível, dias úteis − fim de semana, efeito do feriado e de 24–31/12, ruído | `periodo_treino/figuras/02_comportamento_por_ano.png`, `periodo_treino/tabelas/02_comportamento_anual.csv` |
| Perfil semanal | desvio por dia da semana antes, durante e depois da pandemia | `periodo_treino/figuras/03_perfil_semanal_por_periodo.png` |
| Datas especiais | regressão com Carnaval, pontos facultativos, São João, férias de julho e início de janeiro (efeitos de mês e dia da semana; erros HAC) | `periodo_treino/figuras/04_datas_candidatas.png`, `periodo_treino/tabelas/04_datas_candidatas.csv` |
| Altas no mesmo dia | proporção de AIHs com `DIAS_PERM` = 0 e TMP anual com e sem elas (lê os microdados em `dados/brutos/sih/`; inclui 2025, só para descrição) | `periodo_treino/figuras/05_altas_mesmo_dia.png`, `periodo_treino/tabelas/05_altas_mesmo_dia.csv` |

## Como rodar

```bash
python 02_analise/analise_series.py           # base mensal
python 02_analise/analise_series_diarias.py   # base diária (cerca de 1,5 minuto)
python 02_analise/analise_periodo_treino.py   # período de treino e datas especiais
```

Requer as bases consolidadas da etapa 1 em `dados/base_consolidada/`.
