"""
Parâmetros do teste dos modelos de previsão diária (etapa 3).

Tudo o que define o desenho do teste fica aqui, para que os scripts de modelo,
validação e avaliação usem exatamente os mesmos valores.

Todos os experimentos usam os MESMOS modelos e alvos; muda só o período de treino, o período
avaliado ou as variáveis de calendário. O experimento ativo vem da variável de ambiente
TCC_EXPERIMENTO, que rodar_teste.py e avaliar.py preenchem pela opção --experimento.

  historico_completo  treino com todo o histórico de cada série (desde 2008 no HUOC e no
                      PROCAPE, 2017 na TOH do CISAM, 2014 no TMP do CISAM) até cada origem;
                      2025 separado para validação. Especificação escolhida com os dados até 2024.
  janela_3_anos       treino com os 3 anos anteriores a cada origem; teste em 2024 e 2025.
                      Especificação escolhida com 2021-2023. (Primeiro teste.)
  inicio_AAAA         como o histórico completo, mas o treino começa em 01/01/AAAA, com AAAA em
                      ANOS_INICIO (escolha do período de treino; ver ANALISE_PERIODO_TREINO.md).
                      A especificação é escolhida de novo, com os dados de AAAA a 2024.
  historico_sem_pandemia  todo o histórico, sem mar/2020 a dez/2022 (PANDEMIA_INI/FIM); esses
                      dias ficam como dias sem registro. A MSTL não roda (não aceita a lacuna).
  horizonte_longo, horizonte_longo_sem_pandemia
                      uso longe do último dado: origens em 2024 e previsões de até 365 dias
                      (HORIZONTES_LONGOS_TESTADOS); especificação escolhida com os dados até 2023.
  ..._calendario      o mesmo experimento com o calendário ampliado (Carnaval, pontos
                      facultativos, São João e primeira semana de janeiro). Só a DHR e o
                      Prophet rodam; a MSTL e as referências são copiadas do experimento-base.
  ..._d1              o mesmo experimento com a DHR de d = 1 fixo (só a DHR roda).
  ..._tendencia365, ..._tendencia90
                      o mesmo experimento com o Prophet podendo mudar a tendência até 365 ou
                      90 dias antes da origem (só o Prophet roda).

Resultados: RESULTADOS_JANELA_3_ANOS.md, RESULTADOS_HISTORICO_COMPLETO.md,
RESULTADOS_PERIODO_TREINO.md e RELATORIO_ETAPA_3.md (relatório completo da etapa).
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "dados" / "base_consolidada" / "series_diarias.csv"
PASTA = RAIZ / "03_modelagem"

EXPERIMENTOS = {
    "historico_completo": {"teste_ini": "2025-01-01", "janela_treino": None,
                           "descricao": "treino com todo o histórico até cada origem; validação em 2025"},
    "janela_3_anos": {"teste_ini": "2024-01-01", "janela_treino": 3 * 365,
                      "descricao": "treino com os 3 anos anteriores a cada origem; teste em 2024 e 2025"},
}
# Escolha do período de treino: mesmo desenho do histórico completo, com início fixo.
# Numa série que começa depois do início, o treino é o próprio histórico completo.
ANOS_INICIO = (2017, 2020, 2022, 2023)
for _ano in ANOS_INICIO:
    EXPERIMENTOS[f"inicio_{_ano}"] = {"teste_ini": "2025-01-01", "janela_treino": None,
                                      "inicio_treino": f"{_ano}-01-01",
                                      "descricao": f"treino a partir de 01/01/{_ano}; validação em 2025"}
EXPERIMENTOS["historico_sem_pandemia"] = {
    "teste_ini": "2025-01-01", "janela_treino": None, "sem_pandemia": True,
    "descricao": "todo o histórico, sem os dias de mar/2020 a dez/2022; validação em 2025"}
# Horizonte longo: o modelo é usado longe do último dado (ex.: treinado até 2025 e consultado em
# 2026). Origens em 2024, para que as previsões de até 365 dias caiam até dez/2025; especificação
# escolhida com os dados até 2023. Além dos horizontes de sempre, distâncias de até 1 ano.
HORIZONTES_LONGOS_TESTADOS = (60, 91, 182, 273, 365)
for _nome, _extra in [("horizonte_longo", {}), ("horizonte_longo_sem_pandemia", {"sem_pandemia": True})]:
    EXPERIMENTOS[_nome] = {"teste_ini": "2024-01-01", "origens_fim": "2024-12-31", "janela_treino": None,
                           "horizontes_longos": HORIZONTES_LONGOS_TESTADOS, **_extra,
                           "descricao": "todo o histórico" + (", sem a pandemia" if _extra else "")
                                        + "; origens em 2024, previsões de até 365 dias"}
# Experimentos derivados: o mesmo período de treino, com uma mudança que afeta só alguns
# modelos. Os modelos que não mudam são copiados do experimento-base (rodar_teste.py).
#   _calendario     calendário ampliado (DHR e Prophet);
#   _d1             DHR com d = 1 fixo, em vez de d pelo KPSS (só a DHR);
#   _tendenciaN     Prophet com pontos de mudança da tendência até N dias antes da origem,
#                   em vez dos primeiros 80% do treino (só o Prophet).
TENDENCIA_DIAS_TESTADOS = (365, 90)
for _nome, _c in list(EXPERIMENTOS.items()):
    EXPERIMENTOS[f"{_nome}_calendario"] = {**_c, "base": _nome, "calendario_ampliado": True,
                                          "descricao": _c["descricao"] + "; calendário ampliado"}
    EXPERIMENTOS[f"{_nome}_d1"] = {**_c, "base": _nome, "d_fixo": 1, "modelos": ["dhr"],
                                  "descricao": _c["descricao"] + "; DHR com d = 1"}
    for _n in TENDENCIA_DIAS_TESTADOS:
        EXPERIMENTOS[f"{_nome}_tendencia{_n}"] = {
            **_c, "base": _nome, "tendencia_dias": _n, "modelos": ["prophet"],
            "descricao": _c["descricao"] + f"; Prophet com mudança de tendência até {_n} dias antes da origem"}
# Sensibilidade do LightGBM aos hiperparâmetros, com todo o histórico: cada variante troca alguns
# valores de modelos/gbm.py:PARAMETROS (o número de árvores e a calibração são escolhidos do mesmo
# jeito). Não muda a escolha congelada; mostra se o resultado depende desses valores.
LGB_VARIANTES = {
    "padrao": ({"learning_rate": 0.1, "min_data_in_leaf": 20, "bagging_fraction": 1.0, "bagging_freq": 0,
                "feature_fraction": 1.0, "lambda_l2": 0.0}, "os valores padrão do LightGBM"),
    "arvores_menores": ({"num_leaves": 15, "min_data_in_leaf": 80}, "árvores menores e mais regularizadas"),
    "arvores_maiores": ({"num_leaves": 63, "min_data_in_leaf": 20}, "árvores maiores e menos regularizadas"),
    "sem_subamostragem": ({"bagging_fraction": 1.0, "bagging_freq": 0, "feature_fraction": 1.0},
                          "sem subamostragem de linhas e de variáveis"),
}
for _v, (_p, _desc) in LGB_VARIANTES.items():
    _c = EXPERIMENTOS["historico_completo"]
    EXPERIMENTOS[f"historico_completo_lgb_{_v}"] = {**_c, "base": "historico_completo", "lgb_parametros": _p,
                                                    "modelos": ["lightgbm"],
                                                    "descricao": _c["descricao"] + f"; LightGBM: {_desc}"}
EXPERIMENTO = os.environ.get("TCC_EXPERIMENTO", "historico_completo")
_cfg = EXPERIMENTOS[EXPERIMENTO]
# Teste final (opção --teste-final): a configuração do experimento é ajustada uma única vez, com
# todos os dados até 31/12/2025, e prevê cada dia até 30/09/2026, como no uso real de um modelo
# treinado até o fim do ano. Valores observados de 2026: a TOH do CISAM de jan a set (boletins
# reservados desde a etapa 1) e, do SIH, as outras séries de jan a abr (dados.py: _sih_2026).
# Rodar só depois de congelar as configurações escolhidas (configuracoes_congeladas.json).
# Teste final com origem móvel (opção --teste-final-movel): as mesmas configurações congeladas, com a
# especificação escolhida com os dados até 31/12/2025, reajustadas a cada 6 dias ao longo de 2026 e
# prevendo de 1 a 28 dias, como na validação. Cada série usa só as origens antes do seu último dado
# observado (validacao.executar). Separa o efeito de uma origem atípica do desempenho dos modelos.
TESTE_FINAL_MOVEL = os.environ.get("TCC_TESTE_FINAL_MOVEL") == "1"
TESTE_FINAL = os.environ.get("TCC_TESTE_FINAL") == "1" or TESTE_FINAL_MOVEL
if TESTE_FINAL_MOVEL:
    _cfg = {**_cfg, "teste_ini": "2026-01-01", "teste_fim": "2026-09-30", "origens_fim": None, "horizontes_longos": ()}
elif TESTE_FINAL:
    _cfg = {**_cfg, "teste_ini": "2026-01-01", "teste_fim": "2026-09-30", "origens_fim": "2025-12-31",
            "horizontes_todos": True}

RESULTADOS = (PASTA / "resultados" / ("teste_final_movel" if TESTE_FINAL_MOVEL else "teste_final" if TESTE_FINAL else "")
              / EXPERIMENTO)
PREVISOES = RESULTADOS / "previsoes"          # uma tabela por alvo e modelo (não versionada)
ESPECIFICACOES = RESULTADOS / "especificacoes"  # ordem do ARIMA, termos de Fourier etc. (não versionada)
TABELAS = RESULTADOS / "tabelas"              # métricas (não versionada)
FIGURAS = RESULTADOS / "figuras"

HOSPITAIS = ["HUOC", "PROCAPE", "CISAM"]

# TOH: valor do dia, previsto 1, 3, 7, 14 e 28 dias à frente.
HORIZONTES_TOH = [1, 3, 7, 14, 28]
# TMP: o TMP do dia é quase só ruído (análise diária, seção 9). Por isso o alvo é o TMP
# da janela de k dias seguintes à origem (soma das permanências / soma das altas),
# previsto k dias antes. É o mesmo conjunto de horizontes, sem o de 1 dia.
JANELAS_TMP = [3, 7, 14, 28]

# Validação com origem móvel: em cada origem, o modelo é ajustado com os dados até
# aquele dia e prevê os dias seguintes.
TESTE_INI = pd.Timestamp(_cfg["teste_ini"])   # primeiro dia previsto
TESTE_FIM = pd.Timestamp(_cfg.get("teste_fim", "2025-12-31"))   # último dia com dado observado
# Última origem (padrão: véspera de TESTE_FIM). No horizonte longo, as origens param em 2024.
ORIGENS_FIM = pd.Timestamp(_cfg["origens_fim"]) if _cfg.get("origens_fim") else TESTE_FIM - pd.Timedelta(days=1)
# Distâncias extras avaliadas (dias até a data prevista; no TMP de k dias, até o fim da janela):
# as do horizonte longo ou, no teste final, todos os dias até TESTE_FIM. Vazio nos outros experimentos.
HORIZONTES_LONGOS = list(_cfg.get("horizontes_longos", ()))
if _cfg.get("horizontes_todos"):
    HORIZONTES_LONGOS = [h for h in range(1, (TESTE_FIM - TESTE_INI).days + 2) if h not in HORIZONTES_TOH]
HORIZONTE_MAX = max(HORIZONTES_TOH + HORIZONTES_LONGOS)
# Passo entre origens. Um passo múltiplo de 7 faria cada horizonte cair sempre no mesmo
# dia da semana (h = 1 só às segundas, por exemplo); com 6 dias as origens percorrem a semana.
# As origens de 2025 são as mesmas nos dois experimentos (31/12/2024 + múltiplos de 6 dias).
PASSO_ORIGENS = 6
# Dias de treino antes de cada origem; None = todo o histórico da série.
JANELA_TREINO = _cfg["janela_treino"]
# Primeiro dia de treino (None = início da série).
INICIO_TREINO = pd.Timestamp(_cfg["inicio_treino"]) if _cfg.get("inicio_treino") else None
# Retirar do treino o período da pandemia (os dias ficam como sem registro).
SEM_PANDEMIA = _cfg.get("sem_pandemia", False)
# Variáveis de calendário além dos feriados (dados.GRUPOS_EXTRAS), na DHR e no Prophet.
CALENDARIO_AMPLIADO = _cfg.get("calendario_ampliado", False)
# Experimento do qual este deriva (None = experimento-base) e os módulos que rodam nele.
BASE_EXPERIMENTO = _cfg.get("base")
MODULOS_DO_EXPERIMENTO = _cfg.get("modelos")
# DHR: diferenciação fixa (None = escolhida pelo KPSS).
D_FIXO = _cfg.get("d_fixo")
# Prophet: último ponto de mudança da tendência N dias antes da origem (None = padrão do
# Prophet, pontos de mudança nos primeiros 80% do treino).
TENDENCIA_DIAS = _cfg.get("tendencia_dias")
# LightGBM: hiperparâmetros trocados no teste de sensibilidade (vazio = os de modelos/gbm.py).
LGB_PARAMETROS = _cfg.get("lgb_parametros", {})
# Período usado para a escala da MASE: os 3 anos anteriores ao teste, nos dois experimentos.
JANELA_ESCALA_MASE = 3 * 365

COVID_INI, COVID_FIM = pd.Timestamp("2020-03-01"), pd.Timestamp("2021-12-31")   # variável indicadora
# Período retirado do treino no experimento historico_sem_pandemia: a pandemia mais a
# transição até o novo patamar (ANALISE_PERIODO_TREINO.md).
PANDEMIA_INI, PANDEMIA_FIM = pd.Timestamp("2020-03-01"), pd.Timestamp("2022-12-31")
NIVEIS = (80, 95)                             # intervalos de previsão avaliados (%)


def origens() -> pd.DatetimeIndex:
    """Dias de origem: a previsão é feita ao fim do dia de origem, com os dados até ele."""
    return pd.date_range(TESTE_INI - pd.Timedelta(days=1), ORIGENS_FIM, freq=f"{PASSO_ORIGENS}D")
