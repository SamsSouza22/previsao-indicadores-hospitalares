# Modelagem e previsão de indicadores hospitalares — Complexo Hospitalar da UPE

Trabalho de Conclusão de Curso (Engenharia da Computação — POLI/UPE).

**Autora:** Samara Simplicio de Souza
**Orientador:** Prof. Cleyton Mário de Oliveira Rodrigues

O projeto desenvolve uma solução para **prever a Taxa de Ocupação Hospitalar (TOH) e o Tempo Médio de Permanência (TMP)** das três unidades do Complexo Hospitalar da Universidade de Pernambuco:

- **HUOC**: Hospital Universitário Oswaldo Cruz
- **PROCAPE**: Pronto-Socorro Cardiológico Universitário de Pernambuco Prof. Luiz Tavares
- **CISAM**: Centro Integrado de Saúde Amaury de Medeiros

Hoje o Dashboard DCHU da UPE mostra esses indicadores apenas de forma retrospectiva e anual. A proposta é acrescentar previsões com intervalos de incerteza, apresentadas numa interface web. O pré-projeto previa previsões mensais; depois da análise das séries, o trabalho passou a usar **dados diários** (ver [`03_modelagem/`](03_modelagem/)).

## Etapas

O repositório é dividido nas quatro etapas do trabalho, cada uma na sua pasta e com o seu próprio README.

| Pasta | Etapa | Situação |
|---|---|---|
| [`01_coleta_dados/`](01_coleta_dados/) | Busca dos dados (DATASUS e boletins do CISAM), tratamento e montagem das bases consolidadas mensal e diária | ✅ Concluída |
| [`02_analise/`](02_analise/) | Análise exploratória das séries mensais e diárias: tendência, sazonalidade, efeitos de calendário e diferenças entre unidades; indicação dos modelos | ✅ Concluída |
| [`03_modelagem/`](03_modelagem/) | Teste dos modelos de previsão diária com validação temporal, hospital a hospital. Desenho final: regressão harmônica dinâmica, Prophet e LightGBM; horizonte longo e teste final em 2026 | ✅ Concluída |
| [`04_interface/`](04_interface/) | Aba "Previsões" do Dashboard DCHU: previsão de cada hospital e indicador com as faixas de 80% e 95%, a data do último dado e o erro esperado; script que gera as previsões | 🚧 Protótipo pronto; falta integrar ao dashboard |

## Estrutura

```
.
├── 01_coleta_dados/      scripts de coleta e tratamento + METODOLOGIA_DADOS.md
├── 02_analise/           scripts e relatórios da análise (ANALISE_SERIES.md e ANALISE_SERIES_DIARIAS.md)
├── 03_modelagem/         teste dos modelos, RELATORIO_ETAPA_3.md (relatório completo) e RESULTADOS_*.md
├── 04_interface/         aba de previsões do Dashboard DCHU (protótipo) e gerar_previsoes.py
├── dados/                NÃO versionada; ver dados/README.md
│   ├── fontes/           boletins do CISAM e cópia do dashboard (recebidos, não baixáveis)
│   ├── brutos/           microdados SIH e CNES baixados do DATASUS
│   ├── intermediarios/   séries geradas pelos scripts da etapa 1
│   └── base_consolidada/ bases finais: mensal (base_consolidada.xlsx, series_mensais.csv)
│                         e diária (base_consolidada_diaria.xlsx, series_diarias.csv)
└── requirements.txt
```

## Como começar

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Depois, siga o passo a passo em [`01_coleta_dados/README.md`](01_coleta_dados/README.md) para gerar a base de dados.

## Sobre os dados

A pasta `dados/` **não está no repositório**. Isso vale por dois motivos:

- os microdados do DATASUS são públicos e podem ser baixados de novo pelos scripts;
- os boletins diários do CISAM são planilhas internas do hospital e foram obtidos com a instituição.
