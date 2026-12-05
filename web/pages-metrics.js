/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:fed62c6bcb0a2e5b - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
/* Métricas de cada projeto ao longo do tempo (CPU, memória, pedidos, erros, tempo de resposta), o consumo de todos os projetos
   lado a lado na lista de Sites, e as tarefas agendadas (cron) de cada projeto. Acrescenta-se às páginas de pages-apps.js. */

/* ---------------- separadores do projeto ---------------- */
(() => {
  const add = (after, tab) => { if (SITE_TABS.some(t => t[0] === tab[0])) return; const i = SITE_TABS.findIndex(t => t[0] === after); SITE_TABS.splice(i < 0 ? SITE_TABS.length - 1 : i + 1, 0, tab); };
  add('analytics', ['metricas', 'Métricas', 'gauge']);
  add('logs', ['tarefas', 'Tarefas', 'clock']);
})();

const AppMetrics = {
  RANGES: [['1h', '1 hora'], ['24h', '24 horas'], ['7d', '7 dias'], ['30d', '30 dias'], ['1y', '1 ano']],
  ms: v => v == null ? '—' : v >= 1000 ? `${fmt.num(v / 1000, 2)} s` : `${fmt.num(v, v < 10 ? 1 : 0)} ms`,
  pct: v => v == null ? '—' : fmt.pct(v, v < 10 ? 1 : 0),
  perMin: v => v == null ? '—' : `${fmt.num(v, v < 10 ? 1 : 0)}/min`,
  /** Etiquetas do eixo X: horas para períodos curtos, dias para os longos. */
  axis(times, range) {
    if (!times?.length) return '';
    const f = t => new Date(t * 1000).toLocaleString(LOCALE, range === '1h' || range === '24h' ? { hour: '2-digit', minute: '2-digit' } : range === '1y' ? { month: 'short', year: '2-digit' } : { day: '2-digit', month: 'short' });
    return `<div class="xaxis" aria-hidden="true">${[0, .25, .5, .75, 1].map(k => `<span>${esc(f(times[Math.round(k * (times.length - 1))]))}</span>`).join('')}</div>`;
  },
  /** Tira o início sem dados (projeto recente ou recolha a começar): o gráfico começa no primeiro ponto real. */
  trim(m) {
    const keys = ['cpu', 'cpu_max', 'mem', 'tasks', 'req', 'err', 'rt', 'p95'];
    const has = i => keys.some(k => m[k]?.[i] != null);
    const first = m.times.findIndex((_, i) => has(i));
    let end = m.times.length; while (end > first + 1 && !has(end - 1)) end--;      // e o fim ainda sem ponto (o minuto em curso)
    if (first <= 0 && end === m.times.length) return m;
    const from = Math.max(0, first), out = { ...m, times: m.times.slice(from, end) };
    keys.forEach(k => { out[k] = (m[k] || []).slice(from, end); });
    return out;
  },
  chart(title, hint, series, { unit = '', format = 'num', max, times, range } = {}) {
    const has = series.some(x => x.vals.some(v => v != null));
    const body = has ? `<div class="chart-box">${Chart.lines(series.map(x => ({ ...x, vals: x.vals.map(v => v ?? NaN) })), { h: 190, cls: 'h-190', label: title, unit, format, max, times })}${AppMetrics.axis(times, range)}</div>`
      : `<div class="panel-body"><p class="muted">Sem dados neste período.</p></div>`;
    const legend = series.length > 1 ? `<div class="legend">${series.map(x => `<span><i class="${esc(x.cls)}"></i>${esc(x.name)}</span>`).join('')}</div>` : '';
    return `<section class="panel"><div class="panel-head"><div><h2>${title}</h2><p>${hint}</p></div>${legend}</div>${body}</section>`;
  },
  card: (label, value, hint) => `<div class="traffic-card"><small>${label}</small><strong>${value}</strong><span>${hint}</span></div>`,
  /** Linha de quatro valores com a sua linha pequena, no Resumo do projeto. */
  strip(s, m) {
    if (!m || !m.times?.length) return '';
    const t = AppMetrics.trim(m), last = k => [...(t[k] || [])].reverse().find(v => v != null);
    if (![t.cpu, t.mem, t.req, t.rt].some(a => a?.some(v => v != null))) return '';
    const cell = (label, value, vals, cls) => `<a class="mx-cell" href="#sites/${esc(s.id)}?tab=metricas"><small>${label}</small><strong>${value}</strong>${vals.some(v => v != null) ? Chart.mini(vals.map(v => v ?? 0), cls, 120, 24) : '<span class="mx-none">sem dados</span>'}</a>`;
    return `<section class="panel mx-strip"><div class="panel-head"><div><h2>Última hora</h2><p>Recolhido de minuto a minuto</p></div><a class="section-link" href="#sites/${esc(s.id)}?tab=metricas">Métricas ${icon('chevron')}</a></div><div class="mx-cells">`
      + cell('CPU', AppMetrics.pct(last('cpu')), t.cpu, 'k1') + cell('Memória', fmt.bytes(last('mem')), t.mem, 'k2')
      + cell('Pedidos', AppMetrics.perMin(last('req')), t.req, 'k3') + cell('Tempo de resposta', AppMetrics.ms(last('rt')), t.rt, 'k4') + '</div></section>';
  },
  /** Todos os projetos lado a lado: quem gasta mais CPU e memória e quem recebe mais pedidos. */
  overview(o, range) {
    const rows = (o?.sites || []).filter(x => x.cpu != null || x.mem != null || x.requests);
    if (!rows.length) return '';
    const maxCpu = Math.max(1, ...rows.map(x => x.cpu_max || x.cpu || 0));
    const ranges = `<div class="button-group" role="group" aria-label="Período">${[['1h', '1 h'], ['24h', '24 h'], ['7d', '7 d']].map(([k, l]) => `<a href="#sites?mr=${k}" class="${k === range ? 'active' : ''}" aria-pressed="${k === range}">${l}</a>`).join('')}</div>`;
    const tr = x => `<tr><td><a class="table-name" href="#sites/${esc(x.id)}?tab=metricas"><span><strong translate="no">${esc(x.name)}</strong><small class="mono">${esc(RUNTIMES[x.runtime]?.[0] || x.runtime || '')}</small></span></a></td>`
      + `<td class="num">${x.cpu != null ? `<div class="mx-bar">${H.bar((x.cpu || 0) / maxCpu * 100, 'teal')}<span>${AppMetrics.pct(x.cpu)}</span></div>` : '<span class="faint">—</span>'}</td>`
      + `<td class="num">${x.mem != null ? fmt.bytes(x.mem) : '<span class="faint">—</span>'}</td><td class="num">${AppMetrics.perMin(x.req_min)}</td>`
      + `<td class="num">${x.errors ? `<span class="badge bad">${fmt.num(x.errors)}</span>` : '0'}</td><td class="num">${AppMetrics.ms(x.rt)}</td>`
      + `<td class="mx-spark">${x.spark_cpu.some(v => v != null) ? Chart.mini(x.spark_cpu.map(v => v ?? 0), 'k1', 90, 24) : x.spark_req.some(v => v != null) ? Chart.mini(x.spark_req.map(v => v ?? 0), 'k3', 90, 24) : ''}</td></tr>`;
    return `<section class="panel mx-overview"><div class="panel-head"><div><h2>Consumo dos projetos</h2><p>Média de CPU (100% = um núcleo), memória atual, pedidos e erros 5xx ${range === '1h' ? 'na última hora' : range === '24h' ? 'nas últimas 24 horas' : 'nos últimos 7 dias'}. Os que gastam mais aparecem primeiro.</p></div>${ranges}</div>`
      + `<div class="table-wrap"><table><thead><tr><th scope="col">Projeto</th><th scope="col" class="num">CPU</th><th scope="col" class="num">Memória</th><th scope="col" class="num">Pedidos</th><th scope="col" class="num">Erros 5xx</th><th scope="col" class="num">Resposta</th><th scope="col"><span class="sr-only">Tendência</span></th></tr></thead><tbody>${rows.slice(0, 10).map(tr).join('')}</tbody></table></div>`
      + (rows.length > 10 ? `<p class="faint mx-foot">+ ${rows.length - 10} projeto(s) com consumo menor.</p>` : '') + '</section>';
  },
};

SiteTabs.metricas = async (s, data, ctx) => {
  const range = AppMetrics.RANGES.some(r => r[0] === ctx.params.get('r')) ? ctx.params.get('r') : '24h';
  const raw = await api(`/sites/${encodeURIComponent(s.id)}/metrics?range=${range}`, { force: true });
  const m = AppMetrics.trim(raw), sum = raw.summary, label = AppMetrics.RANGES.find(r => r[0] === range)[1];
  const ranges = `<div class="button-group" role="group" aria-label="Período">${AppMetrics.RANGES.map(([k, l]) => `<a href="#sites/${esc(s.id)}?tab=metricas&r=${k}" class="${k === range ? 'active' : ''}" aria-pressed="${k === range}">${l}</a>`).join('')}</div>`;
  const head = `<div class="page-head traffic-head"><div><h2>Métricas</h2><p class="muted">Recolhidas de minuto a minuto: pontos de 1 minuto durante 48 horas, de 15 minutos durante 30 dias e de 1 hora durante um ano.</p></div><div class="head-actions">${ranges}</div></div>`;
  const notes = [], empty = !m.times.length || ![m.cpu, m.mem, m.req, m.rt].some(a => a.some(v => v != null));
  if (!raw.collecting && empty) notes.push(H.notice('Neste computador o painel não recolhe métricas: aparecem num servidor Linux com o projeto publicado.', '', 'info'));
  if (!raw.process && s.runtime !== 'docker') notes.push(H.notice(`Este projeto ${s.runtime === 'php' ? 'corre no PHP-FPM' : 'é servido pelo Nginx'}, partilhado com os outros sites: não há CPU nem memória só dele. Os pedidos, erros e tempos de resposta vêm do registo de acesso do projeto.`, '', 'info'));
  if (raw.collecting && !raw.response_time_logged) notes.push(H.notice('O formato dos registos do Nginx ainda não grava o tempo de resposta: fica disponível depois da próxima publicação ou do próximo arranque do painel.', 'warning'));
  if (empty) {
    return head + notes.join('') + `<section class="panel">${H.empty('Ainda sem métricas neste período', s.deployed_at ? 'Os primeiros pontos aparecem um a dois minutos depois de o projeto receber visitas ou de o processo estar a correr.' : 'Publica o projeto: a recolha começa quando estiver no ar.', 'gauge')}</section>`;
  }
  const errRate = sum.error_rate == null ? 'sem pedidos' : `${fmt.pct(sum.error_rate, 2)} dos pedidos`;
  const cards = `<div class="traffic-cards">${[
    AppMetrics.card('CPU média', AppMetrics.pct(sum.cpu_avg), sum.cpu_max != null ? `máximo ${AppMetrics.pct(sum.cpu_max)} · 100% = um núcleo` : raw.process ? 'sem dados' : 'partilhada'),
    AppMetrics.card('Memória', fmt.bytes(raw.latest?.mem ?? sum.mem_avg), sum.mem_max != null ? `máximo ${fmt.bytes(sum.mem_max)}` : raw.process ? 'sem dados' : 'partilhada'),
    AppMetrics.card('Pedidos', fmt.num(sum.requests), `${AppMetrics.perMin(sum.requests / Math.max(1, (raw.end - raw.start) / 60))} em média · ${label}`),
    AppMetrics.card('Erros 5xx', fmt.num(sum.errors), errRate),
    AppMetrics.card('Tempo de resposta', AppMetrics.ms(sum.rt_avg), sum.p95_max != null ? `p95 até ${AppMetrics.ms(sum.p95_max)}` : 'média ponderada pelos pedidos'),
  ].join('')}</div>`;
  const opt = { times: m.times, range };
  const charts = `<div class="mx-grid">`
    + AppMetrics.chart('CPU', 'Percentagem de um núcleo (média e pico de cada ponto)', [{ vals: m.cpu, cls: 'k1', area: true, name: 'Média' }, { vals: m.cpu_max, cls: 'k4', dash: true, name: 'Pico' }], { ...opt, format: 'pct' })
    + AppMetrics.chart('Memória', raw.process === 'docker' ? 'Soma dos contentores do projeto' : 'Cgroup dos serviços do projeto', [{ vals: m.mem.map(v => v == null ? null : v / 1048576), cls: 'k2', area: true, name: 'Memória' }], { ...opt, unit: 'MB' })
    + AppMetrics.chart('Pedidos por minuto', 'Todos os pedidos e os que responderam 5xx', [{ vals: m.req, cls: 'k3', area: true, name: 'Pedidos' }, { vals: m.err, cls: 'k4', name: 'Erros 5xx' }], opt)
    + AppMetrics.chart('Tempo de resposta', 'Média e percentil 95 (o pedido mais lento de cada 20)', [{ vals: m.rt, cls: 'k1', area: true, name: 'Média' }, { vals: m.p95, cls: 'k4', dash: true, name: 'p95' }], { ...opt, unit: 'ms' })
    + `</div>`;
  return head + notes.join('') + `<section class="panel traffic-main">${cards}</section>` + charts;
};

/* Resumo: a última hora em quatro linhas pequenas, por cima do resto. */
(() => {
  const resumo = SiteTabs.resumo;
  SiteTabs.resumo = async function (s, data, ctx) {
    const [html, m] = await Promise.all([resumo.call(this, s, data, ctx), api(`/sites/${encodeURIComponent(s.id)}/metrics?range=1h`).catch(() => null)]);
    return AppMetrics.strip(s, m) + html;
  };
  /* Lista de Sites: consumo de todos os projetos antes da grelha de projetos. */
  const render = Pages.sites.render;
  Pages.sites.render = async function (ctx) {
    if (ctx.id) return render.call(this, ctx);
    const range = ['1h', '24h', '7d'].includes(ctx.params.get('mr')) ? ctx.params.get('mr') : '1h';
    const [html, o] = await Promise.all([render.call(this, ctx), api(`/metrics/apps?range=${range}`).catch(() => null)]);
    const panel = AppMetrics.overview(o, range);
    if (!panel) return html;
    const at = html.indexOf('<div class="section-head">');
    return at < 0 ? html + panel : html.slice(0, at) + panel + html.slice(at);
  };
})();

/* ---------------- tarefas agendadas ---------------- */
const Tasks = {
  cache: {},
  KINDS: [['interval', 'De N em N minutos'], ['hourly', 'De hora a hora'], ['daily', 'Todos os dias'], ['weekly', 'Todas as semanas'], ['monthly', 'Todos os meses'], ['cron', 'Expressão cron']],
  DAYS: ['Domingo', 'Segunda-feira', 'Terça-feira', 'Quarta-feira', 'Quinta-feira', 'Sexta-feira', 'Sábado'],
  result(r) {
    if (!r) return '<span class="faint">Nunca correu</span>';
    if (r.result === 'running') return badge('info', 'A correr');
    const ok = r.result === 'success' && !r.code;
    const what = ok ? 'OK' : r.result === 'timeout' ? 'Tempo esgotado' : r.result === 'signal' ? 'Interrompida' : `Código ${r.code ?? '?'}`;
    return badge(ok ? 'ok' : 'bad', what);
  },
  run(r) {
    if (!r) return '<span class="faint">Nunca correu</span>';
    return `${Tasks.result(r)}<small class="muted">${fmt.ago(r.started)}${r.duration != null ? ' · ' + fmt.duration(r.duration) : ''}</small>`;
  },
  form(site, t) {
    const v = t ? { ...t, timeout_min: Math.round((t.timeout || 3600) / 60) } : { kind: 'daily', time: '03:00', every: 15, minute: 0, weekday: 1, day: 1, timeout_min: 60, enabled: true, shell: false };
    const show = (...kinds) => d => kinds.includes(d.kind);
    let timer = 0;
    const preview = (d, h) => {
      clearTimeout(timer);
      timer = setTimeout(async () => {
        const box = $('[data-task-preview]', h.el); if (!box) return;
        try {
          const r = await post('/schedules/check', { ...d, every: Number(d.every) || null, minute: d.minute === '' || d.minute == null ? null : Number(d.minute), weekday: Number(d.weekday), day: Number(d.day) || null });
          box.innerHTML = `<div class="notice">${icon('clock')}<div><strong>${esc(r.text)}</strong> · <code>${esc(r.cron)}</code> · systemd <code>${esc(r.on_calendar)}</code><br><small class="muted">Próximas: ${r.next_runs.map(x => esc(fmt.date(x))).join(' · ') || '—'}</small></div></div>`;
        } catch (e) { box.innerHTML = H.notice(esc(e.message), 'warning'); }
      }, 250);
    };
    return UI.form({
      title: t ? 'Editar tarefa' : 'Nova tarefa agendada', eyebrow: site.name, icon: 'clock', size: 'lg', values: v,
      intro: `<p class="muted mb">Corre em <code>${esc(Tasks.cache[site.id]?.directory || 'current')}</code> como <code>${esc(Tasks.cache[site.id]?.user || 'utilizador do projeto')}</code>, com as variáveis de <code>shared/.env</code>. Se a execução anterior ainda estiver a correr, a seguinte não arranca.</p>`,
      fields: [
        { name: 'name', label: 'Nome', required: true, maxlength: 60, placeholder: 'Limpar sessões antigas', wide: true },
        { name: 'kind', label: 'Agenda', type: 'select', options: Tasks.KINDS.map(([value, label]) => ({ value, label })) },
        { name: 'every', label: 'A cada', type: 'number', min: 1, max: 59, suffix: 'minutos', showIf: show('interval') },
        { name: 'minute', label: 'Ao minuto', type: 'number', min: 0, max: 59, showIf: show('hourly') },
        { name: 'weekday', label: 'Dia da semana', type: 'select', options: Tasks.DAYS.map((label, value) => ({ value, label })), showIf: show('weekly') },
        { name: 'day', label: 'Dia do mês', type: 'number', min: 1, max: 28, help: 'De 1 a 28: todos os meses o têm.', showIf: show('monthly') },
        { name: 'time', label: 'Hora', type: 'time', showIf: show('daily', 'weekly', 'monthly') },
        { name: 'cron', label: 'Expressão cron', mono: true, placeholder: '*/15 * * * *', help: 'minuto hora dia-do-mês mês dia-da-semana · também @hourly, @daily, @weekly, @monthly', showIf: show('cron') },
        { type: 'html', name: 'preview', html: '<div data-task-preview></div>' },
        { name: 'command', label: 'Comando', required: true, mono: true, maxlength: 2000, placeholder: 'php artisan schedule:run', wide: true, help: 'Sem «executar com /bin/sh -c»: programa e argumentos simples, como o comando de arranque dos projetos.' },
        { name: 'shell', label: 'Executar com /bin/sh -c (pipes, redireções, &&, aspas)', type: 'switch' },
        { name: 'timeout_min', label: 'Tempo máximo', type: 'number', min: 1, max: 1440, suffix: 'minutos', help: 'Passado este tempo a execução é terminada.' },
        { name: 'enabled', label: 'Ativa', type: 'switch' },
      ],
      onChange: (d, h) => preview(d, h),
      submitLabel: t ? 'Guardar' : 'Criar tarefa',
      async onSubmit(d) {
        const body = { name: d.name, kind: d.kind, command: d.command, shell: !!d.shell, enabled: !!d.enabled, timeout: Math.round((Number(d.timeout_min) || 60) * 60),
          every: d.every ?? null, minute: d.minute ?? null, time: d.time || null, weekday: d.weekday != null ? Number(d.weekday) : null, day: d.day ?? null, cron: d.cron || null };
        const r = await post(`/sites/${encodeURIComponent(site.id)}/tasks${t ? '/' + encodeURIComponent(t.id) : ''}`, body);
        UI.toast(r.applied ? 'Temporizador systemd atualizado.' : 'Tarefa guardada (o temporizador só é criado num servidor Linux com systemd).', { type: r.applied ? 'success' : 'info', title: t ? 'Tarefa guardada' : 'Tarefa criada' });
        App.rerender();
      },
    });
  },
  async logs(site, t, runId) {
    const h = UI.dialog({ title: t.name, eyebrow: 'Execuções da tarefa', icon: 'terminal', size: 'lg', body: '<p class="muted">A carregar…</p>' });
    const draw = async run => {
      const r = await api(`/sites/${encodeURIComponent(site.id)}/tasks/${encodeURIComponent(t.id)}/log${run ? '?run=' + encodeURIComponent(run) : ''}`, { force: true }).catch(e => ({ log: e.message }));
      const runs = t.runs || [];
      h.setBody(`<div class="mx-runs">${runs.length ? `<div class="chips">${[['', 'Últimas linhas'], ...runs.map(x => [x.run, fmt.date(x.started)])].map(([id, l]) => `<button type="button" class="chip ${String(id) === String(run || '') ? 'active' : ''}" data-task-run="${esc(id)}">${esc(l)}</button>`).join('')}</div>` : ''}`
        + (run ? (() => { const x = runs.find(y => y.run === run); return x ? `<div class="row wrap">${Tasks.result(x)}<span class="muted">${fmt.date(x.started)}${x.duration != null ? ' · ' + fmt.duration(x.duration) : ''}</span></div>` : ''; })() : '')
        + `<pre class="log">${r.log ? esc(r.log) : '<span class="faint">Sem saída.</span>'}</pre></div>`);
    };
    h.el.addEventListener('click', e => { const b = e.target.closest('[data-task-run]'); if (b) draw(b.dataset.taskRun || null); });
    await draw(runId || null);
  },
  find: el => { const list = Tasks.cache[el.dataset.site]; return [list?.site, list?.tasks.find(x => x.id === el.dataset.id)]; },
};

SiteTabs.tarefas = async s => {
  const r = await api(`/sites/${encodeURIComponent(s.id)}/tasks`, { force: true });
  Tasks.cache[s.id] = { ...r, site: s };
  const attrs = t => `data-site="${esc(s.id)}" data-id="${esc(t.id)}"`;
  const head = `<div class="page-head"><div><h2>Tarefas agendadas</h2><p class="muted">Comandos que correm sozinhos neste projeto (o cron do projeto): cada tarefa é um temporizador systemd que executa o comando em <code>current</code>, como o utilizador isolado do projeto e com as variáveis de ambiente dele.</p></div><div class="head-actions">${H.btn('Nova tarefa', 'task-new', 'plus', 'primary', `data-site="${esc(s.id)}"`)}</div></div>`;
  const notes = [];
  if (!r.supported) notes.push(H.notice(r.linux ? 'O painel não está a correr como serviço privilegiado com systemd: as tarefas ficam guardadas mas não são agendadas.' : 'Neste computador o painel guarda as tarefas, mas não as agenda nem as executa: os temporizadores systemd só são criados num servidor Linux.', 'warning'));
  if (!s.deployed_at) notes.push(H.notice('O projeto ainda não foi publicado: as tarefas só conseguem correr depois da primeira publicação (precisam da pasta <code>current</code>).', 'warning'));
  if (!r.tasks.length) return head + notes.join('') + `<section class="panel">${H.empty('Ainda sem tarefas', 'Agenda limpezas, envios de email, <code>php artisan schedule:run</code>, cópias ou qualquer script do projeto: de N em N minutos, diariamente, semanalmente ou com uma expressão cron.', 'clock', H.btn('Nova tarefa', 'task-new', 'plus', 'primary sm', `data-site="${esc(s.id)}"`))}</section>`;
  const table = UI.table({ id: 'site-tasks-' + s.id, rows: r.tasks, search: r.tasks.length > 8, footer: false, columns: [
    { key: 'name', label: 'Tarefa', render: t => `<span class="task-name"><strong>${esc(t.name)}</strong><code class="task-cmd" title="${esc(t.command)}">${t.shell ? '<span class="badge mute">sh -c</span> ' : ''}${esc(t.command)}</code></span>` },
    { key: 'schedule_text', label: 'Agenda', render: t => `<span class="task-name"><span>${esc(t.schedule_text)}</span><small class="mono muted">${esc(t.on_calendar || t.cron_expression || '')}</small>${t.schedule_error ? `<small class="bad">${esc(t.schedule_error)}</small>` : ''}</span>` },
    { key: 'enabled', label: 'Estado', render: t => t.running ? badge('info', 'A correr') : t.enabled ? badge('ok', 'Ativa') : badge('mute', 'Em pausa') },
    { key: '_last', label: 'Última execução', sort: false, render: t => `<span class="task-name">${Tasks.run(t.last_run)}</span>` },
    { key: 'next_run', label: 'Próxima', render: t => t.enabled && t.next_run ? `<span title="${esc(fmt.date(t.next_run))}">${esc(fmt.date(t.next_run))}</span>` : '<span class="faint">—</span>' },
    { label: '', sort: false, align: 'right', render: t => `<div class="row-actions">${H.btn('Executar agora', 'task-run', 'play', 'tiny', `${attrs(t)} ${t.running ? 'disabled' : ''}`)}${iconButton('task-log', 'terminal', 'Ver execuções e registo', attrs(t))}${iconButton('task-toggle', t.enabled ? 'pause' : 'play', t.enabled ? 'Pausar' : 'Retomar', `${attrs(t)} data-on="${t.enabled ? '' : '1'}"`)}${iconButton('task-edit', 'edit', 'Editar', attrs(t))}${iconButton('task-delete', 'trash', 'Apagar', attrs(t), 'danger')}</div>` },
  ] });
  return head + notes.join('') + `<section class="panel">${table}</section>`
    + `<p class="faint">Ambiente: <code>${esc(r.env_file)}</code> · unidades <code>xdc-task-${esc(s.id)}-&lt;id&gt;.timer</code> · a saída de cada execução fica no journal do sistema.</p>`;
};

Object.assign(ACTIONS, {
  'task-new': el => { const s = Tasks.cache[el.dataset.site]?.site; if (s) Tasks.form(s); },
  'task-edit': el => { const [s, t] = Tasks.find(el); if (t) Tasks.form(s, t); },
  'task-log': el => { const [s, t] = Tasks.find(el); if (t) Tasks.logs(s, t); },
  'task-run': async el => {
    const [s, t] = Tasks.find(el); if (!t) return;
    el.classList.add('is-busy'); el.disabled = true;
    try { await post(`/sites/${encodeURIComponent(s.id)}/tasks/${encodeURIComponent(t.id)}/run`); UI.toast(`«${t.name}» está a correr. O resultado aparece na lista quando terminar.`, { type: 'success', title: 'Execução iniciada' }); setTimeout(() => App.rerender(), 2500); }
    catch (e) { UI.toast(e.message, { type: 'error' }); el.disabled = false; }
    finally { el.classList.remove('is-busy'); }
  },
  'task-toggle': async el => {
    const [s, t] = Tasks.find(el); if (!t) return;
    try { await post(`/sites/${encodeURIComponent(s.id)}/tasks/${encodeURIComponent(t.id)}/toggle`, { enabled: !!el.dataset.on }); UI.toast(el.dataset.on ? 'Tarefa retomada.' : 'Tarefa em pausa: não corre até a retomares.', { type: 'success' }); App.rerender(); }
    catch (e) { UI.toast(e.message, { type: 'error' }); }
  },
  'task-delete': el => {
    const [s, t] = Tasks.find(el); if (!t) return;
    UI.confirm({ title: 'Apagar tarefa', danger: true, confirmLabel: 'Apagar', message: `A tarefa <strong>${esc(t.name)}</strong> deixa de correr e o temporizador systemd é removido.`, details: ['O histórico de execuções é apagado; o journal do sistema mantém a saída até rodar.'],
      action: () => api(`/sites/${encodeURIComponent(s.id)}/tasks/${encodeURIComponent(t.id)}`, { method: 'DELETE' }) })
      .then(ok => { if (ok) { UI.toast('Tarefa apagada.', { type: 'success' }); App.rerender(); } });
  },
});
