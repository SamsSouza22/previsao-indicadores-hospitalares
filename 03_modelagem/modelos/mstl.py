"""
MSTL + ETS e MSTL + ARIMA (FPP3, seção 12.1: decomposição com vários períodos sazonais).

1. A MSTL (robusta) separa do treino as sazonalidades semanal (período 7) e anual (365).
   Nos alvos de janela de 7, 14 e 28 dias o ciclo semanal some, e só a anual é usada.
2. O componente anual é suavizado: com poucos anos de treino, cada dia do ano é estimado com
   poucos valores, e o componente sai "serrilhado" (repeti-lo injeta ruído na previsão; com
   3 anos de treino, num teste com 31 origens, o erro com 1 dia de antecedência na TOH do
   CISAM caiu de 12,2 para 3,2 p.p.). Ele é substituído pela sua projeção em ANUAL_K pares
   de termos de Fourier; o resto volta para a série dessazonalizada.
3. A série dessazonalizada é prevista por um ETS ou por um ARIMA.
4. A sazonalidade semanal é projetada repetindo a última semana; a anual, pelos termos de
   Fourier nas datas futuras. As duas são somadas à previsão.

Os intervalos vêm do ETS/ARIMA e tratam a sazonalidade como conhecida, como no
decomposition_model do FPP3. Os dias sem registro são interpolados só para a decomposição.

Especificação (uma vez, com o treino anterior ao teste): ETS entre ANN, AAN e AAdN
pelo AICc; ARIMA com d pelo KPSS e p, q pelo AICc. Os parâmetros são reestimados em cada origem.
Se o ARIMA falhar numa origem (erro numérico ou intervalo não finito), o ajuste é refeito com
o otimizador de Powell, como na regressão harmônica dinâmica.
Os dois modelos compartilham a decomposição, por isso ficam no mesmo módulo.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.exponential_smoothing.ets import ETSModel
from statsmodels.tsa.seasonal import MSTL

from dados import calendario
from modelos.comum import datas_futuras, ndiffs, quadro

MODELOS = ["MSTL + ETS", "MSTL + ARIMA"]
ANUAL_K = 4          # pares de Fourier do componente anual suavizado (harmônico mais curto: ~3 meses)
ETS = {"ANN": {"trend": None}, "AAN": {"trend": "add"}, "AAdN": {"trend": "add", "damped_trend": True}}
P_MAX, Q_MAX = 3, 2


def _periodos(alvo) -> tuple[int, ...]:
    return (7, 365) if alvo.janela % 7 else (365,)


def _fourier(idx: pd.DatetimeIndex) -> np.ndarray:
    cols = [f"{f}_ano_{j}" for j in range(1, ANUAL_K + 1) for f in ("sen", "cos")]
    return np.column_stack([calendario().loc[idx, cols].values, np.ones(len(idx))])


def _decompor(alvo, y: pd.Series, passos: int) -> tuple[pd.Series, np.ndarray]:
    """Devolve a série dessazonalizada e a sazonalidade projetada para os próximos `passos` dias."""
    x = y.interpolate(limit_direction="both")
    res = MSTL(x, periods=_periodos(alvo), stl_kwargs={"robust": True}).fit()
    sazonal = res.seasonal if isinstance(res.seasonal, pd.DataFrame) else res.seasonal.to_frame()
    usado = np.zeros(len(x))
    futuro = np.zeros(passos)
    datas = datas_futuras(x, passos)
    for m, col in zip(_periodos(alvo), sazonal.columns):
        if m == 365:
            F = _fourier(x.index)
            coef = np.linalg.lstsq(F, sazonal[col].values, rcond=None)[0]
            usado += F @ coef
            futuro += _fourier(datas) @ coef
        else:
            usado += sazonal[col].values
            futuro += sazonal[col].values[-m:][np.arange(passos) % m]
    return x - usado, futuro


def _ets(aj: pd.Series, tipo: str):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return ETSModel(aj, error="add", **ETS[tipo]).fit(disp=False)


def _arima(aj: pd.Series, p: int, d: int, q: int, metodo: str | None = None):
    kw = {} if metodo is None else {"method_kwargs": {"method": metodo, "maxiter": 2000}}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return ARIMA(aj, order=(p, d, q), trend="c" if d == 0 else "n").fit(**kw)


def especificar(alvo, y: pd.Series) -> dict:
    aj, _ = _decompor(alvo, y, 1)
    ets = {t: _ets(aj, t).aicc for t in ETS}
    d = ndiffs(aj)
    ordens = {}
    for p in range(P_MAX + 1):
        for q in range(Q_MAX + 1):
            try:
                ordens[(p, q)] = _arima(aj, p, d, q).aicc
            except Exception:  # noqa: BLE001
                continue
    p, q = min(ordens, key=ordens.get)
    return {"periodos": list(_periodos(alvo)), "anual_k": ANUAL_K, "ets": min(ets, key=ets.get),
            "aicc_ets": {k: round(v, 1) for k, v in ets.items()}, "p": p, "d": d, "q": q}


def prever(alvo, y: pd.Series, spec: dict, passos: int) -> dict[str, pd.DataFrame]:
    futuro = datas_futuras(y, passos)
    aj, s = _decompor(alvo, y, passos)
    out = {}

    res = _ets(aj, spec["ets"])
    n = len(aj)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pred = res.get_prediction(start=n, end=n + passos - 1)
        f80, f95 = pred.summary_frame(alpha=0.20), pred.summary_frame(alpha=0.05)
    out["MSTL + ETS"] = quadro(futuro, f80["mean"].values + s,
                               f80["pi_lower"].values + s, f80["pi_upper"].values + s,
                               f95["pi_lower"].values + s, f95["pi_upper"].values + s)

    for metodo in (None, "powell"):
        try:
            res = _arima(aj, spec["p"], spec["d"], spec["q"], metodo)
        except np.linalg.LinAlgError:
            continue
        f = res.get_forecast(passos)
        i80, i95 = f.conf_int(alpha=0.20).values, f.conf_int(alpha=0.05).values
        if np.isfinite(i95).all():
            out["MSTL + ARIMA"] = quadro(futuro, f.predicted_mean.values + s, i80[:, 0] + s, i80[:, 1] + s,
                                         i95[:, 0] + s, i95[:, 1] + s)
            return out
    raise RuntimeError("ARIMA falhou com o otimizador padrão e com powell")
