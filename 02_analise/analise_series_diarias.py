"""
Análise exploratória das séries DIÁRIAS de TOH e TMP (etapa 2, complemento da análise mensal).

Mesmo roteiro de `analise_series.py` (FPP3), adaptado ao dado diário, que tem duas
sazonalidades (semana e ano) e efeitos de calendário (FPP3, seções 7.4 e 12.1):

  1. estatísticas descritivas: dia, janela de 7 dias e mês;
  2. decomposição MSTL (tendência + sazonalidade semanal + anual) e força de cada componente;
  3. perfil semanal: desvio por dia da semana, antes e depois da Covid; teste de Kruskal-Wallis;
  4. efeitos de calendário: regressão com feriados, vésperas, dia seguinte e fim de ano;
  5. autocorrelação (ACF/PACF) e teste de Ljung-Box;
  6. estacionariedade: ADF, KPSS, ndiffs e nsdiffs (período 7);
  7. variância do TMP diário conforme o número de altas do dia;
  8. comparação entre unidades: correlação dos resíduos da MSTL;
  9. previsibilidade de referência: erro dos métodos ingênuos no dia e na janela de 7 dias.

Os dias removidos na base (sem registro) são preenchidos por interpolação linear SÓ para
as análises que exigem série regular (MSTL, ACF, testes). Nos perfis, na regressão e nas
correlações, os dias interpolados ficam de fora.

Entrada:  dados/base_consolidada/series_diarias.csv  (gerado na etapa 1)
Saídas:   02_analise/resultados/diaria/tabelas/*.csv  e  02_analise/resultados/diaria/figuras/*.png

Uso (a partir de qualquer pasta):
  python 02_analise/analise_series_diarias.py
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
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.seasonal import MSTL
from statsmodels.tsa.stattools import acf, adfuller, kpss

from analise_series import COR, GRADE, HOSPITAIS, INDICADORES, TINTA, TINTA_2, estilo, ndiffs_kpss, sombrear_covid

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "dados" / "base_consolidada" / "series_diarias.csv"
SAIDA = RAIZ / "02_analise" / "resultados" / "diaria"
FIG = SAIDA / "figuras"
TAB = SAIDA / "tabelas"

DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
FATOR = {"TOH": 100, "TMP": 1}
UNIDADE = {"TOH": "p.p.", "TMP": "dias"}
PRE_COVID_FIM = pd.Timestamp("2019-12-31")
POS_COVID_INI = pd.Timestamp("2022-01-01")
TESTE_INI = pd.Timestamp("2023-01-01")      # período de avaliação das referências (2023-2025)
EFEITOS = {"feriado": "Feriado", "vespera": "Véspera de feriado", "pos_feriado": "Dia seguinte ao feriado",
           "fim_ano": "24 a 31 de dezembro"}


# =============================== UTILITÁRIOS ===============================
def carregar() -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Cada série numa grade diária regular (dias removidos = NaN) e o calendário completo."""
    d = pd.read_csv(ENTRADA, parse_dates=["data"])
    cal = d.drop_duplicates("data").set_index("data")[["dia_semana", "feriado"]].sort_index().asfreq("D")
    series = {}
    for h in HOSPITAIS:
        for ind in INDICADORES:
            g = d[d.serie == f"{h}_{ind}"].set_index("data")
            g = g[["valor", "valor_7d", "numerador", "denominador"]].asfreq("D")
            series[f"{h}_{ind}"] = g
    return series, cal


def regular(df: pd.DataFrame) -> pd.Series:
    """Série sem lacunas para MSTL, ACF e testes: dias removidos preenchidos por interpolação."""
    return df.valor.interpolate(limit_area="inside").dropna()


def mstl(x: pd.Series):
    return MSTL(x, periods=(7, 365), stl_kwargs={"robust": True}).fit()


def forca(res, componente: pd.Series) -> float:
    """Força de um componente (FPP3, 4.3): 1 - Var(resíduo) / Var(componente + resíduo)."""
    return max(0.0, 1 - np.var(res.resid) / np.var(componente + res.resid))


def mensal(df: pd.DataFrame, ind: str) -> pd.Series:
    soma = df[["numerador", "denominador"]].resample("MS").sum(min_count=1)
    return FATOR[ind] * soma.numerador / soma.denominador


def calendario_regressao(cal: pd.DataFrame) -> pd.DataFrame:
    """Variáveis de calendário. O fim de ano (24 a 31/12) tem variável própria; dentro dele,
    as variáveis de feriado, véspera e dia seguinte ficam zeradas para não contar duas vezes."""
    c = cal.copy()
    fer = c.feriado.fillna(0).astype(int)
    c["feriado"] = fer
    c["vespera"] = ((fer.shift(-1, fill_value=0) == 1) & (fer == 0)).astype(int)
    c["pos_feriado"] = ((fer.shift(1, fill_value=0) == 1) & (fer == 0)).astype(int)
    c["fim_ano"] = ((c.index.month == 12) & (c.index.day >= 24)).astype(int)
    for v in ["feriado", "vespera", "pos_feriado"]:
        c[v] = c[v].where(c.fim_ano == 0, 0)
    c["ano_mes"] = c.index.strftime("%Y-%m")
    return c


# =============================== ANÁLISES ===============================
def descritivas(series) -> pd.DataFrame:
    linhas = []
    for nome, df in series.items():
        ind = nome.split("_")[1]
        v = df.valor.dropna()
        m = mensal(df, ind).dropna()
        periodo = (df.index.max() - df.index.min()).days + 1
        linhas.append({
            "serie": nome, "inicio": f"{v.index.min():%d/%m/%Y}", "fim": f"{v.index.max():%d/%m/%Y}",
            "dias_com_valor": len(v), "dias_removidos": periodo - len(v),
            "valor_do_periodo": FATOR[ind] * df.numerador.sum() / df.denominador.sum(),
            "media_dos_dias": v.mean(), "mediana": v.median(),
            "dp_diario": v.std(), "dp_7d": df.valor_7d.std(), "dp_mensal": m.std(),
            "variacao_dia_a_dia_mediana": v.diff().abs().median(),
            "minimo": v.min(), "dia_minimo": f"{v.idxmin():%d/%m/%Y}",
            "maximo": v.max(), "dia_maximo": f"{v.idxmax():%d/%m/%Y}",
            "denominador_medio_2023_2025": df.denominador[TESTE_INI:].mean(),
        })
    return pd.DataFrame(linhas)


def caracteristicas(series) -> tuple[pd.DataFrame, dict]:
    linhas, decomp = [], {}
    for nome, df in series.items():
        ind = nome.split("_")[1]
        x = regular(df)
        res = mstl(x)
        decomp[nome] = res
        s7, s365 = res.seasonal["seasonal_7"], res.seasonal["seasonal_365"]
        observado = df.valor.reindex(x.index).notna()
        # perfil semanal: componente semanal + resíduo (desvio em relação à tendência e ao ano)
        dev = (x - res.trend - s365)[observado]
        recente = dev[dev.index >= POS_COVID_INI]
        perfil = recente.groupby(recente.index.dayofweek).mean()
        kw = stats.kruskal(*[recente[recente.index.dayofweek == k] for k in range(7)])
        ac = acf(x, nlags=371, fft=True)
        lb = acorr_ljungbox(x, lags=[14], return_df=True)["lb_pvalue"].iloc[0]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            adf_p = adfuller(x, autolag="AIC")[1]
            kpss_p = kpss(x, regression="c", nlags="auto")[1]
        fs7 = forca(res, s7)
        linha = {
            "serie": nome, "dias": len(x), "dias_interpolados": int((~observado).sum()),
            "forca_tendencia": forca(res, res.trend), "forca_semanal": fs7, "forca_anual": forca(res, s365),
            "amplitude_semanal_2022_2025": perfil.max() - perfil.min(),
            "pico_semanal": DIAS[int(perfil.idxmax())], "vale_semanal": DIAS[int(perfil.idxmin())],
            "kruskal_wallis_dia_semana_p": kw.pvalue,
            "acf_lag1": ac[1], "acf_lag7": ac[7], "acf_lag14": ac[14], "acf_lag364": ac[364],
            "ljung_box_p_lag14": lb, "adf_p": adf_p, "kpss_nivel_p": kpss_p,
            "ndiffs": ndiffs_kpss(x), "nsdiffs_7": int(fs7 >= 0.64),
        }
        if ind == "TMP":
            # o TMP do dia é uma média das altas do dia: com poucas altas, oscila mais
            r = res.resid[observado]
            n = df.denominador.reindex(r.index)
            q1, q3 = n.quantile([0.25, 0.75])
            linha["altas_quartil_inferior"] = q1
            linha["altas_quartil_superior"] = q3
            linha["razao_dp_residuo_poucas_vs_muitas_altas"] = r[n <= q1].std() / r[n >= q3].std()
        linhas.append(linha)
    return pd.DataFrame(linhas), decomp


def efeitos_calendario(series, cal) -> pd.DataFrame:
    """Regressão (FPP3, 7.4): valor ~ mês do calendário (nível) + dia da semana + feriados.
    O efeito do mês (ano-mês) absorve tendência, quebras e sazonalidade anual; os coeficientes
    de calendário são, então, a diferença em relação a um dia comum do mesmo mês e dia da semana.
    Erros padrão HAC (Newey-West), porque os resíduos são autocorrelacionados."""
    c = calendario_regressao(cal)
    linhas = []
    for nome, df in series.items():
        dados = df[["valor"]].join(c).dropna(subset=["valor"])
        mod = smf.ols("valor ~ C(ano_mes) + C(dia_semana) + feriado + vespera + pos_feriado + fim_ano",
                      data=dados).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
        ic = mod.conf_int()
        for v, rot in EFEITOS.items():
            linhas.append({"serie": nome, "efeito": rot, "dias": int(dados[v].sum()),
                           "coeficiente": mod.params[v], "ic95_inf": ic.loc[v, 0], "ic95_sup": ic.loc[v, 1],
                           "p_valor": mod.pvalues[v]})
    return pd.DataFrame(linhas)


def correlacoes(series, decomp) -> pd.DataFrame:
    """Correlação dos resíduos da MSTL (sem tendência e sem as duas sazonalidades) no período
    comum, 2017+. Dias interpolados ficam de fora."""
    r = {}
    for nome, res in decomp.items():
        obs = series[nome].valor.reindex(res.resid.index).notna()
        r[nome] = res.resid[obs]
    df = pd.DataFrame(r)
    return df[df.index >= "2017-01-01"].corr()


def previsibilidade(series) -> pd.DataFrame:
    """Erro de referências simples em 2023-2025.
    Alvo diário, 1 dia à frente: valor de ontem, mesmo dia da semana anterior, valor dos 7 dias até ontem.
    Alvo de 7 dias, 7 dias à frente (semana seguinte, sem sobreposição): valor da semana anterior.
    Erro relativo = MAE / média do alvo (o MAPE não serve: há dias com TMP zero)."""
    linhas = []
    for nome, df in series.items():
        v, v7 = df.valor, df.valor_7d
        alvo = v[TESTE_INI:].dropna()
        refs = {
            "ontem": v.ffill().shift(1),
            "mesmo dia da semana anterior": v.shift(7),
            "valor dos 7 dias até ontem": v7.shift(1),
        }
        for rot, p in refs.items():
            e = (alvo - p.reindex(alvo.index)).dropna()
            linhas.append({"serie": nome, "alvo": "dia", "referencia": rot, "dias_avaliados": len(e),
                           "mae": e.abs().mean(), "erro_relativo_%": 100 * e.abs().mean() / alvo.reindex(e.index).mean()})
        alvo7 = v7[TESTE_INI:].dropna()
        e = (alvo7 - v7.shift(7).reindex(alvo7.index)).dropna()
        linhas.append({"serie": nome, "alvo": "janela de 7 dias", "referencia": "semana anterior",
                       "dias_avaliados": len(e), "mae": e.abs().mean(),
                       "erro_relativo_%": 100 * e.abs().mean() / alvo7.reindex(e.index).mean()})
    return pd.DataFrame(linhas)


# =============================== FIGURAS ===============================
def fig_series(series, cal, ini="2024-01-01", fim="2025-12-31"):
    """Dois anos recentes em três escalas: dia, janela de 7 dias e mês."""
    fer = cal.feriado[ini:fim]
    fer = fer[fer == 1].index
    fig, axes = plt.subplots(3, 2, figsize=(11, 8), sharex=True)
    for i, h in enumerate(HOSPITAIS):
        for j, ind in enumerate(INDICADORES):
            ax = axes[i, j]
            df = series[f"{h}_{ind}"][ini:fim]
            ax.plot(df.index, df.valor, color=COR[h], lw=0.6, alpha=0.4, label="dia")
            ax.plot(df.index, df.valor_7d, color=COR[h], lw=1.6, label="janela de 7 dias")
            m = mensal(series[f"{h}_{ind}"], ind)[ini:fim]
            ax.step(list(m.index) + [pd.Timestamp(fim)], list(m.values) + [m.values[-1]], where="post",
                    color=TINTA, lw=1.1, label="mês")
            f = df.valor.reindex(fer).dropna()
            ax.plot(f.index, f.values, "o", ms=3, mfc="white", mec=TINTA_2, mew=0.8, label="feriado")
            ax.set_title(f"{h} — {ind} ({'%' if ind == 'TOH' else 'dias'})")
            ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%y"))
    axes[0, 0].legend(loc="lower left", ncol=4, fontsize=7.5)
    fig.text(0.01, -0.01, "Linha clara: valor do dia. Linha forte: janela de 7 dias. Degrau escuro: valor do mês. "
             "Círculos: feriados.", fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIG / "01_series_2024_2025.png")
    plt.close(fig)


def fig_semanal(series, decomp):
    """Desvio médio de cada dia da semana em relação à tendência e à sazonalidade anual (MSTL)."""
    fig, axes = plt.subplots(2, 3, figsize=(11, 5.6), sharex=True)
    for j, h in enumerate(HOSPITAIS):
        for i, ind in enumerate(INDICADORES):
            ax = axes[i, j]
            nome = f"{h}_{ind}"
            res = decomp[nome]
            x = res.observed
            obs = series[nome].valor.reindex(x.index).notna()
            dev = (x - res.trend - res.seasonal["seasonal_365"])[obs]
            for periodo, (a, b), estilo_linha in [("2022–2025", (POS_COVID_INI, None), "-"),
                                                  ("antes da Covid", (None, PRE_COVID_FIM), "--")]:
                v = dev[a:b]
                if v.empty:
                    continue
                g = v.groupby(v.index.dayofweek)
                centro = g.mean().mean()     # centraliza: interessa a forma da semana, não o nível
                if estilo_linha == "-":
                    ax.fill_between(range(7), g.quantile(0.25) - centro, g.quantile(0.75) - centro,
                                    color=COR[h], alpha=0.18, lw=0)
                ax.plot(range(7), g.mean() - centro, estilo_linha, color=COR[h], marker="o" if estilo_linha == "-" else None,
                        ms=4, lw=1.6 if estilo_linha == "-" else 1.1, label=periodo)
            ax.axhline(0, color=TINTA_2, lw=0.8)
            ax.set_xticks(range(7), DIAS)
            ax.set_title(f"{h} — {ind}")
            ax.set_ylabel(f"{UNIDADE[ind]} acima da média da semana", fontsize=7.5)
            if i == 0 and j == 0:
                ax.legend(loc="lower left", fontsize=7.5)
    fig.text(0.01, -0.01, "Desvio em relação à tendência e à sazonalidade anual (MSTL), centrado na média da "
             "semana. Linha cheia: média de 2022–2025, com faixa de 25%–75% dos dias. Tracejado: média antes da Covid.",
             fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIG / "02_perfil_semanal.png")
    plt.close(fig)


def fig_calendario(efeitos):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    rotulos = list(EFEITOS.values())
    for ax, ind in zip(axes, INDICADORES):
        for k, h in enumerate(HOSPITAIS):
            e = efeitos[efeitos.serie == f"{h}_{ind}"].set_index("efeito").loc[rotulos]
            y = np.arange(len(rotulos)) + (k - 1) * 0.22
            ax.hlines(y, e.ic95_inf, e.ic95_sup, color=COR[h], lw=1.6)
            ax.plot(e.coeficiente, y, "o", color=COR[h], ms=5, mec="white", mew=1, label=h)
        ax.axvline(0, color=TINTA_2, lw=0.8)
        ax.set_yticks(range(len(rotulos)), rotulos)
        ax.invert_yaxis()
        ax.grid(axis="y", visible=False)
        ax.set_title(f"{ind}: diferença para um dia comum ({UNIDADE[ind]})")
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(nbins=6))
    alcas, rotulos_h = axes[0].get_legend_handles_labels()
    fig.legend(alcas, rotulos_h, loc="upper right", ncol=3, fontsize=8, bbox_to_anchor=(1.0, 1.06))
    fig.text(0.01, -0.02, "Coeficientes de regressão com efeito de cada mês e de cada dia da semana; "
             "linha: intervalo de 95% (erros HAC).", fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIG / "03_efeitos_calendario.png")
    plt.close(fig)


def fig_mstl(decomp):
    for nome, res in decomp.items():
        h, ind = nome.split("_")
        fig, axes = plt.subplots(5, 1, figsize=(9, 7.6), sharex=True)
        partes = [("Observado", res.observed), ("Tendência", res.trend),
                  ("Sazonal anual", res.seasonal["seasonal_365"]), ("Sazonal semanal", res.seasonal["seasonal_7"]),
                  ("Resíduo", res.resid)]
        for ax, (rot, v) in zip(axes, partes):
            sombrear_covid(ax)
            ax.plot(v.index, v.values, color=COR[h], lw=0.5 if rot in ("Observado", "Sazonal semanal", "Resíduo") else 1.3)
            if rot == "Resíduo":
                ax.axhline(0, color=TINTA_2, lw=0.8)
            ax.set_ylabel(rot, fontsize=8)
            ax.xaxis.set_major_locator(mdates.YearLocator(2))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        axes[0].set_title(f"Decomposição MSTL — {h}, {INDICADORES[ind]}")
        fig.tight_layout()
        fig.savefig(FIG / f"04_mstl_{nome}.png")
        plt.close(fig)


def fig_acf(series):
    fig, axes = plt.subplots(6, 3, figsize=(12, 13))
    for i, (nome, df) in enumerate(series.items()):
        h, ind = nome.split("_")
        x = regular(df)
        for j, (f, rot, lags) in enumerate([(plot_acf, "ACF", 42), (plot_pacf, "PACF", 42),
                                            (plot_acf, "ACF até 1 ano", 380)]):
            ax = axes[i, j]
            f(x, lags=lags, ax=ax, color=COR[h], vlines_kwargs={"colors": COR[h]}, title=None, zero=False,
              markersize=2 if lags > 100 else 3, **({"method": "ywm"} if rot == "PACF" else {}))
            for col in ax.collections:
                if isinstance(col, matplotlib.collections.PolyCollection):
                    col.set_facecolor(GRADE)
            ax.set_title(f"{h} — {ind}: {rot}")
            ax.set_xticks([7, 14, 21, 28, 35, 42] if lags < 100 else [7, 91, 182, 273, 364])
    fig.tight_layout()
    fig.savefig(FIG / "05_acf_pacf.png")
    plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    TAB.mkdir(parents=True, exist_ok=True)
    estilo()
    series, cal = carregar()

    desc = descritivas(series)
    carac, decomp = caracteristicas(series)
    efeitos = efeitos_calendario(series, cal)
    corr = correlacoes(series, decomp)
    prev = previsibilidade(series)

    desc.to_csv(TAB / "01_descritivas.csv", index=False)
    carac.to_csv(TAB / "02_caracteristicas.csv", index=False)
    efeitos.to_csv(TAB / "03_efeitos_calendario.csv", index=False)
    corr.to_csv(TAB / "04_correlacao_residuos.csv")
    prev.to_csv(TAB / "05_previsibilidade_referencias.csv", index=False)

    fig_series(series, cal)
    fig_semanal(series, decomp)
    fig_calendario(efeitos)
    fig_mstl(decomp)
    fig_acf(series)

    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    f = lambda v: f"{v:.3f}"
    print("=== Descritivas ===");              print(desc.to_string(index=False, float_format=f))
    print("\n=== Características ===");        print(carac.to_string(index=False, float_format=f))
    print("\n=== Efeitos de calendário ===");  print(efeitos.to_string(index=False, float_format=f))
    print("\n=== Correlação dos resíduos MSTL (2017+) ==="); print(corr.round(2).to_string())
    print("\n=== Previsibilidade (2023-2025) ==="); print(prev.to_string(index=False, float_format=f))
    print(f"\nFiguras em {FIG}\nTabelas em {TAB}")


if __name__ == "__main__":
    main()
