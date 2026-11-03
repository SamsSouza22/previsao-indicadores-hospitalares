"""
Regressão harmônica dinâmica (FPP3, seções 10.5 e 12.1): regressão com erros ARIMA.

  y_t = β · x_t + η_t,   η_t ~ ARIMA(p, d, q)

Regressores x_t:
  - dia da semana (6 variáveis indicadoras; segunda é a referência);
  - sazonalidade anual por K pares de termos de Fourier (seno e cosseno, período 365,25);
  - feriado, véspera, dia seguinte, 24 a 31/12 e período Covid.
Nos alvos de janela (TMP de k dias), cada regressor é a média das k datas da janela.

Especificação (escolhida uma vez, com o treino anterior ao teste):
  d pelo KPSS (ou fixo em D_FIXO nos experimentos _d1); K entre FOURIER_K pelo AICc com erros
  ARIMA(1, d, 1); depois p e q pelo AICc.
Em cada origem, os parâmetros são reestimados com a janela de treino da origem.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from configuracao import D_FIXO
from modelos.comum import colunas_variaveis, datas_futuras, ndiffs, quadro

MODELOS = ["Regressão harmônica dinâmica"]
FOURIER_K = (2, 4, 6, 8)
P_MAX, Q_MAX = 3, 2


def _ajustar(y: pd.Series, X: pd.DataFrame, p: int, d: int, q: int, metodo: str = "lbfgs"):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        modelo = SARIMAX(y, exog=X, order=(p, d, q), trend="c" if d == 0 else "n")
        return modelo.fit(disp=False, maxiter=200 if metodo == "lbfgs" else 2000, method=metodo)


def _x(alvo, idx, K):
    return alvo.regressores(idx, fourier_k=K)


def especificar(alvo, y: pd.Series) -> dict:
    d = ndiffs(y) if D_FIXO is None else D_FIXO
    aicc = {}
    for K in FOURIER_K:
        X = _x(alvo, y.index, K)
        aicc[K] = _ajustar(y, X[colunas_variaveis(X, y)], 1, d, 1).aicc
    K = min(aicc, key=aicc.get)
    X = _x(alvo, y.index, K)
    X = X[colunas_variaveis(X, y)]
    ordens = {}
    for p in range(P_MAX + 1):
        for q in range(Q_MAX + 1):
            try:
                ordens[(p, q)] = _ajustar(y, X, p, d, q).aicc
            except Exception:  # noqa: BLE001  (combinação que não converge fica de fora)
                continue
    p, q = min(ordens, key=ordens.get)
    return {"p": p, "d": d, "q": q, "K": K, "aicc_por_K": {str(k): round(v, 1) for k, v in aicc.items()}}


def prever(alvo, y: pd.Series, spec: dict, passos: int) -> dict[str, pd.DataFrame]:
    """Nos alvos de janela, o otimizador às vezes não converge e devolve uma previsão absurda
    sem intervalo (variância não definida). Nesse caso, o ajuste é refeito com outro otimizador
    (Powell); se ainda assim falhar, a origem é registrada como falha."""
    futuro = datas_futuras(y, passos)
    X = _x(alvo, y.index.append(futuro), spec["K"])
    cols = colunas_variaveis(X, y)
    for metodo in ("lbfgs", "powell"):
        try:
            res = _ajustar(y, X.loc[y.index, cols], spec["p"], spec["d"], spec["q"], metodo)
        except np.linalg.LinAlgError:
            continue
        f = res.get_forecast(passos, exog=X.loc[futuro, cols])
        i80, i95 = f.conf_int(alpha=0.20).values, f.conf_int(alpha=0.05).values
        if res.mle_retvals.get("converged", True) and np.isfinite(i95).all():
            return {MODELOS[0]: quadro(futuro, f.predicted_mean.values, i80[:, 0], i80[:, 1], i95[:, 0], i95[:, 1])}
    raise RuntimeError("ajuste não convergiu com lbfgs nem com powell")
