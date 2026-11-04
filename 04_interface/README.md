# Etapa 4 — Interface web (aba "Previsões" do Dashboard DCHU)

Uma aba nova do Dashboard DCHU que mostra a previsão diária da TOH e do TMP de cada hospital, com as
faixas de 80% e 95%, a data do último dado e o erro que os testes mediram a uma distância parecida
do último dado. Atende aos requisitos R1 a R6 da monografia (Seção 3.6, Tabela 9).

## Arquivos

| Arquivo | O que é | Vai para o dashboard? |
| --- | --- | --- |
| `gerar_previsoes.py` | Ajusta o modelo escolhido de cada série e gera `data/previsoes.js` | Não (roda no ambiente do TCC) |
| `assets/js/previsoes.js` | A aba: filtros, avisos, cartões, gráfico, tabela | Sim |
| `assets/css/previsoes.css` | Estilos da aba (prefixo `prev-`) | Sim |
| `data/previsoes.js` | Previsões geradas (não versionado: contém dados dos hospitais) | Sim, a cada atualização |
| `index.html` | Protótipo: a aba dentro de uma cópia simplificada do layout do dashboard | Não |
| `assets/css/dchu-base.css` | Regras do `styles.css` do dashboard usadas pelo protótipo | Não |
| `telas/` | Capturas do protótipo com as previsões de 03/11/2026 (computador e celular) e os recortes das Figuras 11 a 13 da monografia (`monografia_figura_*.png`) | Não |

## Como usar

```bash
# 1. gerar as previsões (uns 8 minutos com 6 processos; precisa da base diária e das tabelas da etapa 3)
python 04_interface/gerar_previsoes.py                         # "hoje" = data de hoje
python 04_interface/gerar_previsoes.py --referencia 2026-11-03  # ou uma data fixa

# 2. abrir o protótipo no navegador (não precisa de servidor)
xdg-open 04_interface/index.html
```

O script também grava a previsão completa de cada série em `dados/previsoes_publicadas/`, para o
monitoramento comparar as previsões publicadas com os valores que chegarem depois (Seção 3.7.3).

## Como integrar ao Dashboard DCHU

O dashboard (cópia pública de 30/08/2026) é uma página só, com uma barra lateral; cada aba é um
arquivo `assets/js/<aba>.js` com uma função `load<Aba>Page(container, dados)`, chamada por
`loadPage()` no `index.html`. A aba nova segue o mesmo formato. Para integrar:

1. Copiar `assets/js/previsoes.js`, `assets/css/previsoes.css` e `data/previsoes.js` para as mesmas
   pastas do dashboard.
2. No `index.html` do dashboard:
   - no `<head>`: `<link rel="stylesheet" href="assets/css/previsoes.css">`;
   - no menu, depois de "EVOLUÇÃO POR ANO":
     ```html
     <a href="#" class="nav-item" data-page="previsoes">
         <div class="nav-icon"><i class="fas fa-chart-area"></i></div>
         <span class="nav-text">PREVISÕES</span>
     </a>
     ```
   - junto dos outros scripts: `<script src="assets/js/previsoes.js"></script>`;
   - no `switch` de `loadPage()`: `case 'previsoes': loadPrevisoesPage(pageContent, allDashboardData); break;`
3. A cada atualização dos dados, gerar e copiar só o `data/previsoes.js`.

A aba carrega `data/previsoes.js` só quando é aberta, então o resto do dashboard não fica mais lento.
Ela não usa a planilha nem a API do dashboard, nem os módulos `CH_DASHBOARD_*`; usa só as classes
do `styles.css` e o Chart.js, que o dashboard já carrega.

## Decisões e motivos

**Mesmo padrão do dashboard.** Barra lateral, cabeçalho azul-escuro (`dashboard-header`), botões de
filtro (`filter-btn`), cartões e Chart.js são os do próprio dashboard, e as cores de cada hospital
são as do `colors.js` dele (CISAM roxo, HUOC azul, PROCAPE vermelho). Motivo: os gestores devem
reconhecer a aba como parte do mesmo painel (monografia, Seção 3.6), e a integração fica em três
passos, sem mexer no código das outras abas. O repositório do dashboard ainda não estava
disponível; o padrão foi tirado da cópia pública do Internet Archive (o endereço público hoje
redireciona para a página inicial da UPE).

**Modelo de cada série.** O escolhido na validação de 2025 e congelado antes do teste final
(`03_modelagem/configuracoes_congeladas.json`). A combinação dos três modelos foi avaliada e não
foi adotada (doc da etapa 3, Apêndice D). O script recusa uma configuração com opções que ele não
sabe aplicar, em vez de ignorá-las.

**Como o modelo é ajustado.** É o nível 1 do reprocessamento (Seção 3.7.2): a especificação usa os
dados até o fim do último ano completo (hoje, 31/12/2025) e só muda uma vez por ano; os parâmetros
são reestimados com todos os dados até o último dia observado. A previsão vai do dia seguinte ao
último dado até 28 dias depois da data de referência, com todos os horizontes no mesmo modelo,
como no teste final de uma origem, que mediu o erro desse uso. Os dados de 2026 que estavam
reservados para o teste final entram no ajuste, porque o teste já foi feito.

**O que a página mostra.** Só os 28 dias seguintes à data de referência ("hoje"). Os dias entre o
último dado e hoje aparecem no gráfico como um intervalo comprimido, com o número de dias escrito,
em vez de ocupar o eixo inteiro: no HUOC e no PROCAPE, o último dado do SIH é de meses atrás, e o
período que interessa ao gestor ficaria espremido no fim do gráfico.

**Período.** Na TOH, o período é quantos dias à frente a página mostra (3, 7, 14 ou 28). No TMP, é a
janela do indicador: o TMP previsto é o das altas dos próximos 3, 7, 14 ou 28 dias, os mesmos alvos
da modelagem. O TMP de um dia só é quase só ruído (etapa 2), por isso não há TMP diário.

**Incerteza.** A linha é a mediana da previsão, e as faixas são os intervalos de 80% e 95%, com a
explicação em palavras ("8 de cada 10 dias", "19 de cada 20"). O aviso "Previsão não é certeza"
fica no topo da aba, sempre visível.

**Erro esperado (requisito R5).** O cartão mostra o erro médio e a cobertura da faixa de 95% nas
distâncias testadas que cercam as do período: a maior distância testada até o primeiro dia do período
e a menor a partir do último (validação de 2025 até 28 dias; horizonte longo, origens em 2024, a 60,
91, 182, 273 e 365 dias). Assim, a referência não muda só porque o período mudou de 7 para 14 dias, e
o cartão diz quando o período cai entre distâncias que não foram testadas (de 29 a 59 dias, por
exemplo). Ao lado de cada distância vem o erro de uma regra simples, para o gestor ver se o modelo ganha
dela: a melhor ingênua até 28 dias e o valor de um ano antes nas distâncias maiores. A tabela traz o
erro esperado de cada dia, em linha reta entre as distâncias testadas vizinhas. Quando a faixa de 95%
conteve 99% ou mais dos valores nos testes, o cartão diz que ela não informa e que vale o erro médio;
abaixo de 85% (o limite de alerta do monitoramento), diz que ela foi estreita demais. São testes de
antes de 2026, os mesmos que a monografia usa como referência do monitoramento. Uma ressalva: o
LightGBM do horizonte longo foi treinado com os 10 horizontes avaliados, e o da aba com todos os
horizontes até a data mais distante (como no teste de uma origem); o erro mostrado é uma aproximação.

**Diferença com o painel.** Em três séries, o valor anual difere do Dashboard DCHU além da tolerância
da validação da etapa 1 (3 p.p. na TOH, 0,3 dia no TMP): a TOH do HUOC (51,2% contra 63,0% em 2025,
outro número de leitos), a TOH do CISAM (88,6% contra 96,5%, outro critério de contagem) e o TMP do
CISAM (3,8 contra 2,4 dias, SIH contra sistema interno). A aba mostra essa diferença ao lado da série,
lida da aba `Validacao_anual` da base, porque o gestor vê os dois números no mesmo painel.

**Avisos automáticos.**
- Dados com atraso: quando o último dado tem mais de 28 dias, a aba diz de quando é o dado, por que
  está atrasado e a que distância estão as previsões (R4).
- Previsões antigas: quando a página é aberta mais de 7 dias depois da data de referência.
- Último dado fora do padrão (séries da DHR): o nível no último dado fora da faixa do mesmo período
  nos três anos anteriores, o alerta de origem atípica da Tabela 12 da monografia. Na TOH, o nível
  é a média dos 7 dias até a data, para não disparar só porque o último dia foi um domingo.
- Mudança de comportamento confirmada: um texto por série, no dicionário `AVISOS` do script
  (Seção 3.7.3, passo 2). Hoje, só a TOH do CISAM (queda de janeiro a abril de 2026).

**Acessibilidade e leitura.** A tabela repete os números do gráfico (R3); o gráfico tem uma
descrição para leitores de tela; os filtros indicam o botão ativo (`aria-pressed`); as faixas de
80% e 95% diferem pela intensidade, e a legenda e a tabela não dependem da cor. No celular, os
cartões ficam um abaixo do outro, como nas outras abas.

**Dados fora do repositório.** `data/previsoes.js` tem o histórico recente da TOH do CISAM, que vem
de planilhas internas do hospital, por isso não é versionado, como os outros dados.

## Pendências

- Acesso ao repositório do dashboard, para integrar e conferir o visual com o `styles.css` real.
- Confirmar com a equipe do dashboard se a aba pode carregar o Chart.js do CDN, como as outras.
- Definir quem roda o `gerar_previsoes.py` a cada atualização (semanal no CISAM, mensal no SIH).
