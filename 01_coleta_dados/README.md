# Etapa 1 — Coleta e organização dos dados

Esta etapa produz as **bases consolidadas** usadas nas etapas de análise e modelagem: seis séries (TOH e TMP de HUOC, PROCAPE e CISAM) de 2008 a dezembro de 2025, em duas versões, **mensal** e **diária**.

O porquê de cada decisão (escolha das fontes, regras de limpeza, validação contra o dashboard e limitações) está em [`METODOLOGIA_DADOS.md`](METODOLOGIA_DADOS.md). Este README explica **o que cada script faz e como ele foi usado**.

## Visão geral do fluxo

```
  FTP DATASUS (SIH-RD + CNES-LT)          Boletins diários do CISAM (planilhas internas)
              │                                           │
      coleta_sih.py baixar / complementar                 │
              │                                           │
       dados/brutos/{sih,lt}/*.parquet       dados/fontes/BOLETIM DIÁRIO/*.xlsx
              │                                           │
      coleta_sih.py serie                        boletins_cisam.py
              │                                           │
              └──────────► dados/intermediarios/ ◄────────┘
                                   │
                            consolidar.py  ◄── dados/fontes/ (dashboard, para validação)
                                   │
                         consolidar_diario.py
                                   │
                     dados/base_consolidada/
                       ├── base_consolidada.xlsx           (mensal, leitura humana, em abas)
                       ├── series_mensais.csv              (mensal, entrada da modelagem)
                       ├── base_consolidada_diaria.xlsx    (diária, leitura humana, em abas)
                       └── series_diarias.csv              (diária, entrada da modelagem)
```

## Scripts

### `coleta_sih.py`: busca dos dados do DATASUS

Baixa os microdados públicos do **SIH/SUS** (internações, arquivos `RD`) e do **CNES** (leitos, arquivos `LT`) do FTP do DATASUS. Depois reconstrói o censo diário de cada hospital e calcula as séries de TOH e TMP. Cada passo é um comando separado:

| Comando | O que faz | Saída |
|---|---|---|
| `descobrir [--ano A --mes M]` | Baixa um mês do SIH e lista os hospitais de Recife com mais internações. Serve só para **conferir os códigos CNES** dos três hospitais, que já estão configurados no topo do script | Tabela no terminal |
| `baixar` | Baixa, mês a mês, os arquivos SIH e CNES de jan/2008 a dez/2025. Mantém só as linhas dos três hospitais e as colunas necessárias, e salva em Parquet. **Pula arquivos já baixados**, então pode ser interrompido e retomado | `dados/brutos/sih/RDPE*.parquet`, `dados/brutos/lt/LTPE*.parquet` |
| `complementar` | Baixa **apenas** as competências SIH de jan a abr/2026. Elas trazem as AIHs de altas ocorridas no fim de 2025, que só são cobradas meses depois. Não baixa de novo nada do que já existe e não estende a série para 2026 | `dados/brutos/sih/RDPE260[1-4].parquet` |
| `serie` | Reconstrói o censo diário a partir das datas de internação e alta das AIHs e calcula, por hospital, pacientes-dia, leitos-dia, TOH, altas e TMP, por dia e por mês. Corta tudo em 31/12/2025 | `dados/intermediarios/{HUOC,PROCAPE,CISAM}_{diario,semanal,mensal,tmp_diario,tmp_mensal}.csv`, `serie_modelagem.csv` e gráficos semanais |

Configurações principais no topo do arquivo:
- `HOSPITAIS`: códigos CNES;
- `ANO_INI/ANO_FIM`: período da série;
- `COMPL_ANO_FIM/COMPL_MES_FIM`: meses complementares;
- `COL_LEITOS`: leitos SUS;
- `DIAS_PERM_MAX`: limite de permanência;
- `CORTE_INICIO_DIAS`: aquecimento do censo.

### `boletins_cisam.py`: conversão dos boletins do CISAM

Lê todos os boletins diários de leitos do CISAM. Há um arquivo por ano e uma aba por mês, e o formato mudou entre 2017 e 2026. O script limpa os registros e calcula a **TOH mensal** dos setores de internação. É a fonte da TOH do CISAM, porque o SIH não representa a ocupação real dessa unidade (ver seção 4.6 da metodologia).

O script:

1. localiza em cada aba os setores e as colunas de capacidade e de leitos ocupados;
2. descarta datas fora da aba, dias não preenchidos (abas-modelo), duplicatas entre arquivos e erros de digitação (ocupados acima de 2× a capacidade usual);
3. agrega por mês: TOH = 100 × soma dos leitos ocupados / soma da capacidade, só nos setores de internação;
4. marca meses parciais (menos dias que o mês) e ausentes;
5. calcula também a TOH de cada dia e marca os dias em que falta algum setor de internação.

Saídas em `dados/intermediarios/`:
- `CISAM_boletim_diario.csv`: registros válidos, um por dia e setor;
- `CISAM_boletim_toh_diaria.csv`: TOH de cada dia, com o número de setores registrados;
- `CISAM_boletim_mensal.csv`: TOH mensal, com dias registrados e qualidade;
- `CISAM_boletim_setores.csv`: TOH mensal de cada setor;
- `CISAM_boletim_descartes.csv`: tudo o que foi descartado e o motivo.

### `consolidar.py`: montagem da base final

Junta as séries do SIH (HUOC e PROCAPE; TMP do CISAM) com a TOH dos boletins (CISAM). Aplica o período de cada série, interpola os dois meses sem boletim e gera a base em dois formatos:

- **`base_consolidada.xlsx`**: planilha organizada em abas. LEIA-ME, séries lado a lado, formato longo, detalhamento por hospital, TOH por setor do CISAM, CISAM 2026 (reservado para teste), validação anual contra o dashboard e registro de qualidade. Meses parciais e imputados aparecem coloridos.
- **`series_mensais.csv`**: formato longo (uma linha por série e mês), com as colunas `serie, hospital, indicador, mes, valor, unidade, qualidade, n_base, base_calculo, fonte, periodo_covid`. É a entrada das etapas 2 e 3.

### `consolidar_diario.py`: montagem da base diária

Versão diária da base, feita a pedido do orientador para permitir previsões por dia. Usa as mesmas fontes, regras de limpeza e início de cada série da base mensal:

- **TOH do dia** = 100 × pacientes internados no dia / leitos do dia;
- **TMP do dia** = dias de permanência das altas do dia / altas do dia. É a mesma conta do TMP mensal, com o dia no lugar do mês.

Dias sem registro **não são imputados**: ficam fora da série. São os dias sem boletim ou com boletim incompleto (TOH do CISAM) e os dias sem nenhuma alta (TMP). A justificativa de cada escolha está na seção 5.2 da [metodologia](METODOLOGIA_DADOS.md).

- **`base_consolidada_diaria.xlsx`**: LEIA-ME, séries lado a lado (um dia por linha), formato longo, detalhamento por hospital, CISAM 2026 (reservado para teste), conferência com a base mensal, feriados e registro de qualidade com os dias removidos.
- **`series_diarias.csv`**: formato longo (uma linha por série e dia com valor), com as colunas `serie, hospital, indicador, data, valor, valor_7d, numerador, denominador, unidade, fonte, dia_semana, feriado, periodo_covid`.
  - `valor_7d` é o indicador calculado sobre os 7 dias que terminam na data. Ele tira o ciclo da semana e reduz o ruído do TMP diário.
  - `numerador` e `denominador` permitem agregar a base em qualquer período (semana, mês): basta somar os dois e dividir.

## Como foi usado (ordem de execução)

A partir da raiz do repositório, com o ambiente virtual ativo:

```bash
# 1. Download completo, 2008–2025 (feito uma vez; leva bastante tempo)
python 01_coleta_dados/coleta_sih.py baixar

# 2. Complemento jan–abr/2026, para fechar as altas de 2025
python 01_coleta_dados/coleta_sih.py complementar

# 3. Séries a partir do SIH
python 01_coleta_dados/coleta_sih.py serie

# 4. Série da TOH do CISAM a partir dos boletins
#    (exige os boletins em dados/fontes/BOLETIM DIÁRIO/)
python 01_coleta_dados/boletins_cisam.py

# 5. Base consolidada mensal (exige a cópia do dashboard em dados/fontes/)
python 01_coleta_dados/consolidar.py

# 6. Base consolidada diária (usa a mensal na conferência)
python 01_coleta_dados/consolidar_diario.py
```

Os scripts usam caminhos relativos à raiz do repositório, então podem ser executados a partir de qualquer pasta.

## Resultado

| Série | Fonte | Período | Meses | Dias com valor |
|---|---|---|---:|---:|
| HUOC TOH | SIH + CNES | 04/2008 – 12/2025 | 213 | 6.484 |
| HUOC TMP | SIH | 01/2008 – 12/2025 | 216 | 6.575 |
| PROCAPE TOH | SIH + CNES | 04/2008 – 12/2025 | 213 | 6.484 |
| PROCAPE TMP | SIH | 01/2008 – 12/2025 | 216 | 6.557 (18 dias sem alta) |
| CISAM TOH | Boletins diários | 01/2017 – 12/2025 | 108 (11 parciais, 2 imputados) | 3.151 (136 dias sem boletim completo) |
| CISAM TMP | SIH | 04/2014 – 12/2025 | 141 | 4.293 |
