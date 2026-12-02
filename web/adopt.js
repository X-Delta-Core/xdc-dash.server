/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:1ed626e361e68821 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* Aplicações Docker já existentes transformadas em projetos: ligar ao GitHub, publicar, voltar atrás e acompanhar. */

const Linked = {
  rows: [],
  href: r => `#sites/linked~${encodeURIComponent(r.id)}`,
  state(r) {
    if (r.state === 'running') return r.health === 'unhealthy' ? ['warn', 'Com falhas'] : ['ok', 'Em execução'];
    return r.state === 'missing' ? ['bad', 'Sem container'] : ['bad', 'Parada'];
  },
  async load(force) { Linked.rows = await api('/adopted', { force }).catch(() => []); return Linked.rows; },

  section(rows) {
    if (!rows.length) return '';
    const card = r => {
      const [tone, label] = Linked.state(r);
      return `<article class="panel site-card"><a class="site-main" href="${Linked.href(r)}"><div class="row">${H.tile('box', tone === 'ok' ? 'ok' : tone, 'lg')}<div class="grow2"><strong class="truncate">${esc(r.name)}</strong><small class="muted mono truncate">${esc(r.domains[0]?.domain || 'serviço ' + r.service)}</small></div><span class="status-pill ${tone}"><i></i>${label}</span></div>`
        + `<div class="site-commit">${icon('github')}<span class="truncate">${esc(repoName(r.repository))}</span><code>${esc(r.branch)}</code></div>`
        + `<div class="site-commit muted">${icon('commit')}${r.deployed_at ? `<code>${esc(String(r.commit || '').slice(0, 7))}</code><span class="truncate">${esc(r.commit_info?.message || 'Publicada pelo painel')}</span><small>${fmt.ago(r.deployed_at)}</small>` : '<span>Ligada, ainda sem publicação pelo painel</span>'}</div>`
        + `<div class="row wrap tags"><span class="badge plain">Docker Compose</span>${r.tech ? `<span class="badge plain">${esc(r.tech)}</span>` : ''}${r.auto_deploy ? badge('info', 'Auto-deploy') : ''}${r.credential ? badge('mute', 'Privado') : ''}${gitBadge(r.git)}</div></a>`
        + `<div class="site-actions">${r.domains[0] ? `<a class="button sm" href="${r.domains[0].tls ? 'https' : 'http'}://${esc(r.domains[0].domain)}" target="_blank" rel="noopener">${icon('external')}Abrir</a>` : ''}<a class="button sm" href="${Linked.href(r)}">${icon('settings')}Gerir</a>${H.btn(r.git?.behind ? 'Atualizar' : 'Publicar', 'linked-deploy', 'rocket', r.git?.behind ? 'primary sm' : 'sm', `data-id="${esc(r.id)}"`)}</div></article>`;
    };
    return `<div class="row"><div class="grow2"><h2>Aplicações Docker ligadas ao Git</h2><p class="muted">Já existiam no servidor; agora publicam-se a partir do repositório, com versões e reversão.</p></div><span class="count">${rows.length}</span></div><div class="site-grid">${rows.map(card).join('')}</div>`;
  },

  async detail(ctx) {
    const id = ctx.id.slice('linked~'.length);
    const r = await api('/adopted/' + encodeURIComponent(id), { force: true });
    ctx.state.linked = r;
    const [tone, label] = Linked.state(r), g = r.git || {}, data = `data-id="${esc(r.id)}"`;
    const commit = (title, sha, message, extra) => `<div><span class="hud-label">${title}</span>${sha ? `<div class="commit-line">${icon('commit')}<code>${esc(sha.slice(0, 7))}</code><span class="truncate">${esc(message || '—')}</span></div><small class="muted">${extra || ''}</small>` : `<p class="muted">${message || '—'}</p>`}</div>`;
    const releases = r.releases || [];
    return H.head(esc(r.name), `Serviço <code>${esc(r.service)}</code> do projeto Docker Compose <code>${esc(r.project)}</code>`,
      `${r.domains[0] ? `<a class="button" href="${r.domains[0].tls ? 'https' : 'http'}://${esc(r.domains[0].domain)}" target="_blank" rel="noopener">${icon('external')}Abrir</a>` : ''}${H.btn('Logs', 'linked-logs', 'terminal', '', data)}${H.btn(g.behind ? 'Publicar última versão' : 'Publicar', 'linked-deploy', 'rocket', 'primary', data)}`,
      '<a href="#sites">Sites e aplicações</a>')
      + `<div class="row-wrap top"><section class="panel grow"><div class="panel-head"><div><h2>Repositório</h2><p><a class="section-link" href="${esc(r.repository.replace(/\.git$/, ''))}" target="_blank" rel="noopener">${esc(repoName(r.repository))} ${icon('external')}</a> · branch <code>${esc(r.branch)}</code></p></div><div class="row">${H.btn('Verificar agora', 'linked-check', 'refresh', 'sm', data)}</div></div><div class="panel-body stack">`
      + (g.error ? H.notice(`<strong>Sem acesso ao GitHub:</strong> ${esc(g.error)}`, 'danger', 'github') : '')
      + `<div class="git-compare">${commit('No servidor', r.deployed_at ? r.commit : null, r.deployed_at ? r.commit_info?.message : 'Versão publicada antes da ligação', r.deployed_at ? 'publicada ' + fmt.ago(r.deployed_at) : '')}${icon('arrow-right')}${commit('GitHub · ' + esc(r.branch), g.remote?.sha, g.remote?.message, esc(g.remote?.author || ''))}</div>`
      + (g.behind ? H.notice(`<strong>${g.compare?.ahead_by || 'Novos'} commit(s) por publicar.</strong>`, '', 'download') : '')
      + `<div class="plan">${['Clonar a branch ' + r.branch, `Construir a imagem com ${r.dockerfile}`, `Recriar só o serviço «${r.service}», com o Compose original`, 'Confirmar que fica de pé; se não ficar, repor a versão anterior'].map((t, i) => `<div class="plan-step done"><b>${i + 1}</b><div><strong>${esc(t)}</strong></div></div>`).join('')}</div></div></section>`
      + `<section class="panel side-col pad stack"><div class="row">${H.tile('box', tone, 'lg')}<div class="grow2"><h2>Estado</h2><span class="status-pill ${tone}"><i></i>${label}</span></div></div>`
      + H.kv([['Imagem', `<code class="break">${esc(r.image || '—')}</code>`], r.domains.length && ['Domínios', r.domains.map(domainLink).join('<br>')], ['Pasta', `<code class="break">${esc(r.working_dir)}</code>`], ['Compose', `<code class="break">${esc((r.config_files || []).join(', '))}</code>`], ['Verificação', r.health_port ? `HTTP :${r.health_port}${esc(r.health_path)}` : 'Estado do container'], ['Auto-deploy', r.auto_deploy ? badge('ok', 'Ativo') : badge('mute', 'Desligado')]], 'compact')
      + `${r.container ? `<a class="button sm" href="#containers/${esc(r.container)}">${icon('box')}Abrir container</a>` : ''}</section></div>`
      + H.panel('Versões', releases.length ? UI.table({ id: 'linked-releases', rows: releases, footer: false, search: false, columns: [
        { key: 'image', label: 'Imagem', sort: false, render: v => `<code class="break">${esc(v.image)}</code>${v.image === r.image ? ' ' + badge('ok', 'em uso') : ''}` },
        { key: 'message', label: 'Commit', sort: false, render: v => `${v.sha ? `<code>${esc(v.sha.slice(0, 7))}</code> ` : ''}${esc(v.message || '')}` },
        { key: 'time', label: 'Publicada', sort: false, render: v => v.time ? fmt.ago(v.time) : '—' },
        { label: '', sort: false, align: 'right', render: v => v.image === r.image ? '' : `<button class="button tiny" data-action="linked-rollback" data-id="${esc(r.id)}" data-image="${esc(v.image)}">${icon('refresh')}Repor</button>` },
      ] }) : `<div class="panel-body">${H.empty('Ainda sem versões', 'A primeira publicação guarda também a versão que já estava no servidor, para poderes voltar atrás.', 'rocket')}</div>`, '', 'Ficam guardadas as últimas cinco.')
      + `<section class="panel pad row wrap"><div class="grow2"><h3>Ligação</h3><p class="muted">Desligar só faz o painel esquecer o projeto: a aplicação continua a correr como está.</p></div>${H.btn('Editar ligação', 'linked-edit', 'edit', '', data)}${H.btn('Desligar do Git', 'linked-unlink', 'close', 'danger', data)}</section>`;
  },

  /* assistente: 1) repositório · 2) serviço, Dockerfile e verificação */
  async connect(project, existing) {
    const creds = (await GitCheck.load(true)).filter(c => c.purpose !== 'panel');
    UI.form({
      title: existing ? 'Editar ligação' : `Ligar «${project}» ao Git`, eyebrow: 'Passo 1 de 2 · Repositório', icon: 'github', submitLabel: 'Continuar', values: existing || { branch: '' },
      intro: H.notice('Indica o repositório com o código desta aplicação. Nada é alterado no servidor até carregares em Publicar.'),
      fields: [
        { name: 'repository', label: 'Repositório GitHub', type: 'url', required: true, wide: true, placeholder: 'https://github.com/organizacao/projeto' },
        { name: 'credential', label: 'Conta GitHub', type: 'select', value: existing?.credential || '', options: [{ value: '', label: 'Repositório público' }, ...creds.map(c => ({ value: c.id, label: `${c.label} · @${c.login}` }))], help: 'Repositórios privados precisam de uma conta ligada em Definições → GitHub.' },
        { name: 'branch', label: 'Branch', placeholder: 'a principal do repositório' },
      ],
      async onSubmit(v) {
        const found = await post('/adopted/inspect', { project, repository: v.repository, branch: v.branch || '', credential: v.credential || null });
        if (!found.dockerfiles.length) throw Error('Este repositório não tem nenhum Dockerfile. Adiciona um para o painel poder construir a imagem.');
        setTimeout(() => Linked.finish(found, v, existing), 220);
      },
    });
  },
  finish(found, repo, existing) {
    const apps = found.services.filter(s => !['database', 'proxy'].includes(s.role));
    const file = existing?.dockerfile && found.dockerfiles.includes(existing.dockerfile) ? existing.dockerfile : found.dockerfiles[0];
    UI.form({
      title: existing ? 'Editar ligação' : `Ligar «${found.project}» ao Git`, eyebrow: 'Passo 2 de 2 · Construção', icon: 'box', submitLabel: existing ? 'Guardar' : 'Ligar',
      fields: [
        { name: 'service', label: 'Serviço que este repositório constrói', type: 'choice', wide: true, value: existing?.service || found.suggested, options: (existing ? apps.filter(s => s.service === existing.service) : apps).map(s => ({ value: s.service, label: s.service, description: `${s.tech} · ${s.image}` })) },
        { name: 'dockerfile', label: 'Dockerfile', type: 'select', value: file, options: found.dockerfiles.map(f => ({ value: f, label: f })) },
        { name: 'context', label: 'Pasta de construção', value: existing?.context || '.', mono: true, help: '«.» é a raiz do repositório. Usa a mesma pasta que o teu «docker build».' },
        { name: 'health_port', label: 'Porta HTTP para verificar (opcional)', type: 'number', min: 1, max: 65535, value: existing?.health_port ?? '', help: 'Porta interna do container, ex.: 8080.' },
        { name: 'health_path', label: 'Caminho a verificar', value: existing?.health_path || '/', mono: true },
        { name: 'auto_deploy', label: 'Publicar automaticamente quando houver commits novos', type: 'switch', value: !!existing?.auto_deploy },
      ],
      async onSubmit(v) {
        const body = { ...v, project: found.project, repository: repo.repository, branch: found.branch, credential: repo.credential || null, health_port: v.health_port || null };
        const saved = existing ? await api('/adopted/' + encodeURIComponent(existing.id), { method: 'PUT', body: JSON.stringify(body) }) : await post('/adopted', body);
        UI.toast(existing ? 'Ligação atualizada.' : 'Aplicação ligada ao Git. Publica quando quiseres.', { type: 'success' });
        App.go('sites/linked~' + encodeURIComponent(saved.id)); App.refreshSoon();
      },
    });
  },
};

Object.assign(ACTIONS, {
  'linked-connect': el => Linked.connect(el.dataset.name),
  'linked-edit': () => { const r = App.ctx.state.linked; Linked.connect(r.project, r); },
  'linked-deploy': el => operation({ title: 'Publicar aplicação', icon: 'rocket', confirmLabel: 'Publicar', message: 'O painel constrói uma imagem nova a partir do repositório e recria o serviço da aplicação.', details: ['Variáveis de ambiente, volumes e redes continuam a vir do Compose original.', 'A aplicação fica indisponível alguns segundos enquanto o serviço é recriado.', 'Se a versão nova não ficar de pé, a anterior é reposta automaticamente.', 'Alterações à base de dados feitas pela aplicação ao arrancar não são revertidas: faz um backup antes.'], request: () => post(`/adopted/${encodeURIComponent(el.dataset.id)}/deploy`) }),
  'linked-rollback': el => operation({ title: 'Repor versão', icon: 'refresh', confirmLabel: 'Repor', message: `O serviço volta a usar a imagem <code>${esc(el.dataset.image)}</code>.`, request: () => post(`/adopted/${encodeURIComponent(el.dataset.id)}/rollback`, { image: el.dataset.image }) }),
  'linked-check': async el => { el.classList.add('is-busy'); try { await api(`/adopted/${encodeURIComponent(el.dataset.id)}?refresh=true`, { force: true }); App.rerender(); } finally { el.classList.remove('is-busy'); } },
  'linked-logs': async el => {
    const h = UI.dialog({ drawer: true, size: 'lg', title: 'Logs da aplicação', icon: 'terminal', body: H.skeleton() });
    try { const r = await api(`/adopted/${encodeURIComponent(el.dataset.id)}/logs?lines=300`, { force: true }); h.setBody(`<pre class="log">${esc(r.log || 'Sem entradas.')}</pre>`); const pre = $('pre', h.el); pre.scrollTop = pre.scrollHeight; }
    catch (e) { h.setBody(H.notice(esc(e.message), 'danger')); }
  },
  'linked-unlink': el => operation({ title: 'Desligar do Git', confirmLabel: 'Desligar', icon: 'close', message: 'O painel deixa de acompanhar este repositório. A aplicação, as imagens e os ficheiros ficam como estão.', request: () => api('/adopted/' + encodeURIComponent(el.dataset.id), { method: 'DELETE' }), success: 'Ligação removida.' }).then(() => { if (App.ctx.id?.startsWith('linked~')) App.go('sites'); }),
});
