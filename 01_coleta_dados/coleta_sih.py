"""
Coleta dos dados do SIH/SUS e do CNES (DATASUS) - HUOC / PROCAPE / CISAM (Complexo Hospitalar da UPE)

Pipeline:
  DATASUS (SIH-RD + CNES-LT)  ->  censo diário estimado  ->  séries diária/semanal/mensal de TOH e TMP

Uso (nesta ordem, a partir da raiz do repositório):
  python 01_coleta_dados/coleta_sih.py descobrir     # lista estabelecimentos para conferência
  python 01_coleta_dados/coleta_sih.py baixar        # baixa e converte SIH e CNES para parquet (demora)
  python 01_coleta_dados/coleta_sih.py complementar  # baixa só as competências SIH que completam o fim da série
  python 01_coleta_dados/coleta_sih.py serie         # monta séries diária, semanal e mensal (TOH e TMP)
  python 01_coleta_dados/coleta_sih.py teste_final   # dados de 2026 para o teste final dos modelos (à parte)

Os dados baixados ficam em dados/brutos/ e as séries em dados/intermediarios/.

Dependências:
  pip install pandas numpy pyarrow dbfread datasus-dbc matplotlib

IMPORTANTE: a ocupação aqui é uma ESTIMATIVA a partir de dados administrativos do SUS
(AIHs pagas). Não é o censo hospitalar real. Deixe isso explícito na metodologia do TCC.
"""
from __future__ import annotations

import argparse
import re
import time
from ftplib import FTP
from pathlib import Path

import numpy as np
import pandas as pd

# =============================== CONFIGURAÇÃO ===============================
UF = "PE"
MUNIC_RECIFE = "261160"                 # código IBGE (6 dígitos) usado no SIH
ANO_INI, MES_INI = 2008, 1              # início da série (SIH 'novo' começa em 2008)
ANO_FIM, MES_FIM = 2025, 12             # último mês de competência a baixar (fim da série)
# Competências baixadas só para completar o fim da série: a AIH é apresentada até
# 4 meses depois da alta (100% das altas de 2019-2024 nos três hospitais), então as
# altas de dez/2025 só ficam completas com as competências de jan a abr/2026.
# Esses arquivos não estendem a série, que continua terminando em ANO_FIM/MES_FIM.
COMPL_ANO_FIM, COMPL_MES_FIM = 2026, 4
FIM_SERIE = pd.Timestamp(ANO_FIM, MES_FIM, 1) + pd.offsets.MonthEnd(0)
# Teste final dos modelos (comando 'teste_final'): com as competências até TESTE_COMPL, as altas
# ficam completas até 4 meses antes (TESTE_FIM). Os dias de TESTE_INI a TESTE_FIM vão para
# dados/intermediarios/teste_final/, separados da série do treino, que não muda.
TESTE_COMPL_ANO_FIM, TESTE_COMPL_MES_FIM = 2026, 8
TESTE_INI = FIM_SERIE + pd.Timedelta(days=1)
TESTE_FIM = pd.Timestamp(TESTE_COMPL_ANO_FIM, TESTE_COMPL_MES_FIM, 1) - pd.DateOffset(months=4) + pd.offsets.MonthEnd(0)

# CNES (7 dígitos, como STRING, com zeros à esquerda) das unidades do projeto.
HOSPITAIS: dict[str, str] = {
    "HUOC": "0000477",
    "PROCAPE": "3983730",
    "CISAM": "2711613",
}

COL_LEITOS = "QT_SUS"        # ou "QT_EXIST" (leitos existentes). Os 3 hospitais são 100% SUS.
EXCLUIR_TP_LEITO = {7}       # 7 = Hospital-Dia (confira no dicionário do CNES-LT)
DIAS_PERM_MAX = 365          # descarta internações absurdamente longas (erros de digitação)
CORTE_INICIO_DIAS = 90       # período de "aquecimento" do censo (descartado)
CORTE_FIM_DIAS = 90          # fim da série é subestimado (altas ainda não processadas)

FTP_HOST = "ftp.datasus.gov.br"
SIH_DIR = "/dissemin/publicos/SIHSUS/200801_/Dados/"
LT_DIR = "/dissemin/publicos/CNES/200508_/Dados/LT/"
SIH_COLS = ["CNES", "N_AIH", "DT_INTER", "DT_SAIDA", "DIAS_PERM", "MUNIC_MOV", "IDENT"]
LT_COLS = ["CNES", "COMPETEN", "TP_LEITO", "CODLEITO", "QT_EXIST", "QT_SUS", "QT_NSUS"]

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "dados" / "brutos"          # parquet do SIH (sih/) e do CNES (lt/)
RAW = DATA / "raw"                        # .dbc temporários durante o download
OUT = RAIZ / "dados" / "intermediarios"   # séries geradas pelo comando 'serie'
OUT_TESTE = OUT / "teste_final"           # dados de 2026 do comando 'teste_final'


# =============================== DOWNLOAD ===============================
def normalizar_cnes(valor) -> str | None:
    """Padroniza o CNES para sete caracteres, preservando zeros à esquerda."""
    if valor is None or pd.isna(valor):
        return None
    return str(valor).strip().split(".", 1)[0].zfill(7)


def _proximo_mes(ano: int, mes: int) -> tuple[int, int]:
    return (ano + 1, 1) if mes == 12 else (ano, mes + 1)


def _meses(a0: int, m0: int, a1: int, m1: int):
    y, m = a0, m0
    while (y, m) <= (a1, m1):
        yield y, m
        m += 1
        if m == 13:
            y, m = y + 1, 1


def _baixar_ftp(dir_remoto: str, nome: str, destino: Path, tentativas: int = 3) -> bool:
    """Baixa um arquivo do FTP do DATASUS. Retorna False se não existir/indisponível."""
    if destino.exists():
        return True
    for t in range(tentativas):
        try:
            with FTP(FTP_HOST, timeout=60) as ftp:
                ftp.login()
                ftp.cwd(dir_remoto)
                with open(destino, "wb") as f:
                    ftp.retrbinary(f"RETR {nome}", f.write)
            return True
        except Exception as e:  # noqa: BLE001
            if destino.exists():
                destino.unlink()
            if "550" in str(e):          # arquivo não existe: não adianta repetir
                return False
            time.sleep(3 * (t + 1))
    return False


def _dbc_para_df(dbc: Path, colunas: list[str], filtro_cnes: set[str] | None = None) -> pd.DataFrame:
    """Descomprime .dbc -> .dbf e lê só as colunas necessárias (opcionalmente filtrando CNES)."""
    import datasus_dbc
    from dbfread import DBF

    dbf = dbc.with_suffix(".dbf")
    if not dbf.exists():
        datasus_dbc.decompress(str(dbc), str(dbf))
    tabela = DBF(str(dbf), encoding="iso-8859-1", load=False,
                 ignore_missing_memofile=True, char_decode_errors="replace")
    linhas = []
    for r in tabela:
        cnes = normalizar_cnes(r.get("CNES"))
        if filtro_cnes is not None and cnes not in filtro_cnes:
            continue
        linha = {c: r.get(c) for c in colunas}
        if "CNES" in linha:
            linha["CNES"] = cnes
        linhas.append(linha)
    dbf.unlink()
    return pd.DataFrame(linhas, columns=colunas)


# =============================== LÓGICA PRINCIPAL ===============================
def censo_diario(rd_h: pd.DataFrame, ini: pd.Timestamp, corte_ini: int = CORTE_INICIO_DIAS,
                 corte_fim: int = CORTE_FIM_DIAS, fim_serie: pd.Timestamp = FIM_SERIE) -> pd.Series:
    """
    Reconstrói o censo diário (pacientes internados à meia-noite) de UM hospital
    a partir das AIHs: cada internação ocupa um leito de DT_INTER até DT_SAIDA (exclusive).
    """
    d = rd_h.copy()
    d["DT_INTER"] = pd.to_datetime(d["DT_INTER"], format="%Y%m%d", errors="coerce")
    d["DT_SAIDA"] = pd.to_datetime(d["DT_SAIDA"], format="%Y%m%d", errors="coerce")
    d = d.dropna(subset=["DT_INTER", "DT_SAIDA"])

    # mesma AIH reapresentada em competências diferentes: fica a mais recente
    if "COMPET_ARQ" in d.columns:
        d = d.sort_values("COMPET_ARQ")
    d = d.drop_duplicates(subset="N_AIH", keep="last")

    dur = (d["DT_SAIDA"] - d["DT_INTER"]).dt.days
    d = d[(dur >= 0) & (dur <= DIAS_PERM_MAX)]
    d = d[d["DT_INTER"] >= ini]          # internações anteriores ao início enviesariam o censo

    # com as competências complementares baixadas, o corte de atraso cai depois
    # do fim da série; os dias além de fim_serie não entram no censo
    fim = min(d["DT_SAIDA"].max() - pd.Timedelta(days=corte_fim), fim_serie)
    idx = pd.date_range(ini, fim, freq="D")
    entradas = d.groupby("DT_INTER").size().reindex(idx, fill_value=0)
    saidas = d.groupby("DT_SAIDA").size().reindex(idx, fill_value=0)
    censo = (entradas - saidas).cumsum()
    return censo.loc[ini + pd.Timedelta(days=corte_ini):].rename("censo")


def leitos_diarios(lt_h: pd.DataFrame, idx: pd.DatetimeIndex) -> pd.Series:
    """Leitos do CNES por mês (somando tipos, exceto hospital-dia), repetidos em cada dia do mês."""
    l = lt_h.copy()
    l["TP_LEITO"] = pd.to_numeric(l["TP_LEITO"], errors="coerce")
    l = l[~l["TP_LEITO"].isin(EXCLUIR_TP_LEITO)]
    l[COL_LEITOS] = pd.to_numeric(l[COL_LEITOS], errors="coerce").fillna(0)
    por_mes = l.groupby("COMPETEN")[COL_LEITOS].sum()
    por_mes.index = pd.to_datetime(por_mes.index, format="%Y%m").to_period("M")
    meses_dia = idx.to_period("M")
    grade = pd.period_range(meses_dia.min(), meses_dia.max(), freq="M")
    por_mes = por_mes.reindex(grade).ffill().bfill()   # mês sem arquivo = repete o anterior
    return pd.Series(por_mes.reindex(meses_dia).values, index=idx, name="leitos")


def tmp_anual(rd_h: pd.DataFrame) -> pd.Series:
    """Tempo médio de permanência (dias) por ano de saída - para checagem."""
    d = rd_h.copy()
    d["DT_SAIDA"] = pd.to_datetime(d["DT_SAIDA"], format="%Y%m%d", errors="coerce")
    d["DIAS_PERM"] = pd.to_numeric(d["DIAS_PERM"], errors="coerce")
    d = d.dropna(subset=["DT_SAIDA", "DIAS_PERM"]).drop_duplicates(subset="N_AIH", keep="last")
    d = d[d["DIAS_PERM"] <= DIAS_PERM_MAX]
    g = d.groupby(d["DT_SAIDA"].dt.year)["DIAS_PERM"]
    return (g.sum() / g.size()).rename("TMP_dias")


def _altas(rd_h: pd.DataFrame, fim_serie: pd.Timestamp = FIM_SERIE) -> pd.DataFrame:
    """AIHs válidas (uma por N_AIH) com alta dentro da série: base do cálculo do TMP."""
    d = rd_h.copy()
    d["DT_SAIDA"] = pd.to_datetime(d["DT_SAIDA"], format="%Y%m%d", errors="coerce")
    d["DIAS_PERM"] = pd.to_numeric(d["DIAS_PERM"], errors="coerce")
    d = d.dropna(subset=["DT_SAIDA", "DIAS_PERM"])
    d = d[(d["DT_SAIDA"] >= pd.Timestamp(ANO_INI, MES_INI, 1)) & (d["DT_SAIDA"] <= fim_serie)]
    if "COMPET_ARQ" in d.columns:
        d = d.sort_values("COMPET_ARQ")
    d = d.drop_duplicates(subset="N_AIH", keep="last")
    return d[(d["DIAS_PERM"] >= 0) & (d["DIAS_PERM"] <= DIAS_PERM_MAX)]


def tmp_mensal(rd_h: pd.DataFrame) -> pd.DataFrame:
    """Calcula TMP por mês de alta, usando a média de DIAS_PERM das AIHs."""
    d = _altas(rd_h)
    d["mes"] = d["DT_SAIDA"].dt.to_period("M").dt.to_timestamp()
    agrupado = d.groupby("mes")["DIAS_PERM"].agg(
        altas="size", dias_permanencia="sum", tmp_dias="mean"
    )
    return agrupado


def tmp_diario(rd_h: pd.DataFrame, fim_serie: pd.Timestamp = FIM_SERIE) -> pd.DataFrame:
    """TMP por dia de alta: a mesma conta do mensal, com o dia no lugar do mês.
    Dias sem nenhuma alta não aparecem (o TMP não é definido sem altas)."""
    d = _altas(rd_h, fim_serie)
    return d.groupby(d["DT_SAIDA"].rename("data"))["DIAS_PERM"].agg(
        altas="size", dias_permanencia="sum", tmp_dias="mean"
    )


def montar_serie_hospital(rd: pd.DataFrame, lt: pd.DataFrame, cnes: str, ini: pd.Timestamp,
                          fim_serie: pd.Timestamp = FIM_SERIE):
    """Retorna as séries diária, semanal e mensal de um hospital."""
    cnes = normalizar_cnes(cnes)
    rd_h = rd[rd["CNES"] == cnes]
    lt_h = lt[lt["CNES"] == cnes]
    if rd_h.empty:
        raise ValueError(f"Nenhum registro SIH encontrado para o CNES {cnes}.")
    if lt_h.empty:
        raise ValueError(f"Nenhum registro CNES-LT encontrado para o CNES {cnes}.")
    censo = censo_diario(rd_h, ini, fim_serie=fim_serie)
    leitos = leitos_diarios(lt_h, censo.index)
    diario = pd.concat([censo, leitos], axis=1)
    diario["ocupacao"] = 100 * diario["censo"] / diario["leitos"].replace(0, np.nan)
    semanal = diario.resample("W-SUN").mean().iloc[1:-1]      # tira semanas parciais
    mensal = diario[["censo", "leitos"]].resample("MS").sum()
    mensal["dias_observados"] = diario["censo"].resample("MS").count()
    mensal["dias_no_mes"] = mensal.index.days_in_month
    mensal["ocupacao"] = 100 * mensal["censo"] / mensal["leitos"].replace(0, np.nan)
    # O censo possui cortes de aquecimento e de atraso no fim da base. Meses
    # parciais não devem entrar como observações completas no modelo.
    mensal.loc[mensal["dias_observados"] < mensal["dias_no_mes"], "ocupacao"] = np.nan
    mensal = mensal.rename(columns={"censo": "pacientes_dia", "leitos": "leitos_dia"})
    return diario, semanal, mensal


# =============================== COMANDOS ===============================
def cmd_descobrir(ano: int = 2023, mes: int = 6):
    RAW.mkdir(parents=True, exist_ok=True)
    nome = f"RD{UF}{ano % 100:02d}{mes:02d}"
    dbc = RAW / f"{nome}.dbc"
    print(f"Baixando {nome} (só para identificar os hospitais)...")
    if not _baixar_ftp(SIH_DIR, f"{nome}.dbc", dbc):
        raise SystemExit("Não consegui baixar. Tente outro mês/ano: descobrir --ano 2022 --mes 6")
    df = _dbc_para_df(dbc, SIH_COLS)
    dbc.unlink(missing_ok=True)
    df["CNES"] = df["CNES"].map(normalizar_cnes)
    rec = df[df["MUNIC_MOV"] == MUNIC_RECIFE].copy()
    rec["DIAS_PERM"] = pd.to_numeric(rec["DIAS_PERM"], errors="coerce")
    resumo = rec.groupby("CNES").agg(aih=("N_AIH", "count"), dias_perm_medio=("DIAS_PERM", "mean"))
    print("\nEstabelecimentos com internações em Recife nesse mês:\n")
    print(resumo.sort_values("aih", ascending=False).head(25).round(1))
    print("\nOs códigos do projeto já estão configurados no topo do script; use esta lista apenas para conferência.")


FONTES = {
    "sih": ("SIH-RD", SIH_DIR, "RD", SIH_COLS),
    "lt": ("CNES-LT", LT_DIR, "LT", LT_COLS),
}


def _codigos_projeto() -> set[str]:
    faltam = [k for k, v in HOSPITAIS.items() if not normalizar_cnes(v)]
    if faltam:
        raise SystemExit(f"Preencha HOSPITAIS com o CNES de: {faltam} (rode 'descobrir' antes).")
    return {normalizar_cnes(v) for v in HOSPITAIS.values()}


def _baixar_periodo(pasta: str, codigos: set[str], inicio: tuple[int, int], fim: tuple[int, int]):
    """Baixa as competências de `inicio` a `fim` (inclusive). Arquivos já convertidos são pulados."""
    tipo, dir_remoto, pref, cols = FONTES[pasta]
    RAW.mkdir(parents=True, exist_ok=True)
    (DATA / pasta).mkdir(exist_ok=True)
    for y, m in _meses(*inicio, *fim):
        nome = f"{pref}{UF}{y % 100:02d}{m:02d}"
        saida = DATA / pasta / f"{nome}.parquet"
        if saida.exists():
            continue
        dbc = RAW / f"{nome}.dbc"
        if not _baixar_ftp(dir_remoto, f"{nome}.dbc", dbc):
            print(f"[{tipo}] {nome}: indisponível, pulando")
            continue
        df = _dbc_para_df(dbc, cols, codigos)
        df["COMPET_ARQ"] = f"{y}{m:02d}"
        if tipo == "CNES-LT" and "COMPETEN" in df:
            df["COMPETEN"] = f"{y}{m:02d}"      # garante a competência a partir do nome do arquivo
        df.to_parquet(saida)
        dbc.unlink(missing_ok=True)
        print(f"[{tipo}] {nome}: {len(df)} linhas")


def cmd_baixar():
    codigos = _codigos_projeto()
    for pasta in FONTES:
        _baixar_periodo(pasta, codigos, (ANO_INI, MES_INI), (ANO_FIM, MES_FIM))


def cmd_complementar():
    """Baixa só as competências SIH posteriores ao fim da série, que trazem as AIHs
    das altas ocorridas nos últimos meses do período. Leitos (CNES-LT) não são
    necessários, porque a série não passa de ANO_FIM/MES_FIM."""
    codigos = _codigos_projeto()
    inicio = _proximo_mes(ANO_FIM, MES_FIM)
    print(f"Competências SIH de {inicio[0]}-{inicio[1]:02d} a {COMPL_ANO_FIM}-{COMPL_MES_FIM:02d}, "
          f"usadas só para completar as altas até {ANO_FIM}-{MES_FIM:02d}.")
    _baixar_periodo("sih", codigos, inicio, (COMPL_ANO_FIM, COMPL_MES_FIM))


def _ler(pasta: str, fim: tuple[int, int] = (ANO_FIM, MES_FIM)) -> pd.DataFrame:
    arqs = []
    for arquivo in sorted((DATA / pasta).glob("*.parquet")):
        match = re.search(r"(\d{2})(\d{2})$", arquivo.stem)
        if match is None:
            continue
        ano = 2000 + int(match.group(1))
        mes = int(match.group(2))
        if (ANO_INI, MES_INI) <= (ano, mes) <= fim:
            arqs.append(arquivo)
    if not arqs:
        raise SystemExit(f"Nada em {DATA / pasta}. Rode 'baixar' primeiro.")
    return pd.concat((pd.read_parquet(a) for a in arqs), ignore_index=True)


def cmd_serie():
    import matplotlib.pyplot as plt
    OUT.mkdir(parents=True, exist_ok=True)
    rd, lt = _ler("sih", fim=(COMPL_ANO_FIM, COMPL_MES_FIM)), _ler("lt")
    ultima = f"RD{UF}{COMPL_ANO_FIM % 100:02d}{COMPL_MES_FIM:02d}.parquet"
    if not (DATA / "sih" / ultima).exists():
        print(f"AVISO: {ultima} não encontrado; os últimos meses até {ANO_FIM}-{MES_FIM:02d} ficarão "
              "incompletos. Rode 'python 01_coleta_dados/coleta_sih.py complementar' antes.")
    rd["CNES"] = rd["CNES"].map(normalizar_cnes)
    lt["CNES"] = lt["CNES"].map(normalizar_cnes)
    ini = pd.Timestamp(ANO_INI, MES_INI, 1)
    integradas = []
    for nome, cnes in HOSPITAIS.items():
        cnes = normalizar_cnes(cnes)
        diario, semanal, mensal = montar_serie_hospital(rd, lt, cnes, ini)
        rd_h = rd[rd["CNES"] == cnes]
        tmp = tmp_mensal(rd_h)
        tmp_diario(rd_h).to_csv(OUT / f"{nome}_tmp_diario.csv")
        mensal = mensal.join(tmp, how="outer")
        # Sem altas e sem pacientes observados, zero representa ausência de
        # registros SIH, não uma ocupação real de zero por cento.
        sem_registros = mensal["altas"].isna() & mensal["pacientes_dia"].fillna(0).eq(0)
        mensal.loc[sem_registros, "ocupacao"] = np.nan
        mensal.insert(0, "hospital", nome)
        mensal.index.name = "mes"
        diario.to_csv(OUT / f"{nome}_diario.csv")
        semanal.to_csv(OUT / f"{nome}_semanal.csv")
        mensal.to_csv(OUT / f"{nome}_mensal.csv")
        mensal[["altas", "dias_permanencia", "tmp_dias"]].to_csv(OUT / f"{nome}_tmp_mensal.csv")
        integradas.append(mensal.reset_index())
        print(f"\n===== {nome} (CNES {cnes}) =====")
        anual = mensal.groupby(mensal.index.year)[["leitos_dia", "ocupacao", "tmp_dias"]].mean().round(1)
        print(anual)
        print("-> Compare 'leitos' com os números oficiais (HUOC ~439, PROCAPE ~252, CISAM ~108 em 2020)")
        print("-> Ocupação > 100% é possível (leitos extras) mas valores absurdos indicam erro de leitos.")
        fig, ax = plt.subplots(figsize=(11, 3.5))
        semanal["ocupacao"].plot(ax=ax)
        ax.set(title=f"{nome} - ocupação semanal estimada (%)", xlabel="", ylabel="%")
        fig.tight_layout()
        fig.savefig(OUT / f"{nome}_semanal.png", dpi=130)
        plt.close(fig)
    if integradas:
        pd.concat(integradas, ignore_index=True).to_csv(OUT / "serie_modelagem.csv", index=False)
        print(f"\nSérie integrada gerada em {OUT / 'serie_modelagem.csv'}")


def cmd_teste_final():
    """Dados de 2026 para o teste final dos modelos. Baixa as competências SIH seguintes às da
    série (até TESTE_COMPL) e os leitos do CNES de 2026, e grava o censo, os leitos e o TMP por dia
    de TESTE_INI a TESTE_FIM em OUT_TESTE. O censo é reconstruído desde ANO_INI, como na série, mas
    só os dias de teste são gravados; os arquivos da série do treino não mudam."""
    codigos = _codigos_projeto()
    fim_sih, fim_lt = (TESTE_COMPL_ANO_FIM, TESTE_COMPL_MES_FIM), (TESTE_FIM.year, TESTE_FIM.month)
    print(f"Competências SIH até {fim_sih[0]}-{fim_sih[1]:02d} e leitos até {fim_lt[0]}-{fim_lt[1]:02d}: "
          f"dias de {TESTE_INI.date()} a {TESTE_FIM.date()}.")
    _baixar_periodo("sih", codigos, _proximo_mes(COMPL_ANO_FIM, COMPL_MES_FIM), fim_sih)
    _baixar_periodo("lt", codigos, _proximo_mes(ANO_FIM, MES_FIM), fim_lt)
    rd, lt = _ler("sih", fim=fim_sih), _ler("lt", fim=fim_lt)
    rd["CNES"] = rd["CNES"].map(normalizar_cnes)
    lt["CNES"] = lt["CNES"].map(normalizar_cnes)
    OUT_TESTE.mkdir(parents=True, exist_ok=True)
    ini = pd.Timestamp(ANO_INI, MES_INI, 1)
    for nome, cnes in HOSPITAIS.items():
        cnes = normalizar_cnes(cnes)
        diario, _, _ = montar_serie_hospital(rd, lt, cnes, ini, fim_serie=TESTE_FIM)
        tmp = tmp_diario(rd[rd["CNES"] == cnes], fim_serie=TESTE_FIM)
        diario.loc[TESTE_INI:].to_csv(OUT_TESTE / f"{nome}_diario.csv")
        tmp.loc[TESTE_INI:].to_csv(OUT_TESTE / f"{nome}_tmp_diario.csv")
        d, t = diario.loc[TESTE_INI:], tmp.loc[TESTE_INI:]
        print(f"{nome}: TOH em {len(d)} dias (média {d.ocupacao.mean():.1f}%, até {d.index.max().date()}); "
              f"TMP em {len(t)} dias com alta ({t.dias_permanencia.sum() / t.altas.sum():.2f} dias)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("descobrir")
    d.add_argument("--ano", type=int, default=2023)
    d.add_argument("--mes", type=int, default=6)
    sub.add_parser("baixar")
    sub.add_parser("complementar")
    sub.add_parser("serie")
    sub.add_parser("teste_final")
    a = ap.parse_args()
    if a.cmd == "descobrir":
        cmd_descobrir(a.ano, a.mes)
    else:
        {"baixar": cmd_baixar, "complementar": cmd_complementar, "serie": cmd_serie,
         "teste_final": cmd_teste_final}[a.cmd]()
