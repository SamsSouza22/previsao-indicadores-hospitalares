"""Funções usadas por mais de um modelo."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import kpss


def datas_futuras(y: pd.Series, passos: int) -> pd.DatetimeIndex:
    return pd.date_range(y.index[-1] + pd.Timedelta(days=1), periods=passos, freq="D")


def ndiffs(y: pd.Series, alpha: float = 0.05, max_d: int = 1) -> int:
    """Número de diferenças até o KPSS não rejeitar a estacionariedade (como forecast::ndiffs)."""
    x = y.dropna()
    for d in range(max_d + 1):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            p = kpss(x, regression="c", nlags="auto")[1]
        if p > alpha:
            return d
        x = x.diff().dropna()
    return max_d


def colunas_variaveis(X: pd.DataFrame, y: pd.Series) -> list[str]:
    """Regressores que variam nos dias observados do treino (ex.: Covid some das janelas de treino
    depois de 2024 e quando a pandemia é retirada do treino; dia da semana é constante em
    janelas de 7, 14 e 28 dias)."""
    X = X.loc[y.dropna().index]
    return [c for c in X.columns if X[c].std() > 1e-9]


def quadro(datas, previsto, li80=np.nan, ls80=np.nan, li95=np.nan, ls95=np.nan) -> pd.DataFrame:
    return pd.DataFrame({"previsto": previsto, "li80": li80, "ls80": ls80, "li95": li95, "ls95": ls95},
                        index=datas)
