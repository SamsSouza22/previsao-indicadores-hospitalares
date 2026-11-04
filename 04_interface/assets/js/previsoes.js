// assets/js/previsoes.js

/**
 * Aba "Previsões" do Dashboard DCHU.
 *
 * Mostra a previsão diária da Taxa de Ocupação Hospitalar (TOH) e do Tempo Médio de Permanência
 * (TMP) de cada hospital, com as faixas de 80% e 95%, a data do último dado e o erro que os
 * testes mediram a uma distância parecida do último dado.
 *
 * Segue o padrão das outras abas: loadPage('previsoes') chama loadPrevisoesPage(container).
 * Os dados vêm de data/previsoes.js (window.PREVISOES_DCHU), gerado por
 * 04_interface/gerar_previsoes.py e carregado só quando a aba é aberta. A página não calcula
 * nenhuma previsão: atualizar as previsões é gerar esse arquivo de novo.
 *
 * Não depende dos módulos do dashboard (CH_DASHBOARD_UTILS etc.), só das classes de CSS
 * (dashboard-header, filter-btn, compact-grid, compact-chart-container, analysis-container) e do
 * Chart.js. O plugin de rótulos (ChartDataLabels), registrado para todos os gráficos do
 * dashboard, fica desligado neste gráfico.
 */
(function () {
    'use strict';

    const ARQUIVO_DADOS = 'data/previsoes.js';
    const HOSPITAIS = ['CISAM', 'HUOC', 'PROCAPE'];          // mesma ordem dos filtros do dashboard
    const PERIODOS = [3, 7, 14, 28];
    // Mesmas cores dos hospitais do dashboard (colors.js, HOSPITAL_COLORS), em HSL
    const COR_HOSPITAL = { CISAM: [300, 50, 40], HUOC: [215, 100, 34], PROCAPE: [0, 70, 60] };
    const COR_OBSERVADO = '#2c3e50';
    const OPACIDADE_95 = 0.14, OPACIDADE_80 = 0.26;
    const DIA_MS = 24 * 60 * 60 * 1000;
    const INDICADORES = {
        TOH: { nome: 'Taxa de Ocupação Hospitalar (TOH)', curto: 'Ocupação (TOH)' },
        TMP: { nome: 'Tempo Médio de Permanência (TMP)', curto: 'Permanência (TMP)' },
    };

    const TELA_ESTREITA = window.matchMedia('(max-width: 768px)');   // mesmo limite do styles.css

    const estado = { hospital: 'CISAM', indicador: 'TOH', periodo: 7 };
    let dados = null;

    // ------------------------------------------------------------------------------------------
    // Formatação
    // ------------------------------------------------------------------------------------------
    function cor(hospital, alfa = 1) {
        const [h, s, l] = COR_HOSPITAL[hospital];
        return `hsla(${h}, ${s}%, ${l}%, ${alfa})`;
    }

    function lerData(texto) {                     // "AAAA-MM-DD" como data local (sem fuso)
        const [a, m, d] = texto.split('-').map(Number);
        return new Date(a, m - 1, d);
    }

    function somarDias(data, n) {
        return new Date(data.getFullYear(), data.getMonth(), data.getDate() + n);
    }

    function diasEntre(a, b) {
        return Math.round((lerData(b) - lerData(a)) / DIA_MS);
    }

    function fmtData(data, comAno = true) {
        const d = typeof data === 'string' ? lerData(data) : data;
        return d.toLocaleDateString('pt-BR', comAno
            ? { day: '2-digit', month: '2-digit', year: 'numeric' }
            : { day: '2-digit', month: '2-digit' });
    }

    function fmtDiaSemana(data) {
        const d = typeof data === 'string' ? lerData(data) : data;
        return d.toLocaleDateString('pt-BR', { weekday: 'short' }).replace('.', '');
    }

    function fmtNum(v, casas = 1) {
        if (v === null || v === undefined || !isFinite(v)) return '–';
        return v.toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas });
    }

    function fmtValor(v, indicador) {
        return indicador === 'TOH' ? `${fmtNum(v)}%` : `${fmtNum(v)} ${v === 1 ? 'dia' : 'dias'}`;
    }

    function fmtFaixa(a, b, indicador) {
        return indicador === 'TOH' ? `${fmtNum(a)}% a ${fmtNum(b)}%` : `${fmtNum(a)} a ${fmtNum(b)} dias`;
    }

    function fmtDias(n) {
        return `${n} ${n === 1 ? 'dia' : 'dias'}`;
    }

    function escapar(texto) {
        const div = document.createElement('div');
        div.textContent = texto;
        return div.innerHTML;
    }

    // ------------------------------------------------------------------------------------------
    // Dados
    // ------------------------------------------------------------------------------------------
    function carregarDados() {
        if (window.PREVISOES_DCHU) return Promise.resolve(window.PREVISOES_DCHU);
        return new Promise((resolve, reject) => {
            const script = document.createElement('script');
            script.src = ARQUIVO_DADOS;
            script.onload = () => window.PREVISOES_DCHU
                ? resolve(window.PREVISOES_DCHU)
                : reject(new Error('o arquivo de previsões não definiu window.PREVISOES_DCHU'));
            script.onerror = () => reject(new Error(`arquivo ${ARQUIVO_DADOS} não encontrado`));
            document.head.appendChild(script);
        });
    }

    /** A série selecionada, no mesmo formato para TOH e TMP. */
    function serieAtual() {
        const h = dados.series[estado.hospital];
        if (estado.indicador === 'TOH') {
            const s = h.TOH;
            return { ...s, previsoes: s.previsao.slice(0, estado.periodo) };
        }
        const j = h.TMP.janelas[String(estado.periodo)];
        return { ...j, testes: h.TMP.testes, aviso: h.TMP.aviso, painel: h.TMP.painel, previsoes: [j.previsao] };
    }

    /**
     * As distâncias testadas que cercam as do período: a maior até a primeira distância do período e
     * a menor a partir da última (fora da faixa testada, a mais próxima). Assim o cartão não muda de
     * referência só porque o período mudou de 7 para 14 dias.
     */
    function errosDoPeriodo(lista, dmin, dmax) {
        if (!lista || !lista.length) return [];
        const ord = [...lista].sort((a, b) => a.distancia - b.distancia);
        const antes = ord.filter(e => e.distancia <= dmin).pop() || ord[0];
        const depois = ord.find(e => e.distancia >= dmax) || ord[ord.length - 1];
        return antes === depois ? [antes] : [antes, depois];
    }

    /** Erro médio aproximado numa distância: em linha reta entre as duas distâncias testadas vizinhas. */
    function erroInterpolado(lista, d) {
        if (!lista || !lista.length) return null;
        const ord = [...lista].sort((a, b) => a.distancia - b.distancia);
        const depois = ord.find(e => e.distancia >= d);
        if (!depois) return ord[ord.length - 1].mae;
        const antes = ord.filter(e => e.distancia <= d).pop();
        if (!antes || antes.distancia === depois.distancia) return depois.mae;
        return antes.mae + (d - antes.distancia) / (depois.distancia - antes.distancia) * (depois.mae - antes.mae);
    }

    // ------------------------------------------------------------------------------------------
    // Estrutura da página
    // ------------------------------------------------------------------------------------------
    function botoes(grupo, opcoes) {
        return opcoes.map(([valor, rotulo]) =>
            `<button class="filter-btn prev-btn" data-grupo="${grupo}" data-valor="${valor}"
                     aria-pressed="false">${rotulo}</button>`).join('');
    }

    function estrutura() {
        return `
        <div class="dashboard-header">
            <h1 class="dashboard-title">Previsões de Ocupação e Permanência</h1>
            <p class="dashboard-subtitle">Previsão diária da Taxa de Ocupação Hospitalar (TOH) e do Tempo Médio de Permanência (TMP), com faixas de incerteza</p>
        </div>

        <div class="prev-aviso prev-aviso-principal" role="note">
            <i class="fas fa-exclamation-triangle" aria-hidden="true"></i>
            <div>
                <strong>Previsão não é certeza.</strong>
                Os valores desta aba são estimativas estatísticas feitas a partir do histórico de cada hospital.
                Eles mostram o valor mais provável e uma faixa onde o valor real deve ficar, mas não antecipam
                mudanças que o histórico não mostra, como abertura ou fechamento de leitos, reformas, surtos ou
                mudanças no fluxo de pacientes. Use como apoio ao planejamento, junto com o conhecimento das
                equipes, e não como meta nem como valor garantido.
            </div>
        </div>

        <div class="loading">Carregando previsões...</div>
        <div id="previsoes-error-message" class="error-message" style="display: none;"></div>

        <div id="previsoes-dashboard-content" style="display: none;">
            <div class="filter-container prev-filtros">
                <div class="year-filter" role="group" aria-label="Hospital">
                    <h3 class="home-title">Hospital:</h3>
                    ${botoes('hospital', HOSPITAIS.map(h => [h, h]))}
                </div>
                <div class="year-filter" role="group" aria-label="Indicador">
                    <h3 class="home-title">Indicador:</h3>
                    ${botoes('indicador', [['TOH', INDICADORES.TOH.curto], ['TMP', INDICADORES.TMP.curto]])}
                </div>
                <div class="year-filter" role="group" aria-label="Período da previsão">
                    <h3 class="home-title">Período:</h3>
                    ${botoes('periodo', PERIODOS.map(p => [p, `${p} dias`]))}
                </div>
            </div>
            <p class="prev-ajuda" id="prev-ajuda"></p>

            <div id="prev-avisos"></div>

            <div class="compact-grid prev-cartoes" id="prev-cartoes"></div>

            <div class="compact-grid">
                <div class="compact-chart-container prev-largura-total">
                    <h3 class="compact-chart-title" id="prev-titulo-grafico"></h3>
                    <div class="prev-legenda" id="prev-legenda"></div>
                    <div class="prev-grafico">
                        <canvas id="previsoesChart" role="img"></canvas>
                    </div>
                    <p class="prev-nota" id="prev-nota-grafico"></p>
                </div>
            </div>

            <div class="compact-grid prev-detalhes">
                <div class="analysis-container prev-col-tabela">
                    <h3 class="analysis-title" id="prev-titulo-tabela"></h3>
                    <div class="prev-tabela-rolagem" id="prev-tabela"></div>
                </div>
                <div class="analysis-container">
                    <h3 class="analysis-title">Sobre esta previsão</h3>
                    <div id="prev-sobre"></div>
                </div>
            </div>

            <div class="analysis-container prev-como-ler">
                <h3 class="analysis-title">Como ler a previsão</h3>
                <ul class="prev-lista">
                    <li><strong>A linha colorida</strong> é o valor mais provável (a mediana da previsão).</li>
                    <li><strong>A faixa mais escura (80%)</strong> é onde o valor real deve ficar em cerca de 8 de cada 10 dias.</li>
                    <li><strong>A faixa mais clara (95%)</strong> é onde o valor real deve ficar em cerca de 19 de cada 20 dias.
                        Um valor fora dela é raro e merece atenção.</li>
                    <li><strong>Quanto mais longe do último dado, maior a incerteza.</strong> As internações do SIH/SUS são
                        publicadas com meses de atraso; por isso, a previsão do HUOC e do PROCAPE parte de dados de meses atrás
                        e erra mais que a do CISAM, que usa o boletim diário.</li>
                    <li><strong>O erro esperado</strong> é o erro médio que o modelo teve nos testes, a distâncias parecidas do
                        último dado. Ao lado, o erro de uma regra simples: <em>ingênuo</em> (repetir o último valor ou o do
                        mesmo dia da semana anterior) e <em>ano anterior</em> (repetir o valor de um ano antes). Quando o
                        modelo não erra menos que a regra simples, a previsão acrescenta pouco.</li>
                    <li><strong>TOH</strong> = pacientes-dia ÷ leitos-dia disponíveis × 100. <strong>TMP</strong> de um
                        período = soma dos dias de internação das altas do período ÷ número de altas (Portaria SAS/MS nº 312/2002).</li>
                </ul>
            </div>
        </div>`;
    }

    // ------------------------------------------------------------------------------------------
    // Filtros, avisos e cartões
    // ------------------------------------------------------------------------------------------
    function marcarFiltros(container) {
        container.querySelectorAll('.prev-btn').forEach(btn => {
            const ativo = String(estado[btn.dataset.grupo]) === btn.dataset.valor;
            btn.classList.toggle('active', ativo);
            btn.setAttribute('aria-pressed', ativo ? 'true' : 'false');
        });
        container.querySelector('#prev-ajuda').textContent = estado.indicador === 'TOH'
            ? `TOH: a previsão de cada um dos próximos ${estado.periodo} dias, a partir de ${fmtData(dados.referencia)}.`
            : `TMP: o tempo médio de permanência das altas dos próximos ${estado.periodo} dias, a partir de ${fmtData(dados.referencia)}.`;
    }

    function caixa(classe, icone, html) {
        return `<div class="prev-aviso ${classe}" role="note"><i class="fas ${icone}" aria-hidden="true"></i><div>${html}</div></div>`;
    }

    function avisos(s) {
        const nome = estado.hospital;
        const ref = dados.referencia;
        const defasagem = diasEntre(s.ultimo_dado, ref);
        const dist = s.previsoes.map(p => p.distancia);
        const faixaDist = dist.length > 1 ? `${Math.min(...dist)} a ${Math.max(...dist)} dias` : fmtDias(dist[0]);
        const lista = [];

        if (defasagem > 28) {
            const motivo = s.fonte.startsWith('SIH')
                ? 'porque as internações do SIH/SUS são publicadas com meses de atraso'
                : 'porque os boletins dos dias seguintes ainda não foram incorporados à base';
            lista.push(caixa('prev-info', 'fa-clock',
                `<strong>Dados com atraso.</strong> O último dado de ${estado.indicador} do ${nome} é de
                 ${fmtData(s.ultimo_dado)} (${fmtDias(defasagem)} antes da data das previsões), ${motivo}.
                 As previsões desta tela estão a ${faixaDist} do último dado e erram mais que uma previsão com dados em dia.`));
        } else {
            lista.push(caixa('prev-info', 'fa-calendar-check',
                `Último dado de ${estado.indicador} do ${nome}: <strong>${fmtData(s.ultimo_dado)}</strong>
                 (${s.fonte}). As previsões desta tela estão a ${faixaDist} do último dado.`));
        }

        const hoje = new Date();
        const desde = Math.floor((new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate()) - lerData(ref)) / DIA_MS);
        if (desde > 7) {
            lista.push(caixa('prev-alerta', 'fa-history',
                `<strong>Previsões antigas.</strong> Estas previsões foram feitas em ${fmtData(ref)}, há ${fmtDias(desde)}.
                 ${desde > dados.dias_exibidos ? 'Todos os dias previstos já passaram. ' : ''}
                 Gere o arquivo de previsões de novo para ver os próximos dias.`));
        }

        if (s.painel) {
            const p = s.painel;
            lista.push(caixa('prev-info', 'fa-balance-scale',
                `<strong>Esta série não tem o mesmo nível do painel.</strong> Em ${p.ano}, ${estado.indicador === 'TOH' ? 'a' : 'o'} ${estado.indicador} do ${nome}
                 foi de ${fmtValor(p.serie, estado.indicador)} nesta série e de ${fmtValor(p.painel, estado.indicador)}
                 no Dashboard DCHU. ${escapar(p.explicacao)} Compare as previsões com o histórico desta aba, e não com o
                 valor anual das outras abas.`));
        }

        if (s.aviso) {
            lista.push(caixa('prev-alerta', 'fa-exclamation-circle',
                `<strong>Mudança recente no comportamento da série.</strong> ${escapar(s.aviso)}`));
        }

        if (s.origem_atipica) {
            const o = s.origem_atipica;
            const acima = o.nivel > o.faixa[1];
            const oque = estado.indicador === 'TOH'
                ? `A ocupação média dos 7 dias até ${fmtData(s.ultimo_dado)}`
                : `O TMP da janela de ${estado.periodo} dias até ${fmtData(s.ultimo_dado)}`;
            lista.push(caixa('prev-alerta', 'fa-exclamation-circle',
                `<strong>Último dado fora do padrão.</strong> ${oque} (${fmtValor(o.nivel, estado.indicador)}) ficou
                 ${acima ? 'acima' : 'abaixo'} da faixa do mesmo período de ${o.anos[0]} a ${o.anos[1]}
                 (${fmtFaixa(o.faixa[0], o.faixa[1], estado.indicador)}). O modelo desta série (DHR) parte desse
                 último valor: se o desvio for passageiro, as previsões de longo prazo podem ficar
                 ${acima ? 'altas' : 'baixas'} demais; se for uma mudança duradoura, a previsão acompanha o novo nível.`));
        }
        return lista.join('');
    }

    function cartao(rotulo, valor, detalhe) {
        return `<div class="prev-cartao">
                    <div class="prev-cartao-rotulo">${rotulo}</div>
                    <div class="prev-cartao-valor">${valor}</div>
                    <div class="prev-cartao-detalhe">${detalhe}</div>
                </div>`;
    }

    function faixas(p, ind) {
        return `Faixa de 80%: ${fmtFaixa(p.li80, p.ls80, ind)}<br>Faixa de 95%: ${fmtFaixa(p.li95, p.ls95, ind)}`;
    }

    function textoErro(es, dmin, dmax, ind) {
        if (!es.length) return { valor: '–', detalhe: 'Sem resultado de teste para esta série.' };
        const un = ind === 'TOH' ? 'p.p.' : 'dias';
        const maes = es.map(e => e.mae);
        const valor = es.length === 1 ? `${fmtNum(maes[0])} ${un}`
            : `${fmtNum(Math.min(...maes))} a ${fmtNum(Math.max(...maes))} ${un}`;
        // referência curta: a melhor ingênua até 28 dias; o valor de um ano antes nas distâncias maiores
        const ref = e => (e.mae_referencia == null ? ''
            : ` · ${e.teste === 'validação de 2025' ? 'ingênuo' : 'ano anterior'}: ${fmtNum(e.mae_referencia)}`);
        const linhas = es.map(e => `<li><strong>${fmtDias(e.distancia)}</strong>: ${fmtNum(e.mae)} ${un}${ref(e)}
            · faixa de 95%: ${fmtNum(e.cobertura95, 0)}%</li>`);
        const periodo = dmin === dmax ? fmtDias(dmin) : `${dmin} a ${dmax} dias`;
        const entre = es.length === 2 && es[0].distancia < dmin && es[1].distancia > dmax ? ', entre as testadas' : '';
        // A faixa de 95% deveria conter ~95% dos valores; acima de 99% ela não informa, abaixo de 85% (o
        // limite de alerta do monitoramento) ela engana
        const larga = es.filter(e => e.cobertura95 >= 99).map(e => fmtDias(e.distancia));
        const estreita = es.filter(e => e.cobertura95 < 85).map(e => fmtDias(e.distancia));
        const avisos = [];
        if (larga.length) avisos.push(`a ${larga.join(' e ')}, a faixa de 95% foi mais larga que o necessário (use o erro médio como medida da incerteza)`);
        if (estreita.length) avisos.push(`a ${estreita.join(' e ')}, foi estreita demais`);
        return {
            valor,
            detalhe: `Nos testes de antes de 2026, por distância até o último dado:
                <ul class="prev-cartao-lista">${linhas.join('')}</ul>
                Este período: ${periodo}${entre}.${avisos.length ? ` Nos testes, ${avisos.join('; ')}.` : ''}`,
        };
    }

    function cartoes(s) {
        const ind = estado.indicador;
        const ps = s.previsoes;
        const dist = ps.map(p => p.distancia);
        const dmin = Math.min(...dist), dmax = Math.max(...dist);
        const erro = textoErro(errosDoPeriodo(s.erro_esperado, dmin, dmax), dmin, dmax, ind);
        const lista = [];
        if (ind === 'TOH') {
            const ult7 = s.historico.slice(-7).map(d => d[1]).filter(v => v !== null);
            const media7 = ult7.reduce((a, b) => a + b, 0) / ult7.length;
            lista.push(cartao('Último dado observado', fmtValor(media7, ind),
                `Média dos 7 dias até ${fmtData(s.ultimo_dado)}`));
            const p0 = ps[0];
            lista.push(cartao(`Previsão para ${fmtDiaSemana(p0.data)}, ${fmtData(p0.data, false)}`,
                fmtValor(p0.previsto, ind), faixas(p0, ind)));
            const pico = ps.reduce((a, b) => (b.previsto > a.previsto ? b : a));
            lista.push(cartao(`Maior ocupação prevista em ${estado.periodo} dias`, fmtValor(pico.previsto, ind),
                `Em ${fmtDiaSemana(pico.data)}, ${fmtData(pico.data, false)}<br>${faixas(pico, ind)}`));
        } else {
            const ultimo = s.historico[s.historico.length - 1];
            lista.push(cartao('Último dado observado', fmtValor(ultimo.valor, ind),
                `TMP das altas de ${fmtData(ultimo.inicio, false)} a ${fmtData(ultimo.fim)}`));
            const p = ps[0];
            lista.push(cartao(`TMP previsto de ${fmtData(p.inicio, false)} a ${fmtData(p.data, false)}`,
                fmtValor(p.previsto, ind), faixas(p, ind)));
        }
        lista.push(cartao('Erro esperado', erro.valor, erro.detalhe));
        return lista.join('');
    }

    // ------------------------------------------------------------------------------------------
    // Gráfico
    // ------------------------------------------------------------------------------------------
    /**
     * Eixo de categorias, um ponto por dia: o histórico observado, um intervalo para os dias sem
     * dado entre o último dado e a data das previsões (comprimido, com o número de dias escrito)
     * e os dias previstos. No TMP, cada dia mostra o valor da sua janela de k dias.
     */
    function montarPontos(s) {
        const ind = estado.indicador;
        // No celular, metade do histórico, para os dias previstos não ficarem espremidos
        const estreito = TELA_ESTREITA.matches;
        const obs = [];
        if (ind === 'TOH') {
            s.historico.slice(estreito ? -28 : 0)
                .forEach(([d, v]) => obs.push({ data: d, valor: v, titulo: `${fmtDiaSemana(d)}, ${fmtData(d)}` }));
        } else {
            s.historico.slice(estreito ? -Math.ceil(s.historico.length / 2) : 0).forEach(b => {
                const titulo = `Altas de ${fmtData(b.inicio, false)} a ${fmtData(b.fim)}`;
                for (let d = lerData(b.inicio); d <= lerData(b.fim); d = somarDias(d, 1)) {
                    obs.push({ data: d, valor: b.valor, titulo });
                }
            });
        }
        const prev = [];
        if (ind === 'TOH') {
            s.previsoes.forEach(p => prev.push({ data: p.data, p, titulo: `${fmtDiaSemana(p.data)}, ${fmtData(p.data)}` }));
        } else {
            const p = s.previsoes[0];
            const titulo = `Altas de ${fmtData(p.inicio, false)} a ${fmtData(p.data)}`;
            for (let d = lerData(p.inicio); d <= lerData(p.data); d = somarDias(d, 1)) prev.push({ data: d, p, titulo });
        }
        const semDados = diasEntre(s.ultimo_dado, dados.referencia);
        const nIntervalo = semDados > 0 ? Math.max(4, Math.round((obs.length + prev.length) * 0.08)) : 0;
        const pontos = [
            ...obs.map(o => ({ tipo: 'obs', ...o })),
            ...Array.from({ length: nIntervalo }, () => ({ tipo: 'intervalo' })),
            ...prev.map(o => ({ tipo: 'prev', ...o })),
        ];
        return { pontos, semDados, iniIntervalo: obs.length, fimIntervalo: obs.length + nIntervalo - 1 };
    }

    const pluginMarcas = {
        id: 'prevMarcas',
        beforeDatasetsDraw(chart, args, op) {
            const { ctx, chartArea: { top, bottom, right }, scales: { x } } = chart;
            const meio = (x.getPixelForValue(1) - x.getPixelForValue(0)) / 2;
            ctx.save();
            // fundo do período previsto
            const xPrev = x.getPixelForValue(op.iniPrevisao) - meio;
            ctx.fillStyle = op.corFundo;
            ctx.fillRect(xPrev, top, right - xPrev, bottom - top);
            ctx.setLineDash([4, 4]);
            ctx.strokeStyle = 'rgba(100, 116, 139, 0.7)';
            ctx.lineWidth = 1;
            if (op.nIntervalo > 0) {
                const x0 = x.getPixelForValue(op.iniIntervalo) - meio;
                const x1 = x.getPixelForValue(op.fimIntervalo) + meio;
                ctx.fillStyle = 'rgba(100, 116, 139, 0.10)';
                ctx.fillRect(x0, top, x1 - x0, bottom - top);
                [x0, x1].forEach(px => { ctx.beginPath(); ctx.moveTo(px, top); ctx.lineTo(px, bottom); ctx.stroke(); });
                ctx.translate((x0 + x1) / 2, (top + bottom) / 2);
                ctx.rotate(-Math.PI / 2);
                ctx.fillStyle = '#475569';
                ctx.textAlign = 'center';
                ctx.textBaseline = 'middle';
                ctx.font = '600 12px Poppins, sans-serif';
                ctx.fillText(`${fmtDias(op.semDados)} sem dados`, 0, -7);
                ctx.font = '11px Poppins, sans-serif';
                ctx.fillText(op.textoIntervalo, 0, 8);
            } else {
                ctx.beginPath(); ctx.moveTo(xPrev, top); ctx.lineTo(xPrev, bottom); ctx.stroke();
            }
            ctx.restore();
        },
    };

    function desenharGrafico(s) {
        const ind = estado.indicador;
        const { pontos, semDados, iniIntervalo, fimIntervalo } = montarPontos(s);
        const labels = pontos.map(p => (p.tipo === 'intervalo' ? '' : fmtData(p.data, false)));
        const serie = (f) => pontos.map(p => (p.tipo === 'prev' ? f(p.p) : null));
        const observado = pontos.map(p => (p.tipo === 'obs' ? p.valor : null));
        const valores = [...observado, ...serie(p => p.li95), ...serie(p => p.ls95)].filter(v => v !== null);
        const minimo = Math.min(...valores), maximo = Math.max(...valores);
        const folga = Math.max((maximo - minimo) * 0.08, ind === 'TOH' ? 2 : 0.3);
        const iniPrevisao = pontos.findIndex(p => p.tipo === 'prev');
        const c = estado.hospital;
        const degrau = ind === 'TMP' ? 'middle' : false;
        const faixa = (valores, alfa, preencher) => ({
            data: valores, borderWidth: 0, pointRadius: 0, pointHoverRadius: 0, stepped: degrau,
            backgroundColor: cor(c, alfa), fill: preencher, spanGaps: false,
        });
        const datasets = [
            {   // 0
                label: 'Observado', data: observado, borderColor: COR_OBSERVADO, backgroundColor: COR_OBSERVADO,
                borderWidth: 2, pointRadius: ind === 'TOH' ? 2 : 0, pointHoverRadius: 4, stepped: degrau,
                tension: 0, spanGaps: false, fill: false,
            },
            faixa(serie(p => p.li95), 0, false),                // 1
            faixa(serie(p => p.ls95), OPACIDADE_95, '-1'),      // 2
            faixa(serie(p => p.li80), 0, false),                // 3
            faixa(serie(p => p.ls80), OPACIDADE_80, '-1'),      // 4
            {   // 5
                label: 'Previsão', data: serie(p => p.previsto), borderColor: cor(c), backgroundColor: cor(c),
                borderWidth: 2.5, pointRadius: ind === 'TOH' ? 2.5 : 0, pointHoverRadius: 5, stepped: degrau,
                tension: 0, spanGaps: false, fill: false,
            },
        ];
        const textoIntervalo = `${fmtData(somarDias(lerData(s.ultimo_dado), 1), false)} a ${fmtData(dados.referencia, false)}`;

        const canvas = document.getElementById('previsoesChart');
        if (window.previsoesChartInstance) window.previsoesChartInstance.destroy();
        window.previsoesChartInstance = new Chart(canvas.getContext('2d'), {
            type: 'line',
            data: { labels, datasets },
            plugins: [pluginMarcas],
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: { duration: 300 },
                interaction: { mode: 'index', intersect: false },
                layout: { padding: { top: 8, right: 8 } },
                scales: {
                    x: {
                        grid: { display: false },
                        ticks: { autoSkip: true, maxRotation: 0, autoSkipPadding: 14, font: { size: 11 } },
                    },
                    y: {
                        min: Math.max(0, Math.floor(minimo - folga)), max: Math.ceil(maximo + folga),
                        grid: { color: 'rgba(0, 0, 0, 0.05)' },
                        title: { display: true, text: ind === 'TOH' ? 'Ocupação (%)' : 'Permanência média (dias)' },
                        ticks: { callback: v => (ind === 'TOH' ? `${fmtNum(v, 0)}%` : fmtNum(v, 1)) },
                    },
                },
                plugins: {
                    legend: { display: false },
                    datalabels: { display: false },
                    prevMarcas: {
                        iniPrevisao, iniIntervalo, fimIntervalo, semDados, textoIntervalo,
                        nIntervalo: fimIntervalo - iniIntervalo + 1, corFundo: cor(c, 0.04),
                    },
                    tooltip: {
                        filter: item => (item.datasetIndex === 0 || item.datasetIndex === 5) && item.raw !== null,
                        callbacks: {
                            title: items => (items.length ? pontos[items[0].dataIndex].titulo : ''),
                            label: item => (item.datasetIndex === 0
                                ? ` Observado: ${fmtValor(item.raw, ind)}`
                                : ` Previsão: ${fmtValor(item.raw, ind)}`),
                            afterLabel: item => {
                                if (item.datasetIndex !== 5) return '';
                                const p = pontos[item.dataIndex].p;
                                return [` Faixa de 80%: ${fmtFaixa(p.li80, p.ls80, ind)}`,
                                        ` Faixa de 95%: ${fmtFaixa(p.li95, p.ls95, ind)}`,
                                        ` A ${fmtDias(p.distancia)} do último dado`];
                            },
                        },
                    },
                },
            },
        });

        const nome = INDICADORES[ind].nome;
        document.getElementById('prev-titulo-grafico').textContent = ind === 'TOH'
            ? `${nome} diária — ${estado.hospital}`
            : `${nome} em janelas de ${estado.periodo} dias — ${estado.hospital}`;
        const ps = s.previsoes;
        canvas.setAttribute('aria-label', `Gráfico da ${nome} do ${estado.hospital}: histórico observado até ` +
            `${fmtData(s.ultimo_dado)} e previsão de ${fmtData(ind === 'TOH' ? ps[0].data : ps[0].inicio)} a ` +
            `${fmtData(ps[ps.length - 1].data)}, com faixas de 80% e 95%. Os valores estão na tabela abaixo.`);
        document.getElementById('prev-legenda').innerHTML = `
            <span><i class="prev-leg-linha" style="background:${COR_OBSERVADO}"></i>Observado</span>
            <span><i class="prev-leg-linha" style="background:${cor(c)}"></i>Previsão (valor mais provável)</span>
            <span><i class="prev-leg-faixa" style="background:${cor(c, 1 - (1 - OPACIDADE_95) * (1 - OPACIDADE_80))}"></i>Faixa de 80%</span>
            <span><i class="prev-leg-faixa" style="background:${cor(c, OPACIDADE_95)}"></i>Faixa de 95%</span>`;
        document.getElementById('prev-nota-grafico').textContent = ind === 'TOH'
            ? 'Passe o mouse (ou toque) sobre o gráfico para ver o valor e as faixas de cada dia.'
            : `Cada degrau é o TMP das altas de uma janela de ${estado.periodo} dias. Passe o mouse para ver os valores.`;
    }

    // ------------------------------------------------------------------------------------------
    // Tabela e informações do modelo
    // ------------------------------------------------------------------------------------------
    function tabela(s) {
        const ind = estado.indicador;
        const cab = '<th scope="col">Previsão</th><th scope="col">Faixa de 80%</th><th scope="col">Faixa de 95%</th>' +
                    '<th scope="col">Distância do último dado</th><th scope="col">Erro esperado</th>';
        const un = ind === 'TOH' ? 'p.p.' : 'dias';
        const erroDia = (lista, d) => { const e = erroInterpolado(lista, d); return e === null ? '–' : `≈ ${fmtNum(e)} ${un}`; };
        const notaErro = '<p class="prev-nota">Erro esperado: erro médio dos testes de antes de 2026, em linha reta ' +
            'entre as distâncias testadas mais próximas (validação de 2025 até 28 dias; horizonte longo a 60, 91, 182, 273 ' +
            'e 365 dias).</p>';
        if (ind === 'TOH') {
            document.getElementById('prev-titulo-tabela').textContent =
                `Previsão dia a dia — ${estado.hospital}, próximos ${estado.periodo} dias`;
            const linhas = s.previsoes.map(p => `<tr>
                <th scope="row">${fmtDiaSemana(p.data)}, ${fmtData(p.data)}</th>
                <td class="prev-num"><strong>${fmtValor(p.previsto, ind)}</strong></td>
                <td class="prev-num">${fmtFaixa(p.li80, p.ls80, ind)}</td>
                <td class="prev-num">${fmtFaixa(p.li95, p.ls95, ind)}</td>
                <td class="prev-num">${fmtDias(p.distancia)}</td>
                <td class="prev-num">${erroDia(s.erro_esperado, p.distancia)}</td></tr>`).join('');
            return `<table class="prev-tabela"><thead><tr><th scope="col">Data</th>${cab}</tr></thead><tbody>${linhas}</tbody></table>${notaErro}`;
        }
        // TMP: as quatro janelas, com a do período escolhido em destaque
        document.getElementById('prev-titulo-tabela').textContent = `TMP previsto por período — ${estado.hospital}`;
        const janelas = dados.series[estado.hospital].TMP.janelas;
        const linhas = PERIODOS.map(k => {
            const j = janelas[String(k)], p = j.previsao;
            const sel = k === estado.periodo;
            return `<tr class="${sel ? 'prev-linha-ativa' : ''}">
                <th scope="row">Próximos ${k} dias <span class="prev-sub">${fmtData(p.inicio, false)} a ${fmtData(p.data, false)}</span></th>
                <td class="prev-num"><strong>${fmtValor(p.previsto, ind)}</strong></td>
                <td class="prev-num">${fmtFaixa(p.li80, p.ls80, ind)}</td>
                <td class="prev-num">${fmtFaixa(p.li95, p.ls95, ind)}</td>
                <td class="prev-num">${fmtDias(p.distancia)}</td>
                <td class="prev-num">${erroDia(j.erro_esperado, p.distancia)}</td></tr>`;
        }).join('');
        return `<table class="prev-tabela"><thead><tr><th scope="col">Período</th>${cab}</tr></thead><tbody>${linhas}</tbody></table>
                <p class="prev-nota">A distância é contada até o último dia de cada período.</p>${notaErro}`;
    }

    function sobre(s) {
        const t = s.testes || {};
        const ind = estado.indicador;
        const desempenho = [];
        if (t.validacao_2025) {
            desempenho.push(`<li><strong>Validação de 2025</strong> (dados em dia, de 1 a 28 dias à frente): erro médio de
                ${fmtNum(t.validacao_2025.erro_relativo)}% do valor real; a faixa de 95% conteve o valor real em
                ${fmtNum(t.validacao_2025.cobertura95, 0)}% dos casos.</li>`);
        }
        if (t.teste_2026) {
            desempenho.push(`<li><strong>Teste de 2026</strong> (dados que o modelo não tinha visto, com dados em dia):
                erro médio de ${fmtNum(t.teste_2026.erro_relativo)}%; faixa de 95% com
                ${fmtNum(t.teste_2026.cobertura95, 0)}% de acerto.</li>`);
        }
        return `<ul class="prev-lista">
            <li><strong>Modelo:</strong> ${escapar(s.modelo)}. Foi o escolhido para esta série na validação de 2025, entre
                três modelos (regressão harmônica dinâmica, Prophet e LightGBM), por ter o menor erro.</li>
            <li><strong>Dados:</strong> ${escapar(s.fonte)}, até ${fmtData(s.ultimo_dado)}. A estrutura do modelo foi
                definida com os dados até ${fmtData(s.especificacao_ate)}, e os parâmetros foram reajustados com todos os
                dados até o último dia disponível.</li>
            ${desempenho.join('')}
            <li><strong>Previsões feitas em</strong> ${fmtData(dados.referencia)}.${ind === 'TMP'
                ? ' No TMP, os erros dos testes são a média das janelas de 3, 7, 14 e 28 dias.' : ''}</li>
        </ul>`;
    }

    // ------------------------------------------------------------------------------------------
    // Página
    // ------------------------------------------------------------------------------------------
    function atualizar(container) {
        const s = serieAtual();
        marcarFiltros(container);
        container.querySelector('#prev-avisos').innerHTML = avisos(s);
        container.querySelector('#prev-cartoes').innerHTML = cartoes(s);
        container.style.setProperty('--prev-cor', cor(estado.hospital));
        desenharGrafico(s);
        container.querySelector('#prev-tabela').innerHTML = tabela(s);
        container.querySelector('#prev-sobre').innerHTML = sobre(s);
    }

    async function loadPrevisoesPage(container /* , rawData: não usado; a aba tem dados próprios */) {
        container.innerHTML = estrutura();
        const conteudo = container.querySelector('#previsoes-dashboard-content');
        const erro = container.querySelector('#previsoes-error-message');
        try {
            dados = await carregarDados();
            conteudo.style.display = 'block';
            conteudo.querySelectorAll('.prev-btn').forEach(btn => btn.addEventListener('click', () => {
                const g = btn.dataset.grupo;
                estado[g] = g === 'periodo' ? Number(btn.dataset.valor) : btn.dataset.valor;
                atualizar(container);
            }));
            atualizar(container);
        } catch (e) {
            erro.textContent = `Não foi possível carregar as previsões: ${e.message}. ` +
                'Gere o arquivo com "python 04_interface/gerar_previsoes.py".';
            erro.style.display = 'block';
            console.error('Erro na página de Previsões:', e);
        } finally {
            const carregando = container.querySelector('.loading');
            if (carregando) carregando.style.display = 'none';
        }
    }

    // Ao passar do computador para o celular (ou o contrário), redesenha o gráfico se a aba estiver aberta
    TELA_ESTREITA.addEventListener('change', () => {
        if (dados && document.getElementById('previsoesChart')) desenharGrafico(serieAtual());
    });

    window.loadPrevisoesPage = loadPrevisoesPage;
})();
