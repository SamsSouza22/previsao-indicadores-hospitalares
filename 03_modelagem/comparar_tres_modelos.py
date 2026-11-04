"""
Os três modelos do desenho final, cada um na sua configuração, todos com todo o histórico e o
calendário base:
  DHR        com d = 1 fixo                                   (experimentos ..._d1)
  Prophet    tendência podendo mudar até 365 dias antes da origem (experimentos ..._tendencia365)
  LightGBM   alvo relativo ao nível e intervalo calibrado por CQR (experimentos-base)
mais as referências (ingênuo e ingênuo sazonal; no horizonte longo, também o ingênuo anual).

Não roda modelos: junta as previsões já gravadas pelos experimentos, nas (alvo, origem, horizonte)
em que os três têm previsão.

Validação em 2025 (61 origens, horizontes de 1 a 28 dias):
  - erro relativo, escore de Winkler relativo (95%) e cobertura de 80% e 95%, por série e horizonte;
  - teste de Diebold-Mariano entre cada par de modelos, nos dois critérios;
  - escolha por série: o modelo de menor erro; os que não diferem dele no erro (p >= 0,05) empatam
    com ele, e entre os empatados fica o de menor escore de Winkler.
Horizonte longo (origens em 2024, até 365 dias): erro, cobertura e Winkler por distância.
Sensibilidade do LightGBM: as variantes de hiperparâmetros (configuracao.LGB_VARIANTES) contra o
LightGBM do desenho final, nas mesmas previsões de 2025 (não mudam a escolha).
Combinação: a média das previsões e dos limites dos intervalos dos três modelos, avaliada na
validação de 2025 e no horizonte longo, como opção para a interface (não muda a escolha congelada).

Saídas:
  resultados/tres_modelos/tabelas/*.csv, inclusive sensibilidade_lightgbm.csv e combinacao.csv (não versionadas)
  resultados/tres_modelos/figuras/01_erro_por_horizonte.png, 02_cobertura.png,
                                  03_previsoes_2025.png, 04_erro_por_distancia.png

Uso (a partir da raiz do repositório, depois de rodar os experimentos):
  python 03_modelagem/comparar_tres_modelos.py
"""
from __future__ import annotations

from itertools import combinations

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from avaliar import COR, MARCADOR, winkler
from analise_series import TINTA, TINTA_2, estilo   # (avaliar põe 02_analise no caminho)
from comparar_horizonte_longo import ANUAL, ingenuo_anual
from comparar_inicio_treino import diebold_mariano
from configuracao import HOSPITAIS, LGB_VARIANTES, PASTA

SAIDA = PASTA / "resultados" / "tres_modelos"
DHR, PROPHET, LGB = "Regressão harmônica dinâmica", "Prophet", "LightGBM"
TRES = [DHR, PROPHET, LGB]
COMB = "Combinação"
NOME = {DHR: "DHR", PROPHET: "Prophet", LGB: "LightGBM", COMB: "Combinação"}
# modelo -> (experimento da validação, experimento do horizonte longo, módulo)
FONTES = {DHR: ("historico_completo_d1", "horizonte_longo_d1", "dhr"),
          PROPHET: ("historico_completo_tendencia365", "horizonte_longo_tendencia365", "prophet"),
          LGB: ("historico_completo", "horizonte_longo", "lightgbm")}
INGENUOS = ["Ingênuo", "Ingênuo sazonal"]
ALFA_EMPATE = 0.05
CHAVE = ["alvo", "origem", "horizonte"]
DISTANCIAS_LONGE = (182, 273, 365)   # 6 a 12 meses do último dado, no horizonte longo


def carregar(longo: bool) -> pd.DataFrame:
    """Previsões dos três modelos e das referências, no conjunto comum dos três."""
    partes = []
    for modelo, (exp_validacao, exp_longo, modulo) in FONTES.items():
        pasta = PASTA / "resultados" / (exp_longo if longo else exp_validacao) / "previsoes"
        for a in sorted(pasta.glob(f"*__{modulo}.csv")):
            p = pd.read_csv(a, parse_dates=["origem", "data"])
            partes.append(p[p.modelo == modelo])
    pasta = PASTA / "resultados" / ("horizonte_longo" if longo else "historico_completo") / "previsoes"
    partes += [pd.read_csv(a, parse_dates=["origem", "data"]) for a in sorted(pasta.glob("*__referencias.csv"))]
    p = pd.concat(partes, ignore_index=True).dropna(subset=["real"])
    tres = p[p.modelo.isin(TRES)].dropna(subset=["previsto"])
    n = tres.groupby(CHAVE).modelo.nunique()
    p = p.merge(n[n == len(TRES)].reset_index()[CHAVE], on=CHAVE).dropna(subset=["previsto"])
    if longo:
        info = p.drop_duplicates(CHAVE).drop(columns=["modelo", "previsto", "li80", "ls80", "li95", "ls95"])
        p = pd.concat([p, ingenuo_anual(info)], ignore_index=True).dropna(subset=["previsto"])
    return p


def metricas(p: pd.DataFrame) -> pd.DataFrame:
    """Por alvo, modelo e horizonte. As referências não têm intervalo: ficam sem cobertura e Winkler."""
    g = p.assign(erro=(p.previsto - p.real).abs(),
                 dentro80=p.real.between(p.li80, p.ls80).astype(float).where(p.li80.notna()),
                 dentro95=p.real.between(p.li95, p.ls95).astype(float).where(p.li95.notna()),
                 winkler95=winkler(p.real, p.li95, p.ls95, 95))
    m = (g.groupby(["hospital", "indicador", "janela", "alvo", "modelo", "horizonte"])
         .agg(n=("erro", "size"), mae=("erro", "mean"), media_real=("real", "mean"),
              cobertura80=("dentro80", "mean"), cobertura95=("dentro95", "mean"), winkler95=("winkler95", "mean"))
         .reset_index())
    m["erro_relativo_%"] = 100 * m.mae / m.media_real
    m["winkler_relativo_%"] = 100 * m.winkler95 / m.media_real
    m["cobertura_80_%"] = 100 * m.cobertura80
    m["cobertura_95_%"] = 100 * m.cobertura95
    return m.drop(columns=["cobertura80", "cobertura95"])


def resumo(m: pd.DataFrame) -> pd.DataFrame:
    """Por série (hospital × indicador) e modelo: médias nos horizontes."""
    colunas = ["erro_relativo_%", "winkler_relativo_%", "cobertura_80_%", "cobertura_95_%"]
    return m.groupby(["hospital", "indicador", "modelo"])[colunas].mean().reset_index()


def perdas_por_origem(p: pd.DataFrame, criterio: str) -> pd.Series:
    """Perda de cada previsão (erro absoluto ou Winkler) dividida pela média observada do alvo no
    horizonte, e depois a média dos horizontes em cada origem (a série do teste de Diebold-Mariano)."""
    escala = p.groupby(["alvo", "horizonte"]).real.mean()
    perda = (p.previsto - p.real).abs() if criterio == "erro" else winkler(p.real, p.li95, p.ls95, 95)
    p = p.assign(perda=perda / p.set_index(["alvo", "horizonte"]).index.map(escala).to_numpy())
    return p.groupby(["hospital", "indicador", "modelo", "origem"]).perda.mean()


def pares(p: pd.DataFrame) -> pd.DataFrame:
    """Teste de Diebold-Mariano entre cada par de modelos, por série e critério. variacao_% = quanto
    a perda média de A fica acima (+) ou abaixo (−) da de B."""
    linhas = []
    for criterio in ("erro", "winkler"):
        s = perdas_por_origem(p[p.modelo.isin(TRES)], criterio).unstack("modelo")
        for (h, ind), g in s.groupby(level=["hospital", "indicador"]):
            for a, b in combinations(TRES, 2):
                d = (g[a] - g[b]).dropna().to_numpy()
                linhas.append({"criterio": criterio, "hospital": h, "indicador": ind, "A": a, "B": b,
                               "variacao_%": 100 * (g[a].mean() / g[b].mean() - 1),
                               "p_valor": diebold_mariano(d, lag=4)})
    return pd.DataFrame(linhas)


def escolha(r: pd.DataFrame, dm: pd.DataFrame) -> pd.DataFrame:
    """Menor erro; quem não difere dele no erro (p >= ALFA_EMPATE) empata, e entre os empatados fica
    o de menor Winkler. O erro vem primeiro porque é o que a interface mostra como previsão; o
    intervalo decide quando a diferença de erro cabe no ruído."""
    linhas = []
    erro = dm[dm.criterio == "erro"]
    for (h, ind), g in r[r.modelo.isin(TRES)].groupby(["hospital", "indicador"]):
        melhor = g.loc[g["erro_relativo_%"].idxmin()].modelo
        def p_contra(m):
            x = erro[(erro.hospital == h) & (erro.indicador == ind) & (erro.A.isin([m, melhor])) & (erro.B.isin([m, melhor]))]
            return x.p_valor.iloc[0]
        empatados = [melhor] + [m for m in TRES if m != melhor and p_contra(m) >= ALFA_EMPATE]
        e = g[g.modelo.isin(empatados)]
        escolhido = e.loc[e["winkler_relativo_%"].idxmin()]
        linhas.append({"hospital": h, "indicador": ind, "menor_erro": melhor, "empatados": ", ".join(NOME[m] for m in empatados),
                       "escolhido": escolhido.modelo, "erro_relativo_%": escolhido["erro_relativo_%"],
                       "winkler_relativo_%": escolhido["winkler_relativo_%"], "cobertura_95_%": escolhido["cobertura_95_%"]})
    return pd.DataFrame(linhas)


def contra_ingenuo(m: pd.DataFrame) -> pd.DataFrame:
    """Variação do erro de cada modelo contra a melhor das previsões ingênuas, por alvo e horizonte (%)."""
    ref = m[m.modelo.isin(INGENUOS)].groupby(["alvo", "horizonte"])["erro_relativo_%"].min().rename("ingenuo")
    x = m[m.modelo.isin(TRES)].join(ref, on=["alvo", "horizonte"])
    return x.assign(variacao_ingenuo_pct=100 * (x["erro_relativo_%"] / x.ingenuo - 1))


def combinar(p: pd.DataFrame) -> pd.DataFrame:
    """Combinação dos três modelos: em cada (alvo, origem, horizonte), a média das previsões e a média
    de cada limite dos intervalos (média de quantis). É a forma mais simples de combinação, sem pesos
    estimados, e por isso não usa os dados de avaliação para nada."""
    t = p[p.modelo.isin(TRES)]
    chaves = CHAVE + ["data", "real", "hospital", "indicador", "janela"]
    return (t.groupby(chaves, as_index=False)[["previsto", "li80", "ls80", "li95", "ls95"]].mean()
            .assign(modelo=COMB))


def avaliar_combinacao(p: pd.DataFrame, esc: pd.DataFrame) -> pd.DataFrame:
    """Erro, Winkler e cobertura da combinação por série, e a variação contra o modelo escolhido, com o
    teste de Diebold-Mariano."""
    pc = pd.concat([p, combinar(p)], ignore_index=True)
    r = resumo(metricas(pc))
    linhas = []
    for _, e in esc.iterrows():
        h, ind = e.hospital, e.indicador
        linha = {"hospital": h, "indicador": ind, "escolhido": NOME[e.escolhido]}
        for mod in TRES + [COMB]:
            x = r[(r.hospital == h) & (r.indicador == ind) & (r.modelo == mod)].iloc[0]
            linha[f"erro_{NOME[mod]}"] = x["erro_relativo_%"]
            linha[f"winkler_{NOME[mod]}"] = x["winkler_relativo_%"]
            linha[f"cob95_{NOME[mod]}"] = x["cobertura_95_%"]
        for criterio in ("erro", "winkler"):
            perdas = perdas_por_origem(pc[pc.modelo.isin([COMB, e.escolhido])], criterio).loc[(h, ind)].unstack("modelo")
            d = (perdas[COMB] - perdas[e.escolhido]).dropna().to_numpy()
            linha[f"variacao_{criterio}_vs_escolhido_%"] = 100 * (perdas[COMB].mean() / perdas[e.escolhido].mean() - 1)
            linha[f"p_{criterio}"] = diebold_mariano(d, lag=4)
        linhas.append(linha)
    return pd.DataFrame(linhas)


def sensibilidade(p: pd.DataFrame) -> pd.DataFrame | None:
    """LightGBM com outros hiperparâmetros (configuracao.LGB_VARIANTES), nas mesmas (alvo, origem,
    horizonte) do LightGBM do desenho final: erro, Winkler e cobertura por série, e a variação do
    erro e do Winkler contra o desenho final, com o teste de Diebold-Mariano. None se faltar rodar
    alguma variante."""
    base = p[p.modelo == LGB]
    partes = [base.assign(modelo="desenho final")]
    for v in LGB_VARIANTES:
        arqs = sorted((PASTA / "resultados" / f"historico_completo_lgb_{v}" / "previsoes").glob("*__lightgbm.csv"))
        if len(arqs) < base.alvo.nunique():
            return None
        q = pd.concat((pd.read_csv(a, parse_dates=["origem", "data"]) for a in arqs), ignore_index=True)
        partes.append(q.merge(base[CHAVE], on=CHAVE).assign(modelo=v))
    s = pd.concat(partes, ignore_index=True)
    r = resumo(metricas(s))
    for criterio in ("erro", "winkler"):
        perdas = perdas_por_origem(s, criterio).unstack("modelo")
        for v in LGB_VARIANTES:
            for (h, ind), g in perdas.groupby(level=["hospital", "indicador"]):
                d = (g[v] - g["desenho final"]).dropna().to_numpy()
                linha = (r.hospital == h) & (r.indicador == ind) & (r.modelo == v)
                r.loc[linha, f"variacao_{criterio}_%"] = 100 * (g[v].mean() / g["desenho final"].mean() - 1)
                r.loc[linha, f"p_{criterio}"] = diebold_mariano(d, lag=4)
    return r.rename(columns={"modelo": "variante"})


def _rotulo(ind: str, hosp: str, janela: int | None = None) -> str:
    return f"{hosp} — {ind}" + ("" if not janela or janela == 1 else f" de {janela} dias")


def fig_erro_por_horizonte(m: pd.DataFrame):
    """Erro relativo por horizonte: TOH (antecedência) e TMP (janela prevista), um painel por hospital."""
    fig, axes = plt.subplots(2, 3, figsize=(12.5, 6.4))
    for i, ind in enumerate(["TOH", "TMP"]):
        for j, h in enumerate(HOSPITAIS):
            ax = axes[i, j]
            s = m[(m.hospital == h) & (m.indicador == ind)]
            hs = sorted(s.horizonte.unique())
            ing = s[s.modelo.isin(INGENUOS)].groupby("horizonte")["erro_relativo_%"].min().reindex(hs)
            ax.plot(range(len(hs)), ing, color=TINTA_2, ls=":", marker="x", ms=5, lw=1.4, label="Melhor ingênuo")
            for mod in TRES:
                g = s[s.modelo == mod].set_index("horizonte").reindex(hs)
                ax.plot(range(len(hs)), g["erro_relativo_%"], color=COR[mod], marker=MARCADOR[mod], ms=5, lw=1.8,
                        label=NOME[mod])
            ax.set_xticks(range(len(hs)), [str(x) for x in hs])
            ax.set_ylim(bottom=0)
            ax.set_title(f"{h} — {ind}")
            ax.set_ylabel("erro relativo médio (%)", fontsize=8)
            ax.set_xlabel("antecedência (dias)" if ind == "TOH" else "janela prevista (dias)", fontsize=8)
    alcas, rot = axes[0, 0].get_legend_handles_labels()
    fig.legend(alcas, rot, loc="upper center", ncol=4, fontsize=8.5, bbox_to_anchor=(0.5, 1.04))
    fig.text(0.01, -0.02, "Validação em 2025, 61 origens. DHR com d = 1; Prophet com tendência flexível até 365 dias antes "
             "da origem; LightGBM com intervalo calibrado. Todos com todo o histórico. Melhor ingênuo: o menor erro entre "
             "o ingênuo e o ingênuo sazonal.", fontsize=7.5, color=TINTA_2, wrap=True)
    fig.tight_layout()
    fig.savefig(SAIDA / "figuras" / "01_erro_por_horizonte.png")
    plt.close(fig)


def fig_cobertura(r: pd.DataFrame):
    """Cobertura dos intervalos de 80% e 95% por série e modelo, contra o nível nominal."""
    series = [(h, ind) for ind in ("TOH", "TMP") for h in HOSPITAIS]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.9), sharey=True)
    for ax, nivel in zip(axes, (80, 95)):
        ax.axvline(nivel, color=TINTA_2, lw=1, ls="--")
        ax.text(nivel, -0.6, f"nominal {nivel}%", fontsize=7.5, color=TINTA_2, ha="center")
        for k, mod in enumerate(TRES):
            g = r[r.modelo == mod].set_index(["hospital", "indicador"]).reindex(series)
            ax.scatter(g[f"cobertura_{nivel}_%"], np.arange(len(series)) + (k - 1) * 0.18, color=COR[mod],
                       marker=MARCADOR[mod], s=36, label=NOME[mod], zorder=3)
        ax.set_yticks(range(len(series)), [f"{ind} {h}" for h, ind in series])
        ax.set_title(f"Intervalo de {nivel}%")
        ax.set_xlabel("cobertura em 2025 (%)", fontsize=8)
    axes[0].invert_yaxis()   # eixo compartilhado: inverte uma vez só (primeira série em cima)
    axes[0].legend(loc="lower left", fontsize=8)
    fig.tight_layout()
    fig.savefig(SAIDA / "figuras" / "02_cobertura.png")
    plt.close(fig)


def fig_previsoes(p: pd.DataFrame, esc: pd.DataFrame):
    """Valor observado e previsão do modelo escolhido, feita 7 dias antes, ao longo de 2025, com os
    intervalos de 80% e 95%. É o que a interface vai mostrar para cada série."""
    fig, axes = plt.subplots(2, 3, figsize=(12.5, 6.2), sharex=True)
    for i, (ind, sufixo) in enumerate([("TOH", "TOH"), ("TMP", "TMP_7d")]):
        for j, h in enumerate(HOSPITAIS):
            ax = axes[i, j]
            mod = esc[(esc.hospital == h) & (esc.indicador == ind)].escolhido.iloc[0]
            g = p[(p.alvo == f"{h}_{sufixo}") & (p.modelo == mod) & (p.horizonte == 7)].sort_values("data")
            ax.fill_between(g.data, g.li95, g.ls95, color=COR[mod], alpha=0.15, lw=0, label="intervalo de 95%")
            ax.fill_between(g.data, g.li80, g.ls80, color=COR[mod], alpha=0.30, lw=0, label="intervalo de 80%")
            ax.plot(g.data, g.real, color=TINTA, lw=1.1, label="observado")
            ax.plot(g.data, g.previsto, color=COR[mod], lw=1.5, label="previsto")
            ax.set_title(f"{h} — {'TOH do dia (%)' if ind == 'TOH' else 'TMP dos 7 dias (dias)'} · {NOME[mod]}", fontsize=9.5)
            ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%y"))
    axes[0, 0].legend(loc="lower left", fontsize=7.5)
    fig.text(0.01, -0.01, "Previsões feitas 7 dias antes, em cada origem de 2025 (a cada 6 dias), pelo modelo escolhido "
             "para a série.", fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(SAIDA / "figuras" / "03_previsoes_2025.png")
    plt.close(fig)


def fig_erro_por_distancia(m: pd.DataFrame):
    """Erro relativo por distância até a data prevista, origens em 2024: TOH e TMP de 7 dias."""
    fig, axes = plt.subplots(2, 3, figsize=(12.5, 6.4))
    for i, (ind, janela) in enumerate([("TOH", 1), ("TMP", 7)]):
        for j, h in enumerate(HOSPITAIS):
            ax = axes[i, j]
            s = m[(m.hospital == h) & (m.indicador == ind) & (m.janela == janela)]
            dist = sorted(s.horizonte.unique())
            for mod, cor, marca, traco, nome in [("Ingênuo", TINTA_2, "x", ":", "Ingênuo"),
                                                 (ANUAL, TINTA_2, "+", "--", "Ingênuo anual")]:
                g = s[s.modelo == mod].set_index("horizonte").reindex(dist)
                ax.plot(range(len(dist)), g["erro_relativo_%"], color=cor, marker=marca, ls=traco, ms=5, lw=1.3, label=nome)
            for mod in TRES:
                g = s[s.modelo == mod].set_index("horizonte").reindex(dist)
                ax.plot(range(len(dist)), g["erro_relativo_%"], color=COR[mod], marker=MARCADOR[mod], ms=5, lw=1.8,
                        label=NOME[mod])
            ax.set_xticks(range(len(dist)), [str(d) for d in dist], fontsize=7.5)
            ax.axvline(dist.index(28 if 28 in dist else janela) + 0.5, color=TINTA_2, lw=0.8)
            ax.set_ylim(bottom=0)
            ax.set_title(_rotulo(ind, h, janela))
            ax.set_ylabel("erro relativo médio (%)", fontsize=8)
            if i == 1:
                ax.set_xlabel("distância até a data prevista (dias)", fontsize=8)
    alcas, rot = axes[0, 0].get_legend_handles_labels()
    fig.legend(alcas, rot, loc="upper center", ncol=5, fontsize=8.5, bbox_to_anchor=(0.5, 1.04))
    fig.text(0.01, -0.02, "Origens em 2024, sem dados novos depois da origem. À esquerda da linha vertical, as distâncias "
             "da validação principal; à direita, de 2 meses a 1 ano. No TMP, a distância vai até o fim da janela.",
             fontsize=7.5, color=TINTA_2, wrap=True)
    fig.tight_layout()
    fig.savefig(SAIDA / "figuras" / "04_erro_por_distancia.png")
    plt.close(fig)


def main():
    (SAIDA / "figuras").mkdir(parents=True, exist_ok=True)
    (SAIDA / "tabelas").mkdir(parents=True, exist_ok=True)
    estilo()
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 300)

    p = carregar(longo=False)
    m = metricas(p)
    r = resumo(m)
    dm = pares(p)
    esc = escolha(r, dm)
    ing = contra_ingenuo(m)
    for nome, t in [("metricas_por_horizonte", m), ("resumo_por_serie", r), ("diebold_mariano", dm),
                    ("escolha", esc), ("contra_ingenuo", ing)]:
        t.to_csv(SAIDA / "tabelas" / f"{nome}.csv", index=False)
    fig_erro_por_horizonte(m)
    fig_cobertura(r[r.modelo.isin(TRES)])
    fig_previsoes(p, esc)

    print("Previsões por (alvo, modelo, horizonte):", m.groupby("modelo").n.agg(["min", "max"]).to_dict("index"))
    for c, casas in [("erro_relativo_%", 2), ("winkler_relativo_%", 1), ("cobertura_80_%", 0), ("cobertura_95_%", 0)]:
        print(f"\n=== {c}, média dos horizontes ===")
        print(r.pivot_table(index=["hospital", "indicador"], columns="modelo", values=c).round(casas).to_string())
    print("\n=== Diebold-Mariano entre pares ===")
    print(dm.round(3).to_string(index=False))
    print(f"\n=== Escolha (menor erro; empate se p >= {ALFA_EMPATE}, desempate pelo Winkler) ===")
    print(esc.round(2).to_string(index=False))
    print("\n=== Variação contra o melhor ingênuo (%), por horizonte ===")
    print(ing.pivot_table(index=["hospital", "indicador", "modelo"], columns="horizonte",
                          values="variacao_ingenuo_pct").round(0).to_string())
    print("\n=== Erro relativo por horizonte (%) ===")
    print(m[m.modelo.isin(TRES + INGENUOS)].pivot_table(index=["hospital", "indicador", "modelo"], columns="horizonte",
                                                         values="erro_relativo_%").round(1).to_string())

    comb = avaliar_combinacao(p, esc)
    comb.to_csv(SAIDA / "tabelas" / "combinacao.csv", index=False)
    print("\n=== Combinação dos três modelos (média) contra o escolhido, validação de 2025 ===")
    print(comb.round(3).to_string(index=False))

    sens = sensibilidade(p)
    if sens is None:
        print("\nSensibilidade do LightGBM: falta rodar alguma variante (historico_completo_lgb_*).")
    else:
        sens.to_csv(SAIDA / "tabelas" / "sensibilidade_lightgbm.csv", index=False)
        print("\n=== Sensibilidade do LightGBM aos hiperparâmetros (validação de 2025) ===")
        for c, casas in [("erro_relativo_%", 2), ("winkler_relativo_%", 1), ("cobertura_95_%", 0),
                         ("variacao_erro_%", 1), ("p_erro", 3), ("variacao_winkler_%", 1), ("p_winkler", 3)]:
            print(f"\n{c}:")
            print(sens.pivot_table(index=["hospital", "indicador"], columns="variante", values=c).round(casas).to_string())

    # o horizonte longo só roda com o Prophet gravado em todos os alvos
    feitos = len(list((PASTA / "resultados" / FONTES[PROPHET][1] / "previsoes").glob("*__prophet.csv")))
    if feitos < len(list((PASTA / "resultados" / FONTES[LGB][1] / "previsoes").glob("*__lightgbm.csv"))):
        print(f"\nHorizonte longo: falta rodar {FONTES[PROPHET][1]}.")
        return
    pl = carregar(longo=True)
    pl = pd.concat([pl, combinar(pl)], ignore_index=True)
    ml = metricas(pl)
    ml.to_csv(SAIDA / "tabelas" / "horizonte_longo_por_distancia.csv", index=False)
    fig_erro_por_distancia(ml)
    # A mesma regra de escolha aplicada ao uso longe do último dado (6 a 12 meses, como no HUOC e no
    # PROCAPE com o SIH atrasado), só com dados de antes de 2026. Não muda a escolha congelada: é a
    # regra proposta para o próximo ciclo de reprocessamento (monografia, Seção 3.7.2).
    longe = pl[pl.horizonte.isin(DISTANCIAS_LONGE)]
    rl = resumo(metricas(longe))
    escl = escolha(rl, pares(longe)).merge(
        rl[rl.modelo == ANUAL][["hospital", "indicador", "erro_relativo_%"]]
        .rename(columns={"erro_relativo_%": "erro_ingenuo_anual_%"}), on=["hospital", "indicador"])
    escl.to_csv(SAIDA / "tabelas" / "escolha_longe_do_ultimo_dado.csv", index=False)
    print(f"\n=== Escolha pela mesma regra a {min(DISTANCIAS_LONGE)}-{max(DISTANCIAS_LONGE)} dias do último dado ===")
    print(rl.pivot_table(index=["hospital", "indicador"], columns="modelo", values="erro_relativo_%").round(2).to_string())
    print(escl.round(2).to_string(index=False))

    ml["faixa"] = pd.cut(ml.horizonte, [0, 28, 91, 365], labels=["1-28", "60-91", "182-365"])
    for c, casas in [("erro_relativo_%", 1), ("cobertura_95_%", 0), ("winkler_relativo_%", 0)]:
        for ind, janela in [("TOH", 1), ("TMP", 7), ("TMP", 28)]:
            t = (ml[(ml.indicador == ind) & (ml.janela == janela)]
                 .groupby(["hospital", "modelo", "faixa"], observed=True)[c].mean().unstack("faixa"))
            print(f"\n=== Horizonte longo: {c}, {_rotulo(ind, '', janela).strip(' —')} ===")
            print(t.round(casas).to_string())


if __name__ == "__main__":
    main()
