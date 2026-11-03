"""
Avaliação do teste: métricas de cada modelo, em cada alvo e horizonte, e comparação por hospital.

Métricas (FPP3, seções 5.8 e 5.9):
  MAE, RMSE            na unidade do indicador (p.p. ou dias)
  MASE                 MAE / erro médio do ingênuo sazonal no treino anterior ao teste
                       (TOH: mesmo dia da semana anterior; TMP de k dias: janela anterior de k dias).
                       Abaixo de 1 = melhor que essa referência; permite comparar séries diferentes.
  erro relativo        MAE / média do valor observado (%)
  vs. ingênuo          redução do MAE em relação ao ingênuo no mesmo teste (%)
  cobertura 80/95      % dos valores observados dentro do intervalo de 80% / 95%
  Winkler 80/95        largura do intervalo + penalidade quando o valor cai fora (menor = melhor)

Saídas:
  resultados/tabelas/metricas.csv, ranking.csv, resumo_por_serie.csv   (não versionadas)
  resultados/figuras/*.png

Uso (a partir da raiz do repositório, depois de rodar_teste.py; padrão: historico_completo):
  python 03_modelagem/avaliar.py
  python 03_modelagem/avaliar.py --experimento janela_3_anos
"""
from __future__ import annotations

import os
import sys

if "--experimento" in sys.argv:          # antes de importar a configuração
    os.environ["TCC_EXPERIMENTO"] = sys.argv[sys.argv.index("--experimento") + 1]

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from configuracao import (EXPERIMENTO, FIGURAS, HORIZONTES_TOH, HOSPITAIS, JANELA_ESCALA_MASE, JANELAS_TMP,
                          PREVISOES, RAIZ, TABELAS, TESTE_INI)
from dados import alvos

sys.path.insert(0, str(RAIZ / "02_analise"))
from analise_series import TINTA, TINTA_2, estilo  # noqa: E402  (mesmo estilo das figuras da análise)

MODELOS = ["Regressão harmônica dinâmica", "MSTL + ETS", "MSTL + ARIMA", "Prophet", "LightGBM"]
REFERENCIAS = ["Ingênuo", "Ingênuo sazonal"]
# Paleta categórica (mesma ordem e cores das figuras da análise; validada para daltonismo).
# Amarelo e verde-água têm contraste baixo com o fundo: cada modelo tem também um marcador próprio.
# O magenta do LightGBM fica a 19 (OKLab × 100) das outras cores e a pelo menos 12,7 com daltonismo.
COR = {"Regressão harmônica dinâmica": "#2a78d6", "MSTL + ETS": "#eb6834", "MSTL + ARIMA": "#1baf7a",
       "Prophet": "#eda100", "LightGBM": "#b0417e", "Ingênuo": TINTA_2, "Ingênuo sazonal": TINTA_2}
MARCADOR = {"Regressão harmônica dinâmica": "o", "MSTL + ETS": "s", "MSTL + ARIMA": "^", "Prophet": "D",
            "LightGBM": "v", "Ingênuo": "x", "Ingênuo sazonal": "+"}
TRACO = {"Ingênuo": "--", "Ingênuo sazonal": ":"}
ABREV = {"Regressão harmônica dinâmica": "DHR"}


def carregar() -> pd.DataFrame:
    arqs = sorted(PREVISOES.glob("*.csv"))
    if not arqs:
        raise SystemExit("Nenhuma previsão em resultados/previsoes. Rode rodar_teste.py antes.")
    return pd.concat((pd.read_csv(a, parse_dates=["origem", "data"]) for a in arqs), ignore_index=True)


def escalas_mase() -> dict[str, float]:
    """Erro médio do ingênuo sazonal nos 3 anos anteriores ao teste."""
    ini = TESTE_INI - pd.Timedelta(days=JANELA_ESCALA_MASE)
    fim = TESTE_INI - pd.Timedelta(days=1)
    esc = {}
    for a in alvos():
        y = a.y.loc[ini:fim]
        lag = 7 if a.janela == 1 else a.janela
        esc[a.nome] = (y - a.y.shift(lag).loc[ini:fim]).abs().mean()
    return esc


def winkler(real, li, ls, nivel):
    alfa = 1 - nivel / 100
    return (ls - li) + (2 / alfa) * ((li - real).clip(lower=0) + (real - ls).clip(lower=0))


def conjunto_comum(p: pd.DataFrame) -> pd.DataFrame:
    """Mantém só as previsões (alvo, origem, horizonte) em que TODOS os modelos candidatos
    rodados no experimento têm previsão e há valor observado. Assim, uma origem em que um modelo
    falhou não deixa os outros serem avaliados em datas diferentes."""
    p = p.dropna(subset=["real"])
    chave = ["alvo", "origem", "horizonte"]
    cand = p[p.modelo.isin(MODELOS)].dropna(subset=["previsto"])
    completos = cand.groupby(chave).modelo.nunique()
    completos = completos[completos == cand.modelo.nunique()].index
    return p.set_index(chave).loc[lambda d: d.index.isin(completos)].reset_index().dropna(subset=["previsto"])


def metricas(p: pd.DataFrame) -> pd.DataFrame:
    esc = escalas_mase()
    p = conjunto_comum(p)
    linhas = []
    for (alvo, modelo, h), g in p.groupby(["alvo", "modelo", "horizonte"]):
        e = g.previsto - g.real
        tem_int = g.li80.notna().all()
        linhas.append({
            "alvo": alvo, "hospital": g.hospital.iloc[0], "indicador": g.indicador.iloc[0],
            "janela": g.janela.iloc[0], "modelo": modelo, "horizonte": h, "n": len(g),
            "mae": e.abs().mean(), "rmse": np.sqrt((e ** 2).mean()), "mase": e.abs().mean() / esc[alvo],
            "erro_relativo_%": 100 * e.abs().mean() / g.real.mean(),
            "cobertura_80_%": 100 * g.real.between(g.li80, g.ls80).mean() if tem_int else np.nan,
            "cobertura_95_%": 100 * g.real.between(g.li95, g.ls95).mean() if tem_int else np.nan,
            "winkler_80": winkler(g.real, g.li80, g.ls80, 80).mean() if tem_int else np.nan,
            "winkler_95": winkler(g.real, g.li95, g.ls95, 95).mean() if tem_int else np.nan,
        })
    m = pd.DataFrame(linhas)
    ing = m.loc[m.modelo == "Ingênuo", ["alvo", "horizonte", "mae"]].rename(columns={"mae": "mae_ingenuo"})
    m = m.merge(ing, on=["alvo", "horizonte"], how="left")
    m["vs_ingenuo_%"] = 100 * (1 - m.mae / m.mae_ingenuo)
    return m.drop(columns="mae_ingenuo")


def ranking(m: pd.DataFrame) -> pd.DataFrame:
    r = m[m.modelo.isin(MODELOS)].copy()
    r["posicao"] = r.groupby(["alvo", "horizonte"]).mase.rank(method="min").astype(int)
    return r.sort_values(["hospital", "indicador", "janela", "horizonte", "posicao"])


def resumo(m: pd.DataFrame) -> pd.DataFrame:
    """Por hospital e indicador: média de cada métrica nos horizontes (TOH) ou janelas (TMP)
    e quantos horizontes cada modelo venceu pela MASE."""
    r = ranking(m)
    vit = r[r.posicao == 1].groupby(["hospital", "indicador", "modelo"]).size().rename("horizontes_vencidos")
    s = (m.groupby(["hospital", "indicador", "modelo"])
         [["mase", "erro_relativo_%", "vs_ingenuo_%", "cobertura_80_%", "cobertura_95_%", "winkler_95"]]
         .mean().join(vit).reset_index())
    s["horizontes_vencidos"] = s.horizontes_vencidos.fillna(0).astype(int)
    ordem_h = {h: i for i, h in enumerate(HOSPITAIS)}
    return s.sort_values(["hospital", "indicador", "mase"], key=lambda c: c.map(ordem_h) if c.name == "hospital" else c)


# =============================== FIGURAS ===============================
def _linhas_horizonte(ax, m, alvo_filtro, horizontes, eixo):
    for modelo in MODELOS + REFERENCIAS:
        g = m[alvo_filtro & (m.modelo == modelo)].set_index(eixo).reindex(horizontes)
        if g.mase.isna().all():
            continue
        ref = modelo in REFERENCIAS
        ax.plot(range(len(horizontes)), g.mase, TRACO.get(modelo, "-"), color=COR[modelo],
                marker=MARCADOR[modelo], ms=6 if not ref else 7, mew=1.4 if ref else 1,
                mec=COR[modelo] if ref else "white", lw=2 if not ref else 1.2, label=modelo)
    ax.axhline(1, color=TINTA_2, lw=0.8)
    ax.set_xticks(range(len(horizontes)), [str(h) for h in horizontes])


def fig_mase(m: pd.DataFrame):
    for ind, horizontes, nome, xlabel in [("TOH", HORIZONTES_TOH, "01_mase_toh.png", "horizonte (dias à frente)"),
                                          ("TMP", JANELAS_TMP, "02_mase_tmp.png", "janela prevista (próximos k dias)")]:
        fig, axes = plt.subplots(1, 3, figsize=(12, 3.9), sharey=True)
        for ax, h in zip(axes, HOSPITAIS):
            filtro = (m.hospital == h) & (m.indicador == ind)
            eixo = "horizonte"
            _linhas_horizonte(ax, m, filtro, horizontes, eixo)
            ax.set_title(f"{h} — {ind}")
            ax.set_xlabel(xlabel, fontsize=8)
        axes[0].set_ylabel("MASE (menor = melhor)")
        alcas, rot = axes[0].get_legend_handles_labels()
        fig.legend(alcas, rot, loc="upper center", ncol=6, fontsize=8, bbox_to_anchor=(0.5, 1.08))
        fig.text(0.01, -0.03, "MASE = erro médio do modelo / erro médio do ingênuo sazonal no treino. "
                 "Linha em 1: desempenho dessa referência.", fontsize=7.5, color=TINTA_2)
        fig.tight_layout()
        fig.savefig(FIGURAS / nome)
        plt.close(fig)


def fig_cobertura(m: pd.DataFrame):
    """Cobertura média do intervalo de 95% por modelo (deveria ficar perto de 95%)."""
    c = m[m.modelo.isin(MODELOS)].groupby(["indicador", "hospital", "modelo"])[["cobertura_80_%", "cobertura_95_%"]].mean()
    presentes = [x for x in MODELOS if x in set(m.modelo)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.4), sharex=True)
    for ax, ind in zip(axes, ["TOH", "TMP"]):
        for k, modelo in enumerate(presentes):
            y = np.arange(len(HOSPITAIS)) + (k - (len(presentes) - 1) / 2) * 0.16
            v = [c.loc[(ind, h, modelo), "cobertura_95_%"] for h in HOSPITAIS]
            v80 = [c.loc[(ind, h, modelo), "cobertura_80_%"] for h in HOSPITAIS]
            ax.plot(v, y, MARCADOR[modelo], color=COR[modelo], ms=7, mec="white", mew=1, label=modelo)
            ax.plot(v80, y, MARCADOR[modelo], color=COR[modelo], ms=7, mfc="white", mew=1.4)
        for nivel in (80, 95):
            ax.axvline(nivel, color=TINTA_2, lw=0.8, ls="--")
        ax.set_yticks(range(len(HOSPITAIS)), HOSPITAIS)
        ax.invert_yaxis()
        ax.grid(axis="y", visible=False)
        ax.set_title(f"{ind}: cobertura dos intervalos (%)")
    alcas, rot = axes[0].get_legend_handles_labels()
    fig.legend(alcas, rot, loc="upper center", ncol=len(presentes), fontsize=8, bbox_to_anchor=(0.5, 1.08))
    fig.text(0.01, -0.04, "Marcador cheio: intervalo de 95%. Marcador vazado: intervalo de 80%. "
             "O ideal é ficar sobre a linha tracejada do nível correspondente (média dos horizontes).",
             fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIGURAS / "03_cobertura_intervalos.png")
    plt.close(fig)


def fig_exemplo(p: pd.DataFrame, s: pd.DataFrame):
    """Valor observado e previsão do melhor modelo de cada série, 7 dias à frente, com intervalo de 80%."""
    fig, axes = plt.subplots(2, 3, figsize=(12, 6), sharex=True)
    for i, (ind, alvo_suf) in enumerate([("TOH", ""), ("TMP", "_TMP_7d")]):
        for j, h in enumerate(HOSPITAIS):
            ax = axes[i, j]
            nome = f"{h}_TOH" if ind == "TOH" else f"{h}{alvo_suf}"
            melhor = s[(s.hospital == h) & (s.indicador == ind) & s.modelo.isin(MODELOS)].iloc[0].modelo
            g = p[(p.alvo == nome) & (p.modelo == melhor) & (p.horizonte == 7)].sort_values("data")
            ax.fill_between(g.data, g.li80, g.ls80, color=COR[melhor], alpha=0.2, lw=0)
            ax.plot(g.data, g.real, color=TINTA, lw=1.1, label="observado")
            ax.plot(g.data, g.previsto, color=COR[melhor], lw=1.4, marker=MARCADOR[melhor], ms=3, label="previsto")
            ax.set_title(f"{h} — {'TOH do dia (%)' if ind == 'TOH' else 'TMP dos 7 dias (dias)'}\n"
                         f"melhor: {melhor}", fontsize=9)
            ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%y"))
    axes[0, 0].legend(loc="lower left", fontsize=7.5)
    fig.text(0.01, -0.01, "Previsões feitas 7 dias antes, a cada origem do teste (a cada 6 dias). "
             "Faixa: intervalo de 80%. Melhor modelo = menor MASE médio da série.", fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIGURAS / "04_previsoes_melhor_modelo.png")
    plt.close(fig)


def main():
    TABELAS.mkdir(parents=True, exist_ok=True)
    FIGURAS.mkdir(parents=True, exist_ok=True)
    estilo()
    p = carregar()
    m = metricas(p)
    r = ranking(m)
    s = resumo(m)
    m.to_csv(TABELAS / "metricas.csv", index=False)
    r.to_csv(TABELAS / "ranking.csv", index=False)
    s.to_csv(TABELAS / "resumo_por_serie.csv", index=False)
    fig_mase(m)
    fig_cobertura(m)
    fig_exemplo(p, s)

    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    pd.set_option("display.max_rows", 500)
    f = lambda v: f"{v:.3f}"
    cols = ["alvo", "horizonte", "modelo", "n", "mae", "mase", "erro_relativo_%", "vs_ingenuo_%",
            "cobertura_80_%", "cobertura_95_%", "winkler_95"]
    print("=== Métricas por alvo, horizonte e modelo ===")
    print(m.sort_values(["hospital", "indicador", "janela", "horizonte", "mase"])[cols].to_string(index=False, float_format=f))
    print("\n=== Resumo por série (média dos horizontes) ===")
    print(s.to_string(index=False, float_format=f))
    print(f"\nExperimento {EXPERIMENTO}\nTabelas em {TABELAS}\nFiguras em {FIGURAS}")


if __name__ == "__main__":
    main()
