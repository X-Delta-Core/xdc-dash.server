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

const Detected = {
  apps(apps = [], services = []) {
    if (!apps.length && !services.length) return '';
    const card = a => {
      const [tone, label] = APP_STATE[a.state], [ico, kind] = APP_ROLE[a.role];
      const leftovers = a.containers.filter(c => c.leftover).length;
      const id = `data-name="${esc(a.id)}"`;
      return `<article class="panel site-card"><div class="site-main"><div class="row">${H.tile(ico, tone === 'ok' ? 'ok' : tone, 'lg')}<div class="grow2"><strong class="truncate">${esc(a.name)}</strong><small class="muted">${kind} · ${a.kind === 'compose' ? 'Docker Compose' : 'Container'}</small></div><span class="status-pill ${tone}"><i></i>${label} ${a.running}/${a.total}</span></div>`
        + `<div class="stack">${a.domains.length ? a.domains.map(domainLink).join('') : '<small class="muted">Sem domínio associado</small>'}</div>`
        + `<div class="stack">${a.containers.map(c => `<a class="row" href="#containers/${esc(c.id)}"><span class="sdot ${c.state === 'running' ? '' : 'mute'}"></span><span class="mono truncate">${esc(c.name)}</span><span class="spacer"></span><small class="muted">${esc(c.tech)}${c.leftover ? ' · versão antiga' : c.health === 'unhealthy' ? ' · com falhas' : ''}</small></a>`).join('')}</div>`
        + (a.working_dir ? `<small class="faint mono break">${esc(a.working_dir)}</small>` : '')
        + `<div class="row wrap tags">${a.tech.map(t => `<span class="badge plain">${esc(t)}</span>`).join('')}</div></div>`
        + `<div class="site-actions">${a.state !== 'running' ? H.btn('Iniciar', 'app-op', 'play', 'sm primary', `${id} data-op="start"`) : H.btn('Reiniciar', 'app-op', 'refresh', 'sm', `${id} data-op="restart"`)}${a.running ? H.btn('Parar', 'app-op', 'stop', 'sm', `${id} data-op="stop"`) : ''}${leftovers ? H.btn(`Limpar ${leftovers} antigo${leftovers > 1 ? 's' : ''}`, 'app-op', 'sparkles', 'sm', `${id} data-op="clean"`) : ''}${a.role === 'app' && a.kind === 'compose' && !a.managed ? H.btn('Ligar ao Git', 'linked-connect', 'git', 'sm primary', id) : ''}<span class="spacer"></span>${iconButton('app-op', 'trash', 'Eliminar ' + a.name, `${id} data-op="remove"`, 'danger')}</div></article>`;
    };
    const units = services.length ? `<section class="panel"><div class="panel-head"><div><h2>Serviços próprios (systemd)</h2><p>Aplicações que arrancam diretamente no sistema</p></div></div><div class="panel-body stack">${services.map(s => `<div class="row"><span class="sdot ${s.active === 'active' ? '' : s.active === 'failed' ? 'bad' : 'mute'}"></span><div class="grow2"><strong class="mono">${esc(s.name)}</strong><small class="muted"> ${esc(s.tech)} · ${esc(s.description || s.working_dir || '')}</small></div><a class="button tiny" href="#services">Gerir</a></div>`).join('')}</div></section>` : '';
    return (apps.length ? `<div class="row"><div class="grow2"><h2>Já a funcionar neste servidor</h2><p class="muted">Detetado no Docker, mesmo sem ter sido criado pelo painel.</p></div><span class="count">${apps.length}</span></div><div class="site-grid">${apps.map(card).join('')}</div>` : '') + units;
  },
  domains(domains = [], proxies = [], errors = []) {
    if (!domains.length && !proxies.length) return '';
    const head = proxies.map(p => `<div class="row wrap">${H.tile('route', p.running ? 'ok' : 'mute', 'sm')}<div class="grow2"><strong>${esc(p.label)}</strong><small class="muted"> ${p.kind === 'container' ? 'container ' + esc(p.name) : 'instalado no sistema'}${p.running ? '' : ' · parado'}</small></div>${p.admin ? `<a class="button sm" href="${esc(adminUrl(p))}" target="_blank" rel="noopener">${icon('external')}Abrir gestão</a>` : ''}</div>`).join('');
    return `<section class="panel"><div class="panel-head"><div><h2>Proxy e domínios já configurados no servidor</h2><p>Lidos diretamente da configuração. O painel não os altera.</p></div><span class="count">${domains.length}</span></div><div class="panel-body stack">${head}${errors.map(e => H.notice(esc(e), 'warning')).join('')}</div>`
      + (domains.length ? UI.table({ id: 'detected-domains', rows: domains, footer: false, searchKeys: d => [d.domain, d.target, d.container, d.proxy.name], columns: [
        { key: 'domain', label: 'Domínio', render: d => `${domainLink(d)}${d.aliases.length ? `<small class="mono">${esc(d.aliases.join(', '))}</small>` : ''}` },
        { key: 'target', label: 'Aponta para', render: d => `<span class="mono break">${esc(d.target || d.redirect || d.root || '—')}</span>${d.container ? `<small>container <b>${esc(d.container)}</b></small>` : ''}` },
        { key: 'proxy', label: 'Servido por', sort: false, render: d => `<span class="badge plain">${esc(d.proxy.label)}</span>` },
        { key: 'tls', label: 'SSL', sort: d => d.certificate?.days ?? -1, render: d => d.certificate ? `${badge(d.certificate.days < 0 ? 'bad' : d.certificate.days < 21 ? 'warn' : 'ok', d.certificate.days < 0 ? 'Expirado' : d.certificate.days + ' dias')}<small>${esc(d.certificate.self_signed ? 'autoassinado' : d.certificate.issuer)}</small>` : d.tls ? badge('info', 'HTTPS') : badge('mute', 'Sem HTTPS') },
      ] }) : `<div class="panel-body">${H.empty('Sem domínios no proxy', 'O proxy foi encontrado mas ainda não serve nenhum domínio.', 'globe')}</div>`)
      + '</section>';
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
    if (!data.docker) return `<section class="panel">${H.empty('Docker não detetado', 'Instala o Docker em Serviços → Catálogo para usar este catálogo.', 'box')}</section>`;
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
