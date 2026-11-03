"""
Compara os dois experimentos (histórico completo × janela de 3 anos) em 2025.

As origens de 2025 são as mesmas nos dois experimentos. A comparação usa só as previsões
(alvo, origem, horizonte) que existem nos DOIS experimentos e para TODOS os modelos
candidatos, de modo que a única diferença é a quantidade de dados de treino.

Saídas:
  resultados/comparacao/tabelas/comparacao_2025.csv   (não versionada)
  resultados/comparacao/figuras/01_efeito_historico_completo.png

Uso (a partir da raiz do repositório, depois de rodar e avaliar os dois experimentos):
  python 03_modelagem/comparar_experimentos.py
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from avaliar import COR, MARCADOR, MODELOS, conjunto_comum
from configuracao import HORIZONTES_TOH, HOSPITAIS, JANELAS_TMP, PASTA
from analise_series import TINTA_2, estilo

EXPERIMENTOS = {"historico_completo": "histórico completo", "janela_3_anos": "janela de 3 anos"}
INICIO_2025 = pd.Timestamp("2024-12-31")      # primeira origem de 2025 (previsões a partir de 01/01/2025)
SAIDA = PASTA / "resultados" / "comparacao"


def carregar() -> pd.DataFrame:
    partes = []
    for exp in EXPERIMENTOS:
        arqs = sorted((PASTA / "resultados" / exp / "previsoes").glob("*.csv"))
        if not arqs:
            raise SystemExit(f"Sem previsões do experimento {exp}. Rode rodar_teste.py --experimento {exp}.")
        p = pd.concat((pd.read_csv(a, parse_dates=["origem", "data"]) for a in arqs), ignore_index=True)
        p = conjunto_comum(p[(p.origem >= INICIO_2025) & p.modelo.isin(MODELOS)])
        partes.append(p.assign(experimento=exp))
    p = pd.concat(partes, ignore_index=True)
    chave = ["alvo", "modelo", "origem", "horizonte"]
    em_ambos = p.groupby(chave).experimento.nunique().loc[lambda s: s == len(EXPERIMENTOS)].index
    return p.set_index(chave).loc[lambda d: d.index.isin(em_ambos)].reset_index()


def comparar(p: pd.DataFrame) -> pd.DataFrame:
    g = p.assign(erro=(p.previsto - p.real).abs(), dentro95=p.real.between(p.li95, p.ls95))
    m = g.groupby(["hospital", "indicador", "alvo", "modelo", "horizonte", "experimento"]).agg(
        n=("erro", "size"), mae=("erro", "mean"), media_real=("real", "mean"),
        cobertura_95=("dentro95", "mean")).reset_index()
    m["erro_relativo_%"] = 100 * m.mae / m.media_real
    m["cobertura_95_%"] = 100 * m.cobertura_95
    w = m.pivot_table(index=["hospital", "indicador", "alvo", "modelo", "horizonte"], columns="experimento",
                      values=["mae", "erro_relativo_%", "cobertura_95_%", "n"]).reset_index()
    w.columns = ["_".join(c).strip("_") for c in w.columns]
    w["variacao_mae_%"] = 100 * (w.mae_historico_completo / w.mae_janela_3_anos - 1)
    return w


def figura(c: pd.DataFrame):
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.4), sharey=True)
    for i, (ind, horizontes) in enumerate([("TOH", HORIZONTES_TOH), ("TMP", JANELAS_TMP)]):
        for j, h in enumerate(HOSPITAIS):
            ax = axes[i, j]
            for modelo in MODELOS:
                g = c[(c.hospital == h) & (c.indicador == ind) & (c.modelo == modelo)].set_index("horizonte")
                g = g.reindex(horizontes)
                ax.plot(range(len(horizontes)), g["variacao_mae_%"], color=COR[modelo], marker=MARCADOR[modelo],
                        ms=6, mec="white", lw=2, label=modelo)
            ax.axhline(0, color=TINTA_2, lw=0.9)
            ax.set_xticks(range(len(horizontes)), [str(x) for x in horizontes])
            ax.set_title(f"{h} — {ind}")
            ax.set_xlabel("horizonte (dias)" if ind == "TOH" else "janela prevista (dias)", fontsize=8)
        axes[i, 0].set_ylabel("variação do erro (%)")
    alcas, rot = axes[0, 0].get_legend_handles_labels()
    fig.legend(alcas, rot, loc="upper center", ncol=4, fontsize=8, bbox_to_anchor=(0.5, 1.05))
    fig.text(0.01, -0.02, "Variação do erro médio (MAE) em 2025 ao treinar com todo o histórico, em vez de só os "
             "3 anos anteriores. Abaixo de zero: mais dados ajudaram. Mesmas origens nos dois casos.",
             fontsize=7.5, color=TINTA_2)
    fig.tight_layout()
    fig.savefig(SAIDA / "figuras" / "01_efeito_historico_completo.png")
    plt.close(fig)


def main():
    (SAIDA / "figuras").mkdir(parents=True, exist_ok=True)
    (SAIDA / "tabelas").mkdir(parents=True, exist_ok=True)
    estilo()
    c = comparar(carregar())
    c.to_csv(SAIDA / "tabelas" / "comparacao_2025.csv", index=False)
    figura(c)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 200)
    cols = ["alvo", "modelo", "horizonte", "n_historico_completo", "mae_janela_3_anos", "mae_historico_completo",
            "variacao_mae_%", "erro_relativo_%_janela_3_anos", "erro_relativo_%_historico_completo",
            "cobertura_95_%_janela_3_anos", "cobertura_95_%_historico_completo"]
    print(c[cols].to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    print("\nVariação média do MAE por modelo e indicador (%):")
    print(c.groupby(["indicador", "modelo"])["variacao_mae_%"].mean().unstack(0).round(1).to_string())
    print(f"\nSaídas em {SAIDA}")


if __name__ == "__main__":
    main()
