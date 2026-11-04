# Extração e tratamento dos dados

Este documento descreve como foram obtidas e tratadas as séries de Taxa de Ocupação Hospitalar (TOH) e Tempo Médio de Permanência (TMP) das três unidades do Complexo Hospitalar da Universidade de Pernambuco: HUOC, PROCAPE e CISAM. Para cada etapa, registra também o motivo da escolha feita.

O resultado são duas bases em `dados/base_consolidada/`, ambas com seis séries (TOH e TMP × 3 hospitais) que terminam em dezembro de 2025: a **mensal** e a **diária** (seção 5.2).

---

## 1. Ponto de partida: por que não usar só o dashboard

A fonte institucional disponível era o Dashboard DCHU, que publica TOH e TMP **consolidados por ano** (2013 a 2025, 13 valores por hospital). Treze pontos não bastam para ajustar e validar modelos de séries temporais. Eles não permitem observar sazonalidade nem reservar um período de teste. Além disso, o objetivo do projeto é prever valores *mensais*.

Por isso, foi preciso reconstruir as séries em frequência mensal a partir de outras fontes. Como essas fontes registram cada dia (datas de internação e de alta, boletins diários), as mesmas séries também puderam ser montadas por dia. O dashboard foi mantido como referência para validação (seção 6).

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

A Portaria SAS/MS nº 312/2002 define a TOH como a razão entre **pacientes-dia** e **leitos-dia** do período. O SIH não traz o censo diário pronto, mas traz as datas de internação e de alta. A partir delas o censo foi reconstruído:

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

### 5.1 Base mensal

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

### 5.2 Base diária

A pedido do orientador, a base também foi montada **por dia**, para permitir previsões diárias. O script `consolidar_diario.py` usa as mesmas fontes, as mesmas regras de limpeza e o mesmo início de cada série da base mensal, e gera:

- `dados/base_consolidada/base_consolidada_diaria.xlsx`: planilha com abas de leitura, no mesmo formato da mensal;
- `dados/base_consolidada/series_diarias.csv`: formato longo, uma linha por série e dia com valor.

**TOH do dia.** A TOH já é, por natureza, uma medida diária: o censo do dia dividido pelos leitos do dia.

- HUOC e PROCAPE: censo reconstruído a partir das AIHs (seção 3.2), dividido pelos leitos SUS do CNES. O CNES é mensal, então todos os dias de um mês usam o mesmo número de leitos.
- CISAM: leitos ocupados / capacidade, somando os setores de internação do boletim do dia.

**TMP do dia.** O TMP não é uma medida de um dia, como a TOH: é uma média sobre as altas de um período. Para que ele fique equivalente ao uso de dias, foi mantida a definição do TMP mensal (seção 3.3), com o dia no lugar do mês:

> TMP do dia = soma das permanências das altas do dia / número de altas do dia

Cada paciente entra uma única vez, no dia da alta, com a sua permanência inteira. Isso tem duas consequências:

- **Consistência com a base mensal.** Somando o numerador e o denominador dos dias de um mês, obtém-se exatamente o TMP mensal. A aba *Conferencia_mensal* mostra diferença zero em todos os meses e séries de TMP.
- **Ruído.** Com 18 (PROCAPE) a 54 (HUOC) altas por dia em 2023–2025, o TMP de um único dia oscila bem mais que o mensal: o desvio padrão no HUOC é de 2,2 dias, contra 1,0 na série mensal. O TMP diário também segue o ciclo da semana. No fim de semana há poucas altas, e quem recebe alta nesses dias tem um perfil de permanência diferente: no HUOC, o TMP médio é de 7,3 dias aos domingos e de 3,2 às quintas-feiras.

Duas alternativas foram descartadas:

| Alternativa | Por que não foi usada |
|---|---|
| Pacientes internados no dia / altas do dia (a fórmula da Portaria, pacientes-dia / saídas, aplicada a um único dia) | A razão entre estoque de pacientes e fluxo de saída só se aproxima da permanência média em períodos longos. Num domingo do HUOC em 2023–2025, com cerca de 185 internados e 12 altas, ela daria 15 dias, contra um TMP real de 4 a 5 |
| Tempo médio já decorrido dos pacientes internados no dia | Mede outra coisa (há quanto tempo estão internados os pacientes que ainda não saíram) e não corresponde ao TMP da Portaria nem ao da base mensal |

Para reduzir o ruído sem mudar a definição, cada dia traz também o **valor de 7 dias** (`valor_7d`): o mesmo indicador calculado sobre a semana que termina naquele dia, somando numeradores e denominadores. Ele elimina o ciclo semanal e aproxima a variabilidade do TMP da série mensal (HUOC: desvio padrão de 1,15 dia). Na TOH, corresponde à ocupação média da semana. O valor de 7 dias só existe quando os 7 dias têm registro. No TMP, um dia sem altas conta como zero altas. A escolha entre prever o valor do dia ou o de 7 dias fica para a etapa de modelagem.

**Dias sem registro.** Não são imputados. O dia é removido da série:

| Série | Dias removidos | Motivo |
|---|---:|---|
| CISAM TOH | 129 | Dia sem boletim (inclui dez/2017 e dez/2020 inteiros) |
| CISAM TOH | 7 | Boletim sem algum setor de internação, por célula vazia ou valor descartado como erro de digitação. A TOH do dia seria calculada com só parte do hospital |
| PROCAPE TMP | 18 | Dia sem nenhuma alta (o TMP não é definido) |
| Demais séries | 0 | |

Por causa dos 7 dias incompletos, a TOH mensal do CISAM recalculada a partir da base diária difere da base mensal em 5 meses (até 0,7 p.p.), porque a base mensal usa esses dias e a diária não. Nos dois meses imputados na base mensal (dez/2017 e dez/2020), a base diária não tem nenhum valor.

| Série | Fonte | Período | Dias com valor |
|---|---|---|---:|
| HUOC TOH | SIH + CNES | 01/04/2008 – 31/12/2025 | 6.484 |
| HUOC TMP | SIH | 01/01/2008 – 31/12/2025 | 6.575 |
| PROCAPE TOH | SIH + CNES | 01/04/2008 – 31/12/2025 | 6.484 |
| PROCAPE TMP | SIH | 01/01/2008 – 31/12/2025 | 6.557 |
| CISAM TOH | Boletins diários | 01/01/2017 – 31/12/2025 | 3.151 |
| CISAM TMP | SIH | 01/04/2014 – 31/12/2025 | 4.293 |

**Calendário.** Cada dia traz o dia da semana, a indicação de feriado e a de período Covid, para serem usados como variáveis nos modelos. Os feriados considerados são:

- os nacionais e os de Pernambuco, pelo pacote `holidays`;
- a segunda e a terça de Carnaval;
- os feriados municipais do Recife: São João, Nossa Senhora do Carmo e Nossa Senhora da Conceição.

Em dados diários esses efeitos são grandes. Em 2023–2025, a TOH do HUOC foi em média de 52–54% de segunda a quinta e de 43% aos sábados, e de 40% nos feriados contra 50% nos dias comuns.

A TOH diária do CISAM de janeiro a setembro de 2026 (259 dias) fica reservada na aba *CISAM_2026*, como na base mensal.

### 5.3 Dados de 2026 para o teste final dos modelos

O teste final compara a previsão dos modelos escolhidos, feita com os dados até 31/12/2025, com valores observados depois. Além dos boletins do CISAM, o SIH já publicado permite fazer isso nas outras séries:

- **Competências baixadas:** SIH de maio a agosto de 2026 (a última publicada em nov/2026) e leitos do CNES de janeiro a abril de 2026 (comando `coleta_sih.py teste_final`).
- **Período:** pela mesma regra da seção 2.1 (100% das AIHs apresentadas em até 4 meses), as altas ficam completas até **abril de 2026**. O teste usa de 1º de janeiro a 30 de abril de 2026: 120 dias de TOH do HUOC e do PROCAPE e de TMP dos três hospitais.
- **Conferência:** as altas de abril/2026 não ficam abaixo das de março em nenhum hospital (HUOC 1.127 contra 1.219, PROCAPE 638 contra 622, CISAM 551 contra 597), então o fim do período não está incompleto.
- **Separados da base de treino:** o censo é reconstruído desde 2008, como na série, mas só os dias de 2026 são gravados, em `dados/intermediarios/teste_final/` e `dados/base_consolidada/series_diarias_teste_final.csv` (`consolidar_diario.py --teste-final`). A base de modelagem (`series_diarias.csv`) não muda: os valores até 2025 são os mesmos com e sem os arquivos novos.
- **Fim do censo da base de treino:** o censo de um dia conta as internações em curso, e um paciente internado no fim de 2025 com alta meses depois só entra se a AIH dele já tiver sido apresentada. A regra dos 4 meses garante as altas, não esse caso. Com as competências até ago/2026, o censo de jul–dez/2025 do HUOC não muda em nenhum dia; o do PROCAPE muda em 36 dos 184 dias, só em novembro e dezembro, em média 1,5 paciente em dezembro e 3 em 31/12/2025 (117 contra 120). A TOH do PROCAPE nesse dia passa de 46,1% para 47,2%, ainda abaixo do mesmo dia em 2022–2024 (49,2% a 52,8%): o fim de 2025 atípico não é efeito de dados incompletos (`conferir_censo_fim.py`).
- Esses dados só são lidos pelo modo de teste final da modelagem (`03_modelagem/rodar_teste.py --teste-final`), depois que a escolha dos modelos foi registrada (`03_modelagem/configuracoes_congeladas.json`).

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
- **Base diária: ciclo da semana, feriados e fim de ano.** As séries diárias do SIH têm um ciclo semanal forte (menos altas e menor ocupação no fim de semana) e quedas em feriados. Os modelos diários precisam tratar a sazonalidade semanal e usar as colunas de calendário. A TOH do HUOC cai para cerca de 25% entre 24 e 31 de dezembro **todos os anos**. A queda pode ser real (altas antes das festas, sem cirurgias eletivas) ou em parte administrativa (fechamento de contas no fim do ano). Sem o censo real do HUOC, não dá para separar as duas causas.
- **Metodologias diferentes entre as unidades:** a TOH do CISAM vem do censo interno, e a dos demais hospitais vem da reconstrução do censo pelo SIH. Cada série é modelada separadamente, mas os níveis não devem ser comparados entre hospitais sem essa ressalva.

---

## 8. Limitações

1. **O SIH é uma estimativa administrativa, não o censo oficial.** Ele registra apenas internações com AIH apresentada e aprovada. Internações sem AIH, AIHs rejeitadas e pacientes em observação não aparecem.
2. **Leitos do CNES:** o denominador usa os leitos cadastrados, que podem diferir dos leitos efetivamente operacionais em cada mês (bloqueios, leitos extras).
3. **Boletins do CISAM:** são registros manuais, sujeitos a erros de digitação e a dias sem preenchimento. Os casos detectados foram tratados (seção 4.2), mas erros dentro da faixa plausível não são identificáveis.
4. **Definição dos setores do CISAM:** a seleção dos setores de internação segue a Portaria 312/2002, mas não foi confirmada com a gestão do hospital. Uma definição diferente alteraria o nível da série.
5. **Imputação:** dois meses da TOH do CISAM foram preenchidos por interpolação e não representam valores observados. A base diária não imputa nada: esses dias simplesmente não aparecem.
6. **Leitos na base diária:** em HUOC e PROCAPE o denominador diário é o número de leitos do CNES no mês. Bloqueios ou aberturas de leitos dentro do mês não aparecem na TOH do dia.

---

## 9. Como reproduzir

```bash
python 01_coleta_dados/coleta_sih.py baixar        # microdados SIH e leitos CNES, 2008–2025 (demorado; só na primeira vez)
python 01_coleta_dados/coleta_sih.py complementar  # competências SIH jan–abr/2026, para completar as altas de 2025
python 01_coleta_dados/coleta_sih.py serie         # reconstrói o censo e calcula TOH/TMP diários e mensais (dados/intermediarios/)
python 01_coleta_dados/boletins_cisam.py           # converte os boletins do CISAM em séries diária e mensal (dados/intermediarios/)
python 01_coleta_dados/consolidar.py               # gera a base mensal em dados/base_consolidada/ (planilha e CSV)
python 01_coleta_dados/consolidar_diario.py        # gera a base diária em dados/base_consolidada/ (planilha e CSV)

# só para o teste final dos modelos (seção 5.3)
python 01_coleta_dados/coleta_sih.py teste_final            # SIH até ago/2026 e leitos de 2026; dias de jan–abr/2026 à parte
python 01_coleta_dados/consolidar_diario.py --teste-final   # séries de 2026 em series_diarias_teste_final.csv
```

Dependências: `pandas`, `numpy`, `pyarrow`, `dbfread`, `datasus-dbc`, `openpyxl`, `odfpy`, `holidays`, `statsmodels`, `matplotlib`.
