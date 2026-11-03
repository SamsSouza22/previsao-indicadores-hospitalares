"""
Prophet (Taylor & Letham, 2018; FPP3, seção 12.2): modelo aditivo

  y(t) = tendência(t) + sazonalidade semanal(t) + sazonalidade anual(t) + β · calendário(t) + erro

com tendência linear por partes (pontos de mudança automáticos) e sazonalidades por séries
de Fourier (padrões do Prophet: ordem 3 na semana e 10 no ano). Feriado, véspera, dia seguinte,
24 a 31/12 e Covid entram como regressores, os mesmos da regressão harmônica dinâmica.
Nos alvos de janela de 7, 14 e 28 dias, a sazonalidade semanal é desligada (some na janela).
Dias sem registro simplesmente ficam fora do treino, o que o Prophet aceita.

Hiperparâmetros nos valores padrão; não há etapa de especificação. Os intervalos vêm de
1.000 simulações (incerteza da tendência e do ruído).

Pontos de mudança da tendência: no padrão do Prophet, 25 pontos nos primeiros 80% do treino.
Com um treino longo, o último fica anos antes da origem. Nos experimentos _tendenciaN
(TENDENCIA_DIAS = N), eles vão até N dias antes da origem, qualquer que seja o tamanho do treino.
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from configuracao import TENDENCIA_DIAS
from modelos.comum import colunas_variaveis, datas_futuras, quadro

logging.getLogger("cmdstanpy").disabled = True
logging.getLogger("prophet").setLevel(logging.ERROR)
from prophet import Prophet  # noqa: E402

MODELOS = ["Prophet"]


def especificar(alvo, y) -> dict:
    return {"sazonalidade_semanal": bool(alvo.janela % 7), "sazonalidade_anual": True,
            "tendencia_ate_dias_antes": TENDENCIA_DIAS}


def _alcance_pontos_de_mudanca(treino: pd.DataFrame, spec: dict) -> float:
    """Fração inicial do treino onde ficam os pontos de mudança (changepoint_range)."""
    dias = spec.get("tendencia_ate_dias_antes")
    if dias is None:
        return 0.8
    return float((treino.ds < treino.ds.iloc[-1] - pd.Timedelta(days=dias)).mean())


def prever(alvo, y: pd.Series, spec: dict, passos: int) -> dict[str, pd.DataFrame]:
    futuro = datas_futuras(y, passos)
    X = alvo.regressores(y.index.append(futuro), dia_semana=False)
    cols = colunas_variaveis(X, y)
    treino = pd.DataFrame({"ds": y.index, "y": y.values}).join(X.loc[y.index, cols].reset_index(drop=True))
    treino = treino.dropna(subset=["y"])
    m = Prophet(yearly_seasonality=spec["sazonalidade_anual"], weekly_seasonality=spec["sazonalidade_semanal"],
                daily_seasonality=False, uncertainty_samples=1000,
                changepoint_range=_alcance_pontos_de_mudanca(treino, spec))
    for c in cols:
        m.add_regressor(c)
    m.fit(treino)
    fut = pd.DataFrame({"ds": futuro}).join(X.loc[futuro, cols].reset_index(drop=True))
    np.random.seed(0)
    previsto = m.predict(fut)["yhat"].values
    amostras = m.predictive_samples(fut)["yhat"]
    q = np.quantile(amostras, [0.10, 0.90, 0.025, 0.975], axis=1)
    return {MODELOS[0]: quadro(futuro, previsto, q[0], q[1], q[2], q[3])}
