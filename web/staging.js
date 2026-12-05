/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:2294eec0c0689d6d - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* Pré-visualizações (server/staging.py): links temporários para projetos ainda sem endereço público e «Publicar como
   pré-visualização» (a release nova num endereço temporário, antes de a promover para produção). Mostradas na página do
   projeto, na lista de sites e na Visão geral, para nada ficar aberto esquecido. */

const Staging = {
  cache: null, at: 0, loading: null,
  EXPIRY: [['24h', '24 horas'], ['7d', '7 dias'], ['never', 'Até ser retirada']],
  STATUS: { starting: ['info', 'A preparar'], active: ['ok', 'Ativa'], failed: ['bad', 'Falhou'], promoting: ['info', 'A promover'] },
  PROTECTION: { token: 'Só com o link', basic: 'Utilizador e palavra-passe', none: 'Aberta a quem tiver o endereço' },

  /** «expira dentro de 3 h», «expirou», «sem prazo». */
  left(ts) {
    if (!ts) return 'sem prazo';
    const s = ts - Date.now() / 1000;
    if (s <= 0) return 'expirou · a retirar';
    const h = s / 3600;
    return 'expira dentro de ' + (h < 1 ? `${Math.max(1, Math.round(s / 60))} min` : h < 48 ? `${Math.round(h)} h` : `${Math.round(h / 24)} dias`);
  },

  async all(force = false) {
    if (!force && Staging.cache && Date.now() - Staging.at < 30000) return Staging.cache;
    if (!Staging.loading) Staging.loading = api('/staging', { force: true }).then(r => { Staging.cache = r; Staging.at = Date.now(); return r; }).catch(() => Staging.cache || { items: [], zones: [] }).finally(() => { Staging.loading = null; });
    return Staging.loading;
  },

  row(i, { site = false } = {}) {
    const [tone, label] = Staging.STATUS[i.status] || ['mute', i.status];
    const kind = i.kind === 'release' ? 'Publicação em pré-visualização' : 'Link temporário';
    const what = [Staging.PROTECTION[i.protection] || '', Staging.left(i.expires), i.mode === 'quick' ? 'trycloudflare.com' : '',
      i.kind === 'release' && i.commit?.sha ? `versão ${i.commit.sha.slice(0, 7)}${i.commit.message ? ' · ' + i.commit.message : ''}` : '', i.health ? 'verificação: ' + i.health : '', i.overlay ? 'com .env.preview' : ''].filter(Boolean).join(' · ');
    const url = i.link || i.url;
    const open = url ? `<a class="app-url" href="${esc(url)}" target="_blank" rel="noopener" translate="no"><span>${esc(i.url || url)}</span>${icon('external')}</a><button type="button" class="button tiny" data-copy="${esc(url)}">${icon('copy')}Copiar link</button>` : '';
    const actions = (i.kind === 'release' && i.status === 'active' ? H.btn('Promover para produção', 'staging-promote', 'rocket', 'tiny primary', `data-id="${esc(i.id)}" data-site="${esc(i.site)}"`) : '')
      + (i.status !== 'promoting' ? H.btn(i.kind === 'release' ? 'Descartar' : 'Revogar', 'staging-remove', 'trash', 'tiny', `data-id="${esc(i.id)}" data-kind="${esc(i.kind)}"`) : '');
    return `<div class="row wrap"><div class="grow2"><strong>${site ? `<a href="#sites/${esc(i.site)}" translate="no">${esc(i.site_name || i.site)}</a> · ` : ''}${kind}</strong> ${badge(tone, label)}<br><small class="muted">${esc(what)}</small>${i.error ? `<br><small class="muted">${esc(i.error.split('\n')[0].slice(0, 200))}</small>` : ''}</div>${open}${actions}</div>`;
  },

  /** Separador «Resumo» de um projeto. */
  async panel(s) {
    let d;
    try { d = await api(`/sites/${encodeURIComponent(s.id)}/staging`, { force: true }); } catch { return ''; }
    const links = d.items.filter(i => i.kind === 'link'), releases = d.items.filter(i => i.kind === 'release');
    const noAddress = !s.domain || s.access !== 'domain';
    const where = d.zone ? `num nome temporário de <code>${esc(d.zone)}</code> (Cloudflare Tunnel)` : 'num link <code>trycloudflare.com</code> (não há domínio com Cloudflare Tunnel)';
    const buttons = (s.deployed_at ? H.btn('Criar link temporário', 'staging-link', 'link', noAddress && !links.length ? 'primary sm' : 'sm', `data-id="${esc(s.id)}"`) : '')
      + (!d.release_problem ? H.btn('Publicar como pré-visualização', 'staging-release', 'eye', 'sm', `data-id="${esc(s.id)}"`) : '');
    const env = d.env.length ? `Variáveis só da pré-visualização: ${d.env.map(k => `<code>${esc(k)}</code>`).join(' ')}.` : '<strong>A pré-visualização usa o mesmo <code>shared/.env</code> da produção</strong> (a mesma base de dados). Nenhuma migração corre sozinha; para outra base de dados define variáveis só da pré-visualização.';
    const body = d.items.length ? d.items.map(i => Staging.row(i)).join('') : `<p class="muted">${s.access === 'preview' ? 'Este projeto ainda não tem domínio: cria um link temporário para o abrir e partilhar.' : 'Nenhuma pré-visualização aberta.'}</p>`;
    return `<section class="panel"><div class="panel-head"><div><h2>Links de pré-visualização</h2><p>Endereços temporários ${where}, fora dos motores de busca, com prazo e proteção opcional.</p></div><div class="row head-actions">${buttons}</div></div>`
      + `<div class="panel-body stack">${body}${releases.length || !d.release_problem ? `<div class="row wrap"><small class="muted grow2">${env}</small>${H.btn('Variáveis da pré-visualização', 'staging-env', 'key', 'tiny', `data-id="${esc(s.id)}"`)}</div>` : ''}${d.release_problem ? `<small class="muted">${esc(d.release_problem)}</small>` : ''}</div></section>`;
  },

  /** Lista de sites: todas as pré-visualizações abertas (só aparece quando há alguma). */
  async section() {
    const r = await Staging.all(true);
    if (!r.items.length) return '';
    return `<section class="panel"><div class="panel-head"><div><h2>Pré-visualizações abertas</h2><p>Links temporários e publicações à espera de ir para produção. São retirados sozinhos quando expiram.</p></div><span class="count">${r.items.length}</span></div><div class="panel-body stack">${r.items.map(i => Staging.row(i, { site: true })).join('')}</div></section>`;
  },

  /** Visão geral (desenhada de forma síncrona a cada atualização ao vivo): usa a última lista e pede outra em segundo plano. */
  strip() {
    if (!Staging.cache || Date.now() - Staging.at > 60000) Staging.all(true).catch(() => { });
    const items = Staging.cache?.items || [];
    if (!items.length) return '';
    const releases = items.filter(i => i.kind === 'release' && i.status === 'active').length;
    const soon = items.filter(i => i.expires && i.expires - Date.now() / 1000 < 86400).length;
    return `<section class="panel"><div class="panel-head"><div><h2>${items.length} ${items.length === 1 ? 'pré-visualização aberta' : 'pré-visualizações abertas'}</h2><p>${releases ? `${releases} ${releases === 1 ? 'publicação espera' : 'publicações esperam'} por «Promover para produção». ` : ''}${soon ? `${soon} ${soon === 1 ? 'expira' : 'expiram'} nas próximas 24 h.` : 'Retiradas sozinhas quando expiram.'}</p></div><a class="section-link" href="#sites">Ver ${icon('chevron')}</a></div><div class="panel-body stack">${items.slice(0, 4).map(i => Staging.row(i, { site: true })).join('')}</div></section>`;
  },

  /** Criar um link ou uma publicação em pré-visualização: proteção, prazo e domínio. */
  async create(kind, id) {
    const d = await api(`/sites/${encodeURIComponent(id)}/staging`, { force: true });
    const release = kind === 'release';
    UI.form({
      title: release ? 'Publicar como pré-visualização' : 'Criar link temporário', eyebrow: id, icon: release ? 'eye' : 'link', submitLabel: release ? 'Construir pré-visualização' : 'Criar link',
      intro: H.notice(release
        ? 'A versão mais recente do repositório é construída como numa publicação normal, mas <strong>a produção não muda</strong>: fica num endereço temporário até a promoveres ou descartares.'
        : 'Um endereço temporário para veres e partilhares o projeto antes de ter domínio. Fica fora dos motores de busca (<code>noindex</code>).', 'info', release ? 'eye' : 'link')
        + (release && !d.env.length ? H.notice('A pré-visualização usa o mesmo <code>shared/.env</code> da produção, ou seja <strong>a mesma base de dados</strong>. Não corre migrações sozinha; se a versão nova muda a base de dados, define primeiro variáveis só da pré-visualização (por exemplo outra <code>DATABASE_URL</code>).', 'warning', 'warning') : ''),
      values: { protection: 'token', expires: '7d', zone: d.zone || '' },
      fields: [
        { name: 'protection', label: 'Quem consegue abrir', type: 'choice', wide: true, options: [
          { value: 'token', label: 'Só quem tiver o link', description: 'O link traz um segredo; a primeira visita grava um cookie.', icon: 'link' },
          { value: 'basic', label: 'Utilizador e palavra-passe', description: 'Gerada agora e mostrada uma única vez.', icon: 'lock' },
          { value: 'none', label: 'Quem souber o endereço', description: 'Sem proteção (o nome é aleatório).', icon: 'globe' }] },
        { name: 'expires', label: 'Prazo', type: 'select', options: Staging.EXPIRY.map(([value, label]) => ({ value, label })), help: 'Ao expirar, o endereço, o virtual host e os serviços temporários são retirados sozinhos.' },
        ...(d.zones.length > 1 ? [{ name: 'zone', label: 'Domínio', type: 'select', options: d.zones.map(z => ({ value: z, label: 'p-…' + '.' + z })) }] : []),
        ...(!d.zones.length ? [{ type: 'html', name: 'quick', html: `<p class="muted">Sem domínio com Cloudflare Tunnel: o endereço é um link <code>trycloudflare.com</code>, que muda se o servidor reiniciar.</p>` }] : []),
      ],
      async onSubmit(v) {
        const r = await post(`/sites/${encodeURIComponent(id)}/staging/${release ? 'release' : 'link'}`, { protection: v.protection, expires: v.expires, zone: v.zone || '' });
        if (r.job_id) { Jobs.track(r.job_id, release ? 'Pré-visualização de ' + id : 'Link temporário de ' + id); Jobs.open(r.job_id); }
        if (r.password) Staging.secret(r);
        Staging.cache = null; App.refreshSoon();
      },
    });
  },

  /** A palavra-passe só existe neste momento: no servidor fica apenas o hash. */
  secret(r) {
    UI.form({
      title: 'Guarda a palavra-passe', eyebrow: r.item.host, icon: 'lock', submitLabel: 'Já guardei',
      intro: H.notice('Esta palavra-passe <strong>não volta a ser mostrada</strong>. Partilha-a só com quem deve ver a pré-visualização.', 'warning', 'lock'),
      fields: [{ name: 'user', label: 'Utilizador', type: 'copy', value: r.item.user || 'preview', wide: true }, { name: 'password', label: 'Palavra-passe', type: 'copy', value: r.password, wide: true }],
      onSubmit: () => true,
    });
  },

  async env(id) {
    const d = await api(`/sites/${encodeURIComponent(id)}/staging`, { force: true });
    UI.form({
      title: 'Variáveis da pré-visualização', eyebrow: id, icon: 'key', size: 'lg', submitLabel: 'Guardar',
      intro: H.notice('Ficam em <code>shared/.env.preview</code> e sobrepõem-se às de <code>shared/.env</code> <strong>só nas pré-visualizações</strong> (serviço temporário e build). Por exemplo, outra <code>DATABASE_URL</code> para não tocar na base de dados de produção. Os valores atuais nunca são enviados ao navegador: o texto substitui o ficheiro inteiro; vazio apaga-o.', 'info', 'key'),
      fields: [
        { type: 'html', name: 'current', html: `<p class="mb"><small class="muted">Definidas:</small> ${d.env.length ? d.env.map(k => `<code>${esc(k)}</code>`).join(' ') : '<span class="faint">nenhuma</span>'}</p>` },
        { name: 'dotenv', label: 'Conjunto completo', type: 'textarea', rows: 8, wide: true, trim: false, mono: true, placeholder: 'DATABASE_URL=postgresql://…/loja_preview' },
      ],
      async onSubmit(v) {
        const r = await api(`/sites/${encodeURIComponent(id)}/staging/env`, { method: 'PUT', body: JSON.stringify({ dotenv: v.dotenv }) });
        UI.toast(r.keys.length ? `Guardadas: ${r.keys.join(', ')}. Entram na próxima pré-visualização.` : 'Variáveis da pré-visualização apagadas.', { type: 'success', title: 'Pré-visualização' });
        if (r.skipped?.length) UI.toast(`Ignoradas por serem geridas pelo painel: ${r.skipped.join(', ')}`, { type: 'warning' });
        App.rerender();
      },
    });
  },
};

Object.assign(ACTIONS, {
  'staging-link': el => Staging.create('link', el.dataset.id).catch(e => UI.toast(e.message, { type: 'error' })),
  'staging-release': el => Staging.create('release', el.dataset.id).catch(e => UI.toast(e.message, { type: 'error' })),
  'staging-env': el => Staging.env(el.dataset.id).catch(e => UI.toast(e.message, { type: 'error' })),
  'staging-promote': el => operation({ title: 'Promover para produção', icon: 'rocket', confirmLabel: 'Promover', message: 'A versão da pré-visualização passa a ser a de produção: o <code>current</code> muda para essa release e o projeto reinicia.', details: ['A release anterior fica disponível para Rollback.', 'O endereço temporário e o serviço da pré-visualização são retirados.', 'Nenhuma migração de base de dados corre sozinha.'], request: () => post(`/staging/${encodeURIComponent(el.dataset.id)}/promote`) }).then(() => { Staging.cache = null; }),
  'staging-remove': el => operation({ title: el.dataset.kind === 'release' ? 'Descartar a pré-visualização' : 'Revogar o link temporário', icon: 'trash', danger: true, confirmLabel: el.dataset.kind === 'release' ? 'Descartar' : 'Revogar', message: 'O endereço temporário deixa de funcionar de imediato.', details: el.dataset.kind === 'release' ? ['O serviço temporário pára e a release que não chegou a produção é apagada.', 'A produção não é tocada.'] : ['A produção não é tocada.'], request: () => api(`/staging/${encodeURIComponent(el.dataset.id)}`, { method: 'DELETE' }), success: 'Pré-visualização retirada.' }).then(() => { Staging.cache = null; }),
});

/* «Publicar» passa a oferecer também «Publicar como pré-visualização» (projetos com repositório, exceto Docker). */
(() => {
  const publish = ACTIONS.deploy;
  if (!publish) return;
  ACTIONS.deploy = async el => {
    const s = (App.sites || []).find(x => x.id === el.dataset.id) || (App.ctx?.state?.site?.id === el.dataset.id ? App.ctx.state.site : null);
    if (!s || s.source === 'manual' || s.runtime === 'docker') return publish(el);
    const h = UI.dialog({ title: 'Publicar atualização', eyebrow: s.name || s.id, icon: 'rocket', size: 'sm',
      body: `<div class="confirm-box"><div>O repositório será obtido e preparado numa nova release.</div><ul><li>O build corre com o utilizador isolado deste site, nunca como root.</li><li>A release anterior fica disponível para rollback.</li><li><strong>Publicar como pré-visualização</strong>: a release nova fica num endereço temporário e a produção não muda até a promoveres.</li></ul><p class="form-error" hidden></p></div>`,
      footer: `<button type="button" class="button" data-close>Cancelar</button><button type="button" class="button" data-preview>${icon('eye')}Publicar como pré-visualização</button><button type="button" class="button primary" data-publish>${icon('rocket')}Publicar</button>` });
    $('[data-preview]', h.el).onclick = () => { h.close(); Staging.create('release', s.id).catch(e => UI.toast(e.message, { type: 'error' })); };
    $('[data-publish]', h.el).onclick = async () => {
      const b = $('[data-publish]', h.el), err = $('.form-error', h.el);
      b.classList.add('is-busy'); b.disabled = true;
      try { const r = await post('/sites/' + encodeURIComponent(s.id) + '/deploy'); h.close(); if (r.job_id) { Jobs.track(r.job_id, 'Publicar atualização'); Jobs.open(r.job_id); } App.refreshSoon(); }
      catch (e) { err.textContent = e.message; err.hidden = false; b.classList.remove('is-busy'); b.disabled = false; }
    };
  };
})();
