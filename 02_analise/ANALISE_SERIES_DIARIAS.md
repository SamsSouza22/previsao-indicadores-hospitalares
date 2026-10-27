# Análise das séries temporais diárias

Esta análise complementa a [análise mensal](ANALISE_SERIES.md). Ela foi feita depois que o orientador pediu previsões **por dia**, com a base diária montada na etapa 1 (`dados/base_consolidada/series_diarias.csv`; ver a seção 5.2 da [metodologia dos dados](../01_coleta_dados/METODOLOGIA_DADOS.md)).

O roteiro é o mesmo do FPP3 (Hyndman & Athanasopoulos, *Forecasting: Principles and Practice*, 3ª ed.), com duas adaptações para o dado diário:

- **duas sazonalidades** ao mesmo tempo, a da semana e a do ano. O FPP3 trata esse caso na seção 12.1 (*complex seasonality*), com a decomposição MSTL;
- **efeitos de calendário**, como feriados e fim de ano, medidos com variáveis indicadoras numa regressão (FPP3, seção 7.4).

As mudanças de nível, a quebra da Covid e o salto do TMP do HUOC em 2025 já foram analisados na base mensal e valem igualmente aqui. Esta análise se concentra no que **só aparece no dado diário**.

Tudo é gerado pelo script [`analise_series_diarias.py`](analise_series_diarias.py). As figuras ficam em `resultados/diaria/figuras/`. As tabelas ficam em `resultados/diaria/tabelas/`, que não é versionada; os números estão reproduzidos aqui.

Os dias removidos da base (sem registro) foram preenchidos por interpolação **só** nas análises que exigem série sem lacunas: MSTL, ACF e testes de estacionariedade. São 136 dias na TOH do CISAM e 18 no TMP do PROCAPE. Nos perfis, na regressão e nas correlações, esses dias ficam de fora.

---

## 1. Visão geral: dia, semana e mês

![Séries em três escalas](resultados/diaria/figuras/01_series_2024_2025.png)

A figura mostra 2024–2025 em três escalas: o valor do dia, o da janela de 7 dias e o do mês.

| Série | Dias com valor | DP do dia | DP da janela de 7 dias | DP do mês | Variação mediana de um dia para o outro |
|---|---:|---:|---:|---:|---:|
| HUOC TOH (%) | 6.484 | 8,4 | 7,2 | 6,1 | 2,7 |
| PROCAPE TOH (%) | 6.484 | 12,7 | 12,1 | 11,5 | 2,4 |
| CISAM TOH (%) | 3.151 | 13,5 | 12,6 | 12,0 | 3,0 |
| HUOC TMP (dias) | 6.575 | 2,22 | 1,15 | 0,96 | 1,41 |
| PROCAPE TMP (dias) | 6.557 | 3,72 | 1,36 | 1,02 | 2,53 |
| CISAM TMP (dias) | 4.293 | 1,65 | 0,78 | 0,42 | 1,00 |

**As duas medidas se comportam de forma muito diferente no dia a dia.**

- **TOH:** o desvio padrão do dia é só um pouco maior que o do mês. A TOH do dia é um censo, ou seja, um estoque de pacientes, e muda pouco de um dia para o outro: a variação mediana é de 2 a 3 p.p. A maior parte do vai-e-vem diário é o **ciclo da semana**, bem visível no HUOC.
- **TMP:** o desvio padrão do dia é de 2 a 4 vezes o do mês. O TMP do dia é a média das permanências de 18 a 54 altas, e a média de poucos pacientes oscila muito. A janela de 7 dias reduz esse ruído pela metade.
- **Média dos dias não é o TMP do período.** No HUOC, a média simples dos TMP diários é 5,2 dias, mas o TMP do período é 4,7. Os fins de semana têm poucas altas e permanências mais longas, e entram com o mesmo peso que dias com 70 altas. Para agregar, é preciso somar numerador e denominador, como a base já permite.

---

## 2. Decomposição MSTL

A MSTL (FPP3, seção 12.1) é a STL repetida para mais de um período. Ela separa a série em tendência, **sazonalidade semanal** (período 7), **sazonalidade anual** (período 365) e resíduo. Os gráficos estão em `resultados/diaria/figuras/04_mstl_*.png`.

| Série | Força da tendência | Força semanal | Força anual |
|---|---:|---:|---:|
| HUOC TOH | 0,50 | **0,37** | **0,50** |
| PROCAPE TOH | **0,67** | 0,08 | 0,19 |
| CISAM TOH | 0,50 | 0,03 | 0,15 |
| HUOC TMP | 0,17 | 0,24 | 0,11 |
| PROCAPE TMP | 0,08 | 0,26 | 0,06 |
| CISAM TMP | 0,03 | 0,11 | 0,14 |

- **TOH:** como na análise mensal, o nível que muda com o tempo é o componente principal. O HUOC é a única unidade com sazonalidade semanal e anual relevantes. Na anual, quase tudo vem da queda de fim de ano, que aparece como um "dente" todo dezembro no gráfico da MSTL.
- **TMP:** nenhum componente passa de 0,3. **A maior parte da variação do TMP diário é ruído**, que nenhum modelo consegue prever. O que existe de estrutura é sobretudo o ciclo da semana.
- Nenhuma força semanal chega a 0,64, o limiar usado pelo FPP3 para indicar diferenciação sazonal.

---

## 3. Sazonalidade semanal

![Perfil semanal](resultados/diaria/figuras/02_perfil_semanal.png)

| Série | Amplitude semanal (2022–2025) | Maior valor | Menor valor |
|---|---:|---|---|
| HUOC TOH | 11,0 p.p. | qui | sáb |
| PROCAPE TOH | 5,5 p.p. | seg | sex |
| CISAM TOH | 1,8 p.p. | qua | sáb |
| HUOC TMP | 3,6 dias | dom | qui |
| PROCAPE TMP | 4,5 dias | seg | sáb |
| CISAM TMP | 1,2 dia | seg | qui |

O teste de Kruskal-Wallis confirma diferença entre os dias da semana em todas as séries (p < 0,01).

- **HUOC:** a ocupação sobe de segunda a quinta e cai na sexta e no sábado. É o padrão de um hospital geral com **internações eletivas**: o paciente é internado no começo da semana e recebe alta antes do fim de semana. O TMP é maior no domingo: as poucas altas do domingo são de pacientes que ficaram mais tempo, e as altas curtas se concentram nos dias úteis.
- **PROCAPE:** o padrão é parecido, porém menor. A menor ocupação é na sexta.
- **CISAM:** a ocupação quase não varia na semana. **Uma maternidade funciona igual todos os dias**, porque partos não têm dia marcado.
- O formato da semana é praticamente o mesmo antes e depois da Covid (linha tracejada contra linha cheia). No HUOC, ficou um pouco mais acentuado.

---

## 4. Efeitos de calendário

![Efeitos de calendário](resultados/diaria/figuras/03_efeitos_calendario.png)

Os efeitos foram medidos com uma regressão do valor do dia sobre variáveis indicadoras de feriado, véspera, dia seguinte e 24 a 31 de dezembro. A regressão também tem um efeito para cada mês da série, que absorve o nível, as quebras e a sazonalidade anual, e um efeito para cada dia da semana. Cada coeficiente é, então, a diferença em relação a um dia comum do mesmo mês e do mesmo dia da semana. Os erros padrão são HAC (Newey-West), porque os resíduos são autocorrelacionados.

| Série | Feriado | Véspera | Dia seguinte | 24 a 31/12 |
|---|---:|---:|---:|---:|
| HUOC TOH (p.p.) | **−7,8** | **−5,4** | **−4,5** | **−17,2** |
| PROCAPE TOH (p.p.) | −1,3 | −1,9 | +0,6 (n.s.) | **−10,8** |
| CISAM TOH (p.p.) | −0,8 (n.s.) | −0,7 (n.s.) | +0,1 (n.s.) | **−6,9** |
| HUOC TMP (dias) | +1,5 | +0,5 | +1,0 | +2,1 |
| PROCAPE TMP (dias) | −1,0 | −1,0 | +1,2 | −0,1 (n.s.) |
| CISAM TMP (dias) | −0,5 | +0,1 (n.s.) | +0,2 (n.s.) | +0,8 |

*n.s.: não significativo a 5%.*

- **O fim de ano é o maior efeito de calendário de toda a base.** Entre 24 e 31 de dezembro, a ocupação cai 17 p.p. no HUOC, 11 no PROCAPE e 7 no CISAM, além do que já se espera de dezembro. Isso acontece todos os anos.
- **Os feriados afetam muito o HUOC e quase nada o CISAM.** É coerente com o perfil de cada unidade: no HUOC, o feriado interrompe as internações eletivas, e o efeito se estende à véspera e ao dia seguinte. No CISAM, a demanda obstétrica não tem feriado.
- No TMP, os efeitos existem, mas são pequenos perto do ruído diário (seção 7).

---

## 5. Autocorrelação

![ACF e PACF](resultados/diaria/figuras/05_acf_pacf.png)

| Série | ACF lag 1 | ACF lag 7 | ACF lag 14 |
|---|---:|---:|---:|
| HUOC TOH | 0,89 | 0,75 | 0,62 |
| PROCAPE TOH | 0,95 | 0,86 | 0,79 |
| CISAM TOH | 0,93 | 0,82 | 0,74 |
| HUOC TMP | 0,22 | 0,29 | 0,29 |
| PROCAPE TMP | 0,12 | 0,28 | 0,27 |
| CISAM TMP | 0,10 | 0,07 | 0,07 |

- **TOH:** a persistência é muito forte (lag 1 de 0,89 a 0,95). No PROCAPE e no CISAM, a ACF decai devagar, o padrão típico de nível que muda com o tempo. No HUOC aparecem picos nos lags 7, 14, 21… (o ciclo semanal), e a PACF tem picos nos lags 1, 2 e 7–8. Isso indica um ARIMA com termos autorregressivos curtos e um termo sazonal semanal.
- **TMP:** o TMP de um dia quase não depende do dia anterior (lag 1 de 0,10 a 0,22). No HUOC e no PROCAPE, a ACF tem um "pente" nos múltiplos de 7: o TMP de uma segunda-feira se parece com o das outras segundas. **O TMP diário do CISAM é praticamente ruído branco**, com todas as autocorrelações abaixo de 0,1.
- O teste de Ljung-Box rejeita ruído branco em todas as séries (p < 0,001). Com mais de 4 mil dias, porém, ele detecta até correlações muito pequenas, como as do TMP do CISAM.

---

## 6. Estacionariedade

| Série | ADF (p) | KPSS (p) | Diferenças (d) | Diferenças sazonais semanais (D) |
|---|---:|---:|:---:|:---:|
| HUOC TOH | < 0,001 | 0,09 | **0** | 0 |
| PROCAPE TOH | 0,001 | < 0,01 | **1** | 0 |
| CISAM TOH | < 0,001 | < 0,01 | **1** | 0 |
| HUOC TMP | < 0,001 | < 0,01 | **1** | 0 |
| PROCAPE TMP | < 0,001 | < 0,01 | **1** | 0 |
| CISAM TMP | < 0,001 | < 0,01 | **1** | 0 |

Diferente da análise mensal, **os dois testes discordam** em cinco séries. O ADF rejeita a raiz unitária e o KPSS rejeita a estacionariedade. É o que se espera de séries longas que oscilam em torno de um nível que muda de tempos em tempos: com milhares de dias, o KPSS detecta até mudanças pequenas de patamar, como a queda do TMP do CISAM em 2024. Seguindo o procedimento do FPP3 (KPSS), d = 1 em todas, menos na TOH do HUOC, que é a mesma conclusão da análise mensal para a TOH.

**Consequência para os modelos:** o d é ponto de partida, e vale comparar d = 0 e d = 1 na validação. A sazonalidade semanal entra por termos sazonais, variáveis indicadoras ou Fourier, e não por diferenciação sazonal (D = 0).

---

## 7. O TMP diário oscila mais nos dias com poucas altas

O TMP do dia é a média das permanências das altas daquele dia. Com poucas altas, essa média é instável: um único paciente com 60 dias de internação muda tudo. Os resíduos da MSTL confirmam isso:

| Série | Dias com poucas altas (quartil inferior) | Dias com muitas altas (quartil superior) | DP do resíduo: poucas ÷ muitas |
|---|---:|---:|---:|
| HUOC TMP | até 22 altas | 53 ou mais | **2,8** |
| PROCAPE TMP | até 11 altas | 29 ou mais | **3,1** |
| CISAM TMP | até 16 altas | 24 ou mais | 1,0 |

No HUOC e no PROCAPE, **o erro de um dia com poucas altas, que em geral cai no fim de semana ou num feriado, é cerca de três vezes maior**. No CISAM o número de altas é mais uniforme ao longo da semana, e o efeito não aparece.

**Consequência para os modelos:** o TMP diário tem variância que muda conforme o número de altas. Isso desfavorece prever o TMP dia a dia e favorece o **TMP da janela de 7 dias**, que soma as altas da semana e estabiliza a média.

---

## 8. Diferenças entre as unidades

A correlação entre os resíduos da MSTL (2017–2025), sem tendência e sem as duas sazonalidades, repete a conclusão mensal:

- o maior valor é **0,36**, entre a TOH do HUOC e a do PROCAPE;
- todos os outros pares ficam em até |0,17|.

As unidades continuam independentes. **Cada série é modelada separadamente**, e as variáveis de calendário são as únicas entradas comuns.

---

## 9. Previsibilidade: referências simples

Erro de previsões ingênuas em 2023–2025, medido pelo **erro relativo** (MAE dividido pelo valor médio da série). O MAPE não foi usado porque há dias com TMP igual a zero.

| Série | Dia: valor de ontem | Dia: mesmo dia da semana anterior | Dia: valor dos 7 dias até ontem | Janela de 7 dias: semana anterior | *Mês: mês anterior (análise mensal, MAPE)* |
|---|---:|---:|---:|---:|---:|
| HUOC TOH | **8,4%** | 9,2% | 10,3% | 6,8% | *6,1%* |
| PROCAPE TOH | **3,4%** | 6,2% | 4,6% | 4,7% | *5,5%* |
| CISAM TOH | **4,1%** | 6,7% | 4,8% | 4,4% | *5,6%* |
| HUOC TMP | 43,1% | 37,2% | **33,4%** | 15,0% | *7,3%* |
| PROCAPE TMP | 43,7% | 39,6% | **33,3%** | 12,6% | *6,5%* |
| CISAM TMP | 36,7% | 37,8% | **30,7%** | 21,1% | *5,9%* |

- **TOH:** prever o dia seguinte repetindo o dia de hoje já erra só 3 a 8%, na mesma ordem do erro mensal. A ocupação diária é bem previsível no curto prazo, e os modelos precisam superar essa referência.
- **TMP:** mesmo a melhor referência erra cerca de **um terço** do valor no dia. Na janela de 7 dias, o erro cai para 13–21%, e no mês, para 6–7%.

O TMP diário serve para descrever o que aconteceu, mas como alvo de previsão o sinal é muito fraco. **Para o TMP, o alvo mais útil é a janela de 7 dias, ou o mês.** Para a TOH, o dia funciona bem.

---

## 10. Síntese: o que muda para a modelagem diária

### Características que orientam a escolha

| Característica | Evidência | Implicação |
|---|---|---|
| Duas sazonalidades, semana e ano | MSTL; Kruskal-Wallis p < 0,01 em todas | Modelos com sazonalidade múltipla |
| Efeitos de calendário fortes | HUOC TOH: −7,8 p.p. em feriados; −17 p.p. de 24 a 31/12 em todas as TOH | Variáveis de calendário como regressores: feriado, véspera, dia seguinte, fim de ano |
| TOH persistente, com nível que muda | ACF lag 1 de 0,89 a 0,95; d = 1, exceto HUOC | ARIMA nos erros ou nível adaptativo |
| Sazonalidade semanal sem diferenciação sazonal | Força semanal < 0,64 | Termos sazonais, variáveis indicadoras ou Fourier; D = 0 |
| TMP diário dominado por ruído e com variância desigual | Forças < 0,3; resíduo 3× maior com poucas altas; erro das referências de 31% a 44% | Prever o TMP na janela de 7 dias (ou no mês) |
| Lacunas na TOH do CISAM | 136 dias, incluindo dois dezembros inteiros | Modelos que aceitam lacunas (espaço de estados, regressão, Prophet) ou treino a partir de 2021 |
| Séries longas | 3 mil a 6,5 mil dias | Modelos com mais parâmetros, inclusive de aprendizado de máquina, ficam viáveis |
| Unidades independentes | Correlação dos resíduos ≤ 0,36 | Modelos univariados, escolhidos série a série |

### Modelos propostos para a base diária

| | Modelo | Por que se aplica |
|---|---|---|
| **Referências** | Valor de ontem, mesmo dia da semana anterior, valor dos últimos 7 dias | Patamar mínimo (seção 9) e base da MASE |
| **Modelo 1** | **Regressão harmônica dinâmica**: ARIMA nos erros + dia da semana + termos de Fourier para o ano + variáveis de calendário + indicador da Covid (FPP3, 10.5 e 12.1) | É o único modelo clássico que trata **ao mesmo tempo** as duas sazonalidades e os efeitos de calendário da seção 4. Funciona com lacunas (filtro de Kalman). É a extensão direta do modelo 3 da análise mensal |
| **Modelo 2** | **MSTL + ETS ou ARIMA** na série dessazonalizada (FPP3, 12.1) | Separa as duas sazonalidades e deixa o nível adaptativo para o ETS/ARIMA. Não usa feriados, o que serve de comparação com o modelo 1 |
| **Modelo 3** | **Prophet** (FPP3, 12.2) | Foi desenhado para séries diárias com sazonalidade semanal e anual, feriados e lacunas. Na análise mensal ele foi descartado, porque lá nada disso existia; aqui é exatamente o caso de uso dele |
| Complementar | **TBATS** (De Livera, Hyndman & Snyder, 2011; FPP 2ª ed., 11.1) ou **gradient boosting** com defasagens e calendário | O TBATS trata sazonalidades múltiplas automaticamente. Com milhares de dias, o gradient boosting deixa de ter o problema de poucos dados apontado na análise mensal |

### Desenho da validação (proposta)

- **Origem móvel** em 2024–2025, como na mensal. Como reajustar os modelos a cada um dos 730 dias seria caro, a proposta é **reajustar a cada 7 dias** e prever os dias seguintes a partir de cada origem.
- **Métricas:** MAE, RMSE e MASE. A escala da MASE passa a ser o ingênuo sazonal semanal. Também cobertura dos intervalos de 80% e 95% e Winkler score.
- **Agregação para o mês:** a soma das previsões diárias de um mês dá uma previsão mensal. Ela pode ser comparada com os modelos mensais, o que mantém o objetivo mensal do pré-projeto.
- **Teste final:** a TOH diária do CISAM de jan–set/2026 (259 dias), reservada na etapa 1.

### Decisões em aberto

1. **Alvo do TMP:** dia, janela de 7 dias ou mês. Pela seção 9, o dia é pouco previsível.
2. **Horizonte:** quantos dias à frente (7, 14, 28?).
3. **Previsão mensal:** continua junto com a diária, ou passa a vir da soma das previsões diárias?

---

## Limitações desta análise

- A interpolação dos dias sem registro, usada só na MSTL, na ACF e nos testes, suaviza as lacunas. Na TOH do CISAM, dois dezembros inteiros (2017 e 2020) foram preenchidos assim, o que atenua a sazonalidade anual estimada nessa série. Pela mesma razão, o efeito de fim de ano do CISAM tem menos dias (35) e é o menos preciso.
- A sazonalidade anual da MSTL usa período de 365 dias e ignora os anos bissextos, o que é uma aproximação comum.
- A queda de fim de ano da TOH do HUOC e do PROCAPE pode ser em parte administrativa, porque vem de dados de cobrança (seção 7 da metodologia). Sem o censo real desses hospitais, não dá para separar o efeito real do administrativo.
- Os efeitos de calendário são médias de 2008 a 2025. Se eles mudaram ao longo do tempo, os modelos que os estimam com janela recente vão captar melhor a situação atual.
