/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:f7c411b2667e07f1 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* PostgreSQL como motor de primeira linha: estado, instalação e configuração na página Bases de dados; rodar a palavra-passe
   e apagar a base no painel de base de dados de cada projeto; exportar em .dump (pg_dump -Fc); e o assistente de migração
   MariaDB → PostgreSQL no separador «Sites e importação» de cada base MariaDB.
   Este ficheiro acrescenta-se às páginas existentes (pages-db.js, pages-apps.js) sem as reescrever. */

const PgUi = {
  async status() { return api('/dbhub/postgres/status', { force: true }).catch(() => null); },

  panel(s) {
    if (!s || !s.linux) return '';
    const mem = v => esc(v || '—');
    if (!s.installed) {
      return H.panel('PostgreSQL', `<div class="panel-body stack"><div class="row wrap">${H.tile('database', 'info')}<div class="grow2"><strong>O PostgreSQL ainda não está instalado</strong><br><small class="muted">Pacote da distribuição (no Debian 13: PostgreSQL 17), a escutar só em 127.0.0.1 e ::1, palavras-passe em scram-sha-256, memória calculada a partir da RAM (shared_buffers ${mem(s.recommended.shared_buffers)}, effective_cache_size ${mem(s.recommended.effective_cache_size)}) e arranque automático.</small></div>${H.btn('Instalar PostgreSQL', 'pg-install', 'download', 'primary sm')}</div></div>`,
        '', 'Para alojar projetos em PostgreSQL ou migrar bases MariaDB.');
    }
    const st = s.settings || {}, notes = [];
    if (s.exposed) notes.push(H.notice(`O PostgreSQL escuta em <code>${esc(st.listen_addresses)}</code>: aceita ligações de fora deste servidor. Aplica a configuração recomendada para ficar só em 127.0.0.1 e ::1.`, 'warning'));
    if (s.md5_roles?.length) notes.push(H.notice(`Contas com a palavra-passe ainda em md5: ${s.md5_roles.map(r => `<code>${esc(r)}</code>`).join(' ')}. Repõe-lhes a palavra-passe (passa a scram-sha-256) antes de aplicar a configuração.`, 'warning'));
    if (s.hba?.problems?.length) notes.push(H.notice(`<strong>pg_hba.conf:</strong> ${s.hba.problems.map(esc).join(' · ')}${s.hba.replaceable ? '' : ' (regras próprias: o painel não o substitui)'}`, s.hba.replaceable ? 'warning' : 'info'));
    if (s.error) notes.push(H.notice(esc(s.error), 'danger'));
    if (!s.managed) notes.push(H.notice('A configuração do painel ainda não foi aplicada a este PostgreSQL (escuta, scram-sha-256 e memória).', 'info'));
    const facts = [['Versão', s.version || st.server_version || '—'], ['Estado', s.running ? 'A correr' : 'Parado'], ['Arranque automático', s.enabled == null ? '—' : s.enabled ? 'Sim' : 'Não'],
      ['Escuta em', st.listen_addresses || '—'], ['Palavras-passe', st.password_encryption || '—'], ['shared_buffers', `${st.shared_buffers || '—'} (recomendado ${s.recommended.shared_buffers})`],
      ['work_mem', st.work_mem || '—'], ['Bases de aplicações', s.databases]];
    const actions = `${s.running ? H.btn('Reiniciar', 'pg-service', 'play', 'sm', 'data-op="restart"') : H.btn('Iniciar', 'pg-service', 'play', 'sm primary', 'data-op="start"')}${H.btn(s.managed ? 'Reaplicar configuração' : 'Aplicar configuração recomendada', 'pg-configure', 'settings', s.managed ? 'sm' : 'sm primary')}`;
    return H.panel('PostgreSQL', `<div class="panel-body stack"><dl class="dbh-facts">${facts.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(String(v))}</dd></div>`).join('')}</dl>${notes.join('')}</div>`, actions,
      `RAM ${fmt.bytes(s.ram)}${s.mariadb ? ' · MariaDB no mesmo servidor (memória repartida)' : ''}`);
  },

  install() {
    UI.confirm({ title: 'Instalar PostgreSQL', icon: 'database', confirmLabel: 'Instalar', message: 'Instala o pacote <code>postgresql</code> da distribuição e aplica a configuração do painel.',
      details: ['Escuta só em 127.0.0.1 e ::1 (nada fica exposto na rede).', 'Palavras-passe em scram-sha-256; pg_hba.conf com peer e scram-sha-256.', 'Memória calculada a partir da RAM; arranque automático com o sistema.'],
      action: () => post('/dbhub/postgres/install') }).then(r => { if (r?.job_id) { Jobs.track(r.job_id, 'Instalar PostgreSQL'); Jobs.open(r.job_id); setTimeout(() => App.rerender(), 8000); } });
  },
  configure() {
    UI.confirm({ title: 'Aplicar configuração', icon: 'settings', confirmLabel: 'Aplicar e reiniciar', message: 'O PostgreSQL é reiniciado: as aplicações ligadas perdem a ligação durante uns segundos.',
      details: ['conf.d/90-xdc.conf: escuta 127.0.0.1/::1, scram-sha-256, memória pela RAM.', 'pg_hba.conf só é substituído se tiver apenas regras locais (fica uma cópia ao lado).'],
      action: () => post('/dbhub/postgres/configure') }).then(r => { if (r?.job_id) { Jobs.track(r.job_id, 'Configurar PostgreSQL'); Jobs.open(r.job_id); setTimeout(() => App.rerender(), 6000); } });
  },
  async service(op) {
    const r = await post('/dbhub/postgres/service', { action: op });
    Jobs.track(r.job_id, `PostgreSQL: ${op}`); setTimeout(() => App.rerender(), 4000);
  },

  /* ---------- base de um projeto: rodar e apagar ---------- */
  rotate(el) {
    const { id, prefix, name } = el.dataset;
    UI.confirm({ title: 'Rodar palavra-passe', icon: 'key', confirmLabel: 'Rodar e reiniciar', eyebrow: name,
      message: `Gera uma palavra-passe nova para a conta de <code>${esc(name)}</code> e reescreve <code>${esc(prefix)}DB_PASSWORD</code>${prefix ? '' : ', <code>DATABASE_URL</code>'} e a ConnectionString no <code>.env</code>.`,
      details: ['A palavra-passe é gerada no servidor e nunca aparece no navegador.', 'O projeto é reiniciado para a usar.'],
      action: () => post(`/dbhub/project/${encodeURIComponent(id)}/rotate`, { prefix, restart: true }) })
      .then(r => { if (r?.job_id) { Jobs.track(r.job_id, 'Rodar palavra-passe de ' + name); Jobs.open(r.job_id); } });
  },
  drop(el) {
    const { id, prefix, name, engine } = el.dataset;
    UI.confirm({ title: 'Apagar base de dados', icon: 'trash', danger: true, confirmLabel: 'Apagar base', typeToConfirm: name, eyebrow: id,
      message: `A base <strong>${esc(name)}</strong> (${engine === 'postgresql' ? 'PostgreSQL' : 'MariaDB'}) e todos os dados são apagados, com a conta que só a ela servia.`,
      details: ['Antes é guardada uma cópia completa em Bases de dados → Backups.', `As variáveis <code>${esc(prefix)}DB_*</code> saem do .env do projeto.`, 'O projeto deixa de arrancar até ter outra base.'],
      action: () => post(`/dbhub/project/${encodeURIComponent(id)}/drop`, { prefix, confirm: name, drop_user: true, backup: true }) })
      .then(r => { if (r?.job_id) { Jobs.track(r.job_id, 'Apagar base ' + name); Jobs.open(r.job_id); setTimeout(() => App.rerender(), 5000); } });
  },
  projectButtons(siteId, link) {
    const attrs = `data-id="${esc(siteId)}" data-prefix="${esc(link.prefix)}" data-name="${esc(link.name)}" data-engine="${esc(link.engine)}"`;
    return link.protected ? '' : H.btn('Rodar palavra-passe', 'pg-project-rotate', 'key', 'sm', attrs) + `<button type="button" class="icon-button danger" data-action="pg-project-drop" ${attrs} aria-label="Apagar a base ${esc(link.name)}" title="Apagar a base">${icon('trash')}</button>`;
  },

  /* ---------- migração MariaDB → PostgreSQL ---------- */
  migrationPanel(db, status, last) {
    const attrs = `data-db="${esc(db)}"`;
    const ready = status && status.installed;
    const result = last && last.tables ? `<div class="stack"><strong>Última migração: <span class="mono">${esc(last.target)}</span> ${last.ok ? badge('ok', 'contagens iguais') : badge('warn', `${(last.differences || []).length} diferença(s)`)}</strong><small class="muted">${fmt.ago(last.finished || last.started)} · ${fmt.num(last.rows || 0)} linhas</small><div class="db-counts">${last.tables.slice(0, 60).map(t => `<div><span class="mono truncate">${t.ok ? '' : '✗ '}${esc(t.table)}</span><strong>${t.source == null ? '?' : fmt.num(t.source)} → ${t.target == null ? '?' : fmt.num(t.target)}</strong></div>`).join('')}</div>${(last.problems || []).length ? H.notice(last.problems.map(esc).join('<br>'), 'warning') : ''}</div>` : '';
    return H.panel('Migrar para PostgreSQL', `<div class="panel-body stack">${H.notice(PgUi.NOTE, 'warning')}${result}${ready ? '' : H.notice('O PostgreSQL ainda não está instalado neste servidor: instala-o primeiro na página Bases de dados.', 'info')}</div>`,
      `${H.btn('Ver plano', 'pg-migrate-plan', 'list', 'sm', attrs)}${H.btn('Migrar…', 'pg-migrate', 'database', 'primary sm', attrs + (ready ? '' : ' disabled'))}`,
      'Copia a estrutura e os dados para uma base PostgreSQL nova e compara as linhas de cada tabela. A base MariaDB não é alterada nem apagada.');
  },
  NOTE: '<strong>Antes de mudar um projeto de base:</strong> aplicações com SQL próprio do MariaDB (crases, <code>LIMIT a,b</code>, <code>IFNULL</code>, <code>ON DUPLICATE KEY</code>, funções de datas do MySQL) têm de estar prontas para PostgreSQL. '
    + 'Para a <strong>API ASP.NET</strong>, o caminho recomendado é a ferramenta <code>copy-from-mariadb</code> da própria API (valida os dados contra o modelo); usa este assistente para os outros projetos ou para experimentar. '
    + 'Vistas, triggers e procedimentos não são copiados.',

  async plan(db) {
    const h = UI.dialog({ title: 'Plano de migração', eyebrow: db, icon: 'list', size: 'lg', body: '<p class="muted">A ler a estrutura da base…</p>', footer: '<button type="button" class="button" data-close>Fechar</button>' });
    try {
      const p = await api('/dbhub/migrate/plan?db=' + encodeURIComponent(db), { force: true });
      const tables = p.tables.map(t => `<details><summary><strong class="mono">${esc(t.name)}</strong> <small class="muted">${t.columns.length} colunas · ${t.indexes} chaves/índices · ${t.foreign_keys} relações${t.primary.length ? '' : ' · sem chave primária'}</small></summary><table class="db-data"><thead><tr><th>Coluna</th><th>MariaDB</th><th>PostgreSQL</th></tr></thead><tbody>${t.columns.map(c => `<tr><td class="mono">${esc(c.name)}</td><td><code>${esc(c.source || '')}</code></td><td><code>${esc(c.type)}${c.identity ? ' identity' : ''}${c.nullable ? '' : ' not null'}${c.default != null ? ' default ' + esc(c.default) : ''}</code></td></tr>`).join('')}</tbody></table></details>`).join('');
      h.setBody(`<div class="stack"><p class="muted">${esc(p.version)} · ${p.tables.length} tabelas</p>${p.warnings.length ? H.notice('<ul class="mt-sm">' + p.warnings.map(w => `<li>${esc(w)}</li>`).join('') + '</ul>', 'warning') : ''}${tables}<details><summary>SQL que vai ser executado no PostgreSQL</summary><pre class="log db-preview">${esc(p.sql)}</pre></details></div>`);
    } catch (e) { h.setBody(H.notice(esc(e.message), 'danger')); }
  },

  async migrate(db) {
    if (!App.sites?.length) App.sites = await api('/sites').then(r => r.sites).catch(() => []);
    const name = db.toLowerCase().replace(/[^a-z0-9_]+/g, '_').replace(/^[^a-z]+/, '').slice(0, 31) || 'base';
    UI.form({ title: 'Migrar para PostgreSQL', eyebrow: db, icon: 'database', submitLabel: 'Migrar', values: { target: name.length > 1 ? name : name + '_pg', prefix: 'PG_' },
      intro: H.notice(PgUi.NOTE, 'warning'),
      fields: [
        { name: 'target', label: 'Base PostgreSQL nova', required: true, mono: true, pattern: '[a-z][a-z0-9_]{1,30}', patternMessage: 'Minúsculas, números e _ (começa por letra).', help: 'Tem de ser uma base nova: a migração nunca escreve numa base que já existe. A conta dona tem o mesmo nome.' },
        { name: 'site', label: 'Ligar ao projeto (opcional)', type: 'select', wide: true, options: [{ value: '', label: 'Nenhum: só criar a base e copiar' }, ...(App.sites || []).map(x => ({ value: x.id, label: x.name + ' · ' + x.id }))], help: 'Só se as linhas baterem certo: a ligação PostgreSQL é escrita no .env com o prefixo escolhido; a ligação MariaDB atual fica como está.' },
        { name: 'prefix', label: 'Prefixo das variáveis', mono: true, pattern: '([A-Z][A-Z0-9]{0,20}_)?', patternMessage: 'Maiúsculas terminadas em _.', showIf: d => !!d.site, help: 'PG_ escreve PG_DB_HOST… e ConnectionStrings__Pg. Vazio substituiria a ligação atual (não permitido se já existir).' },
        { name: 'restart', label: 'Reiniciar o projeto no fim', type: 'switch', value: false, showIf: d => !!d.site },
      ],
      async onSubmit(v) {
        const r = await post('/dbhub/migrate', { source: db, target: v.target, site: v.site || '', prefix: v.site ? (v.prefix || '') : 'PG_', restart: !!v.restart });
        Jobs.track(r.job_id, `Migrar ${db} → PostgreSQL`); Jobs.open(r.job_id); setTimeout(() => App.rerender(), 6000);
      } });
  },

  /* ---------- exportar PostgreSQL em .sql.gz ou .dump ---------- */
  async exporter(key, db) {
    const tables = await api(`/db/${encodeURIComponent(key)}/${encodeURIComponent(db)}/tables`, { force: true }).catch(() => []);
    const list = tables.filter(t => t.kind === 'table');
    UI.form({ title: 'Exportar base de dados', eyebrow: db, icon: 'download', submitLabel: 'Descarregar',
      intro: H.notice('O ficheiro tem todos os dados das tabelas escolhidas. Só administradores podem exportar e fica registado na auditoria.', 'warning'),
      fields: [{ name: 'format', label: 'Formato', type: 'choice', wide: true, value: 'sql', options: [{ value: 'sql', label: '.sql.gz (pg_dump, texto)', description: 'Abre-se em qualquer editor; repõe-se com psql ou importando aqui' }, { value: 'custom', label: '.dump (pg_dump -Fc)', description: 'Comprimido; repõe-se com pg_restore ou importando aqui' }] },
        { name: 'scope', label: 'O quê', type: 'choice', wide: true, value: 'all', options: [{ value: 'all', label: 'Base inteira', description: `${list.length} tabelas, com estrutura e dados` }, { value: 'some', label: 'Só algumas tabelas', description: 'Escolhe abaixo' }] },
        { type: 'html', name: 'tables', showIf: d => d.scope === 'some', html: `<div class="dbh-pick">${list.map(t => `<label class="check"><input type="checkbox" data-export-table value="${esc(t.name)}"><span class="mono">${esc(t.name)}</span><small class="faint">${fmt.num(t.rows)} linhas</small></label>`).join('') || '<p class="muted">Sem tabelas.</p>'}</div>` }],
      onChange: (d, h) => { const box = $('.dbh-pick', h.el)?.parentElement; if (box) box.hidden = d.scope !== 'some'; },
      onSubmit(v, h) {
        const chosen = v.scope === 'some' ? $$('[data-export-table]:checked', h.el).map(i => i.value) : [];
        if (v.scope === 'some' && !chosen.length) throw Error('Escolhe pelo menos uma tabela.');
        const a = document.createElement('a');
        a.href = `/api/dbhub/export?${new URLSearchParams({ key, db, tables: chosen.join(','), format: v.format })}`; a.download = '';
        document.body.append(a); a.click(); a.remove();
        UI.toast('A exportação começou: o ficheiro aparece nas transferências do navegador.', { type: 'success' });
      } });
  },
};

/* ---------- ligações às páginas existentes ---------- */
(() => {
  if (typeof Pages !== 'undefined' && Pages.databases) {
    const render = Pages.databases.render;
    Pages.databases.render = async function (ctx) {
      const html = await render.call(this, ctx);
      if (ctx.id) return html;                                  // só no índice
      const panel = PgUi.panel(await PgUi.status());
      if (!panel) return html;
      const at = html.indexOf('<div class="toolbar app-toolbar">');
      return at > 0 ? html.slice(0, at) + panel + html.slice(at) : html + panel;
    };
  }
  if (typeof DbTabs !== 'undefined') {
    const sites = DbTabs.sites;
    DbTabs.sites = async function (ctx) {
      const html = await sites.call(this, ctx);
      const c = Db.ctx;
      if (c.key !== 'mariadb' || DB_SYSTEM.has(c.name)) return html;
      const [status, last] = await Promise.all([PgUi.status(), api('/dbhub/migrate/last?db=' + encodeURIComponent(c.name), { force: true }).catch(() => ({}))]);
      return html + PgUi.migrationPanel(c.name, status, last);
    };
  }
  if (typeof DbHub !== 'undefined') {
    const exporter = DbHub.exporter;
    DbHub.exporter = function (key, db) { return String(key).startsWith('postgresql') ? PgUi.exporter(key, db) : exporter.call(this, key, db); };
  }
  if (typeof ProjectDb !== 'undefined') {
    const panel = ProjectDb.panel;
    ProjectDb.panel = async function (s) {
      let html = await panel.call(this, s);
      if (!html) return html;
      const d = await api('/dbhub/project/' + encodeURIComponent(s.id), { force: true }).catch(() => null);
      for (const l of d?.links || []) {
        const marker = html.indexOf(`data-action="db-import" data-id="${esc(s.id)}" data-prefix="${esc(l.prefix)}"`);
        const at = marker > 0 ? html.lastIndexOf('<button', marker) : -1;
        if (at > 0) html = html.slice(0, at) + PgUi.projectButtons(s.id, l) + html.slice(at);
      }
      return html;
    };
  }
  Object.assign(ACTIONS, {
    'pg-install': () => PgUi.install(),
    'pg-configure': () => PgUi.configure(),
    'pg-service': el => PgUi.service(el.dataset.op),
    'pg-project-rotate': el => PgUi.rotate(el),
    'pg-project-drop': el => PgUi.drop(el),
    'pg-migrate-plan': el => PgUi.plan(el.dataset.db),
    'pg-migrate': el => PgUi.migrate(el.dataset.db),
  });
})();
