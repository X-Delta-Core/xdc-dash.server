/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:309087a4ea6e561e - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* Bases de dados: um índice por instância (no sistema ou em Docker) e uma página por base de dados com
   explorador de tabelas, dados, estrutura, criador de tabelas, SQL, ligações e utilizadores. */

const engineKey = e => String(e || '').toLowerCase().startsWith('postgres') ? 'postgresql' : String(e || '').toLowerCase().startsWith('maria') ? 'mariadb' : null;
const ENGINE_TONE = { postgresql: 'info', mariadb: 'ok' };
/* a chave identifica onde a base corre: «postgresql», «mariadb», «postgresql@container» */
const dbKey = d => engineKey(d.engine) + (d.container ? '@' + d.instance : '');
const dbConnections = n => `${n} ${Number(n) === 1 ? 'ligação' : 'ligações'}`;
const dbHref = d => `#databases/${dbKey(d)}~${encodeURIComponent(d.name)}`;
const DB_SYSTEM = new Set(['postgres', 'mysql', 'information_schema', 'performance_schema', 'sys']);
const DB_TYPES = [['id', 'Número automático (ID)'], ['integer', 'Número inteiro'], ['bigint', 'Número inteiro grande'], ['decimal', 'Decimal (dinheiro)'], ['double', 'Decimal flutuante'],
  ['varchar', 'Texto curto'], ['text', 'Texto longo'], ['boolean', 'Sim / Não'], ['date', 'Data'], ['datetime', 'Data e hora'], ['uuid', 'UUID'], ['json', 'JSON']];

const Db = {
  ctx: null,
  url(extra = {}, drop = []) {
    const c = Db.ctx, params = new URLSearchParams(c.params);
    drop.forEach(k => params.delete(k));
    for (const [k, v] of Object.entries(extra)) { if (v === '' || v == null) params.delete(k); else params.set(k, v); }
    const text = params.toString();
    return `databases/${c.key}~${encodeURIComponent(c.name)}${text ? '?' + text : ''}`;
  },
  go(extra, drop) { App.go(Db.url(extra, drop)); },
  api(path) { return `/db/${encodeURIComponent(Db.ctx.key)}/${encodeURIComponent(Db.ctx.name)}${path}`; },
  q(params) { return new URLSearchParams(params).toString(); },
  sqlName(name) { return Db.ctx.key.startsWith('postgresql') ? `"${String(name).replace(/"/g, '""')}"` : '`' + String(name).replace(/`/g, '``') + '`'; },
  sqlRef(t) { return Db.ctx.key.startsWith('postgresql') && t.schema !== 'public' ? `${Db.sqlName(t.schema)}.${Db.sqlName(t.name)}` : Db.sqlName(t.name); },
};

function dbCard(d, biggest) {
  const k = engineKey(d.engine);
  return `<a class="db-card" href="${dbHref(d)}">${H.tile('database', ENGINE_TONE[k] || 'mute')}<span class="db-card-main"><strong>${esc(d.name)}</strong><small>${fmt.bytes(d.size)}${d.connections != null ? ` · ${dbConnections(d.connections)}` : ''}${DB_SYSTEM.has(d.name) ? ' · do sistema' : ''}</small><div class="bar ${k === 'postgresql' ? '' : 'teal'}" title="Tamanho em relação à maior base"><span data-w="${(d.size || 0) / biggest * 100}"></span></div></span>${icon('chevron')}</a>`;
}

function dbIndex(data, backups) {
  const ok = data.databases.filter(d => !d.error), errors = data.databases.filter(d => d.error);
  const groups = new Map();
  ok.forEach(d => { const key = dbKey(d); if (!groups.has(key)) groups.set(key, []); groups.get(key).push(d); });
  const total = ok.reduce((a, d) => a + (d.size || 0), 0), biggest = Math.max(1, ...ok.map(d => d.size || 0));
  const head = H.head('Bases de dados', 'Cada base de dados tem a sua página: tabelas, dados, estrutura, SQL, utilizadores e ligações.',
    `<a class="button" href="#databases/backups">${icon('download')}Backups <span class="count">${data.backups.length}</span></a>${H.btn('Nova base de dados', 'db-create', 'plus', 'primary', ok.length ? '' : 'disabled title="Instala PostgreSQL ou MariaDB no catálogo"')}`)
    + errors.map(e => H.notice(`<strong>${esc(e.engine)}${e.instance ? ' · ' + esc(e.instance) : ''}</strong>: ${esc(e.error)}`, 'warning')).join('');
  if (backups) return head + H.panel('Backups', UI.table({ id: 'backups', rows: data.backups, sort: ['created', 'desc'], columns: [{ key: 'name', label: 'Ficheiro', render: (b, q) => `<code>${highlight(b.name, q)}</code>` }, { key: 'size', label: 'Tamanho', align: 'right', render: b => fmt.bytes(b.size) }, { key: 'created', label: 'Criado', render: b => fmt.ago(b.created) }, { label: '', sort: false, align: 'right', render: b => `<a class="button tiny" href="/api/backups/${encodeURIComponent(b.name)}">${icon('download')}Descarregar</a>` }], empty: H.empty('Ainda sem backups', 'Abre uma base de dados e usa o botão Backup.', 'disk') }), '<a class="button sm" href="#databases">Voltar</a>', 'Dumps SQL guardados no servidor. Mantém também uma cópia fora dele.');
  const stats = `<div class="statusbar panel" role="group">${[['Bases de dados', ok.length], ['Instâncias', groups.size], ['Tamanho total', fmt.bytes(total)], ['Backups', data.backups.length]].map(([k, v]) => `<div class="sb-item"><small>${k}</small><strong data-tween>${v}</strong></div>`).join('')}</div>`;
  const sections = [...groups.values()].map(list => {
    const d = list[0];
    return `<section class="db-instance"><header>${H.tile(d.container ? 'box' : 'server', ENGINE_TONE[engineKey(d.engine)] || 'mute', 'sm')}<div><h2>${esc(d.engine)}</h2><p>${d.container ? `Container <a href="#containers">${esc(d.instance)}</a>` : 'Instalado diretamente neste servidor'} · ${list.length} base${list.length === 1 ? '' : 's'} · ${fmt.bytes(list.reduce((a, x) => a + (x.size || 0), 0))}</p></div></header><div class="db-grid">${[...list].sort((a, b) => DB_SYSTEM.has(a.name) - DB_SYSTEM.has(b.name) || (b.size || 0) - (a.size || 0)).map(x => dbCard(x, biggest)).join('')}</div></section>`;
  }).join('');
  return head + (ok.length ? stats + sections : H.panel('', H.empty('Sem bases de dados', 'Instala PostgreSQL ou MariaDB no catálogo, ou arranca um container de base de dados.', 'database', '<a class="button sm primary" href="#services/catalogo">Abrir catálogo</a>')));
}

Pages.databases = {
  title: 'Bases de dados',
  async render(ctx) {
    const data = await api('/databases', { force: ctx.forced });
    const mark = (ctx.id || '').indexOf('~');
    if (mark < 0) return dbIndex(data, ctx.id === 'backups');
    const key = ctx.id.slice(0, mark), name = ctx.id.slice(mark + 1);
    const current = data.databases.find(d => !d.error && dbKey(d) === key && d.name === name);
    if (!current) return H.head('Base de dados não encontrada', 'Foi removida ou o container está parado.', '<a class="button" href="#databases">Ver todas</a>');
    Db.ctx = { key, name, current, params: ctx.params };
    ctx.state = { current };
    const tab = ['tabelas', 'sql', 'ligacoes', 'utilizadores'].includes(ctx.params.get('tab')) ? ctx.params.get('tab') : 'tabelas';
    const base = `#databases/${key}~${encodeURIComponent(name)}`;
    let body;
    if (tab === 'sql') Db.ctx.tables = await api(Db.api('/tables')).catch(() => []);
    try { body = await DbTabs[tab](ctx); } catch (e) { body = H.panel('', `<div class="panel-body">${H.notice(esc(e.message), 'warning')}</div>`); }
    const where = current.container ? `Docker · ${esc(current.instance)}` : 'no servidor';
    return H.head(esc(name), `${esc(current.engine)} · ${where} · ${fmt.bytes(current.size)}${current.connections != null ? ` · ${dbConnections(current.connections)}` : ''}`,
      `${H.btn('Backup', 'backup', 'download', '', `data-engine="${esc(current.engine)}" data-container="${esc(current.container || '')}" data-name="${esc(name)}"`)}${H.btn('Nova tabela', 'db-table-new', 'plus', 'primary')}`,
      '<a href="#databases">Bases de dados</a>')
      + `<div class="tabs" role="tablist">${[['tabelas', 'Tabelas', 'list'], ['sql', 'SQL', 'terminal'], ['ligacoes', 'Ligações', 'link'], ['utilizadores', 'Utilizadores', 'users']].map(([id, l, i]) => `<a href="${base}?tab=${id}" class="${id === tab ? 'active' : ''}" role="tab">${icon(i)}${l}</a>`).join('')}</div><div id="db-body">${body}</div>`;
  },
};

const DbState = { sql: '', write: false, result: null, filter: '' };

function dbCell(value, column) {
  if (value == null) return '<span class="db-null">NULL</span>';
  if (column && column.type === 'boolean') return badge(value === 't' ? 'ok' : 'mute', value === 't' ? 'sim' : 'não');
  const text = String(value);
  return `<span class="truncate" title="${esc(text.slice(0, 300))}">${esc(text.length > 140 ? text.slice(0, 140) + '…' : text)}</span>`;
}
const NUMERIC = /int|numeric|decimal|double|real|float|serial/i;

const DbTabs = {
  async tabelas(ctx) {
    const tables = await api(Db.api('/tables'), { force: true });
    Db.ctx.tables = tables;
    const wanted = ctx.params.get('t'), schemaWanted = ctx.params.get('s');
    const table = tables.find(t => t.name === wanted && (!schemaWanted || t.schema === schemaWanted));
    Db.ctx.table = table || null;
    const schemas = [...new Set(tables.map(t => t.schema))];
    const filter = DbState.filter.toLowerCase();
    const side = `<nav class="panel db-side" aria-label="Tabelas"><div class="db-side-head"><div class="search">${icon('search')}<input type="search" id="db-filter" placeholder="Filtrar tabelas" value="${esc(DbState.filter)}" aria-label="Filtrar tabelas"></div></div><div class="db-side-list">${schemas.map(s => `${schemas.length > 1 ? `<div class="db-schema">${esc(s)}</div>` : ''}${tables.filter(t => t.schema === s).map(t => `<a class="db-item ${t === table ? 'active' : ''}" data-name="${esc(t.name.toLowerCase())}" ${filter && !t.name.toLowerCase().includes(filter) ? 'hidden' : ''} href="#${Db.url({ t: t.name, s: t.schema }, ['p', 'q', 'sort', 'dir', 'v'])}">${icon(t.kind === 'view' ? 'eye' : 'list')}<span>${esc(t.name)}</span><small>${t.kind === 'view' ? 'vista' : fmt.num(t.rows)}</small></a>`).join('')}`).join('') || '<p class="muted db-side-empty">Sem tabelas.</p>'}</div><div class="db-side-foot">${H.btn('Nova tabela', 'db-table-new', 'plus', 'sm full')}</div></nav>`;
    let main;
    if (table) {
      try { main = await dbTableView(ctx, table); } catch (e) { main = H.panel(esc(table.name), `<div class="panel-body">${H.notice(esc(e.message), 'warning')}</div>`); }
    } else if (!tables.length) {
      main = H.panel('', H.empty('Esta base de dados ainda não tem tabelas', 'Cria a primeira tabela no criador visual ou executa SQL.', 'list', H.btn('Criar tabela', 'db-table-new', 'plus', 'primary')));
    } else {
      main = H.panel('Tabelas', UI.table({ id: 'db-tables', rows: tables, sort: ['size', 'desc'], onRow: t => Db.go({ t: t.name, s: t.schema }), columns: [
        { key: 'name', label: 'Nome', render: (t, q) => `<span class="table-name">${icon(t.kind === 'view' ? 'eye' : 'list')}<strong class="mono">${highlight(t.name, q)}</strong>${schemas.length > 1 ? `<small class="faint">${esc(t.schema)}</small>` : ''}</span>` },
        { key: 'columns', label: 'Colunas', align: 'right' },
        { key: 'rows', label: 'Linhas (aprox.)', align: 'right', render: t => t.kind === 'view' ? '—' : `<span class="num">${fmt.num(t.rows)}</span>` },
        { key: 'size', label: 'Tamanho', align: 'right', render: t => fmt.bytes(t.size) },
        { key: 'indexes', label: 'Índices', align: 'right' },
      ] }), '', `${tables.filter(t => t.kind === 'table').length} tabelas · ${tables.filter(t => t.kind === 'view').length} vistas. Escolhe uma para ver os dados.`);
    }
    return `<div class="db-layout">${side}<div class="db-main">${main}</div></div>`;
  },

  sql() {
    const r = DbState.result, tables = (Db.ctx.tables || []).slice(0, 8);
    return H.panel('Consola SQL', `<div class="panel-body stack"><textarea id="db-sql" rows="9" class="mono db-editor" spellcheck="false" placeholder="SELECT * FROM utilizadores LIMIT 20;">${esc(DbState.sql)}</textarea>${tables.length ? `<div class="row wrap">${tables.map(t => `<button type="button" class="chip" data-action="db-snippet" data-sql="${esc(`SELECT * FROM ${Db.sqlRef(t)} LIMIT 50;`)}">${esc(t.name)}</button>`).join('')}</div>` : ''}<div class="row wrap"><label class="check"><span class="switch"><input type="checkbox" id="db-write" ${DbState.write ? 'checked' : ''}><span></span></span><span>Permitir escrita <small class="muted">(INSERT, UPDATE, DELETE, estrutura)</small></span></label><span class="spacer"></span><small class="faint">Ctrl + Enter · máximo 30 s · auditado</small>${H.btn('Executar', 'db-run', 'play', 'primary')}</div></div>`
      + (r ? r.error ? `<div class="panel-body">${H.notice(esc(r.error), 'danger')}</div>` : `<div class="panel-body row"><span class="badge ok">${r.rows.length} linhas</span><small class="muted">${r.ms} ms${r.truncated ? ' · limitado a 1000 linhas' : ''}</small><span class="spacer"></span>${r.rows.length ? `<button class="button tiny" data-action="db-export">${icon('download')}CSV</button>` : ''}</div>${r.columns.length ? `<div class="db-grid-wrap"><table class="db-data"><thead><tr>${r.columns.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${r.rows.slice(0, 300).map(row => `<tr>${row.map(v => `<td>${dbCell(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>` : '<div class="panel-body muted">Comando executado sem resultados para mostrar.</div>'}` : ''));
  },

  async ligacoes() {
    const links = await api(Db.api('/links'), { force: true });
    const c = Db.ctx.current, port = Db.ctx.key.startsWith('postgresql') ? 5432 : 3306, scheme = Db.ctx.key.startsWith('postgresql') ? 'postgresql' : 'mysql';
    const url = `${scheme}://UTILIZADOR:PALAVRA-PASSE@${c.container ? c.instance : '127.0.0.1'}:${port}/${Db.ctx.name}`;
    return H.panel('Como ligar', `<div class="panel-body stack">${secretBox('Formato da ligação (DATABASE_URL)', url)}<p class="muted">${c.container ? `Este endereço funciona a partir de outros containers na mesma rede Docker que <code>${esc(c.instance)}</code>.` : 'Funciona a partir de aplicações neste servidor.'} Cria ou repõe um utilizador no separador Utilizadores para obter a palavra-passe.</p></div>`)
      + H.panel('Quem usa esta base de dados', `<div class="panel-body stack">${links.length ? links.map(l => `<a class="svc-tile" href="${l.site ? '#sites/' + esc(l.site) + '?tab=ambiente' : '#apis/' + esc(l.api)}">${H.tile(l.site ? 'globe' : 'plug', l.site ? 'info' : 'ok', 'sm')}<span><strong>${esc(l.name)}</strong><small>${l.site ? 'Site / aplicação' : 'API'} · ${l.variables.map(esc).join(', ')}</small></span>${icon('chevron')}</a>`).join('') : H.empty('Nenhum projeto do painel a referencia', 'Aplicações geridas fora do painel não aparecem aqui.', 'link', '<a class="button sm" href="#apis">Ligar a uma API</a>')}</div>`, '', 'Detetado pelas variáveis de ambiente dos projetos (só os nomes; os valores nunca saem do servidor).');
  },

  async utilizadores() {
    const users = await api(Db.api('/users'), { force: true });
    const eng = Db.ctx.key, db = Db.ctx.name, pg = eng.startsWith('postgresql'), admin = Db.ctx.current.user;
    const act = u => ['postgres', 'root', 'mysql', 'mariadb.sys', 'mariadb', admin].includes(u.name) || u.super ? '<small class="faint">administração</small>' : `<div class="row-actions"><button class="button tiny" data-action="dbuser-reset" data-engine="${esc(eng)}" data-db="${esc(db)}" data-user="${esc(u.name)}">${icon('key')}Repor palavra-passe</button><button class="button tiny" data-action="dbuser-perms" data-engine="${esc(eng)}" data-db="${esc(db)}" data-user="${esc(u.name)}">${icon('shield')}Permissões</button><button class="icon-button danger" data-action="dbuser-delete" data-engine="${esc(eng)}" data-db="${esc(db)}" data-user="${esc(u.name)}" aria-label="Remover ${esc(u.name)}">${icon('trash')}</button></div>`;
    return H.panel('Utilizadores', UI.table({ id: 'db-users', rows: users, footer: false, columns: pg ? [{ key: 'name', label: 'Função', render: u => `<strong class="mono">${esc(u.name)}</strong>` }, { key: 'super', label: 'Superutilizador', render: u => u.super ? badge('warn', 'sim') : 'não' }, { key: 'login', label: 'Entra', render: u => u.login ? 'sim' : 'não' }, { key: 'valid_until', label: 'Válido até', render: u => esc(u.valid_until || '—') }, { label: '', sort: false, align: 'right', render: act }] : [{ key: 'name', label: 'Utilizador', render: u => `<strong class="mono">${esc(u.name)}</strong>` }, { key: 'host', label: 'Origem', render: u => `<code>${esc(u.host)}</code>` }, { label: '', sort: false, align: 'right', render: act }] }),
      H.btn('Novo utilizador', 'dbuser-new', 'plus', 'primary sm', `data-engine="${esc(eng)}" data-db="${esc(db)}"`), 'Cada aplicação deve ter o seu utilizador, só com o acesso de que precisa.');
  },
};

async function dbTableView(ctx, table) {
  const view = ctx.params.get('v') === 'estrutura' ? 'estrutura' : 'dados';
  const link = v => '#' + Db.url({ v }, []);
  const switcher = `<div class="button-group" role="tablist"><a class="button sm ${view === 'dados' ? 'active' : ''}" href="${link('')}">Dados</a><a class="button sm ${view === 'estrutura' ? 'active' : ''}" href="${link('estrutura')}">Estrutura</a></div>`;
  const isView = table.kind === 'view';
  if (view === 'estrutura') {
    const info = await api(Db.api('/structure?' + Db.q({ table: table.name, schema: table.schema })), { force: true });
    Db.ctx.structure = info;
    const columns = UI.table({ id: 'db-cols', rows: info.columns, search: false, footer: false, pageSize: 200, columns: [
      { key: 'name', label: 'Coluna', render: c => `<strong class="mono">${esc(c.name)}</strong> ${c.pk ? badge('info', 'chave primária') : ''} ${c.unique ? badge('mute', 'única') : ''}` },
      { key: 'type', label: 'Tipo', render: c => `<code>${esc(c.type)}</code>` },
      { key: 'nullable', label: 'Obrigatória', render: c => c.nullable ? 'não' : '<strong>sim</strong>' },
      { key: 'default', label: 'Valor por omissão', render: c => c.auto ? '<span class="faint">automático</span>' : c.default == null ? '<span class="faint">—</span>' : `<code>${esc(c.default)}</code>` },
      { label: '', sort: false, align: 'right', render: c => c.pk || isView ? '' : `<button class="icon-button danger" data-action="db-column-drop" data-column="${esc(c.name)}" aria-label="Eliminar a coluna ${esc(c.name)}">${icon('trash')}</button>` },
    ] });
    const list = (title, rows) => rows.length ? H.panel(title, `<div class="panel-body stack">${rows.map(r => `<div class="db-def"><strong class="mono">${esc(r.name)}</strong><code>${esc(r.definition)}</code></div>`).join('')}</div>`) : '';
    return H.panel(`<span class="mono">${esc(table.name)}</span>`, columns, `${switcher}${isView ? '' : H.btn('Coluna', 'db-column-new', 'plus', 'sm')}`, `${info.columns.length} colunas`)
      + list('Relações (chaves estrangeiras)', info.foreign_keys) + list('Índices', info.indexes)
      + (isView ? '' : `<section class="panel pad row wrap"><div class="grow2"><h3>Eliminar tabela</h3><p class="muted">Antes de eliminar é guardado um dump da tabela nos backups.</p></div>${H.btn('Eliminar tabela', 'db-table-drop', 'trash', 'danger')}</section>`);
  }
  const page = Number(ctx.params.get('p')) || 0, size = Number(ctx.params.get('n')) || 50, search = ctx.params.get('q') || '';
  const data = await api(Db.api('/rows?' + Db.q({ table: table.name, schema: table.schema, page, size, q: search, sort: ctx.params.get('sort') || '', dir: ctx.params.get('dir') || 'asc' })), { force: true });
  Db.ctx.data = data;
  const keyed = !isView && data.columns.some(c => c.pk);
  const from = data.total ? page * data.size + 1 : 0, to = page * data.size + data.rows.length;
  const header = data.columns.map(c => `<th class="${NUMERIC.test(c.type) ? 'num' : ''}" aria-sort="${data.sort === c.name ? (data.dir === 'desc' ? 'descending' : 'ascending') : 'none'}"><button type="button" data-action="db-sort" data-column="${esc(c.name)}"><span>${c.pk ? icon('key') : ''}${esc(c.name)}${data.sort === c.name ? `<b>${data.dir === 'desc' ? '↓' : '↑'}</b>` : ''}</span><small>${esc(c.type)}</small></button></th>`).join('');
  const body = data.rows.map((r, i) => `<tr class="clickable" data-action="db-row" data-i="${i}" tabindex="0">${r.map((v, j) => `<td class="${NUMERIC.test(data.columns[j].type) ? 'num' : ''}">${dbCell(v, data.columns[j])}</td>`).join('')}</tr>`).join('');
  return H.panel(`<span class="mono">${esc(table.name)}</span>`,
    `<div class="db-toolbar"><form id="db-search" class="search">${icon('search')}<input type="search" name="q" placeholder="Procurar em todas as colunas e premir Enter" value="${esc(search)}" aria-label="Procurar linhas"></form><span class="spacer"></span><label class="db-size">Linhas<select id="db-size">${[25, 50, 100, 200].map(n => `<option ${n === data.size ? 'selected' : ''}>${n}</option>`).join('')}</select></label>${data.rows.length ? H.btn('CSV', 'db-page-csv', 'download', 'sm') : ''}${isView ? '' : H.btn('Nova linha', 'db-row-new', 'plus', 'sm primary')}</div>`
    + (data.rows.length ? `<div class="db-grid-wrap"><table class="db-data"><thead><tr>${header}</tr></thead><tbody>${body}</tbody></table></div>` : H.empty(search ? 'Nada encontrado' : 'Tabela vazia', search ? 'Experimenta outro termo de pesquisa.' : 'Ainda não há linhas.', 'list', search ? H.btn('Limpar pesquisa', 'db-search-clear', 'close', 'sm') : ''))
    + `<div class="dt-foot"><span>${from}–${to} de ${fmt.num(data.total)}${keyed || isView ? '' : ' · sem chave primária: só leitura e inserção'}</span><div class="pager">${page ? `<a class="button tiny" href="#${Db.url({ p: page - 1 || '' })}">Anterior</a>` : ''}${to < data.total ? `<a class="button tiny" href="#${Db.url({ p: page + 1 })}">Seguinte</a>` : ''}</div></div>`,
    switcher, isView ? 'Vista (só leitura)' : `${fmt.bytes(table.size)} · ${data.columns.length} colunas · carrega numa linha para ver ou editar`);
}

/* ---------------- linhas: ver, criar, editar ---------------- */
function dbRowSheet(index) {
  const data = Db.ctx.data, table = Db.ctx.table, isNew = index == null;
  const row = isNew ? null : data.rows[index];
  const keyed = !isNew && table.kind === 'table' && data.columns.some(c => c.pk);
  const writable = isNew || keyed;
  const field = (c, i) => {
    const value = row ? row[i] : null, long = value != null && (String(value).length > 80 || /json|text/i.test(c.type));
    const cut = row && (data.clipped || []).find(x => x[0] === index && x[1] === i);
    const locked = !writable || (!isNew && c.pk) || !!cut;
    const placeholder = isNew ? (c.auto || c.default != null ? 'automático' : c.nullable ? 'NULL' : 'obrigatório') : value == null ? 'NULL' : '';
    const attrs = `data-col="${i}" ${locked ? 'readonly' : ''} placeholder="${placeholder}" spellcheck="false"`;
    return `<div class="field wide db-field"><span class="field-label"><span>${c.pk ? icon('key') : ''}${esc(c.name)}${isNew && !c.nullable && !c.auto && c.default == null ? '<span class="req">*</span>' : ''}</span><small class="faint">${esc(c.type)}</small></span>${long ? `<textarea class="mono" rows="4" ${attrs}>${esc(value ?? '')}</textarea>` : `<input class="mono" value="${esc(value ?? '')}" ${attrs}>`}${writable && !locked && c.nullable && !isNew ? `<label class="check db-nullbox"><input type="checkbox" data-null="${i}" ${value == null ? 'checked' : ''}><span>NULL</span></label>` : ''}${cut ? `<span class="help">Valor grande (${fmt.num(cut[2])} caracteres): aparece só o início e fica protegido contra alterações.${keyed ? ` <a class="section-link" href="/api${Db.api('/cell?' + Db.q({ table: table.name, schema: table.schema, column: c.name, pk: JSON.stringify(Object.fromEntries(data.columns.map((x, n) => [x.name, row[n]]).filter((_, n) => data.columns[n].pk))) }))}" download>Descarregar completo ${icon('download')}</a>` : ''}</span>` : ''}</div>`;
  };
  const h = UI.dialog({ drawer: true, size: 'lg', icon: isNew ? 'plus' : 'edit', eyebrow: table.name, title: isNew ? 'Nova linha' : writable ? 'Editar linha' : 'Ver linha', body: `<p class="form-error" hidden></p><div class="form-grid">${data.columns.map(field).join('')}</div>`,
    footer: `${keyed ? `<button type="button" class="button danger left" data-remove>${icon('trash')}Eliminar linha</button>` : ''}<button type="button" class="button" data-close>${writable ? 'Cancelar' : 'Fechar'}</button>${writable ? `<button type="button" class="button primary" data-save>${isNew ? 'Inserir' : 'Guardar'}</button>` : ''}` });
  const error = $('.form-error', h.el);
  $$('[data-col]', h.el).forEach(el => el.addEventListener('input', () => { const box = h.el.querySelector(`[data-null="${el.dataset.col}"]`); if (box) box.checked = false; }));
  const key = () => Object.fromEntries(data.columns.map((c, i) => [c.name, row[i]]).filter((_, i) => data.columns[i].pk));
  const payload = extra => JSON.stringify({ schema: table.schema, table: table.name, ...extra });
  const send = async (button, method, extra, message) => {
    button.classList.add('is-busy'); button.disabled = true; error.hidden = true;
    try {
      const r = await api(Db.api('/rows'), { method, body: payload(extra) });
      if (r.changed === 0) throw Error('A linha já não existe. Atualiza a tabela.');
      h.close(); UI.toast(message, { type: 'success' }); App.rerender();
    } catch (e) { error.textContent = e.message; error.hidden = false; button.classList.remove('is-busy'); button.disabled = false; }
  };
  $('[data-save]', h.el)?.addEventListener('click', e => {
    const values = {};
    data.columns.forEach((c, i) => {
      const input = h.el.querySelector(`[data-col="${i}"]`), isNull = h.el.querySelector(`[data-null="${i}"]`)?.checked;
      if (isNew) { if (input.value !== '') values[c.name] = input.value; return; }
      if (c.pk || input.readOnly) return;   // as células cortadas nunca são regravadas
      const next = isNull ? null : input.value;
      if (next !== row[i] && !(row[i] == null && next === '')) values[c.name] = next;
    });
    if (isNew) return send(e.currentTarget, 'POST', { values }, 'Linha inserida.');
    if (!Object.keys(values).length) { h.close(); UI.toast('Sem alterações.', { type: 'info' }); return; }
    send(e.currentTarget, 'PUT', { values, key: key() }, 'Linha atualizada.');
  });
  $('[data-remove]', h.el)?.addEventListener('click', async e => {
    const button = e.currentTarget;
    if (await UI.confirm({ title: 'Eliminar linha', danger: true, confirmLabel: 'Eliminar', icon: 'trash', message: `A linha será apagada de <strong>${esc(table.name)}</strong> de forma permanente.` })) send(button, 'DELETE', { key: key() }, 'Linha eliminada.');
  });
}

/* ---------------- criador de tabelas ---------------- */
const dbColumnRow = (c = {}, refs = []) => `<div class="db-col" data-colrow><input data-k="name" class="mono" placeholder="nome_da_coluna" value="${esc(c.name || '')}" aria-label="Nome da coluna"><select data-k="type" aria-label="Tipo">${DB_TYPES.map(([v, l]) => `<option value="${v}" ${v === (c.type || 'varchar') ? 'selected' : ''}>${l}</option>`).join('')}</select><input data-k="default" class="mono" placeholder="por omissão" value="${esc(c.default || '')}" aria-label="Valor por omissão"><select data-k="references" aria-label="Relação com outra tabela"><option value="">sem relação</option>${refs.map(r => `<option>${esc(r)}</option>`).join('')}</select><label title="Chave primária"><input type="checkbox" data-k="primary" ${c.primary ? 'checked' : ''}><span>PK</span></label><label title="Não aceita valores vazios"><input type="checkbox" data-k="required" ${c.required ? 'checked' : ''}><span>Obrig.</span></label><label title="Não aceita repetidos"><input type="checkbox" data-k="unique" ${c.unique ? 'checked' : ''}><span>Única</span></label><button type="button" class="icon-button danger" data-colremove aria-label="Retirar coluna">${icon('trash')}</button></div>`;

const dbReadColumn = el => {
  const v = k => el.querySelector(`[data-k="${k}"]`);
  return { name: v('name').value.trim(), type: v('type').value, default: v('default').value.trim(), references: v('references').value, primary: v('primary').checked, nullable: !v('required').checked, unique: v('unique').checked };
};

/* tabelas do mesmo esquema com chave primária conhecida: só se oferecem referências que fazem sentido */
async function dbReferences(schema) {
  const tables = (Db.ctx.tables || await api(Db.api('/tables'))).filter(t => t.kind === 'table' && t.schema === schema).slice(0, 40);
  const found = await Promise.all(tables.map(t => api(Db.api('/structure?' + Db.q({ table: t.name, schema }))).catch(() => null)));
  return found.filter(Boolean).flatMap(s => { const pk = s.columns.filter(c => c.pk); return pk.length === 1 ? [`${s.table}.${pk[0].name}`] : []; });
}

async function dbTableDesigner() {
  const pg = Db.ctx.key.startsWith('postgresql');
  const schema = pg ? (Db.ctx.table?.schema || 'public') : Db.ctx.name;
  const refs = await dbReferences(schema).catch(() => []);
  const start = [{ name: 'id', type: 'id', primary: true, required: true }, { name: 'nome', type: 'varchar', required: true }, { name: 'criado_em', type: 'datetime', required: true, default: 'now' }];
  const h = UI.dialog({ drawer: true, size: 'lg', cls: 'db-designer', icon: 'database', eyebrow: `${Db.ctx.name}${pg ? ' · ' + schema : ''}`, title: 'Nova tabela',
    body: `<p class="form-error" hidden></p><label class="field wide"><span class="field-label"><span>Nome da tabela<span class="req">*</span></span></span><input data-tname class="mono" placeholder="clientes" autofocus spellcheck="false"></label><div class="db-cols"><div data-collist>${start.map(c => dbColumnRow(c, refs)).join('')}</div><button type="button" class="button sm" data-coladd>${icon('plus')}Adicionar coluna</button></div><p class="muted">Em «por omissão», escreve <code>now</code> numa data para guardar o momento da criação, ou <code>uuid</code> numa coluna UUID.</p><pre class="log db-preview" data-sql hidden></pre>`,
    footer: '<button type="button" class="button" data-close>Cancelar</button><button type="button" class="button" data-preview>Ver SQL</button><button type="button" class="button primary" data-create>Criar tabela</button>' });
  const error = $('.form-error', h.el), list = $('[data-collist]', h.el), pre = $('[data-sql]', h.el);
  $('[data-coladd]', h.el).onclick = () => { list.insertAdjacentHTML('beforeend', dbColumnRow({}, refs)); list.lastElementChild.querySelector('input').focus(); };
  list.addEventListener('click', e => { const b = e.target.closest('[data-colremove]'); if (b && list.children.length > 1) b.closest('[data-colrow]').remove(); });
  list.addEventListener('change', e => {
    const row = e.target.closest('[data-colrow]');
    if (e.target.dataset.k === 'type' && e.target.value === 'id') { row.querySelector('[data-k=primary]').checked = true; row.querySelector('[data-k=required]').checked = true; }
  });
  const body = preview => {
    const name = $('[data-tname]', h.el).value.trim();
    const columns = $$('[data-colrow]', list).map(dbReadColumn).filter(c => c.name);
    if (!name) throw Error('Indica o nome da tabela.');
    if (!columns.length) throw Error('Adiciona pelo menos uma coluna.');
    return { schema, name, columns, preview };
  };
  const run = async (button, preview) => {
    error.hidden = true; button.classList.add('is-busy'); button.disabled = true;
    try {
      const data = body(preview), r = await post(Db.api('/tables'), data);
      if (preview) { pre.hidden = false; pre.textContent = r.sql; pre.scrollIntoView({ block: 'nearest' }); }
      else { h.close(); UI.toast(`Tabela ${data.name} criada.`, { type: 'success' }); App.go(Db.url({ tab: '', t: data.name, s: schema, v: 'estrutura' }, ['p', 'q', 'sort', 'dir'])); App.refreshSoon(); }
    } catch (e) { error.textContent = e.message; error.hidden = false; error.scrollIntoView({ block: 'nearest' }); }
    button.classList.remove('is-busy'); button.disabled = false;
  };
  $('[data-preview]', h.el).onclick = e => run(e.currentTarget, true);
  $('[data-create]', h.el).onclick = e => run(e.currentTarget, false);
}

async function dbColumnDesigner() {
  const table = Db.ctx.table, refs = await dbReferences(table.schema).catch(() => []);
  const h = UI.dialog({ size: 'lg', cls: 'db-designer', icon: 'plus', eyebrow: table.name, title: 'Nova coluna',
    body: `<p class="form-error" hidden></p><div class="db-cols one">${dbColumnRow({}, refs)}</div><p class="muted">Numa tabela que já tem linhas, uma coluna obrigatória precisa de um valor por omissão.</p>`,
    footer: '<button type="button" class="button" data-close>Cancelar</button><button type="button" class="button primary" data-create>Adicionar</button>' });
  const row = $('[data-colrow]', h.el), error = $('.form-error', h.el);
  row.querySelector('[data-colremove]').remove(); row.querySelector('[data-k=primary]').closest('label').remove();
  row.querySelector('[data-k=type] option[value=id]').remove();
  const read = () => { const v = k => row.querySelector(`[data-k="${k}"]`); return { name: v('name').value.trim(), type: v('type').value, default: v('default').value.trim(), references: v('references').value, primary: false, nullable: !v('required').checked, unique: v('unique').checked }; };
  $('[data-create]', h.el).onclick = async e => {
    const button = e.currentTarget; error.hidden = true; button.classList.add('is-busy'); button.disabled = true;
    try { const column = read(); if (!column.name) throw Error('Indica o nome da coluna.'); await post(Db.api('/columns'), { schema: table.schema, table: table.name, column }); h.close(); UI.toast('Coluna adicionada.', { type: 'success' }); App.rerender(); }
    catch (x) { error.textContent = x.message; error.hidden = false; button.classList.remove('is-busy'); button.disabled = false; }
  };
}

async function dbRun(button) {
  DbState.sql = $('#db-sql').value; DbState.write = $('#db-write').checked;
  if (!DbState.sql.trim()) return;
  if (DbState.write && !(await UI.confirm({ title: 'Executar com escrita', danger: true, confirmLabel: 'Executar', message: 'Este comando pode alterar dados de forma permanente.', details: [`<code>${esc(DbState.sql.slice(0, 160))}${DbState.sql.length > 160 ? '…' : ''}</code>`] }))) return;
  button.classList.add('is-busy'); button.disabled = true;
  try { DbState.result = await post(Db.api('/query'), { sql: DbState.sql, write: DbState.write }); } catch (e) { DbState.result = { error: e.message }; }
  const body = $('#db-body'); if (body) { body.innerHTML = DbTabs.sql(); hydrate(body); }
}

Object.assign(ACTIONS, {
  'db-table-new': () => dbTableDesigner(),
  'db-column-new': () => dbColumnDesigner(),
  'db-table-drop': () => { const t = Db.ctx.table; operation({ title: 'Eliminar tabela', danger: true, confirmLabel: 'Eliminar tabela', icon: 'trash', typeToConfirm: t.name, message: `A tabela <strong>${esc(t.name)}</strong> e todas as suas linhas serão eliminadas.`, details: ['É guardado um dump da tabela nos backups antes de eliminar.', 'As aplicações que usam esta tabela podem falhar.'], request: () => post(Db.api('/drop'), { schema: t.schema, table: t.name, confirm: t.name }), success: 'Tabela eliminada.' }).then(() => Db.go({}, ['t', 's', 'v', 'p', 'q'])); },
  'db-column-drop': el => { const t = Db.ctx.table, column = el.dataset.column; operation({ title: 'Eliminar coluna', danger: true, confirmLabel: 'Eliminar coluna', icon: 'trash', typeToConfirm: column, message: `A coluna <strong>${esc(column)}</strong> de <strong>${esc(t.name)}</strong> e os seus valores serão apagados.`, details: ['É guardado um dump da tabela nos backups antes de eliminar.'], request: () => post(Db.api('/drop'), { schema: t.schema, table: t.name, column, confirm: column }), success: 'Coluna eliminada.' }); },
  'db-sort': el => { const d = Db.ctx.data, column = el.dataset.column; Db.go({ sort: column, dir: d.sort === column && d.dir === 'asc' ? 'desc' : '', p: '' }); },
  'db-row': el => dbRowSheet(Number(el.dataset.i)),
  'db-row-new': async () => {
    const t = Db.ctx.table;
    if (!Db.ctx.data) Db.ctx.data = await api(Db.api('/rows?' + Db.q({ table: t.name, schema: t.schema })));
    dbRowSheet(null);
  },
  'db-search-clear': () => Db.go({ q: '', p: '' }),
  'db-page-csv': () => { const d = Db.ctx.data; downloadFile(toCSV(d.rows, d.columns.map((c, i) => [x => x[i], c.name])), `${Db.ctx.table.name}.csv`, 'text/csv'); },
  'db-snippet': el => { const box = $('#db-sql'); box.value = DbState.sql = el.dataset.sql; box.focus(); },
  'db-run': el => dbRun(el),
  'db-export': () => { const r = DbState.result; downloadFile(toCSV(r.rows, r.columns.map((c, i) => [x => x[i], c])), 'consulta.csv', 'text/csv'); },
  'db-create': async () => {
    const dbs = await api('/databases').then(r => r.databases).catch(() => []);
    const options = [...new Map(dbs.filter(d => !d.error && engineKey(d.engine)).map(d => [dbKey(d), { value: dbKey(d), label: d.engine, description: d.container ? 'Container ' + d.instance : 'Neste servidor' }])).values()];
    if (!options.length) { UI.toast('Não há nenhum motor de base de dados acessível.', { type: 'warning' }); return; }
    UI.form({ title: 'Nova base de dados', eyebrow: 'Dados', icon: 'database', submitLabel: 'Criar',
      intro: H.notice('É criado um utilizador próprio com acesso apenas a esta base de dados. A palavra-passe é gerada e mostrada uma única vez.'),
      fields: [
        { name: 'engine', label: 'Onde criar', type: 'choice', wide: true, value: options[0].value, options },
        { name: 'name', label: 'Nome da base de dados', required: true, pattern: '[a-z][a-z0-9_]{1,62}', patternMessage: 'Minúsculas, números e _ (começa por letra).', mono: true },
        { name: 'user', label: 'Utilizador', required: true, pattern: '[a-z][a-z0-9_]{1,30}', patternMessage: 'Minúsculas, números e _.', mono: true },
      ],
      onChange(d, h) { const u = $('[name=user]', h.el); if (u && !u.dataset.touched && d.name) u.value = d.name.slice(0, 26) + '_app'; },
      onOpen: h => $('[name=user]', h.el)?.addEventListener('input', e => e.target.dataset.touched = '1'),
      async onSubmit(v) { const r = await post('/db/create', v); setTimeout(() => UI.form({ title: 'Base de dados criada', eyebrow: 'Mostrado uma única vez', icon: 'lock', tone: 'ok', submitLabel: 'Já guardei', dismissible: false, intro: H.notice('Guarda a ligação num local seguro (por exemplo nas variáveis de ambiente do projeto). ' + esc(r.note || ''), 'warning'), fields: [{ name: 'url', label: 'DATABASE_URL', type: 'copy', value: r.url, wide: true }, { name: 'password', label: 'Palavra-passe', type: 'copy', value: r.password, wide: true }], onSubmit: () => true, onClose: () => App.rerender() }), 50); },
    });
  },
});

document.addEventListener('input', e => {
  if (e.target.id === 'db-filter') {
    DbState.filter = e.target.value.trim();
    const q = DbState.filter.toLowerCase();
    $$('.db-item').forEach(a => a.hidden = !!q && !a.dataset.name.includes(q));
  }
  if (e.target.id === 'db-sql') DbState.sql = e.target.value;
});
document.addEventListener('change', e => {
  if (e.target.id === 'db-size') Db.go({ n: e.target.value, p: '' });
  if (e.target.id === 'db-write') DbState.write = e.target.checked;
});
document.addEventListener('submit', e => {
  if (e.target.id !== 'db-search') return;
  e.preventDefault(); Db.go({ q: e.target.elements.q.value.trim(), p: '' });
});
document.addEventListener('keydown', e => {
  if (e.target.id === 'db-sql' && e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); $('[data-action="db-run"]')?.click(); }
  if (e.key === 'Enter' && e.target.matches?.('tr[data-action="db-row"]')) { e.preventDefault(); e.target.click(); }
});
