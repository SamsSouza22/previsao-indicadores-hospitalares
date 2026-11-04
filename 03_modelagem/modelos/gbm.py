"""
Gradient boosting com árvores de decisão (LightGBM; Ke et al., 2017), o modelo de aprendizado de
máquina do teste. É a família que venceu a competição M5 de previsão (Makridakis et al., 2022).

Um só modelo para todos os horizontes avaliados, com o horizonte h como variável (na classificação
de Ben Taieb et al., 2012, a estratégia direta usaria um modelo por horizonte). Cada linha de
treino é um par (dia s, horizonte h) do histórico, com as variáveis conhecidas no dia s e o valor
observado em s + h. Só entram pares com s + h até a origem.

O alvo é o desvio em relação ao nível recente, y(s + h) - média dos 28 dias até s. Árvores
não extrapolam: prevendo o valor bruto, o modelo nunca passaria do maior nível já visto no
treino, e as séries mudam de patamar (ANALISE_PERIODO_TREINO.md). A previsão volta à escala
original somando a média dos 28 dias até a origem.

Variáveis:
  h                                horizonte (dias)
  ultimo, media_7, media_91, media_365
                                   último valor e médias de 7, 91 e 365 dias até s, menos a
                                   média de 28 dias (nível e tendência recentes)
  mesmo_dia_semana                 valor no último dia até s com o mesmo dia da semana da data
                                   prevista, menos a média de 28 dias
  ano_anterior                     média de 7 dias em torno da mesma data do ano anterior
                                   (52 semanas antes; 104 se ainda não observada em s), idem
  dia_semana, dia_ano              da data prevista
  feriado, vespera, pos_feriado, fim_ano, covid (+ calendário ampliado)
                                   da data prevista; nos alvos de janela, a média da janela

Intervalos: regressão quantílica, um modelo por quantil (2,5%, 10%, 50%, 90% e 97,5%), com
calibração conformal (regressão quantílica conformalizada, CQR; Romano, Patterson & Candès, 2019).
Sem ela, os intervalos saem estreitos demais: as árvores se ajustam ao treino, e os quantis do
treino subestimam a incerteza fora dele (em 2025, o de 95% cobria de 77% a 89% dos dias em
metade das séries). O previsto é a mediana. Quantis que se cruzam são reordenados.

Especificação, escolhida uma vez com os dados do treino da especificação (sem a validação):
  - hiperparâmetros fixos (PARAMETROS);
  - número de árvores por parada antecipada no último ano;
  - correção conformal de cada intervalo e horizonte, no mesmo último ano (_calibrar).
"""
from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd

from configuracao import LGB_PARAMETROS
from modelos.comum import datas_futuras, quadro

MODELOS = ["LightGBM"]
QUANTIS = (0.10, 0.90, 0.025, 0.975)     # mesma ordem de li80, ls80, li95, ls95
NIVEIS_QUANTIS = {"80": (0.10, 0.90), "95": (0.025, 0.975)}
# LGB_PARAMETROS só tem valores nas variantes do teste de sensibilidade (configuracao.LGB_VARIANTES)
PARAMETROS = {**dict(objective="quantile", learning_rate=0.05, num_leaves=31, min_data_in_leaf=40, bagging_fraction=0.8,
                     bagging_freq=1, feature_fraction=0.8, lambda_l2=1.0, num_threads=1, seed=0, verbose=-1),
              **LGB_PARAMETROS}
ARVORES_MAX, PACIENCIA = 1000, 50
# Calibração conformal: 4 cortes trimestrais no último ano; cada corte prevê os 91 dias seguintes
DOBRAS, DIAS_DOBRA, MINIMO_CALIBRACAO = 4, 91, 50
CALENDARIO = ["feriado", "vespera", "pos_feriado", "fim_ano", "covid"]


def _variaveis(alvo, y: pd.Series, horizontes, s_pos: np.ndarray) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """Variáveis dos pares (s, h), com s nas posições s_pos de y (série diária, sem buracos no
    índice). Devolve as variáveis, o nível de cada linha (média de 28 dias até s) e a posição da
    data prevista, que pode passar do fim de y (previsão)."""
    v = y.to_numpy(float)
    nivel = y.rolling(28, min_periods=7).mean().to_numpy()
    medias = {w: y.rolling(w, min_periods=max(3, w // 4)).mean().to_numpy() for w in (7, 91, 365)}
    em_torno = y.rolling(7, center=True, min_periods=4).mean().to_numpy()
    datas = pd.date_range(y.index[0], periods=len(y) + max(horizontes), freq="D")
    cal = alvo.regressores(datas, dia_semana=False)
    partes = []
    for h in horizontes:
        alvo_pos = s_pos + h
        semana = s_pos + h - 7 * int(np.ceil(h / 7))
        defasagem = 364 if h <= 361 else 728
        ano = s_pos + h - defasagem
        parte = pd.DataFrame({
            "h": h,
            "ultimo": v[s_pos] - nivel[s_pos],
            **{f"media_{w}": medias[w][s_pos] - nivel[s_pos] for w in (7, 91, 365)},
            "mesmo_dia_semana": np.where(semana >= 0, v[np.clip(semana, 0, None)], np.nan) - nivel[s_pos],
            "ano_anterior": np.where(ano >= 0, em_torno[np.clip(ano, 0, None)], np.nan) - nivel[s_pos],
            "dia_semana": datas[alvo_pos].dayofweek,
            "dia_ano": datas[alvo_pos].dayofyear,
        })
        parte[cal.columns] = cal.to_numpy()[alvo_pos]
        partes.append(parte.assign(_nivel=nivel[s_pos], _alvo_pos=alvo_pos))
    X = pd.concat(partes, ignore_index=True)
    return X.drop(columns=["_nivel", "_alvo_pos"]), X["_nivel"].to_numpy(), X["_alvo_pos"].to_numpy()


def _treino(alvo, y: pd.Series, horizontes) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """Pares (s, h) com s + h até o fim de y e valor observado em s + h. O alvo é o desvio em
    relação ao nível de s. Devolve também a posição da data prevista (para separar a validação)."""
    X, nivel, alvo_pos = _variaveis(alvo, y, horizontes, np.arange(len(y)))
    v = y.to_numpy(float)
    dentro = alvo_pos < len(y)
    z = np.full(len(X), np.nan)
    z[dentro] = v[alvo_pos[dentro]] - nivel[dentro]
    ok = ~np.isnan(z)
    return X[ok].reset_index(drop=True), z[ok], alvo_pos[ok]


def _ajustar(X: pd.DataFrame, z: np.ndarray, quantil: float, arvores: int) -> lgb.Booster:
    return lgb.train({**PARAMETROS, "alpha": quantil}, lgb.Dataset(X, z), num_boost_round=arvores)


def _calibrar(X: pd.DataFrame, z: np.ndarray, alvo_pos: np.ndarray, horizontes, n_dias: int,
              arvores: int) -> dict[str, dict[str, float]]:
    """Correção conformal (CQR). Em DOBRAS cortes trimestrais no último ano, os modelos dos
    quantis são treinados com as datas previstas até o corte e preveem os pares cujo dia s fica
    nos DIAS_DOBRA dias seguintes (fora do treino, como numa origem). O escore de cada par é quanto
    o valor observado fica fora do intervalo (negativo se dentro): max(li - z, z - ls). A correção
    de cada nível e horizonte é o quantil nível × (1 + 1/n) dos n escores; ela é somada aos dois
    lados do intervalo (negativa, estreita o intervalo). Horizonte com menos de MINIMO_CALIBRACAO
    pares (só os de mais de ~300 dias) fica com a correção do horizonte anterior."""
    h = X["h"].to_numpy()
    s = alvo_pos - h
    escores, hs = {n: [] for n in NIVEIS_QUANTIS}, []
    for i in range(DOBRAS):
        corte = n_dias - (DOBRAS - i) * DIAS_DOBRA
        tr, ca = alvo_pos < corte, (s >= corte) & (s < corte + DIAS_DOBRA)
        if not ca.any():
            continue
        for n, (a, b) in NIVEIS_QUANTIS.items():
            qa, qb = (_ajustar(X[tr], z[tr], q, arvores).predict(X[ca]) for q in (a, b))
            escores[n].append(np.maximum(np.minimum(qa, qb) - z[ca], z[ca] - np.maximum(qa, qb)))
        hs.append(h[ca])
    hs = np.concatenate(hs) if hs else np.array([])
    correcao = {}
    for n in NIVEIS_QUANTIS:
        e_n = np.concatenate(escores[n]) if escores[n] else np.array([])
        anterior, correcao[n] = 0.0, {}
        for hh in sorted(horizontes):
            e = e_n[hs == hh]
            if len(e) >= MINIMO_CALIBRACAO:
                anterior = float(np.quantile(e, min(1.0, int(n) / 100 * (1 + 1 / len(e))), method="higher"))
            correcao[n][str(hh)] = anterior
    return correcao


def especificar(alvo, y: pd.Series) -> dict:
    """Número de árvores por parada antecipada: treino com as datas previstas até um ano antes
    do fim de y, validação no último ano (perda quantílica da mediana, proporcional ao erro
    absoluto). Depois, a correção conformal dos intervalos, no mesmo último ano."""
    X, z, alvo_pos = _treino(alvo, y, alvo.horizontes)
    corte = len(y) - 365
    tr, va = alvo_pos < corte, alvo_pos >= corte
    m = lgb.train({**PARAMETROS, "alpha": 0.5}, lgb.Dataset(X[tr], z[tr]), num_boost_round=ARVORES_MAX,
                  valid_sets=[lgb.Dataset(X[va], z[va])], callbacks=[lgb.early_stopping(PACIENCIA, verbose=False)])
    arvores = int(max(PACIENCIA, m.best_iteration or ARVORES_MAX))
    return {"arvores": arvores, "correcao_conformal": _calibrar(X, z, alvo_pos, alvo.horizontes, len(y), arvores),
            "variaveis": list(X.columns), "linhas_treino": int(tr.sum())}


def prever(alvo, y: pd.Series, spec: dict, passos: int) -> dict[str, pd.DataFrame]:
    """Previsões só nos horizontes avaliados do alvo; os outros dias ficam vazios."""
    futuro = datas_futuras(y, passos)
    X, z, _ = _treino(alvo, y, alvo.horizontes)
    Xo, nivel, alvo_pos = _variaveis(alvo, y, alvo.horizontes, np.array([len(y) - 1]))
    q = np.column_stack([_ajustar(X, z, a, spec["arvores"]).predict(Xo) for a in (0.5, *QUANTIS)])
    # ordenados: 2,5% ≤ 10% ≤ 50% ≤ 90% ≤ 97,5%; depois na ordem de quadro (previsto, li80, ls80, li95, ls95)
    q = np.sort(q, axis=1)[:, [2, 1, 3, 0, 4]] + nivel[:, None]
    # correção conformal; se ela estreita o intervalo, o de 80% ainda contém o previsto e o de 95%, o de 80%
    for n, (i, j) in {"80": (1, 2), "95": (3, 4)}.items():
        c = np.array([spec["correcao_conformal"][n][str(h)] for h in Xo["h"]])
        q[:, i] -= c
        q[:, j] += c
    q[:, 1], q[:, 2] = np.minimum(q[:, 1], q[:, 0]), np.maximum(q[:, 2], q[:, 0])
    q[:, 3], q[:, 4] = np.minimum(q[:, 3], q[:, 1]), np.maximum(q[:, 4], q[:, 2])
    out = quadro(futuro, np.nan)
    linhas = futuro[alvo_pos - len(y)]
    out.loc[linhas, ["previsto", "li80", "ls80", "li95", "ls95"]] = q
    return {MODELOS[0]: out}
