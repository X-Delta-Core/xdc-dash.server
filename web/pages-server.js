/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:1707eb245ca0ae14 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* Servidor: temperatura (sensores, ventoinhas, GPU, histórico e diagnóstico), hardware (inventário lido do sistema) e ajustes
   (otimizações propostas com valor atual e recomendado, aplicadas só depois de confirmadas e reversíveis). */

SERVER_TABS.splice(5, 0, ['temperatura', 'Temperatura']);
SERVER_TABS.splice(6, 0, ['hardware', 'Hardware']);
SERVER_TABS.push(['ajustes', 'Ajustes']);

const TEMP_LEVEL = { ok: ['ok', 'Normal'], warm: ['info', 'Morno'], hot: ['warn', 'Quente'], critical: ['bad', 'Crítico'] };
const GROUP_ICON = { 'Processador': 'cpu', 'Discos': 'disk', 'Discos NVMe': 'disk', 'Gráficos': 'image', 'Placa-mãe': 'server', 'Chipset': 'server', 'Zonas térmicas': 'thermometer', 'Wi-Fi': 'network', 'Outros sensores': 'thermometer' };
const kvTable = rows => `<dl class="kv spec">${rows.filter(r => r && r[1] != null && r[1] !== '').map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v}</dd>`).join('')}</dl>`;
const specPanel = (title, sub, body, cls = '') => `<section class="panel ${cls}"><div class="panel-head"><div><h2>${title}</h2>${sub ? `<p>${sub}</p>` : ''}</div></div><div class="panel-body">${body}</div></section>`;
const scalePct = t => Math.max(0, Math.min(100, (t - 20) / 80 * 100));

ServerLoad.temperatura = () => api('/temperatures', { force: true });
/* quem mais pesa: CPU, memória, disco e rede mostram a lista por aplicação */
for (const tab of ['cpu', 'memoria', 'armazenamento']) ServerLoad[tab] = () => api('/consumers', { force: true });
// Rede: quem tem mais ligações e a qualidade real da internet (velocidade, latência, capacidade)
ServerLoad.rede = () => Promise.all([api('/consumers', { force: true }), api('/netquality', { force: true }).catch(() => null)]).then(([k, netq]) => ({ ...k, netq }));
ServerLoad.hardware = force => api('/hardware' + (force ? '?force=true' : ''), { force: true });
ServerLoad.ajustes = () => api('/tuning', { force: true });

const READY_ICON = { ok: 'check', info: 'info', warn: 'warning', bad: 'warning' };
function readinessPanel(rows) {
  if (!rows || !rows.length) return '';
  const pending = rows.filter(r => r.tone === 'warn' || r.tone === 'bad').length;
  const extra = r => (r.command ? (r.command.startsWith('https://') ? ` <a class="section-link" href="${esc(r.command)}" target="_blank" rel="noopener noreferrer">${esc(r.command.slice(8))}</a>` : ` <code translate="no">${esc(r.command)}</code>`) : '');
  return `<section class="panel"><div class="panel-head"><div><h2>Adaptação a este servidor</h2><p>O que o painel reconheceu neste computador e o que falta para tudo funcionar</p></div>${pending ? badge('warn', `${pending} por resolver`) : badge('ok', 'Tudo pronto')}</div>`
    + `<div class="health-list">${rows.map(r => `<div class="health ${r.tone}"><span class="tile sm ${r.tone === 'info' ? 'info' : r.tone}">${icon(READY_ICON[r.tone])}</span><span class="grow2"><strong>${esc(r.title)}</strong><small>${esc(r.detail)}${extra(r)}</small></span>${r.link ? `<a class="button tiny" href="${esc(r.link)}">${esc(r.action)}</a>` : ''}</div>`).join('')}</div></section>`;
}

Object.assign(ServerTabs, {
  temperatura(sys, procs, st) {
    const t = st.extra;
    if (!t) return H.skeleton();
    if (!t.available && !t.gpus.length) {
      return `<section class="panel">${H.empty('Sem sensores de temperatura', esc(t.help || 'Não foram encontrados sensores neste sistema.'), 'thermometer')}</section>`
        + (sys.cpu.frequency ? specPanel('Sinais indiretos', 'Sem sensores, a frequência e a carga indicam se há limitação térmica', kvTable([['Frequência atual', `${fmt.num(sys.cpu.frequency.current)} MHz`], ['Frequência máxima', sys.cpu.frequency.max ? `${fmt.num(sys.cpu.frequency.max)} MHz` : '—'], ['Carga 1 · 5 · 15 min', sys.cpu.load ? sys.cpu.load.map(v => v.toFixed(2)).join(' · ') : '—']])) : '');
    }
    const peak = t.peak, lv = TEMP_LEVEL[t.level || 'ok'], hist = t.history, groups = {};
    t.sensors.forEach(s => (groups[s.group] = groups[s.group] || []).push(s));
    const freq = sys.cpu.frequency, throttled = freq && freq.max && freq.current < freq.max * .6 && peak && peak.current >= 75;
    const advice = [];
    if (t.level === 'critical') advice.push(['bad', 'Temperatura crítica', 'Reduz a carga já, confirma que as ventoinhas rodam e que as grelhas de ventilação não estão tapadas. O sistema pode desligar-se para se proteger.']);
    else if (t.level === 'hot') advice.push(['warn', 'Temperatura elevada', 'Verifica poeira nos dissipadores, pasta térmica e fluxo de ar. Cargas longas a 100 % de CPU levam o processador a limitar a frequência.']);
    if (throttled) advice.push(['warn', 'Possível limitação térmica', `A frequência está em ${fmt.num(freq.current)} MHz, bem abaixo do máximo (${fmt.num(freq.max)} MHz), com o sistema quente.`]);
    if (t.fans.length && t.fans.some(f => f.rpm === 0) && peak && peak.current > 60) advice.push(['warn', 'Ventoinha parada', 'Há uma ventoinha a 0 rpm com o sistema quente; pode estar avariada ou desligada.']);
    if (t.virtual) advice.push(['info', 'Máquina virtual', 'Os sensores reais pertencem ao anfitrião; vê a temperatura no hipervisor.']);
    if (!advice.length) advice.push(['ok', 'Tudo dentro do normal', 'Nenhum sensor está acima dos limites. O histórico abaixo mostra o último período.']);
    const hero = `<section class="panel temp-hero"><div class="temp-now"><small class="muted">${esc(peak ? peak.group + ' · ' + peak.label : 'Sensor mais quente')}</small><div class="temp-value ${lv[0]}"><strong data-tween>${peak ? fmt.num(peak.current, 1) : '—'}</strong><span>°C</span></div><span class="status-pill ${lv[0]}"><i></i>${lv[1]}</span></div>`
      + `<div class="temp-scale"><div class="scale-bar"><i class="scale-marker" data-left="${scalePct(peak?.current || 20)}"></i></div><div class="scale-labels"><span>20°</span><span>Normal</span><span>${t.thresholds.warm}° morno</span><span>${t.thresholds.hot}° quente</span><span>${t.thresholds.critical}° crítico</span></div></div>`
      + `<div class="temp-meta">${kvTable([['Sensores', t.sensors.length], ['Ventoinhas', t.fans.length || '—'], ['Placas gráficas', t.gpus.length || '—'], ['Bateria', t.battery ? `${fmt.pct(t.battery.percent, 0)}${t.battery.plugged ? ' · ligada' : ''}` : '—']])}</div></section>`;
    const chart = hist.times.length > 2 ? `<section class="panel"><div class="panel-head"><div><h2>Histórico</h2><p>Sensor mais quente · última hora</p></div><div class="legend"><span><i class="k3"></i>Limite quente ${t.thresholds.hot} °C</span></div></div><div class="chart-box">${Chart.lines([{ vals: hist.peak, cls: 'k3', area: true, name: 'Mais quente' }], { max: 100, limit: t.thresholds.hot, h: 170, cls: 'h-170', label: 'Temperatura', times: hist.times, unit: '°C' })}<div class="axis">${xlabelsRange(hist.times).map(l => `<span>${l}</span>`).join('')}</div></div></section>` : '';
    const sensorCards = Object.entries(groups).map(([g, list]) => `<section class="panel"><div class="panel-head"><div class="row">${H.tile(GROUP_ICON[g] || 'thermometer', 'info', 'sm')}<div><h2>${esc(g)}</h2><p>${list.length} ${list.length === 1 ? 'sensor' : 'sensores'}</p></div></div></div><div class="sensor-list">${list.map(s => `<div class="sensor ${s.level}"><span class="truncate">${esc(s.label)}</span><strong class="num" data-tween>${fmt.num(s.current, 1)}</strong><small>°C</small><div class="bar ${s.level === 'critical' ? 'crit' : s.level === 'hot' ? 'warn' : ''}"><span data-w="${scalePct(s.current)}"></span></div>${s.critical || s.high ? `<small class="muted sensor-lim">alto ${s.high ? fmt.num(s.high, 0) : '—'}° · crítico ${s.critical ? fmt.num(s.critical, 0) : '—'}°</small>` : ''}</div>`).join('')}</div></section>`).join('');
    const gpus = t.gpus.length ? `<section class="panel"><div class="panel-head"><div><h2>Placas gráficas</h2><p>nvidia-smi</p></div></div><div class="sensor-list">${t.gpus.map(g => `<div class="gpu"><strong class="truncate">${esc(g.name)}</strong>${kvTable([['Temperatura', g.temperature != null ? `${fmt.num(g.temperature, 0)} °C` : null], ['Ventoinha', g.fan != null ? `${fmt.num(g.fan, 0)} %` : null], ['Consumo', g.power != null ? `${fmt.num(g.power, 0)} W` : null], ['Utilização', g.utilization != null ? `${fmt.num(g.utilization, 0)} %` : null], ['Memória', g.memory_total ? `${fmt.num(g.memory_used, 0)} / ${fmt.num(g.memory_total, 0)} MB` : null]])}</div>`).join('')}</div></section>` : '';
    const fans = t.fans.length ? `<section class="panel"><div class="panel-head"><div><h2>Ventoinhas</h2><p>Velocidade reportada pelos sensores</p></div></div><div class="sensor-list">${t.fans.map(f => `<div class="sensor ${f.rpm === 0 ? 'hot' : 'ok'}"><span class="truncate">${esc(f.label)}</span><strong class="num" data-tween>${fmt.num(f.rpm, 0)}</strong><small>rpm</small></div>`).join('')}</div></section>` : '';
    return hero + `<section class="panel"><div class="panel-head"><div><h2>Diagnóstico</h2><p>O que a leitura atual indica e o que fazer</p></div></div><div class="health-list">${advice.map(([tone, title, text]) => `<div class="health ${tone}"><span class="tile sm ${tone === 'info' ? 'info' : tone}">${icon(tone === 'ok' ? 'check' : tone === 'info' ? 'info' : 'warning')}</span><span><strong>${esc(title)}</strong><small>${esc(text)}</small></span></div>`).join('')}</div></section>`
      + chart + `<div class="g-auto-l">${sensorCards}${gpus}${fans}</div>`;
  },

  hardware(sys, procs, st) {
    const h = st.extra;
    if (!h) return H.skeleton();
    const s = h.system, o = h.os, c = h.cpu, m = h.memory;
    const total = m.slots.reduce((a, x) => a + (x.size || 0), 0), filled = m.slots.filter(x => x.size).length;
    const usage = Object.fromEntries((sys.host.disks || []).map(d => [d.mount, d]));
    const head = `<div class="row"><p class="muted grow2">Inventário lido do sistema ${fmt.ago(h.collected)}. ${platformNote(h)}</p>${H.btn('Atualizar', 'hw-refresh', 'refresh', 'sm')}${H.btn('Exportar JSON', 'hw-export', 'download', 'sm')}</div>`;
    return head + readinessPanel(h.readiness) + `<div class="g-auto-l">`
      + specPanel('Sistema', s.vendor ? esc(s.vendor) : '', kvTable([['Modelo', esc(s.product || '—')], ['Versão', esc(s.version)], ['Placa-mãe', esc(s.board)], ['Chassis', esc(s.chassis)], ['BIOS', s.bios?.vendor ? `${esc(s.bios.vendor)} ${esc(s.bios.version || '')}${s.bios.date ? ' · ' + esc(s.bios.date) : ''}` : null], ['Virtualização', esc(s.virtualization || 'Físico (bare metal)')]]))
      + specPanel('Sistema operativo', esc(o.id || ''), kvTable([['Distribuição', esc(o.name)], ['Kernel', esc(o.kernel)], ['Arquitetura', esc(o.arch)], ['Hostname', esc(o.hostname)], ['Init', esc(o.init)], ['Fuso horário', esc(o.timezone)], ['Idioma', esc(o.locale)], ['Ligado há', fmt.duration(h.uptime)]]))
      + specPanel('Processador', esc(c.vendor || ''), kvTable([['Modelo', esc(c.model)], ['Arquitetura', esc(c.architecture)], ['Sockets', esc(c.sockets)], ['Núcleos por socket', esc(c.cores_per_socket)], ['Threads por núcleo', esc(c.threads_per_core)], ['Frequência máxima', c.mhz_max ? `${fmt.num(parseFloat(c.mhz_max), 0)} MHz` : null], ['Cache L2 / L3', c.cache_l2 || c.cache_l3 ? `${esc(c.cache_l2 || '—')} / ${esc(c.cache_l3 || '—')}` : null], ['Virtualização', esc(c.virtualization)]]) + (c.flags.length ? `<div class="chips mt">${c.flags.map(f => `<span class="chip mono">${esc(f)}</span>`).join('')}</div>` : ''))
      + specPanel('Memória', `${fmt.bytes(sys.memory.total)} totais${total ? ` · ${filled} módulo(s)` : ''}`, m.slots.length ? UI.table({ id: 'hw-mem', rows: m.slots, search: false, footer: false, columns: [{ key: 'locator', label: 'Ranhura', render: x => `<span class="mono">${esc(x.locator || '—')}</span>` }, { key: 'size', label: 'Capacidade', render: x => x.size ? fmt.bytes(x.size) : badge('mute', 'Vazia') }, { key: 'type', label: 'Tipo', render: x => esc(x.type || '—') }, { key: 'speed', label: 'Velocidade', render: x => esc(x.speed || '—') }] }) + (m.ecc ? `<p class="muted mt">${icon('check')} Memória com correção de erros (ECC).</p>` : '') : (m.needs_root ? H.notice('Os módulos de memória só são lidos com permissões de administrador (dmidecode).', '', 'lock') : H.empty('Sem detalhe', 'O sistema não expõe os módulos de memória.', 'memory')))
      + `</div>`
      + `<section class="panel"><div class="panel-head"><div><h2>Discos</h2><p>Modelo, tipo e utilização por volume</p></div></div>${h.disks.length ? UI.table({ id: 'hw-disks', rows: h.disks, search: false, footer: false, columns: [
        { key: 'name', label: 'Disco', render: d => `<span class="table-name">${H.tile('disk', 'info', 'sm')}<span><strong>${esc(d.model || d.name)}</strong><small class="mono">${esc(d.name || '')}${d.serial ? ' · ' + esc(d.serial) : ''}</small></span></span>` },
        { key: 'kind', label: 'Tipo', render: d => d.kind ? badge(d.kind === 'HDD' ? 'warn' : 'ok', d.kind) : '—' },
        { key: 'size', label: 'Capacidade', align: 'right', render: d => d.size ? fmt.bytes(d.size) : '—' },
        { key: 'transport', label: 'Ligação', render: d => esc(d.transport || '—') },
        { key: 'mounts', label: 'Montado em', sort: false, render: d => d.mounts.length ? d.mounts.map(x => `<code>${esc(x)}</code>${usage[x] ? ` <small class="muted">${fmt.pct(usage[x].percent, 0)}</small>` : ''}`).join(' ') : '<span class="faint">—</span>' }] }) : `<div class="panel-body">${H.empty('Sem discos', 'Não foi possível ler a lista de discos.', 'disk')}</div>`}</section>`
      + `<div class="g-auto-l">${specPanel('Gráficos', '', h.gpus.length ? h.gpus.map(g => `<div class="svc-tile">${icon('image')}<span><strong>${esc(g)}</strong></span></div>`).join('') : '<p class="muted">Nenhuma placa gráfica dedicada detetada.</p>')}`
      + specPanel('Sessões e acessos', 'Quem está ligado e as últimas entradas', (h.logins.sessions.length ? `<div class="kv-list">${h.logins.sessions.map(u => `<div><span>${esc(u.name)}${u.terminal ? ' · ' + esc(u.terminal) : ''}</span><strong>${esc(u.host || 'local')} · ${fmt.ago(u.started)}</strong></div>`).join('')}</div>` : '<p class="muted">Sem sessões interativas.</p>') + (h.logins.recent.length ? `<small class="muted">Últimos acessos</small><pre class="log small">${esc(h.logins.recent.join('\n'))}</pre>` : '') + (h.logins.failed.length ? `<small class="muted">Tentativas falhadas</small><pre class="log small">${esc(h.logins.failed.join('\n'))}</pre>` : ''))
      + `</div>`
      + (h.pci.length ? `<section class="panel"><details class="disclose"><summary><span>Dispositivos PCI</span><small class="muted">${h.pci.length} dispositivos (lspci)</small></summary><pre class="log small">${esc(h.pci.join('\n'))}</pre></details></section>` : '');
  },

  ajustes(sys, procs, st) {
    const d = st.extra;
    if (!d) return H.skeleton();
    if (!d.supported) return `<section class="panel">${H.empty('Ajustes disponíveis em Linux', 'Num servidor Linux o painel analisa o kernel, a rede, a memória, os logs e a segurança, e propõe ajustes com o valor atual e o recomendado.', 'settings')}</section>`;
    const groups = {};
    d.plan.forEach(p => (groups[p.group] = groups[p.group] || []).push(p));
    const todo = d.plan.filter(p => p.status === 'todo' && p.op !== 'manual'), applied = d.plan.filter(p => p.managed);
    const tone = d.score == null ? '' : d.score >= 85 ? 'ok' : d.score >= 60 ? 'warn' : 'bad', s = d.summary || {};
    const statusBadge = p => p.managed ? badge('ok', 'Aplicado pelo painel') : ({ ok: badge('ok', 'Ativo'), todo: badge('warn', 'Recomendado'), info: badge('info', 'Manual'), na: badge('mute', 'Não aplicável') }[p.status]);
    const editor = p => {
      if (p.status !== 'todo' || !p.range) return '';
      const r = p.range, v = p.recommended.replace(/\D.*$/, '');
      return `<span class="tune-edit" data-stop><input type="range" min="${r.min}" max="${r.max}" value="${esc(v)}" data-tune-range="${esc(p.id)}" aria-label="Valor de ${esc(p.title)}"><input type="number" min="${r.min}" max="${r.max}" value="${esc(v)}" data-tune-val="${esc(p.id)}" data-default="${esc(v)}" aria-label="Valor personalizado"><small>${esc(r.unit || '')} · recomendado ${esc(v)}</small></span>`;
    };
    const item = p => `<div class="tune ${p.status} ${p.managed ? 'managed' : ''}" data-tune-row="${esc(p.id)}" data-status="${p.status}" data-managed="${p.managed ? 1 : 0}" data-profiles="${esc((p.profiles || []).join(' '))}" data-text="${esc((p.title + ' ' + p.detail + ' ' + (p.key || '')).toLowerCase())}"><input type="checkbox" data-tune="${esc(p.id)}" aria-label="Aplicar ${esc(p.title)}" ${p.status === 'todo' && p.op !== 'manual' ? '' : 'disabled'}><span class="tune-main"><strong>${esc(p.title)}</strong><small>${esc(p.detail)}</small>${editor(p)}</span><span class="tune-vals">${p.key ? `<code>${esc(p.key)}</code>` : ''}<span class="vals"><b>${esc(p.current ?? '—')}</b>${p.status === 'ok' ? '' : ` ${icon('arrow-right')} <b class="rec">${esc(p.recommended)}</b>`}</span></span><span class="row">${statusBadge(p)}${p.managed ? `<button class="button tiny" data-action="tuning-revert-one" data-id="${esc(p.id)}" title="Repõe o valor anterior">Reverter</button>` : ''}</span></div>`;
    return (!d.privileged ? H.notice('O painel não está a correr com privilégios de administrador, por isso só consegue mostrar os ajustes. Instala-o como serviço para os aplicar.', 'warning', 'lock') : '')
      + `<section class="panel tune-page"><div class="tune-head"><div class="tune-score ${tone}" data-w="${d.score ?? 0}" title="Ajustes ativos"><span data-tween>${d.score ?? '—'}</span></div><div class="stack"><div><h2>Otimização do servidor</h2><p class="muted">${todo.length ? `${todo.length} ${todo.length === 1 ? 'ajuste recomendado' : 'ajustes recomendados'} para este servidor` : 'Tudo ajustado: o servidor segue as boas práticas de desempenho e segurança.'}${applied.length ? ` · ${applied.length} aplicados pelo painel em <code>${esc(d.file)}</code>` : ''}</p></div>`
      + `<div class="tune-facts">${s.ram ? `<span>Memória <b>${fmt.bytes(s.ram)}</b></span>` : ''}${s.ram ? `<span>Swap <b>${s.swap ? fmt.bytes(s.swap) : 'nenhuma'}</b></span>` : ''}${s.cores ? `<span>Núcleos <b>${s.cores}</b></span>` : ''}${s.load != null ? `<span>Carga <b>${s.load}</b></span>` : ''}${s.disk_free ? `<span>Disco livre <b>${fmt.bytes(s.disk_free)}</b></span>` : ''}${s.kernel ? `<span>Kernel <b>${esc(s.kernel)}</b></span>` : ''}</div>`
      + `<div class="row wrap">${H.btn('Atualizar', 'tuning-refresh', 'refresh', 'sm')}${applied.length ? H.btn('Reverter tudo', 'tuning-revert', 'refresh', 'sm danger') : ''}</div></div></div>`
      + `<div class="profiles" role="group" aria-label="Perfis de utilização">${d.profiles.map(p => `<button type="button" class="profile" data-action="tune-profile" data-id="${esc(p.id)}" aria-pressed="false"><strong>${icon(p.icon)}${esc(p.title)}</strong><small>${esc(p.detail)}</small></button>`).join('')}</div>`
      + `<div class="tune-bar"><label class="search grow"><input type="search" placeholder="Procurar ajustes (swap, BBR, SSH, rede…)" data-tune-search aria-label="Procurar ajustes"></label><div class="button-group" role="group" aria-label="Filtro">${[['all', 'Todos'], ['todo', 'Recomendados'], ['ok', 'Ativos'], ['managed', 'Do painel']].map(([k, l], i) => `<button type="button" data-action="tune-filter" data-filter="${k}" aria-pressed="${i === 0}" class="${i === 0 ? 'active' : ''}">${l}</button>`).join('')}</div><button class="button sm" data-action="tune-select-all">Selecionar recomendados</button><button class="button sm" data-action="tune-select-none">Limpar</button></div>`
      + Object.entries(groups).map(([g, list]) => `<div class="tune-group" data-tune-group><h3>${esc(g)}</h3>${list.map(item).join('')}</div>`).join('')
      + `<div class="tune-empty" hidden>${H.empty('Nenhum ajuste corresponde', 'Muda o filtro ou a pesquisa.', 'search')}</div>`
      + `<div class="tune-sum"><span class="muted"><strong id="tune-count">0</strong> selecionados · os ajustes do kernel aplicam-se já, sem reiniciar, e podem ser revertidos individualmente</span>${H.btn('Aplicar selecionados', 'tuning-apply', 'check', 'primary', 'disabled')}</div></section>`;
  },
});

/* Interação local da página Ajustes: perfis, filtros, pesquisa e valores personalizados não precisam de ir ao servidor. */
const Tune = {
  rows: () => $$('[data-tune-row]'),
  selected: () => $$('[data-tune]:checked:not(:disabled)'),
  count() { const n = Tune.selected().length, b = $('[data-action="tuning-apply"]'); setText('#tune-count', n); if (b) b.disabled = !n; },
  filter() {
    const q = ($('[data-tune-search]')?.value || '').trim().toLowerCase(), f = $('[data-action="tune-filter"].active')?.dataset.filter || 'all';
    let shown = 0;
    Tune.rows().forEach(r => {
      const hit = (!q || r.dataset.text.includes(q)) && (f === 'all' || (f === 'managed' ? r.dataset.managed === '1' : r.dataset.status === f));
      r.hidden = !hit; if (hit) shown++;
    });
    $$('[data-tune-group]').forEach(g => g.hidden = !$$('[data-tune-row]:not([hidden])', g).length);
    const e = $('.tune-empty'); if (e) e.hidden = shown > 0;
  },
  values() {
    const out = {};
    Tune.selected().forEach(c => { const i = $(`[data-tune-val="${c.dataset.tune}"]`); if (i && i.value !== '' && i.value !== i.dataset.default) out[c.dataset.tune] = i.value; });
    return out;
  },
};
document.addEventListener('input', e => {
  const t = e.target;
  if (t.matches?.('[data-tune-search]')) Tune.filter();
  else if (t.matches?.('[data-tune-range]')) { const n = $(`[data-tune-val="${t.dataset.tuneRange}"]`); n.value = t.value; $(`[data-tune="${t.dataset.tuneRange}"]`).checked = true; Tune.count(); }
  else if (t.matches?.('[data-tune-val]')) { const r = $(`[data-tune-range="${t.dataset.tuneVal}"]`); if (r) r.value = t.value; $(`[data-tune="${t.dataset.tuneVal}"]`).checked = true; Tune.count(); }
});
document.addEventListener('change', e => { if (e.target.matches?.('[data-tune]')) { $$('[data-action="tune-profile"]').forEach(b => b.setAttribute('aria-pressed', 'false')); Tune.count(); } });
document.addEventListener('click', e => { const row = e.target.closest?.('[data-tune-row]'); if (row && !e.target.closest('input,button,a,[data-stop]')) { const c = $('[data-tune]:not(:disabled)', row); if (c) { c.checked = !c.checked; Tune.count(); } } });

const platformNote = h => h.os.id === 'windows' ? 'Servidor de desenvolvimento Windows: num Linux o inventário completo vem de lscpu, lsblk, dmidecode e lspci.' : '';
Object.assign(ACTIONS, {
  'hw-refresh': async () => { App.ctx.state.extra = await ServerLoad.hardware(true); App.rerender(); },
  'hw-export': () => { const h = App.ctx.state.extra; downloadFile(JSON.stringify(h, null, 2), `xdc-hardware-${h.os.hostname}.json`, 'application/json'); UI.toast('Inventário exportado.', { type: 'success' }); },
  'tuning-apply': () => {
    const ids = Tune.selected().map(c => c.dataset.tune), plan = App.ctx.state.extra.plan.filter(p => ids.includes(p.id)), values = Tune.values();
    if (!ids.length) { UI.toast('Seleciona pelo menos um ajuste.', { type: 'warning' }); return; }
    operation({ title: `Aplicar ${ids.length} ${ids.length === 1 ? 'ajuste' : 'ajustes'}`, icon: 'settings', confirmLabel: 'Aplicar', message: 'Os ajustes do kernel são guardados num ficheiro gerido pelo painel e aplicados de imediato, sem reiniciar. Podes reverter cada um depois.', details: plan.map(p => `${esc(p.title)}: <code>${esc(p.current ?? '—')}</code> → <code>${esc(values[p.id] ?? p.recommended)}</code>${values[p.id] ? ' (personalizado)' : ''}`), request: () => post('/tuning/apply', { ids, values }) });
  },
  'tuning-refresh': async () => { App.ctx.state.extra = await api('/tuning', { force: true }); App.rerender(); UI.toast('Ajustes atualizados.', { type: 'success', duration: 1800 }); },
  'tuning-revert': () => operation({ title: 'Reverter ajustes', danger: true, icon: 'refresh', confirmLabel: 'Reverter', message: 'Remove o ficheiro de ajustes do painel e repõe os valores que o sistema tinha antes. Swap, NTP, journald, TRIM e o bloqueio da suspensão mantêm-se.', request: () => post('/tuning/revert') }),
  'tuning-revert-one': el => operation({ title: 'Reverter ajuste', danger: true, icon: 'refresh', confirmLabel: 'Reverter', message: 'O valor anterior é reposto agora e removido do ficheiro gerido pelo painel.', request: () => post('/tuning/revert', { ids: [el.dataset.id] }) }),
  'tune-profile': el => {
    const pressed = el.getAttribute('aria-pressed') !== 'true';
    $$('[data-action="tune-profile"]').forEach(b => b.setAttribute('aria-pressed', 'false'));
    $$('[data-tune]:not(:disabled)').forEach(c => c.checked = false);
    if (pressed) { el.setAttribute('aria-pressed', 'true'); const p = App.ctx.state.extra.profiles.find(x => x.id === el.dataset.id); p.ids.forEach(id => { const c = $(`[data-tune="${id}"]:not(:disabled)`); if (c) c.checked = true; }); }
    Tune.count();
    const n = Tune.selected().length; if (pressed) UI.toast(n ? `${n} ajustes do perfil «${el.querySelector('strong').textContent}» selecionados.` : 'Este perfil já está todo aplicado.', { type: n ? 'info' : 'success', duration: 2200 });
  },
  'tune-filter': el => { $$('[data-action="tune-filter"]').forEach(b => { const on = b === el; b.classList.toggle('active', on); b.setAttribute('aria-pressed', on); }); Tune.filter(); },
  'tune-select-all': () => { $$('[data-tune]:not(:disabled)').forEach(c => c.checked = !c.closest('[hidden]')); Tune.count(); },
  'tune-select-none': () => { $$('[data-tune]').forEach(c => c.checked = false); $$('[data-action="tune-profile"]').forEach(b => b.setAttribute('aria-pressed', 'false')); Tune.count(); },});
