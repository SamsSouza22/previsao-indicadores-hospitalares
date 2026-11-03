"""
Previsões de referência (FPP3, seção 5.2). Não são candidatas: servem de patamar mínimo,
que os modelos precisam superar, e de base para a MASE.

  Ingênuo          último valor observado na origem. No TMP de k dias, é o TMP dos k dias
                   até a origem.
  Ingênuo sazonal  só na TOH: valor do mesmo dia da semana na última semana observada.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from modelos.comum import datas_futuras, quadro

MODELOS = ["Ingênuo", "Ingênuo sazonal"]


def especificar(alvo, y) -> dict:
    return {}


def prever(alvo, y: pd.Series, spec: dict, passos: int) -> dict[str, pd.DataFrame]:
    datas = datas_futuras(y, passos)
    out = {"Ingênuo": quadro(datas, y.dropna().iloc[-1])}
    if alvo.janela == 1:
        cheio = y.ffill()
        semanas = np.ceil(np.arange(1, passos + 1) / 7).astype(int)
        valores = [cheio.get(d - pd.Timedelta(days=7 * s), np.nan) for d, s in zip(datas, semanas)]
        out["Ingênuo sazonal"] = quadro(datas, valores)
    return out
