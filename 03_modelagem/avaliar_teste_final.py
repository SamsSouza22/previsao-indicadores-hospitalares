"""
Avaliação do teste final: as configurações congeladas, ajustadas uma única vez com os dados até
31/12/2025, contra os valores observados de 2026: a TOH do CISAM de jan a set/2026 (boletins) e,
do SIH, a TOH do HUOC e do PROCAPE e o TMP dos três hospitais de jan a abr/2026.

As configurações vêm de configuracoes_congeladas.json, gravado ANTES de rodar o teste final:
  {"congelado_em": "AAAA-MM-DD",
   "configuracoes": [{"nome": "LightGBM (escolhido)", "alvo": "CISAM_TOH", "experimento": "historico_completo",
                      "modelo": "LightGBM", "modulo": "lightgbm"}, ...]}
O nome marca o modelo escolhido de cada série; os outros entram só como comparação.

Passos:
  1. congelar: gravar configuracoes_congeladas.json e fazer o commit;
  2. rodar cada configuração e as referências (uma vez, no experimento historico_completo):
       python 03_modelagem/rodar_teste.py --teste-final --experimento <experimento> --modelos <modulo>
       python 03_modelagem/rodar_teste.py --teste-final --experimento historico_completo --modelos referencias
  3. python 03_modelagem/avaliar_teste_final.py

Métricas por faixa de distância até a data prevista (1-28, 29-91, 92-182 e 183-273 dias) e no
período todo: erro relativo, cobertura dos intervalos de 80% e 95% e Winkler relativo. Com uma só
origem, as previsões de dias vizinhos são muito correlacionadas: o resultado é descritivo, sem
teste de significância.

Saídas:
  resultados/teste_final/tabelas/erro_por_faixa.csv, resumo_escolhido.csv (não versionadas)
  resultados/teste_final/figuras/01_previsoes_2026.png

Com --movel, avalia o teste final com origem móvel (rodar_teste.py --teste-final-movel): as mesmas
configurações, reajustadas a cada 6 dias ao longo de 2026 e prevendo de 1 a 28 dias, como na
validação. Compara, por série, o erro de 2026 com o de 2025 e com o melhor ingênuo (o menor entre o
ingênuo e o ingênuo sazonal, como na validação), e mostra a combinação dos três modelos só como
informação. Saída: resultados/teste_final_movel/tabelas/resumo_por_serie.csv, por_horizonte.csv.
"""
from __future__ import annotations

import json
import os
import sys

os.environ["TCC_TESTE_FINAL"] = "1"   # antes de importar a configuração
MOVEL = "--movel" in sys.argv
if MOVEL:
    os.environ["TCC_TESTE_FINAL_MOVEL"] = "1"

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from avaliar import COR, winkler  # noqa: E402
from analise_series import TINTA, TINTA_2, estilo  # noqa: E402  (avaliar põe 02_analise no caminho)
from configuracao import HOSPITAIS, PASTA, TESTE_INI  # noqa: E402
from dados import alvos  # noqa: E402

CONGELADAS = PASTA / "configuracoes_congeladas.json"
SAIDA = PASTA / "resultados" / ("teste_final_movel" if MOVEL else "teste_final")
FAIXAS = [(1, 28), (29, 91), (92, 182), (183, 273)]
INGENUOS = ["Ingênuo", "Ingênuo sazonal"]
ANUAL = "Ingênuo anual"


def carregar() -> pd.DataFrame:
    cfg = json.loads(CONGELADAS.read_text())
    partes = []
    for c in cfg["configuracoes"]:
        p = pd.read_csv(SAIDA / c["experimento"] / "previsoes" / f"{c['alvo']}__{c['modulo']}.csv",
                        parse_dates=["origem", "data"])
        partes.append(p[p.modelo == c["modelo"]].assign(configuracao=c["nome"]))
    alvos_testados = {c["alvo"] for c in cfg["configuracoes"]}
    for a in alvos_testados:
        r = pd.read_csv(SAIDA / "historico_completo" / "previsoes" / f"{a}__referencias.csv",
                        parse_dates=["origem", "data"])
        partes.append(r.assign(configuracao=r.modelo))
        y = next(x for x in alvos() if x.nome == a).y
        anual = r.drop_duplicates(["alvo", "horizonte"]).copy()
        anual["previsto"] = [y.get(d - pd.Timedelta(days=364), np.nan) for d in anual.data]
        partes.append(anual.assign(modelo="Ingênuo anual", configuracao="Ingênuo anual",
                                   li80=np.nan, ls80=np.nan, li95=np.nan, ls95=np.nan))
    return pd.concat(partes, ignore_index=True).dropna(subset=["real", "previsto"])


def metricas(p: pd.DataFrame) -> pd.DataFrame:
    """Por alvo, configuração e faixa de distância, e no período todo (faixa "todos")."""
    tem_int = p.li95.notna()
    p = p.assign(erro=(p.previsto - p.real).abs(),
                 dentro80=p.real.between(p.li80, p.ls80).astype(float).where(tem_int),
                 dentro95=p.real.between(p.li95, p.ls95).astype(float).where(tem_int),
                 winkler95=winkler(p.real, p.li95, p.ls95, 95),
                 faixa=pd.cut(p.horizonte, [0] + [b for _, b in FAIXAS],
                              labels=[f"{a}-{b}" for a, b in FAIXAS]).astype(str))
    m = (pd.concat([p, p.assign(faixa="todos")])
         .groupby(["alvo", "configuracao", "modelo", "faixa"])
         .agg(n=("erro", "size"), mae=("erro", "mean"), media_real=("real", "mean"), cobertura_80=("dentro80", "mean"),
              cobertura_95=("dentro95", "mean"), winkler_95=("winkler95", "mean")).reset_index())
    m["erro_relativo_%"] = 100 * m.mae / m.media_real
    m["winkler_relativo_%"] = 100 * m.winkler_95 / m.media_real
    m["cobertura_80_%"] = 100 * m.cobertura_80
    m["cobertura_95_%"] = 100 * m.cobertura_95
    return m.drop(columns=["cobertura_80", "cobertura_95"])


def resumo_escolhido(m: pd.DataFrame) -> pd.DataFrame:
    """Por alvo e faixa: o erro do modelo escolhido, o menor erro entre os três modelos, o melhor
    ingênuo (ingênuo ou ingênuo sazonal), o ingênuo anual e a cobertura do escolhido."""
    linhas = []
    for (alvo, faixa), g in m.groupby(["alvo", "faixa"]):
        esc = g[g.configuracao.str.endswith("(escolhido)")].iloc[0]
        modelos = g[~g.modelo.isin(INGENUOS + [ANUAL])]
        melhor = modelos.loc[modelos["erro_relativo_%"].idxmin()]
        ing = g[g.modelo.isin(INGENUOS)]["erro_relativo_%"].min()
        anual = g[g.modelo == ANUAL]["erro_relativo_%"].min()
        linhas.append({"alvo": alvo, "faixa": faixa, "n": esc.n, "escolhido": esc.modelo,
                       "erro_escolhido_%": esc["erro_relativo_%"], "melhor_modelo": melhor.modelo,
                       "erro_melhor_%": melhor["erro_relativo_%"], "erro_ingenuo_%": ing, "erro_ingenuo_anual_%": anual,
                       "cobertura_80_%": esc["cobertura_80_%"], "cobertura_95_%": esc["cobertura_95_%"],
                       "winkler_relativo_%": esc["winkler_relativo_%"]})
    return pd.DataFrame(linhas)


def fig_previsoes(p: pd.DataFrame):
    """Previsão do modelo escolhido, feita em 31/12/2025 para todos os dias seguintes, contra o
    observado: TOH do dia e TMP de 7 dias, um painel por hospital. Antes da origem, o observado
    dos últimos meses de 2025, para dar o contexto."""
    y = {a.nome: a.y for a in alvos()}
    esc = p[p.configuracao.str.endswith("(escolhido)")]
    fig, axes = plt.subplots(2, 3, figsize=(12.5, 6.2))
    for i, (ind, sufixo) in enumerate([("TOH", "TOH"), ("TMP", "TMP_7d")]):
        for j, h in enumerate(HOSPITAIS):
            ax = axes[i, j]
            alvo = f"{h}_{sufixo}"
            g = esc[esc.alvo == alvo].sort_values("data")
            if g.empty:
                ax.set_visible(False)
                continue
            mod = g.modelo.iloc[0]
            antes = y[alvo].loc[TESTE_INI - pd.Timedelta(days=92):TESTE_INI - pd.Timedelta(days=1)]
            depois = y[alvo].loc[TESTE_INI:g.data.max()]
            ax.fill_between(g.data, g.li95, g.ls95, color=COR[mod], alpha=0.15, lw=0, label="intervalo de 95%")
            ax.fill_between(g.data, g.li80, g.ls80, color=COR[mod], alpha=0.30, lw=0, label="intervalo de 80%")
            ax.plot(antes.index, antes.values, color=TINTA_2, lw=0.9, label="observado antes da origem")
            ax.plot(depois.index, depois.values, color=TINTA, lw=0.9, label="observado em 2026")
            ax.plot(g.data, g.previsto, color=COR[mod], lw=1.6, label="previsto")
            ax.axvline(TESTE_INI - pd.Timedelta(days=1), color=TINTA_2, lw=0.8, ls="--")
            nome = "DHR" if mod.startswith("Regressão") else mod
            ax.set_title(f"{h} — {'TOH do dia (%)' if ind == 'TOH' else 'TMP dos 7 dias (dias)'} · {nome}", fontsize=9.5)
            ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[10, 1, 4, 7]))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%y"))
    axes[0, 0].legend(loc="lower left", fontsize=7)
    fig.text(0.01, -0.01, "Uma única previsão, feita em 31/12/2025 (linha tracejada) com os dados até essa data, para "
             "cada dia seguinte. TOH do CISAM até set/2026 (boletins); as demais séries até abr/2026 (SIH).",
             fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(SAIDA / "figuras" / "01_previsoes_2026.png")
    plt.close(fig)


def main():
    (SAIDA / "tabelas").mkdir(parents=True, exist_ok=True)
    (SAIDA / "figuras").mkdir(parents=True, exist_ok=True)
    estilo()
    p = carregar()
    m = metricas(p)
    r = resumo_escolhido(m)
    m.to_csv(SAIDA / "tabelas" / "erro_por_faixa.csv", index=False)
    r.to_csv(SAIDA / "tabelas" / "resumo_escolhido.csv", index=False)
    fig_previsoes(p)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 400)
    for c, casas in [("erro_relativo_%", 1), ("cobertura_80_%", 0), ("cobertura_95_%", 0), ("winkler_relativo_%", 0)]:
        print(f"\n=== {c} por faixa de distância (dias) ===")
        print(m.pivot_table(index=["alvo", "configuracao"], columns="faixa", values=c).round(casas).to_string())
    print("\n=== Modelo escolhido contra as referências ===")
    print(r.round(1).to_string(index=False))


def main_movel():
    """Teste final com origem móvel: métricas por horizonte e por série, como na validação."""
    from comparar_tres_modelos import COMB, combinar
    (SAIDA / "tabelas").mkdir(parents=True, exist_ok=True)
    p = carregar()
    p = p[p.modelo != ANUAL]
    escolhidos = p[p.configuracao.str.endswith("(escolhido)")][["alvo", "modelo"]].drop_duplicates()
    escolhidos = dict(zip(escolhidos.alvo, escolhidos.modelo))
    p = pd.concat([p, combinar(p.drop(columns="configuracao"))], ignore_index=True)
    g = p.assign(erro=(p.previsto - p.real).abs(), dentro95=p.real.between(p.li95, p.ls95).astype(float).where(p.li95.notna()),
                 winkler95=winkler(p.real, p.li95, p.ls95, 95), periodo=np.where(p.origem < "2026-05-01", "jan-abr", "mai-set"))
    def por_horizonte(d):
        m = (d.groupby(["hospital", "indicador", "alvo", "modelo", "horizonte"])
             .agg(n=("erro", "size"), mae=("erro", "mean"), media_real=("real", "mean"), cobertura95=("dentro95", "mean"),
                  winkler95=("winkler95", "mean")).reset_index())
        m["erro_relativo_%"] = 100 * m.mae / m.media_real
        m["winkler_relativo_%"] = 100 * m.winkler95 / m.media_real
        m["cobertura_95_%"] = 100 * m.cobertura95
        return m
    m = por_horizonte(g)
    m.to_csv(SAIDA / "tabelas" / "por_horizonte.csv", index=False)
    validacao = pd.read_csv(PASTA / "resultados" / "tres_modelos" / "tabelas" / "resumo_por_serie.csv")
    linhas = []
    for (h, ind), s in m.groupby(["hospital", "indicador"]):
        alvo0 = s.alvo.iloc[0]
        esc = escolhidos[alvo0]
        media = s.groupby("modelo")[["erro_relativo_%", "winkler_relativo_%", "cobertura_95_%"]].mean()
        ing = s[s.modelo.isin(INGENUOS)].groupby(["alvo", "horizonte"])["erro_relativo_%"].min()
        x = s[s.modelo == esc].set_index(["alvo", "horizonte"])["erro_relativo_%"]
        var = 100 * (x / ing.reindex(x.index) - 1)
        val = validacao[(validacao.hospital == h) & (validacao.indicador == ind) & (validacao.modelo == esc)]
        linhas.append({"hospital": h, "indicador": ind, "escolhido": esc, "origens": int(g[g.alvo == alvo0].origem.nunique()),
                       "erro_2025_%": val["erro_relativo_%"].iloc[0], "erro_2026_%": media.loc[esc, "erro_relativo_%"],
                       **{f"erro_{mod}": media.loc[mod, "erro_relativo_%"] for mod in
                          ["Regressão harmônica dinâmica", "Prophet", "LightGBM", COMB]},
                       "erro_melhor_ingenuo_%": ing.mean(), "ganha_do_ingenuo": int((var < -2).sum()),
                       "empata": int((var.abs() <= 2).sum()), "perde": int((var > 2).sum()),
                       "cobertura_95_2025_%": val["cobertura_95_%"].iloc[0], "cobertura_95_2026_%": media.loc[esc, "cobertura_95_%"],
                       "winkler_2026_%": media.loc[esc, "winkler_relativo_%"]})
    r = pd.DataFrame(linhas)
    r.to_csv(SAIDA / "tabelas" / "resumo_por_serie.csv", index=False)
    pd.set_option("display.width", 250)
    print("=== Teste final com origem móvel: por série, média dos horizontes ===")
    print(r.round(2).to_string(index=False))
    print("\n=== Erro relativo por horizonte (%) ===")
    print(m.pivot_table(index=["hospital", "indicador", "modelo"], columns="horizonte", values="erro_relativo_%")
          .round(1).to_string())
    cisam = por_horizonte(g[g.alvo == "CISAM_TOH"].assign(alvo=lambda d: "CISAM_TOH " + d.periodo))
    print("\n=== TOH do CISAM por período das origens (erro relativo médio dos horizontes, %) ===")
    print(cisam.groupby(["alvo", "modelo"])[["erro_relativo_%", "cobertura_95_%"]].mean().round(1).unstack(0).to_string())


if __name__ == "__main__":
    main_movel() if MOVEL else main()
