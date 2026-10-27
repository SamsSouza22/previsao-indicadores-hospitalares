"""
Série mensal da Taxa de Ocupação Hospitalar (TOH) do CISAM a partir dos boletins diários.

Os boletins diários (novas-infos/BOLETIM DIÁRIO) registram, para cada dia e cada setor,
a capacidade instalada e o número de leitos ocupados. Este script:

  1. lê todas as abas mensais de todos os arquivos (formatos de 2017 a 2026);
  2. descarta registros inválidos (abas-modelo vazias, datas fora da aba, dias não preenchidos);
  3. descarta erros de digitação evidentes (ocupados > 2x a capacidade usual do setor);
  4. agrega por mês: TOH = 100 * soma(leitos ocupados) / soma(capacidade), só nos setores
     de internação (pacientes-dia / leitos-dia, como na Portaria GM/MS nº 312/2002).

Uso (a partir da raiz do repositório):
  python 01_coleta_dados/boletins_cisam.py     # gera dados/intermediarios/CISAM_boletim_*.csv

Os boletins não registram altas, então não permitem calcular o TMP do CISAM (que vem do SIH).
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
PASTA_BOLETINS = RAIZ / "dados" / "fontes" / "BOLETIM DIÁRIO"
OUT = RAIZ / "dados" / "intermediarios"

MESES = {m: i for i, m in enumerate(
    ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
     "agosto", "setembro", "outubro", "novembro", "dezembro"], 1)}

# Setores que NÃO são leitos de internação (Portaria 312/2002: leitos de observação e de
# pré-parto não entram no censo). PROMARIAS (0-2 leitos, desde jul/2025) e Centro de Parto
# Normal (só em 2026) também ficam de fora.
SETORES_EXCLUIDOS = {
    "Urgência e Emergência Obstétrica",
    "Pré-Parto",
    "PROMARIAS",
    "Centro de Parto Normal",
}
# Ocupação acima deste múltiplo da capacidade usual do setor é tratada como erro de digitação
# (ex.: 140 pacientes em uma UTI de 10 leitos).
LIMITE_ERRO_DIGITACAO = 2.0
# Mês com menos dias registrados que isto fica sem valor (seria pouco representativo)
MIN_DIAS_MES = 10


# =============================== LEITURA ===============================
def _como_data(valor) -> pd.Timestamp | None:
    if isinstance(valor, pd.Timestamp) or hasattr(valor, "year"):
        return pd.Timestamp(valor)
    if isinstance(valor, str) and re.fullmatch(r"\d{2}/\d{2}/\d{4}", valor.strip()):
        return pd.to_datetime(valor.strip(), format="%d/%m/%Y")
    return None


def _ler_aba(df: pd.DataFrame) -> list[dict]:
    """Uma aba = um mês. Cada setor ocupa três colunas: capacidade, ocupados, taxa."""
    linha_sub = next(i for i in range(len(df))
                     if df.iloc[i].astype(str).str.contains("Capacidade", case=False).any())
    linha_setores = next(i for i in range(linha_sub - 1, -1, -1)
                         if df.iloc[i].astype(str).str.contains("Alojamento", case=False).any())
    setores = {}
    for col, valor in df.iloc[linha_setores].items():
        nome = re.sub(r"\s+", " ", str(valor)).strip() if pd.notna(valor) else ""
        if nome and "Procedimento" not in nome and nome not in ("Dia", "DATA"):
            setores[col] = nome
    linhas = []
    for i in range(linha_sub + 1, len(df)):
        data = _como_data(df.iat[i, 0])
        if data is None:
            continue
        for col, nome in setores.items():
            linhas.append({
                "data": data,
                "setor": nome,
                "capacidade": pd.to_numeric(df.iat[i, col], errors="coerce"),
                "ocupados": pd.to_numeric(df.iat[i, col + 1], errors="coerce"),
            })
    return linhas


def ler_boletins(pasta: Path = PASTA_BOLETINS) -> pd.DataFrame:
    """Lê todos os arquivos e devolve um registro por dia e setor, com o arquivo de origem."""
    registros = []
    for arquivo in sorted(pasta.glob("BOLETIM *")):
        ano_arquivo = int(re.search(r"(20\d{2})", arquivo.name).group(1))
        planilha = pd.ExcelFile(arquivo)
        for aba in planilha.sheet_names:
            mes_aba = MESES.get(aba.strip().lower().split()[0])
            if mes_aba is None:          # CONSOLIDADO ANUAL, Plan1 etc.
                continue
            for r in _ler_aba(planilha.parse(aba, header=None)):
                r.update(arquivo=arquivo.name, aba=aba, ano_arquivo=ano_arquivo, mes_aba=mes_aba)
                registros.append(r)
    d = pd.DataFrame(registros)
    d["setor"] = d["setor"].str.replace("Enfermaria de ginecologia", "Enfermaria de Ginecologia")
    return d


# =============================== TRATAMENTO ===============================
def limpar(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Aplica as regras de limpeza. Devolve (dados limpos, log do que foi descartado)."""
    log = []

    def descartar(mask: pd.Series, motivo: str):
        nonlocal d
        if mask.any():
            x = d[mask]
            log.append(x.assign(motivo=motivo))
            d = d[~mask]

    # 1. data fora do mês/ano da aba (erros de digitação de data e abas-modelo copiadas
    #    de outro ano, como a aba "Dezembro" do arquivo de 2026 com datas de 2025)
    descartar((d.data.dt.month != d.mes_aba) | (d.data.dt.year != d.ano_arquivo),
              "data fora do mês/ano da aba")
    # 2. dias não preenchidos: todos os setores vazios ou zerados (abas-modelo de meses futuros)
    soma_dia = d.groupby(["arquivo", "aba", "data"]).ocupados.transform(lambda s: s.fillna(0).sum())
    descartar(soma_dia == 0, "dia não preenchido")
    # 3. setor sem ocupação informada
    descartar(d.ocupados.isna() | d.capacidade.isna(), "setor sem valor no dia")
    # 4. o mesmo dia em dois arquivos: fica o do arquivo específico do mês
    #    (ex.: "BOLETIM 2026 - AGOSTO" prevalece sobre a aba Agosto de "ATE JULHO")
    d = d.assign(especifico=~d.arquivo.str.contains("ATE", case=False))
    d = d.sort_values(["especifico"], ascending=False)
    descartar(d.duplicated(["data", "setor"], keep="first"), "dia repetido em outro arquivo")
    # 5. erro de digitação: ocupados > 2x a capacidade usual (moda) do setor. Só nos setores
    #    de internação: urgência e pré-parto lotam acima da capacidade normalmente e não
    #    entram na TOH.
    cap_usual = d.groupby("setor").capacidade.transform(lambda s: s.mode().iloc[0])
    descartar(~d.setor.isin(SETORES_EXCLUIDOS) & (d.ocupados > LIMITE_ERRO_DIGITACAO * cap_usual),
              "provável erro de digitação")

    d = d.drop(columns=["especifico"]).sort_values(["data", "setor"]).reset_index(drop=True)
    log = pd.concat(log, ignore_index=True) if log else pd.DataFrame()
    return d, log


def mensal(d: pd.DataFrame, por_setor: bool = False) -> pd.DataFrame:
    """TOH mensal = 100 * soma(ocupados) / soma(capacidade) nos setores de internação."""
    d = d[~d.setor.isin(SETORES_EXCLUIDOS)]
    chaves = [d.data.dt.to_period("M").dt.to_timestamp().rename("mes")]
    if por_setor:
        chaves.append("setor")
    m = d.groupby(chaves).agg(ocupados_dia=("ocupados", "sum"),
                              capacidade_dia=("capacidade", "sum"),
                              dias_registrados=("data", "nunique")).reset_index()
    m["dias_no_mes"] = m.mes.dt.days_in_month
    m["toh"] = 100 * m.ocupados_dia / m.capacidade_dia
    if por_setor:
        return m
    # grade completa de meses, para que meses sem nenhum boletim apareçam como ausentes
    grade = pd.DataFrame({"mes": pd.date_range(m.mes.min(), m.mes.max(), freq="MS")})
    m = grade.merge(m, on="mes", how="left")
    m["dias_no_mes"] = m.mes.dt.days_in_month
    m["dias_registrados"] = m.dias_registrados.fillna(0).astype(int)
    m.loc[m.dias_registrados < MIN_DIAS_MES, "toh"] = np.nan
    m["qualidade"] = np.select(
        [m.dias_registrados == 0, m.toh.isna(), m.dias_registrados < m.dias_no_mes],
        ["ausente", "insuficiente", "parcial"], "completo")
    return m


def diario(d: pd.DataFrame) -> pd.DataFrame:
    """TOH diária = 100 * ocupados / capacidade, somando os setores de internação do dia.
    O dia é marcado como incompleto quando falta algum setor que aparece no resto do mês
    (a TOH dele seria calculada só com parte do hospital)."""
    d = d[~d.setor.isin(SETORES_EXCLUIDOS)]
    setores_mes = d.groupby(d.data.dt.to_period("M")).setor.nunique()
    t = d.groupby("data").agg(ocupados=("ocupados", "sum"), capacidade=("capacidade", "sum"),
                              setores=("setor", "nunique")).reset_index()
    t["setores_no_mes"] = t.data.dt.to_period("M").map(setores_mes).values
    t["toh"] = 100 * t.ocupados / t.capacidade
    t["completo"] = t.setores == t.setores_no_mes
    return t


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    bruto = ler_boletins()
    limpo, log = limpar(bruto)
    m = mensal(limpo)
    s = mensal(limpo, por_setor=True)
    dia = diario(limpo)
    limpo.drop(columns=["ano_arquivo", "mes_aba"]).to_csv(OUT / "CISAM_boletim_diario.csv", index=False)
    dia.to_csv(OUT / "CISAM_boletim_toh_diaria.csv", index=False)
    log.to_csv(OUT / "CISAM_boletim_descartes.csv", index=False)
    m.to_csv(OUT / "CISAM_boletim_mensal.csv", index=False)
    s.to_csv(OUT / "CISAM_boletim_setores.csv", index=False)

    print(f"Registros lidos (dia x setor): {len(bruto)} | válidos: {len(limpo)}")
    if len(log):
        print("Descartes por motivo:")
        print(log.motivo.value_counts().to_string())
        erros = log[log.motivo == "provável erro de digitação"]
        print(erros[["data", "setor", "capacidade", "ocupados", "arquivo"]].to_string(index=False))
    print(f"\nSérie diária: {len(dia)} dias com boletim, {(~dia.completo).sum()} com algum setor faltando")
    print(f"Série mensal: {m.mes.min():%Y-%m} a {m.mes.max():%Y-%m}")
    print(m.qualidade.value_counts().to_string())
    print(m[m.qualidade != "completo"][["mes", "dias_registrados", "dias_no_mes", "toh", "qualidade"]]
          .to_string(index=False, float_format=lambda v: f"{v:.1f}"))


if __name__ == "__main__":
    main()
