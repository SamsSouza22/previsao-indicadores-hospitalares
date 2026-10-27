# dados/

O conteúdo desta pasta **não é versionado**. Só este arquivo vai para o repositório. Para gerar ou obter os dados, siga [`01_coleta_dados/README.md`](../01_coleta_dados/README.md).

| Subpasta | Conteúdo | Origem |
|---|---|---|
| `fontes/BOLETIM DIÁRIO/` | Boletins diários de leitos do CISAM, 2017 a set/2026 (`BOLETIM 2017.xlsx` ... `BOLETIM 2026 - SETEMBRO.xlsx`) | Recebidos da instituição; **colocar manualmente** |
| `fontes/DATABASE Dashboard DCHU [CÓPIA SAÚDE DIGITAL].xlsx` | Cópia da base do Dashboard DCHU (indicadores anuais) | Recebida da instituição; **colocar manualmente** |
| `brutos/sih/` | Microdados SIH/SUS (AIHs) dos três hospitais, um `.parquet` por competência (RDPE0801 ... RDPE2604) | `coleta_sih.py baixar` e `complementar` |
| `brutos/lt/` | Leitos CNES dos três hospitais, um `.parquet` por competência (LTPE0801 ... LTPE2512) | `coleta_sih.py baixar` |
| `intermediarios/` | Séries por hospital (diária, semanal, mensal) e séries dos boletins do CISAM | `coleta_sih.py serie` e `boletins_cisam.py` |
| `base_consolidada/` | Base mensal: `base_consolidada.xlsx` (planilha com abas) e `series_mensais.csv` (entrada da modelagem) | `consolidar.py` |
| `base_consolidada/` | Base diária: `base_consolidada_diaria.xlsx` e `series_diarias.csv` | `consolidar_diario.py` |
