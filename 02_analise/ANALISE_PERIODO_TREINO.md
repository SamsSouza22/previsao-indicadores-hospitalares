# A partir de quando treinar? Mudanças de comportamento e datas especiais

Esta análise complementa a etapa 2 e foi feita durante a etapa 3, depois do [teste com o histórico completo](../03_modelagem/RESULTADOS_HISTORICO_COMPLETO.md). Naquele teste, treinar com todos os dados desde 2008 piorou dois modelos no HUOC: a série tinha mudado de patamar, e o histórico longo puxava a previsão para o nível antigo.

Ela responde a três perguntas:

1. **Os hospitais mudam de comportamento ao longo dos anos?** Se mudam, a partir de quando o passado ainda representa o presente?
2. **Como a pandemia afetou cada série** e como ela deve ser tratada no treino?
3. **Além dos feriados, há outras datas** (Carnaval, pontos facultativos, São João, férias escolares) que mudam o movimento dos hospitais e que os modelos ainda não consideram?

**Toda conclusão usada na modelagem vem só de dados até 31/12/2024.** 2025 é o ano de validação e fica de fora da análise. O teste das alternativas, em 2025, está em [`03_modelagem/RESULTADOS_PERIODO_TREINO.md`](../03_modelagem/RESULTADOS_PERIODO_TREINO.md).

Script: [`analise_periodo_treino.py`](analise_periodo_treino.py). Figuras em `resultados/periodo_treino/figuras/`.

---

## 1. Os hospitais mudam de patamar

![Regimes de nível](resultados/periodo_treino/figuras/01_regimes_nivel.png)

Os regimes foram detectados pelo mesmo método da [análise mensal](ANALISE_SERIES.md) (seção 7): segmentação binária na média da série mensal dessazonalizada, com penalidade BIC. A diferença é que agora cada regime precisa ter pelo menos **12 meses**, e não 24. Assim, a segmentação enxerga mudanças mais recentes.

**Regime atual de cada série** (com dados até dez/2024):

| Série | Regime atual: desde | Média | Regime anterior | Antes da pandemia |
|---|---|---:|---|---|
| HUOC TOH | **nov/2023** | 51,1% | 43,4% (mar/2021–out/2023) | 46,2% (jun/2011–fev/2020) |
| HUOC TMP | **abr/2022** | 3,3 dias | 3,7 (jun/2020–mar/2022) | 5,1–5,3 (2010–2019) |
| PROCAPE TOH | **mar/2022** | 70,1% | 62,6% (abr/2020–fev/2022) | 89,7–90,2% (mai/2013–mar/2020) |
| PROCAPE TMP | **jan/2024** | 10,3 dias | 9,7 (jun/2022–dez/2023) | 9,8 (jun/2015–jun/2020) |
| CISAM TOH | **abr/2023** | 86,1% | 95,2% (jan/2021–mar/2023) | 109,6% (fev/2018–dez/2020) |
| CISAM TMP | **jan/2024** | 4,0 dias | 4,5 (out/2019–dez/2023) | 4,0–4,7 (2014–2019) |

- **Em todas as séries, o regime atual começou entre 2022 e 2024.** Antes da pandemia, vários regimes duraram de 5 a 9 anos (por exemplo, a ocupação do HUOC entre 2011 e 2020 e a do PROCAPE entre 2013 e 2020). Depois de 2020, as mudanças ficaram mais frequentes.
- **Na ocupação, nenhum hospital voltou ao nível de antes da pandemia.** A do HUOC passou do nível anterior (51% contra 46%). A do PROCAPE ficou 20 p.p. abaixo, e a do CISAM caiu em degraus, de 110% para 86%.
- **Consequência:** um modelo treinado desde 2008 aprende, na maior parte do tempo, um hospital que não existe mais. Modelos que se reajustam ao nível recente (ARIMA com d = 1, ETS) sofrem menos. Modelos que voltam para a média de longo prazo (ARIMA com d = 0) ou que fixam a tendência no passado (Prophet) sofrem mais.

### O TMP do HUOC muda por causa das altas no mesmo dia

![Altas no mesmo dia](resultados/periodo_treino/figuras/05_altas_mesmo_dia.png)

O nível do TMP do HUOC depende de quantas internações têm alta no mesmo dia em que começaram (`DIAS_PERM` = 0 no SIH). Essas internações entram no denominador, porque são saídas, mas quase não somam dias de permanência:

| Ano | Altas no mesmo dia | TMP | TMP sem essas altas |
|---|---:|---:|---:|
| 2010–2019 (faixa) | 15–24% | 4,6–5,6 | 5,8–7,0 |
| 2020 | 35% | 4,0 | 6,2 |
| 2022 | 41% | 3,4 | 5,7 |
| 2024 | 48% | 3,2 | 6,1 |
| 2025 (validação) | 21% | 5,1 | 6,4 |

- **A queda do TMP do HUOC, de ~5,3 para ~3,3 dias entre 2019 e 2024, não é uma redução da permanência.** Ela vem da proporção de altas no mesmo dia, que dobrou a partir de 2020. Sem essas altas, o TMP do HUOC ficou entre 5,7 e 6,5 dias de 2017 a 2025.
- **Em 2025, essas altas caíram de ~6.000 para ~1.500 por semestre**, e as outras durações ficaram estáveis. O TMP voltou para 5,1 dias. Isso explica o salto que os modelos encontraram na validação ([resultados](../03_modelagem/RESULTADOS_HISTORICO_COMPLETO.md#1-mais-dados-mudam-o-resultado)).
- No PROCAPE (3–8%) e no CISAM (2–7%), essas altas são poucas, e o TMP com e sem elas anda junto.
- **A série não foi alterada.** O dashboard do hospital mostra o mesmo salto no HUOC (3,0 dias em 2024 e 4,9 em 2025), ou seja, o indicador oficial também conta essas altas. A mudança de 2025 é real no indicador. Ela vem de uma mudança no tipo de internação registrada, que nenhum modelo consegue antecipar a partir do histórico da série.

---

## 2. Não muda só o nível: muda também o padrão da semana e do fim de ano

![Comportamento por ano](resultados/periodo_treino/figuras/02_comportamento_por_ano.png)

![Perfil semanal por período](resultados/periodo_treino/figuras/03_perfil_semanal_por_periodo.png)

O padrão da semana e os efeitos de calendário foram medidos em cada ano por regressão, com efeito do mês e do dia da semana. Na taxa de ocupação:

- **HUOC:**
  - a diferença entre dias úteis e fim de semana ficou entre 6 e 7 p.p. de 2011 a 2019, caiu na pandemia (4,9 em 2020) e **chegou a 8,8 p.p. em 2024**;
  - o sábado, que ficava 5,8 p.p. abaixo da média em 2015–2019, ficou 8,0 p.p. abaixo em 2023–2024;
  - a queda de 24 a 31/12 também aprofundou, de cerca de −17 p.p. para −23 p.p. em 2024.
- **PROCAPE:**
  - até 2022, praticamente não havia diferença entre dias úteis e fim de semana (entre −1 e +1 p.p. na maioria dos anos);
  - em 2024 ela passou a 1,5 p.p., com o sábado mais baixo.
- **CISAM:**
  - até 2022, a ocupação não tinha ciclo semanal (diferença abaixo de 0,7 p.p.);
  - **a partir de 2023 apareceu um ciclo**: dias úteis 3,5 p.p. acima do fim de semana em 2023 e 2,6 p.p. em 2024;
  - o formato da semana mudou: antes, a segunda e o domingo eram altos; agora, os dias úteis são altos e o fim de semana é baixo.

O efeito do feriado oscila de ano para ano, sem tendência clara. No TMP, os padrões semanais também mudaram (figura 3), mas o ruído diário é grande perto deles.

**Consequência:** os modelos estimam **um único** efeito de dia da semana e de calendário para todo o treino. Com o treino desde 2008, esse efeito é uma média entre o hospital antigo e o atual. No CISAM, por exemplo, a média dilui o ciclo semanal que só existe desde 2023. Esse é mais um motivo, além do nível, para um treino mais recente.

---

## 3. A pandemia

### Como os modelos tratam a pandemia hoje

- **Regressão harmônica dinâmica e Prophet:** têm uma variável indicadora da Covid, de mar/2020 a dez/2021. Ela permite que o nível seja diferente nesse período e **volte ao anterior em jan/2022**.
- **MSTL:** não tem variáveis externas. A decomposição robusta reduz o peso dos dias atípicos, mas não separa a pandemia.
- **Treino a partir de 2022 ou com a janela de 3 anos:** a pandemia sai do treino, e a variável indicadora é descartada automaticamente.

### O que os dados mostram

| Série | Durante a pandemia | Depois |
|---|---|---|
| HUOC TOH | 36% (mar/2020–fev/2021), depois 43% até out/2023 | Só voltou ao nível anterior em **nov/2023**, e passou dele (51%) |
| PROCAPE TOH | 63% (abr/2020–fev/2022) | 70% desde mar/2022. **Nunca voltou** aos 90% |
| CISAM TOH | Queda de 110% para 95% (jan/2021–mar/2023) | 86% desde abr/2023: continuou caindo |
| HUOC TMP | 3,7 dias (jun/2020–mar/2022) | 3,3 dias: continuou caindo |
| PROCAPE TMP | 8,9 dias (jul/2020–mai/2022) | Voltou ao nível anterior (9,7) em jun/2022 |
| CISAM TMP | Sem mudança | — |

- **O efeito da pandemia durou até 2022 na maioria das séries**, e não até 2021, como supõe a variável indicadora. No HUOC, a ocupação só se normalizou no fim de 2023.
- **Em quatro das seis séries, o "depois" não é a volta ao "antes".** A variável indicadora supõe que, terminada a pandemia, o hospital volta ao que era. Isso só vale para o TMP do PROCAPE.
  - Em modelos com d = 1, o erro dessa suposição é absorvido, porque o nível se reajusta sozinho.
  - Em modelos que voltam para a média de longo prazo, ele vira viés. É o caso da DHR na TOH do HUOC com o histórico completo.

### Alternativas testadas

1. **Retirar mar/2020 a dez/2022 do treino:** esses dias passam a ser tratados como dias sem registro. A regressão harmônica dinâmica (filtro de Kalman) e o Prophet aceitam lacunas. A MSTL não aceita uma lacuna de quase 3 anos e fica de fora dessa alternativa.
2. **Começar o treino depois da pandemia**, em 2022 ou 2023.

---

## 4. Datas especiais que ainda não estavam nos modelos

![Datas candidatas](resultados/periodo_treino/figuras/04_datas_candidatas.png)

Os modelos já consideram:

- os feriados nacionais, estaduais (PE) e municipais (Recife);
- a segunda e a terça de Carnaval;
- a véspera e o dia seguinte de cada feriado;
- o período de 24 a 31/12.

Foram testadas outras datas com a mesma regressão da [análise diária](ANALISE_SERIES_DIARIAS.md) (seção 4). A regressão tem efeito de cada mês e de cada dia da semana, os feriados que já entram nos modelos e erros HAC. Cada coeficiente é a diferença em relação a um dia comum do mesmo mês e do mesmo dia da semana.

**Taxa de ocupação, 2008–2024 (p.p.).** \* = significativo a 5%:

| Data | HUOC | PROCAPE | CISAM |
|---|---:|---:|---:|
| Semana do Carnaval: sexta, sábado, domingo e Quarta de Cinzas | **−7,2\*** | **−5,7\*** | 0,0 |
| Quinta-feira Santa | **−9,0\*** | **−5,3\*** | −1,6 |
| Corpus Christi | **−3,9\*** | **−3,9\*** | −3,9 |
| Dia do Servidor Público (28/10) | −2,1\* | −2,5 | −2,8 |
| São João (20 a 30/6) | **−4,5\*** | −1,3 | −3,3\* |
| Férias escolares de julho (15 a 31/7) | −0,5 | −2,0\* | −0,2 |
| Primeira semana de janeiro (2 a 7/1) | **−8,0\*** | **−3,0\*** | +0,4 |

- **Os pontos facultativos e as semanas de festa reduzem a ocupação do HUOC e do PROCAPE quase tanto quanto um feriado.** Para comparar, o efeito de um feriado no HUOC é de −7,8 p.p. É o mesmo mecanismo: nesses dias, os serviços eletivos param ou funcionam parcialmente.
- **A primeira semana de janeiro continua baixa** depois do recesso de fim de ano, sobretudo no HUOC.
- **As férias escolares de julho quase não mudam a ocupação:** −2 p.p. no PROCAPE e nada no HUOC e no CISAM. As férias de janeiro coincidem com o recesso de início de ano, que já está na tabela. O que se repete no mesmo mês todos os anos também é captado pela sazonalidade anual dos modelos.
- **O CISAM praticamente não reage a nenhuma dessas datas**, como já não reagia aos feriados. A demanda obstétrica não depende do calendário.
- **No TMP, os efeitos são pequenos** perto do ruído diário: o maior efeito significativo é de 1,3 dia (Carnaval no HUOC).
- **Comportamento recente (2022–2024):**
  - no HUOC, os efeitos se mantêm com magnitudes parecidas;
  - no PROCAPE, ficam menores, mas a Quinta-feira Santa e a primeira semana de janeiro seguem significativas;
  - os detalhes estão em `resultados/periodo_treino/tabelas/04_datas_candidatas.csv`.

**Decisão:** essas datas passam a entrar na regressão harmônica dinâmica e no Prophet, num **calendário ampliado** com quatro variáveis:

| Variável | Dias |
|---|---|
| `carnaval` | sexta, sábado e domingo antes do Carnaval e Quarta-feira de Cinzas |
| `ponto_facultativo` | Quinta-feira Santa, Corpus Christi e Dia do Servidor Público |
| `sao_joao` | 20 a 30 de junho (o dia 24 já é feriado no Recife) |
| `inicio_janeiro` | 2 a 7 de janeiro |

As férias de julho ficaram de fora, porque o efeito é pequeno. As datas são definidas em `01_coleta_dados/consolidar_diario.py` (`datas_especiais`), junto com os feriados.

---

## 5. O que foi levado para o teste

Esta análise deixou três hipóteses para testar em 2025 ([resultados](../03_modelagem/RESULTADOS_PERIODO_TREINO.md)):

1. **Ano de início do treino:** a partir de quando o passado ainda ajuda. Foram testados todos os modelos com o treino começando em 2008 (histórico completo), 2017, 2020, 2022 e 2023, além da janela móvel de 3 anos.
2. **Pandemia:** todo o histórico, mas sem mar/2020 a dez/2022.
3. **Calendário ampliado:** as quatro variáveis da seção 4.

## Limitações

- A segmentação aceita regimes de 12 meses ou mais. Mudanças mais curtas, como o salto do TMP do HUOC em 2025, não seriam separadas a tempo.
- Os arquivos do SIH guardados no projeto não trazem o procedimento nem o tipo de leito de cada AIH. Por isso, não dá para dizer quais internações de mesmo dia deixaram de ser registradas em 2025 (cirurgias de curta permanência, quimioterapia ou outro procedimento). Isso precisa ser confirmado com o hospital.
- Os efeitos por ano (seção 2) são estimados com poucos dias de feriado por ano e oscilam bastante. Só as tendências mais claras foram interpretadas.
- As datas das férias escolares variam entre redes de ensino e anos. A janela de 15 a 31/7 é uma aproximação.
