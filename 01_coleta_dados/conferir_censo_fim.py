"""
Confere se o censo do fim da base de treino (TOH do HUOC e do PROCAPE) está subestimado por AIHs
ainda não apresentadas.

O censo de um dia conta as internações em curso naquele dia. Um paciente internado no fim da base e
com alta meses depois só entra no censo se a AIH dele já tiver sido apresentada. A regra dos 4 meses
(METODOLOGIA_DADOS.md, seção 2.1) garante as altas, mas não diz nada sobre esse caso. Este script
reconstrói o censo dos últimos meses da base de duas formas, com as competências usadas na base de
treino (até COMPL_ANO_FIM/COMPL_MES_FIM) e com as competências mais recentes baixadas para o teste
final (até TESTE_COMPL_ANO_FIM/TESTE_COMPL_MES_FIM), e mostra a diferença.

Uso (a partir da raiz do repositório, depois de 'coleta_sih.py teste_final'):
  python 01_coleta_dados/conferir_censo_fim.py
"""
from __future__ import annotations

import pandas as pd

import coleta_sih as c

MESES = 6   # meses do fim da base comparados


def main():
    ini = pd.Timestamp(c.ANO_INI, c.MES_INI, 1)
    base = c._ler("sih", fim=(c.COMPL_ANO_FIM, c.COMPL_MES_FIM))
    recente = c._ler("sih", fim=(c.TESTE_COMPL_ANO_FIM, c.TESTE_COMPL_MES_FIM))
    for rd in (base, recente):
        rd["CNES"] = rd["CNES"].map(c.normalizar_cnes)
    inicio_comparacao = c.FIM_SERIE - pd.DateOffset(months=MESES) + pd.Timedelta(days=1)
    print(f"Censo de {inicio_comparacao.date()} a {c.FIM_SERIE.date()}: competências até "
          f"{c.COMPL_ANO_FIM}-{c.COMPL_MES_FIM:02d} (base de treino) contra até "
          f"{c.TESTE_COMPL_ANO_FIM}-{c.TESTE_COMPL_MES_FIM:02d}.")
    for nome in ("HUOC", "PROCAPE"):
        cnes = c.normalizar_cnes(c.HOSPITAIS[nome])
        a = c.censo_diario(base[base.CNES == cnes], ini, fim_serie=c.FIM_SERIE)
        b = c.censo_diario(recente[recente.CNES == cnes], ini, fim_serie=c.TESTE_FIM)
        d = pd.DataFrame({"base": a, "recente": b}).loc[inicio_comparacao:c.FIM_SERIE].dropna()
        d["diferenca"] = d.recente - d.base
        print(f"\n{nome}: censo médio por mês (pacientes)")
        print(d.resample("ME").mean().round(1).to_string())
        ultimo = d.iloc[-1]
        print(f"último dia ({d.index[-1].date()}): {ultimo.base:.0f} na base, {ultimo.recente:.0f} com as "
              f"competências recentes ({100 * ultimo.diferenca / ultimo.base:+.1f}%); "
              f"dias com diferença: {int((d.diferenca != 0).sum())} de {len(d)}")


if __name__ == "__main__":
    main()
