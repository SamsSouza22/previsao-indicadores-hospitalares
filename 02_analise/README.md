# Etapa 2 — Análise das séries

Análise exploratória das seis séries mensais da base consolidada. Atende ao objetivo específico 1 do pré-projeto (tendências, variações, padrões sazonais e diferenças entre unidades) e fundamenta a escolha dos modelos da etapa 3.

📄 **Resultados e interpretação:** [`ANALISE_SERIES.md`](ANALISE_SERIES.md)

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

## Como rodar

```bash
python 02_analise/analise_series.py
```

Requer a base consolidada da etapa 1 em `dados/base_consolidada/`.
