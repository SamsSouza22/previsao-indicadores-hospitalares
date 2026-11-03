# Resultados — horizonte longo: o modelo usado longe do último dado

A validação principal mede previsões de 1 a 28 dias, sempre a partir de dados até a véspera. Na prática, porém, o modelo pode ser usado longe do último dado:

- **o SIH chega com cerca de 6 a 7 meses de atraso.** A publicação leva uns 3 meses, e as AIHs entram em até 4 meses. A TOH do HUOC e do PROCAPE e todo o TMP vêm do SIH;
- **um modelo treinado até dezembro e consultado ao longo do ano seguinte** prevê, em setembro, um dia que está a 9 meses do último dado.

Nos dois casos, a distância entre o último dado e a data prevista chega a centenas de dias, e o erro da validação principal não vale para esse uso. Este teste mede quanto cada modelo erra a essas distâncias.

Script: [`comparar_horizonte_longo.py`](comparar_horizonte_longo.py). Figura em `resultados/horizonte_longo/figuras/`.

---

## Desenho

| Experimento | Treino |
|---|---|
| `horizonte_longo` | Todo o histórico até cada origem |
| `horizonte_longo_sem_pandemia` | O mesmo, sem mar/2020 a dez/2022 (a MSTL não roda) |
| `horizonte_longo_d1` | A DHR com `d = 1` fixo. O KPSS já tinha escolhido `d = 1` em todas as séries, então o resultado é idêntico ao da DHR |

- **Origens em 2024:** 62 origens, a cada 6 dias, de 31/12/2023 a 26/12/2024. Assim, uma previsão de 365 dias feita no fim de 2024 cai no fim de 2025, o último dia com dado observado.
- **Distâncias avaliadas:** na TOH, 1, 3, 7, 14 e 28 dias, como na validação principal, e mais 60, 91, 182, 273 e 365 dias. No TMP de k dias, a distância é até o fim da janela: k dias e as distâncias longas maiores que k.
- **Especificação escolhida com os dados até 31/12/2023**, uma única vez, como na validação principal. Em cada origem, o modelo é reajustado com os dados até ela e prevê todas as distâncias de uma vez, sem dados novos.
- **Todos os modelos**, incluindo o LightGBM com intervalo calibrado ([seção 6 do relatório de resultados](RESULTADOS_PERIODO_TREINO.md#6-aprendizado-de-máquina-lightgbm)). A MSTL + ETS fica fora da figura, porque é sempre pior que a MSTL + ARIMA.
- **Referências:**
  - o ingênuo (último valor observado);
  - o **ingênuo anual**: o valor do mesmo dia da semana 52 semanas antes da data prevista, ou 104 semanas se aquela data ainda não tinha sido observada na origem. É a referência natural a essas distâncias, porque repete a sazonalidade do ano anterior.
- **Nenhum dado de 2026 é usado.** Os valores observados vão até 31/12/2025.
- **Sem teste de significância.** As previsões de 365 dias de origens a 6 dias uma da outra cobrem quase o mesmo período, então são muito correlacionadas. Os resultados são descritivos.

---

## Erro por distância

![Erro por distância](resultados/horizonte_longo/figuras/01_erro_por_distancia.png)

**Erro relativo médio (%)** por faixa de distância. "1–28" é a média das distâncias da validação principal; "60–91", a média de 60 e 91 dias; "182–365", a média de 182, 273 e 365 dias. Em negrito, o menor valor da faixa:

**Ocupação (TOH)**

| Modelo | HUOC 1–28 | 60–91 | 182–365 | PROCAPE 1–28 | 60–91 | 182–365 | CISAM 1–28 | 60–91 | 182–365 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DHR | 5,6 | 6,6 | 7,7 | 5,2 | 7,6 | 7,2 | **7,1** | 14,3 | 11,1 |
| DHR sem a pandemia | 7,2 | 12,1 | 12,3 | **5,0** | **6,3** | **6,5** | 7,2 | 13,8 | 10,8 |
| MSTL + ARIMA | 6,8 | 7,9 | 8,7 | 5,6 | 7,0 | 7,4 | 7,6 | 12,0 | 9,0 |
| Prophet | 6,6 | 7,1 | 8,2 | 6,4 | **6,3** | 7,6 | 13,3 | 13,3 | 12,2 |
| LightGBM | **4,8** | **6,4** | **6,6** | 5,1 | 6,7 | **6,5** | 8,2 | **11,0** | 7,4 |
| LightGBM sem a pandemia | 5,3 | 7,4 | 7,4 | 5,4 | 7,1 | **6,5** | 8,1 | 11,2 | **6,8** |
| Ingênuo | 11,1 | 16,4 | 13,3 | 6,3 | 10,5 | 9,2 | 7,5 | 13,0 | 11,4 |
| Ingênuo anual | 11,2 | 10,2 | 10,7 | 7,0 | 6,8 | 7,2 | 15,2 | 13,8 | 10,3 |

**TMP de 7 dias**

| Modelo | HUOC 1–28 | 60–91 | 182–365 | PROCAPE 1–28 | 60–91 | 182–365 | CISAM 1–28 | 60–91 | 182–365 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DHR | 11,4 | 16,0 | 31,4 | 10,5 | 12,7 | 13,6 | 23,2 | 18,4 | 18,9 |
| MSTL + ARIMA | 10,9 | 16,4 | 31,9 | 10,9 | 12,7 | 13,5 | 23,7 | 18,3 | 19,0 |
| Prophet | 9,6 | 15,4 | 32,7 | **8,9** | 9,5 | 13,3 | 17,5 | 18,5 | 17,6 |
| Prophet sem a pandemia | 9,4 | 16,0 | 37,2 | **8,9** | **9,2** | **10,5** | 17,3 | 18,4 | 18,5 |
| LightGBM | **8,9** | 15,6 | 33,3 | 9,5 | 9,5 | 12,0 | **14,1** | **13,4** | **14,5** |
| Ingênuo | 13,1 | **15,3** | 31,5 | 10,8 | 12,8 | 13,8 | 23,8 | 17,6 | 18,6 |
| Ingênuo anual | 14,9 | 19,4 | **31,3** | 14,1 | 13,7 | 15,3 | 19,5 | 20,9 | 20,0 |

**TMP de 28 dias**

| Modelo | HUOC 28 | 60–91 | 182–365 | PROCAPE 28 | 60–91 | 182–365 | CISAM 28 | 60–91 | 182–365 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DHR | 7,2 | 13,0 | 29,5 | 6,9 | 7,1 | 8,5 | **7,3** | 11,0 | **9,9** |
| DHR sem a pandemia | **6,9** | **11,2** | 29,2 | 7,0 | 7,2 | 8,4 | 7,9 | 11,3 | 10,4 |
| MSTL + ARIMA | **6,9** | 12,7 | 29,8 | 6,7 | 6,9 | 8,4 | 7,9 | 11,4 | 10,4 |
| Prophet | 9,4 | 13,4 | 29,2 | **4,9** | 6,2 | 11,1 | 9,4 | 10,5 | 10,4 |
| Prophet sem a pandemia | 7,0 | 12,1 | 35,4 | 5,2 | **5,7** | **6,3** | 8,8 | **9,5** | 12,5 |
| LightGBM | 7,1 | 11,9 | 31,5 | 5,6 | 6,0 | 8,9 | 7,7 | 10,1 | 10,9 |
| Ingênuo | **6,9** | 11,7 | 30,0 | 6,6 | 7,2 | 9,0 | 8,3 | 10,7 | 10,5 |
| Ingênuo anual | 11,1 | 14,6 | **29,1** | 7,7 | 7,7 | 9,2 | 13,9 | 15,7 | 14,3 |

No TMP, a DHR sem a pandemia e o LightGBM sem a pandemia ficam muito perto das versões com todo o histórico e foram omitidos das tabelas de 7 dias. A tabela completa está em `resultados/horizonte_longo/tabelas/erro_por_distancia.csv`.

### O que se conclui

1. **Na ocupação, o LightGBM é o modelo mais robusto longe do último dado.**
   - No HUOC, é o melhor em todas as faixas: 6,4% a 2–3 meses e 6,6% a 6–12 meses, contra 10,2% e 10,7% do ingênuo anual.
   - No CISAM, é o melhor a partir de 2 meses: de 11,0% a 2–3 meses para 6,8–7,4% a 6–12 meses, contra 13,8% e 10,3% do ingênuo anual. A DHR, a melhor até 28 dias, erra 14,3% e 11,1% nessas faixas.
   - No PROCAPE, empata com a DHR sem a pandemia e com o Prophet (de 6,3% a 7,6%). O ingênuo anual fica perto (6,8% a 7,2%), porque a ocupação do PROCAPE se repete bem de um ano para o outro.
2. **A DHR depende de novo de `d`.** Com a especificação escolhida até 2023, a DHR sem a pandemia da ocupação do HUOC ficou com `d = 0` e volta para a média do treino. A 2–12 meses, erra 12%, mais que o ingênuo anual. Com todo o histórico, o KPSS escolheu `d = 1`, e ela erra 6,6–7,7%. É o mesmo mecanismo da [seção 1 do relatório de resultados](RESULTADOS_PERIODO_TREINO.md#por-que-o-início-importa-a-escolha-de-d).
3. **No TMP de 7 dias, o LightGBM é o melhor no CISAM em todas as faixas** (13,4% a 14,5%, contra 17,6% a 18,6% do ingênuo). No PROCAPE, o Prophet sem a pandemia é o melhor longe do último dado (10,5% a 6–12 meses), e o LightGBM vem em segundo (12,0%).
4. **No TMP de 28 dias, a partir de 6 meses, os modelos ficam perto do ingênuo** no CISAM e no PROCAPE. A exceção é o Prophet sem a pandemia no PROCAPE (6,3% a 6–12 meses, contra 9,0% do ingênuo).
5. **Nenhum modelo prevê o salto do TMP do HUOC em 2025.** A partir de 6 meses, todos erram de 29% a 37%, como os ingênuos. O TMP do HUOC passou de 3,2 dias em 2024 para 5,1 em 2025, por causa da queda das altas no mesmo dia ([seção 3 do relatório de resultados](RESULTADOS_PERIODO_TREINO.md#3-o-salto-do-tmp-do-huoc-em-2025)). Com dados até 2024, essa mudança não tinha como ser prevista.

---

## Intervalos longe do último dado

**Cobertura do intervalo de 95% (%)**, nas mesmas faixas:

| Modelo | HUOC TOH 60–91 | 182–365 | PROCAPE TOH 60–91 | 182–365 | CISAM TOH 60–91 | 182–365 | CISAM TMP 28 d 60–91 | 182–365 | PROCAPE TMP 28 d 60–91 | 182–365 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DHR | 97 | 98 | 98 | 100 | 97 | 100 | 95 | 92 | 98 | 100 |
| MSTL + ARIMA | 96 | 95 | 98 | 100 | 98 | 100 | 90 | 90 | 100 | 100 |
| Prophet | 94 | 92 | 98 | 98 | 75 | 83 | 77 | 88 | 78 | 64 |
| LightGBM | 98 | 100 | 91 | 96 | 81 | 96 | 61 | 75 | 98 | 97 |

**Escore de Winkler relativo**, no TMP de 7 dias:

| Modelo | HUOC 60–91 | 182–365 | PROCAPE 60–91 | 182–365 | CISAM 60–91 | 182–365 |
|---|---:|---:|---:|---:|---:|---:|
| DHR | 342 | 488 | 171 | 342 | 345 | 652 |
| MSTL + ARIMA | 191 | 360 | 171 | 340 | 346 | 653 |
| Prophet | 159 | 570 | 65 | 101 | 96 | 83 |
| LightGBM | 168 | 415 | 55 | 70 | 97 | 106 |

- **Na ocupação, os intervalos da DHR e da MSTL ficam largos demais longe do último dado** (95% a 100% de cobertura). O do LightGBM fica entre 81% e 100%: largo no HUOC e um pouco curto no CISAM a 2–3 meses.
- **No TMP, os intervalos da DHR e da MSTL crescem sem limite.** Eles acumulam a incerteza do ARIMA a cada dia, e no TMP de 7 dias o escore de Winkler chega a 650, isto é, o intervalo fica mais de 6 vezes maior que o próprio TMP. Cobrem 100% dos valores, mas não informam nada. Os do LightGBM e do Prophet crescem pouco com a distância, fora o TMP do HUOC, onde pesam os erros do salto de 2025.
- **O intervalo do LightGBM fica curto no TMP de 28 dias do CISAM** (61% a 75%). No do PROCAPE, cobre 97% a 98%.

---

## Implicações para a interface

- **O erro cresce com a distância.** Na ocupação, o melhor modelo erra cerca de 5% a até 28 dias e de 6% a 11% a 2–12 meses, conforme o hospital. A interface deve mostrar a data do último dado e a distância de cada previsão.
- **Para consultar o ano seguinte com um modelo treinado até dezembro, o LightGBM é a escolha mais segura na ocupação e no TMP de 7 dias do CISAM e do PROCAPE.** Nessas séries, ele erra menos que a DHR longe do último dado, ganha do ingênuo anual e mantém intervalos de tamanho razoável.
- **O teste final reproduz exatamente esse uso**: uma única origem em 31/12/2025 e previsões até 30/09/2026, na TOH do CISAM, já preparado em `rodar_teste.py --teste-final` e `avaliar_teste_final.py`.

## Ressalvas

- **Um ano só.** As origens estão todas em 2024, e as previsões longas caem em 2025. Um ano com mudanças grandes, como o TMP do HUOC em 2025, pesa muito no resultado.
- **Previsões muito correlacionadas.** Previsões de 182 a 365 dias de origens vizinhas cobrem quase os mesmos dias. Com 62 origens, a amostra efetiva é bem menor que o número de previsões. Por isso, não há teste de significância.
- **A calibração do intervalo do LightGBM foi feita para as distâncias da validação principal** e estendida às longas sem ajuste próprio. A 365 dias, sem dados para calibrar, vale a correção de 273 dias.
