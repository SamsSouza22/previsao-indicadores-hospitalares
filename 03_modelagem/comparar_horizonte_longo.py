"""
Horizonte longo: quanto cada modelo erra quando é usado longe do último dado observado.

É o caso de um modelo treinado até o fim de um ano e consultado ao longo do ano seguinte, sem
dados novos: toda previsão parte do último dia com dado. As origens ficam em 2024 (62, a cada 6
dias) e as previsões vão até 365 dias depois, com os valores observados até dez/2025.

Compara, por série e distância até a data prevista (no TMP de k dias, até o fim da janela):
  - os modelos treinados com todo o histórico (horizonte_longo) e sem a pandemia
    (horizonte_longo_sem_pandemia), mais a DHR com d = 1 (horizonte_longo_d1);
  - duas referências: o ingênuo (último valor) e o ingênuo anual (valor do mesmo dia da semana
    52 semanas antes da data prevista, ou 104 se ainda não observado na origem).

Saídas:
  resultados/horizonte_longo/tabelas/erro_por_distancia.csv   (não versionada)
  resultados/horizonte_longo/figuras/01_erro_por_distancia.png

Uso (a partir da raiz do repositório, depois de rodar os três experimentos):
  python 03_modelagem/comparar_horizonte_longo.py
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from avaliar import ABREV, COR, MARCADOR, MODELOS, REFERENCIAS, conjunto_comum, winkler
from analise_series import TINTA_2, estilo   # (avaliar põe 02_analise no caminho)
from configuracao import HOSPITAIS, PASTA
from dados import alvos

SAIDA = PASTA / "resultados" / "horizonte_longo"
EXPERIMENTOS = {"horizonte_longo": "completo", "horizonte_longo_sem_pandemia": "sem a pandemia",
                "horizonte_longo_d1": "completo"}
DHR, DHR_D1 = "Regressão harmônica dinâmica", "Regressão harmônica dinâmica (d = 1)"
ANUAL = "Ingênuo anual"
ABREV = {**ABREV, DHR_D1: "DHR (d = 1)"}


def _ler(exp: str) -> pd.DataFrame:
    arqs = sorted((PASTA / "resultados" / exp / "previsoes").glob("*.csv"))
    p = pd.concat((pd.read_csv(a, parse_dates=["origem", "data"]) for a in arqs), ignore_index=True)
    return p[p.modelo.isin(MODELOS + REFERENCIAS)]


def ingenuo_anual(chaves: pd.DataFrame) -> pd.DataFrame:
    """Valor do mesmo dia da semana 52 semanas antes da data prevista; se essa data ainda não
    tinha sido observada na origem, 104 semanas antes."""
    y = {a.nome: a.y for a in alvos()}
    linhas = chaves.copy()
    semanas = np.where(linhas.horizonte <= 364, 364, 728)
    antes = linhas.data - pd.to_timedelta(semanas, unit="D")
    linhas["previsto"] = [y[a].get(d, np.nan) for a, d in zip(linhas.alvo, antes)]
    return linhas.assign(modelo=ANUAL)


def carregar() -> pd.DataFrame:
    """Previsões dos três experimentos, nas (alvo, origem, horizonte) comuns a todos os modelos do
    experimento com todo o histórico, com a coluna `treino`."""
    base = conjunto_comum(_ler("horizonte_longo"))
    chaves = base[["alvo", "origem", "horizonte"]].drop_duplicates()
    partes = [base.assign(treino="completo")]
    sem = _ler("horizonte_longo_sem_pandemia")
    partes.append(sem[sem.modelo.isin(MODELOS)].assign(treino="sem a pandemia"))
    d1 = _ler("horizonte_longo_d1")
    partes.append(d1[d1.modelo == DHR].assign(modelo=DHR_D1, treino="completo"))
    p = pd.concat(partes, ignore_index=True).merge(chaves, on=["alvo", "origem", "horizonte"])
    info = base.drop_duplicates(["alvo", "origem", "horizonte"]).drop(columns=["modelo", "previsto", "li80", "ls80",
                                                                               "li95", "ls95"])
    anual = ingenuo_anual(info).assign(treino="completo")
    return pd.concat([p, anual], ignore_index=True).dropna(subset=["previsto", "real"])


def metricas(p: pd.DataFrame) -> pd.DataFrame:
    """Por série, modelo, treino e distância. As referências não têm intervalo: ficam sem
    cobertura e sem Winkler."""
    tem_int = p.li95.notna()
    g = p.assign(erro=(p.previsto - p.real).abs(), dentro95=p.real.between(p.li95, p.ls95).astype(float).where(tem_int),
                 winkler95=winkler(p.real, p.li95, p.ls95, 95))
    m = (g.groupby(["hospital", "indicador", "alvo", "janela", "modelo", "treino", "horizonte"])
         .agg(n=("erro", "size"), mae=("erro", "mean"), media_real=("real", "mean"),
              cobertura_95=("dentro95", "mean"), winkler_95=("winkler95", "mean"))
         .reset_index())
    m["erro_relativo_%"] = 100 * m.mae / m.media_real
    m["winkler_relativo_%"] = 100 * m.winkler_95 / m.media_real
    m["cobertura_95_%"] = 100 * m.cobertura_95
    return m.drop(columns="cobertura_95")


def figura(m: pd.DataFrame, linhas: list[tuple[str, str]]):
    """Erro relativo por distância: TOH do dia e TMP de 28 dias, um painel por hospital."""
    fig, axes = plt.subplots(2, 3, figsize=(12.5, 6.6))
    for i, (ind, janela) in enumerate([("TOH", 1), ("TMP", 28)]):
        for j, h in enumerate(HOSPITAIS):
            ax = axes[i, j]
            s = m[(m.hospital == h) & (m.indicador == ind) & (m.janela == janela)]
            dist = sorted(s.horizonte.unique())
            for modelo, treino in linhas:
                g = s[(s.modelo == modelo) & (s.treino == treino)].set_index("horizonte").reindex(dist)
                if g["erro_relativo_%"].isna().all():
                    continue
                ref = modelo in REFERENCIAS + [ANUAL]
                ax.plot(range(len(dist)), g["erro_relativo_%"], color=TINTA_2 if ref else COR[modelo.split(" (")[0]],
                        marker="x" if modelo == "Ingênuo" else "+" if ref else MARCADOR[modelo.split(" (")[0]],
                        ls=":" if ref else "--" if (treino != "completo" or modelo == DHR_D1) else "-",
                        mfc="white" if (treino != "completo" or modelo == DHR_D1) else None, ms=5, lw=1.6,
                        label=f"{ABREV.get(modelo, modelo)}" + ("" if treino == "completo" else f", {treino}"))
            ax.set_xticks(range(len(dist)), [str(d) for d in dist], fontsize=7.5)
            ax.axvline(dist.index(28) + 0.5, color=TINTA_2, lw=0.8)
            ax.set_title(f"{h} — {ind}" + ("" if janela == 1 else f" de {janela} dias"))
            ax.set_ylabel("erro relativo médio (%)", fontsize=7.5)
            if i == 1:
                ax.set_xlabel("distância até a data prevista (dias)", fontsize=7.5)
    alcas, rot = axes[0, 0].get_legend_handles_labels()
    fig.legend(alcas, rot, loc="upper center", ncol=4, fontsize=8, bbox_to_anchor=(0.5, 1.07), handlelength=3.5)
    fig.text(0.01, -0.03, "Origens em 2024, sem dados novos depois da origem. À esquerda da linha vertical, os "
             "horizontes do teste principal (até 28 dias); à direita, distâncias de 2 meses a 1 ano. No TMP, a distância "
             "vai até o fim da janela de 28 dias. Linhas tracejadas e marcadores vazados: modelos treinados sem a "
             "pandemia. A DHR com d = 1 coincide com a DHR (o KPSS escolheu d = 1 em todas as séries).", fontsize=7.5, color=TINTA_2, wrap=True)
    fig.tight_layout()
    fig.savefig(SAIDA / "figuras" / "01_erro_por_distancia.png")
    plt.close(fig)


def main():
    (SAIDA / "figuras").mkdir(parents=True, exist_ok=True)
    (SAIDA / "tabelas").mkdir(parents=True, exist_ok=True)
    estilo()
    p = carregar()
    m = metricas(p)
    m.to_csv(SAIDA / "tabelas" / "erro_por_distancia.csv", index=False)
    configs = m[["modelo", "treino"]].drop_duplicates()
    ordem = [(x, t) for x in MODELOS + [DHR_D1] for t in ("completo", "sem a pandemia")] + \
            [("Ingênuo", "completo"), (ANUAL, "completo")]
    linhas = [c for c in ordem if ((configs.modelo == c[0]) & (configs.treino == c[1])).any()]
    # a MSTL + ETS e a DHR com d = 1 ficam fora da figura (a DHR com d = 1 coincide com a DHR: o KPSS
    # escolheu d = 1 em todas as séries)
    figura(m, [c for c in linhas if c[0] not in ("MSTL + ETS", DHR_D1)])

    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    n = m.groupby(["modelo", "treino"]).n.agg(["min", "max"])
    print("Previsões por (alvo, modelo, distância):\n", n.to_string())
    for crit, casas in [("erro_relativo_%", 1), ("cobertura_95_%", 0), ("winkler_relativo_%", 0)]:
        for ind, janelas in [("TOH", [1]), ("TMP", [7, 28])]:
            for janela in janelas:
                t = m[(m.indicador == ind) & (m.janela == janela)].pivot_table(
                    index=["hospital", "modelo", "treino"], columns="horizonte", values=crit)
                print(f"\n=== {crit}: {ind}" + ("" if janela == 1 else f" de {janela} dias") + " por distância ===")
                print(t.round(casas).to_string())


if __name__ == "__main__":
    main()
