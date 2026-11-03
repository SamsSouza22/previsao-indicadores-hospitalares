"""
A partir de quando treinar? Compara, em 2025, o mesmo modelo treinado a partir de anos diferentes
(experimentos historico_completo e inicio_AAAA), sem a pandemia (historico_sem_pandemia) e com a
janela móvel de 3 anos (janela_3_anos, só as origens de 2025). Se houver, compara também as
versões com o calendário ampliado (<experimento>_calendario) e as variantes de modelo: a DHR com
d = 1 fixo (<experimento>_d1) e o Prophet com mudança de tendência até 365 ou 90 dias antes da
origem (<experimento>_tendencia365, _tendencia90). Cada variante entra como um modelo à parte.

Num alvo que começa depois do ano de início (ex.: TOH do CISAM, desde 2017), o treino é o próprio
histórico completo, e o resultado vem do experimento historico_completo.

Todos os experimentos são avaliados nas mesmas (alvo, origem, horizonte): as do conjunto comum
do histórico completo.

Além da regra de escolha (recomendacao), calcula o Model Confidence Set de cada série e critério:
o conjunto das combinações que não são significativamente piores que a melhor, considerando que
todas foram comparadas no mesmo ano de validação.

Saídas:
  resultados/periodo_treino/tabelas/mae_por_inicio.csv, resumo_por_serie.csv, melhor_por_serie.csv,
                                    recomendacao.csv, calendario_ampliado.csv, ajustes.csv,
                                    mcs.csv (Model Confidence Set) (não versionadas)
  resultados/periodo_treino/figuras/01_erro_por_inicio.png, 02_calendario_ampliado.png,
                                    03_ajustes_dos_modelos.png

Uso (a partir da raiz do repositório):
  python 03_modelagem/comparar_inicio_treino.py
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from avaliar import ABREV, COR, MARCADOR, MODELOS, conjunto_comum, winkler
from analise_series import FAIXA, TINTA_2, estilo   # (avaliar põe 02_analise no caminho)
from configuracao import ANOS_INICIO, HOSPITAIS, PASTA
from dados import GRUPOS_EXTRAS, alvos, calendario

INICIO_2025 = pd.Timestamp("2024-12-31")      # primeira origem de 2025
SAIDA = PASTA / "resultados" / "periodo_treino"
EXTRAS = {"historico_sem_pandemia": "sem a pandemia", "janela_3_anos": "3 anos móveis"}
X_EXTRA = {"historico_sem_pandemia": 2025.1, "janela_3_anos": 2027.5}
COM_CALENDARIO = ["Regressão harmônica dinâmica", "Prophet", "LightGBM"]   # a MSTL não usa variáveis de calendário
CRITERIOS = ["erro_relativo_%", "winkler_relativo_%"]   # previsão pontual; intervalo de 95% (largura + erros)
MARGEM = 0.10   # recomendação: candidatas ficam até 10% acima da melhor em cada critério
# Model Confidence Set: conjunto de 90%; blocos de 5 origens (as perdas de origens até 4 passos
# distantes se sobrepõem, como no teste de Diebold-Mariano)
MCS_ALFA, MCS_BLOCO, MCS_REPETICOES = 0.10, 5, 5000
# Variantes de modelo: sufixo do experimento -> (modelo ajustado, nome da variante, traço no gráfico)
VARIANTES = {"_d1": ("Regressão harmônica dinâmica", "Regressão harmônica dinâmica (d = 1)", "--"),
             "_tendencia365": ("Prophet", "Prophet (tendência até 365 dias)", "--"),
             "_tendencia90": ("Prophet", "Prophet (tendência até 90 dias)", ":")}
ABREV = {**ABREV, "Regressão harmônica dinâmica (d = 1)": "DHR (d = 1)"}
ESTILO = {**{m: {"color": COR[m], "marker": MARCADOR[m], "ls": "-", "mfc": COR[m]} for m in MODELOS},
          **{nome: {"color": COR[base], "marker": MARCADOR[base], "ls": traco, "mfc": "white"}
             for base, nome, traco in VARIANTES.values()}}
# Configuração quase sem escolhas, comparada à recomendação: todo o histórico, sem calendário ampliado,
# DHR com d = 1 em todas as séries menos o TMP do CISAM, onde fica o Prophet
SIMPLES = {(h, ind): (VARIANTES["_d1"][1], "completo", False) for h in HOSPITAIS for ind in ("TOH", "TMP")}
SIMPLES[("CISAM", "TMP")] = ("Prophet", "completo", False)
# Outra configuração sem escolhas: o LightGBM com todo o histórico em todas as séries
SIMPLES_LIGHTGBM = {(h, ind): ("LightGBM", "completo", False) for h in HOSPITAIS for ind in ("TOH", "TMP")}


def _ler(exp: str) -> pd.DataFrame:
    arqs = sorted((PASTA / "resultados" / exp / "previsoes").glob("*.csv"))
    if not arqs:
        return pd.DataFrame()
    p = pd.concat((pd.read_csv(a, parse_dates=["origem", "data"]) for a in arqs), ignore_index=True)
    return p[(p.origem >= INICIO_2025) & p.modelo.isin(MODELOS)].dropna(subset=["real", "previsto"])


def ano_inicio() -> dict[str, int]:
    """Ano em que cada alvo começa."""
    return {a.nome: a.y.first_valid_index().year for a in alvos()}


def carregar(suf: str = "") -> pd.DataFrame:
    """Previsões de 2025 de todos os períodos de treino de um tipo de experimento (suf = "" para
    os experimentos-base, "_calendario" ou o sufixo de uma variante), com as colunas `inicio` (ano
    de início do treino, 'completo' ou o nome do experimento extra) e `calendario`. Numa variante,
    só fica o modelo ajustado, com o nome da variante."""
    chaves = conjunto_comum(_ler("historico_completo"))[["alvo", "origem", "horizonte"]].drop_duplicates()
    completo = _ler("historico_completo" + suf)
    comeco = ano_inicio()
    partes = [completo.assign(inicio="completo")]
    for ano in ANOS_INICIO:
        p = _ler(f"inicio_{ano}{suf}")
        if p.empty:
            continue
        # alvo que começa no ano ou depois: o treino é o mesmo do histórico completo
        mesmos = completo[completo.alvo.map(comeco) >= ano] if not completo.empty else completo
        partes.append(pd.concat([p, mesmos]).assign(inicio=str(ano)))
    for exp in EXTRAS:
        p = _ler(exp + suf)
        if not p.empty:
            partes.append(p.assign(inicio=exp))
    p = pd.concat(partes, ignore_index=True)
    if p.empty:
        return p
    p = p.merge(chaves, on=["alvo", "origem", "horizonte"]).assign(calendario=suf == "_calendario")
    if suf in VARIANTES:
        base, nome, _ = VARIANTES[suf]
        p = p[p.modelo == base].assign(modelo=nome)
    return p


def mae(p: pd.DataFrame) -> pd.DataFrame:
    g = p.assign(erro=(p.previsto - p.real).abs(), dentro95=p.real.between(p.li95, p.ls95),
                 winkler95=winkler(p.real, p.li95, p.ls95, 95))
    m = (g.groupby(["hospital", "indicador", "alvo", "modelo", "horizonte", "inicio", "calendario"])
         .agg(n=("erro", "size"), mae=("erro", "mean"), media_real=("real", "mean"),
              cobertura_95=("dentro95", "mean"), winkler_95=("winkler95", "mean"))
         .reset_index())
    m["erro_relativo_%"] = 100 * m.mae / m.media_real
    m["winkler_relativo_%"] = 100 * m.winkler_95 / m.media_real
    m["cobertura_95_%"] = 100 * m.cobertura_95
    return m.drop(columns="cobertura_95")


def resumo(m: pd.DataFrame) -> pd.DataFrame:
    """Por série (hospital × indicador), modelo e início: médias nos horizontes."""
    return (m.groupby(["hospital", "indicador", "modelo", "inicio", "calendario"])
            .agg(**{c: (c, "mean") for c in CRITERIOS + ["cobertura_95_%"]}, n_horizontes=("horizonte", "size"))
            .reset_index())


def diebold_mariano(d: np.ndarray, lag: int) -> float:
    """p-valor bilateral do teste de Diebold-Mariano para a diferença de perdas d, com variância de
    Newey-West até `lag` e a correção de Harvey, Leybourne e Newbold para amostras pequenas."""
    n, u = len(d), d - d.mean()
    v = (u @ u + 2 * sum((1 - k / (lag + 1)) * (u[k:] @ u[:-k]) for k in range(1, lag + 1))) / n
    h = lag + 1
    est = d.mean() / np.sqrt(v / n) * np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    return 2 * stats.t.sf(abs(est), n - 1)


def perdas_por_origem(p: pd.DataFrame, criterio: str) -> pd.Series:
    """Perda de cada previsão (erro absoluto ou escore de Winkler) dividida pela média observada do
    alvo no horizonte, e depois a média dos horizontes em cada origem. É a série que entra no
    teste de Diebold-Mariano."""
    escala = p[(p.inicio == "completo") & ~p.calendario].groupby(["alvo", "horizonte"]).real.mean()
    perda = ((p.previsto - p.real).abs() if criterio == "erro_relativo_%" else winkler(p.real, p.li95, p.ls95, 95))
    p = p.assign(perda=perda / p.set_index(["alvo", "horizonte"]).index.map(escala).to_numpy())
    return p.groupby(["hospital", "indicador", "modelo", "inicio", "calendario", "origem"]).perda.mean()


def efeito_ajustes(p: pd.DataFrame) -> pd.DataFrame:
    """Cada variante contra o modelo original, no mesmo período de treino e sem o calendário
    ampliado: variação da perda média e p-valor do teste de Diebold-Mariano, nos dois critérios."""
    linhas = []
    for c in CRITERIOS:
        s = perdas_por_origem(p, c).xs(False, level="calendario").unstack("modelo")
        for base, nome, _ in VARIANTES.values():
            if nome not in s:
                continue
            par = s[[nome, base]].dropna()
            for (h, ind, ini), g in par.groupby(level=["hospital", "indicador", "inicio"]):
                d = (g[nome] - g[base]).to_numpy()
                linhas.append({"variante": nome, "criterio": c, "hospital": h, "indicador": ind, "inicio": ini,
                               "variacao_%": 100 * (g[nome].mean() / g[base].mean() - 1),
                               "p_valor_dm": diebold_mariano(d, lag=4) if np.any(d) else np.nan})
    return pd.DataFrame(linhas)


def escolha(p: pd.DataFrame, r: pd.DataFrame, criterio: str, escolhidas: pd.DataFrame | None = None) -> pd.DataFrame:
    """Por série: a combinação (modelo, início, calendário) de menor `criterio` médio em 2025 (erro
    relativo ou escore de Winkler relativo), comparada à melhor com o histórico completo e sem o
    calendário ampliado. Com `escolhidas` (uma linha por série, de recomendacao()), compara essas
    no lugar da melhor. O teste usa, em cada origem, a média dos horizontes. As origens ficam a
    6 dias uma da outra, e o horizonte vai até 28 dias: as perdas de origens vizinhas se sobrepõem
    até a 4ª defasagem."""
    por_origem = perdas_por_origem(p, criterio)
    linhas = []
    for (h, ind), g in r.groupby(["hospital", "indicador"]):
        g = g[g.n_horizontes == g.n_horizontes.max()]     # só combinações com todos os horizontes
        if escolhidas is None:
            melhor = g.loc[g[criterio].idxmin()]
        else:
            melhor = escolhidas[(escolhidas.hospital == h) & (escolhidas.indicador == ind)].iloc[0]
        base = g[(g.inicio == "completo") & ~g.calendario & g.modelo.isin(MODELOS)]
        base = base.loc[base[criterio].idxmin()]
        a = por_origem.loc[(h, ind, melhor.modelo, melhor.inicio, melhor.calendario)]
        b = por_origem.loc[(h, ind, base.modelo, base.inicio, base.calendario)]
        d = (a - b).dropna().to_numpy()
        linhas.append({"criterio": criterio, "hospital": h, "indicador": ind, "modelo": melhor.modelo,
                       "inicio": melhor.inicio, "calendario": melhor.calendario,
                       **{c: melhor[c] for c in CRITERIOS + ["cobertura_95_%"]},
                       "modelo_completo": base.modelo, "valor_completo": base[criterio],
                       "variacao_%": 100 * (melhor[criterio] / base[criterio] - 1),
                       "p_valor_dm": diebold_mariano(d, lag=4) if len(d) and np.any(d) else np.nan})
    return pd.DataFrame(linhas)


def recomendacao(r: pd.DataFrame) -> pd.DataFrame:
    """Regra de escolha por série. São candidatas as combinações que ficam até MARGEM acima da
    melhor da série nos DOIS critérios: diferenças menores entre configurações parecidas são, em
    boa parte, sorte da seleção em 2025. Se uma combinação é candidata nos três hospitais de um
    indicador, ela vale para os três (regra única, menos sujeita ao acaso); se não, cada série fica
    com a sua. O desempate é a soma dos excessos relativos nos dois critérios.
    Se nenhuma combinação da série fica dentro da margem nos dois critérios (a melhor em erro e a
    melhor no intervalo são muito diferentes), a candidata é a de menor pior excesso, a mais
    equilibrada. Uma variante idêntica ao modelo original (DHR com d = 1 onde o KPSS já escolhia
    d = 1) dá o mesmo resultado; no empate, fica o modelo original."""
    chave, config = ["hospital", "indicador"], ["modelo", "inicio", "calendario"]
    r = r[r.n_horizontes == r.groupby(chave).n_horizontes.transform("max")]
    r = r.assign(variante=~r.modelo.isin(MODELOS)).sort_values(["variante", "modelo", "inicio"], kind="stable")
    relativo = pd.concat({c: r[c] / r.groupby(chave)[c].transform("min") - 1 for c in CRITERIOS}, axis=1)
    r = r.assign(excesso=relativo.sum(axis=1), pior=relativo.max(axis=1))
    dentro = r.pior <= MARGEM
    sem_candidata = ~dentro.groupby([r.hospital, r.indicador]).transform("any")
    mais_equilibrada = r.pior == r.groupby(chave).pior.transform("min")
    cand = r[dentro | (sem_candidata & mais_equilibrada)]
    partes = []
    for _, g in cand.groupby("indicador"):
        comuns = g[g.groupby(config).hospital.transform("nunique") == len(HOSPITAIS)]
        if comuns.empty:
            partes.append(g.loc[g.groupby("hospital").excesso.idxmin()])
        else:
            melhor = comuns.groupby(config).excesso.mean().idxmin()
            partes.append(comuns.groupby(config).get_group(melhor))
    return pd.concat(partes)[chave + config + CRITERIOS + ["cobertura_95_%"]].reset_index(drop=True)


def _mcs(L: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """p-valores do Model Confidence Set (Hansen, Lunde e Nason, 2011) para as perdas L (origens ×
    configurações), com a estatística T_R: a maior diferença padronizada entre duas configurações.
    A variância e a distribuição sob a hipótese nula vêm de um bootstrap de blocos móveis, que
    preserva a correlação entre origens vizinhas. Enquanto a hipótese de que todas as configurações
    restantes têm a mesma perda esperada for rejeitada, sai a de maior perda padronizada. O p-valor
    de cada configuração é o maior p-valor dos testes feitos até ela sair; a última fica com 1."""
    n, m = L.shape
    inicios = rng.integers(0, n - MCS_BLOCO + 1, size=(MCS_REPETICOES, -(-n // MCS_BLOCO)))
    idx = (inicios[:, :, None] + np.arange(MCS_BLOCO)).reshape(MCS_REPETICOES, -1)[:, :n]
    pesos = np.zeros((MCS_REPETICOES, n))
    np.add.at(pesos, (np.arange(MCS_REPETICOES)[:, None], idx), 1)
    media, media_b = L.mean(axis=0), pesos @ L / n
    p_valor, restantes, maior = np.ones(m), list(range(m)), 0.0
    while len(restantes) > 1:
        r = np.array(restantes)
        d = media[r][:, None] - media[r][None, :]
        d_b = media_b[:, r][:, :, None] - media_b[:, r][:, None, :]
        dp = np.sqrt(((d_b - d) ** 2).mean(axis=0))
        np.fill_diagonal(dp, np.inf)
        t = d / dp
        t_b = np.abs(d_b - d) / dp
        maior = max(maior, (t_b.max(axis=(1, 2)) >= np.abs(t).max()).mean())
        sai = r[t.max(axis=1).argmax()]
        p_valor[sai] = maior
        restantes.remove(sai)
    return p_valor


def conjunto_confianca(p: pd.DataFrame, r: pd.DataFrame) -> pd.DataFrame:
    """Model Confidence Set de cada série e critério, entre as combinações avaliadas em todos os
    horizontes: as que ficam no conjunto (p-valor ≥ MCS_ALFA) não são significativamente piores que
    a melhor, já levando em conta que todas foram comparadas no mesmo ano. Combinações com perdas
    idênticas (uma variante igual ao modelo original) entram uma vez só e recebem o mesmo p-valor."""
    config = ["modelo", "inicio", "calendario"]
    rng = np.random.default_rng(0)
    completas = r[r.n_horizontes == r.groupby(["hospital", "indicador"]).n_horizontes.transform("max")]
    linhas = []
    for c in CRITERIOS:
        por_origem = perdas_por_origem(p, c)
        for (h, ind), g in completas.groupby(["hospital", "indicador"]):
            g = g.assign(variante=~g.modelo.isin(MODELOS)).sort_values(["variante", "modelo", "inicio"], kind="stable")
            L = (por_origem.loc[(h, ind)].unstack(config)[list(g[config].itertuples(index=False, name=None))]
                 .dropna())
            unicas = ~L.T.duplicated().to_numpy()
            pv = pd.Series(_mcs(L.loc[:, unicas].to_numpy(), rng), index=L.columns[unicas])
            representante = L.T.groupby(list(L.T.columns)).ngroup()
            primeira = representante[unicas]
            pv_todas = representante.map(pd.Series(pv.to_numpy(), index=primeira.to_numpy()))
            for ((modelo, inicio, cal), valor), unica in zip(pv_todas.items(), unicas):
                linhas.append({"criterio": c, "hospital": h, "indicador": ind, "modelo": modelo, "inicio": inicio,
                               "calendario": cal, "copia": not unica, "perda_media": L[(modelo, inicio, cal)].mean(),
                               "n_origens": len(L), "p_valor_mcs": valor, "no_conjunto": valor >= MCS_ALFA})
    return pd.DataFrame(linhas)


def figura(r: pd.DataFrame, comeco: dict[tuple[str, str], int], modelos: list[str], arquivo: str, nota: str):
    """Erro em 2025 por ano de início do treino, uma linha por modelo (ou variante)."""
    r = r[~r.calendario]
    fig, axes = plt.subplots(2, 3, figsize=(12.5, 6.8))
    for i, ind in enumerate(["TOH", "TMP"]):
        for j, h in enumerate(HOSPITAIS):
            ax = axes[i, j]
            ini = comeco[(h, ind)]
            ax.axvspan(2019.6, 2022.4, color=FAIXA, zorder=0, lw=0)
            ax.axvline(2024.4, color=TINTA_2, lw=0.8)
            for modelo in modelos:
                e = ESTILO[modelo]
                g = r[(r.hospital == h) & (r.indicador == ind) & (r.modelo == modelo)].set_index("inicio")
                anos = [ini] + [a for a in ANOS_INICIO if a > ini]
                chaves = ["completo"] + [str(a) for a in ANOS_INICIO if a > ini]
                ax.plot(anos, g["erro_relativo_%"].reindex(chaves), color=e["color"], marker=e["marker"], ls=e["ls"],
                        mfc=e["mfc"], ms=5, mec=e["color"] if e["mfc"] == "white" else "white", lw=1.8,
                        label=ABREV.get(modelo, modelo))
                for exp, x in X_EXTRA.items():
                    if exp in g.index:
                        ax.plot(x, g.loc[exp, "erro_relativo_%"], e["marker"], color=e["color"], ms=6,
                                mfc="white", mew=1.4)
            ax.set_xticks([2008, 2014, 2017, 2020, 2023, X_EXTRA["historico_sem_pandemia"], X_EXTRA["janela_3_anos"]],
                          ["2008", "2014", "2017", "2020", "2023", "sem\npand.", "3 anos\nmóveis"], fontsize=7.5)
            ax.set_xlim(2007, 2028.6)
            ax.set_title(f"{h} — {ind}")
            ax.set_ylabel("erro relativo médio (%)", fontsize=7.5)
    alcas, rot = axes[0, 0].get_legend_handles_labels()
    fig.legend(alcas, rot, loc="upper center", ncol=len(modelos), fontsize=8, bbox_to_anchor=(0.5, 1.04),
               handlelength=4)
    fig.text(0.01, -0.02, nota, fontsize=7.5, color=TINTA_2, wrap=True)
    fig.tight_layout()
    fig.savefig(SAIDA / "figuras" / arquivo)
    plt.close(fig)


def efeito_calendario(p: pd.DataFrame, pc: pd.DataFrame) -> pd.DataFrame:
    """Erro com e sem o calendário ampliado, nas mesmas previsões (DHR e Prophet), em todos os
    dias e só nos dias especiais (TOH; no TMP, a janela dilui o dia). Nos dias especiais, os
    horizontes são agrupados, porque cada horizonte tem poucos desses dias em 2025."""
    chave = ["alvo", "modelo", "inicio", "origem", "horizonte"]
    j = (p[p.modelo.isin(COM_CALENDARIO)].set_index(chave)[["hospital", "indicador", "data", "real", "previsto"]]
         .join(pc.set_index(chave)[["previsto"]], rsuffix="_cal", how="inner").reset_index())
    especial = calendario()[list(GRUPOS_EXTRAS)].sum(axis=1) > 0
    j["especial"] = j.data.map(especial) & (j.indicador == "TOH")
    j["erro"], j["erro_cal"] = (j.previsto - j.real).abs(), (j.previsto_cal - j.real).abs()
    todos = j.groupby(["hospital", "indicador", "modelo", "inicio", "horizonte"])[["erro", "erro_cal"]].agg(["mean", "size"])
    todos = todos.set_axis(["mae", "n", "mae_cal", "n_cal"], axis=1).reset_index().assign(dias="todos")
    esp = j[j.especial].groupby(["hospital", "indicador", "modelo", "inicio"])[["erro", "erro_cal"]].agg(["mean", "size"])
    esp = esp.set_axis(["mae", "n", "mae_cal", "n_cal"], axis=1).reset_index().assign(dias="especiais", horizonte=0)
    t = pd.concat([todos, esp], ignore_index=True).drop(columns="n_cal")
    t["variacao_%"] = 100 * (t.mae_cal / t.mae - 1)
    return t


def figura_calendario(t: pd.DataFrame):
    """TOH: variação do erro com o calendário ampliado, por horizonte (todos os dias) e nos dias especiais."""
    t = t[t.indicador == "TOH"]
    inicios = [i for i in ["completo"] + [str(a) for a in ANOS_INICIO] + list(EXTRAS) if i in set(t.inicio)]
    if not inicios:
        return
    rotulo = {"completo": "histórico completo", **{str(a): f"desde {a}" for a in ANOS_INICIO}, **EXTRAS}
    fig, axes = plt.subplots(len(inicios), 3, figsize=(12, 3.2 * len(inicios)), sharey=True, squeeze=False)
    for i, ini in enumerate(inicios):
        for j, h in enumerate(HOSPITAIS):
            ax = axes[i, j]
            for k, modelo in enumerate(COM_CALENDARIO):
                g = t[(t.hospital == h) & (t.modelo == modelo) & (t.inicio == ini)]
                tod = g[g.dias == "todos"].set_index("horizonte")["variacao_%"]
                ax.plot(range(len(tod)), tod.values, color=COR[modelo], marker=MARCADOR[modelo], ms=5, mec="white",
                        lw=1.8, label=f"{ABREV.get(modelo, modelo)}: todos os dias")
                esp = g[g.dias == "especiais"]
                if not esp.empty:
                    ax.plot(len(tod) + 0.6 + 0.3 * k, esp["variacao_%"].iloc[0], MARCADOR[modelo], color=COR[modelo],
                            ms=7, mfc="white", mew=1.6, label=f"{ABREV.get(modelo, modelo)}: dias especiais")
                ax.set_xticks(list(range(len(tod))) + [len(tod) + 0.75], [str(x) for x in tod.index] + ["dias\nespeciais"],
                              fontsize=7.5)
            ax.axhline(0, color=TINTA_2, lw=0.8)
            ax.set_title(f"{h} — TOH ({rotulo[ini]})")
            if j == 0:
                ax.set_ylabel("variação do erro (%)", fontsize=7.5)
    alcas, rot = axes[0, 0].get_legend_handles_labels()
    fig.legend(alcas, rot, loc="upper center", ncol=4, fontsize=8, bbox_to_anchor=(0.5, 1.05))
    fig.text(0.01, -0.02, "Variação do erro médio em 2025 ao acrescentar o calendário ampliado (Carnaval, pontos "
             "facultativos, São João, início de janeiro). Abaixo de zero: o calendário ajudou. Linha: por horizonte, "
             "todos os dias. Marcador vazado: só os dias especiais, todos os horizontes juntos.",
             fontsize=7.5, color=TINTA_2, wrap=True)
    fig.tight_layout()
    fig.savefig(SAIDA / "figuras" / "02_calendario_ampliado.png")
    plt.close(fig)


def main():
    (SAIDA / "figuras").mkdir(parents=True, exist_ok=True)
    (SAIDA / "tabelas").mkdir(parents=True, exist_ok=True)
    estilo()
    p = carregar()
    pc = carregar("_calendario")
    todas = pd.concat([x for x in [p, pc, *(carregar(suf) for suf in VARIANTES)] if not x.empty])
    m = mae(todas)
    r = resumo(m)
    esc = pd.concat([escolha(todas, r, c) for c in CRITERIOS], ignore_index=True)
    rec = recomendacao(r)
    rec_dm = pd.concat([escolha(todas, r, c, escolhidas=rec) for c in CRITERIOS], ignore_index=True)
    aj = efeito_ajustes(todas)
    mcs = conjunto_confianca(todas, r)
    m.to_csv(SAIDA / "tabelas" / "mae_por_inicio.csv", index=False)
    mcs.to_csv(SAIDA / "tabelas" / "mcs.csv", index=False)
    r.to_csv(SAIDA / "tabelas" / "resumo_por_serie.csv", index=False)
    esc.to_csv(SAIDA / "tabelas" / "melhor_por_serie.csv", index=False)
    rec_dm.to_csv(SAIDA / "tabelas" / "recomendacao.csv", index=False)
    aj.to_csv(SAIDA / "tabelas" / "ajustes.csv", index=False)
    inicio_serie = ano_inicio()
    comeco = {(h, ind): min(inicio_serie[a] for a in inicio_serie if a.startswith(f"{h}_{ind}"))
              for h in HOSPITAIS for ind in ("TOH", "TMP")}
    base = ("Erro em 2025 (média dos horizontes) conforme o ano em que o treino começa. O primeiro ponto de cada "
            "linha é o histórico completo da série. À direita da linha vertical, marcadores vazados: todo o histórico "
            "sem mar/2020–dez/2022 e a janela móvel de 3 anos. Faixa cinza: pandemia.")
    figura(r, comeco, MODELOS, "01_erro_por_inicio.png", base)
    variantes = [x for x in ["Regressão harmônica dinâmica", VARIANTES["_d1"][1], "Prophet", VARIANTES["_tendencia365"][1],
                             VARIANTES["_tendencia90"][1]] if x in set(r.modelo)]
    figura(r, comeco, variantes, "03_ajustes_dos_modelos.png",
           base + " Linhas tracejadas e pontilhadas: DHR com d = 1 fixo e Prophet com mudança de tendência até 365 "
           "ou 90 dias antes da origem. Onde as duas linhas azuis se sobrepõem, o KPSS já escolhia d = 1.")
    if not pc.empty:
        cal = efeito_calendario(p, pc)
        cal.to_csv(SAIDA / "tabelas" / "calendario_ampliado.csv", index=False)
        figura_calendario(cal)

    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 400)
    ordem = ["completo"] + [str(a) for a in ANOS_INICIO] + list(EXTRAS)
    t = r[~r.calendario].pivot_table(index=["hospital", "indicador", "modelo"], columns="inicio",
                                     values="erro_relativo_%")
    print("=== Erro relativo médio em 2025 (%) por ano de início do treino ===")
    print(t[[c for c in ordem if c in t.columns]].round(2).to_string())
    t = r[~r.calendario].pivot_table(index=["hospital", "indicador", "modelo"], columns="inicio",
                                     values="winkler_relativo_%")
    print("\n=== Escore de Winkler relativo (intervalo de 95%) ===")
    print(t[[c for c in ordem if c in t.columns]].round(1).to_string())
    n = m.groupby(["inicio", "calendario"])["n"].agg(["min", "max"])
    print("\nPrevisões por (alvo, modelo, horizonte):\n", n.to_string())
    print("\n=== Melhor combinação por série × melhor com o histórico completo (teste de Diebold-Mariano) ===")
    print(esc.round(3).to_string(index=False))
    print(f"\n=== Recomendação (candidatas até {MARGEM:.0%} acima da melhor nos dois critérios) ===")
    print(rec_dm.round(3).to_string(index=False))
    print(f"\n=== Model Confidence Set de {1 - MCS_ALFA:.0%} (p-valor da recomendação e das configurações simples) ===")
    chave = ["hospital", "indicador", "modelo", "inicio", "calendario"]
    simples, simples_lgb = (pd.DataFrame([(h, ind, *cfg) for (h, ind), cfg in x.items()], columns=chave)
                            for x in (SIMPLES, SIMPLES_LIGHTGBM))
    distintas = mcs[~mcs.copia]
    for c in CRITERIOS:
        x = distintas[distintas.criterio == c]
        resumo_mcs = x.groupby(["hospital", "indicador"]).agg(distintas=("no_conjunto", "size"),
                                                              no_conjunto=("no_conjunto", "sum"))
        for nome, cfg in [("recomendacao", rec), ("simples", simples), ("lightgbm", simples_lgb)]:
            p_cfg = cfg[chave].merge(mcs[mcs.criterio == c], on=chave).set_index(["hospital", "indicador"])
            resumo_mcs[f"p_{nome}"] = p_cfg.p_valor_mcs
        print(f"\n{c}:")
        print(resumo_mcs.round(3).to_string())
    dois = distintas.pivot_table(index=chave, columns="criterio", values="no_conjunto").all(axis=1)
    print("\nNo conjunto nos dois critérios (configurações distintas):")
    print(dois[dois].reset_index()[chave].to_string(index=False))
    if not aj.empty:
        for c in CRITERIOS:
            a = aj[aj.criterio == c]
            print(f"\n=== Ajustes dos modelos: variação de {c} contra o modelo original no mesmo início (%) ===")
            colunas = [x for x in ordem if x in set(a.inicio)]
            for v, rotulo, casas in [("variacao_%", None, 1), ("p_valor_dm", "p-valor (Diebold-Mariano):", 3)]:
                if rotulo:
                    print(rotulo)
                print(a.pivot_table(index=["variante", "indicador", "hospital"], columns="inicio", values=v,
                                    dropna=False).reindex(columns=colunas).round(casas).to_string())
    if not pc.empty:
        print("\n=== Calendário ampliado: variação do erro (%) ===")
        print(cal.pivot_table(index=["indicador", "hospital", "modelo", "inicio"], columns=["dias", "horizonte"],
                              values="variacao_%").round(1).to_string())
        print(cal[cal.dias == "especiais"][["hospital", "modelo", "inicio", "n", "mae", "mae_cal"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
