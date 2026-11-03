"""
Modelos testados. Cada módulo é independente e expõe a mesma interface:

  MODELOS                                   nomes dos modelos que o módulo produz
  especificar(alvo, y) -> dict              escolhe a especificação com os dados ANTERIORES
                                            ao teste (ordem do ARIMA, termos de Fourier, tipo de ETS)
  prever(alvo, y, spec, passos) -> dict     reajusta os parâmetros com o treino y e devolve,
                                            para cada modelo, um DataFrame indexado pelas datas
                                            futuras com: previsto, li80, ls80, li95, ls95
"""
