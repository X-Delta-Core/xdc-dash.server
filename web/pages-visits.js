/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:b6a92f86915b4a15 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* 0.9.1 · Monitorização → Visitas: todos os sites do servidor juntos (ou um só), em 24 h, 7, 30 e 90 dias ou todo o tempo.
   Os números vêm de /api/visits/summary (contagens guardadas a partir dos registos do Nginx) e os «Contadores das aplicações»
   de /api/visits/counters (linhas novas numa tabela, ex.: contas criadas no XDC Main). */

const Visits = {
  RANGES: [['24h', '24 horas', 'nas últimas 24 horas', 'às 24 horas anteriores'], ['7d', '7 dias', 'nos últimos 7 dias', 'aos 7 dias anteriores'],
    ['30d', '30 dias', 'nos últimos 30 dias', 'aos 30 dias anteriores'], ['90d', '90 dias', 'nos últimos 90 dias', 'aos 90 dias anteriores'], ['all', 'Todo o tempo', 'desde o início', '']],
  METRICS: [['visitors', 'Visitantes', 'users'], ['new_visitors', 'Visitantes novos', 'sparkles'], ['pageviews', 'Páginas vistas', 'eye'],
    ['requests', 'Pedidos', 'transfer'], ['bytes', 'Largura de banda', 'download'], ['errors', 'Erros do servidor', 'warning']],
  TOPS: [['country', 'Países', 'País', 'Pedidos'], ['page', 'Páginas', 'Página', 'Vistas'], ['ref', 'Origem', 'Vem de', 'Visitas'], ['ip', 'Endereços IP', 'Endereço', 'Pedidos'], ['host', 'Domínios', 'Domínio', 'Pedidos']],
  AUDIENCE: [['device', 'Dispositivos'], ['browser', 'Navegadores'], ['os', 'Sistemas'], ['status', 'Respostas']],

  href(ctx, change) {
    const p = new URLSearchParams(ctx.params?.toString() || '');
    Object.entries(change).forEach(([k, v]) => v ? p.set(k, v) : p.delete(k));
    const q = p.toString();
    return '#monitoring/visitas' + (q ? '?' + q : '');
  },
  value: (k, v) => v == null ? '—' : k === 'bytes' ? fmt.bytes(v) : fmt.num(v),
  change(t, k) {
    const c = t.change?.[k];
    if (!t.previous) return '';
    if (c == null) return `<span class="tchg mute">${t.totals[k] && !t.previous[k] ? 'novo' : '—'}</span>`;
    const good = k === 'errors' ? c <= 0 : c >= 0;
    return `<span class="tchg ${c === 0 ? 'mute' : good ? 'good' : 'bad'}">${c > 0 ? '↑ +' : c < 0 ? '↓ ' : ''}${fmt.num(c)}%</span>`;
  },
  name(dim, k) {
    if (dim === 'country') return `<span class="flag" aria-hidden="true">${Traffic.flag(k)}</span>${esc(Traffic.country(k))}`;
    if (dim === 'page' || dim === 'ip' || dim === 'host') return `<span class="mono truncate" title="${esc(k)}">${esc(k)}</span>`;
    if (dim === 'ref') return k === 'Direto' ? '<span>Direto ou favorito</span>' : `<span class="truncate" title="${esc(k)}">${esc(k)}</span>`;
    return `<span>${esc(k)}</span>`;
  },
  tops(t) {
    const panes = Visits.TOPS.map(([dim, label, col, unit], i) => {
      const rows = t.top[dim] || [], total = rows.reduce((a, [, n]) => a + n, 0);
      const empty = dim === 'country' && t.countries_missing
        ? 'Os registos ainda não têm o país do visitante. O país chega pelo cabeçalho CF-IPCountry: fica disponível nos sites que passam pela Cloudflare depois da próxima publicação.'
        : dim === 'ip' && !t.full_ips ? 'Só os administradores veem os endereços completos.' : 'Sem dados neste período.';
      return `<div class="panel-body" data-traffic-pane="${dim}" ${i ? 'hidden' : ''}><div class="traffic-cols"><span>${col}</span><span>${unit}</span></div>`
        + (rows.length ? Traffic.list(rows, total, k => Visits.name(dim, k)) : `<p class="muted">${empty}</p>`)
        + (dim === 'ip' && rows.length ? `<p class="faint">Os IPs ficam guardados 30 dias. ${t.full_ips ? '' : 'Vês a rede (/24), não o endereço.'}</p>` : '') + '</div>';
    }).join('');
    return `<section class="panel traffic-top" data-traffic-top><div class="panel-head"><div><h2>De onde vêm e o que veem</h2></div><div class="button-group visits-tabs" role="tablist">${Visits.TOPS.map(([dim, label], i) => `<button type="button" role="tab" data-traffic-tab="${dim}" aria-selected="${!i}" class="${i ? '' : 'active'}">${label}</button>`).join('')}</div></div>${panes}</section>`;
  },
  audience(t) {
    return `<section class="panel"><div class="panel-head"><div><h2>Quem visita</h2><p>Dispositivo, navegador e sistema das visitas (sem robôs)</p></div></div><div class="panel-body visits-audience">${Visits.AUDIENCE.map(([dim, label]) => {
      const rows = t.top[dim] || [], total = rows.reduce((a, [, n]) => a + n, 0);
      return `<section class="stack"><h3>${label}</h3>${rows.length ? rows.slice(0, 6).map(([k, n]) => `<div><div class="resource-top"><strong class="truncate">${dim === 'status' ? `<span class="badge ${k < '3' ? 'ok' : k < '4' ? 'info' : k < '5' ? 'warn' : 'bad'}">${esc(k)}</span>` : esc(k)}</strong><span class="num">${fmt.num(n)} · ${Math.round(n / Math.max(1, total) * 100)}%</span></div>${H.bar(n / Math.max(1, total) * 100)}</div>`).join('') : '<p class="muted">Sem dados.</p>'}</section>`;
    }).join('')}</div></section>`;
  },
  sites(t, ctx) {
    if (!t.sites?.length) return '';
    const max = Math.max(1, ...t.sites.map(s => s.pageviews));
    return `<section class="panel"><div class="panel-head"><div><h2>Por site</h2><p>Clica num site para ver só as visitas dele</p></div></div><div class="table-wrap"><table class="table visits-sites"><thead><tr><th scope="col">Site</th><th scope="col" class="num">Visitantes</th><th scope="col" class="num">Páginas vistas</th><th scope="col" class="num">Pedidos</th><th scope="col" class="num">Banda</th><th scope="col" class="num">Erros</th></tr></thead><tbody>`
      + t.sites.map(s => `<tr><th scope="row"><a href="${Visits.href(ctx, { site: s.site })}" class="visits-site"><strong class="truncate">${esc(s.name)}</strong>${s.exists ? '' : '<small class="muted">removido</small>'}</a><span class="visits-bar" data-w="${(s.pageviews / max * 100).toFixed(1)}"></span></th><td class="num">${fmt.num(s.visitors)}</td><td class="num">${fmt.num(s.pageviews)}</td><td class="num">${fmt.num(s.requests)}</td><td class="num">${fmt.bytes(s.bytes)}</td><td class="num">${s.errors ? `<span class="badge ${s.errors > s.requests * .02 ? 'bad' : 'warn'}">${fmt.num(s.errors)}</span>` : '0'}</td></tr>`).join('')
      + '</tbody></table></div></section>';
  },
  counters(c, rng) {
    const label = (Visits.RANGES.find(r => r[0] === rng) || Visits.RANGES[0])[2];
    const admin = true;                       // o servidor recusa (403) a quem não é administrador
    const add = admin ? H.btn('Adicionar contador', 'visits-counter-add', 'plus', 'sm') : '';
    const rows = (c?.counters || []).map(x => `<div class="visits-counter${x.error ? ' is-error' : ''}"><div class="vc-main"><small>${esc(x.label)}</small><strong class="num">${x.error ? '—' : (rng === 'all' ? fmt.num(x.total) : '+' + fmt.num(x.recent))}</strong><span>${x.error ? esc(x.error) : rng === 'all' ? 'no total' : `${label} · ${fmt.num(x.total)} no total`}</span></div><div class="vc-meta"><code class="truncate" title="${esc(x.db + '.' + x.table + '.' + x.column)}">${esc(x.db)}.${esc(x.table)}</code>${admin ? iconButton('visits-counter-delete', 'trash', 'Remover contador', `data-id="${esc(x.id)}" data-label="${esc(x.label)}"`) : ''}</div></div>`).join('');
    return `<section class="panel"><div class="panel-head"><div><h2>Contadores das aplicações</h2><p>Linhas novas numa tabela das tuas bases de dados, por exemplo contas criadas, encomendas ou mensagens</p></div>${add}</div><div class="panel-body">`
      + (rows ? `<div class="visits-counters">${rows}</div>` : H.empty('Ainda sem contadores', 'Escolhe a base de dados, a tabela e a coluna com a data de criação (ex.: <code>users.created_at</code>). O painel só conta linhas: não lê nem mostra os dados.', 'database'))
      + '</div></section>';
  },
  async render(ctx) {
    const p = ctx.params || new URLSearchParams();
    const rng = Visits.RANGES.some(r => r[0] === p.get('r')) ? p.get('r') : '24h';
    const metric = Visits.METRICS.some(m => m[0] === p.get('m')) ? p.get('m') : 'visitors';
    const site = p.get('site') || '';
    if (!App.sites?.length) App.sites = await api('/sites').then(r => r.sites).catch(() => []);
    const [t, c] = await Promise.all([api(`/visits/summary?range=${rng}${site ? '&site=' + encodeURIComponent(site) : ''}`, { force: true }), api(`/visits/counters?range=${rng}`).catch(() => null)]);
    ctx.state.visits = { rng, metric, site };
    const [, , inRange, vsPrev] = Visits.RANGES.find(r => r[0] === rng);
    const ranges = `<div class="button-group" role="group" aria-label="Período">${Visits.RANGES.map(([r, l]) => `<a href="${Visits.href(ctx, { r })}" class="${r === rng ? 'active' : ''}" aria-pressed="${r === rng}">${l}</a>`).join('')}</div>`;
    const sitePick = `<label class="visits-site-pick"><span class="sr-only">Site</span><select data-visits-site aria-label="Site"><option value="">Todos os sites</option>${(App.sites || []).map(s => `<option value="${esc(s.id)}" ${s.id === site ? 'selected' : ''}>${esc(s.name || s.id)}</option>`).join('')}</select></label>`;
    const head = `<div class="visits-head">${ranges}${sitePick}</div>`;
    if (!t.available) {
      return head + `<section class="panel">${H.empty('Ainda sem visitas guardadas', 'O painel lê os registos do Nginx de todos os sites de 5 em 5 minutos e guarda as contagens para sempre. Na primeira leitura entra também o histórico que o servidor ainda tem. Os números aparecem com as primeiras visitas a um site publicado.', 'activity')}</section>` + Visits.counters(c, rng);
    }
    const cards = `<div class="traffic-cards visits-cards" role="tablist" aria-label="Métrica do gráfico">${Visits.METRICS.map(([k, l, ic]) => `<a role="tab" aria-selected="${k === metric}" class="traffic-card ${k === metric ? 'active' : ''}" href="${Visits.href(ctx, { m: k })}"><small>${icon(ic)}${l}</small><strong>${Visits.value(k, t.totals[k])} ${Visits.change(t, k)}</strong><span>${inRange}</span></a>`).join('')}</div>`;
    const vals = t.series.map(x => metric === 'bytes' ? x.bytes / 1048576 : metric === 'new_visitors' ? x.visitors : x[metric]);
    const mname = Visits.METRICS.find(m => m[0] === metric)[1];
    const chart = metric === 'new_visitors'
      ? `<p class="faint">O gráfico mostra os visitantes por ${t.step >= 86400 ? 'dia' : 'hora'}; os novos contam-se no período inteiro.</p>${Chart.lines([{ vals, cls: 'k1', area: true, name: 'Visitantes' }], { h: 220, cls: 'h-190', label: 'Visitantes', axis: true, times: t.series.map(x => x.t) })}`
      : Chart.lines([{ vals, cls: metric === 'errors' ? 'k4' : 'k1', area: true, name: mname }], { h: 220, cls: 'h-190', label: mname, axis: true, times: t.series.map(x => x.t), unit: metric === 'bytes' ? 'MB' : '' });
    const bots = t.totals.requests ? Math.round(t.totals.bots / t.totals.requests * 100) : 0;
    const note = [vsPrev && t.previous ? `Variação face ${vsPrev}.` : '', `${fmt.num(t.totals.bots)} pedidos de robôs (${bots}%) e ${fmt.num(t.totals.notfound)} páginas não encontradas (404) ficam fora das visitas.`,
      t.since ? `Dados desde ${new Date(t.since * 1000).toLocaleDateString(LOCALE, { day: 'numeric', month: 'long', year: 'numeric' })}.` : '', t.last_read ? `Última leitura ${fmt.ago(t.last_read)}.` : ''].filter(Boolean).join(' ');
    const siteName = site ? (App.sites.find(s => s.id === site)?.name || site) : '';
    const scope = site ? `<div class="visits-scope">${icon('filter')}<span>Só <strong>${esc(siteName)}</strong></span><a class="button tiny" href="${Visits.href(ctx, { site: '' })}">Ver todos os sites</a><a class="button tiny" href="#sites/${esc(site)}?tab=analytics">Análises do site ${icon('chevron')}</a></div>` : '';
    return head + scope + `<section class="panel traffic-main">${cards}<div class="chart-box">${chart}</div><p class="faint">${esc(note)}</p></section>`
      + `<div class="visits-grid">${Visits.tops(t)}${Visits.audience(t)}</div>`
      + Visits.sites(t, ctx) + Visits.counters(c, rng)
      + `<p class="faint visits-privacy">${icon('lock')}${esc(t.privacy)}</p>`;
  },
  mount(ctx) {
    // a barra de cada site e das listas (data-w) é aplicada pelo hydrate() do core; aqui só o seletor de site e a atualização
    document.addEventListener('change', Visits.onSite);
    ctx.onLeave(() => document.removeEventListener('change', Visits.onSite));
    Visits.ctx = ctx;
    ctx.every(60000, async () => { if (UI.stack.length || App.paused || document.hidden) return; try { patchInto($('#settings-body'), await Visits.render(ctx)); } catch { } });
  },
  onSite(e) { if (e.target.matches?.('[data-visits-site]') && Visits.ctx) App.go(Visits.href(Visits.ctx, { site: e.target.value }).slice(1)); },
};

Object.assign(ACTIONS, {
  'visits-counter-add': async () => {
    const dbs = await api('/databases').then(r => r.databases).catch(() => []);
    const options = dbs.filter(d => !d.error && d.name && engineKey(d.engine)).map(d => ({ value: dbKey(d) + '|' + d.name, label: d.name + ' · ' + d.engine + (d.container ? ' (' + d.instance + ')' : '') }));
    if (!options.length) { UI.toast('Não há nenhuma base de dados PostgreSQL ou MariaDB acessível neste servidor.', { type: 'warning' }); return; }
    UI.form({
      title: 'Contador da aplicação', eyebrow: 'Monitorização · Visitas', icon: 'database', submitLabel: 'Adicionar',
      intro: H.notice('O painel conta as linhas da tabela cuja data é recente (por exemplo, contas criadas). Só conta: não lê nem guarda os dados, e a consulta corre em modo só de leitura.', 'info'),
      values: { kind: 'timestamp', schema: 'public' },
      fields: [
        { name: 'label', label: 'Nome', required: true, maxlength: 60, placeholder: 'Ex.: Contas novas no XDC Main' },
        { name: 'target', label: 'Base de dados', type: 'select', required: true, wide: true, options },
        { name: 'schema', label: 'Esquema (PostgreSQL)', mono: true, maxlength: 63, help: 'Quase sempre «public».' },
        { name: 'table', label: 'Tabela', required: true, mono: true, maxlength: 63, placeholder: 'users' },
        { name: 'column', label: 'Coluna com a data', required: true, mono: true, maxlength: 63, placeholder: 'created_at' },
        { name: 'kind', label: 'Tipo da coluna', type: 'select', options: [{ value: 'timestamp', label: 'Data e hora (timestamp)' }, { value: 'epoch', label: 'Segundos desde 1970 (número)' }, { value: 'epoch_ms', label: 'Milissegundos desde 1970 (número)' }] },
      ],
      async onSubmit(v) {
        const [key, db] = v.target.split('|');
        await post('/visits/counters', { label: v.label, key, db, schema: v.schema || 'public', table: v.table, column: v.column, kind: v.kind });
        UI.toast('Contador adicionado.', { type: 'success' }); App.rerender();
      },
    });
  },
  'visits-counter-delete': async el => {
    if (!await UI.confirm({ title: 'Remover contador', message: `O contador «${esc(el.dataset.label)}» deixa de aparecer. A tabela não é tocada.`, confirmLabel: 'Remover', danger: true })) return;
    await api('/visits/counters/' + encodeURIComponent(el.dataset.id), { method: 'DELETE' });
    UI.toast('Contador removido.', { type: 'success' }); App.rerender();
  },
});
