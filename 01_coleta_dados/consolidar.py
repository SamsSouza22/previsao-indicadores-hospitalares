"""
Base consolidada das séries mensais de TOH e TMP dos três hospitais (2008-2025).

Junta as saídas de `coleta_sih.py serie` (SIH/DATASUS) e de `boletins_cisam.py` (censo
diário do CISAM), aplica o recorte de cada série e gera:

  dados/base_consolidada/base_consolidada.xlsx   planilha organizada em abas (leitura humana)
  dados/base_consolidada/series_mensais.csv      formato longo, para os scripts de modelagem

Uso (nesta ordem, a partir da raiz do repositório):
  python 01_coleta_dados/coleta_sih.py complementar
  python 01_coleta_dados/coleta_sih.py serie
  python 01_coleta_dados/boletins_cisam.py
  python 01_coleta_dados/consolidar.py

Fonte de cada série:
  HUOC e PROCAPE, TOH e TMP  -> SIH (AIHs) + CNES (leitos)
  CISAM TOH                  -> boletins diários do hospital (o SIH não representa a ocupação real)
  CISAM TMP                  -> SIH (os boletins não registram altas)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "dados" / "intermediarios"
DESTINO = RAIZ / "dados" / "base_consolidada"
DASHBOARD = RAIZ / "dados" / "fontes" / "DATABASE Dashboard DCHU [CÓPIA SAÚDE DIGITAL].xlsx"

FIM = pd.Timestamp("2025-12-01")
COVID_INI, COVID_FIM = pd.Timestamp("2020-03-01"), pd.Timestamp("2021-12-01")
HOSPITAIS = ["HUOC", "PROCAPE", "CISAM"]

FONTE_SIH = "SIH/SUS + CNES (DATASUS)"
FONTE_BOLETIM = "Boletim diário de leitos do CISAM"

# Primeiro mês de cada série e o motivo do recorte
INICIO = {
    ("HUOC", "TOH"): ("2008-04", "os 3 primeiros meses do censo reconstruído são descartados (aquecimento)"),
    ("HUOC", "TMP"): ("2008-01", "início dos microdados do SIH"),
    ("PROCAPE", "TOH"): ("2008-04", "os 3 primeiros meses do censo reconstruído são descartados (aquecimento)"),
    ("PROCAPE", "TMP"): ("2008-01", "início dos microdados do SIH"),
    ("CISAM", "TOH"): ("2017-01", "primeiro boletim diário disponível"),
    ("CISAM", "TMP"): ("2014-04", "o SIH do CISAM tem registros falhos de 2012-04 a 2014-03 (sem nenhum de 2012-10 a 2013-12)"),
}


# =============================== ENTRADAS ===============================
def ler_sih() -> pd.DataFrame:
    s = pd.read_csv(SAIDA / "serie_modelagem.csv", parse_dates=["mes"])
    return s[s.mes <= FIM]


def ler_boletim() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    m = pd.read_csv(SAIDA / "CISAM_boletim_mensal.csv", parse_dates=["mes"])
    setores = pd.read_csv(SAIDA / "CISAM_boletim_setores.csv", parse_dates=["mes"])
    descartes = pd.read_csv(SAIDA / "CISAM_boletim_descartes.csv", parse_dates=["data"])
    return m, setores, descartes


def ler_dashboard() -> pd.DataFrame:
    d = pd.read_excel(DASHBOARD, sheet_name="TABELA 23 - INDICADORES HOSP", header=None).iloc[1:, :4]
    d.columns = ["ano", "hospital", "toh_dashboard", "tmp_dashboard"]
    d["ano"] = d["ano"].ffill().astype(int)
    d[["toh_dashboard", "tmp_dashboard"]] = d[["toh_dashboard", "tmp_dashboard"]].replace("-", np.nan).astype(float)
    return d


# =============================== SÉRIES ===============================
def series_longas(sih: pd.DataFrame, bol: pd.DataFrame) -> pd.DataFrame:
    linhas = []
    for h in ["HUOC", "PROCAPE"]:
        g = sih[sih.hospital == h]
        for ind, col, base in [("TOH", "ocupacao", "dias_observados"), ("TMP", "tmp_dias", "altas")]:
            linhas.append(pd.DataFrame({"hospital": h, "indicador": ind, "mes": g.mes, "valor": g[col],
                                        "n_base": g[base], "fonte": FONTE_SIH}))
    g = sih[sih.hospital == "CISAM"]
    linhas.append(pd.DataFrame({"hospital": "CISAM", "indicador": "TMP", "mes": g.mes, "valor": g.tmp_dias,
                                "n_base": g.altas, "fonte": FONTE_SIH}))
    b = bol[bol.mes <= FIM]
    linhas.append(pd.DataFrame({"hospital": "CISAM", "indicador": "TOH", "mes": b.mes, "valor": b.toh,
                                "n_base": b.dias_registrados, "fonte": FONTE_BOLETIM,
                                "qualidade": b.qualidade}))
    s = pd.concat(linhas, ignore_index=True)
    s["qualidade"] = s["qualidade"].fillna("completo")

    # recorte de início de cada série
    ini = s.apply(lambda r: pd.Timestamp(INICIO[(r.hospital, r.indicador)][0]), axis=1)
    s = s[s.mes >= ini].copy()

    # meses sem valor dentro da série: interpolação linear entre os vizinhos
    partes = []
    for (h, ind), g in s.groupby(["hospital", "indicador"], sort=False):
        g = g.sort_values("mes").copy()
        faltando = g.valor.isna()
        g["valor"] = g.valor.interpolate(method="linear")
        g.loc[faltando, "qualidade"] = "imputado"
        partes.append(g)
    s = pd.concat(partes, ignore_index=True)

    s["unidade"] = s.indicador.map({"TOH": "%", "TMP": "dias"})
    s["base_calculo"] = s.indicador.map({"TOH": "dias com registro no mês", "TMP": "altas no mês"})
    s.loc[(s.hospital == "CISAM") & (s.indicador == "TOH"), "base_calculo"] = "dias com boletim no mês"
    s["periodo_covid"] = s.mes.between(COVID_INI, COVID_FIM).astype(int)
    s["serie"] = s.hospital + "_" + s.indicador
    s["valor"] = s.valor.round(4)
    return s[["serie", "hospital", "indicador", "mes", "valor", "unidade", "qualidade", "n_base",
              "base_calculo", "fonte", "periodo_covid"]].sort_values(["hospital", "indicador", "mes"])


def tabela_larga(s: pd.DataFrame) -> pd.DataFrame:
    ordem = [f"{h}_{i}" for h in HOSPITAIS for i in ["TOH", "TMP"]]
    w = s.pivot(index="mes", columns="serie", values="valor")[ordem]
    w.columns = [c.replace("_TOH", " TOH (%)").replace("_TMP", " TMP (dias)") for c in w.columns]
    w = w.reindex(pd.date_range("2008-01-01", FIM, freq="MS"))
    w.index.name = "mes"
    w["Período Covid"] = w.index.to_series().between(COVID_INI, COVID_FIM).astype(int).values
    return w.reset_index()


# =============================== ABAS DE DETALHE ===============================
def detalhe_sih(sih: pd.DataFrame, h: str) -> pd.DataFrame:
    g = sih[sih.hospital == h].copy()
    return pd.DataFrame({
        "mes": g.mes,
        "leitos-dia (CNES)": g.leitos_dia,
        "pacientes-dia (censo SIH)": g.pacientes_dia,
        "dias com censo": g.dias_observados,
        "TOH (%)": g.ocupacao,
        "altas": g.altas,
        "dias de permanência": g.dias_permanencia,
        "TMP (dias)": g.tmp_dias,
    })


def detalhe_cisam(sih: pd.DataFrame, bol: pd.DataFrame) -> pd.DataFrame:
    g = sih[sih.hospital == "CISAM"][["mes", "altas", "dias_permanencia", "tmp_dias"]]
    b = bol[bol.mes <= FIM][["mes", "capacidade_dia", "ocupados_dia", "dias_registrados", "dias_no_mes", "toh", "qualidade"]]
    d = g.merge(b, on="mes", how="outer").sort_values("mes")
    return d.rename(columns={
        "capacidade_dia": "leitos-dia (boletim)", "ocupados_dia": "pacientes-dia (boletim)",
        "dias_registrados": "dias com boletim", "dias_no_mes": "dias no mês",
        "toh": "TOH boletim (%)", "qualidade": "qualidade TOH",
        "altas": "altas (SIH)", "dias_permanencia": "dias de permanência (SIH)", "tmp_dias": "TMP SIH (dias)",
    })[["mes", "leitos-dia (boletim)", "pacientes-dia (boletim)", "dias com boletim", "dias no mês",
        "TOH boletim (%)", "qualidade TOH", "altas (SIH)", "dias de permanência (SIH)", "TMP SIH (dias)"]]


def setores_cisam(setores: pd.DataFrame, ate: pd.Timestamp = FIM) -> pd.DataFrame:
    s = setores[setores.mes <= ate]
    w = s.pivot(index="mes", columns="setor", values="toh")
    ordem = ["Alojamento Conjunto", "Obstetrícia Alto Risco", "Enfermaria de Ginecologia",
             "UTI NEO", "UCI NEO", "CANGURU"]
    w = w[[c for c in ordem if c in w.columns]]
    w.columns = [f"{c} (%)" for c in w.columns]
    return w.reset_index()


def cisam_2026(bol: pd.DataFrame) -> pd.DataFrame:
    b = bol[bol.mes > FIM][["mes", "toh", "dias_registrados", "dias_no_mes", "qualidade"]]
    return b.rename(columns={"toh": "TOH boletim (%)", "dias_registrados": "dias com boletim",
                             "dias_no_mes": "dias no mês", "qualidade": "qualidade"})


def validacao_anual(sih: pd.DataFrame, bol: pd.DataFrame, dash: pd.DataFrame) -> pd.DataFrame:
    a = sih.groupby(["hospital", sih.mes.dt.year.rename("ano")]).apply(
        lambda g: pd.Series({
            "toh_sih": 100 * g.pacientes_dia[g.ocupacao.notna()].sum() / g.leitos_dia[g.ocupacao.notna()].sum(),
            "tmp_base": g.dias_permanencia.sum() / g.altas.sum() if g.altas.sum() > 0 else np.nan,
        }), include_groups=False).reset_index()
    b = bol[bol.mes <= FIM]
    bb = b.groupby(b.mes.dt.year.rename("ano")).apply(
        lambda g: 100 * g.ocupados_dia.sum() / g.capacidade_dia.sum(), include_groups=False
    ).rename("toh_boletim").reset_index().assign(hospital="CISAM")
    v = dash.merge(a, on=["hospital", "ano"], how="left").merge(bb, on=["hospital", "ano"], how="left")
    v = v.dropna(subset=["toh_dashboard", "tmp_dashboard"], how="all")
    v["toh_base"] = np.where(v.hospital == "CISAM", v.toh_boletim, v.toh_sih)
    v["dif_toh"] = v.toh_base - v.toh_dashboard
    v["dif_tmp"] = v.tmp_base - v.tmp_dashboard
    v["toh_sih_cisam"] = np.where(v.hospital == "CISAM", v.toh_sih, np.nan)
    v = v.sort_values(["hospital", "ano"], key=lambda c: c.map({h: i for i, h in enumerate(HOSPITAIS)}) if c.name == "hospital" else c)
    return v[["hospital", "ano", "toh_dashboard", "toh_base", "dif_toh", "tmp_dashboard", "tmp_base", "dif_tmp",
              "toh_sih_cisam"]].rename(columns={
        "hospital": "hospital", "ano": "ano",
        "toh_dashboard": "TOH dashboard (%)", "toh_base": "TOH base (%)", "dif_toh": "diferença TOH (p.p.)",
        "tmp_dashboard": "TMP dashboard (dias)", "tmp_base": "TMP base (dias)", "dif_tmp": "diferença TMP (dias)",
        "toh_sih_cisam": "CISAM: TOH pelo SIH (%) — alternativa descartada",
    })


def qualidade(s: pd.DataFrame, descartes: pd.DataFrame) -> pd.DataFrame:
    linhas = []
    for (h, ind), (ini, motivo) in INICIO.items():
        g = s[(s.hospital == h) & (s.indicador == ind)]
        linhas.append({"série": f"{h}_{ind}", "mês": None, "ocorrência": "período da série",
                       "detalhe": f"{g.mes.min():%m/%Y} a {g.mes.max():%m/%Y} ({len(g)} meses). Início: {motivo}."})
    for _, r in s[s.qualidade != "completo"].iterrows():
        txt = {"imputado": "mês sem nenhum boletim; valor interpolado entre o mês anterior e o seguinte",
               "parcial": f"mês com boletim em {int(r.n_base)} dias; TOH calculada com os dias disponíveis"}[r.qualidade]
        linhas.append({"série": r.serie, "mês": r.mes, "ocorrência": r.qualidade, "detalhe": txt})
    erros = descartes[descartes.motivo == "provável erro de digitação"]
    for _, r in erros.iterrows():
        linhas.append({"série": "CISAM_TOH", "mês": r.data.to_period("M").to_timestamp(),
                       "ocorrência": "registro diário descartado",
                       "detalhe": f"{r.data:%d/%m/%Y}, {r.setor}: {int(r.ocupados)} ocupados para "
                                  f"{int(r.capacidade)} leitos (provável erro de digitação)"})
    q = pd.DataFrame(linhas)
    q["mês"] = pd.to_datetime(q["mês"])
    return q


LEIA_ME = [
    ("BASE CONSOLIDADA — TOH e TMP mensais do Complexo Hospitalar da UPE", None),
    ("Período", "jan/2008 a dez/2025 (cada série tem seu próprio início; ver aba Qualidade)"),
    ("Gerado por", "01_coleta_dados/consolidar.py, a partir de coleta_sih.py (SIH/CNES) e boletins_cisam.py (boletins do CISAM)"),
    ("", None),
    ("INDICADORES", None),
    ("TOH (%)", "Taxa de Ocupação Hospitalar = 100 × pacientes-dia / leitos-dia do mês (Portaria GM/MS nº 312/2002)"),
    ("TMP (dias)", "Tempo Médio de Permanência = dias de permanência das altas do mês / número de altas do mês"),
    ("", None),
    ("FONTES", None),
    ("HUOC e PROCAPE (TOH e TMP)", "Microdados do SIH/SUS (AIHs pagas) + leitos SUS do CNES, DATASUS. Pacientes-dia obtidos pela "
                                   "reconstrução do censo diário a partir das datas de internação e de alta das AIHs."),
    ("CISAM — TOH", "Boletim diário de leitos do CISAM (censo real por setor). Setores de internação: Alojamento Conjunto, "
                    "Obstetrícia Alto Risco, Enfermaria de Ginecologia, UTI NEO, UCI NEO e Canguru. Ficam fora Urgência, "
                    "Pré-Parto, PROMARIAS e Centro de Parto Normal (não são leitos de internação)."),
    ("CISAM — TMP", "SIH/SUS (os boletins não registram altas)."),
    ("", None),
    ("ABAS", None),
    ("Series_mensais", "As 6 séries lado a lado, uma linha por mês. Células coloridas = valor parcial ou imputado."),
    ("Series_longo", "As mesmas séries em formato longo (uma linha por série e mês), com fonte e qualidade. "
                     "Igual ao arquivo series_mensais.csv."),
    ("HUOC / PROCAPE", "Componentes do cálculo (leitos-dia, pacientes-dia, altas, dias de permanência), 2008–2025."),
    ("CISAM", "Componentes do boletim (TOH) e do SIH (TMP)."),
    ("CISAM_setores", "TOH mensal de cada setor de internação do CISAM, pelo boletim."),
    ("CISAM_2026", "TOH do CISAM de jan a set/2026 — fora da base de modelagem; reservada para comparar com as previsões."),
    ("Validacao_anual", "Agregado anual da base comparado ao Dashboard DCHU (Tabela 23)."),
    ("Qualidade", "Período de cada série, meses parciais/imputados e registros descartados."),
    ("", None),
    ("COLUNAS DE Series_longo", None),
    ("qualidade", "completo | parcial (mês com parte dos dias registrados) | imputado (mês ausente, interpolado)"),
    ("n_base", "Dias com registro no mês (TOH) ou número de altas no mês (TMP)"),
    ("periodo_covid", "1 de mar/2020 a dez/2021; pode ser usado como variável indicadora nos modelos"),
    ("", None),
    ("LEGENDA DE CORES", None),
    ("parcial", "amarelo"),
    ("imputado", "laranja"),
]


# =============================== ESCRITA ===============================
AZUL = PatternFill("solid", fgColor="1F4E78")
CINZA = PatternFill("solid", fgColor="DDEBF7")
AMARELO = PatternFill("solid", fgColor="FFF2CC")
LARANJA = PatternFill("solid", fgColor="F8CBAD")


def _formatar(ws, df: pd.DataFrame, largura_max: int = 45):
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = AZUL
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "B2"
    for j, col in enumerate(df.columns, 1):
        letra = get_column_letter(j)
        nome = str(col).lower()
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            fmt, larg = ("mm/yyyy" if col in ("mes", "mês") else "dd/mm/yyyy"), 11
        elif pd.api.types.is_numeric_dtype(df[col]):
            valores = df[col].dropna()
            if (valores % 1 == 0).all():          # contagens (leitos-dia, altas, dias)
                fmt = "0"
            else:
                fmt = "0.00" if "tmp" in nome or nome == "valor" else "0.0"
            larg = max(10, min(largura_max, len(str(col)) // 2 + 4))
        else:
            fmt = None
            larg = max(10, min(110, int(df[col].astype(str).str.len().max() or 0) + 2))
            larg = max(larg, min(largura_max, len(str(col)) // 2 + 4))
        ws.column_dimensions[letra].width = larg
        if fmt:
            for cel in ws[letra][1:]:
                cel.number_format = fmt


def escrever_leia_me(book, linhas: list[tuple[str, str | None]]):
    """Aba LEIA-ME: linhas (rótulo, texto). Rótulo sem texto vira título de seção em azul."""
    ws = book.create_sheet("LEIA-ME")
    for i, (a, b) in enumerate(linhas, 1):
        ws.cell(i, 1, a)
        if b is not None:
            ws.cell(i, 2, b).alignment = Alignment(wrap_text=True, vertical="top")
            ws.cell(i, 1).font = Font(bold=True)
            ws.cell(i, 1).alignment = Alignment(vertical="top")
        elif a:
            ws.cell(i, 1).font = Font(bold=True, color="FFFFFF", size=12 if i == 1 else 11)
            ws.cell(i, 1).fill = AZUL
            ws.cell(i, 2).fill = AZUL
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 110
    for i, (_, b) in enumerate(linhas, 1):
        if b and len(b) > 110:
            ws.row_dimensions[i].height = 15 * (len(b) // 110 + 1)
    return ws


def escrever(abas: dict[str, pd.DataFrame], s: pd.DataFrame, caminho: Path):
    with pd.ExcelWriter(caminho, engine="openpyxl") as xw:
        ws = escrever_leia_me(xw.book, LEIA_ME)
        cores = {"parcial": AMARELO, "imputado": LARANJA}
        for c in [c for c, _ in LEIA_ME[-2:]]:
            linha = next(i for i, (a, _) in enumerate(LEIA_ME, 1) if a == c)
            ws.cell(linha, 2).fill = cores[c]

        for nome, df in abas.items():
            df.to_excel(xw, sheet_name=nome, index=False)
            _formatar(xw.sheets[nome], df)

        # cores de qualidade
        larga = xw.sheets["Series_mensais"]
        cab = [c.value for c in larga[1]]
        linha_mes = {m: i + 2 for i, m in enumerate(abas["Series_mensais"].mes)}
        for _, r in s[s.qualidade != "completo"].iterrows():
            rotulo = f"{r.hospital} {r.indicador} " + ("(%)" if r.indicador == "TOH" else "(dias)")
            larga.cell(linha_mes[r.mes], cab.index(rotulo) + 1).fill = cores[r.qualidade]
        for nome in ["Series_longo", "CISAM", "CISAM_2026"]:
            ws, df = xw.sheets[nome], abas[nome]
            col = next(c for c in df.columns if str(c).startswith("qualidade"))
            j = list(df.columns).index(col) + 1
            for i, q in enumerate(df[col], 2):
                if q in cores:
                    ws.cell(i, j).fill = cores[q]
        xw.book.move_sheet("LEIA-ME", offset=-len(xw.book.sheetnames) + 1)
        xw.book.active = 0


def main():
    DESTINO.mkdir(parents=True, exist_ok=True)
    sih = ler_sih()
    bol, setores, descartes = ler_boletim()
    dash = ler_dashboard()

    s = series_longas(sih, bol)
    abas = {
        "Series_mensais": tabela_larga(s),
        "Series_longo": s,
        "HUOC": detalhe_sih(sih, "HUOC"),
        "PROCAPE": detalhe_sih(sih, "PROCAPE"),
        "CISAM": detalhe_cisam(sih, bol),
        "CISAM_setores": setores_cisam(setores),
        "CISAM_2026": cisam_2026(bol),
        "Validacao_anual": validacao_anual(sih, bol, dash),
        "Qualidade": qualidade(s, descartes),
    }
    escrever(abas, s, DESTINO / "base_consolidada.xlsx")
    s.to_csv(DESTINO / "series_mensais.csv", index=False)

    print("Séries geradas:")
    resumo = s.groupby("serie").agg(inicio=("mes", "min"), fim=("mes", "max"), meses=("valor", "size"),
                                    parciais=("qualidade", lambda q: (q == "parcial").sum()),
                                    imputados=("qualidade", lambda q: (q == "imputado").sum()),
                                    media=("valor", "mean"))
    print(resumo.to_string(float_format=lambda v: f"{v:.1f}"))
    print(f"\nArquivos: {DESTINO / 'base_consolidada.xlsx'} e {DESTINO / 'series_mensais.csv'}")


if __name__ == "__main__":
    main()
