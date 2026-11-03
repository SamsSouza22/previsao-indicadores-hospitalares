# Resultados — experimento 1: janela de treino de 3 anos (teste em 2024–2025)

> Este foi o primeiro teste. O experimento principal, com treino em todo o histórico e 2025 separado para validação, está em [`RESULTADOS_HISTORICO_COMPLETO.md`](RESULTADOS_HISTORICO_COMPLETO.md), que também compara os dois.

Primeiro teste dos modelos indicados pela [análise diária](../02_analise/ANALISE_SERIES_DIARIAS.md). Foram avaliados três modelos, mais duas previsões de referência. **Cada hospital e cada indicador foram testados separadamente.**

| Modelo | O que faz |
|---|---|
| **Regressão harmônica dinâmica (DHR)** | Regressão com erros ARIMA; dia da semana, sazonalidade anual por termos de Fourier, feriados, véspera, dia seguinte, 24–31/12 e Covid |
| **MSTL + ETS** e **MSTL + ARIMA** | Retira as sazonalidades semanal e anual com a MSTL e prevê o restante com ETS ou ARIMA |
| **Prophet** | Tendência por partes + sazonalidade semanal e anual + as mesmas variáveis de calendário da DHR |
| *Ingênuo / ingênuo sazonal* | *Referências: repetir o último valor / o mesmo dia da semana anterior* |

O desenho completo do teste está no [README](README.md). Em resumo:

- **Período de teste:** 2024–2025, com 122 origens (uma a cada 6 dias).
- **Treino:** os 3 anos anteriores a cada origem.
- **Horizontes:**
  - **TOH:** o valor do dia, previsto com 1, 3, 7, 14 e 28 dias de antecedência;
  - **TMP:** o TMP dos próximos 3, 7, 14 e 28 dias.
- **Comparação justa:** todos os modelos foram avaliados nas mesmas origens, com 118 a 122 previsões por horizonte.

**Como ler a MASE:** é o erro médio do modelo dividido pelo erro de uma referência simples no período de treino. Menor é melhor. Ela permite comparar horizontes e hospitais diferentes. O **erro relativo** é o erro médio em porcentagem do valor observado.

Os scripts são [`rodar_teste.py`](rodar_teste.py) e [`avaliar.py`](avaliar.py). As figuras estão em `resultados/janela_3_anos/figuras/`.

---

## 1. Taxa de ocupação (TOH do dia)

![MASE da TOH](resultados/janela_3_anos/figuras/01_mase_toh.png)

**MASE por horizonte (dias à frente)**. Em negrito, o melhor valor de cada coluna:

| Hospital | Modelo | 1 | 3 | 7 | 14 | 28 |
|---|---|---:|---:|---:|---:|---:|
| HUOC | DHR | **0,45** | **0,70** | **0,81** | **0,82** | **0,90** |
| | Prophet | 0,74 | 0,82 | 0,82 | 0,87 | 1,02 |
| | MSTL + ARIMA | 0,70 | 0,87 | 1,04 | 1,07 | 1,19 |
| | MSTL + ETS | 0,75 | 0,96 | 1,18 | 1,32 | 1,54 |
| | *Ingênuo* | *1,05* | *2,10* | *1,17* | *1,30* | *1,52* |
| PROCAPE | DHR | **0,46** | **0,74** | **0,95** | 1,14 | 1,40 |
| | Prophet | 0,89 | 0,96 | 1,01 | **1,07** | **1,22** |
| | MSTL + ARIMA | 0,57 | 0,85 | 1,00 | 1,19 | 1,48 |
| | MSTL + ETS | 0,58 | 0,85 | 0,99 | 1,21 | 1,53 |
| | *Ingênuo* | *0,60* | *1,00* | *1,02* | *1,21* | *1,56* |
| CISAM | DHR | **0,49** | **0,75** | **0,81** | **1,10** | 1,28 |
| | Prophet | 1,27 | 1,46 | 1,54 | 1,81 | 1,82 |
| | MSTL + ARIMA | 0,60 | 0,83 | 0,86 | 1,11 | 1,28 |
| | MSTL + ETS | 0,61 | 0,83 | 0,85 | 1,16 | 1,30 |
| | *Ingênuo* | *0,54* | *0,82* | *0,90* | *1,20* | ***1,21*** |

**Erro relativo do melhor modelo (%)**:

| Hospital | 1 dia | 3 dias | 7 dias | 14 dias | 28 dias |
|---|---:|---:|---:|---:|---:|
| HUOC | 3,5 | 5,5 | 6,3 | 6,4 | 7,0 |
| PROCAPE | 2,9 | 4,6 | 5,8 | 6,6 | 7,6 |
| CISAM | 3,3 | 5,2 | 5,5 | 7,5 | 8,2 (ingênuo) |

- **HUOC:** a DHR é a melhor em **todos** os horizontes, com folga. Em média, erra 46% menos que repetir o último valor. É o hospital com o ciclo semanal e os efeitos de feriado mais fortes, justamente o que a DHR modela.
- **PROCAPE:** a DHR é a melhor até 7 dias. Em 14 e 28 dias, o Prophet passa à frente.
- **CISAM:** a DHR é a melhor, mas por pouco. Em média, erra só 6% menos que o ingênuo, e em 28 dias nenhum modelo bate o ingênuo. Era o esperado pela análise: a ocupação do CISAM quase não tem ciclo semanal nem efeito de feriado, então sobra pouco para os modelos explorarem. O Prophet vai mal aqui. A explicação provável é que a tendência dele "embala" nas quedas de 2024 e projeta essa direção para a frente.

---

## 2. Tempo médio de permanência (TMP dos próximos k dias)

![MASE do TMP](resultados/janela_3_anos/figuras/02_mase_tmp.png)

**MASE por janela prevista**:

| Hospital | Modelo | 3 dias | 7 dias | 14 dias | 28 dias |
|---|---|---:|---:|---:|---:|
| HUOC | DHR | 0,65 | 1,06 | 1,18 | 1,22 |
| | Prophet | **0,64** | **0,95** | **1,17** | 1,49 |
| | MSTL + ARIMA | 0,76 | 1,07 | 1,31 | 1,27 |
| | MSTL + ETS | 0,89 | 1,15 | 1,38 | 1,27 |
| | *Ingênuo* | *1,12* | *1,15* | *1,25* | ***1,03*** |
| PROCAPE | DHR | **0,64** | **0,81** | 1,26 | 1,20 |
| | Prophet | 0,66 | 0,84 | **1,00** | **1,12** |
| | MSTL + ARIMA | 0,77 | 0,83 | 1,17 | 1,31 |
| | MSTL + ETS | 0,98 | 1,04 | 1,16 | 1,32 |
| | *Ingênuo* | *1,04* | *1,04* | *1,14* | *1,20* |
| CISAM | DHR | 0,81 | 0,88 | 0,84 | 1,03 |
| | Prophet | **0,70** | **0,71** | **0,61** | 1,40 |
| | MSTL + ARIMA | 0,87 | 0,85 | 0,73 | 1,09 |
| | MSTL + ETS | 0,91 | 1,00 | 0,96 | 1,04 |
| | *Ingênuo* | *0,95* | *1,00* | *0,89* | ***0,97*** |

**Erro relativo do melhor modelo (%)**:

| Hospital | 3 dias | 7 dias | 14 dias | 28 dias |
|---|---:|---:|---:|---:|
| HUOC | 16,4 | 12,3 | 9,8 | 6,5 (ingênuo) |
| PROCAPE | 14,6 | 9,4 | 8,6 | 7,2 |
| CISAM | 20,8 | 16,4 | 12,5 | 7,5 (ingênuo) |

- **Quanto maior a janela, menor o erro relativo**, de 15–21% em 3 dias para 6–8% em 28 dias. Isso confirma a análise: o TMP de poucos dias é ruidoso, e a janela longa estabiliza a média.
- **DHR e Prophet disputam o TMP.** Até 7 dias ficam praticamente empatados no HUOC e no PROCAPE. No CISAM, o Prophet é claramente melhor de 3 a 14 dias.
- **Em 28 dias, o ingênuo é difícil de bater.** Repetir o TMP dos últimos 28 dias vence todos os modelos no HUOC e no CISAM. No HUOC pesa o salto de 2025 (de 3,2 para cerca de 5,2 dias), que nenhum modelo antecipa (figura 4).

---

## 3. Intervalos de previsão

![Cobertura dos intervalos](resultados/janela_3_anos/figuras/03_cobertura_intervalos.png)

Um intervalo de 95% deveria conter o valor observado em cerca de 95% das vezes. Média dos horizontes:

| Indicador | Hospital | DHR | MSTL + ARIMA | MSTL + ETS | Prophet |
|---|---|---:|---:|---:|---:|
| TOH | HUOC | 91,7% | 89,1% | 92,4% | 88,5% |
| | PROCAPE | 92,7% | 91,8% | 93,8% | 84,2% |
| | CISAM | 95,8% | 95,2% | 96,9% | 80,5% |
| TMP | HUOC | 87,1% | 87,9% | 87,3% | **70,9%** |
| | PROCAPE | 91,5% | 91,3% | 92,1% | 82,2% |
| | CISAM | 91,5% | 90,4% | 94,2% | 81,5% |

- **A DHR e a MSTL têm intervalos razoavelmente calibrados.** Ficam um pouco abaixo do nominal (87–96%), o que é comum, porque os intervalos não incluem a incerteza da escolha do modelo.
- **Os intervalos do Prophet são estreitos demais**, sobretudo no TMP de 28 dias: a cobertura de 95% cai para 50–67%. O Prophet supõe erros independentes de um dia para o outro, o que não vale para uma média de janela. Ele acerta bem o valor central do TMP, mas **subestima a incerteza**. Isso pesa para a interface, que vai mostrar os intervalos.

---

## 4. Previsões do melhor modelo

![Previsões do melhor modelo](resultados/janela_3_anos/figuras/04_previsoes_melhor_modelo.png)

Previsões feitas 7 dias antes, em cada origem do teste, ao lado do valor observado. Os modelos acompanham bem o ciclo semanal da TOH e as mudanças de nível, com cerca de uma semana de atraso. No TMP de 7 dias, o modelo acompanha o nível e deixa de fora o vai-e-vem semanal, que é ruído.

---

## 5. Quadro geral (preliminar)

| Hospital | TOH | TMP |
|---|---|---|
| **HUOC** | **DHR** em todos os horizontes | DHR ≈ Prophet até 14 dias; em 28 dias, nenhum modelo bate o ingênuo |
| **PROCAPE** | **DHR** até 7 dias; **Prophet** em 14 e 28 dias | **DHR** em 3 e 7 dias; **Prophet** em 14 e 28 dias |
| **CISAM** | **DHR**, com ganho pequeno sobre o ingênuo | **Prophet** de 3 a 14 dias; em 28 dias, nenhum modelo bate o ingênuo |

- **A DHR é o modelo mais consistente:** é a melhor ou fica perto do melhor em quase tudo, e tem os intervalos mais confiáveis.
- **O Prophet se destaca no TMP e nos horizontes longos do PROCAPE**, mas os intervalos dele são estreitos demais, e ele vai mal na ocupação do CISAM.
- **A MSTL fica no meio.** A versão com ARIMA é melhor que a com ETS, mas nenhuma das duas é a melhor em nenhuma série.

Este é um **teste**. A escolha final do modelo de cada hospital depende do critério (seção 7). Diferenças pequenas, como 0,64 contra 0,65, não devem ser tratadas como vitória.

---

## 6. Correções feitas durante o teste

Duas correções técnicas foram necessárias depois da primeira rodada. Elas ficam registradas aqui por transparência.

1. **DHR: falha de convergência.** Na primeira rodada, pelo menos 7 dos 1.830 ajustes da DHR (15 alvos × 122 origens), todos em alvos de TMP, falharam. 4 terminaram em erro numérico, e 3 produziram previsões absurdas (até −7,9×10¹⁴) sem intervalo. Isso inflava a média de erro de alvos inteiros. Agora o ajuste é validado; se ele não converge ou o intervalo não é finito, é refeito com outro otimizador (Powell). Depois da correção não houve nenhuma falha.
2. **MSTL: componente anual serrilhado.** Com 3 anos de treino, a MSTL estima cada dia do ano com só 3 valores, e o componente anual sai cheio de ruído. Repetir esse componente na previsão fazia a MSTL errar o dobro do ingênuo já com 1 dia de antecedência. O componente anual passou a ser suavizado por 4 pares de termos de Fourier, e o que sobra volta para a série modelada pelo ETS/ARIMA. Num teste com 31 origens, o erro com 1 dia na TOH do CISAM caiu de 12,2 para 3,2 p.p.
   - *Ressalva:* esse diagnóstico usou origens do período de teste. A correção é a forma padrão de lidar com sazonalidade longa e pouco histórico (FPP3, 12.1), mas o ideal seria confirmá-la só com dados anteriores a 2024.

Além disso, todos os modelos passaram a ser comparados **nas mesmas origens**. Se um modelo falhasse numa origem, ela sairia da comparação de todos.

---

## 7. Próximos passos e decisões

1. **Critério de escolha do melhor modelo:**
   - um modelo por série (menor MASE médio) ou um modelo por horizonte?
   - os intervalos entram no critério? Se entrarem, o Prophet perde força no TMP.
2. **Significância:** aplicar o teste de Diebold-Mariano para saber se as diferenças entre os dois melhores modelos de cada série são estatisticamente relevantes.
3. **Teste final fora da amostra:** a TOH diária do CISAM de jan–set/2026, reservada desde a etapa 1, com o modelo escolhido treinado até dez/2025.
4. **Ajustes opcionais:** o Prophet foi usado com os parâmetros padrão. Reduzir a flexibilidade da tendência dele pode corrigir o desempenho na TOH do CISAM.

## Especificações escolhidas (com os dados de 2021–2023)

| Alvo | DHR: ARIMA (p, d, q) e pares de Fourier K | MSTL: ETS / ARIMA |
|---|---|---|
| HUOC TOH | (1, 1, 2), K = 8 | ANN / (2, 1, 2) |
| PROCAPE TOH | (1, 1, 1), K = 2 | ANN / (2, 1, 1) |
| CISAM TOH | (1, 1, 1), K = 2 | ANN / (2, 1, 1) |
| TMP (12 alvos) | Metade em (3, 1, 2) com K = 2; as demais variam de (0, 1, 0) a (3, 0, 2), com K = 2 ou 8 | ETS ANN ou AAdN; ARIMA com p e q de 0 a 3 |

Os detalhes ficam em `resultados/janela_3_anos/especificacoes/` (não versionada).
