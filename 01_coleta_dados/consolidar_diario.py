"""
Base consolidada das séries DIÁRIAS de TOH e TMP dos três hospitais (2008-2025).

É a versão diária da base de `consolidar.py`: mesmas fontes, mesmo início de cada série e
mesmo fim (31/12/2025). Gera:

  dados/base_consolidada/base_consolidada_diaria.xlsx   planilha organizada em abas (leitura humana)
  dados/base_consolidada/series_diarias.csv             formato longo, para os scripts de modelagem

Uso (a partir da raiz do repositório; a conferência usa a base mensal, então rode consolidar.py antes):
  python 01_coleta_dados/coleta_sih.py serie
  python 01_coleta_dados/boletins_cisam.py
  python 01_coleta_dados/consolidar.py
  python 01_coleta_dados/consolidar_diario.py
  python 01_coleta_dados/consolidar_diario.py --teste-final   # séries de 2026 do SIH, à parte (ver teste_final)

Indicadores do dia:
  TOH = 100 × pacientes internados no dia / leitos do dia
  TMP = dias de permanência das altas do dia / número de altas do dia
        (a mesma conta do TMP mensal, com o dia no lugar do mês)

Dias sem registro não são imputados: ficam fora da série. São os dias sem boletim ou com
boletim incompleto (TOH do CISAM) e os dias sem nenhuma alta (TMP).
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import holidays
import numpy as np
import pandas as pd
from dateutil.easter import easter

from consolidar import FONTE_BOLETIM, FONTE_SIH, HOSPITAIS, INICIO, _formatar, escrever_leia_me

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "dados" / "intermediarios"
DESTINO = RAIZ / "dados" / "base_consolidada"

FIM = pd.Timestamp("2025-12-31")
COVID_INI, COVID_FIM = pd.Timestamp("2020-03-01"), pd.Timestamp("2021-12-31")
JANELA = 7          # dias da janela móvel (uma semana completa)
FATOR = {"TOH": 100, "TMP": 1}
DIAS_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
# Feriados municipais do Recife: o pacote holidays só vai até o nível estadual
FERIADOS_RECIFE = {(6, 24): "São João", (7, 16): "Nossa Senhora do Carmo",
                   (12, 8): "Nossa Senhora da Conceição"}


# =============================== CALENDÁRIO ===============================
def feriados(anos: range) -> dict[date, str]:
    """Feriados nacionais e de Pernambuco, Carnaval (segunda e terça) e feriados do Recife."""
    f = dict(holidays.country_holidays("BR", subdiv="PE", years=anos).items())
    opcionais = holidays.country_holidays("BR", subdiv="PE", years=anos, categories=("optional",))
    f.update({d: n for d, n in opcionais.items() if n == "Carnaval"})
    for a in anos:
        for (m, d), n in FERIADOS_RECIFE.items():
            f.setdefault(date(a, m, d), n)
    return f


def datas_especiais(anos: range) -> dict[str, list[date]]:
    """Datas que não são feriado oficial, mas podem mudar o movimento dos hospitais
    (02_analise/ANALISE_PERIODO_TREINO.md). Carnaval, Semana Santa e Corpus Christi
    dependem da Páscoa. Não entram na base; os modelos e a análise as usam."""
    pascoa = {a: easter(a) for a in anos}
    return {
        # segunda e terça de Carnaval já são feriado; aqui entram sexta, sábado, domingo e Quarta de Cinzas
        "carnaval_semana": [pascoa[a] - timedelta(days=k) for a in anos for k in (51, 50, 49, 46)],
        "quinta_santa": [pascoa[a] - timedelta(days=3) for a in anos],
        "corpus_christi": [pascoa[a] + timedelta(days=60) for a in anos],
        "servidor_publico": [date(a, 10, 28) for a in anos],
        "sao_joao": [date(a, 6, d) for a in anos for d in range(20, 31)],
        "ferias_julho": [date(a, 7, d) for a in anos for d in range(15, 32)],
        "inicio_janeiro": [date(a, 1, d) for a in anos for d in range(2, 8)],
    }


def calendario(datas: pd.DatetimeIndex) -> pd.DataFrame:
    f = feriados(range(datas.min().year, datas.max().year + 1))
    return pd.DataFrame({
        "data": datas,
        "dia_semana": [DIAS_SEMANA[d] for d in datas.dayofweek],
        "feriado": [int(d.date() in f) for d in datas],
        "feriado_nome": [f.get(d.date(), "") for d in datas],
        "periodo_covid": datas.to_series().between(COVID_INI, COVID_FIM).astype(int).values,
    })


# =============================== ENTRADAS ===============================
def ler_boletim() -> pd.DataFrame:
    return pd.read_csv(SAIDA / "CISAM_boletim_toh_diaria.csv", parse_dates=["data"])


def componentes(bol: pd.DataFrame) -> dict[tuple[str, str], tuple[pd.DataFrame, str]]:
    """Numerador e denominador de cada série, por dia com registro, e a fonte."""
    nomes = ["numerador", "denominador"]
    c = {}
    for h in ["HUOC", "PROCAPE"]:
        d = pd.read_csv(SAIDA / f"{h}_diario.csv", index_col=0, parse_dates=True)
        c[(h, "TOH")] = (d[["censo", "leitos"]].set_axis(nomes, axis=1), FONTE_SIH)
    for h in HOSPITAIS:
        d = pd.read_csv(SAIDA / f"{h}_tmp_diario.csv", index_col="data", parse_dates=True)
        c[(h, "TMP")] = (d[["dias_permanencia", "altas"]].set_axis(nomes, axis=1), FONTE_SIH)
    b = bol[bol.completo].set_index("data")
    c[("CISAM", "TOH")] = (b[["ocupados", "capacidade"]].set_axis(nomes, axis=1), FONTE_BOLETIM)
    return c


# =============================== SÉRIES ===============================
def montar_serie(h: str, ind: str, comp: pd.DataFrame, fonte: str, inicio: pd.Timestamp | None = None,
                 fim: pd.Timestamp = FIM) -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    """Série diária de um indicador, só com os dias que têm registro. Devolve também
    os dias do período que ficaram de fora."""
    grade = pd.date_range(INICIO[(h, ind)][0] if inicio is None else inicio, fim, freq="D")
    c = comp.reindex(grade)
    if ind == "TMP":
        # dia sem alta é um zero real, não um dado faltante: entra nas somas da janela
        c = c.fillna(0)
    soma = c.rolling(JANELA, min_periods=JANELA).sum()
    s = pd.DataFrame({
        "data": grade,
        "valor": FATOR[ind] * c.numerador / c.denominador.replace(0, np.nan),
        "valor_7d": FATOR[ind] * soma.numerador / soma.denominador.replace(0, np.nan),
        "numerador": c.numerador,
        "denominador": c.denominador,
    })
    removidos = pd.DatetimeIndex(s.data[s.valor.isna()])
    s = s.dropna(subset=["valor"]).assign(serie=f"{h}_{ind}", hospital=h, indicador=ind,
                                          unidade="%" if ind == "TOH" else "dias", fonte=fonte)
    return s, removidos


def series_longas(comps: dict, cal: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    partes, removidos = [], {}
    for (h, ind), (comp, fonte) in comps.items():
        s, rem = montar_serie(h, ind, comp, fonte)
        partes.append(s)
        removidos[(h, ind)] = rem
    s = pd.concat(partes, ignore_index=True).merge(cal, on="data", how="left")
    s[["valor", "valor_7d"]] = s[["valor", "valor_7d"]].round(4)
    ordem = {**{h: i for i, h in enumerate(HOSPITAIS)}, "TOH": 0, "TMP": 1}
    s = s.sort_values(["hospital", "indicador", "data"],
                      key=lambda c: c.map(ordem) if c.name in ("hospital", "indicador") else c)
    return s[["serie", "hospital", "indicador", "data", "valor", "valor_7d", "numerador", "denominador",
              "unidade", "fonte", "dia_semana", "feriado", "periodo_covid"]].reset_index(drop=True), removidos


def tabela_larga(s: pd.DataFrame, cal: pd.DataFrame) -> pd.DataFrame:
    ordem = [f"{h}_{i}" for h in HOSPITAIS for i in ["TOH", "TMP"]]
    w = s.pivot(index="data", columns="serie", values="valor")[ordem]
    w.columns = [c.replace("_TOH", " TOH (%)").replace("_TMP", " TMP (dias)") for c in w.columns]
    w = cal.merge(w.reset_index(), on="data", how="left")
    return w[["data", *w.columns[-6:], "dia_semana", "feriado", "periodo_covid"]]


# =============================== ABAS DE DETALHE ===============================
def detalhe(s: pd.DataFrame, h: str, rotulos_toh: tuple[str, str]) -> pd.DataFrame:
    toh = s[(s.hospital == h) & (s.indicador == "TOH")].set_index("data")
    tmp = s[(s.hospital == h) & (s.indicador == "TMP")].set_index("data")
    d = pd.DataFrame({
        rotulos_toh[0]: toh.denominador,
        rotulos_toh[1]: toh.numerador,
        "TOH (%)": toh.valor,
        "TOH 7 dias (%)": toh.valor_7d,
    }).join(pd.DataFrame({
        "altas (SIH)": tmp.denominador,
        "dias de permanência (SIH)": tmp.numerador,
        "TMP (dias)": tmp.valor,
        "TMP 7 dias (dias)": tmp.valor_7d,
    }), how="outer")
    return d.rename_axis("data").reset_index()


def cisam_2026(bol: pd.DataFrame) -> pd.DataFrame:
    b = bol[(bol.data > FIM) & bol.completo]
    cal = calendario(pd.DatetimeIndex(b.data))
    d = pd.DataFrame({"data": b.data.values, "leitos (boletim)": b.capacidade.values,
                      "pacientes internados (boletim)": b.ocupados.values, "TOH (%)": b.toh.values})
    return d.merge(cal[["data", "dia_semana", "feriado"]], on="data")


def conferencia_mensal(s: pd.DataFrame) -> pd.DataFrame:
    """Agrega a base diária por mês (soma dos numeradores / soma dos denominadores)
    e compara com a base mensal."""
    mensal = pd.read_csv(DESTINO / "series_mensais.csv", parse_dates=["mes"])
    s = s.assign(mes=s.data.dt.to_period("M").dt.to_timestamp())
    g = s.groupby(["serie", "indicador", "mes"]).agg(numerador=("numerador", "sum"),
                                                      denominador=("denominador", "sum"),
                                                      dias=("data", "size")).reset_index()
    g["pela_diaria"] = g.indicador.map(FATOR) * g.numerador / g.denominador
    c = mensal[["serie", "mes", "valor", "qualidade"]].merge(g, on=["serie", "mes"], how="left")
    c["diferenca"] = c.pela_diaria - c.valor
    return c.rename(columns={"serie": "série", "mes": "mês", "valor": "base mensal",
                             "qualidade": "qualidade (base mensal)", "dias": "dias na base diária",
                             "pela_diaria": "agregado da base diária", "diferenca": "diferença"})[
        ["série", "mês", "base mensal", "qualidade (base mensal)", "dias na base diária",
         "agregado da base diária", "diferença"]]


def qualidade(s: pd.DataFrame, removidos: dict, bol: pd.DataFrame) -> pd.DataFrame:
    incompletos = bol[~bol.completo].set_index("data")
    linhas = []
    for (h, ind), (ini, motivo) in INICIO.items():
        g = s[(s.hospital == h) & (s.indicador == ind)]
        total = (FIM - pd.Timestamp(ini)).days + 1
        linhas.append({"série": f"{h}_{ind}", "data": None, "ocorrência": "período da série",
                       "detalhe": f"{g.data.min():%d/%m/%Y} a {g.data.max():%d/%m/%Y}: {len(g)} dias com valor "
                                  f"de {total} no período ({total - len(g)} removidos). Início: {motivo}."})
    for (h, ind), dias in removidos.items():
        for d in dias:
            if ind == "TMP":
                txt = "dia sem nenhuma alta registrada no SIH (TMP não definido)"
            elif d in incompletos.index:
                r = incompletos.loc[d]
                txt = (f"boletim com {int(r.setores)} dos {int(r.setores_no_mes)} setores de internação "
                       "(setor sem valor ou descartado por erro de digitação)")
            else:
                txt = "dia sem boletim"
            linhas.append({"série": f"{h}_{ind}", "data": d, "ocorrência": "dia removido", "detalhe": txt})
    q = pd.DataFrame(linhas)
    q["data"] = pd.to_datetime(q["data"])
    return q


LEIA_ME = [
    ("BASE CONSOLIDADA DIÁRIA — TOH e TMP do Complexo Hospitalar da UPE", None),
    ("Período", "01/01/2008 a 31/12/2025 (cada série tem seu próprio início, igual ao da base mensal; ver aba Qualidade)"),
    ("Gerado por", "01_coleta_dados/consolidar_diario.py, a partir de coleta_sih.py (SIH/CNES) e boletins_cisam.py "
                   "(boletins do CISAM)"),
    ("Relação com a base mensal", "Mesmas fontes, mesmas regras de limpeza e mesmo início de cada série. Somando "
                                  "numerador e denominador dos dias de um mês, obtém-se o valor mensal (aba "
                                  "Conferencia_mensal)."),
    ("", None),
    ("INDICADORES DO DIA", None),
    ("TOH (%)", "100 × pacientes internados no dia / leitos do dia. É o censo diário, que já é a medida natural da "
                "ocupação (Portaria GM/MS nº 312/2002: pacientes-dia / leitos-dia)."),
    ("TMP (dias)", "Dias de permanência das altas do dia / número de altas do dia. É a mesma conta do TMP mensal, com "
                   "o dia no lugar do mês: cada paciente entra no dia em que recebeu alta, com a sua permanência "
                   "inteira. Dias sem nenhuma alta não têm TMP e ficam fora da série."),
    ("Janela de 7 dias (valor_7d)", "O mesmo indicador calculado sobre os 7 dias que terminam na data (soma dos "
                                    "numeradores / soma dos denominadores). Elimina o ciclo da semana (poucas altas "
                                    "no fim de semana) e reduz o ruído do TMP diário. Só existe quando os 7 dias têm "
                                    "registro; no TMP, dia sem alta conta como zero altas."),
    ("", None),
    ("FONTES", None),
    ("HUOC e PROCAPE (TOH e TMP)", "Microdados do SIH/SUS (AIHs pagas) + leitos SUS do CNES, DATASUS. O censo do dia "
                                   "é reconstruído a partir das datas de internação e de alta das AIHs; os leitos são "
                                   "os do CNES no mês (o mesmo valor em todos os dias do mês)."),
    ("CISAM — TOH", "Boletim diário de leitos do CISAM (censo real por setor), só os setores de internação: Alojamento "
                    "Conjunto, Obstetrícia Alto Risco, Enfermaria de Ginecologia, UTI NEO, UCI NEO e Canguru."),
    ("CISAM — TMP", "SIH/SUS (os boletins não registram altas)."),
    ("", None),
    ("DIAS REMOVIDOS", None),
    ("Regra", "Dias sem registro não são imputados: a linha não existe em series_diarias.csv e a célula fica vazia em "
              "Series_diarias. A lista de dias removidos e o motivo estão na aba Qualidade."),
    ("CISAM — TOH", "Dias sem boletim e dias em que falta algum setor de internação no boletim."),
    ("TMP (os três hospitais)", "Dias sem nenhuma alta registrada."),
    ("", None),
    ("ABAS", None),
    ("Series_diarias", "As 6 séries lado a lado, uma linha por dia do calendário, com dia da semana, feriado e "
                       "período Covid. Célula vazia = dia removido."),
    ("Series_longo", "As mesmas séries em formato longo (uma linha por série e dia com valor). Igual ao arquivo "
                     "series_diarias.csv."),
    ("HUOC / PROCAPE / CISAM", "Componentes do cálculo por dia (leitos, pacientes internados, altas, dias de "
                               "permanência) e os valores diários e de 7 dias."),
    ("CISAM_2026", "TOH diária do CISAM de jan a set/2026, fora da base de modelagem; reservada para comparar com as "
                   "previsões."),
    ("Conferencia_mensal", "Cada mês da base mensal ao lado do mesmo mês recalculado a partir da base diária."),
    ("Calendario", "Feriados considerados na coluna feriado."),
    ("Qualidade", "Período de cada série e lista dos dias removidos, com o motivo."),
    ("", None),
    ("COLUNAS DE Series_longo", None),
    ("numerador / denominador", "TOH: pacientes internados no dia / leitos do dia. TMP: dias de permanência das altas "
                                "do dia / altas do dia. Permitem agregar a base em qualquer período (semana, mês) "
                                "somando os dois e dividindo."),
    ("dia_semana", "seg, ter, qua, qui, sex, sáb, dom"),
    ("feriado", "1 em feriado nacional, feriado de Pernambuco, segunda e terça de Carnaval e feriados municipais do "
                "Recife (São João, Nossa Senhora do Carmo e Nossa Senhora da Conceição)"),
    ("periodo_covid", "1 de 01/03/2020 a 31/12/2021; pode ser usado como variável indicadora nos modelos"),
]


# =============================== ESCRITA ===============================
def escrever(abas: dict[str, pd.DataFrame], caminho: Path):
    with pd.ExcelWriter(caminho, engine="openpyxl") as xw:
        escrever_leia_me(xw.book, LEIA_ME)
        for nome, df in abas.items():
            df.to_excel(xw, sheet_name=nome, index=False)
            _formatar(xw.sheets[nome], df)
        xw.book.move_sheet("LEIA-ME", offset=-len(xw.book.sheetnames) + 1)
        xw.book.active = 0


def main():
    DESTINO.mkdir(parents=True, exist_ok=True)
    bol = ler_boletim()
    cal = calendario(pd.date_range("2008-01-01", FIM, freq="D"))
    s, removidos = series_longas(componentes(bol), cal)
    conf = conferencia_mensal(s)
    abas = {
        "Series_diarias": tabela_larga(s, cal),
        "Series_longo": s,
        "HUOC": detalhe(s, "HUOC", ("leitos (CNES)", "pacientes internados (censo SIH)")),
        "PROCAPE": detalhe(s, "PROCAPE", ("leitos (CNES)", "pacientes internados (censo SIH)")),
        "CISAM": detalhe(s, "CISAM", ("leitos (boletim)", "pacientes internados (boletim)")),
        "CISAM_2026": cisam_2026(bol),
        "Conferencia_mensal": conf,
        "Calendario": cal.loc[cal.feriado == 1, ["data", "dia_semana", "feriado_nome"]],
        "Qualidade": qualidade(s, removidos, bol),
    }
    escrever(abas, DESTINO / "base_consolidada_diaria.xlsx")
    s.to_csv(DESTINO / "series_diarias.csv", index=False)

    print("Séries diárias geradas:")
    resumo = s.groupby("serie", sort=False).agg(inicio=("data", "min"), fim=("data", "max"), dias=("valor", "size"),
                                                media=("valor", "mean"), dp=("valor", "std"),
                                                dp_7d=("valor_7d", "std"))
    resumo["removidos"] = [len(removidos[tuple(k.split("_"))]) for k in resumo.index]
    print(resumo.to_string(float_format=lambda v: f"{v:.2f}"))
    print("\nConferência com a base mensal (maior diferença absoluta por série):")
    print(conf.groupby("série")["diferença"].apply(lambda d: d.abs().max()).to_string(float_format=lambda v: f"{v:.4f}"))
    print(f"\nArquivos: {DESTINO / 'base_consolidada_diaria.xlsx'} e {DESTINO / 'series_diarias.csv'}")


def teste_final():
    """Séries de 2026 do SIH para o teste final dos modelos: TOH do HUOC e do PROCAPE e TMP dos
    três hospitais, de jan/2026 até o último dia com as altas completas, no formato de
    series_diarias.csv. Vêm de intermediarios/teste_final/ (coleta_sih.py teste_final) e ficam em
    series_diarias_teste_final.csv; a base do treino não muda. A TOH do CISAM de 2026 vem dos
    boletins (aba CISAM_2026 da planilha)."""
    pasta = SAIDA / "teste_final"
    nomes, partes = ["numerador", "denominador"], []
    for h in HOSPITAIS:
        d = pd.read_csv(pasta / f"{h}_diario.csv", index_col=0, parse_dates=True)
        t = pd.read_csv(pasta / f"{h}_tmp_diario.csv", index_col="data", parse_dates=True)
        ini, fim = d.index.min(), d.index.max()
        if h != "CISAM":
            partes.append(montar_serie(h, "TOH", d[["censo", "leitos"]].set_axis(nomes, axis=1), FONTE_SIH, ini, fim)[0])
        partes.append(montar_serie(h, "TMP", t[["dias_permanencia", "altas"]].set_axis(nomes, axis=1), FONTE_SIH,
                                   ini, fim)[0])
    s = pd.concat(partes, ignore_index=True)
    s = s[["serie", "hospital", "indicador", "data", "valor", "numerador", "denominador", "unidade", "fonte"]]
    s.to_csv(DESTINO / "series_diarias_teste_final.csv", index=False)
    print(s.groupby("serie").agg(inicio=("data", "min"), fim=("data", "max"), dias=("valor", "size"),
                                 media=("valor", "mean")).to_string(float_format=lambda v: f"{v:.2f}"))
    print(f"Arquivo: {DESTINO / 'series_diarias_teste_final.csv'}")


if __name__ == "__main__":
    teste_final() if "--teste-final" in sys.argv else main()
