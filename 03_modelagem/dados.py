"""
Alvos de previsão e variáveis de calendário, a partir da base diária consolidada (etapa 1).

Cada alvo é uma série de um hospital, tratada isoladamente:
  <HOSPITAL>_TOH        TOH do dia (%)
  <HOSPITAL>_TMP_<k>d   TMP dos k dias que terminam na data (dias), k em JANELAS_TMP
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd

from configuracao import (BASE, CALENDARIO_AMPLIADO, COVID_FIM, COVID_INI, HORIZONTE_MAX, HORIZONTES_LONGOS,
                          HORIZONTES_TOH, HOSPITAIS, JANELAS_TMP, RAIZ, TESTE_FIM, TESTE_FINAL)

sys.path.insert(0, str(RAIZ / "01_coleta_dados"))
from consolidar_diario import datas_especiais, feriados  # noqa: E402  (mesmas definições da base)

INICIO_CALENDARIO = pd.Timestamp("2007-12-01")
FIM_CALENDARIO = TESTE_FIM + pd.Timedelta(days=HORIZONTE_MAX + 7)   # previsões passam do fim do teste
PERIODO_ANO = 365.25
# Calendário ampliado (ANALISE_PERIODO_TREINO.md, seção 4): datas sem feriado oficial que
# reduzem a ocupação do HUOC e do PROCAPE. As férias de julho ficaram de fora (efeito pequeno).
GRUPOS_EXTRAS = {"carnaval": ["carnaval_semana"],
                 "ponto_facultativo": ["quinta_santa", "corpus_christi", "servidor_publico"],
                 "sao_joao": ["sao_joao"],
                 "inicio_janeiro": ["inicio_janeiro"]}


@lru_cache(maxsize=1)
def calendario() -> pd.DataFrame:
    """Uma linha por dia: dia da semana, feriado, véspera, dia seguinte, fim de ano, Covid,
    termos de Fourier e as datas do calendário ampliado (GRUPOS_EXTRAS).
    O fim de ano (24 a 31/12) tem variável própria; dentro dele, feriado, véspera e dia
    seguinte ficam zerados (como na análise diária)."""
    idx = pd.date_range(INICIO_CALENDARIO, FIM_CALENDARIO, freq="D")
    f = feriados(range(idx.min().year, idx.max().year + 1))
    c = pd.DataFrame(index=idx)
    c["feriado"] = [int(d.date() in f) for d in idx]
    c["vespera"] = ((c.feriado.shift(-1, fill_value=0) == 1) & (c.feriado == 0)).astype(int)
    c["pos_feriado"] = ((c.feriado.shift(1, fill_value=0) == 1) & (c.feriado == 0)).astype(int)
    c["fim_ano"] = ((idx.month == 12) & (idx.day >= 24)).astype(int)
    for v in ["feriado", "vespera", "pos_feriado"]:
        c[v] = c[v].where(c.fim_ano == 0, 0)
    c["covid"] = ((idx >= COVID_INI) & (idx <= COVID_FIM)).astype(int)
    for k, nome in enumerate(["ter", "qua", "qui", "sex", "sab", "dom"], start=1):   # segunda = referência
        c[f"dia_{nome}"] = (idx.dayofweek == k).astype(int)
    t = (idx - pd.Timestamp("2000-01-01")).days.values
    for j in range(1, 11):
        c[f"sen_ano_{j}"] = np.sin(2 * np.pi * j * t / PERIODO_ANO)
        c[f"cos_ano_{j}"] = np.cos(2 * np.pi * j * t / PERIODO_ANO)
    esp = datas_especiais(range(idx.min().year, idx.max().year + 1))
    comum = (c.feriado == 0) & (c.fim_ano == 0)
    for v, grupo in GRUPOS_EXTRAS.items():
        datas = pd.DatetimeIndex([d for g in grupo for d in esp[g]])
        c[v] = (idx.isin(datas) & comum).astype(int)
    return c


@lru_cache(maxsize=16)
def _regressores_janela(janela: int) -> pd.DataFrame:
    """Para alvos de janela, cada variável é a média das k datas da janela
    (ex.: fração de feriados nos 7 dias). Com k = 1, é o próprio calendário."""
    c = calendario().astype(float)
    return c if janela == 1 else c.rolling(janela, min_periods=janela).mean()


@dataclass
class Alvo:
    hospital: str
    indicador: str           # TOH ou TMP
    janela: int              # 1 = valor do dia; k = indicador dos k dias que terminam na data
    y: pd.Series             # série diária completa (NaN nos dias sem registro)
    horizontes: list[int]    # passos à frente avaliados

    @property
    def nome(self) -> str:
        return f"{self.hospital}_{self.indicador}" + ("" if self.janela == 1 else f"_{self.janela}d")

    def regressores(self, idx: pd.DatetimeIndex, fourier_k: int = 0, dia_semana: bool = True,
                    calendario_extra: bool = True) -> pd.DataFrame:
        r = _regressores_janela(self.janela)
        cols = []
        if dia_semana:
            cols += [c for c in r.columns if c.startswith("dia_")]
        cols += [f"{f}_ano_{j}" for j in range(1, fourier_k + 1) for f in ("sen", "cos")]
        if calendario_extra:
            cols += ["feriado", "vespera", "pos_feriado", "fim_ano", "covid"]
            if CALENDARIO_AMPLIADO:
                cols += list(GRUPOS_EXTRAS)
        return r.loc[idx, cols]


@lru_cache(maxsize=1)
def _base() -> pd.DataFrame:
    return pd.read_csv(BASE, parse_dates=["data"])


@lru_cache(maxsize=1)
def _sih_2026() -> pd.DataFrame:
    """Séries de 2026 do SIH (TOH do HUOC e do PROCAPE e TMP dos três hospitais), reservadas para o
    teste final (01_coleta_dados: coleta_sih.py teste_final e consolidar_diario.py --teste-final).
    Só são lidas no teste final."""
    return pd.read_csv(BASE.parent / "series_diarias_teste_final.csv", parse_dates=["data"])


def _toh_cisam_2026() -> pd.Series:
    """TOH diária do CISAM de jan a set/2026 (boletins reservados para o teste final; aba
    CISAM_2026 da base diária). Só é lida no teste final."""
    c = pd.read_excel(BASE.parent / "base_consolidada_diaria.xlsx", sheet_name="CISAM_2026", parse_dates=["data"])
    return c.set_index("data")["TOH (%)"]


@lru_cache(maxsize=1)
def alvos() -> tuple[Alvo, ...]:
    d = _base()
    lista = []
    for h in HOSPITAIS:
        toh = d[d.serie == f"{h}_TOH"].set_index("data").valor
        if TESTE_FINAL:
            toh = pd.concat([toh, _toh_cisam_2026() if h == "CISAM" else
                             _sih_2026()[_sih_2026().serie == f"{h}_TOH"].set_index("data").valor])
        toh = toh.reindex(pd.date_range(toh.index.min(), TESTE_FIM, freq="D"))
        lista.append(Alvo(h, "TOH", 1, toh, list(HORIZONTES_TOH) + HORIZONTES_LONGOS))
        comp = d[d.serie == f"{h}_TMP"].set_index("data")[["numerador", "denominador"]]
        fim_dados = d.data.max()
        if TESTE_FINAL:   # mais os dias de 2026 do SIH, até o último com as altas completas
            t = _sih_2026()
            comp = pd.concat([comp, t[t.serie == f"{h}_TMP"].set_index("data")[["numerador", "denominador"]]])
            fim_dados = t[t.indicador == "TOH"].data.max()
        # dia sem alta = zero altas (o dia existe; só não tem TMP próprio). Depois do fim dos dados,
        # não há dado: a série fica vazia, e não com zero altas.
        comp = comp.reindex(pd.date_range(comp.index.min(), fim_dados, freq="D")).fillna(0)
        for k in JANELAS_TMP:
            s = comp.rolling(k, min_periods=k).sum()
            y = (s.numerador / s.denominador.replace(0, np.nan)).rename(None)
            y = y.reindex(pd.date_range(y.index.min(), TESTE_FIM, freq="D"))
            # no horizonte longo, também a janela de k dias que termina a d dias da origem
            lista.append(Alvo(h, "TMP", k, y, [k] + [d for d in HORIZONTES_LONGOS if d > k]))
    return tuple(lista)


def alvo(nome: str) -> Alvo:
    return next(a for a in alvos() if a.nome == nome)
