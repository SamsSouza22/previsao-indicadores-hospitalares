# Resultados — experimento 2: treino com todo o histórico, validação em 2025

Este é o experimento principal da etapa 3. Os modelos e os alvos são os mesmos do [primeiro teste](RESULTADOS_JANELA_3_ANOS.md). Muda a quantidade de dados de treino:

- **Treino:** todo o histórico disponível de cada série até a origem da previsão.
- **Validação:** o ano de 2025, separado.

A pergunta é se, com mais dados, os modelos mudam de forma considerável. **Cada hospital e cada indicador continuam sendo testados separadamente.**

| | Este experimento | Primeiro teste |
|---|---|---|
| **Treino** | Todo o histórico até cada origem: desde jan/2008 no HUOC e no PROCAPE, jan/2017 na TOH do CISAM e abr/2014 no TMP do CISAM | Só os 3 anos anteriores a cada origem |
| **Escolha da especificação** (ordem do ARIMA, termos de Fourier, tipo de ETS) | Com os dados até 31/12/2024 | Com 2021–2023 |
| **Validação** | **2025**: 61 origens, de 31/12/2024 a 26/12/2025, com 57 a 61 previsões por horizonte | 2024–2025: 122 origens |

Nenhum dado de 2025 entra na escolha da especificação. Em cada origem, o modelo é reajustado só com os dados até aquele dia e prevê os 28 dias seguintes. O desenho completo está no [README](README.md).

As figuras estão em `resultados/historico_completo/figuras/` e `resultados/comparacao/figuras/`.

---

## 1. Mais dados mudam o resultado?

Para isolar o efeito do treino, os dois experimentos foram comparados **nas mesmas 61 origens de 2025**, com os mesmos modelos e horizontes. A única diferença é a quantidade de dados de treino. A métrica é o erro médio (MAE). A MASE não serve aqui, porque a escala dela muda de um experimento para o outro.

![Efeito do histórico completo](resultados/comparacao/figuras/01_efeito_historico_completo.png)

**Variação média do erro ao treinar com todo o histórico (%).** Média dos horizontes; negativo quer dizer que mais dados ajudaram:

| Indicador | Hospital | DHR | MSTL + ETS | MSTL + ARIMA | Prophet |
|---|---|---:|---:|---:|---:|
| TOH | HUOC | **+51** | −4 | +3 | +5 |
| | PROCAPE | −7 | +2 | −3 | +9 |
| | CISAM | +2 | +1 | −2 | −15 |
| TMP | HUOC | −7 | −8 | −12 | **+123** |
| | PROCAPE | +7 | −2 | +5 | +14 |
| | CISAM | +3 | −3 | +1 | −10 |

**Resposta: em geral, não.** Em 57 das 108 combinações de modelo, alvo e horizonte, o histórico completo erra menos. É praticamente metade, e a maioria das diferenças fica dentro de ±10%. Mais anos de treino ajudam um pouco a MSTL no TMP e o Prophet no CISAM. Nos outros casos, quase não mudam o resultado.

**Há duas exceções grandes, e as duas pioram pelo mesmo motivo:** o histórico longo "puxa" o modelo para o nível antigo da série, e os dois indicadores do HUOC mudaram de patamar nos últimos anos.

1. **DHR na TOH do HUOC: erro 26% a 65% maior.**
   - A ocupação do HUOC ficou em 45%, em média, de 2008 a 2022 e subiu para 51% em 2024–2025.
   - Com 17 anos de dados, o teste KPSS considerou a série estacionária e escolheu um ARIMA sem diferenciação, d = 0. Esse modelo volta para a média de longo prazo, cerca de 45%.
   - Por isso, as previsões de 7 a 28 dias ficaram, em média, **4 a 5 p.p. abaixo** do observado.
   - Com 3 anos de treino, a escolha foi d = 1, e o modelo acompanha o nível atual, sem esse viés.
2. **Prophet no TMP do HUOC: erro 58% a 202% maior.**
   - O TMP de 28 dias do HUOC saltou de 3,2 dias, em média, em 2024 para 5,0 dias em 2025.
   - Por padrão, o Prophet só coloca pontos de mudança da tendência nos primeiros 80% do histórico. Com o treino desde 2008, o último ponto possível cai em **janeiro de 2022**, e a tendência não consegue acompanhar o salto.
   - Exemplo: na origem de 28/06/2025, o Prophet previu um TMP de 28 dias de 3,8 dias, e o observado foi 5,25. Em média, as previsões de 14 e 28 dias ficaram **1,2 a 1,3 dia abaixo** do real.
   - Com 3 anos de treino, o último ponto possível fica a cerca de 7 meses da origem, e o viés some.

O efeito inverso, de mais dados ajudarem, aparece onde a série é mais estável e o histórico longo ajuda a estimar a sazonalidade anual. São os casos do Prophet na TOH do CISAM (−16% a −28% em 1, 7 e 14 dias) e da MSTL no TMP de 28 dias do HUOC (−21% a −22%).

**Conclusão: o tamanho da janela de treino funciona como mais um parâmetro do modelo.** Usar todos os dados não é automaticamente melhor. Em séries com mudança de patamar recente, uma janela mais curta se adapta mais rápido.

---

## 2. Taxa de ocupação (TOH do dia) com o histórico completo

![MASE da TOH](resultados/historico_completo/figuras/01_mase_toh.png)

**MASE por horizonte (dias à frente).** A escala é o ingênuo sazonal em 2022–2024. Em negrito, o melhor de cada coluna:

| Hospital | Modelo | 1 | 3 | 7 | 14 | 28 |
|---|---|---:|---:|---:|---:|---:|
| HUOC | DHR | **0,56** | **0,89** | 1,34 | 1,59 | 1,56 |
| | Prophet | 0,88 | 1,00 | **0,85** | **0,93** | **1,01** |
| | MSTL + ARIMA | 0,68 | 1,01 | 1,11 | 1,21 | 1,31 |
| | MSTL + ETS | 0,67 | 1,10 | 1,21 | 1,45 | 1,71 |
| | *Ingênuo* | *1,00* | *2,07* | *1,23* | *1,40* | *1,67* |
| PROCAPE | DHR | **0,49** | **0,73** | **0,92** | **1,14** | 1,38 |
| | Prophet | 1,10 | 1,14 | 1,12 | 1,20 | **1,22** |
| | MSTL + ARIMA | 0,69 | 0,94 | 1,03 | 1,20 | 1,45 |
| | MSTL + ETS | 0,71 | 0,97 | 1,08 | 1,32 | 1,68 |
| | *Ingênuo* | *0,61* | *1,04* | *1,12* | *1,32* | *1,62* |
| CISAM | DHR | **0,46** | **0,65** | 0,68 | 0,82 | 0,82 |
| | Prophet | 0,74 | 0,96 | 0,78 | **0,78** | 0,82 |
| | MSTL + ARIMA | 0,63 | 0,75 | **0,66** | 0,82 | **0,74** |
| | MSTL + ETS | 0,64 | 0,77 | 0,69 | 0,86 | 0,83 |
| | *Ingênuo* | *0,50* | *0,66* | *0,76* | *0,92* | *0,83* |

**Erro relativo do melhor modelo (%)**:

| Hospital | 1 dia | 3 dias | 7 dias | 14 dias | 28 dias |
|---|---:|---:|---:|---:|---:|
| HUOC | 4,4 (DHR) | 7,1 (DHR) | 6,6 (Prophet) | 7,2 (Prophet) | 8,0 (Prophet) |
| PROCAPE | 3,0 (DHR) | 4,6 (DHR) | 5,7 (DHR) | 7,1 (DHR) | 7,6 (Prophet) |
| CISAM | 3,3 (DHR) | 4,7 (DHR) | 4,7 (MSTL + ARIMA) | 5,6 (Prophet) | 5,3 (MSTL + ARIMA) |

- **HUOC:** a DHR continua a melhor em 1 e 3 dias. De 7 dias em diante, por causa do viés descrito na seção 1, ela perde até para o ingênuo, e o Prophet assume.
- **PROCAPE:** o resultado é parecido com o do primeiro teste. A DHR é a melhor até 14 dias (no primeiro teste, até 7), e o Prophet passa à frente em 28 dias.
- **CISAM:** a DHR vence em 1 e 3 dias. Nos horizontes longos, os quatro modelos ficam muito próximos (MASE de 0,66 a 0,86), e o ganho do melhor deles sobre o ingênuo é pequeno (11% a 16%). Isso confirma o que a análise já indicava: a ocupação do CISAM tem pouco padrão para os modelos explorarem.

---

## 3. Tempo médio de permanência (TMP dos próximos k dias)

![MASE do TMP](resultados/historico_completo/figuras/02_mase_tmp.png)

**MASE por janela prevista**:

| Hospital | Modelo | 3 dias | 7 dias | 14 dias | 28 dias |
|---|---|---:|---:|---:|---:|
| HUOC | DHR | **0,67** | 1,52 | **1,65** | **1,39** |
| | Prophet | 1,09 | 2,46 | 3,92 | 5,79 |
| | MSTL + ARIMA | 0,86 | **1,38** | 1,86 | 1,51 |
| | MSTL + ETS | 1,04 | 1,71 | 1,93 | 1,52 |
| | *Ingênuo* | *1,10* | *1,72* | *1,80* | *1,42* |
| PROCAPE | DHR | **0,65** | 1,04 | 1,13 | 1,22 |
| | Prophet | 0,70 | **0,93** | **1,05** | 1,29 |
| | MSTL + ARIMA | 0,77 | 1,06 | 1,15 | **1,21** |
| | MSTL + ETS | 1,00 | 1,08 | 1,14 | 1,23 |
| | *Ingênuo* | *1,09* | *1,07* | *1,11* | *1,24* |
| CISAM | DHR | **0,71** | 0,96 | 0,77 | 0,84 |
| | Prophet | 0,71 | **0,62** | **0,49** | **0,81** |
| | MSTL + ARIMA | 0,98 | 0,90 | 0,52 | 0,86 |
| | MSTL + ETS | 0,98 | 0,99 | 0,83 | 0,87 |
| | *Ingênuo* | *0,93* | *0,98* | *0,80* | *0,82* |

**Erro relativo do melhor modelo (%)**:

| Hospital | 3 dias | 7 dias | 14 dias | 28 dias |
|---|---:|---:|---:|---:|
| HUOC | 14,7 (DHR) | 13,5 (MSTL + ARIMA) | 10,3 (DHR) | 6,1 (DHR) |
| PROCAPE | 15,7 (DHR) | 11,7 (Prophet) | 10,0 (Prophet) | 8,7 (MSTL + ARIMA) |
| CISAM | 20,3 (DHR) | 14,3 (Prophet) | 9,8 (Prophet) | 6,5 (Prophet) |

- **A MASE do HUOC fica acima de 1 para todos os modelos.** A escala vem de 2022–2024, um período mais estável que 2025, quando o TMP saltou. Em erro relativo, o HUOC fica no mesmo patamar dos outros hospitais.
- **HUOC:** a DHR é a melhor em 3, 14 e 28 dias. Em 28 dias, porém, ela ganha do ingênuo por apenas 2%.
- **PROCAPE:** a DHR é a melhor em 3 dias e o Prophet em 7 e 14. Em 28 dias há empate entre MSTL + ARIMA, DHR e ingênuo.
- **CISAM:** o Prophet se destaca em 7 e 14 dias, com 36% a 39% menos erro que o ingênuo. É o melhor resultado dele em todo o teste. Em 28 dias, empata com o ingênuo.

---

## 4. Intervalos de previsão

![Cobertura dos intervalos](resultados/historico_completo/figuras/03_cobertura_intervalos.png)

**Cobertura do intervalo de 95%** (média dos horizontes; o ideal é perto de 95%):

| Indicador | Hospital | DHR | MSTL + ARIMA | MSTL + ETS | Prophet |
|---|---|---:|---:|---:|---:|
| TOH | HUOC | **82,1%** | 89,0% | 88,3% | 92,3% |
| | PROCAPE | 96,6% | 93,6% | 96,7% | 96,3% |
| | CISAM | 99,0% | 96,4% | 97,0% | 99,3% |
| TMP | HUOC | 93,7% | 92,0% | 92,9% | **39,4%** |
| | PROCAPE | 89,8% | 87,8% | 85,7% | 77,4% |
| | CISAM | 95,4% | 93,3% | 93,7% | 94,9% |

- **Os dois casos com viés também têm os piores intervalos:** a DHR na TOH do HUOC (82%) e o Prophet no TMP do HUOC (39%; 9% no TMP de 28 dias). Quando o centro da previsão está deslocado, o intervalo deixa o valor real de fora.
- **Nos demais casos, a DHR e a MSTL têm intervalos bem calibrados**, entre 86% e 99%. O Prophet ainda fica estreito no TMP do PROCAPE (77%).
- **Os intervalos do Prophet ficaram mais largos que no primeiro teste.** Com 17 anos de histórico, ele estima mais incerteza na tendência. No CISAM isso resolveu o problema de intervalos estreitos demais: a cobertura agora é de 95% no TMP e 99% na TOH.

---

## 5. Previsões do melhor modelo

![Previsões do melhor modelo](resultados/historico_completo/figuras/04_previsoes_melhor_modelo.png)

Previsões feitas 7 dias antes, em cada origem de 2025, ao lado do valor observado. O melhor modelo é o de menor MASE média da série. Na TOH, os modelos acompanham as quedas de fim de ano e as mudanças de nível. No TMP de 7 dias, o modelo acompanha o nível e deixa de fora os picos isolados, que são ruído.

---

## 6. Melhor combinação de modelo e janela de treino em 2025

Como a janela de treino se comportou como mais um parâmetro, a tabela abaixo junta os dois experimentos. Para cada série e horizonte, mostra o modelo e a janela com **menor erro em 2025**, nas mesmas origens. Esse é justamente o papel do ano de validação: escolher o modelo.

| Hospital | Indicador | Horizonte | Melhor modelo (treino) | Erro relativo | Ganho sobre o ingênuo | Cobertura 95% |
|---|---|---:|---|---:|---:|---:|
| **HUOC** | TOH | 1 | DHR (3 anos) | 3,5% | 56% | 95% |
| | | 3 | DHR (3 anos) | 5,1% | 69% | 95% |
| | | 7 | DHR (3 anos) | 6,4% | 33% | 92% |
| | | 14 | Prophet (completo) | 7,2% | 34% | 93% |
| | | 28 | DHR (3 anos) | 7,7% | 42% | 91% |
| | TMP | 3 | DHR (completo) | 14,7% | 39% | 93% |
| | | 7 | Prophet (3 anos) | 12,9% | 23% | 60% |
| | | 14 | Prophet (3 anos) | 10,0% | 11% | 51% |
| | | 28 | DHR (completo) | 6,1% | 2% | 95% |
| **PROCAPE** | TOH | 1 | DHR (completo) | 3,0% | 21% | 100% |
| | | 3 | DHR (completo) | 4,6% | 30% | 98% |
| | | 7 | DHR (completo) | 5,7% | 18% | 95% |
| | | 14 | Prophet (3 anos) | 7,0% | 15% | 81% |
| | | 28 | Prophet (completo) | 7,6% | 25% | 95% |
| | TMP | 3 | DHR (3 anos) | 15,5% | 41% | 97% |
| | | 7 | DHR (3 anos) | 10,1% | 25% | 93% |
| | | 14 | Prophet (3 anos) | 9,0% | 15% | 78% |
| | | 28 | Prophet (3 anos) | 7,3% | 17% | 70% |
| **CISAM** | TOH | 1 | DHR (3 anos) | 3,1% | 13% | 97% |
| | | 3 | DHR (3 anos) | 4,5% | 6% | 98% |
| | | 7 | MSTL + ARIMA (completo) | 4,7% | 13% | 98% |
| | | 14 | Prophet (completo) | 5,6% | 16% | 100% |
| | | 28 | MSTL + ARIMA (completo) | 5,3% | 11% | 100% |
| | TMP | 3 | DHR (completo) | 20,3% | 24% | 95% |
| | | 7 | Prophet (completo) | 14,3% | 36% | 95% |
| | | 14 | Prophet (completo) | 9,8% | 39% | 97% |
| | | 28 | DHR (3 anos) | 6,0% | 10% | 91% |

**Quadro-resumo (preliminar)**:

| Hospital | TOH | TMP |
|---|---|---|
| **HUOC** | **DHR com 3 anos de treino** em quase todos os horizontes; com todo o histórico, ela fica enviesada | **DHR** é a mais regular e tem bons intervalos. O Prophet com 3 anos empata ou ganha em 7 e 14 dias, mas os intervalos dele cobrem só 51–60% |
| **PROCAPE** | **DHR** até 7 dias, com ligeira vantagem do histórico completo; **Prophet** em 14 e 28 dias | **DHR** em 3 e 7 dias; **Prophet** em 14 e 28 dias, com intervalos estreitos (70–78%) |
| **CISAM** | **DHR** em 1 e 3 dias; depois, os modelos empatam entre si e ganham pouco do ingênuo | **Prophet com histórico completo** de 7 a 14 dias, com bons intervalos |

O que se mantém do primeiro teste:

- **A DHR continua sendo o modelo mais consistente**, desde que treinada com uma janela que acompanhe o nível atual da série.
- **O Prophet continua forte no TMP e nos horizontes longos**, mas tem intervalos ruins quando o treino é curto e viés quando o treino é longo e a série muda de patamar.
- **A MSTL não é a melhor de forma consistente em nenhuma série.** Ela só vence em horizontes isolados, como na TOH do CISAM, onde todos os modelos empatam.

---

## 7. Correção feita nesta rodada

O MSTL + ARIMA falhou em **1 dos 915 ajustes** (PROCAPE, TMP de 7 dias, origem 21/09/2025) com um erro numérico (`LinAlgError`). A DHR já tinha uma segunda tentativa com o otimizador de Powell desde o primeiro teste. A mesma regra foi aplicada ao ARIMA da MSTL, e a tarefa foi refeita, sem falhas.

A mudança só age quando o ajuste falha. Nenhuma outra previsão dos dois experimentos muda: não houve intervalo não finito em nenhum deles.

**Tempo de ajuste:** com o histórico completo, cada ajuste da DHR leva de 3 s (TMP do CISAM) a cerca de 90 s (TOH do HUOC), com 14 processos em paralelo. A rodada completa levou cerca de 1h30. Para a interface, que reajusta os modelos uma vez por dia, qualquer uma das duas janelas é viável.

---

## 8. Ressalvas e decisões em aberto

**Ressalvas:**

- **2025 tem 57 a 61 previsões por horizonte.** É metade do primeiro teste, e as previsões de origens próximas são correlacionadas. Diferenças de poucos pontos percentuais entre modelos, ou entre janelas, podem ser acaso.
- **Escolher o melhor modelo em 2025 e reportar o erro de 2025 dá uma estimativa otimista.** O erro "de verdade" do modelo escolhido deve vir de um teste fora da amostra. Para a TOH do CISAM, esse teste já existe: os boletins de jan–set/2026, reservados desde a etapa 1.

**Decisões em aberto:**

1. **Janela de treino:** escolher, por série, entre 3 anos e todo o histórico, com base em 2025 (seção 6), ou fixar uma janela única para todos.
2. **Critério de escolha:** um modelo por série ou um por horizonte? Os intervalos entram no critério? Se entrarem, o Prophet perde força no HUOC e no TMP do PROCAPE.
3. **Significância:** aplicar o teste de Diebold-Mariano entre os dois melhores candidatos de cada série.
4. **Teste final:** TOH do CISAM de jan–set/2026, com o modelo escolhido treinado até dez/2025.
5. **Ajustes opcionais do Prophet:** aumentar a faixa onde ele pode colocar pontos de mudança (`changepoint_range`) corrigiria o viés no TMP do HUOC com o histórico completo. Só que esse ajuste seria motivado pelo próprio resultado de 2025. Se for feito, precisa ser declarado como tal no texto.

---

## Especificações escolhidas (com os dados até 2024)

| Alvo | DHR: ARIMA (p, d, q) e pares de Fourier K | MSTL: ETS / ARIMA |
|---|---|---|
| HUOC TOH | (3, **0**, 0), K = 8 | ANN / (3, 0, 1) |
| PROCAPE TOH | (2, 1, 2), K = 8 | ANN / (2, 1, 1) |
| CISAM TOH | (2, 1, 2), K = 2 | AAdN / (3, 1, 1) |
| TMP (12 alvos) | 7 em (3, 1, 2); os outros 5 em (2, 1, 2), (2, 1, 0), (3, 1, 0) ou (1, 1, 1). K = 2 em todos, exceto o TMP de 28 dias do HUOC (K = 8). Todos com d = 1 | ETS ANN ou AAdN; ARIMA com p de 0 a 3 e q de 0 a 2 |

O d = 0 na TOH do HUOC explica o viés descrito na seção 1. Com 3 anos de treino, a escolha tinha sido (1, 1, 2). Os detalhes ficam em `resultados/historico_completo/especificacoes/`, que não é versionada.
