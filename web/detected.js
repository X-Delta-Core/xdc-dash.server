/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:2a1a4eb9c681e264 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* O que já existe no servidor (aplicações em Docker, proxies, domínios e certificados), o catálogo de containers
   e as ações de eliminar. Carregado depois das páginas: as páginas chamam estes blocos ao desenhar. */

RUNTIMES.app = ['Aplicação completa', 'layers', 'Frontend e backend (React, Node, ASP.NET…) no mesmo endereço.'];

const APP_STATE = { running: ['ok', 'Em execução'], partial: ['warn', 'Parcial'], stopped: ['bad', 'Parada'] };
const APP_ROLE = { app: ['rocket', 'Aplicação'], proxy: ['route', 'Proxy'], database: ['database', 'Base de dados'], tool: ['settings', 'Ferramenta'] };
const domainLink = d => `<a class="section-link mono" href="${d.tls ? 'https' : 'http'}://${esc(d.domain)}" target="_blank" rel="noopener">${esc(d.domain)} ${icon('external')}</a>`;
const adminUrl = p => { const host = p.admin && (['0.0.0.0', '::', '127.0.0.1'].includes(p.admin.ip) ? location.hostname : p.admin.ip); return p.admin ? `http://${host}:${p.admin.port}` : ''; };
const iconButton = (action, ico, label, attrs, tone = '') => `<button type="button" class="icon-button ${tone}" data-action="${action}" ${attrs} title="${esc(label)}" aria-label="${esc(label)}">${icon(ico)}</button>`;

const DNS_STATE = { here: ['ok', 'Aponta para aqui'], cloudflare: ['info', 'Via Cloudflare'], lan: ['info', 'Rede local'], elsewhere: ['warn', 'Aponta para outro IP'], missing: ['bad', 'Sem registo DNS'], unknown: ['mute', 'Não verificado'] };
const dnsBadge = r => { if (!r) return badge('mute', 'A verificar…'); const [tone, label] = DNS_STATE[r.status] || DNS_STATE.unknown; return `${badge(tone, label)}${r.answers.length ? `<small class="mono">${esc(r.answers.slice(0, 2).join(', '))}</small>` : ''}`; };
const Dns = {
  known: {}, busy: false,
  paint() { $$('[data-dns]').forEach(el => { const r = Dns.known[el.dataset.dns]; if (r) el.innerHTML = dnsBadge(r); }); },
  async check(domains, force = false) {
    Dns.paint();
    const wanted = [...new Set(domains)].filter(d => force || !Dns.known[d]).slice(0, 80);
    if (!wanted.length || Dns.busy) return;
    Dns.busy = true;
    try { Object.assign(Dns.known, (await api('/dns/check', { method: 'POST', timeout: 60000, body: JSON.stringify({ domains: wanted }) })).results); } catch { wanted.forEach(d => { Dns.known[d] = { status: 'unknown', answers: [] }; }); }
    Dns.busy = false; Dns.paint();
  },
};

async function routeDialog(preset = {}) {
  const h = UI.dialog({ title: 'Encaminhar domínio', eyebrow: 'Domínios e SSL', icon: 'route', size: 'lg', body: H.skeleton(), footer: `<button type="button" class="button" data-close>Cancelar</button><button type="button" class="button primary" data-go>${icon('check')}Encaminhar</button>` });
  let o;
  try { o = await api('/routes/options', { force: true }); } catch (e) { h.setBody(H.notice(esc(e.message), 'danger')); return; }
  const usable = o.engines.filter(x => x.available);
  if (!usable.length) {
    h.setBody(H.notice(o.npm.detected ? 'Há um Nginx Proxy Manager neste servidor. Liga a conta dele para o painel poder criar domínios.' : 'Não há nenhum proxy disponível. Instala o Nginx em Serviços → Catálogo.', 'warning') + (o.npm.detected ? H.btn('Ligar Nginx Proxy Manager', 'npm-connect', 'key', 'primary') : '<a class="button primary" href="#services" data-close>Abrir o catálogo</a>'));
    $('[data-go]', h.el).disabled = true;
    h.el.addEventListener('click', e => { if (e.target.closest('[data-action="npm-connect"]')) h.close(); });
    return;
  }
  const option = (v, label, selected) => `<option value="${esc(v)}" ${selected ? 'selected' : ''}>${esc(label)}</option>`;
  const apps = o.apps.flatMap(a => a.ports.map(port => ({ value: `${a.container}|${port}`, label: `${a.container} · porta ${port}`, container: a.container })));
  const wanted = preset.app ? o.apps.find(a => a.app === preset.app) : null;
  h.setBody(`<form class="form-grid" data-route><label class="field wide">Domínio<input name="domain" class="mono" required placeholder="loja.exemplo.com" autocomplete="off"></label>`
    + `<label class="field">Proxy<select name="engine">${usable.map((x, i) => option(x.id, x.name, !i)).join('')}</select></label>`
    + `<label class="field">Enviar para<select name="target">${[['container', 'Uma aplicação (container)'], ['port', 'Uma porta do servidor'], ['folder', 'Uma pasta com um site'], ['redirect', 'Outro endereço (redirecionar)']].map(([v, l]) => option(v, l, v === (apps.length ? 'container' : 'port'))).join('')}</select></label>`
    + `<label class="field wide" data-for="container">Aplicação<select name="app">${apps.map(a => option(a.value, a.label, wanted && a.container === wanted.container)).join('') || option('', 'Nenhum container com portas')}</select></label>`
    + `<label class="field wide" data-for="port">Porta<input name="port" type="number" min="1" max="65535" class="mono" placeholder="3000"></label>`
    + `<label class="field wide" data-for="folder">Pasta<input name="path" class="mono" placeholder="/srv/xdc/www/loja"><span class="help">Só o Nginx do sistema serve pastas.</span></label>`
    + `<label class="field wide" data-for="redirect">Endereço de destino<input name="url" class="mono" placeholder="https://exemplo.com"></label>`
    + `<label class="check field wide"><span class="switch"><input type="checkbox" name="https" checked><span></span></span><span>Pedir certificado HTTPS (Let’s Encrypt)</span></label>`
    + `<label class="field wide" data-https>Email para o certificado<input name="email" type="email" value="${esc(o.email)}" placeholder="admin@exemplo.com"></label></form>`
    + H.notice(`No fornecedor do domínio cria um registo <strong>A</strong> para <code>${esc(o.server_ips.join(', ') || 'o IP público do servidor')}</code>.${o.lan_ip ? ` Se o servidor está atrás de um router, encaminha as portas 80 e 443 para <code>${esc(o.lan_ip)}</code>.` : ''}`, '', 'globe') + '<div data-result></div>');
  const form = $('[data-route]', h.el);
  const sync = () => { const t = form.elements.target.value; $$('[data-for]', form).forEach(x => x.hidden = x.dataset.for !== t); $('[data-https]', form).hidden = !form.elements.https.checked; };
  form.addEventListener('change', sync); sync();
  form.addEventListener('submit', e => { e.preventDefault(); $('[data-go]', h.el).click(); });
  $('[data-go]', h.el).onclick = async () => {
    const f = form.elements, target = f.target.value, [container, appPort] = (f.app.value || '|').split('|');
    const body = { domain: f.domain.value.trim(), engine: f.engine.value, target, container: target === 'container' ? container : '', port: Number(target === 'container' ? appPort : f.port.value) || null, path: f.path.value.trim(), url: f.url.value.trim(), https: f.https.checked, email: f.email.value.trim() };
    const button = $('[data-go]', h.el); button.disabled = true;
    try { const r = await post('/routes', body); h.close(); Jobs.track(r.job_id, 'Encaminhar ' + body.domain); setTimeout(() => Jobs.open(r.job_id), 200); App.refreshSoon(); }
    catch (err) { $('[data-result]', h.el).innerHTML = H.notice(esc(err.message), 'danger'); button.disabled = false; }
  };
}

const Detected = {
  appHref: a => '#sites/app~' + encodeURIComponent(a.id),
  appActions(a, size = '') {
    const leftovers = a.containers.filter(c => c.leftover).length, id = `data-name="${esc(a.id)}"`;
    return (a.state !== 'running' ? H.btn('Iniciar', 'app-op', 'play', `${size} primary`, `${id} data-op="start"`) : H.btn('Reiniciar', 'app-op', 'refresh', size, `${id} data-op="restart"`))
      + (a.running ? H.btn('Parar', 'app-op', 'stop', size, `${id} data-op="stop"`) : '')
      + (leftovers ? H.btn(`Limpar ${leftovers} antigo${leftovers > 1 ? 's' : ''}`, 'app-op', 'sparkles', size, `${id} data-op="clean"`) : '')
      + ((a.role === 'app' || a.role === 'tool') && a.running ? H.btn('Domínio', 'route-new', 'globe', size, id) : '')
      + (a.role === 'app' && a.kind === 'compose' && !a.managed ? H.btn('Ligar ao Git', 'linked-connect', 'git', `${size} primary`, id) : '');
  },
  /* no cartão só há lugar para uma ação principal e «Gerir»; o resto fica em ícones */
  cardActions(a) {
    const id = `data-name="${esc(a.id)}"`, leftovers = a.containers.filter(c => c.leftover).length;
    const git = a.role === 'app' && a.kind === 'compose' && !a.managed, stopped = a.state !== 'running';
    const main = stopped ? H.btn('Iniciar', 'app-op', 'play', 'sm primary', `${id} data-op="start"`) : git ? H.btn('Ligar ao Git', 'linked-connect', 'git', 'sm primary', id) : H.btn('Reiniciar', 'app-op', 'refresh', 'sm', `${id} data-op="restart"`);
    return {
      actions: main + `<a class="button sm" href="${Detected.appHref(a)}">${icon('settings')}Gerir</a>`,
      tools: (git && !stopped ? iconButton('app-op', 'refresh', 'Reiniciar', `${id} data-op="restart"`) : '')
        + (git && stopped ? iconButton('linked-connect', 'git', 'Ligar ao Git', id) : '')
        + (a.running ? iconButton('app-op', 'stop', 'Parar', `${id} data-op="stop"`) : '')
        + ((a.role === 'app' || a.role === 'tool') && a.running ? iconButton('route-new', 'globe', 'Domínio', id) : '')
        + (leftovers ? iconButton('app-op', 'sparkles', `Limpar ${leftovers} antigo${leftovers > 1 ? 's' : ''}`, `${id} data-op="clean"`) : '')
        + iconButton('app-op', 'trash', 'Eliminar ' + a.name, `${id} data-op="remove"`, 'danger'),
    };
  },
  apps(apps = [], services = []) {
    if (!apps.length && !services.length) return '';
    const card = a => {
      const [tone, label] = APP_STATE[a.state], [ico, kind] = APP_ROLE[a.role], domain = a.domains[0], shown = a.containers.slice(0, 3);
      return AppUI.card({
        tone, status: `${label} ${a.running}/${a.total}`, ico, name: a.name, href: Detected.appHref(a), url: domain ? `${domain.tls ? 'https' : 'http'}://${domain.domain}` : '', urlLabel: domain?.domain || 'Sem domínio associado',
        body: `<ul class="app-containers">${shown.map(c => `<li><a href="#containers/${esc(c.id)}"><span class="sdot ${c.state === 'running' ? '' : 'mute'}"></span><span class="truncate" translate="no">${esc(c.name)}</span><small>${esc(c.tech)}${c.leftover ? ' · versão antiga' : c.health === 'unhealthy' ? ' · com falhas' : ''}</small></a></li>`).join('')}</ul>${a.containers.length > shown.length ? `<a class="app-more" href="${Detected.appHref(a)}">+ ${a.containers.length - shown.length} containers</a>` : ''}`,
        tags: `<span class="badge plain">${kind}</span>${a.tech.slice(0, 3).map(t => `<span class="badge plain">${esc(t)}</span>`).join('')}`,
        ...Detected.cardActions(a),
      });
    };
    // só aplicações (Node, .NET, Python): serviços de manutenção do sistema (ex.: um vigia do Wi-Fi) ficam em Serviços, não entre os sites
    const ownApps = services.filter(s => s.tech !== 'Serviço');
    const units = ownApps.length ? `<section class="panel"><div class="panel-head"><div><h2>Aplicações fora do painel (systemd)</h2><p>Arrancam diretamente no sistema e não foram criadas aqui. Geres o arranque em Serviços.</p></div></div><div class="panel-body stack">${ownApps.map(s => `<div class="row"><span class="sdot ${s.active === 'active' ? '' : s.active === 'failed' ? 'bad' : 'mute'}"></span><div class="grow2"><strong class="mono">${esc(s.name)}</strong><small class="muted"> ${esc(s.tech)} · ${esc(s.description || s.working_dir || '')}</small></div><a class="button tiny" href="#services">Gerir</a></div>`).join('')}</div></section>` : '';
    return (apps.length ? AppUI.heading('Já a funcionar neste servidor', 'Detetado no Docker, mesmo sem ter sido criado pelo painel.', apps.length) + `<div class="app-grid">${apps.map(card).join('')}</div>` : '') + units;
  },
  domains(domains = [], proxies = [], errors = [], npm = null, hosts = null) {
    if (!domains.length && !proxies.length) return '';
    const card = p => `<article class="proxy-card">${H.tile('route', p.running ? 'ok' : 'mute', 'sm')}<div class="grow2"><strong>${esc(p.label)}</strong><small>${p.kind === 'container' ? 'container ' + esc(p.name) : p.kind === 'labels' ? 'etiquetas do Docker' : 'instalado no sistema'}${p.running ? '' : ' · parado'}</small></div>${p.label === 'Nginx Proxy Manager' && npm ? (npm.connected ? badge('ok', 'Ligado') + H.btn('Desligar', 'npm-disconnect', 'close', 'sm') : H.btn('Ligar conta', 'npm-connect', 'key', 'sm primary')) : ''}${p.admin ? `<a class="button sm" href="${esc(adminUrl(p))}" target="_blank" rel="noopener">${icon('external')}Abrir gestão</a>` : ''}</article>`;
    const managed = npm?.connected && hosts ? `<section class="panel"><div class="panel-head"><div><h2>Gerido no Nginx Proxy Manager</h2><p>Alterações feitas aqui aparecem também na gestão do proxy.</p></div><span class="count">${hosts.length}</span></div>${hosts.length ? UI.table({ id: 'npm-hosts', rows: hosts, footer: false, searchKeys: h => [h.domains.join(' '), h.target], columns: [
      { key: 'domains', label: 'Domínio', sort: h => h.domains[0], render: h => h.domains.map(name => domainLink({ domain: name, tls: h.https })).join('<br>') },
      { key: 'target', label: 'Aponta para', render: h => `<span class="badge plain">${h.kind === 'redirect' ? 'Redireciona' : 'Aplicação'}</span> <span class="mono break">${esc(h.target)}</span>` },
      { key: 'https', label: 'SSL', render: h => h.https ? badge('ok', h.forced ? 'HTTPS obrigatório' : 'HTTPS') : badge('mute', 'Sem HTTPS') },
      { key: 'enabled', label: 'Estado', render: h => badge(h.enabled ? 'ok' : 'mute', h.enabled ? 'Ativo' : 'Desligado') },
      { label: '', sort: false, align: 'right', render: h => { const at = `data-id="${h.id}" data-kind="${h.kind}" data-name="${esc(h.domains[0] || '')}"`; return `<div class="row-actions">${iconButton('npm-op', h.enabled ? 'stop' : 'play', h.enabled ? 'Desligar' : 'Ligar', `${at} data-op="${h.enabled ? 'disable' : 'enable'}"`)}${iconButton('npm-op', 'trash', 'Remover', `${at} data-op="delete"`, 'danger')}</div>`; } },
    ] }) : `<div class="panel-body">${H.empty('Sem domínios', 'Usa «Encaminhar domínio» para criar o primeiro.', 'globe')}</div>`}</section>` : '';
    return `<section class="panel"><div class="panel-head wrap"><div><h2>Domínios a funcionar neste servidor</h2><p>Lidos diretamente da configuração dos proxies: destino, pasta, DNS e certificado.</p></div><div class="row wrap">${H.btn('Verificar DNS', 'dns-refresh', 'refresh', 'sm')}${H.btn('Encaminhar domínio', 'route-new', 'plus', 'primary sm')}</div></div><div class="panel-body stack"><div class="proxy-grid">${proxies.map(card).join('')}</div>${errors.map(e => H.notice(esc(e), 'warning')).join('')}</div>`
      + (domains.length ? UI.table({ id: 'detected-domains', rows: domains, footer: false, searchKeys: d => [d.domain, d.target, d.container, d.folder, d.proxy.name], columns: [
        { key: 'domain', label: 'Domínio', render: d => `${domainLink(d)}${d.aliases.length ? `<small class="mono">${esc(d.aliases.join(', '))}</small>` : ''}` },
        { key: 'target', label: 'Aponta para', render: d => `<span class="mono break">${esc(d.target || d.redirect || d.root || '—')}</span>${d.container ? `<small>container <b translate="no">${esc(d.container)}</b></small>` : ''}` },
        { key: 'folder', label: 'Pasta no servidor', render: d => d.folder ? `<span class="mono break" translate="no">${esc(d.folder)}</span>` : '<span class="faint">—</span>' },
        { label: 'DNS', sort: false, render: d => `<span data-dns="${esc(d.domain)}">${dnsBadge(Dns.known[d.domain])}</span>` },
        { key: 'proxy', label: 'Servido por', sort: false, render: d => `<span class="badge plain">${esc(d.proxy.label)}</span>` },
        { key: 'tls', label: 'SSL', sort: d => d.certificate?.days ?? -1, render: d => d.certificate ? `${badge(d.certificate.days < 0 ? 'bad' : d.certificate.days < 21 ? 'warn' : 'ok', d.certificate.days < 0 ? 'Expirado' : d.certificate.days + ' dias')}<small>${esc(d.certificate.self_signed ? 'autoassinado' : d.certificate.issuer)}</small>` : d.tls ? badge('info', 'HTTPS') : badge('mute', 'Sem HTTPS') },
      ] }) : `<div class="panel-body">${H.empty('Sem domínios no proxy', 'O proxy foi encontrado mas ainda não serve nenhum domínio.', 'globe')}</div>`)
      + '</section>' + managed;
  },
  /* cartões do catálogo de pacotes do sistema, com estado real e operação em curso */
  packages(catalog, info, privileged) {
    const state = info.packages || {};
    return (info.web_ports_taken ? H.notice(`As portas 80/443 pertencem a <code>${esc(info.web_ports_taken)}</code> (um proxy já em funcionamento). Não instales um segundo servidor web nessas portas.`, 'warning') : '')
      + `<div class="g-auto-l">${catalog.map(name => {
        const d = CATALOG[name] || [name, '', 'box'], p = state[name] || {}, job = p.job;
        const blocked = privileged ? '' : 'disabled title="Requer o painel instalado como serviço privilegiado em Linux"';
        const status = job ? badge('info', job.status === 'queued' ? 'Em fila' : job.action === 'remove' ? 'A remover…' : 'A instalar…') : p.installed ? badge('ok', 'Instalado') : '';
        const actions = job ? H.btn('Ver progresso', 'job', 'terminal', 'primary sm', `data-id="${esc(job.id)}"`) + `<span class="spinner" aria-hidden="true"></span>`
          : p.installed ? (p.packaged ? H.btn('Atualizar', 'install', 'refresh', 'sm', `data-name="${esc(name)}" ${blocked}`) : '<small class="muted">Instalado por outra via: o painel não o substitui.</small>') + (p.removable ? H.btn('Remover', 'package-remove', 'trash', 'sm danger', `data-name="${esc(name)}" ${blocked}`) : '')
            : p.supported === false ? '<small class="muted">Sem pacote para esta distribuição.</small>'
            : name === 'nginx' && info.web_ports_taken ? '<small class="muted">Não instalável aqui: as portas 80/443 já têm um proxy.</small>' : H.btn('Instalar', 'install', 'download', 'primary sm', `data-name="${esc(name)}" ${blocked}`);
        return `<section class="panel pad stack"><div class="row">${H.tile(d[2], job ? 'info' : p.installed ? 'ok' : 'mute', 'lg')}<div class="grow"><strong>${esc(d[0])}</strong><small class="muted"> ${esc(name)}</small></div>${status}</div><p class="muted">${d[1]}</p>${job ? '<div class="progress-line" role="progressbar" aria-label="Em curso"><i></i></div>' : ''}<div class="row wrap">${actions}</div></section>`;
      }).join('')}</div>`;
  },
  containerCatalog(data) {
    if (!data.docker) return `<section class="panel">${H.empty('Docker não detetado', 'Instala o Docker para usar este catálogo.', 'box', H.btn('Instalar Docker', 'install', 'download', 'primary', 'data-name="docker"'))}</section>`;
    const groups = [...new Set(data.items.map(i => i.category))];
    return groups.map(group => `<h2>${esc(group)}</h2><div class="g-auto-l">${data.items.filter(i => i.category === group).map(i => {
      const running = i.containers.filter(c => c.state === 'running').length;
      const status = i.job_id ? badge('info', 'A descarregar…') : i.containers.length ? badge(running ? 'ok' : 'warn', running ? 'Em execução' : 'Instalado, parado') : '';
      const actions = i.job_id ? H.btn('Ver progresso', 'job', 'terminal', 'primary sm', `data-id="${esc(i.job_id)}"`) + '<span class="spinner" aria-hidden="true"></span>'
        : (i.containers.length ? `<a class="button sm" href="#containers/${esc(i.containers[0].id)}">${icon('box')}Abrir ${esc(i.containers[0].name)}</a>` : '')
          + H.btn(i.containers.length ? 'Instalar outro' : 'Instalar', 'catalog-install', 'download', i.containers.length ? 'sm' : 'primary sm', `data-key="${esc(i.id)}" data-title="${esc(i.name)}" data-port="${i.port}" data-note="${esc(i.note)}" data-copies="${i.containers.length}"`);
      return `<section class="panel pad stack"><div class="row">${H.tile(i.icon, i.job_id ? 'info' : running ? 'ok' : 'mute', 'lg')}<div class="grow"><strong>${esc(i.name)}</strong><small class="muted mono"> ${esc(i.image)}</small></div>${status}</div><p class="muted">${esc(i.description)}</p>${i.job_id ? '<div class="progress-line" role="progressbar" aria-label="A descarregar"><i></i></div>' : ''}<div class="row wrap">${actions}</div></section>`;
    }).join('')}</div>`).join('');
  },
};

/* Página de uma aplicação que já existia no servidor: containers, domínios, pastas e ações. */
const DetectedApp = {
  async render(ctx) {
    const name = ctx.id.slice('app~'.length), data = await api('/sites', { force: true }), a = (data.detected || []).find(x => x.id === name);
    if (!a) return H.head('Aplicação não encontrada', 'Foi removida ou deixou de ter containers.', '<a class="button" href="#sites">Ver todas</a>');
    const [tone, label] = APP_STATE[a.state], [ico, kind] = APP_ROLE[a.role], domain = a.domains[0], url = domain ? `${domain.tls ? 'https' : 'http'}://${domain.domain}` : '';
    const ports = c => (c.published || []).map(p => `<code>${esc(p.port)}→${esc(p.container_port)}</code>`).join(' ') || '<span class="faint">só rede interna</span>';
    return `<div class="crumbs"><a href="#sites">Sites e aplicações</a><span class="slash">/</span><span class="mono">${esc(a.name)}</span></div>`
      + AppUI.hero({
        tone, status: `${label} ${a.running}/${a.total}`, ico, name: a.name, url, urlLabel: domain?.domain || 'Sem domínio associado',
        actions: (url ? `<a class="button" href="${esc(url)}" target="_blank" rel="noopener">${icon('external')}Abrir</a>` : '') + Detected.appActions(a),
        meta: [['Tipo', kind], ['Origem', a.kind === 'compose' ? 'Docker Compose' : 'Container'], ['Containers', `${a.running} de ${a.total} em execução`], ['Tecnologia', esc(a.tech.join(', '))]],
      })
      + `<div class="app-columns"><div class="stack"><section class="panel"><div class="panel-head"><div><h2>Containers</h2><p>Cada parte desta aplicação</p></div><span class="count">${a.containers.length}</span></div><ul class="part-list">${a.containers.map(c => `<li><a href="#containers/${esc(c.id)}">${H.tile('box', c.state === 'running' ? c.health === 'unhealthy' ? 'warn' : 'ok' : 'mute', 'sm')}<span class="part-main"><strong translate="no">${esc(c.name)}</strong><small class="mono" translate="no">${esc(c.image)}</small></span><span class="part-ports">${ports(c)}</span>${c.leftover ? badge('mute', 'Versão antiga') : badge(c.state === 'running' ? 'ok' : 'bad', STATUS[c.state] || c.state)}</a></li>`).join('')}</ul></section></div>`
      + `<div class="stack"><section class="panel"><div class="panel-head"><div><h2>Domínios</h2></div>${a.running ? H.btn('Encaminhar', 'route-new', 'plus', 'sm', `data-name="${esc(a.id)}"`) : ''}</div><div class="panel-body stack">${a.domains.length ? a.domains.map(domainLink).join('') : '<p class="muted">Ainda não há nenhum domínio a apontar para esta aplicação.</p>'}</div></section>`
      + `<section class="panel pad stack"><h2>Ficheiros no servidor</h2>${H.kv([['Pasta', a.working_dir ? `<code class="break">${esc(a.working_dir)}</code>` : null], ['Compose', a.config_files ? `<code class="break">${esc(a.config_files)}</code>` : null]], 'compact')}</section></div></div>`
      + `<section class="panel pad row wrap danger-zone"><div class="grow2"><h3>Eliminar containers</h3><p class="muted">Imagens, volumes, ficheiros Compose e dados ficam no disco.</p></div>${H.btn('Eliminar', 'app-op', 'trash', 'danger', `data-name="${esc(a.id)}" data-op="remove"`)}</section>`;
  },
};

const APP_OPS = {
  start: ['Iniciar', 'play', 'Os containers desta aplicação arrancam (as bases de dados primeiro).'],
  restart: ['Reiniciar', 'refresh', 'A aplicação fica indisponível durante uns segundos.'],
  stop: ['Parar', 'stop', 'A aplicação deixa de responder até voltares a iniciá-la.'],
  clean: ['Limpar versões antigas de', 'sparkles', 'São eliminados apenas os containers parados de versões anteriores. Imagens e volumes ficam.'],
  remove: ['Eliminar', 'trash', 'Todos os containers desta aplicação são eliminados. Imagens, volumes, ficheiros Compose e dados ficam no disco.'],
};
const removal = (title, message, path, extra = {}) => operation({ title, message, danger: true, icon: 'trash', confirmLabel: 'Eliminar', request: () => api(path, { method: 'DELETE' }), ...extra });

Object.assign(ACTIONS, {
  'app-op': el => {
    const [label, ico, message] = APP_OPS[el.dataset.op], name = el.dataset.name, danger = ['stop', 'remove'].includes(el.dataset.op);
    operation({ title: `${label} ${name}`, icon: ico, danger, confirmLabel: label.split(' ')[0], message, typeToConfirm: danger ? name : undefined, request: () => post(`/apps/${encodeURIComponent(name)}/${el.dataset.op}`) });
  },
  'container-delete': el => {
    const running = el.dataset.running === '1';
    removal('Eliminar ' + el.dataset.name, `O container <strong>${esc(el.dataset.name)}</strong> é eliminado${running ? ', mesmo estando em execução' : ''}.`, `/containers/${encodeURIComponent(el.dataset.id)}?force=${running}`, { typeToConfirm: el.dataset.name, details: ['A imagem e os volumes com nome são mantidos.'] });
  },
  'image-delete': el => removal('Eliminar imagem', `A imagem <code>${esc(el.dataset.name)}</code> é apagada. O Docker recusa se algum container a usar.`, '/docker/images/' + encodeURIComponent(el.dataset.id)),
  'volume-delete': el => removal('Eliminar volume', `Os dados do volume <code>${esc(el.dataset.name)}</code> são apagados <strong>para sempre</strong>.`, '/docker/volumes/' + encodeURIComponent(el.dataset.name), { typeToConfirm: el.dataset.name }),
  'network-delete': el => removal('Eliminar rede', `A rede <code>${esc(el.dataset.name)}</code> é removida. O Docker recusa se estiver em uso.`, '/docker/networks/' + encodeURIComponent(el.dataset.name)),
  'image-cleanup': async () => {
    const keep = 3, preview = await api('/docker/cleanup?keep=' + keep, { force: true });
    if (!preview.images.length) { UI.toast('Não há imagens antigas para limpar.', { type: 'info' }); return; }
    operation({ title: 'Limpar imagens antigas', icon: 'sparkles', danger: true, confirmLabel: `Eliminar ${preview.images.length}`, message: `São eliminadas ${preview.images.length} imagens sem nenhum container. Ficam as ${keep} versões mais recentes de cada repositório, para poderes voltar atrás.`, details: preview.images.slice(0, 12).map(i => `<code>${esc(i.ref)}</code> ${esc(i.size)}`).concat(preview.images.length > 12 ? [`… e mais ${preview.images.length - 12}`] : []), request: () => post('/docker/cleanup', { keep }) });
  },
  'route-new': el => routeDialog({ app: el.dataset.name }),
  'dns-refresh': () => { const names = $$('[data-dns]').map(x => x.dataset.dns); names.forEach(n => delete Dns.known[n]); $$('[data-dns]').forEach(x => x.innerHTML = dnsBadge()); Dns.check(names, true); },
  'npm-connect': async () => {
    const s = await api('/proxy/npm', { force: true });
    UI.form({
      title: 'Ligar Nginx Proxy Manager', icon: 'key', submitLabel: 'Ligar', intro: H.notice('Usa a conta com que entras na gestão do proxy. A palavra-passe fica cifrada neste servidor.', '', 'shield-check'),
      values: { url: s.url, email: s.email },
      fields: [{ name: 'url', label: 'Endereço da gestão', required: true, wide: true, mono: true }, { name: 'email', label: 'Email', type: 'email', required: true, wide: true, autocomplete: 'off' }, { name: 'password', label: 'Palavra-passe', type: 'password', required: true, wide: true, autocomplete: 'off' }],
      async onSubmit(v) { await post('/proxy/npm', v); UI.toast('Nginx Proxy Manager ligado.', { type: 'success' }); App.rerender(); },
    });
  },
  'npm-disconnect': () => operation({ title: 'Desligar a conta do proxy', icon: 'close', confirmLabel: 'Desligar', message: 'O painel deixa de gerir o Nginx Proxy Manager. Os domínios continuam a funcionar.', request: () => post('/proxy/npm/disconnect'), success: 'Conta desligada.' }),
  'npm-op': el => {
    const op = el.dataset.op, name = el.dataset.name;
    operation({ title: `${op === 'delete' ? 'Remover' : op === 'enable' ? 'Ligar' : 'Desligar'} ${name}`, icon: op === 'delete' ? 'trash' : 'power', danger: op !== 'enable', confirmLabel: 'Confirmar', typeToConfirm: op === 'delete' ? name : undefined, message: op === 'delete' ? 'O domínio deixa de ser encaminhado. A aplicação não é alterada.' : op === 'disable' ? 'O domínio deixa de responder até voltares a ligá-lo.' : 'O domínio volta a ser encaminhado.', request: () => post('/proxy/npm/hosts/' + el.dataset.id, { kind: el.dataset.kind, action: op }), success: 'Feito.' });
  },
  'package-remove': el => operation({ title: 'Remover ' + (CATALOG[el.dataset.name]?.[0] || el.dataset.name), icon: 'trash', danger: true, confirmLabel: 'Remover', typeToConfirm: el.dataset.name, message: 'O pacote é removido do sistema. Configurações e dados ficam no disco.', details: ['Tudo o que depende deste componente deixa de funcionar.'], request: () => api('/packages/' + el.dataset.name, { method: 'DELETE' }) }),
  'catalog-install': el => {
    const key = el.dataset.key, copies = Number(el.dataset.copies);
    UI.form({
      title: 'Instalar ' + el.dataset.title, icon: 'download', submitLabel: 'Descarregar e iniciar',
      intro: (el.dataset.note ? H.notice(esc(el.dataset.note), 'warning') : '') + H.notice('É criada uma stack Compose com volumes próprios e palavras-passe geradas no servidor.', '', 'shield-check'),
      values: { name: copies ? `${key}-${copies + 1}` : key, port: Number(el.dataset.port), public: false },
      fields: [
        { name: 'name', label: 'Nome', required: true, mono: true, pattern: '[a-z0-9][a-z0-9_.-]{1,62}', patternMessage: 'Minúsculas, números, ponto, hífen ou sublinhado.' },
        { name: 'port', label: 'Porta no servidor', type: 'number', min: 1024, max: 65535, required: true, mono: true },
        { name: 'public', label: 'Acessível a partir da rede', type: 'switch', help: 'Desligado: só responde em 127.0.0.1. O Docker contorna a firewall nas portas públicas.' },
      ],
      async onSubmit(v) {
        const r = await post('/catalog/containers/' + key, { name: v.name, port: Number(v.port), public: !!v.public });
        Jobs.track(r.job_id, 'Instalar ' + el.dataset.title);
        const secrets = Object.entries(r.credentials || {});
        if (secrets.length) UI.dialog({ title: 'Guarda estas credenciais', icon: 'key', body: H.notice(`Ficam também em <code>${esc(r.env_file)}</code> no servidor. Não voltam a ser mostradas aqui.`, 'warning') + `<div class="kv-list mt">${secrets.map(([k, val]) => `<div><span class="mono">${esc(k)}</span><strong class="mono break">${esc(val)} <button type="button" class="button tiny" data-copy="${esc(val)}">${icon('copy')}</button></strong></div>`).join('')}</div>`, footer: '<button class="button primary" data-close>Já guardei</button>' });
        else Jobs.open(r.job_id);
        App.refreshSoon();
      },
    });
  },
  'site-delete': el => {
    const id = el.dataset.id;
    UI.form({
      title: 'Eliminar o projeto ' + id, icon: 'trash', submitLabel: 'Eliminar projeto',
      intro: H.notice('São removidos o serviço ou containers, o virtual host e os domínios ligados a este projeto.', 'danger'),
      values: { files: false, confirm: '' },
      fields: [
        { name: 'files', label: 'Apagar também os ficheiros, releases, uploads e variáveis', type: 'switch', wide: true },
        { name: 'confirm', label: `Escreve ${id} para confirmar`, required: true, mono: true, wide: true, autocomplete: 'off' },
      ],
      async onSubmit(v) {
        if (v.confirm.trim() !== id) throw Error(`Escreve exatamente «${id}» para confirmar.`);
        const r = await api(`/sites/${encodeURIComponent(id)}?files=${!!v.files}`, { method: 'DELETE' });
        App.sites = []; Jobs.track(r.job_id, 'Eliminar ' + id); Jobs.open(r.job_id); App.go('sites'); App.refreshSoon();
      },
    });
  },
});
