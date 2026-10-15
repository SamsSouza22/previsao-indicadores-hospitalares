"""
Análise exploratória das séries mensais de TOH e TMP (etapa 2).

Segue o roteiro de Hyndman & Athanasopoulos, "Forecasting: Principles and Practice" (3ª ed.),
referência metodológica do pré-projeto:

  1. estatísticas descritivas e gráfico temporal;
  2. sazonalidade: perfil por mês do ano e teste de Kruskal-Wallis;
  3. decomposição STL e força de tendência / sazonalidade (FPP3, seção 4.3);
  4. autocorrelação (ACF/PACF) e teste de Ljung-Box;
  5. estacionariedade: ADF e KPSS, número de diferenças (ndiffs/nsdiffs);
  6. variância: lambda de Box-Cox pelo método de Guerrero;
  7. quebras estruturais (segmentação binária na média) e outliers (resíduo STL);
  8. comparação entre unidades: correlação das variações mensais;
  9. previsibilidade de referência: erro do ingênuo e do ingênuo sazonal.

Entrada:  dados/base_consolidada/series_mensais.csv  (gerado na etapa 1)
Saídas:   02_analise/resultados/tabelas/*.csv  e  02_analise/resultados/figuras/*.png

Uso (a partir de qualquer pasta):
  python 02_analise/analise_series.py
"""
from __future__ import annotations

import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import acf, adfuller, kpss

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "dados" / "base_consolidada" / "series_mensais.csv"
SAIDA = RAIZ / "02_analise" / "resultados"
FIG = SAIDA / "figuras"
TAB = SAIDA / "tabelas"

HOSPITAIS = ["HUOC", "PROCAPE", "CISAM"]
INDICADORES = {"TOH": "Taxa de Ocupação Hospitalar (%)", "TMP": "Tempo Médio de Permanência (dias)"}
COVID = (pd.Timestamp("2020-03-01"), pd.Timestamp("2021-12-01"))
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

# Paleta categórica (uma cor fixa por hospital, ordem validada para daltonismo)
COR = {"HUOC": "#2a78d6", "PROCAPE": "#eb6834", "CISAM": "#1baf7a"}
TINTA, TINTA_2, GRADE, FAIXA = "#0b0b0b", "#52514e", "#e4e3df", "#f0efec"


# =============================== UTILITÁRIOS ===============================
def carregar() -> dict[str, pd.Series]:
    d = pd.read_csv(ENTRADA, parse_dates=["mes"])
    series = {}
    for nome, g in d.groupby("serie"):
        s = g.set_index("mes")["valor"].asfreq("MS")
        s.name = nome
        series[nome] = s
    return {f"{h}_{i}": series[f"{h}_{i}"] for h in HOSPITAIS for i in INDICADORES}


def estilo():
    plt.rcParams.update({
        "figure.dpi": 150, "savefig.dpi": 200, "savefig.bbox": "tight",
        "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.edgecolor": GRADE, "axes.labelcolor": TINTA_2, "axes.grid": True, "grid.color": GRADE,
        "grid.linewidth": 0.6, "xtick.color": TINTA_2, "ytick.color": TINTA_2,
        "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 1.6,
        "legend.frameon": False, "text.color": TINTA,
    })


def sombrear_covid(ax, rotulo=False):
    ax.axvspan(COVID[0], COVID[1] + pd.offsets.MonthEnd(0), color=FAIXA, zorder=0, lw=0)
    if rotulo:
        ax.text(COVID[0] + (COVID[1] - COVID[0]) / 2, 1.0, "Covid-19", transform=ax.get_xaxis_transform(),
                ha="center", va="bottom", fontsize=7.5, color=TINTA_2)


def eixo_anos(ax):
    ax.xaxis.set_major_locator(mdates.YearLocator(2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))


def stl(s: pd.Series):
    return STL(s, period=12, robust=True).fit()


def forca(res) -> tuple[float, float]:
    """Força da tendência e da sazonalidade (Wang, Smith & Hyndman, 2006; FPP3 4.3)."""
    r, t, sz = res.resid, res.trend, res.seasonal
    ft = max(0.0, 1 - np.var(r) / np.var(t + r))
    fs = max(0.0, 1 - np.var(r) / np.var(sz + r))
    return ft, fs


def ndiffs_kpss(s: pd.Series, alpha=0.05, max_d=2) -> int:
    """Número de diferenças até o KPSS não rejeitar estacionariedade (como forecast::ndiffs)."""
    x = s.dropna()
    for d in range(max_d + 1):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            p = kpss(x, regression="c", nlags="auto")[1]
        if p > alpha:
            return d
        x = x.diff().dropna()
    return max_d


def lambda_guerrero(s: pd.Series, periodo=12) -> float:
    """Lambda de Box-Cox pelo método de Guerrero (1993): minimiza o coeficiente de variação
    de sd / média^(1-lambda) entre subséries de um período."""
    x = s.dropna().values
    n = len(x) // periodo * periodo
    blocos = x[-n:].reshape(-1, periodo)
    mu, sd = blocos.mean(axis=1), blocos.std(axis=1, ddof=1)
    grade = np.linspace(-1, 2, 301)
    cv = []
    for lam in grade:
        r = sd / mu ** (1 - lam)
        cv.append(np.std(r, ddof=1) / np.mean(r))
    return float(grade[int(np.argmin(cv))])


def quebras_media(s: pd.Series, min_seg=24, max_quebras=3) -> list[pd.Timestamp]:
    """Segmentação binária na média com penalidade BIC: procura mudanças de nível persistentes
    (segmentos de pelo menos 2 anos). Aplicada à série dessazonalizada pela STL."""
    x = s.dropna()
    n = len(x)
    pen = np.log(n) * 2          # BIC: +1 média e +1 ponto de quebra por segmento novo

    def custo(v):
        return len(v) * np.log(np.var(v) + 1e-12)

    segmentos = [(0, n)]
    quebras = []
    while len(quebras) < max_quebras:
        melhor = None
        for a, b in segmentos:
            v = x.values[a:b]
            if b - a < 2 * min_seg:
                continue
            base = custo(v)
            for k in range(a + min_seg, b - min_seg + 1):
                ganho = base - custo(x.values[a:k]) - custo(x.values[k:b])
                if melhor is None or ganho > melhor[0]:
                    melhor = (ganho, k, a, b)
        if melhor is None or melhor[0] < pen:
            break
        _, k, a, b = melhor
        quebras.append(k)
        segmentos.remove((a, b))
        segmentos += [(a, k), (k, b)]
    return sorted(x.index[k] for k in quebras)


# =============================== ANÁLISES ===============================
def descritivas(series) -> pd.DataFrame:
    linhas = []
    for nome, s in series.items():
        x = s.dropna()
        linhas.append({
            "serie": nome, "inicio": f"{x.index.min():%m/%Y}", "fim": f"{x.index.max():%m/%Y}", "meses": len(x),
            "media": x.mean(), "mediana": x.median(), "desvio_padrao": x.std(), "cv_%": 100 * x.std() / x.mean(),
            "minimo": x.min(), "mes_minimo": f"{x.idxmin():%m/%Y}", "maximo": x.max(), "mes_maximo": f"{x.idxmax():%m/%Y}",
            "media_pre_covid": x[x.index < COVID[0]].mean(),
            "media_covid": x[(x.index >= COVID[0]) & (x.index <= COVID[1])].mean(),
            "media_pos_covid": x[x.index > COVID[1]].mean(),
        })
    return pd.DataFrame(linhas)


def caracteristicas(series) -> tuple[pd.DataFrame, dict]:
    linhas, decomp = [], {}
    for nome, s in series.items():
        x = s.dropna()
        res = stl(x)
        decomp[nome] = res
        ft, fs = forca(res)
        ac = acf(x, nlags=24, fft=False)
        lb = acorr_ljungbox(x, lags=[12, 24], return_df=True)["lb_pvalue"]
        # sazonalidade: desvio em relação à tendência (STL), por mês do ano (o mesmo da figura 02)
        sem_tend = x - res.trend
        perfil = sem_tend.groupby(sem_tend.index.month).mean()
        kw = stats.kruskal(*[sem_tend[sem_tend.index.month == m] for m in range(1, 13)])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            adf_p = adfuller(x, autolag="AIC")[1]
            kpss_p = kpss(x, regression="c", nlags="auto")[1]
            kpss_t_p = kpss(x, regression="ct", nlags="auto")[1]
        dessaz = x - res.seasonal
        q = quebras_media(dessaz)
        resid = res.resid
        iqr = resid.quantile(0.75) - resid.quantile(0.25)
        outliers = resid[(resid - resid.median()).abs() > 3 * iqr]
        linhas.append({
            "serie": nome, "meses": len(x),
            "forca_tendencia": ft, "forca_sazonalidade": fs,
            "amplitude_sazonal": perfil.max() - perfil.min(),
            "pico_sazonal": MESES[int(perfil.idxmax()) - 1],
            "vale_sazonal": MESES[int(perfil.idxmin()) - 1],
            "kruskal_wallis_p": kw.pvalue,
            "acf_lag1": ac[1], "acf_lag12": ac[12],
            "ljung_box_p_lag24": lb.loc[24],
            "adf_p": adf_p, "kpss_nivel_p": kpss_p, "kpss_tendencia_p": kpss_t_p,
            "ndiffs": ndiffs_kpss(x), "nsdiffs": int(fs >= 0.64),
            "lambda_boxcox": lambda_guerrero(x),
            "quebras_nivel": "; ".join(f"{d:%m/%Y}" for d in q) or "-",
            "n_outliers": len(outliers),
            "outliers": "; ".join(f"{d:%m/%Y}" for d in outliers.index) or "-",
        })
    return pd.DataFrame(linhas), decomp


def segmentos(series, decomp) -> pd.DataFrame:
    """Média de cada regime entre as quebras detectadas."""
    linhas = []
    for nome, s in series.items():
        x = s.dropna()
        q = quebras_media(x - decomp[nome].seasonal)
        limites = [x.index.min()] + q + [x.index.max() + pd.offsets.MonthBegin(1)]
        for a, b in zip(limites[:-1], limites[1:]):
            v = x[(x.index >= a) & (x.index < b)]
            linhas.append({"serie": nome, "inicio": f"{v.index.min():%m/%Y}", "fim": f"{v.index.max():%m/%Y}",
                           "meses": len(v), "media": v.mean(), "desvio_padrao": v.std()})
    return pd.DataFrame(linhas)


def correlacoes(series) -> pd.DataFrame:
    """Correlação das variações mensais no período comum (2017+), para ver se as unidades
    se movem juntas. Usa diferenças para não confundir co-movimento com tendências comuns."""
    df = pd.DataFrame(series)
    df = df[df.index >= "2017-01-01"].diff().dropna()
    return df.corr()


def previsibilidade(series, teste_meses=36) -> pd.DataFrame:
    """Erro de previsão um passo à frente de duas referências nos últimos 36 meses.
    Razão < 1 indica que repetir o mesmo mês do ano anterior erra menos que repetir o mês anterior."""
    linhas = []
    for nome, s in series.items():
        x = s.dropna()
        y = x.iloc[-teste_meses:]
        naive = x.shift(1).loc[y.index]
        snaive = x.shift(12).loc[y.index]
        media12 = x.rolling(12).mean().shift(1).loc[y.index]
        mae = lambda p: (y - p).abs().mean()
        linhas.append({"serie": nome, "mae_ingenuo": mae(naive), "mae_ingenuo_sazonal": mae(snaive),
                       "mae_media_12m": mae(media12), "razao_sazonal_ingenuo": mae(snaive) / mae(naive),
                       "mape_ingenuo_%": 100 * ((y - naive).abs() / y).mean()})
    return pd.DataFrame(linhas)


# =============================== FIGURAS ===============================
def fig_series(series):
    fig, axes = plt.subplots(2, 1, figsize=(10, 6.6), sharex=True)
    for ax, (ind, titulo) in zip(axes, INDICADORES.items()):
        sombrear_covid(ax, rotulo=ax is axes[0])
        for h in HOSPITAIS:
            s = series[f"{h}_{ind}"]
            ax.plot(s.index, s.values, color=COR[h], lw=1.0, alpha=0.45)
            ax.plot(s.index, s.rolling(12, center=True).mean(), color=COR[h], lw=2, label=h)
            ult = s.rolling(12, center=True).mean().dropna()
            ax.annotate(h, (ult.index[-1], ult.iloc[-1]), xytext=(6, 0), textcoords="offset points",
                        color=TINTA, fontsize=8, va="center")
        ax.set_title(titulo)
        eixo_anos(ax)
    axes[0].legend(loc="upper left", ncol=3, fontsize=8)
    fig.text(0.01, -0.01, "Linha fina: valor mensal. Linha grossa: média móvel centrada de 12 meses. "
             "Faixa cinza: período Covid-19 (mar/2020–dez/2021).", fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIG / "01_series_temporais.png")
    plt.close(fig)


def fig_sazonal(series, decomp):
    """Perfil sazonal: desvio de cada mês em relação à tendência (STL), média e intervalo interquartil."""
    fig, axes = plt.subplots(2, 3, figsize=(11, 5.6), sharex=True)
    for j, h in enumerate(HOSPITAIS):
        for i, ind in enumerate(INDICADORES):
            ax = axes[i, j]
            nome = f"{h}_{ind}"
            x = series[nome].dropna()
            dev = x - decomp[nome].trend
            g = dev.groupby(dev.index.month)
            ax.fill_between(range(1, 13), g.quantile(0.25), g.quantile(0.75), color=COR[h], alpha=0.18, lw=0)
            ax.plot(range(1, 13), g.mean(), color=COR[h], marker="o", ms=4)
            ax.axhline(0, color=TINTA_2, lw=0.8)
            ax.set_xticks(range(1, 13), [m[0].upper() for m in MESES])
            ax.set_title(f"{h} — {ind}")
            ax.set_ylabel("p.p. acima da tendência" if ind == "TOH" else "dias acima da tendência", fontsize=7.5)
    fig.text(0.01, -0.01, "Ponto: desvio médio do mês em relação à tendência (STL). Faixa: 25%–75% dos anos.",
             fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIG / "02_perfil_sazonal.png")
    plt.close(fig)


def fig_stl(series, decomp):
    for nome, res in decomp.items():
        h, ind = nome.split("_")
        fig, axes = plt.subplots(4, 1, figsize=(9, 6.4), sharex=True)
        partes = [("Observado", res.observed), ("Tendência", res.trend), ("Sazonal", res.seasonal),
                  ("Resíduo", res.resid)]
        for ax, (rot, v) in zip(axes, partes):
            sombrear_covid(ax)
            if rot == "Resíduo":
                ax.vlines(v.index, 0, v.values, color=COR[h], lw=1.2)
                ax.axhline(0, color=TINTA_2, lw=0.8)
            else:
                ax.plot(v.index, v.values, color=COR[h], lw=1.4)
            ax.set_ylabel(rot, fontsize=8)
            eixo_anos(ax)
        axes[0].set_title(f"Decomposição STL — {h}, {INDICADORES[ind]}")
        fig.tight_layout()
        fig.savefig(FIG / f"03_stl_{nome}.png")
        plt.close(fig)


def fig_acf(series):
    fig, axes = plt.subplots(6, 2, figsize=(10, 13))
    for i, (nome, s) in enumerate(series.items()):
        h, ind = nome.split("_")
        x = s.dropna()
        for j, (f, rot) in enumerate([(plot_acf, "ACF"), (plot_pacf, "PACF")]):
            ax = axes[i, j]
            f(x, lags=36, ax=ax, color=COR[h], vlines_kwargs={"colors": COR[h]}, title=None, zero=False,
              **({"method": "ywm"} if rot == "PACF" else {}))
            for col in ax.collections:
                if isinstance(col, matplotlib.collections.PolyCollection):
                    col.set_facecolor(GRADE)
            ax.set_title(f"{h} — {ind}: {rot}")
            ax.set_xticks([1, 6, 12, 18, 24, 30, 36])
    fig.tight_layout()
    fig.savefig(FIG / "04_acf_pacf.png")
    plt.close(fig)


def fig_anos(series):
    """Gráfico sazonal (FPP3 2.4): cada ano é uma linha, eixo x = mês. Anos recentes mais escuros."""
    fig, axes = plt.subplots(2, 3, figsize=(11, 5.6), sharex=True)
    for j, h in enumerate(HOSPITAIS):
        for i, ind in enumerate(INDICADORES):
            ax = axes[i, j]
            x = series[f"{h}_{ind}"].dropna()
            anos = sorted(x.index.year.unique())
            for k, a in enumerate(anos):
                v = x[x.index.year == a]
                alfa = 0.15 + 0.85 * (k / max(1, len(anos) - 1))
                ax.plot(v.index.month, v.values, color=COR[h], alpha=alfa, lw=1.1)
            for a in [anos[0], anos[-1]]:
                v = x[x.index.year == a]
                ax.annotate(str(a), (v.index.month[-1], v.values[-1]), xytext=(3, 0), textcoords="offset points",
                            fontsize=7, color=TINTA_2, va="center")
            ax.set_xticks(range(1, 13), [m[0].upper() for m in MESES])
            ax.set_title(f"{h} — {ind}")
    fig.text(0.01, -0.01, "Cada linha é um ano; quanto mais escura, mais recente.", fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIG / "05_graficos_sazonais_por_ano.png")
    plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    TAB.mkdir(parents=True, exist_ok=True)
    estilo()
    series = carregar()

    desc = descritivas(series)
    carac, decomp = caracteristicas(series)
    seg = segmentos(series, decomp)
    corr = correlacoes(series)
    prev = previsibilidade(series)

    desc.to_csv(TAB / "01_descritivas.csv", index=False)
    carac.to_csv(TAB / "02_caracteristicas.csv", index=False)
    seg.to_csv(TAB / "03_regimes_nivel.csv", index=False)
    corr.to_csv(TAB / "04_correlacao_variacoes.csv")
    prev.to_csv(TAB / "05_previsibilidade_referencias.csv", index=False)

    fig_series(series)
    fig_sazonal(series, decomp)
    fig_stl(series, decomp)
    fig_acf(series)
    fig_anos(series)

    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    f = lambda v: f"{v:.3f}"
    print("=== Descritivas ===");          print(desc.to_string(index=False, float_format=f))
    print("\n=== Características ===");    print(carac.drop(columns=["outliers"]).to_string(index=False, float_format=f))
    print("\n=== Outliers (resíduo STL) ==="); print(carac[["serie", "outliers"]].to_string(index=False))
    print("\n=== Regimes de nível ===");    print(seg.to_string(index=False, float_format=f))
    print("\n=== Correlação das variações mensais (2017+) ==="); print(corr.round(2).to_string())
    print("\n=== Previsibilidade (últimos 36 meses) ==="); print(prev.to_string(index=False, float_format=f))
    print(f"\nFiguras em {FIG}\nTabelas em {TAB}")


if __name__ == "__main__":
    main()
