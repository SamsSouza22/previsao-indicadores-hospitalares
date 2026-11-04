"""
Validação com origem móvel (FPP3, seção 5.10) de UM modelo em UM alvo.

Em cada origem t (a partir da véspera de TESTE_INI até dez/2025, a cada PASSO_ORIGENS dias):
  1. treino = os JANELA_TREINO dias até t, ou todo o histórico até t (nenhum dado posterior a t é usado);
  2. o modelo é reajustado e prevê os dias seguintes;
  3. guarda-se a previsão de cada horizonte h, com o valor observado em t + h.

A especificação do modelo (ordem do ARIMA, termos de Fourier, tipo de ETS) é escolhida uma
única vez, com a janela de treino da primeira origem, ou seja, só com dados anteriores ao teste.
"""
from __future__ import annotations

import time
import warnings

import numpy as np
import pandas as pd

from configuracao import (INICIO_TREINO, JANELA_TREINO, PANDEMIA_FIM, PANDEMIA_INI, SEM_PANDEMIA, TESTE_FIM,
                          TESTE_FINAL_MOVEL, TESTE_INI, origens)


def treino(alvo, origem: pd.Timestamp) -> pd.Series:
    """Os JANELA_TREINO dias até a origem, ou o histórico desde INICIO_TREINO (ou desde o começo
    da série). Em SEM_PANDEMIA, os dias da pandemia ficam como dias sem registro."""
    if JANELA_TREINO is not None:
        ini = origem - pd.Timedelta(days=JANELA_TREINO - 1)
    else:
        ini = alvo.y.first_valid_index()
        if INICIO_TREINO is not None:
            ini = max(ini, INICIO_TREINO)
    y = alvo.y.loc[ini:origem].asfreq("D")
    if SEM_PANDEMIA:
        y = y.mask((y.index >= PANDEMIA_INI) & (y.index <= PANDEMIA_FIM))
    return y


def executar(alvo, modulo) -> tuple[pd.DataFrame, dict]:
    warnings.simplefilter("ignore")
    t0 = time.time()
    spec = modulo.especificar(alvo, treino(alvo, TESTE_INI - pd.Timedelta(days=1)))
    passos = max(alvo.horizontes)
    lista = origens()
    if TESTE_FINAL_MOVEL:   # só as origens antes do último dado observado da série (o SIH vai até abr/2026)
        lista = lista[lista < alvo.y.last_valid_index()]
    linhas, falhas = [], []
    for o in lista:
        try:
            prev = modulo.prever(alvo, treino(alvo, o), spec, passos)
        except Exception as e:  # noqa: BLE001  (registra e segue para a próxima origem)
            falhas.append(f"{o:%Y-%m-%d}: {type(e).__name__}: {e}")
            continue
        for modelo, df in prev.items():
            for h in alvo.horizontes:
                data = o + pd.Timedelta(days=h)
                if data > TESTE_FIM:
                    continue
                r = df.loc[data]
                linhas.append({"alvo": alvo.nome, "hospital": alvo.hospital, "indicador": alvo.indicador,
                               "janela": alvo.janela, "modelo": modelo, "origem": o, "horizonte": h,
                               "data": data, "real": alvo.y.get(data, np.nan), **r.to_dict()})
    spec = {**spec, "segundos": round(time.time() - t0, 1), "origens": len(lista), "falhas": falhas}
    return pd.DataFrame(linhas), spec
