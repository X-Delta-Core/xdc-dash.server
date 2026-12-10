/* XDC Keel - (c) 2026 X Delta Core - XDC-SIG:cd1577459a6b3da3 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server */
'use strict';
/* Segurança e disponibilidade por projeto:
   - separador «Segurança» em cada projeto: pontuação e lista de verificações (HTTPS, cabeçalhos, certificado, ficheiros expostos,
     cookies, dependências vulneráveis, permissões, monitorização), recalculada a pedido e guardada em cache;
   - painel «Disponibilidade» no Resumo: estado do monitor do projeto, latência, histórico, pausar/editar;
   - resumo da segurança de todos os projetos no fundo do separador. */

const AUDIT_TONE = { ok: ['ok', 'Em ordem', 'check-circle'], warn: ['warn', 'A melhorar', 'warning'], bad: ['bad', 'Grave', 'x-circle'], na: ['mute', 'Indisponível', 'minus'] };
const auditText = t => esc(t || '').replace(/`([^`]+)`/g, '<code>$1</code>');
const auditTone = score => score == null ? 'mute' : score >= 80 ? 'ok' : score >= 60 ? 'warn' : 'bad';

SITE_TABS.splice(Math.max(0, SITE_TABS.findIndex(t => t[0] === 'definicoes')), 0, ['seguranca', 'Segurança', 'shield']);

const SiteSecurity = {
  items(items) {
    const groups = [...new Set(items.map(i => i.group))];
    const order = { bad: 0, warn: 1, ok: 2, na: 3 };
    return groups.map(g => `<section class="panel"><div class="panel-head"><div><h2>${esc(g)}</h2></div></div><div class="panel-body audit-list">`
      + items.filter(i => i.group === g).sort((a, b) => order[a.status] - order[b.status]).map(i => {
        const [tone, label, ico] = AUDIT_TONE[i.status] || AUDIT_TONE.na;
        return `<div class="audit-item ${tone}"><span class="audit-ico ${tone}">${icon(ico)}</span><div class="grow2"><div class="row wrap"><strong>${esc(i.title)}</strong>${badge(tone, label)}</div><p class="muted">${auditText(i.detail)}</p>${i.fix ? `<p class="audit-fix"><span>Como corrigir:</span> ${auditText(i.fix)}</p>` : ''}</div></div>`;
      }).join('') + '</div></section>').join('');
  },
  async overview(current) {
    const all = await api('/security/sites', { force: true }).catch(() => null);
    if (!all || all.sites.length < 2) return '';
    const rows = all.sites.map(r => `<a class="audit-site ${r.id === current ? 'active' : ''}" href="#sites/${esc(r.id)}?tab=seguranca"><span class="audit-grade ${auditTone(r.score)}">${esc(r.grade || '—')}</span><span class="grow2"><strong>${esc(r.name)}</strong><small class="muted">${r.at ? `${r.score}/100 · analisado ${fmt.ago(r.at)}` : r.deployed ? 'ainda não analisado' : 'por publicar'}${r.worst?.length ? ' · ' + esc(r.worst.join(', ')) : ''}</small></span>${icon('chevron')}</a>`).join('');
    return `<section class="panel"><div class="panel-head"><div><h2>Todos os projetos</h2><p>${all.average != null ? `Média: <strong>${all.average}/100</strong>. ` : ''}Pontuação da última análise de cada projeto.</p></div></div><div class="panel-body audit-sites">${rows}</div></section>`;
  },
};

SiteTabs.seguranca = async (s, data, ctx) => {
  const r = await api(`/sites/${encodeURIComponent(s.id)}/security`, { force: true });
  const a = r.audit;
  ctx.state.auditRunning = r.running;
  const run = H.btn(r.running ? 'A analisar…' : a ? 'Analisar de novo' : 'Analisar agora', 'site-audit', 'refresh', 'primary sm', `data-id="${esc(s.id)}" ${r.running ? 'disabled' : ''}`);
  const intro = `<section class="panel"><div class="panel-head"><div><h2>Segurança do projeto</h2><p>HTTPS, cabeçalhos de segurança, certificado, ficheiros expostos, cookies, dependências com vulnerabilidades conhecidas, permissões e monitorização. ${r.url ? `Endereço analisado: <code>${esc(r.url)}</code>.` : 'Sem endereço público: só as verificações no servidor.'}</p></div>${run}</div>`
    + (r.running ? `<div class="panel-body">${H.notice('A análise está a correr (pode demorar até 2 minutos quando verifica as dependências). A página atualiza sozinha.', '', 'clock')}</div>` : '')
    + (!r.linux ? `<div class="panel-body">${H.notice('Neste computador as verificações no servidor (dependências, permissões) aparecem como indisponíveis: só funcionam no servidor Linux.', '', 'info')}</div>` : '')
    + '</section>';
  if (!a) return intro + (r.running ? '' : `<section class="panel">${H.empty('Ainda sem análise', 'Carrega em «Analisar agora». O painel visita o endereço público como um visitante e verifica a release no servidor; nada é alterado.', 'shield', H.btn('Analisar agora', 'site-audit', 'shield-check', 'primary', `data-id="${esc(s.id)}"`))}</section>`) + await SiteSecurity.overview(s.id);
  const tone = auditTone(a.score);
  return intro + AppUI.stats([
    ['Pontuação', a.score != null ? `${a.score}/100` : '—', `nota ${esc(a.grade)} · ${fmt.ago(a.at)}`, 'shield', tone],
    ['Graves', String(a.counts.bad), 'a corrigir primeiro', 'x-circle', a.counts.bad ? 'bad' : 'ok'],
    ['A melhorar', String(a.counts.warn), 'recomendado', 'warning', a.counts.warn ? 'warn' : 'ok'],
    ['Em ordem', String(a.counts.ok), a.counts.na ? `${a.counts.na} indisponível(eis)` : 'verificações cumpridas', 'check-circle', 'ok'],
  ]) + SiteSecurity.items(a.items) + await SiteSecurity.overview(s.id);
};

/* ---------------- disponibilidade no Resumo ---------------- */
const SiteHealth = {
  events(history) {
    const out = [];
    for (let i = 1; i < history.length; i++) if (history[i][1] !== history[i - 1][1]) out.push(history[i]);
    return out.slice(-6).reverse();
  },
  monitor(s, m) {
    const state = m.enabled === false ? ['mute', 'Em pausa'] : m.up == null ? ['info', 'A verificar…'] : m.up ? ['ok', ({ 'Desligado no painel': 'Desligado de propósito', 'Offline no painel': 'Offline de propósito', 'Em desenvolvimento no painel': 'Em desenvolvimento' })[m.detail] || 'Online'] : ['bad', 'Em baixo'];
    const lat = m.history.map(h => h[2]), times = m.history.map(h => h[0]);
    const strip = m.history.length ? `<span class="spark" role="img" aria-label="Últimas verificações">${m.history.slice(-40).map(p => `<i class="${p[1] ? 'up' : 'down'}"></i>`).join('')}</span>` : '';
    const ev = SiteHealth.events(m.history);
    const attrs = `data-id="${esc(s.id)}" data-mid="${esc(m.id)}"`;
    return `<div class="stack health-mon"><div class="mon ${m.enabled === false ? '' : m.up === false ? 'down' : m.up ? 'up' : ''}"><span class="mon-dot" aria-hidden="true"></span><div class="grow2"><strong>${esc(m.name)}</strong><small class="mono muted truncate">${esc(m.target)}</small></div>${strip}<div class="mon-stats"><strong>${badge(state[0], state[1])}</strong><small class="muted">${m.uptime != null ? m.uptime + '% · ' : ''}${m.latency != null ? m.latency + ' ms' : ''}${m.since ? ' · desde ' + fmt.ago(m.since) : ''}</small></div>`
      + `<span class="row-actions"><button class="icon-button" data-action="site-health-check" ${attrs} aria-label="Verificar agora" title="Verificar agora">${icon('refresh')}</button><button class="icon-button" data-action="site-health-toggle" ${attrs} data-on="${m.enabled === false ? '1' : ''}" aria-label="${m.enabled === false ? 'Retomar' : 'Pausar'}" title="${m.enabled === false ? 'Retomar' : 'Pausar'}">${icon(m.enabled === false ? 'play' : 'pause')}</button><button class="icon-button" data-action="site-health-edit" ${attrs} aria-label="Editar" title="Editar">${icon('edit')}</button><button class="icon-button danger" data-action="site-health-del" ${attrs} data-name="${esc(m.name)}" aria-label="Apagar" title="Apagar">${icon('trash')}</button></span></div>`
      + (lat.length > 1 ? `<div class="chart-box">${Chart.lines([{ vals: lat, cls: 'k2', area: true, name: 'Latência' }], { h: 120, cls: 'h-140', label: 'Latência', unit: 'ms', axis: true, times })}</div>` : '')
      + (ev.length ? `<div class="health-events">${ev.map(e => `<span>${badge(e[1] ? 'ok' : 'bad', e[1] ? 'Voltou' : 'Caiu')} <small class="muted">${fmt.ago(e[0])}</small></span>`).join('')}</div>` : '')
      + (m.detail && m.up === false ? `<small class="muted">Última resposta: ${esc(m.detail)}</small>` : '')
      + '</div>';
  },
  async panel(s) {
    const h = await api(`/sites/${encodeURIComponent(s.id)}/health`, { force: true }).catch(() => null);
    const internal = s.access === 'internal';
    if (!h || (!h.url && !h.monitors.length && !h.missing.length)) return '';
    App.siteHealth = h;
    const label = t => (h.url ? t.replace(h.url, '') : t) || '/';
    const create = h.missing.length ? H.btn(h.monitors.length ? 'Vigiar também ' + (h.missing.length === 1 ? label(h.missing[0]) : `${h.missing.length} endereços`) : 'Vigiar este projeto', 'site-health-create', 'activity', h.monitors.length ? 'sm' : 'primary sm', `data-id="${esc(s.id)}"`) : '';
    const body = h.monitors.length ? `<div class="panel-body stack">${h.monitors.map(m => SiteHealth.monitor(s, m)).join('')}</div>`
      : `<div class="panel-body">${H.empty('Sem monitorização', h.deployed ? (internal ? 'Ninguém é avisado se este serviço deixar de responder. O painel pode verificá-lo no próprio servidor a cada 2 minutos e avisar por email ou Telegram.' : 'Ninguém é avisado se este site deixar de responder. O painel pode verificá-lo a cada 2 minutos e avisar por email ou Telegram.') : 'O monitor é criado sozinho na primeira publicação.', 'activity')}</div>`;
    const about = internal ? 'Verificação automática no próprio servidor (o projeto não tem endereço público). Avisos em Definições → Alertas.'
      : 'Verificação automática do endereço público. Avisos em Definições → Alertas; um site desligado no painel não conta como falha.';
    return `<section class="panel site-health"><div class="panel-head"><div><h2>Disponibilidade</h2><p>${about}</p></div>${create}</div>${body}</section>`;
  },
};

const _siteResumo = SiteTabs.resumo;
SiteTabs.resumo = async (s, data, ctx) => {
  const project = encodeURIComponent(s.id);
  const [html, health, security, backups] = await Promise.all([
    _siteResumo(s, data, ctx),
    SiteHealth.panel(s).catch(() => ''),
    api(`/sites/${project}/security`).catch(() => null),
    api('/backup/center').catch(() => null),
  ]);
  const certificate = security?.audit?.items?.find(i => i.id === 'cert');
  const latestBackup = (backups?.tasks || [])
    .filter(task => task.include?.sites)
    .reduce((latest, task) => Math.max(latest, Number(task.state?.last_ok) || 0), 0);
  const securityLabel = certificate ? esc(certificate.detail) : 'Sem verificação registada';
  const backupLabel = latestBackup ? esc(fmt.ago(latestBackup)) : backups ? 'Sem cópia registada' : 'Estado indisponível';
  const operations = `<section class="panel pad stack"><div class="row wrap"><h2>Operação do projeto</h2><a class="button sm" href="#settings/vigil">${icon('eye')} Diagnóstico Vigil</a></div>
    <div class="kv-list">
      <div><span>Última publicação</span><strong>${s.deployed_at ? esc(fmt.ago(s.deployed_at)) : 'Por publicar'}</strong></div>
      <div><span>Certificado · última auditoria</span><a class="section-link" href="#sites/${project}?tab=seguranca">${securityLabel}</a></div>
      <div><span>Última cópia geral de sites</span><a class="section-link" href="#backups">${backupLabel}</a></div>
    </div></section>`;
  return operations + html + health;
};

const _sitesMount = Pages.sites.mount;
Pages.sites.mount = (ctx, root) => {
  _sitesMount(ctx, root);
  if (ctx.id && ctx.state.tab === 'seguranca' && ctx.state.auditRunning) {
    const hash = location.hash;
    setTimeout(() => { if (location.hash === hash) App.rerender(); }, 2500);
  }
};

const siteHealthMonitor = el => (App.siteHealth?.monitors || []).find(m => m.id === el.dataset.mid);
const siteHealthPatch = (el, body) => patch(`/sites/${encodeURIComponent(el.dataset.id)}/health/${el.dataset.mid}`, body);

Object.assign(ACTIONS, {
  'site-audit': async el => {
    el.disabled = true;
    try { await post(`/sites/${encodeURIComponent(el.dataset.id)}/security`); UI.toast('Análise de segurança iniciada.', { type: 'success' }); }
    finally { App.rerender(); }
  },
  'site-health-create': async el => {
    const r = await post(`/sites/${encodeURIComponent(el.dataset.id)}/health`);
    UI.toast(r.created ? `${r.created} monitor(es) criado(s). A primeira verificação é dentro de um minuto.` : 'Já havia monitores para estes endereços.', { type: 'success' });
    App.rerender();
  },
  'site-health-toggle': async el => {
    await siteHealthPatch(el, { enabled: !!el.dataset.on });
    UI.toast(el.dataset.on ? 'Monitor retomado.' : 'Monitor em pausa: sem verificações nem alertas.', { type: 'success' });
    App.rerender();
  },
  'site-health-check': async el => {
    const r = await post(`/sites/${encodeURIComponent(el.dataset.id)}/health/${el.dataset.mid}/check`);
    UI.toast(r.ok ? `Online · ${r.latency} ms${r.detail ? ' · ' + r.detail : ''}` : `Sem resposta: ${r.detail}`, { type: r.ok ? 'success' : 'error' });
  },
  'site-health-edit': el => {
    const m = siteHealthMonitor(el); if (!m) return;
    UI.form({
      title: 'Editar monitor', icon: 'activity', submitLabel: 'Guardar', values: { name: m.name, target: m.target, interval: m.interval, enabled: m.enabled !== false },
      fields: [
        { name: 'name', label: 'Nome', required: true, maxlength: 80, wide: true },
        { name: 'target', label: 'Endereço', required: true, wide: true, mono: true, help: 'Um endereço deste projeto, por exemplo o caminho de saúde da API (/health).' },
        { name: 'interval', label: 'Verificar de (minutos)', type: 'number', min: 1, max: 60 },
        { name: 'enabled', label: 'Monitor ativo', type: 'switch', wide: true },
      ],
      async onSubmit(v) { await siteHealthPatch(el, { name: v.name, target: v.target, interval: Number(v.interval) || 2, enabled: !!v.enabled }); UI.toast('Monitor guardado.', { type: 'success' }); App.rerender(); },
    });
  },
  'site-health-del': el => operation({ title: 'Apagar monitor', danger: true, icon: 'trash', confirmLabel: 'Apagar', message: `<strong>${esc(el.dataset.name)}</strong> deixa de ser vigiado. As publicações seguintes não o voltam a criar.`, request: () => api(`/sites/${encodeURIComponent(el.dataset.id)}/health/${el.dataset.mid}`, { method: 'DELETE' }), success: 'Monitor apagado.' }),
});
