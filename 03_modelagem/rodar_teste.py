"""
Roda o teste dos modelos: cada modelo em cada alvo (hospital × indicador × janela), separadamente.

Cada combinação alvo × módulo é uma tarefa independente, executada em paralelo, e grava:
  resultados/previsoes/<alvo>__<módulo>.csv        previsões de todas as origens e horizontes
  resultados/especificacoes/<alvo>__<módulo>.json  especificação escolhida, tempo e falhas
Tarefas já gravadas são puladas (use --refazer para refazer).

Uso (a partir da raiz do repositório; o experimento padrão é historico_completo):
  python 03_modelagem/rodar_teste.py                                   # tudo
  python 03_modelagem/rodar_teste.py --experimento janela_3_anos
  python 03_modelagem/rodar_teste.py --modelos dhr --hospitais CISAM
  python 03_modelagem/avaliar.py --experimento historico_completo      # métricas e gráficos depois
"""
from __future__ import annotations

import os
import sys

# Um núcleo por processo: o paralelismo é entre tarefas, não dentro do numpy
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
# O experimento precisa estar definido antes de importar a configuração (os processos herdam)
if "--experimento" in sys.argv:
    os.environ["TCC_EXPERIMENTO"] = sys.argv[sys.argv.index("--experimento") + 1]
if "--teste-final" in sys.argv:
    os.environ["TCC_TESTE_FINAL"] = "1"
if "--teste-final-movel" in sys.argv:
    os.environ["TCC_TESTE_FINAL_MOVEL"] = "1"

import argparse  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import time  # noqa: E402
from concurrent.futures import ProcessPoolExecutor, as_completed  # noqa: E402

from configuracao import (BASE_EXPERIMENTO, CALENDARIO_AMPLIADO, D_FIXO, ESPECIFICACOES, EXPERIMENTO,  # noqa: E402
                          EXPERIMENTOS, HOSPITAIS, INICIO_TREINO, MODULOS_DO_EXPERIMENTO, PREVISOES,
                          RESULTADOS, SEM_PANDEMIA, TESTE_FIM, TESTE_FINAL, TESTE_INI)
from dados import alvo as buscar_alvo, alvos  # noqa: E402
from modelos import dhr, gbm, mstl, prophet_modelo, referencias  # noqa: E402
from validacao import executar  # noqa: E402

# Ordem = do mais demorado para o mais rápido, para equilibrar os processos
MODULOS = {"dhr": dhr, "mstl": mstl, "prophet": prophet_modelo, "lightgbm": gbm, "referencias": referencias}


def redundante(al, chave: str) -> bool:
    """Tarefas que não precisam rodar neste experimento:
    - início fixo anterior ao começo da série: o treino é o mesmo do histórico completo;
    - MSTL sem a pandemia: a decomposição não aceita uma lacuna de quase 3 anos;
    - no teste final, alvo sem nenhum valor observado no período."""
    if INICIO_TREINO is not None and al.y.first_valid_index() >= INICIO_TREINO:
        return True
    if TESTE_FINAL and al.y.loc[TESTE_INI:TESTE_FIM].isna().all():
        return True
    return SEM_PANDEMIA and chave == "mstl"


def copiar_da_base(nome_alvo: str, chave: str) -> bool:
    """Previsões que seriam iguais às do experimento-base são copiadas dele, se já existirem:
    - calendário ampliado: a MSTL e as referências, que não usam o calendário;
    - d fixo: a DHR nos alvos em que o KPSS do experimento-base já escolheu esse d (o resto da
      especificação é escolhido do mesmo jeito, então o resultado seria o mesmo)."""
    base = RESULTADOS.parent / str(BASE_EXPERIMENTO)
    if CALENDARIO_AMPLIADO:
        copiar = chave in ("mstl", "referencias")
    elif D_FIXO is not None and chave == "dhr":
        spec = base / "especificacoes" / f"{nome_alvo}__{chave}.json"
        copiar = spec.exists() and json.loads(spec.read_text())["d"] == D_FIXO
    else:
        copiar = False
    if not copiar:
        return False
    arquivos = [(base / "previsoes" / f"{nome_alvo}__{chave}.csv", PREVISOES),
                (base / "especificacoes" / f"{nome_alvo}__{chave}.json", ESPECIFICACOES)]
    if not all(origem.exists() for origem, _ in arquivos):
        return False
    for origem, destino in arquivos:
        shutil.copy(origem, destino / origem.name)
    return True


def tarefa(nome_alvo: str, chave: str) -> tuple[str, str, int, dict]:
    prev, spec = executar(buscar_alvo(nome_alvo), MODULOS[chave])
    prev.to_csv(PREVISOES / f"{nome_alvo}__{chave}.csv", index=False)
    (ESPECIFICACOES / f"{nome_alvo}__{chave}.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1))
    return nome_alvo, chave, len(prev), spec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--experimento", choices=list(EXPERIMENTOS), default=EXPERIMENTO)
    ap.add_argument("--modelos", nargs="+", choices=list(MODULOS), default=MODULOS_DO_EXPERIMENTO or list(MODULOS))
    ap.add_argument("--hospitais", nargs="+", choices=HOSPITAIS, default=HOSPITAIS)
    ap.add_argument("--processos", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--refazer", action="store_true")
    ap.add_argument("--teste-final", action="store_true",
                    help="uma origem em 31/12/2025 e previsões até 30/09/2026 (rodar só com a escolha congelada)")
    ap.add_argument("--teste-final-movel", action="store_true",
                    help="origens a cada 6 dias em 2026, previsões de 1 a 28 dias (rodar só com a escolha congelada)")
    a = ap.parse_args()

    PREVISOES.mkdir(parents=True, exist_ok=True)
    ESPECIFICACOES.mkdir(parents=True, exist_ok=True)
    tarefas = [(al.nome, m) for m in MODULOS if m in a.modelos for al in alvos()
               if al.hospital in a.hospitais and not redundante(al, m)]
    if not a.refazer:
        tarefas = [t for t in tarefas if not (PREVISOES / f"{t[0]}__{t[1]}.csv").exists()]
    tarefas = [t for t in tarefas if not copiar_da_base(*t)]
    print(f"Experimento {EXPERIMENTO}: {EXPERIMENTOS[EXPERIMENTO]['descricao']}")
    print(f"{len(tarefas)} tarefas, {a.processos} processos")
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=a.processos) as ex:
        futuros = {ex.submit(tarefa, *t): t for t in tarefas}
        for f in as_completed(futuros):
            nome, chave = futuros[f]
            try:
                _, _, n, spec = f.result()
                info = {k: v for k, v in spec.items() if k not in ("falhas", "aicc_por_K", "aicc_ets", "correcao_conformal")}
                print(f"[{time.time() - t0:6.0f}s] {nome:16s} {chave:12s} {n:5d} previsões "
                      f"{len(spec['falhas'])} falhas  {info}", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"[{time.time() - t0:6.0f}s] {nome:16s} {chave:12s} ERRO: {type(e).__name__}: {e}", flush=True)


if __name__ == "__main__":
    main()
