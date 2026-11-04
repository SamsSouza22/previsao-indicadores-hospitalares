# Resultados — período de treino, pandemia, calendário ampliado, ajustes dos modelos e LightGBM

Este relatório testa, em 2025, as três hipóteses da [análise do período de treino](../02_analise/ANALISE_PERIODO_TREINO.md):

1. **A partir de quando treinar?** Os hospitais mudaram de patamar entre 2022 e 2024. Será que o histórico antigo ainda ajuda?
2. **Como tratar a pandemia?** Hoje ela entra como variável indicadora (mar/2020 a dez/2021). A alternativa é tirar o período do treino.
3. **O calendário ampliado ajuda?** São quatro variáveis novas: Carnaval, pontos facultativos, São João e primeira semana de janeiro.

Depois desses três testes, vieram dois **ajustes dos modelos** (seção 5): a DHR com `d = 1` fixo e o Prophet com a tendência mais flexível no fim do treino. Em seguida, entrou um **modelo de aprendizado de máquina**, o LightGBM, testado nos mesmos períodos de treino (seção 6).

No fim, o relatório indica a **melhor combinação de modelo, período de treino e calendário para cada série** (seção 7). O uso do modelo longe do último dado, com previsões de até um ano, está em [`RESULTADOS_HORIZONTE_LONGO.md`](RESULTADOS_HORIZONTE_LONGO.md). O [relatório completo da etapa](RELATORIO_ETAPA_3.md) reúne este e os testes anteriores, passo a passo.

Script: [`comparar_inicio_treino.py`](comparar_inicio_treino.py). Figuras em `resultados/periodo_treino/figuras/`.

---

## Desenho

| Experimento | Treino |
|---|---|
| `historico_completo` | Todo o histórico (desde 2008 no HUOC e no PROCAPE; 2017 na TOH e 2014 no TMP do CISAM) |
| `inicio_2017`, `inicio_2020`, `inicio_2022`, `inicio_2023` | Desde 1º de janeiro do ano |
| `historico_sem_pandemia` | Todo o histórico, sem mar/2020 a dez/2022. Esses dias ficam como dias sem registro, e a variável da Covid sai do modelo. A MSTL não roda, porque a decomposição não aceita uma lacuna de quase 3 anos |
| `janela_3_anos` | Os 3 anos anteriores a cada origem (primeiro teste; aqui, só as origens de 2025) |
| `historico_completo_calendario`, `inicio_2022_calendario`, `historico_sem_pandemia_calendario` | Os mesmos de cima, com o calendário ampliado. Só a DHR, o Prophet e o LightGBM mudam, porque a MSTL não usa variáveis de calendário |
| `<experimento>_d1` (os 7 períodos) | O mesmo período de treino, com a DHR de `d = 1` fixo (seção 5) |
| `<experimento>_tendencia365`, `_tendencia90` (os 7 períodos) | O mesmo período de treino, com o Prophet podendo mudar a tendência até 365 ou 90 dias antes da origem (seção 5) |

O LightGBM (seção 6) roda nos 7 períodos e nos 3 com calendário ampliado, como mais um modelo de cada experimento.

- **Mesma validação em todos:** as 61 origens de 2025, com as mesmas previsões avaliadas (o conjunto comum do histórico completo).
- **A especificação é escolhida de novo em cada experimento**, com os dados do próprio período de treino até 31/12/2024. Assim, o ano de início muda também a ordem do ARIMA. Como mostra a seção 1, esse é o principal efeito.
- Quando a série começa depois do ano de início (por exemplo, a TOH do CISAM com início em 2017), o treino é o próprio histórico completo.

**Critérios.** São usados dois critérios, sempre na média dos horizontes:

- **Erro relativo** (MAE ÷ média observada): mede a previsão pontual.
- **Escore de Winkler relativo** (intervalo de 95%, ÷ média observada): mede o intervalo. Ele soma a largura do intervalo a uma penalidade para cada valor que fica fora dele. Um intervalo estreito que erra muito é punido, e um intervalo largo demais também. Como a interface vai mostrar os intervalos, esse critério importa tanto quanto o erro.

**Teste de Diebold-Mariano.** Para saber se uma diferença é maior que o ruído, as perdas de duas configurações foram comparadas origem a origem. O teste usa variância de Newey-West com 4 defasagens, porque as origens ficam a 6 dias uma da outra e os horizontes vão até 28 dias, e inclui a correção de Harvey, Leybourne e Newbold para amostras pequenas.

**Model Confidence Set.** No fim (seção 7), a escolha é conferida com o Model Confidence Set (Hansen, Lunde e Nason, 2011). Ele aponta as configurações que não são significativamente piores que a melhor, considerando todas as comparações ao mesmo tempo.

---

## 1. A partir de quando treinar?

![Erro por ano de início](resultados/periodo_treino/figuras/01_erro_por_inicio.png)

**Erro relativo médio em 2025 (%)** para a DHR e o Prophet, os dois modelos que mais mudam com o início do treino, e para o LightGBM (seção 6). Em negrito, o menor valor da série:

| Série | Modelo | Completo | 2017 | 2020 | 2022 | 2023 | Sem pandemia | 3 anos |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| HUOC TOH | DHR | 9,35 | 6,71 | 7,10 | 6,06 | 6,28 | 6,46 | 6,05 |
| | Prophet | 7,36 | 7,36 | 7,78 | 7,03 | 7,42 | 7,04 | 7,04 |
| | LightGBM | 5,58 | 5,89 | 6,12 | 6,18 | 6,50 | **5,56** | 6,22 |
| PROCAPE TOH | DHR | 5,82 | 6,25 | 6,55 | 5,71 | 5,45 | 5,57 | 6,23 |
| | Prophet | 7,24 | 6,94 | 7,24 | 7,00 | 6,34 | 9,95 | 6,68 |
| | LightGBM | 5,48 | **5,41** | 5,63 | 5,50 | 5,78 | 5,58 | 5,66 |
| CISAM TOH | DHR | 4,92 | = | 5,00 | 4,95 | 4,96 | **4,76** | 4,83 |
| | Prophet | 5,85 | = | 6,57 | 6,23 | 7,22 | 5,44 | 6,94 |
| | LightGBM | 4,86 | = | 4,91 | 5,04 | 5,20 | 4,88 | 5,05 |
| HUOC TMP | DHR | 11,47 | 11,53 | 11,78 | 16,19 | 15,73 | 11,76 | 12,15 |
| | Prophet | 24,36 | 17,98 | 12,70 | 11,40 | **11,32** | 32,72 | 11,58 |
| | LightGBM | 12,28 | 11,92 | 11,76 | 11,49 | 11,35 | 12,10 | 11,53 |
| PROCAPE TMP | DHR | 12,07 | 11,92 | 11,93 | 11,27 | 11,98 | 11,77 | 11,38 |
| | Prophet | 11,99 | 10,55 | 10,42 | 10,77 | 11,44 | 10,59 | 10,65 |
| | LightGBM | 10,08 | 10,34 | 10,48 | 10,56 | 10,80 | **10,05** | 10,74 |
| CISAM TMP | DHR | 16,19 | 16,50 | 14,61 | 17,37 | 17,15 | 16,10 | 16,34 |
| | Prophet | 12,77 | 13,27 | 14,05 | 15,13 | 14,33 | 12,83 | 13,91 |
| | LightGBM | 11,53 | **11,29** | 11,47 | 11,72 | 11,90 | 11,78 | 11,40 |

"=": a TOH do CISAM começa em 2017, então o início em 2017 é o histórico completo. A MSTL quase não muda com o início do treino. A MSTL + ETS varia no máximo 1,4 p.p. entre os inícios. A MSTL + ARIMA varia até 3,7 p.p., no TMP do HUOC. As duas se ajustam sozinhas ao nível recente.

**Não existe um ano de início que seja o melhor para todas as séries.** O que se repete é o seguinte:

1. **Na ocupação do HUOC, começar depois da pandemia ajuda muito a DHR.** O erro cai de 9,35% com o histórico completo para 6,06% com o início em 2022 (−35%, p < 0,001). Os inícios em 2023, a janela de 3 anos e o treino sem a pandemia dão praticamente o mesmo resultado.
2. **Na ocupação do PROCAPE e do CISAM, o início muda pouco o erro.** O melhor início da DHR fica até 6% abaixo do histórico completo, sem diferença significativa (p > 0,05). No CISAM, o que melhora é o intervalo: com o início em 2023, o escore de Winkler cai 13% (p < 0,001).
3. **No TMP, o histórico longo é melhor ou igual para a DHR.** No HUOC, ela piora muito com o início em 2022 ou 2023 (de 11,5% para 16,2%, p < 0,001; seção 3).
4. **O Prophet precisa que a tendência possa mudar perto do fim do treino.** Com o histórico completo, o último ponto de mudança fica em 2022 ([relatório anterior](RESULTADOS_HISTORICO_COMPLETO.md#1-mais-dados-mudam-o-resultado)). No TMP do HUOC, o início em 2022 reduz o erro de 24,4% para 11,4% (−53%, p < 0,001). Já no TMP do CISAM, que não mudou de nível, o histórico completo é o melhor, e o início em 2022 piora o erro em 18% (p = 0,008).
5. **O LightGBM quase não depende do início.** Entre os 7 períodos, o erro dele varia no máximo 0,9 ponto percentual (TOH do HUOC, de 5,56% a 6,50%). Ele prevê o desvio em relação ao nível recente, e não o valor, então o nível antigo das séries não o puxa para trás (seção 6).

### Por que o início importa: a escolha de d

Na DHR, o ano de início muda a ordem do ARIMA escolhida, principalmente a diferenciação `d`. Com `d = 0`, o modelo volta para a média do período de treino. Com `d = 1`, ele parte do nível mais recente.

| Série (DHR) | Início | d | Erro relativo |
|---|---|---:|---:|
| HUOC TOH | completo (2008) | **0** | 9,35 |
| | 2017, 2020, 2022, 2023, sem pandemia | 1 | 6,06–7,10 |
| HUOC TMP 3 dias | completo, 2017, 2020, sem pandemia | 1 | 14,6–15,5 |
| | 2022, 2023 | **0** | 31,1 / 29,7 |
| PROCAPE TOH | completo, 2017, 2020, sem pandemia | 1 | 5,57–6,55 |
| | 2022, 2023 | **0** | 5,71 / 5,45 |

- `d = 0` funciona quando a série fica no nível do treino. É o caso do PROCAPE, que está em 70% desde 2022.
- `d = 0` falha quando o nível muda. Na ocupação do HUOC, a média de 2008–2024 (45%) ficou abaixo do nível atual (51%). No TMP do HUOC, a média de 2022–2024 (3,3 dias) ficou abaixo do nível de 2025 (5,1 dias).
- **O teste KPSS, que escolhe `d`, é sensível ao trecho analisado.** Por isso, o ano de início funciona, na prática, como um seletor de `d`. Fixar `d = 1` na DHR tornaria o modelo menos dependente do início. Essa opção é testada na seção 5.

---

## 2. A pandemia

Há três formas de tratar a pandemia, comparadas na tabela da seção 1:

- **variável indicadora** (histórico completo): o modelo ajusta um deslocamento de nível de mar/2020 a dez/2021;
- **retirar o período** (sem pandemia): o modelo não vê mar/2020 a dez/2022;
- **começar depois** (início em 2022 ou 2023).

**DHR.** Retirar a pandemia é tão bom quanto começar depois dela na ocupação, e mantém os anos anteriores para estimar a sazonalidade anual:

| DHR, erro relativo (%) | Variável indicadora | Sem pandemia | Começar em 2022 |
|---|---:|---:|---:|
| HUOC TOH | 9,35 | 6,46 | 6,06 |
| PROCAPE TOH | 5,82 | 5,57 | 5,71 |
| CISAM TOH | 4,92 | **4,76** | 4,95 |
| HUOC TMP | **11,47** | 11,76 | 16,19 |
| PROCAPE TMP | 12,07 | 11,77 | **11,27** |
| CISAM TMP | 16,19 | **16,10** | 17,37 |

Sem a pandemia, a DHR fica perto do melhor resultado em todas as séries. Ela também tem o melhor escore de Winkler na ocupação do HUOC (47,0) e do PROCAPE (33,5); na do CISAM, fica em 34,0, perto do melhor (31,7, início em 2023). Na ocupação do HUOC, o ganho vem, de novo, de `d`: com a pandemia retirada, o KPSS escolhe `d = 1`.

**Prophet.** Retirar a pandemia piora o Prophet onde o nível mudou durante a lacuna: o erro vai de 24,4% para 32,7% no TMP do HUOC e de 7,24% para 9,95% na ocupação do PROCAPE (p < 0,001 nos dois). A tendência do Prophet é uma linha contínua. Para atravessar a lacuna de 3 anos, ela precisa ligar o nível de 2019 ao de 2023, e os pontos de mudança ficam antes de 2020.

**Conclusão:** para a DHR, a pandemia pode ser retirada do treino em vez de entrar como variável indicadora. Para o Prophet, é melhor começar o treino depois dela.

---

## 3. O salto do TMP do HUOC em 2025

O TMP do HUOC passou de 3,2 dias em 2024 para 5,1 em 2025. A análise mostrou que esse salto vem das **altas no mesmo dia da internação**: elas eram 48% das saídas em 2024 e caíram para 21% em 2025. As demais internações quase não mudaram ([análise, seção 1](../02_analise/ANALISE_PERIODO_TREINO.md#o-tmp-do-huoc-muda-por-causa-das-altas-no-mesmo-dia)). O dashboard do hospital mostra o mesmo salto (3,0 → 4,9), então a série não foi alterada.

Para os modelos, esse salto é uma mudança de nível que o histórico não anuncia, e isso explica os resultados do TMP do HUOC:

- quem parte do nível mais recente acompanha o salto em poucas semanas: DHR com `d = 1`, MSTL, e Prophet com pontos de mudança recentes;
- quem volta a uma média do passado erra por meses: DHR com `d = 0` (viés de −1,5 dia no TMP de 3 dias com início em 2022) e Prophet com a tendência fixada em 2022 (viés de −1,2 dia).

Se a proporção dessas altas mudar de novo, o TMP do HUOC muda de nível outra vez. **Vale perguntar ao hospital o que mudou em 2025**, por exemplo se algum procedimento de curta permanência passou a ser registrado de outra forma. A resposta ajuda a decidir se o TMP do HUOC deve ser previsto com e sem essas altas.

---

## 4. Calendário ampliado

![Efeito do calendário ampliado](resultados/periodo_treino/figuras/02_calendario_ampliado.png)

As quatro variáveis novas marcam 23 dias de 2025:

- a primeira semana de janeiro;
- os dias do Carnaval além da segunda e da terça, que já eram feriados no modelo;
- os pontos facultativos;
- o período de São João.

Na TOH, cada variável vale 1 no dia marcado. No TMP, ela vale a fração da janela que cai nesses dias. O calendário entra só na DHR, no Prophet e no LightGBM, porque a MSTL não usa variáveis de calendário. Foi testado com o histórico completo, com o início em 2022 e sem a pandemia.

**Na média, o calendário quase não muda o resultado.** Variação do erro relativo ao acrescentar o calendário, nas mesmas previsões:

| Variação do erro (%) | DHR, completo | DHR, desde 2022 | DHR, sem pandemia | Prophet, completo | Prophet, desde 2022 | Prophet, sem pandemia |
|---|---:|---:|---:|---:|---:|---:|
| HUOC TOH | **+12,0** | −0,3 | −0,2 | −0,5 | −0,9 | −1,9 |
| PROCAPE TOH | −0,5 | −2,7 | −0,8 | −1,4 | −0,8 | −1,2 |
| CISAM TOH | +0,1 | −0,2 | +0,1 | +0,1 | +0,2 | −0,4 |
| HUOC TMP | −4,4 | −3,0 | −4,3 | −0,4 | −1,3 | −0,1 |
| PROCAPE TMP | −0,1 | −0,1 | −0,4 | +0,8 | +0,9 | +1,1 |
| CISAM TMP | −3,6 | +1,7 | −3,2 | −1,9 | −2,3 | −1,9 |

- **Só uma variação é significativa: a piora da DHR na ocupação do HUOC com o histórico completo** (+12%, p < 0,001). A causa não são as variáveis. Com elas, o AICc trocou o ARIMA(3,0,0) pelo ARIMA(1,0,2). Com `d = 0`, esse modelo volta mais rápido para a média do treino, que está abaixo do nível atual (seção 1). De novo, a especificação pesa mais que as variáveis.
- **O maior ganho é na DHR do TMP do HUOC:** cerca de −4% com o histórico completo (p = 0,06) e sem a pandemia (p = 0,23). No TMP de 14 dias, o ganho chega a −11%.
- **Na ocupação do CISAM, o efeito é nulo** (±0,4%). Com as variáveis, o AICc da DHR fica até um pouco pior. Uma explicação possível é que, numa maternidade, a internação depende pouco do calendário administrativo.
- **No LightGBM, o calendário também quase não muda o erro médio**: de −2,8% a +2,1% nos 18 casos (6 séries × 3 períodos).
- **Na DHR sem a pandemia, recomendada para a ocupação do PROCAPE (seção 7), o calendário não muda nada.** A variação fica abaixo de 1% nos três hospitais. No HUOC e no PROCAPE, a especificação escolhida é a mesma com e sem calendário.

**Nos dias especiais, o calendário ajuda na maioria dos casos.** Variação do erro na ocupação só nos dias marcados pelas variáveis novas, com todos os horizontes juntos:

| Dias especiais (%) | DHR, completo | DHR, desde 2022 | DHR, sem pandemia | Prophet, completo | Prophet, desde 2022 | Prophet, sem pandemia |
|---|---:|---:|---:|---:|---:|---:|
| HUOC | −6 | +3 | 0 | −17 | −5 | −17 |
| PROCAPE | −6 | −14 | +2 | −1 | −11 | +19 |
| CISAM | −2 | −8 | −1 | 0 | −17 | −10 |

O erro cai em 13 de 18 casos, fica igual em 2 (variação abaixo de 1%) e sobe em 3. Mas são só 16 previsões por série em 2025, então isso é um indício, não uma prova.

**Conclusão:** quando a especificação não muda, o calendário ampliado não piora o modelo e tende a ajudar justamente nos dias para os quais foi pensado. Vale mantê-lo, conferindo a especificação escolhida.

---

## 5. Ajustes dos modelos: DHR com d = 1 e Prophet com tendência flexível

As seções 1 a 3 mostraram que o período de treino importa por dois mecanismos, e não por "dados velhos" em si:

- **DHR:** o KPSS escolhe `d = 0` em alguns trechos, e o modelo volta para a média do treino;
- **Prophet:** os pontos de mudança só vão até 80% do treino, e a tendência fica travada no passado.

Os dois ajustes atacam esses mecanismos diretamente, para que o modelo dependa menos do período de treino:

| Ajuste | Experimentos | O que muda |
|---|---|---|
| **DHR com `d = 1`** | `<experimento>_d1`, nos 7 períodos | `d` fixo em 1, em vez do KPSS. O resto da especificação (K, p, q) continua escolhido pelo AICc. Onde o KPSS já escolhia `d = 1`, o resultado é o mesmo e foi copiado |
| **Prophet com tendência até 365 ou 90 dias antes da origem** | `<experimento>_tendencia365` e `_tendencia90`, nos 7 períodos | Os 25 pontos de mudança vão até N dias antes da origem, qualquer que seja o tamanho do treino. No padrão, ficam nos primeiros 80% do treino: com o histórico completo, o último fica cerca de 3,5 anos antes da origem; com 3 anos de treino, cerca de 7 meses |

**Esses ajustes foram motivados por problemas vistos em 2025.** Por isso, entram na conta do otimismo da seleção (seção 8).

![Ajustes dos modelos](resultados/periodo_treino/figuras/03_ajustes_dos_modelos.png)

### DHR com d = 1

Variação do erro e do Winkler contra a DHR original, no mesmo período de treino. Só aparecem os casos em que o KPSS tinha escolhido `d = 0`; nos outros, o resultado é idêntico:

| Série | Início | Erro | Winkler | Cobertura 95% |
|---|---|---|---|---|
| HUOC TOH | completo | **−28%** (p < 0,001) | −19% (p = 0,13) | 82% → 93% |
| HUOC TMP | 2022 | **−26%** (p < 0,001) | **−39%** (p = 0,009) | 71% → 78% |
| | 2023 | **−26%** (p < 0,001) | **−39%** (p = 0,007) | 71% → 79% |
| PROCAPE TOH | 2022 | **+13%** (p = 0,03) | +4% (p = 0,57) | 89% → 93% |
| | 2023 | **−8%** (p = 0,03) | **−26%** (p = 0,009) | 78% → 88% |
| PROCAPE TMP | 2023 | −5% (p = 0,03) | +3% (p = 0,61) | 92% → 92% |
| CISAM TMP | 2017 | −3% (p = 0,51) | +16% (p = 0,07) | 93% → 96% |
| | sem pandemia | −5% (p = 0,31) | +5% (p = 0,64) | 89% → 95% |
| | 3 anos | +3% (p = 0,61) | +5% (p = 0,35) | 94% → 94% |

- **Com `d = 1`, a DHR quase deixa de depender do período de treino.** Entre os 7 períodos, o erro da ocupação do HUOC passa a variar de 6,05% a 7,10%, e não mais de 6,05% a 9,35%. No TMP do HUOC, a faixa passa de 11,5–16,2% para 11,5–12,2%.
- **O custo aparece onde a série ficou estável e `d = 0` funcionava:** na ocupação do PROCAPE desde 2022, o erro sobe 13%. Desde 2023, porém, `d = 1` dá o menor erro da série, 5,06%, com Winkler de 38,4.

### Prophet com tendência flexível

Variação do erro contra o Prophet original, no mesmo período de treino (365 dias / 90 dias). Só os casos com mudança significativa em pelo menos uma das versões:

| Série | Início | Tendência até 365 dias | Tendência até 90 dias |
|---|---|---|---|
| HUOC TMP | completo | **−40%** (p = 0,001) | **−43%** (p < 0,001) |
| | 2017 | **−23%** (p = 0,03) | **−29%** (p = 0,009) |
| | sem pandemia | **−54%** (p < 0,001) | **−57%** (p < 0,001) |
| PROCAPE TOH | completo | **−8%** (p = 0,03) | **−9%** (p = 0,03) |
| | sem pandemia | **−35%** (p < 0,001) | **−35%** (p < 0,001) |
| | 2020 | +1% (p = 0,23) | **+11%** (p = 0,001) |
| PROCAPE TMP | completo | **−13%** (p = 0,048) | **−14%** (p = 0,046) |
| CISAM TMP | completo | **+5%** (p = 0,048) | +5% (p = 0,14) |
| | 2023 | −2% (p = 0,51) | **+2%** (p = 0,03) |

- **A tendência flexível corrige os casos em que ela ficava travada**, isto é, treino longo numa série que mudou de nível. No TMP do HUOC, com a tendência até 90 dias, o erro com o histórico completo cai de 24,4% para 13,8%, e o Winkler, de 318 para 136. Sem a pandemia, o erro cai de 32,7% para 14,1%. Com a tendência até 90 dias, entre os 7 períodos, o erro do Prophet no TMP do HUOC passa a variar de 11,5% a 14,1%, e não mais de 11,3% a 32,7%.
- **Onde o padrão já funcionava, o ajuste muda pouco ou piora um pouco:** +5% no TMP do CISAM com o histórico completo.
- **365 e 90 dias dão resultados parecidos.** A versão de 90 dias é um pouco melhor no TMP do HUOC, e nenhuma vence de forma consistente.
- **Os intervalos continuam estreitos.** No TMP, a cobertura do intervalo de 95% fica entre 60% e 76% no HUOC e entre 76% e 89% no PROCAPE.
- **O Prophet com tendência até 90 dias desde 2017 tem o menor erro do TMP do PROCAPE, 9,95%.** O Winkler dele, porém, é 15% maior que o melhor da série (78,3 contra 68,2).

### O que os ajustes mudam na escolha

**Nenhum dos dois ajustes entra na recomendação** (seção 7). As configurações recomendadas já evitavam as duas armadilhas:

- as DHR recomendadas (sem a pandemia na ocupação do PROCAPE, desde 2023 na do CISAM e com todo o histórico no TMP do HUOC) já tinham `d = 1`;
- o Prophet saiu da recomendação com a entrada do LightGBM (seção 6).

O ganho dos ajustes é outro: **com eles, a escolha do período de treino deixa de ser crítica.** Uma configuração quase sem escolhas fica perto da recomendada (seção 7): DHR com `d = 1` e todo o histórico em cinco séries, mais o Prophet com todo o histórico no TMP do CISAM.

---

## 6. Aprendizado de máquina: LightGBM

**Por que um modelo de aprendizado de máquina.** Os modelos testados até aqui são estatísticos, cada um com uma estrutura fixa: termos de Fourier e ARIMA (DHR), decomposição (MSTL) ou tendência linear por partes (Prophet). Um modelo de aprendizado de máquina aprende a estrutura com os dados, inclusive combinações que a fórmula dos outros não prevê. A pergunta é se isso compensa nestas séries.

**Por que o LightGBM.** É uma implementação de *gradient boosting* com árvores de decisão (Friedman, 2001; Ke et al., 2017). Essa família venceu a competição M5 de previsão (Makridakis, Spiliotis e Assimakopoulos, 2022), e a análise dos dados aponta para ela:

| O que a análise mostrou | Como o LightGBM trata |
|---|---|
| Séries longas: de 3 mil a 6,5 mil dias | Dados suficientes para o modelo aprender a estrutura. A análise diária (etapa 2) já citava o *gradient boosting* como opção |
| Efeitos de dia da semana, feriado, fim de ano e datas especiais que se combinam | As árvores aprendem as interações sozinhas: um feriado numa quinta pode pesar diferente de um feriado num sábado |
| Ocupação persistente, com mudanças de nível (o HUOC subiu, o PROCAPE caiu) | Árvores não extrapolam: prevendo o valor, o modelo nunca passaria do maior nível do treino. Por isso o alvo é o **desvio em relação à média dos 28 dias até a origem**, e a previsão volta à escala original somando essa média |
| Sazonalidade anual | Variáveis do dia do ano e do valor na mesma época do ano anterior |
| A interface precisa de intervalos | Regressão quantílica: um modelo por quantil (2,5%, 10%, 50%, 90% e 97,5%) |

As redes neurais (LSTM e similares) ficaram de fora. Com alguns milhares de dias por série, elas pedem muito ajuste fino, e nas competições de previsão com séries desse tipo não superaram as árvores.

**Como foi montado** ([`modelos/gbm.py`](modelos/gbm.py)):

- **Um só modelo para todos os horizontes**, com o horizonte como variável (na classificação de Ben Taieb et al., 2012, a estratégia direta usaria um modelo por horizonte). Cada linha de treino é um par (dia s, horizonte h) do histórico, com as variáveis conhecidas no dia s e o valor observado em s + h. Só entram pares com s + h até a origem, então nenhum dado depois da origem é usado.
- **Variáveis:**
  - o horizonte;
  - o último valor e as médias de 7, 91 e 365 dias, todos menos a média de 28 dias;
  - o valor do último dia com o mesmo dia da semana da data prevista;
  - a média de 7 dias em torno da mesma data do ano anterior;
  - o dia da semana e o dia do ano da data prevista;
  - o calendário: feriado, véspera, dia seguinte, fim de ano e Covid, mais as 4 variáveis do calendário ampliado quando ele é usado. No TMP, o calendário é a média da janela, como na DHR.
- **Especificação, escolhida uma vez com os dados até 31/12/2024,** como nos outros modelos:
  - hiperparâmetros fixos, sem ajuste fino: taxa de aprendizado de 0,05, 31 folhas e pelo menos 40 linhas por folha;
  - número de árvores por parada antecipada no último ano do treino: de 50 a 377, conforme a série e o período.
- **Calibração dos intervalos (CQR).** Na primeira rodada, os intervalos saíram estreitos demais: o de 95% cobriu de 77% a 89% dos dias em metade das séries.
  - É um defeito conhecido da regressão quantílica com árvores: os quantis se ajustam ao treino e subestimam a incerteza fora dele.
  - A correção padrão é a regressão quantílica conformalizada (Romano, Patterson e Candès, 2019). Em 4 cortes trimestrais do último ano de treino da especificação, os modelos dos quantis preveem os 91 dias seguintes ao corte. Quanto os valores observados ficam fora dos intervalos dá uma correção por horizonte, somada aos dois lados do intervalo.
  - **A previsão pontual não muda.**
  - A calibração foi decidida depois de ver a cobertura de 2025. Por isso, entra nas ressalvas (seção 8), e não foi ajustada de novo depois.
- **Tempo:** cerca de 20 minutos para os 10 experimentos, com 14 processos. É o modelo mais rápido depois das referências.

**Resultado em 2025, com o histórico completo**, contra a melhor configuração dos outros modelos em qualquer período de treino:

| Série | LightGBM: erro (%) | Melhor dos outros: erro (%) | LightGBM: Winkler | Cobertura 95%: sem → com CQR |
|---|---:|---|---:|---|
| HUOC TOH | **5,58** | 6,05 (DHR, 3 anos) | 36,0 | 86% → 92% |
| PROCAPE TOH | 5,48 | **5,06** (DHR com `d = 1`, desde 2023) | 36,0 | 92% → 92% |
| CISAM TOH | 4,86 | **4,76** (DHR, sem a pandemia) | 35,9 | 97% → 98% |
| HUOC TMP | 12,28 | **10,90** (DHR, completo + calendário) | 83,2 | 86% → 83% |
| PROCAPE TMP | 10,08 | **9,95** (Prophet, tendência até 90 dias, desde 2017) | 73,4 | 83% → 94% |
| CISAM TMP | **11,53** | 12,52 (Prophet, completo + calendário) | 80,0 | 90% → 97% |

- **Na previsão pontual, o LightGBM é o melhor ou fica perto do melhor em 5 das 6 séries.** E isso com o histórico completo, contra a melhor escolha dos outros entre todos os períodos. Os maiores ganhos são na ocupação do HUOC e no TMP do CISAM (−8% nos dois). A exceção é o TMP do HUOC, onde fica 13% acima da DHR.
- **Ele dispensa a escolha do período de treino.** Com o histórico completo, fica a até 2% do seu melhor período em cinco séries; no TMP do HUOC, a 8% (seção 1). Retirar a pandemia também não muda quase nada.
- **O calendário ampliado não muda o LightGBM**: de −2,8% a +2,1% no erro (seção 4).
- **Com a CQR, os intervalos ficam, na média, mais perto do nível nominal, mas não em todas as séries:**
  - melhoram muito no TMP do PROCAPE (83% → 94%) e na ocupação do HUOC (86% → 92%);
  - ficam largos demais na ocupação e no TMP do CISAM (97% a 98%);
  - pioram no TMP do HUOC (86% → 83%). A calibração foi feita em 2024, quando esse TMP estava estável em 3,2 dias e os intervalos sobravam. Em 2025, ele saltou para 5,1 dias (seção 3). A CQR supõe que o ano seguinte se comporta como o da calibração.
- **Longe do último dado, o LightGBM também se sai bem**: com origens em 2024 e previsões de até um ano, ele é o melhor ou quase o melhor em todas as ocupações ([`RESULTADOS_HORIZONTE_LONGO.md`](RESULTADOS_HORIZONTE_LONGO.md)).

---

## 7. Melhor combinação por série

**Regra de escolha** (função `recomendacao` em [`comparar_inicio_treino.py`](comparar_inicio_treino.py)):

1. Só entram as combinações avaliadas em todos os horizontes.
2. São **candidatas** as combinações que ficam até **10% acima da melhor nos dois critérios**, erro e Winkler. Diferenças menores entre configurações parecidas são, em boa parte, sorte da seleção em 2025 (seção 8). Exigir os dois critérios evita escolher um modelo de erro baixo com intervalo ruim. No TMP do HUOC, por exemplo, o Prophet desde 2023 tem um dos menores erros (11,3%), mas o intervalo de 95% cobre só 59% dos valores.
3. Se nenhuma combinação da série fica dentro da margem nos dois critérios, a candidata é a **mais equilibrada**: a de menor pior excesso entre os dois critérios. Isso aconteceu no TMP do PROCAPE antes da entrada do LightGBM. Lá, o menor erro (Prophet com tendência até 90 dias, desde 2017) e o menor Winkler (DHR desde 2023) ficavam longe demais um do outro.
4. Se uma combinação é candidata **nos três hospitais** de um indicador, ela vale para os três. Uma regra única é mais fácil de justificar e depende menos do acaso. Se não houver combinação assim, cada série fica com a sua.
5. Desempate: a menor soma dos excessos sobre a melhor nos dois critérios. Numa variante idêntica ao modelo original, fica o original.

**Resultado** (já com o LightGBM):

| Série | Modelo | Treino | Calendário ampliado | Erro (%) | Winkler (%) | Cobertura 95% |
|---|---|---|---|---:|---:|---:|
| HUOC TOH | LightGBM | sem a pandemia | não | 5,56 | 35,2 | 93% |
| PROCAPE TOH | DHR | sem a pandemia | sim | 5,52 | 34,0 | 96% |
| CISAM TOH | DHR | desde 2023 | não | 4,96 | 31,7 | 99% |
| HUOC TMP | DHR | histórico completo | sim | 10,90 | 61,7 | 95% |
| PROCAPE TMP | LightGBM | histórico completo | sim | 10,08 | 72,3 | 94% |
| CISAM TMP | LightGBM | histórico completo | não | 11,53 | 80,0 | 97% |

**O que o LightGBM mudou.** Antes dele, a regra escolhia a DHR sem a pandemia nas três ocupações e o Prophet no TMP do PROCAPE e do CISAM. Comparação, pelo teste de Diebold-Mariano, da recomendação nova com a anterior:

| Série | Antes (erro / Winkler) | Agora (erro / Winkler) | Erro | Winkler |
|---|---|---|---|---|
| HUOC TOH | DHR sem a pandemia + calendário (6,45 / 47,1) | LightGBM sem a pandemia (5,56 / 35,2) | **−14%** (p = 0,02) | −25% (p = 0,06) |
| CISAM TOH | DHR sem a pandemia + calendário (4,77 / 33,8) | DHR desde 2023 (4,96 / 31,7) | +4% (p = 0,42) | **−6%** (p = 0,005) |
| PROCAPE TMP | Prophet sem a pandemia (10,59 / 75,3) | LightGBM completo + calendário (10,08 / 72,3) | −5% (p = 0,40) | −4% (p = 0,75) |
| CISAM TMP | Prophet completo + calendário (12,52 / 97,9) | LightGBM completo (11,53 / 80,0) | −8% (p = 0,19) | −18% (p = 0,12) |

A ocupação do PROCAPE e o TMP do HUOC não mudaram.

**Ocupação: a regra única caiu.**

- Antes, a DHR sem a pandemia era candidata nos três hospitais. Agora, na ocupação do HUOC, nenhuma DHR fica dentro da margem nos dois critérios. A de menor erro (3 anos, 6,05%) tem Winkler 35% acima do melhor.
- Na ocupação do CISAM, o LightGBM também não fica, porque o intervalo dele é largo demais (Winkler 13% acima do melhor).
- Sem combinação comum, cada hospital fica com a sua:
  - **HUOC:** LightGBM sem a pandemia, praticamente o melhor nos dois critérios. Erra 14% menos que a recomendação anterior (p = 0,02).
  - **PROCAPE:** a mesma DHR sem a pandemia e com calendário. O LightGBM com todo o histórico e calendário ficou em empate técnico (5,50% / 34,3), atrás só no desempate.
  - **CISAM:** a DHR desde 2023, a configuração que o Model Confidence Set já apontava como a de melhor intervalo nessa série.

**TMP:**

- **HUOC:** a DHR com todo o histórico e calendário continua a melhor nos dois critérios. O LightGBM erra 13% mais.
- **PROCAPE:** o LightGBM com todo o histórico e calendário fica dentro da margem nos dois critérios (10,08% contra 9,95% no erro; 72,3 contra 68,2 no Winkler), com cobertura de 94%. O empate técnico anterior entre o Prophet e a DHR deixou de existir.
- **CISAM:** o LightGBM com todo o histórico tem o menor Winkler da série e um erro 2% acima do menor (o dele mesmo, desde 2017). A cobertura é de 97%.

**Quanto se ganha em relação ao histórico completo.** Comparação de cada recomendação com a melhor configuração do histórico completo sem calendário, em cada critério, pelo teste de Diebold-Mariano:

| Série | Erro | Winkler |
|---|---|---|
| HUOC TOH | −0,5% (p = 0,95) | −2% (p = 0,65) |
| PROCAPE TOH | +0,8% (p = 0,72) | −2% (p = 0,59) |
| CISAM TOH | +2% (p = 0,95) | **−12%** (p < 0,001) |
| HUOC TMP | −5% (p = 0,06) | −5% (p = 0,37) |
| PROCAPE TMP | 0% (p = 1,00) | −1% (p = 0,35) |
| CISAM TMP | é a própria | é a própria |

- Com o LightGBM entre os modelos, a melhor configuração com todo o histórico já fica a até 5% da recomendação, menos no Winkler da ocupação do CISAM. Em quatro séries, ela é o próprio LightGBM.
- A única diferença significativa é justamente esse Winkler: os modelos treinados com todo o histórico dão intervalos largos demais nessa série (98% a 99,7% de cobertura).
- **Escolhido o modelo certo, o período de treino muda pouco.**

**Contra o ingênuo, por horizonte.** Variação do erro da recomendação em relação ao melhor dos dois ingênuos (%):

| Série | 1 dia | 3 dias | 7 dias | 14 dias | 28 dias |
|---|---:|---:|---:|---:|---:|
| HUOC TOH | −50 | −46 | −41 | −41 | −50 |
| PROCAPE TOH | −20 | −28 | −22 | −18 | −23 |
| CISAM TOH | −15 | −5 | −8 | −7 | +3 |
| HUOC TMP | | −40 | −17 | −18 | −2 |
| PROCAPE TMP | | −40 | −28 | −25 | −25 |
| CISAM TMP | | −28 | −42 | −46 | −21 |

- A recomendação ganha do ingênuo em quase todos os casos. A exceção é a ocupação do CISAM em 28 dias, com +3%. No TMP do HUOC em 28 dias, ganha só 2%.
- Com o LightGBM, o TMP do CISAM em 28 dias, que empatava com o ingênuo (+1%), passou a ganhar dele (−21%).
- **Cobertura do intervalo de 95%:** de 88% a 100% por horizonte. A menor é a da ocupação do HUOC em 14 e 28 dias (88%). Na ocupação e no TMP do CISAM, fica entre 95% e 100%, ou seja, o intervalo é mais largo que o necessário.

**Configurações quase sem escolhas.** Para medir quanto a escolha fina depende de 2025, a recomendação foi comparada com duas alternativas que não escolhem período de treino nem calendário:

- **simples com DHR:** a DHR com `d = 1` e todo o histórico em cinco séries, e o Prophet com todo o histórico no TMP do CISAM (proposta antes do LightGBM);
- **LightGBM único:** o LightGBM com todo o histórico em todas as séries.

| Série | Simples com DHR: erro / Winkler | Perda contra a recomendação | LightGBM único: erro / Winkler | Perda contra a recomendação |
|---|---|---|---|---|
| HUOC TOH | 6,65 / 48,6 | **+19%** (p = 0,01) / +39% (p = 0,06) | 5,58 / 36,0 | 0% (p = 0,95) / +2% (p = 0,65) |
| PROCAPE TOH | 5,82 / 34,6 | +5% (p = 0,05) / +2% (p = 0,59) | 5,48 / 36,0 | −1% (p = 0,72) / +4% (p = 0,58) |
| CISAM TOH | 4,92 / 36,4 | 0% (p = 0,96) / **+15%** (p < 0,001) | 4,86 / 35,9 | 0% (p = 0,95) / **+14%** (p < 0,001) |
| HUOC TMP | 11,47 / 65,0 | +5% (p = 0,06) / +5% (p = 0,37) | 12,28 / 83,2 | +13% (p = 0,27) / +36% (p = 0,16) |
| PROCAPE TMP | 12,07 / 78,4 | **+18%** (p = 0,007) / +8% (p = 0,26) | 10,08 / 73,4 | 0% (p = 1,00) / +1% (p = 0,35) |
| CISAM TMP | 12,77 / 98,1 | +13% (p = 0,15) / +21% (p = 0,14) | 11,53 / 80,0 | é a recomendação |

- **O LightGBM único fica praticamente igual à recomendação em quatro séries.** Perde no TMP do HUOC (13% no erro e 36% no Winkler, sem significância) e no intervalo da ocupação do CISAM, que é largo demais.
- **A simples com DHR ficou para trás**: com o LightGBM, a recomendação melhorou, e a simples perde de 5% a 19% no erro em cinco séries.
- Um meio-termo seria o LightGBM com todo o histórico em todas as séries, menos o TMP do HUOC, onde fica a DHR com todo o histórico. São dois modelos e nenhuma escolha de período.

### Verificação pelo Model Confidence Set

**Por quê.** A margem de 10% da regra é uma escolha nossa. O Model Confidence Set (Hansen, Lunde e Nason, 2011) responde à mesma pergunta com um critério formal: quais configurações não são significativamente piores que a melhor. Ele leva em conta que todas foram comparadas no mesmo ano, coisa que o teste de Diebold-Mariano, feito par a par, não faz.

**Como.** O MCS é calculado por série e critério:

- **Configurações:** as distintas avaliadas em todos os horizontes, de 49 a 59 por série. Uma variante idêntica ao modelo original entra uma vez só.
- **Perdas:** as mesmas por origem do teste de Diebold-Mariano.
- **Estatística:** T_R, a maior diferença padronizada entre duas configurações.
- **Bootstrap:** de blocos móveis de 5 origens, com 5.000 repetições e semente fixa.
- **Eliminação:** enquanto a hipótese de perdas iguais é rejeitada, sai a configuração de maior perda padronizada.

Ficam no conjunto de 90% as configurações com p-valor de pelo menos 0,10. A função é `conjunto_confianca` em `comparar_inicio_treino.py`, e a tabela sai em `mcs.csv`.

| Série | Configurações distintas | No conjunto: erro | No conjunto: Winkler | Nos dois | p-valor (erro / Winkler): recomendação | Simples com DHR | LightGBM único |
|---|---:|---:|---:|---:|---|---|---|
| HUOC TOH | 57 | 21 | 42 | 20 | 0,92 / 1,00 | **0,08** / 0,34 | 0,88 / 0,85 |
| PROCAPE TOH | 58 | 26 | 46 | 22 | 0,37 / 0,94 | 0,22 / 0,85 | 0,37 / 0,38 |
| CISAM TOH | 49 | 35 | 6 | 3 | 0,94 / 1,00 | 0,93 / **0,00** | 0,94 / **0,003** |
| HUOC TMP | 58 | 39 | 37 | 31 | 1,00 / 1,00 | 0,59 / 0,57 | 0,55 / 0,19 |
| PROCAPE TMP | 57 | 46 | 54 | 46 | 1,00 / 0,99 | 0,20 / 0,83 | 1,00 / 0,97 |
| CISAM TMP | 59 | 15 | 28 | 15 | 0,88 / 1,00 | 0,50 / 0,67 | 0,88 / 1,00 |

- **A recomendação fica no conjunto nos 12 casos** (6 séries × 2 critérios). Antes do LightGBM, eram 11: a DHR sem a pandemia saía no Winkler da ocupação do CISAM, e a regra agora escolhe ali a DHR desde 2023.
- **O LightGBM único fica no conjunto em 11 dos 12 casos.** Sai só no Winkler da ocupação do CISAM, pelo intervalo largo demais.
- **A simples com DHR fica em 10 dos 12.** Sai no Winkler da ocupação do CISAM, pelo mesmo motivo, e no erro da ocupação do HUOC.
- **A ocupação do CISAM é a única série que o MCS separa bem no intervalo:** só 3 configurações ficam no conjunto dos dois critérios, todas com treino curto: a DHR e a MSTL + ARIMA desde 2023 e o LightGBM com 3 anos móveis. Nessa série, treinar com muitos anos alarga o intervalo.
- **Nas outras séries, os conjuntos são grandes:** de 15 a 46 configurações ficam no conjunto dos dois critérios. Em 2025, a maioria das configurações não se distingue estatisticamente.
- **O LightGBM é o modelo mais presente nos conjuntos.** No TMP do CISAM, 10 das 15 configurações que ficam são do LightGBM, e as outras 5, do Prophet. Na ocupação do HUOC e do PROCAPE, 9 de 20 e 9 de 22.
- **Sensibilidade.** Com blocos de 3, 5 e 8 origens e três sementes, as conclusões se mantêm. A recomendação fica no conjunto nas 9 combinações, com p-valor mínimo de 0,25 (erro da ocupação do PROCAPE). Ficam no limite o LightGBM único no Winkler do TMP do HUOC (p de 0,11 a 0,21) e a simples com DHR no erro da ocupação do HUOC (p de 0,04 a 0,12).

**Decisões em aberto** (para conversar com o orientador):

1. **Critério de escolha.** A regra acima é uma proposta: dois critérios, margem de 10% e regra única quando possível. Outras opções seriam escolher só pelo erro ou escolher por horizonte. Escolher por horizonte multiplica as comparações e deixa a seleção ainda mais otimista.
2. **Recomendação da regra ou LightGBM único?** A regra mistura dois modelos e três períodos de treino. O LightGBM único fica praticamente igual em quatro séries, passa no MCS em 11 de 12 casos e depende de uma única escolha, a do modelo. O meio-termo é o LightGBM em todas as séries menos o TMP do HUOC.
3. **Calibração do LightGBM.** A CQR foi incluída depois de ver 2025. Ela melhora os intervalos na média, mas piora o TMP do HUOC, cuja série mudou de nível. Calibrar com mais de um ano, ou recalibrar a cada origem, seria uma alternativa, mas seria outro ajuste feito depois de ver 2025.
4. **`d = 1` na interface.** Para a DHR, fixar `d = 1` não muda nenhuma configuração recomendada e protege o modelo de mudanças de nível futuras.
5. **Teste final.** As configurações escolhidas devem ser confirmadas em dados que não entraram na escolha, sem escolher de novo. Os dados possíveis são a TOH do CISAM em jan–set/2026 e, se o orientador concordar, o SIH de 2026 no HUOC e no PROCAPE. O teste já está preparado (`rodar_teste.py --teste-final` e `avaliar_teste_final.py`), mas só deve rodar depois de congelar a escolha.
6. **TMP do HUOC.** Vale perguntar ao hospital sobre as altas no mesmo dia (seção 3).

---

## 8. Ressalvas

- **A escolha em 2025 é otimista.** Foram comparadas até 63 combinações por série no mesmo ano, 59 delas distintas:
  - 5 modelos em 7 períodos de treino (4 estatísticos e o LightGBM);
  - a DHR, o Prophet e o LightGBM com calendário em 3 desses períodos;
  - as 3 variantes da seção 5 nos 7 períodos.

  A melhor delas tende a parecer melhor do que será no futuro. Os p-valores do teste de Diebold-Mariano não corrigem essas comparações múltiplas. Por isso, a seção 7 usa uma margem de 10% nos dois critérios, prefere uma regra única por indicador, compara a recomendação com configurações quase sem escolhas e confere a escolha com o Model Confidence Set, que leva em conta as comparações múltiplas. O MCS controla o acaso da comparação, mas não o otimismo de ter desenhado a regra e os ajustes depois de ver 2025: isso só o teste final resolve.
- **Os ajustes da seção 5 e a calibração conformal do LightGBM (seção 6) foram motivados pelos resultados de 2025** e precisam ser declarados como tal no texto do TCC. A calibração não muda a previsão pontual, só os intervalos.
- **A regra depende do conjunto de candidatas.** A margem é relativa à melhor de cada critério, então acrescentar uma configuração nova pode mudar a escolha de outra. Aconteceu duas vezes:
  - no TMP do PROCAPE, a variante do Prophet com o menor erro tirou a DHR desde 2022 da margem;
  - na ocupação, o LightGBM tirou a DHR sem a pandemia da margem no HUOC, e a regra única dos três hospitais caiu. Com isso, a ocupação do CISAM passou para a DHR desde 2023.
- **Ainda falta um teste fora da amostra.** Só a TOH do CISAM tem dados de 2026 reservados (boletins de jan a set/2026). O DATASUS já publica o SIH até meados de 2026. Com as AIHs completas até cerca de março de 2026, daria para fazer um teste final também no HUOC e no PROCAPE.
- 61 origens por série é pouco para separar diferenças pequenas (abaixo de ~5%).
