"""
Gera os dados da aba "Previsões" do Dashboard DCHU (etapa 4): 04_interface/data/previsoes.js.

Para cada série (hospital × indicador), usa o modelo escolhido na validação de 2025 e congelado
antes do teste final (03_modelagem/configuracoes_congeladas.json). O procedimento é o nível 1 do
reprocessamento (monografia, Seção 3.7.2):

  1. especificação escolhida com os dados até o fim do último ano completo (31/12 anterior ao
     último dado; hoje, 31/12/2025): ordem do ARIMA e termos de Fourier da DHR; número de árvores
     e calibração conformal do LightGBM. É refeita uma vez por ano, quando o ano fecha;
  2. parâmetros reestimados com todos os dados até o último dia observado da série;
  3. previsão de cada dia, do dia seguinte ao último dado até 28 dias depois da data de
     referência (padrão: hoje). É o mesmo desenho do teste final de uma origem (todos os
     horizontes até a data mais distante), que mediu o erro desse uso.

A página mostra só os 28 dias depois da data de referência; a distância de cada previsão até o
último dado vai junto, porque o erro cresce com ela (SIH com meses de atraso). O erro esperado
de cada distância vem dos testes feitos antes de 2026: validação de 2025 até 28 dias, horizonte
longo nas distâncias maiores (Tabela 12 da monografia).

Também grava a previsão completa em dados/previsoes_publicadas/ (não versionado), porque o
monitoramento compara as previsões publicadas com os valores que chegam depois (Seção 3.7.3).

Uso (a partir da raiz do repositório):
  python 04_interface/gerar_previsoes.py                      # referência = hoje
  python 04_interface/gerar_previsoes.py --referencia 2026-11-03 --processos 6

Leva uns 8 minutos com 6 processos (o LightGBM com mais de 200 horizontes é a parte lenta).
Depende das tabelas de 03_modelagem/resultados/ (comparar_tres_modelos.py e avaliar_teste_final.py
--movel) para o erro esperado; sem elas, a página mostra a previsão sem esse quadro.
"""
from __future__ import annotations

import os
import sys

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
# Inclui os dados de 2026 que ficaram reservados para o teste final (já feito): a interface usa
# todos os dados disponíveis. O experimento-base só define o treino (todo o histórico).
os.environ["TCC_TESTE_FINAL"] = "1"
os.environ.pop("TCC_TESTE_FINAL_MOVEL", None)
os.environ["TCC_EXPERIMENTO"] = "historico_completo"

import argparse  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402
from concurrent.futures import ProcessPoolExecutor, as_completed  # noqa: E402
from datetime import date  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parent
sys.path.insert(0, str(RAIZ / "03_modelagem"))

from configuracao import EXPERIMENTOS, HOSPITAIS, JANELAS_TMP  # noqa: E402
import dados  # noqa: E402
from dados import Alvo  # noqa: E402
from modelos import dhr, gbm  # noqa: E402
from validacao import treino  # noqa: E402

CONGELADAS = RAIZ / "03_modelagem" / "configuracoes_congeladas.json"
TABELAS = RAIZ / "03_modelagem" / "resultados"
SAIDA = PASTA / "data" / "previsoes.js"
ARQUIVO = RAIZ / "dados" / "previsoes_publicadas"

DIAS_EXIBIDOS = 28          # a página mostra até 28 dias depois da data de referência
DIAS_HISTORICO = 56         # TOH: últimas 8 semanas observadas
BLOCOS_HISTORICO = 8        # TMP: pelo menos 8 janelas observadas (e pelo menos 56 dias)
MODULOS = {"dhr": dhr, "lightgbm": gbm}
NOMES_MODELO = {"dhr": "Regressão harmônica dinâmica (DHR)", "lightgbm": "LightGBM"}
FONTES = {"HUOC": "SIH/SUS e CNES (DATASUS)", "PROCAPE": "SIH/SUS e CNES (DATASUS)",
          "CISAM": "Boletim diário do CISAM"}
# Opções de experimento que este script sabe aplicar. Uma configuração congelada com outra
# opção (calendário ampliado, outro período de treino...) é recusada, em vez de ignorada.
OPCOES_SUPORTADAS = {"teste_ini", "janela_treino", "descricao", "base", "modelos", "d_fixo"}

# Avisos de mudança de comportamento já confirmada (Seção 3.7.3, passo 2): texto exibido na aba
# junto da série. Retirar quando a causa for esclarecida ou a série voltar ao padrão.
AVISOS = {
    ("CISAM", "TOH"): ("De janeiro a abril de 2026, a ocupação do CISAM ficou cerca de 20 pontos percentuais "
                       "abaixo do mesmo período de 2025. A queda aparece nos boletins e nas altas do SIH, "
                       "e a ocupação voltou a subir a partir de maio. A causa ainda não foi confirmada "
                       "com o hospital."),
}
# Por que a série difere do valor anual do Dashboard DCHU (METODOLOGIA_DADOS.md, seções 4.6, 4.7 e 6).
# A aba só mostra o texto das séries em que a diferença passa da tolerância (diferenca_painel).
EXPLICACOES_PAINEL = {
    ("HUOC", "TOH"): ("Aqui, a ocupação é o censo reconstruído das AIHs do SIH/SUS dividido pelos leitos SUS do "
                      "CNES. O painel usa outro número de leitos, que variou de 365 a 465 ao longo dos anos."),
    ("CISAM", "TOH"): ("Aqui, a ocupação vem do boletim diário do hospital, a fonte mais próxima do painel entre as "
                       "testadas; o painel usa outro critério de contagem."),
    ("CISAM", "TMP"): ("Aqui, o TMP vem das AIHs do SIH/SUS, que contam só as internações faturadas; o painel "
                       "provavelmente usa um sistema interno do hospital."),
}


# ---------------------------------------------------------------------------------------------
# Previsão de uma série
# ---------------------------------------------------------------------------------------------
def escolhidos() -> list[dict]:
    cfg = json.loads(CONGELADAS.read_text(encoding="utf-8"))
    lista = [c for c in cfg["configuracoes"] if c["nome"].endswith("(escolhido)")]
    for c in lista:
        extra = set(EXPERIMENTOS[c["experimento"]]) - OPCOES_SUPORTADAS
        if extra:
            raise ValueError(f"{c['alvo']}: opções do experimento {c['experimento']} não suportadas: {extra}")
        if c["modulo"] not in MODULOS:
            raise ValueError(f"{c['alvo']}: módulo {c['modulo']} não suportado")
    return lista


def fim_especificacao(ultimo: pd.Timestamp) -> pd.Timestamp:
    """Último 31/12 até o último dado: a especificação usa só anos completos (Seção 3.7.2)."""
    return pd.Timestamp(ultimo.year if (ultimo.month, ultimo.day) == (12, 31) else ultimo.year - 1, 12, 31)


def limitar(prev: pd.DataFrame) -> pd.DataFrame:
    """Só os dias previstos, com os limites inferiores cortados em zero: TOH e TMP não são
    negativos, mas o intervalo da DHR longe do último dado passa de zero (no TMP de 7 dias do
    HUOC, a 182 dias, em todas as origens do horizonte longo). O corte não muda a cobertura,
    porque o valor real nunca fica abaixo de zero. O limite superior da TOH não é cortado em 100%:
    a ocupação já passou de 100% (leitos extras)."""
    prev = prev.dropna(subset=["previsto"]).copy()
    colunas = ["previsto", "li80", "ls80", "li95", "ls95"]
    prev[colunas] = prev[colunas].clip(lower=0)
    return prev


def prever_serie(cfg: dict, referencia: str) -> dict:
    """Ajusta o modelo escolhido da série e devolve a previsão diária, do dia seguinte ao último
    dado até DIAS_EXIBIDOS dias depois da referência."""
    warnings.simplefilter("ignore")
    t0 = time.time()
    ref = pd.Timestamp(referencia)
    base = dados.alvo(cfg["alvo"])
    ultimo = base.y.last_valid_index()
    if ultimo > ref:
        raise ValueError(f"{cfg['alvo']}: último dado ({ultimo:%d/%m/%Y}) depois da referência")
    passos = (ref - ultimo).days + DIAS_EXIBIDOS
    # Todos os horizontes até a data mais distante, como no teste final de uma origem. No TMP de
    # k dias, a janela que termina a h dias do último dado (h >= k: a janela inteira é futura).
    horizontes = list(range(base.janela if base.indicador == "TMP" else 1, passos + 1))
    alvo = Alvo(base.hospital, base.indicador, base.janela, base.y.loc[:ultimo], horizontes)

    modulo = MODULOS[cfg["modulo"]]
    if modulo is dhr:
        dhr.D_FIXO = EXPERIMENTOS[cfg["experimento"]].get("d_fixo")
    fim_spec = fim_especificacao(ultimo)
    spec = modulo.especificar(alvo, treino(alvo, fim_spec))
    prev = limitar(modulo.prever(alvo, treino(alvo, ultimo), spec, passos)[modulo.MODELOS[0]])
    prev.insert(0, "distancia", (prev.index - ultimo).days)
    spec_curta = {k: v for k, v in spec.items() if k not in ("correcao_conformal", "variaveis")}
    return {"alvo": cfg["alvo"], "modulo": cfg["modulo"], "ultimo": ultimo, "fim_spec": fim_spec,
            "previsao": prev, "spec": spec_curta, "segundos": round(time.time() - t0, 1)}


# ---------------------------------------------------------------------------------------------
# Erro esperado e alertas
# ---------------------------------------------------------------------------------------------
def _ler(caminho: Path) -> pd.DataFrame | None:
    return pd.read_csv(caminho) if caminho.exists() else None


def erro_por_distancia(nome_alvo: str, modelo: str) -> list[dict]:
    """Erro do modelo nos testes de antes de 2026, por distância até o último dado: validação de
    2025 (origens a cada 6 dias, até 28 dias) e horizonte longo (origens em 2024, distâncias de
    60 a 365 dias). No TMP de k dias, a distância é até o fim da janela. Cada distância leva também
    o erro de uma referência ingênua, para o gestor saber se o modelo ganha de uma regra simples:
    a melhor ingênua (último valor ou mesmo dia da semana anterior) até 28 dias; o valor do mesmo
    dia do ano anterior nas distâncias maiores, em que as outras duas não fazem sentido."""
    val = _ler(TABELAS / "tres_modelos" / "tabelas" / "metricas_por_horizonte.csv")
    lon = _ler(TABELAS / "tres_modelos" / "tabelas" / "horizonte_longo_por_distancia.csv")
    linhas = []
    for df, teste, filtro, refs, nome_ref in [
            (val, "validação de 2025", lambda h: h <= 28, ["Ingênuo", "Ingênuo sazonal"], "a melhor previsão ingênua"),
            (lon, "horizonte longo", lambda h: h > 28, ["Ingênuo anual"], "repetir o valor de um ano antes")]:
        if df is None:
            continue
        d = df[df.alvo == nome_alvo]
        ref = d[d.modelo.isin(refs)].groupby("horizonte").mae.min()
        d = d[d.modelo == modelo]
        for _, r in d[d.horizonte.map(filtro)].sort_values("horizonte").iterrows():
            linhas.append({"distancia": int(r.horizonte), "teste": teste, "n": int(r.n),
                           "mae": round(float(r.mae), 3), "erro_relativo": round(float(r["erro_relativo_%"]), 1),
                           "cobertura80": round(float(r["cobertura_80_%"]), 1),
                           "cobertura95": round(float(r["cobertura_95_%"]), 1),
                           "referencia": nome_ref, "mae_referencia": _r(ref.get(r.horizonte, np.nan), 3)})
    return linhas


def diferenca_painel() -> dict:
    """Séries cujo valor anual difere do Dashboard DCHU além da tolerância da validação (etapa 1,
    METODOLOGIA_DADOS.md, seção 6): 3 p.p. na TOH e 0,3 dia no TMP, no último ano da aba
    Validacao_anual da base mensal. A aba mostra a diferença ao lado da série, porque o gestor vê os
    dois números no mesmo painel."""
    try:
        v = pd.read_excel(RAIZ / "dados" / "base_consolidada" / "base_consolidada.xlsx", sheet_name="Validacao_anual")
    except (FileNotFoundError, ValueError):
        return {}
    v = v[v.ano == v.ano.max()]
    out = {}
    for _, r in v.iterrows():
        for ind, col_p, col_b, tol in [("TOH", "TOH dashboard (%)", "TOH base (%)", 3.0),
                                       ("TMP", "TMP dashboard (dias)", "TMP base (dias)", 0.3)]:
            if pd.notna(r[col_p]) and pd.notna(r[col_b]) and abs(r[col_b] - r[col_p]) > tol:
                out[(r.hospital, ind)] = {"ano": int(r.ano), "painel": _r(r[col_p], 1), "serie": _r(r[col_b], 1),
                                          "explicacao": EXPLICACOES_PAINEL.get((r.hospital, ind), "")}
    return out


def resumo_testes(hospital: str, indicador: str, modelo: str) -> dict:
    """Erro relativo médio do modelo escolhido na série (média dos horizontes e, no TMP, das
    janelas): validação de 2025 e teste de 2026 com dados em dia (origem móvel)."""
    out = {}
    val = _ler(TABELAS / "tres_modelos" / "tabelas" / "resumo_por_serie.csv")
    if val is not None:
        r = val[(val.hospital == hospital) & (val.indicador == indicador) & (val.modelo == modelo)]
        if len(r):
            out["validacao_2025"] = {"erro_relativo": round(float(r["erro_relativo_%"].iloc[0]), 1),
                                     "cobertura95": round(float(r["cobertura_95_%"].iloc[0]), 1)}
    mov = _ler(TABELAS / "teste_final_movel" / "tabelas" / "resumo_por_serie.csv")
    if mov is not None:
        r = mov[(mov.hospital == hospital) & (mov.indicador == indicador)]
        if len(r) and r.escolhido.iloc[0] == modelo:
            out["teste_2026"] = {"erro_relativo": round(float(r["erro_2026_%"].iloc[0]), 1),
                                 "cobertura95": round(float(r["cobertura_95_2026_%"].iloc[0]), 1),
                                 "origens": int(r.origens.iloc[0])}
    return out


def origem_atipica(y: pd.Series, indicador: str) -> dict | None:
    """Alerta de origem atípica (Tabela 12 da monografia), para as séries da DHR: o nível no
    último dado fica fora da faixa do mesmo período nos três anos anteriores. Na TOH, o nível é a
    média dos 7 dias até a data (tira o efeito do dia da semana); no TMP de k dias, o próprio
    valor da janela."""
    ultimo = y.last_valid_index()

    def nivel(d):
        return y.loc[d - pd.Timedelta(days=6):d].mean() if indicador == "TOH" else y.get(d, np.nan)

    atual = nivel(ultimo)
    anteriores = {ultimo.year - j: nivel(ultimo - pd.DateOffset(years=j)) for j in (1, 2, 3)}
    validos = [v for v in anteriores.values() if np.isfinite(v)]
    if len(validos) < 3 or not np.isfinite(atual):
        return None
    lo, hi = min(validos), max(validos)
    if lo <= atual <= hi:
        return None
    return {"nivel": round(float(atual), 2), "faixa": [round(float(lo), 2), round(float(hi), 2)],
            "anos": [min(anteriores), max(anteriores)]}


# ---------------------------------------------------------------------------------------------
# Montagem do arquivo da página
# ---------------------------------------------------------------------------------------------
def _r(v, casas=2):
    return None if v is None or not np.isfinite(v) else round(float(v), casas)


def _ponto(data, linha) -> dict:
    return {"data": f"{data:%Y-%m-%d}", "distancia": int(linha.distancia), "previsto": _r(linha.previsto),
            "li80": _r(linha.li80), "ls80": _r(linha.ls80), "li95": _r(linha.li95), "ls95": _r(linha.ls95)}


def montar(resultados: dict, referencia: str) -> dict:
    ref = pd.Timestamp(referencia)
    cfgs = {c["alvo"]: c for c in escolhidos()}
    painel = diferenca_painel()
    series = {}
    for h in HOSPITAIS:
        series[h] = {}
        # TOH: a previsão de cada dia dos 28 seguintes à referência e as últimas 8 semanas observadas
        nome = f"{h}_TOH"
        r = resultados[nome]
        y = dados.alvo(nome).y.loc[:r["ultimo"]]
        prev = r["previsao"].loc[ref + pd.Timedelta(days=1):ref + pd.Timedelta(days=DIAS_EXIBIDOS)]
        hist = y.iloc[-DIAS_HISTORICO:]
        modelo = cfgs[nome]["modelo"]
        series[h]["TOH"] = {
            "modelo": NOMES_MODELO[r["modulo"]], "modulo": r["modulo"], "unidade": "%",
            "fonte": FONTES[h], "ultimo_dado": f"{r['ultimo']:%Y-%m-%d}",
            "especificacao_ate": f"{r['fim_spec']:%Y-%m-%d}",
            "historico": [[f"{d:%Y-%m-%d}", _r(v)] for d, v in hist.items()],
            "previsao": [_ponto(d, ln) for d, ln in prev.iterrows()],
            "erro_esperado": erro_por_distancia(nome, modelo),
            "testes": resumo_testes(h, "TOH", modelo),
            "origem_atipica": origem_atipica(y, "TOH") if r["modulo"] == "dhr" else None,
            "aviso": AVISOS.get((h, "TOH")),
            "painel": painel.get((h, "TOH")),
        }
        # TMP de k dias: a janela dos k dias seguintes à referência e as janelas observadas
        # anteriores, uma ao lado da outra, terminando no último dado
        tmp = {}
        for k in JANELAS_TMP:
            nome = f"{h}_TMP_{k}d"
            r = resultados[nome]
            y = dados.alvo(nome).y.loc[:r["ultimo"]]
            fim_janela = ref + pd.Timedelta(days=k)
            ln = r["previsao"].loc[fim_janela]
            n_blocos = max(BLOCOS_HISTORICO, -(-DIAS_HISTORICO // k))
            blocos = []
            for j in range(n_blocos - 1, -1, -1):
                fim = r["ultimo"] - pd.Timedelta(days=j * k)
                blocos.append({"inicio": f"{fim - pd.Timedelta(days=k - 1):%Y-%m-%d}", "fim": f"{fim:%Y-%m-%d}",
                               "valor": _r(y.get(fim, np.nan))})
            modelo = cfgs[nome]["modelo"]
            tmp[str(k)] = {
                "modelo": NOMES_MODELO[r["modulo"]], "modulo": r["modulo"], "unidade": "dias",
                "fonte": "SIH/SUS (DATASUS)", "ultimo_dado": f"{r['ultimo']:%Y-%m-%d}",
                "especificacao_ate": f"{r['fim_spec']:%Y-%m-%d}",
                "historico": blocos,
                "previsao": {**_ponto(fim_janela, ln), "inicio": f"{ref + pd.Timedelta(days=1):%Y-%m-%d}"},
                "erro_esperado": erro_por_distancia(nome, modelo),
                "origem_atipica": origem_atipica(y, "TMP") if r["modulo"] == "dhr" else None,
            }
        modelo_tmp = cfgs[f"{h}_TMP_7d"]["modelo"]
        series[h]["TMP"] = {"janelas": tmp, "testes": resumo_testes(h, "TMP", modelo_tmp),
                            "aviso": AVISOS.get((h, "TMP")), "painel": painel.get((h, "TMP"))}
    return {"gerado_em": f"{date.today():%Y-%m-%d}", "referencia": referencia,
            "dias_exibidos": DIAS_EXIBIDOS, "configuracao": CONGELADAS.name, "series": series}


def arquivar(resultados: dict, referencia: str) -> Path:
    """Guarda a previsão completa de cada série (todas as distâncias), para o monitoramento."""
    ARQUIVO.mkdir(parents=True, exist_ok=True)
    partes = []
    for nome, r in resultados.items():
        p = r["previsao"].reset_index(names="data")
        partes.append(p.assign(alvo=nome, modelo=NOMES_MODELO[r["modulo"]], ultimo_dado=r["ultimo"],
                               referencia=referencia, especificacao_ate=r["fim_spec"]))
    caminho = ARQUIVO / f"previsoes_{referencia}.csv"
    pd.concat(partes)[["referencia", "alvo", "modelo", "ultimo_dado", "especificacao_ate", "data", "distancia",
                       "previsto", "li80", "ls80", "li95", "ls95"]].to_csv(caminho, index=False)
    return caminho


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--referencia", default=f"{date.today():%Y-%m-%d}",
                    help="data de referência ('hoje' das previsões), AAAA-MM-DD")
    ap.add_argument("--processos", type=int, default=6)
    a = ap.parse_args()
    cfgs = escolhidos()
    print(f"{len(cfgs)} séries, referência {a.referencia}, {a.processos} processos")
    resultados = {}
    # LightGBM primeiro (mais lento), para equilibrar os processos
    cfgs.sort(key=lambda c: c["modulo"] != "lightgbm")
    with ProcessPoolExecutor(max_workers=a.processos) as ex:
        futuros = {ex.submit(prever_serie, c, a.referencia): c["alvo"] for c in cfgs}
        for f in as_completed(futuros):
            r = f.result()
            resultados[r["alvo"]] = r
            print(f"  {r['alvo']:<16} {r['modulo']:<9} último dado {r['ultimo']:%d/%m/%Y}  "
                  f"especificação até {r['fim_spec']:%d/%m/%Y}  {r['spec']}  {r['segundos']:.0f} s", flush=True)
    conteudo = montar(resultados, a.referencia)
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text("// Gerado por 04_interface/gerar_previsoes.py. Não editar à mão.\n"
                     "window.PREVISOES_DCHU = " + json.dumps(conteudo, ensure_ascii=False) + ";\n",
                     encoding="utf-8")
    print(f"página: {SAIDA.relative_to(RAIZ)} ({SAIDA.stat().st_size / 1024:.0f} kB)")
    print(f"arquivo: {arquivar(resultados, a.referencia).relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
