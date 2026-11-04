# Etapa 3 — Teste dos modelos de previsão diária

Testa quatro famílias de modelos na **base diária** e compara o desempenho de cada uma **em cada hospital, separadamente**:

- regressão harmônica dinâmica;
- MSTL + ETS e MSTL + ARIMA;
- Prophet;
- LightGBM (*gradient boosting* com árvores de decisão), o modelo de aprendizado de máquina.

A escolha dos três primeiros vem da [análise diária](../02_analise/ANALISE_SERIES_DIARIAS.md), seção 10, que citava também o *gradient boosting* como opção complementar.

📄 **Resultados:**
- [`RELATORIO_ETAPA_3.md`](RELATORIO_ETAPA_3.md): **relatório completo da etapa**, passo a passo, com o veredito, os métodos e as referências;
- [`RESULTADOS_PERIODO_TREINO.md`](RESULTADOS_PERIODO_TREINO.md): a partir de quando treinar, como tratar a pandemia, calendário ampliado, LightGBM e **melhor combinação por série**;
- [`RESULTADOS_TRES_MODELOS.md`](RESULTADOS_TRES_MODELOS.md): **desenho final** (DHR, Prophet e LightGBM), sensibilidade, **teste final em 2026** (uma origem e origem móvel) e combinação dos três modelos;
- [`RESULTADOS_HORIZONTE_LONGO.md`](RESULTADOS_HORIZONTE_LONGO.md): o modelo usado longe do último dado, com previsões de até um ano;
- [`RESULTADOS_HISTORICO_COMPLETO.md`](RESULTADOS_HISTORICO_COMPLETO.md): treino com todo o histórico, validação em 2025, e comparação com o primeiro teste;
- [`RESULTADOS_JANELA_3_ANOS.md`](RESULTADOS_JANELA_3_ANOS.md): primeiro teste (treino com os 3 anos anteriores, teste em 2024–2025).

> **Mudança em relação ao pré-projeto.** O pré-projeto propunha previsões mensais. A análise mostrou que a série mensal traz pouca informação para a previsão, e a abordagem passou a usar dados diários. Não há mais previsão mensal.

## Desenho do teste

Todos os experimentos usam os **mesmos modelos e alvos**. Muda o período de treino, o período avaliado ou as variáveis de calendário:

| Experimento | Treino | Validação | Especificação |
|---|---|---|---|
| `historico_completo` | **Todo o histórico** da série até cada origem (desde 2008 no HUOC e no PROCAPE; 2017 na TOH e 2014 no TMP do CISAM) | **2025**, separado: 61 origens | Escolhida com os dados até 31/12/2024 |
| `janela_3_anos` (primeiro teste) | Só os **3 anos** anteriores a cada origem | 2024 e 2025: 122 origens | Escolhida com 2021–2023 |
| `inicio_2017`, `inicio_2020`, `inicio_2022`, `inicio_2023` | Desde 1º de janeiro do ano até cada origem | 2025 | Escolhida com os dados do ano de início até 2024 |
| `historico_sem_pandemia` | Todo o histórico, sem mar/2020–dez/2022 (a MSTL não roda: a decomposição não aceita a lacuna) | 2025 | Idem, sem a pandemia |
| `<experimento>_calendario` | O mesmo do experimento-base, com o **calendário ampliado** (Carnaval, pontos facultativos, São João, início de janeiro). Rodados: `historico_completo_calendario`, `inicio_2022_calendario` e `historico_sem_pandemia_calendario` | 2025 | Idem. Só a DHR, o Prophet e o LightGBM rodam; a MSTL e as referências não usam calendário e são copiadas do experimento-base |
| `<experimento>_d1` | O mesmo do experimento-base, com a DHR de **d = 1 fixo** (em vez de d pelo KPSS). Rodado para os 7 períodos de treino | A do experimento-base | Só a DHR roda. Onde o KPSS já tinha escolhido d = 1, o resultado é copiado do experimento-base |
| `<experimento>_tendencia365`, `_tendencia90` | O mesmo do experimento-base, com o Prophet podendo mudar a **tendência até 365 ou 90 dias antes da origem** (em vez dos primeiros 80% do treino). Rodados para os 7 períodos | A do experimento-base | Só o Prophet roda |
| `horizonte_longo`, `horizonte_longo_sem_pandemia` (e `horizonte_longo_d1`) | Todo o histórico (com e sem a pandemia) até cada origem | **Origens em 2024**, 62, com previsões de até **365 dias**; valores observados até dez/2025 | Escolhida com os dados até 31/12/2023 |

Os experimentos de período de treino e de calendário vêm da [análise do período de treino](../02_analise/ANALISE_PERIODO_TREINO.md).

Em comum:

| Item | Definição |
|---|---|
| Alvos (15) | Para cada hospital: **TOH do dia** e **TMP das janelas de 3, 7, 14 e 28 dias** |
| Horizontes | TOH: 1, 3, 7, 14 e 28 dias à frente. TMP: o TMP dos próximos k dias, previsto na origem (k = 3, 7, 14, 28). O TMP de um único dia ficou de fora porque é quase só ruído (análise diária, seção 9) |
| Origem móvel | Uma origem a cada 6 dias. Em cada origem, o modelo é reajustado com os dados até ela e prevê os dias seguintes, como seria no uso real. Nenhum dado posterior à origem é usado. Com passo de 6, as origens percorrem todos os dias da semana; com passo de 7, cada horizonte cairia sempre no mesmo dia. As origens de 2025 são as mesmas nos dois experimentos |
| Especificação | Ordem do ARIMA, número de termos de Fourier e tipo de ETS escolhidos **uma vez** pelo AICc, só com dados anteriores à validação; no LightGBM, o número de árvores e a calibração dos intervalos. Em cada origem, só os parâmetros são reestimados (no LightGBM, as árvores são treinadas de novo) |
| Referências | Ingênuo (último valor) e ingênuo sazonal (mesmo dia da semana anterior; só TOH). No horizonte longo, também o ingênuo anual (mesmo dia da semana 52 semanas antes). Servem de patamar mínimo e não concorrem |
| Métricas | MAE, RMSE, MASE, erro relativo, redução do erro em relação ao ingênuo, cobertura dos intervalos de 80% e 95% e Winkler score |

Cada alvo é uma série de **um** hospital e cada modelo é ajustado a ele **isoladamente**. A comparação é feita no fim, série a série.

## Estrutura

```
03_modelagem/
├── configuracao.py      parâmetros do teste (horizontes, janelas, período, passo, treino)
├── dados.py             alvos (TOH do dia, TMP de k dias) e variáveis de calendário
├── modelos/             um arquivo por modelo, todos com a mesma interface
│   ├── dhr.py           regressão harmônica dinâmica (SARIMAX com regressores)
│   ├── mstl.py          MSTL + ETS e MSTL + ARIMA
│   ├── prophet_modelo.py
│   ├── gbm.py           LightGBM (direto, regressão quantílica com calibração conformal)
│   ├── referencias.py   ingênuo e ingênuo sazonal
│   └── comum.py
├── validacao.py         origem móvel de um modelo em um alvo
├── rodar_teste.py       executa todas as combinações alvo × modelo em paralelo
├── avaliar.py           métricas, ranking e figuras de um experimento
├── comparar_experimentos.py   histórico completo × janela de 3 anos, nas mesmas origens de 2025
├── comparar_inicio_treino.py  ano de início do treino, pandemia, calendário ampliado e ajustes
│                              dos modelos em 2025; recomendação por série (Diebold-Mariano)
│                              e Model Confidence Set
├── comparar_horizonte_longo.py  erro por distância até a data prevista (origens em 2024, até 365 dias)
├── comparar_tres_modelos.py     desenho final: DHR (d = 1), Prophet (tendência até 365 dias) e LightGBM,
│                                validação em 2025, regra de escolha, horizonte longo,
│                                sensibilidade do LightGBM e combinação dos três modelos
├── avaliar_teste_final.py       teste final das configurações congeladas (2026): uma origem e,
│                                com --movel, origem móvel
├── RESULTADOS_*.md      relatórios
└── resultados/
    ├── <experimento>/        um por experimento
    │   ├── figuras/          versionadas
    │   ├── previsoes/        uma tabela por alvo e modelo (não versionada)
    │   ├── especificacoes/   especificação escolhida, tempo e falhas (não versionada)
    │   └── tabelas/          métricas (não versionada)
    ├── comparacao/           figura e tabela da comparação histórico completo × 3 anos
    ├── periodo_treino/       figuras e tabelas de comparar_inicio_treino.py
    ├── horizonte_longo/      figura e tabela de comparar_horizonte_longo.py
    ├── teste_final/          teste final de uma origem (figura versionada; previsões e tabelas não)
    └── teste_final_movel/    teste final com origem móvel (não versionado)
```

Para acrescentar um modelo, basta criar um arquivo em `modelos/` com a mesma interface (`MODELOS`, `especificar`, `prever`) e registrá-lo em `rodar_teste.py`.

## Como rodar

```bash
python 03_modelagem/rodar_teste.py --experimento historico_completo   # cerca de 1h30 com 14 processos
python 03_modelagem/avaliar.py --experimento historico_completo
python 03_modelagem/rodar_teste.py --experimento janela_3_anos        # cerca de 20 min
python 03_modelagem/avaliar.py --experimento janela_3_anos
python 03_modelagem/comparar_experimentos.py

# período de treino, pandemia e calendário (cada um leva de 20 min a 1h30 com 5 a 15 processos)
for e in inicio_2017 inicio_2020 inicio_2022 inicio_2023 historico_sem_pandemia \
         historico_completo_calendario inicio_2022_calendario historico_sem_pandemia_calendario; do
  python 03_modelagem/rodar_teste.py --experimento $e
done
# ajustes dos modelos: DHR com d = 1 e Prophet com tendência flexível
for b in historico_completo janela_3_anos inicio_2017 inicio_2020 inicio_2022 inicio_2023 historico_sem_pandemia; do
  for s in d1 tendencia365 tendencia90; do python 03_modelagem/rodar_teste.py --experimento ${b}_$s; done
done
# LightGBM nos experimentos já rodados (cerca de 20 min com 14 processos)
for e in historico_completo janela_3_anos inicio_2017 inicio_2020 inicio_2022 inicio_2023 historico_sem_pandemia \
         historico_completo_calendario inicio_2022_calendario historico_sem_pandemia_calendario; do
  python 03_modelagem/rodar_teste.py --experimento $e --modelos lightgbm
done
python 03_modelagem/comparar_inicio_treino.py

# horizonte longo (cerca de 2 h com 14 processos)
for e in horizonte_longo horizonte_longo_sem_pandemia horizonte_longo_d1; do
  python 03_modelagem/rodar_teste.py --experimento $e
done
python 03_modelagem/comparar_horizonte_longo.py
```

O desenho final usa só três modelos, cada um na sua configuração, e junta as previsões já gravadas pelos experimentos acima:

```bash
python 03_modelagem/rodar_teste.py --experimento horizonte_longo_tendencia365   # Prophet no horizonte longo
python 03_modelagem/comparar_tres_modelos.py                                   # tabelas e figuras em resultados/tres_modelos/
```

Sem `--experimento`, os scripts usam `historico_completo`. Rode o experimento-base antes dos derivados (`_calendario`, `_d1`, `_tendencia…`): os `_calendario` copiam dele a MSTL e as referências, e os `_d1` copiam a DHR onde o KPSS já tinha escolhido d = 1.

Também é possível rodar só uma parte, por exemplo um modelo num hospital:

```bash
python 03_modelagem/rodar_teste.py --modelos prophet --hospitais CISAM
```

Tarefas já gravadas em `resultados/<experimento>/previsoes/` são puladas. Use `--refazer` para refazer.

### Teste final

Dois modos, ambos com a escolha congelada em `configuracoes_congeladas.json` (o formato está em `avaliar_teste_final.py`). Valores observados de 2026: a TOH do CISAM de jan a set (boletins) e, do SIH, as outras séries de jan a abr (`01_coleta_dados/METODOLOGIA_DADOS.md`, seção 5.3). Resultados em `RESULTADOS_TRES_MODELOS.md`, seções 5 e 6.

- `--teste-final`: cada configuração é ajustada **uma única vez**, com os dados até 31/12/2025, e prevê cada dia até 30/09/2026, como no uso de um modelo treinado até o fim do ano (o caso do SIH atrasado).
- `--teste-final-movel`: as mesmas configurações, reajustadas a cada 6 dias ao longo de 2026 e prevendo de 1 a 28 dias, como na validação (o caso de dados em dia). A especificação continua a escolhida com os dados até 2025. Serve para separar o desempenho dos modelos do efeito de uma origem atípica e da distância até o último dado.

**Rode só depois de congelar a escolha:**

1. gravar `03_modelagem/configuracoes_congeladas.json` e fazer o commit;
2. montar os dados de 2026 e rodar os três modelos e as referências:
   ```bash
   python 01_coleta_dados/coleta_sih.py teste_final
   python 01_coleta_dados/consolidar_diario.py --teste-final
   python 03_modelagem/rodar_teste.py --teste-final --experimento historico_completo --modelos lightgbm referencias
   python 03_modelagem/rodar_teste.py --teste-final --experimento historico_completo_d1 --modelos dhr
   python 03_modelagem/rodar_teste.py --teste-final --experimento historico_completo_tendencia365 --modelos prophet
   # o mesmo com --teste-final-movel no lugar de --teste-final
   ```
3. `python 03_modelagem/avaliar_teste_final.py`: erro, cobertura e Winkler por faixa de distância (1–28, 29–91, 92–182 e 183–273 dias), com o ingênuo e o ingênuo anual de referência; com `--movel`, erro por horizonte, comparação com 2025, a combinação (só como informação) e a TOH do CISAM separada por período das origens.

Requer a base diária da etapa 1 (`dados/base_consolidada/series_diarias.csv`) e os pacotes `prophet` e `lightgbm`.
