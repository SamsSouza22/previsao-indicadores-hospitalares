# Extração e tratamento dos dados

Este documento descreve como foram obtidas e tratadas as séries mensais de Taxa de Ocupação Hospitalar (TOH) e Tempo Médio de Permanência (TMP) das três unidades do Complexo Hospitalar da Universidade de Pernambuco: HUOC, PROCAPE e CISAM. Para cada etapa, registra também o motivo da escolha feita.

O resultado é a base consolidada em `dados/base_consolidada/`, com seis séries mensais (TOH e TMP × 3 hospitais) que terminam em dezembro de 2025.

---

## 1. Ponto de partida: por que não usar só o dashboard

A fonte institucional disponível era o Dashboard DCHU, que publica TOH e TMP **consolidados por ano** (2013 a 2025, 13 valores por hospital). Treze pontos não bastam para ajustar e validar modelos de séries temporais. Eles não permitem observar sazonalidade nem reservar um período de teste. Além disso, o objetivo do projeto é prever valores *mensais*.

Por isso, foi preciso reconstruir as séries em frequência mensal a partir de outras fontes. O dashboard foi mantido como referência para validação (seção 6).

---

## 2. Fontes de dados

### 2.1 SIH/SUS: Sistema de Informações Hospitalares (DATASUS)

Microdados públicos das **Autorizações de Internação Hospitalar (AIH)** pagas pelo SUS, arquivos `RD` (AIH reduzida) do estado de Pernambuco. Cada registro é uma internação e traz as datas de internação e de alta.

- **Obtenção:** download automatizado do FTP público do DATASUS (`ftp.datasus.gov.br`) pelo script `coleta_sih.py`. Os arquivos `.dbc` são descompactados, filtrados pelos códigos CNES dos três hospitais e gravados em `dados/brutos/sih/` (formato Parquet).
- **Estabelecimentos (CNES):** HUOC `0000477`, PROCAPE `3983730`, CISAM `2711613`.
- **Campos utilizados:** `CNES`, `N_AIH` (número da AIH), `DT_INTER` (data de internação), `DT_SAIDA` (data de alta), `DIAS_PERM` (dias de permanência), `MUNIC_MOV` e `IDENT`.
- **Período:** competências de janeiro/2008 (início do SIH no formato atual) a dezembro/2025.
- **Competências complementares (jan–abr/2026):** a AIH só aparece no SIH na competência em que é apresentada para cobrança, o que acontece algumas semanas ou meses depois da alta. Sem os arquivos de 2026, as altas do fim de 2025 ficariam incompletas. Em dezembro/2025, por exemplo, o PROCAPE tinha 250 altas registradas contra cerca de 550 num mês normal. Medimos esse atraso nos próprios dados: considerando as altas de 2019–2024, **100% das AIHs dos três hospitais foram apresentadas em até 4 meses**. Por isso, foram baixadas também as competências de janeiro a abril de 2026 (comando `coleta_sih.py complementar`). Elas servem **apenas para completar as altas até dez/2025**. A série não avança para 2026.

### 2.2 CNES-LT: Cadastro Nacional de Estabelecimentos de Saúde, leitos (DATASUS)

Quantidade de leitos cadastrados por estabelecimento, tipo de leito e mês, obtida do mesmo FTP e gravada em `dados/brutos/lt/`.

- **Leitos considerados:** leitos SUS (`QT_SUS`) de todos os tipos, **exceto hospital-dia**, que não é leito de internação. Os três hospitais são integralmente SUS.
- **Uso:** denominador da TOH de HUOC e PROCAPE (leitos-dia do mês).
- **Conferência:** a soma dos leitos ficou próxima do número informado na Tabela 1 do dashboard. Por exemplo, em 2021: HUOC 432 × 452, PROCAPE 252 × 252, CISAM 108 × 108.

### 2.3 Boletins diários de leitos do CISAM

Planilhas internas do CISAM (`dados/fontes/BOLETIM DIÁRIO/`), recebidas da equipe que conduzia o trabalho anteriormente. Há um arquivo por ano, com uma aba por mês. Para **cada dia e cada setor**, o boletim registra a capacidade instalada e o número de leitos ocupados. Trata-se do **censo hospitalar real** da unidade.

- **Período:** janeiro/2017 a setembro/2026.
- **Cobertura:** existe **apenas para o CISAM**. Não há documento equivalente para HUOC e PROCAPE.
- **Limitação:** não registra altas, então permite calcular a TOH, mas não o TMP.

### 2.4 Dashboard DCHU

Planilha `dados/fontes/DATABASE Dashboard DCHU [CÓPIA SAÚDE DIGITAL].xlsx` (Tabela 23 – Indicadores Hospitalares; Tabela 1 – Leitos). Usada **somente para validação** das séries reconstruídas.

### 2.5 Fontes avaliadas e não utilizadas

| Fonte | Motivo |
|---|---|
| Base do trabalho anterior (tabulações TabWin de SIH e CNES por especialidade, 2018–2025) | É a mesma fonte SIH/CNES já baixada, em período menor. Somando as AIHs por competência, os microdados reproduziram a tabulação em **287 de 288 meses** (a diferença restante, HUOC nov/2025, é compatível com reprocessamento do arquivo pelo DATASUS). Não acrescenta informação. Guardada localmente em `arquivo/base_antecessor/` (fora do repositório). |
| Arquivos `boletim_<mês>_2026.xlsx` | Cópias reformatadas dos boletins de 2026, com perdas (dias de julho zerados, setembro só até o dia 18). Substituídos pelos boletins originais. Guardados localmente em `arquivo/boletins_2026_reformatados/` (fora do repositório). |

---

## 3. Construção dos indicadores a partir do SIH (HUOC e PROCAPE)

### 3.1 Tratamento das AIHs

1. **AIHs repetidas:** a mesma AIH pode ser reapresentada em mais de uma competência (por correção ou recusa). Mantém-se uma única ocorrência por `N_AIH`, a da competência mais recente.
2. **Permanências inválidas:** são descartadas AIHs com alta anterior à internação ou com mais de 365 dias de permanência (erros de digitação).
3. **Recorte das altas:** só entram altas de janeiro/2008 a dezembro/2025. Os arquivos de 2008 trazem algumas altas de 2007, que são removidas.

### 3.2 TOH: reconstrução do censo diário

A Portaria GM/MS nº 312/2002 define a TOH como a razão entre **pacientes-dia** e **leitos-dia** do período. O SIH não traz o censo diário pronto, mas traz as datas de internação e de alta. A partir delas o censo foi reconstruído:

- cada AIH ocupa um leito de `DT_INTER` até `DT_SAIDA` (exclusive);
- o censo de cada dia é o número de internações em curso naquele dia;
- **pacientes-dia do mês** = soma do censo diário no mês;
- **leitos-dia do mês** = leitos SUS do CNES × dias do mês;
- **TOH (%)** = 100 × pacientes-dia / leitos-dia.

Dois ajustes de borda:

- **Aquecimento (início):** o censo começa em jan/2008, mas pacientes internados antes disso não constam. Os primeiros 90 dias são descartados, e a série de TOH começa em **abril/2008**.
- **Meses incompletos:** um mês só recebe valor de TOH se todos os seus dias tiverem censo calculado.

**Por que o censo e não a soma de "Permanência" por competência** (a forma usada pelo TabWin e pelo trabalho anterior)? A competência é o mês em que a AIH foi *cobrada*, não o mês em que o paciente ocupou o leito. Uma internação longa cobrada em março soma todos os seus dias em março, mesmo que tenham ocorrido em janeiro e fevereiro. O censo distribui cada dia de internação no mês em que ele aconteceu. Na média anual os dois métodos dão praticamente o mesmo valor. Mês a mês, porém, o censo elimina o ruído causado pelo calendário de cobrança: a variação mensal típica (mediana de |Δ|) cai de 4,6 para 2,7 pontos percentuais no HUOC e de 9,0 para 2,2 no PROCAPE.

### 3.3 TMP

**TMP (dias)** = soma de `DIAS_PERM` das altas do mês / número de altas do mês. As altas são agrupadas pelo **mês da alta** (`DT_SAIDA`), com os mesmos tratamentos da seção 3.1. É a mesma definição do TabWin (Permanência / Frequência).

---

## 4. Construção da TOH do CISAM a partir dos boletins

Feita pelo script `boletins_cisam.py`.

### 4.1 Leitura

Os boletins mudaram de formato ao longo dos anos (setores novos, colunas novas, cabeçalhos em posições diferentes). O script localiza em cada aba a linha com os nomes dos setores e lê, para cada setor, as colunas de capacidade e de leitos ocupados. Foram lidos **26.248 registros** (dia × setor).

### 4.2 Limpeza

| Regra | Registros descartados | Motivo |
|---|---:|---|
| Data fora do mês/ano da aba | 275 | Datas digitadas errado e abas copiadas de outro ano (a aba "Dezembro" do arquivo de 2026 continha datas de 2025) |
| Dia não preenchido (todos os setores vazios ou zerados) | 1.966 | Abas-modelo de meses futuros (ago–dez no arquivo "2026 – ATÉ JULHO") e dias sem boletim |
| Setor sem valor no dia | 5 | Células vazias |
| Mesmo dia em dois arquivos | 0 após as regras anteriores | Prevalece o arquivo específico do mês |
| Ocupados acima de 2× a capacidade usual do setor | 5 | Erros de digitação evidentes, como 140 pacientes numa UTI neonatal de 10 leitos (provavelmente 14). Os 5 casos estão listados na aba *Qualidade* |

Restaram **23.997 registros válidos**.

### 4.3 Setores considerados

Entram na TOH os **setores de internação**: Alojamento Conjunto, Obstetrícia de Alto Risco, Enfermaria de Ginecologia, UTI Neonatal, UCI Neonatal e Canguru.

Ficam de fora:

- **Urgência e Emergência Obstétrica** e **Pré-Parto**: a Portaria 312/2002 não considera leitos de observação e de pré-parto como leitos de internação. Além disso, esses setores operam rotineiramente muito acima da capacidade: em 1% dos dias, a urgência registra 23 ou mais pacientes para 2 leitos, e o pré-parto 37 ou mais para 10 leitos. Isso distorceria a taxa.
- **PROMARIAS** (0 a 2 leitos, surgido em jul/2025) e **Centro de Parto Normal** (só em 2026): setores recentes, sem histórico.

A composição mudou ao longo do tempo. Enfermaria de Ginecologia e Canguru passam a constar em set–out/2020. Para verificar se isso distorce a série, calculamos também a TOH apenas com os quatro setores presentes desde 2017. As duas séries têm correlação de **0,98**, então a entrada dos setores novos não altera o comportamento da série.

### 4.4 Agregação mensal

**TOH (%)** = 100 × soma dos leitos ocupados no mês / soma da capacidade no mês, somando dias e setores. Isso é exatamente pacientes-dia / leitos-dia. A capacidade é a informada em cada dia, o que respeita mudanças temporárias. Em setembro/2024, por exemplo, vários setores operaram com capacidade reduzida por 15 dias.

**Conferência:** a TOH de cada setor reproduz a aba "CONSOLIDADO ANUAL" dos próprios boletins. Exemplo: Alojamento Conjunto, jan–abr/2023 = 91,5 / 98,8 / 99,4 / 97,0%, idêntico à planilha do hospital.

### 4.5 Meses incompletos e ausentes (jan/2017 a dez/2025)

- **Meses parciais (11):** meses com boletim em apenas parte dos dias (de 13 a 30 dias). A TOH é calculada com os dias disponíveis e o mês é marcado como *parcial*. Foi definido um mínimo de 10 dias para o mês ter valor, e todos os parciais ficaram acima disso.
- **Meses ausentes (2):** dezembro/2017 e dezembro/2020 não têm nenhum boletim. Como a maioria dos modelos de séries temporais exige uma série sem lacunas, o valor foi **imputado por interpolação linear** entre o mês anterior e o seguinte e marcado como *imputado*.

### 4.6 Por que o CISAM usa boletins e não o SIH

O mesmo procedimento da seção 3 foi aplicado ao CISAM e comparado com os boletins e com o dashboard:

| Ano | Dashboard | Boletim | SIH |
|---|---:|---:|---:|
| 2019 | 102,5 | 112,7 | 82,4 |
| 2020 | 94,7 | 108,4 | 85,2 |
| 2021 | 111,4 | 98,2 | 88,5 |
| 2022 | 104,0 | 91,6 | 81,5 |
| 2023 | 91,5 | 90,3 | 86,7 |
| 2024 | 83,0 | 85,0 | 79,8 |
| 2025 | 96,5 | 88,6 | 83,7 |

- O SIH fica sistematicamente abaixo do dashboard (erro médio absoluto de **15,1** p.p., contra **8,8** p.p. do boletim).
- O SIH não reproduz a queda da ocupação entre 2019 e 2024, que aparece no boletim e no dashboard.
- Mês a mês, a TOH do SIH tem correlação de apenas **0,2** com o censo real dos boletins.

A explicação provável é o perfil obstétrico e neonatal do CISAM. Parte do que ocupa leito ali (recém-nascidos em alojamento conjunto com a mãe, permanências curtas) não gera internação própria no SIH. Para HUOC e PROCAPE esse problema não aparece (seção 6).

### 4.7 TMP do CISAM

Como os boletins não registram altas, o TMP do CISAM vem do SIH, calculado como na seção 3.3. O SIH do CISAM tem uma falha de registro entre abril/2012 e março/2014: não há nenhuma AIH entre outubro/2012 e dezembro/2013, e os meses vizinhos têm volume muito abaixo do normal. A série de TMP do CISAM começa, portanto, em **abril/2014**, primeiro mês com volume normal de altas após a falha.

---

## 5. Base consolidada

O script `consolidar.py` junta as séries e gera:

- `dados/base_consolidada/base_consolidada.xlsx`: planilha com abas de leitura (LEIA-ME, séries lado a lado, formato longo, detalhamento por hospital, TOH por setor do CISAM, validação anual e registro de qualidade);
- `dados/base_consolidada/series_mensais.csv`: as mesmas séries em formato longo, para os scripts de modelagem.

| Série | Fonte | Período | Meses | Observações |
|---|---|---|---:|---|
| HUOC TOH | SIH + CNES | 04/2008 – 12/2025 | 213 | |
| HUOC TMP | SIH | 01/2008 – 12/2025 | 216 | |
| PROCAPE TOH | SIH + CNES | 04/2008 – 12/2025 | 213 | |
| PROCAPE TMP | SIH | 01/2008 – 12/2025 | 216 | |
| CISAM TOH | Boletins diários | 01/2017 – 12/2025 | 108 | 11 parciais, 2 imputados |
| CISAM TMP | SIH | 04/2014 – 12/2025 | 141 | |

Todas as séries têm mais de nove anos de dados mensais. Isso é suficiente para estimar a sazonalidade anual e ainda reservar um período final para validação temporal.

Cada registro traz uma marcação de **qualidade** (*completo*, *parcial* ou *imputado*) e a indicação de **período Covid** (mar/2020 a dez/2021), que pode ser usada como variável indicadora nos modelos.

Os boletins do CISAM de **janeiro a setembro de 2026** ficam fora da base de modelagem, na aba *CISAM_2026*. Eles foram reservados para comparar as previsões com valores observados depois do período de treino, o que atende ao objetivo de monitorar o desempenho dos modelos ao longo do tempo.

---

## 6. Validação contra o Dashboard DCHU

As séries mensais foram agregadas por ano (soma do numerador / soma do denominador) e comparadas com a Tabela 23 do dashboard (aba *Validacao_anual*).

- **TMP de HUOC e PROCAPE:** coincide com o dashboard (diferença ≤ 0,3 dia) em 10 dos 13 anos no HUOC e em 9 dos 13 no PROCAPE. Em 2013, 2015, 2021, 2024 e 2025, o TMP do PROCAPE é igual ao do dashboard na primeira casa decimal. Quando o TMP é agrupado pela competência da AIH, em vez do mês da alta, a coincidência fica exata em vários anos (PROCAPE 2013–2017: 7,8 / 8,0 / 9,1 / 9,9 / 9,2 nas duas fontes). Isso indica que o próprio dashboard calcula o TMP a partir do SIH, e reforça a validade da fonte. As divergências se concentram em anos em que o dashboard destoa da própria série: PROCAPE 2018–2020 (≈ 4,5 dias, contra ≈ 9–10 nos demais anos) e HUOC 2023 (7,2 dias).
- **TOH do PROCAPE:** coincide com o dashboard a partir de 2020 (diferença ≤ 3 p.p. em quase todos os anos). Até 2019 o dashboard informa valores acima de 100% (até 122%), enquanto o SIH fica em torno de 90%. Isso sugere que o dashboard usava, nesse período, outro denominador (leitos operacionais) ou contava leitos extras.
- **TOH do HUOC:** o dashboard fica de 6 a 10 p.p. abaixo do SIH entre 2013 e 2017, próximo dele entre 2019 e 2021, e de 12 a 18 p.p. acima de 2022 em diante. Os leitos informados pelo próprio dashboard variam bastante nesse período (365 a 465), o que indica mudança de critério de contagem.
- **CISAM:** discutido na seção 4.6. O TMP do dashboard (2,2–2,7 dias desde 2020) também difere do SIH (cerca de 4 dias), provavelmente porque o dashboard usa um sistema interno do hospital. Essa diferença deve ser registrada ao interpretar as previsões de TMP do CISAM.

Em resumo, as séries reconstruídas reproduzem o indicador oficial onde o dashboard tem critério estável. As divergências restantes coincidem com mudanças de critério do próprio dashboard e não com falhas da base.

---

## 7. Pontos de atenção para a modelagem

- **Quebra estrutural da Covid-19:** a TOH do PROCAPE cai de cerca de 90% (2008–2019) para cerca de 65–70% a partir de 2020 e não volta ao nível anterior. A ampliação de leitos de 234 para 252 contribui para isso. Os modelos devem tratar essa mudança, seja com a variável `periodo_covid`, seja com uma janela de treino posterior a 2020.
- **HUOC em 2025:** o número de altas cai de cerca de 24 mil (2024) para cerca de 14 mil (2025) e o TMP sobe de 3,2 para 5,1 dias. A queda também aparece na Tabela 8 do dashboard (internações), então é uma mudança real de perfil, não um erro de dados.
- **Metodologias diferentes entre as unidades:** a TOH do CISAM vem do censo interno, e a dos demais hospitais vem da reconstrução do censo pelo SIH. Cada série é modelada separadamente, mas os níveis não devem ser comparados entre hospitais sem essa ressalva.

---

## 8. Limitações

1. **O SIH é uma estimativa administrativa, não o censo oficial.** Ele registra apenas internações com AIH apresentada e aprovada. Internações sem AIH, AIHs rejeitadas e pacientes em observação não aparecem.
2. **Leitos do CNES:** o denominador usa os leitos cadastrados, que podem diferir dos leitos efetivamente operacionais em cada mês (bloqueios, leitos extras).
3. **Boletins do CISAM:** são registros manuais, sujeitos a erros de digitação e a dias sem preenchimento. Os casos detectados foram tratados (seção 4.2), mas erros dentro da faixa plausível não são identificáveis.
4. **Definição dos setores do CISAM:** a seleção dos setores de internação segue a Portaria 312/2002, mas não foi confirmada com a gestão do hospital. Uma definição diferente alteraria o nível da série.
5. **Imputação:** dois meses da TOH do CISAM foram preenchidos por interpolação e não representam valores observados.

---

## 9. Como reproduzir

```bash
python 01_coleta_dados/coleta_sih.py baixar        # microdados SIH e leitos CNES, 2008–2025 (demorado; só na primeira vez)
python 01_coleta_dados/coleta_sih.py complementar  # competências SIH jan–abr/2026, para completar as altas de 2025
python 01_coleta_dados/coleta_sih.py serie         # reconstrói o censo e calcula TOH/TMP mensais (dados/intermediarios/)
python 01_coleta_dados/boletins_cisam.py           # converte os boletins do CISAM em série mensal (dados/intermediarios/)
python 01_coleta_dados/consolidar.py               # gera dados/base_consolidada/ (planilha e CSV)
```

Dependências: `pandas`, `numpy`, `pyarrow`, `dbfread`, `datasus-dbc`, `openpyxl`, `odfpy`, `statsmodels`, `matplotlib`.
