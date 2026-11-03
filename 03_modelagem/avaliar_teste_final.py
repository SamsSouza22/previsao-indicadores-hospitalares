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

Métricas por faixa de distância até a data prevista (1-28, 29-91, 92-182 e 183-273 dias): erro
relativo, cobertura do intervalo de 95% e Winkler relativo. Com uma só origem, as previsões de
dias vizinhos são muito correlacionadas: o resultado é descritivo, sem teste de significância.

Saída: resultados/teste_final/tabelas/erro_por_faixa.csv (não versionada)
"""
from __future__ import annotations

import json
import os

os.environ["TCC_TESTE_FINAL"] = "1"   # antes de importar a configuração

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from avaliar import winkler  # noqa: E402
from configuracao import PASTA  # noqa: E402
from dados import alvos  # noqa: E402

CONGELADAS = PASTA / "configuracoes_congeladas.json"
SAIDA = PASTA / "resultados" / "teste_final"
FAIXAS = [(1, 28), (29, 91), (92, 182), (183, 273)]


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


def main():
    (SAIDA / "tabelas").mkdir(parents=True, exist_ok=True)
    p = carregar()
    p["faixa"] = pd.cut(p.horizonte, [0] + [b for _, b in FAIXAS], labels=[f"{a}-{b}" for a, b in FAIXAS])
    tem_int = p.li95.notna()
    p = p.assign(erro=(p.previsto - p.real).abs(), dentro95=p.real.between(p.li95, p.ls95).astype(float).where(tem_int),
                 winkler95=winkler(p.real, p.li95, p.ls95, 95))
    m = (p.groupby(["alvo", "configuracao", "faixa"], observed=True)
         .agg(n=("erro", "size"), mae=("erro", "mean"), media_real=("real", "mean"),
              cobertura_95=("dentro95", "mean"), winkler_95=("winkler95", "mean")).reset_index())
    m["erro_relativo_%"] = 100 * m.mae / m.media_real
    m["winkler_relativo_%"] = 100 * m.winkler_95 / m.media_real
    m["cobertura_95_%"] = 100 * m.cobertura_95
    m.to_csv(SAIDA / "tabelas" / "erro_por_faixa.csv", index=False)
    pd.set_option("display.width", 200)
    for c, casas in [("erro_relativo_%", 1), ("cobertura_95_%", 0), ("winkler_relativo_%", 0)]:
        print(f"\n=== {c} por faixa de distância (dias) ===")
        print(m.pivot_table(index=["alvo", "configuracao"], columns="faixa", values=c, observed=True)
              .round(casas).to_string())


if __name__ == "__main__":
    main()
