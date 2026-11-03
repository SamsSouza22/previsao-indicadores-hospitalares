"""
A partir de quando treinar? Mudanças de comportamento das séries diárias e efeitos de calendário
que ainda não entram nos modelos (complemento da etapa 2, feito durante a etapa 3).

  1. regimes de nível: segmentação binária na média da série mensal dessazonalizada (STL),
     com segmentos de pelo menos 12 meses (a análise mensal exigia 24);
  2. comportamento ano a ano: nível, diferença entre dias úteis e fim de semana, efeito do
     feriado e de 24 a 31/12, ruído diário;
  3. perfil semanal antes, durante e depois da pandemia;
  4. datas que ainda não entram nos modelos: semana do Carnaval, pontos facultativos (Quinta-feira
     Santa, Corpus Christi, Dia do Servidor Público), São João, segunda quinzena de julho (férias
     escolares) e primeira semana de janeiro;
  5. altas no mesmo dia da internação (SIH): quanto elas pesam no nível do TMP.

Toda decisão para a modelagem usa só dados até 31/12/2024: 2025 é o ano de validação.
Os regimes também são calculados até 2025, só para descrição.

Entrada:  dados/base_consolidada/series_diarias.csv  (e dados/brutos/sih/ para o item 5)
Saídas:   02_analise/resultados/periodo_treino/tabelas/*.csv  e  .../figuras/*.png

Uso (a partir de qualquer pasta):
  python 02_analise/analise_periodo_treino.py
"""
from __future__ import annotations

import sys
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from analise_series import COR, FAIXA, HOSPITAIS, INDICADORES, TINTA, TINTA_2, estilo, quebras_media, stl
from analise_series_diarias import DIAS, FATOR, RAIZ, UNIDADE, calendario_regressao, carregar, mensal

sys.path.insert(0, str(RAIZ / "01_coleta_dados"))
import coleta_sih as sih  # noqa: E402
from consolidar_diario import datas_especiais  # noqa: E402  (mesmas datas usadas nos modelos)

SAIDA = RAIZ / "02_analise" / "resultados" / "periodo_treino"
FIG = SAIDA / "figuras"
TAB = SAIDA / "tabelas"

FIM_DECISAO = pd.Timestamp("2024-12-31")     # 2025 fica para a validação
PANDEMIA = (pd.Timestamp("2020-03-01"), pd.Timestamp("2022-12-31"))
MIN_SEGMENTO, MAX_QUEBRAS = 12, 6            # meses
PERIODOS = {"antes (2015–2019)": ("2015-01-01", "2019-12-31"),
            "pandemia (2020–2022)": ("2020-01-01", "2022-12-31"),
            "recente (2023–2024)": ("2023-01-01", "2024-12-31")}
ESTILO_PERIODO = {"antes (2015–2019)": ("--", TINTA_2), "pandemia (2020–2022)": (":", TINTA_2),
                  "recente (2023–2024)": ("-", None)}
EXTRAS = {"carnaval_semana": "Semana do Carnaval (sex–dom e Quarta de Cinzas)",
          "quinta_santa": "Quinta-feira Santa",
          "corpus_christi": "Corpus Christi",
          "servidor_publico": "Dia do Servidor Público (28/10)",
          "sao_joao": "São João (20 a 30/6)",
          "ferias_julho": "Férias escolares (15 a 31/7)",
          "inicio_janeiro": "Primeira semana de janeiro (2 a 7/1)"}


# =============================== ANÁLISES ===============================
def regimes(series) -> pd.DataFrame:
    """Regimes de nível da série mensal dessazonalizada, com dados até 2024 e até 2025."""
    linhas = []
    for nome, df in series.items():
        m = mensal(df, nome.split("_")[1]).dropna()
        for ate in (FIM_DECISAO, m.index[-1]):
            x = m[:ate]
            ds = x - stl(x.interpolate()).seasonal
            q = quebras_media(ds, min_seg=MIN_SEGMENTO, max_quebras=MAX_QUEBRAS)
            limites = [ds.index[0]] + q + [ds.index[-1] + pd.offsets.MonthBegin(1)]
            for a, b in zip(limites[:-1], limites[1:]):
                v = x[a:b - pd.Timedelta(days=1)]
                linhas.append({"serie": nome, "dados_ate": f"{ate:%Y}", "inicio": a,
                               "fim": b - pd.offsets.MonthBegin(1), "meses": len(v), "media": v.mean()})
    return pd.DataFrame(linhas)


def comportamento_anual(series, cal) -> pd.DataFrame:
    """Para cada ano: nível, dias úteis menos fim de semana (dias comuns), efeito do feriado e de
    24 a 31/12 (regressão com efeito do mês e do dia da semana) e desvio padrão do resíduo."""
    c = calendario_regressao(cal)
    linhas = []
    for nome, df in series.items():
        ind = nome.split("_")[1]
        d = df[["valor"]].join(c).dropna(subset=["valor"])
        d["valor"] *= FATOR[ind] if d.valor.max() < 3 else 1
        for ano, g in d.groupby(d.index.year):
            if len(g) < 200:
                continue
            comum = g[(g[["feriado", "vespera", "pos_feriado", "fim_ano"]] == 0).all(axis=1)]
            sem = comum.groupby("dia_semana").valor.mean()
            fds = sem.index.isin(["sáb", "dom"])
            vars_ = [v for v in ("feriado", "fim_ano") if g[v].sum() > 0]
            mod = smf.ols("valor ~ C(ano_mes) + C(dia_semana)" + "".join(f" + {v}" for v in vars_), data=g).fit()
            linhas.append({"serie": nome, "ano": ano, "dias": len(g), "nivel": g.valor.mean(),
                           "uteis_menos_fds": sem[~fds].mean() - sem[fds].mean(),
                           "feriado": mod.params.get("feriado", np.nan), "fim_ano": mod.params.get("fim_ano", np.nan),
                           "ruido": mod.resid.std()})
    return pd.DataFrame(linhas)


def perfil_semanal(series, cal) -> pd.DataFrame:
    """Desvio médio de cada dia da semana em relação à média do mesmo mês, nos dias comuns."""
    c = calendario_regressao(cal)
    linhas = []
    for nome, df in series.items():
        ind = nome.split("_")[1]
        d = df[["valor"]].join(c).dropna(subset=["valor"])
        d["valor"] *= FATOR[ind] if d.valor.max() < 3 else 1
        d = d[(d[["feriado", "vespera", "pos_feriado", "fim_ano"]] == 0).all(axis=1)]
        d["desvio"] = d.valor - d.groupby("ano_mes").valor.transform("mean")
        for per, (a, b) in PERIODOS.items():
            g = d.loc[a:b]
            if g.empty:
                continue
            m = g.groupby(g.index.dayofweek).desvio.mean()
            for dia, v in m.items():
                linhas.append({"serie": nome, "periodo": per, "dia": DIAS[dia], "desvio": v - m.mean()})
    return pd.DataFrame(linhas)


def calendario_extra(idx: pd.DatetimeIndex, feriado: pd.Series, fim_ano: pd.Series) -> pd.DataFrame:
    """Variáveis indicadoras das datas candidatas. Dias que já são feriado ou 24 a 31/12 ficam
    de fora, para não contar o mesmo efeito duas vezes."""
    dias = datas_especiais(range(idx.min().year, idx.max().year + 1))
    livre = (feriado == 0) & (fim_ano == 0)
    return pd.DataFrame({v: (idx.isin(pd.DatetimeIndex(dias[v])) & livre).astype(int) for v in EXTRAS}, index=idx)


def efeitos_extras(series, cal) -> pd.DataFrame:
    """Mesma regressão da análise diária (seção 4), com as datas candidatas. Dois períodos:
    2008–2024 (mais dias, mais poder) e 2022–2024 (comportamento recente)."""
    c = calendario_regressao(cal)
    c = c.join(calendario_extra(c.index, c.feriado, c.fim_ano))
    formula = ("valor ~ C(ano_mes) + C(dia_semana) + feriado + vespera + pos_feriado + fim_ano + "
               + " + ".join(EXTRAS))
    linhas = []
    for nome, df in series.items():
        ind = nome.split("_")[1]
        for per, ini in [("2008–2024", None), ("2022–2024", "2022-01-01")]:
            d = df[["valor"]].join(c).loc[ini:FIM_DECISAO].dropna(subset=["valor"])
            d["valor"] *= FATOR[ind] if d.valor.max() < 3 else 1
            mod = smf.ols(formula, data=d).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
            ic = mod.conf_int()
            for v, rot in EXTRAS.items():
                linhas.append({"serie": nome, "periodo": per, "efeito": rot, "variavel": v, "dias": int(d[v].sum()),
                               "coeficiente": mod.params[v], "ic95_inf": ic.loc[v, 0], "ic95_sup": ic.loc[v, 1],
                               "p_valor": mod.pvalues[v]})
    return pd.DataFrame(linhas)


# =============================== FIGURAS ===============================
def internacoes_mesmo_dia() -> pd.DataFrame:
    """Por ano de alta (SIH): proporção de internações com alta no mesmo dia (DIAS_PERM = 0) e o TMP
    com e sem elas. O TMP do SIH as inclui, como o do dashboard; aqui é só para entender o nível."""
    rd = sih._ler("sih", (sih.COMPL_ANO_FIM, sih.COMPL_MES_FIM))
    linhas = []
    for h in HOSPITAIS:
        d = sih._altas(rd[rd.CNES == sih.HOSPITAIS[h]])
        for ano, g in d.groupby(d.DT_SAIDA.dt.year):
            if h == "CISAM" and ano < 2015:   # falha de registro do CISAM entre 2012 e 2014
                continue
            zero = g.DIAS_PERM == 0
            linhas.append({"hospital": h, "ano": ano, "altas": len(g), "mesmo_dia_%": 100 * zero.mean(),
                           "tmp": g.DIAS_PERM.mean(), "tmp_sem_mesmo_dia": g.DIAS_PERM[~zero].mean()})
    return pd.DataFrame(linhas)


def fig_regimes(series, reg):
    fig, axes = plt.subplots(3, 2, figsize=(11, 8), sharex=True)
    for i, h in enumerate(HOSPITAIS):
        for j, ind in enumerate(INDICADORES):
            ax = axes[i, j]
            nome = f"{h}_{ind}"
            m = mensal(series[nome], ind)
            ax.axvspan(*PANDEMIA, color=FAIXA, zorder=0, lw=0)
            ax.axvspan(pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31"), color=FAIXA, zorder=0, lw=0)
            ax.plot(m.index, m.values, color=COR[h], lw=1.1)
            r = reg[(reg.serie == nome) & (reg.dados_ate == "2024")]
            for k, s in enumerate(r.itertuples()):
                ax.hlines(s.media, s.inicio, s.fim + pd.offsets.MonthEnd(0), color=TINTA, lw=1.8,
                          label="média de cada regime (dados até 2024)" if k == 0 else None)
            ax.set_title(f"{h} — {ind} ({'%' if ind == 'TOH' else 'dias'})")
            ax.xaxis.set_major_locator(mdates.YearLocator(2))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    for ax in axes[0]:
        ax.text(PANDEMIA[0] + (PANDEMIA[1] - PANDEMIA[0]) / 2, 1.0, "pandemia", transform=ax.get_xaxis_transform(),
                ha="center", va="bottom", fontsize=7.5, color=TINTA_2)
        ax.text(pd.Timestamp("2025-07-01"), 1.0, "validação", transform=ax.get_xaxis_transform(),
                ha="center", va="bottom", fontsize=7.5, color=TINTA_2)
    axes[0, 0].legend(loc="lower left", fontsize=7.5)
    fig.text(0.01, -0.01, "Série mensal e média de cada regime de nível (segmentação binária na média da série "
             "dessazonalizada, regimes de pelo menos 12 meses, só com dados até 2024). Faixas cinza: pandemia "
             "(mar/2020 a dez/2022) e 2025 (validação).", fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIG / "01_regimes_nivel.png")
    plt.close(fig)


def fig_comportamento(anual):
    """TOH: como o padrão semanal e os efeitos de calendário mudaram ano a ano."""
    medidas = [("nivel", "Nível (%)"), ("uteis_menos_fds", "Dias úteis − fim de semana (p.p.)"),
               ("feriado", "Efeito do feriado (p.p.)"), ("fim_ano", "Efeito de 24 a 31/12 (p.p.)")]
    fig, axes = plt.subplots(1, 4, figsize=(12, 3.4))
    for ax, (col, titulo) in zip(axes, medidas):
        ax.axvspan(PANDEMIA[0].year - 0.5, PANDEMIA[1].year + 0.5, color=FAIXA, zorder=0, lw=0)
        for h in HOSPITAIS:
            g = anual[(anual.serie == f"{h}_TOH") & (anual.ano <= FIM_DECISAO.year)]
            ax.plot(g.ano, g[col], color=COR[h], marker="o", ms=3.5, mec="white", mew=0.6, lw=1.6, label=h)
        if col != "nivel":
            ax.axhline(0, color=TINTA_2, lw=0.8)
        ax.set_title(titulo, fontsize=9)
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(4))
    alcas, rot = axes[0].get_legend_handles_labels()
    fig.legend(alcas, rot, loc="upper center", ncol=3, fontsize=8, bbox_to_anchor=(0.5, 1.08))
    fig.text(0.01, -0.03, "TOH, um ponto por ano (2008–2024). Efeitos estimados em cada ano por regressão com "
             "efeito do mês e do dia da semana. Faixa cinza: pandemia.", fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIG / "02_comportamento_por_ano.png")
    plt.close(fig)


def fig_semanal(perfil):
    fig, axes = plt.subplots(2, 3, figsize=(11, 5.4), sharex=True)
    for j, h in enumerate(HOSPITAIS):
        for i, ind in enumerate(INDICADORES):
            ax = axes[i, j]
            for per in PERIODOS:
                g = perfil[(perfil.serie == f"{h}_{ind}") & (perfil.periodo == per)].set_index("dia").reindex(DIAS)
                if g.desvio.isna().all():
                    continue
                traco, cor = ESTILO_PERIODO[per]
                ax.plot(range(7), g.desvio, traco, color=cor or COR[h], lw=2 if cor is None else 1.3,
                        marker="o" if cor is None else None, ms=4, mec="white", label=per)
            ax.axhline(0, color=TINTA_2, lw=0.8)
            ax.set_xticks(range(7), DIAS)
            ax.set_title(f"{h} — {ind}")
            ax.set_ylabel(f"{UNIDADE[ind]} acima da média", fontsize=7.5)
            if i == 0 and j == 0:
                ax.legend(loc="lower left", fontsize=7)
    fig.text(0.01, -0.01, "Desvio de cada dia da semana em relação à média do mês, só nos dias comuns (sem "
             "feriado, véspera, dia seguinte e fim de ano).", fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIG / "03_perfil_semanal_por_periodo.png")
    plt.close(fig)


def fig_extras(ext):
    e = ext[ext.periodo == "2008–2024"]
    rotulos = list(EXTRAS.values())
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2))
    for ax, ind in zip(axes, INDICADORES):
        for k, h in enumerate(HOSPITAIS):
            g = e[e.serie == f"{h}_{ind}"].set_index("efeito").loc[rotulos]
            y = np.arange(len(rotulos)) + (k - 1) * 0.22
            ax.hlines(y, g.ic95_inf, g.ic95_sup, color=COR[h], lw=1.6)
            ax.plot(g.coeficiente, y, "o", color=COR[h], ms=5, mec="white", mew=1, label=h)
        ax.axvline(0, color=TINTA_2, lw=0.8)
        ax.set_yticks(range(len(rotulos)), rotulos if ind == "TOH" else [""] * len(rotulos))
        ax.invert_yaxis()
        ax.grid(axis="y", visible=False)
        ax.set_title(f"{ind}: diferença para um dia comum ({UNIDADE[ind]})")
    alcas, rot = axes[0].get_legend_handles_labels()
    fig.legend(alcas, rot, loc="upper right", ncol=3, fontsize=8, bbox_to_anchor=(1.0, 1.06))
    fig.text(0.01, -0.02, "2008–2024. Regressão com efeito de cada mês, de cada dia da semana e dos feriados que já "
             "entram nos modelos; linha: intervalo de 95% (erros HAC).", fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIG / "04_datas_candidatas.png")
    plt.close(fig)


def fig_mesmo_dia(md):
    fig, axes = plt.subplots(2, 3, figsize=(11, 5.6), sharex=True, gridspec_kw={"height_ratios": [1.4, 1]})
    for j, h in enumerate(HOSPITAIS):
        g = md[md.hospital == h]
        for ax in axes[:, j]:
            ax.axvspan(2019.5, 2022.5, color=FAIXA, zorder=0, lw=0)
            ax.axvspan(2024.5, 2025.5, color=FAIXA, zorder=0, lw=0)
        ax = axes[0, j]
        ax.plot(g.ano, g.tmp, color=COR[h], lw=1.8, marker="o", ms=4, mec="white", label="TMP (todas as altas)")
        ax.plot(g.ano, g.tmp_sem_mesmo_dia, color=TINTA_2, lw=1.4, ls="--", marker="o", ms=3.5, mec="white",
                label="TMP sem as altas no mesmo dia")
        ax.set_title(f"{h} — TMP anual (dias)")
        ax.set_ylim(0, None)
        axes[1, j].bar(g.ano, g["mesmo_dia_%"], color=COR[h], width=0.7)
        axes[1, j].set_title("Altas no mesmo dia da internação (%)", fontsize=9)
        axes[1, j].set_ylim(0, 52)
        axes[1, j].set_xticks(range(2008, 2026, 4))
    axes[0, 0].legend(loc="lower left", fontsize=7.5)
    fig.text(0.01, -0.02, "SIH, por ano de alta. Altas no mesmo dia: DIAS_PERM = 0. Faixas cinza: pandemia e 2025 "
             "(validação). O CISAM começa em 2015 por causa da falha de registro de 2012–2014.",
             fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(FIG / "05_altas_mesmo_dia.png")
    plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    TAB.mkdir(parents=True, exist_ok=True)
    warnings.simplefilter("ignore")
    estilo()
    series, cal = carregar()

    reg = regimes(series)
    anual = comportamento_anual(series, cal)
    perfil = perfil_semanal(series, cal)
    ext = efeitos_extras(series, cal)
    reg.to_csv(TAB / "01_regimes_nivel.csv", index=False)
    anual.to_csv(TAB / "02_comportamento_anual.csv", index=False)
    perfil.to_csv(TAB / "03_perfil_semanal.csv", index=False)
    ext.to_csv(TAB / "04_datas_candidatas.csv", index=False)
    md = internacoes_mesmo_dia()
    md.to_csv(TAB / "05_altas_mesmo_dia.csv", index=False)

    fig_regimes(series, reg)
    fig_comportamento(anual)
    fig_semanal(perfil)
    fig_extras(ext)
    fig_mesmo_dia(md)

    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 300)
    f = lambda v: f"{v:.2f}"
    r = reg.assign(inicio=reg.inicio.dt.strftime("%m/%Y"), fim=reg.fim.dt.strftime("%m/%Y"))
    print("=== Regimes de nível ===");      print(r.to_string(index=False, float_format=f))
    print("\n=== Comportamento por ano ==="); print(anual.to_string(index=False, float_format=f))
    print("\n=== Perfil semanal ===")
    print(perfil.pivot_table(index=["serie", "periodo"], columns="dia", values="desvio")[DIAS].round(2).to_string())
    print("\n=== Datas candidatas ===")
    ext["txt"] = ext.apply(lambda x: f"{x.coeficiente:+.1f}{'*' if x.p_valor < 0.05 else ''}", axis=1)
    print(ext.pivot_table(index=["serie", "periodo"], columns="variavel", values="txt", aggfunc="first").to_string())
    print("\n=== Altas no mesmo dia ===")
    print(md.pivot_table(index="ano", columns="hospital", values=["mesmo_dia_%", "tmp", "tmp_sem_mesmo_dia"])
          .round(1).to_string())
    print(f"\nFiguras em {FIG}\nTabelas em {TAB}")


if __name__ == "__main__":
    main()
