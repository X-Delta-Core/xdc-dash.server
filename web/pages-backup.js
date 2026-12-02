/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:625232bb4785efa9 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* Cópias de segurança: destinos (outro disco e nuvem, em simultâneo), agenda, restauro e chave de recuperação. */

const BACKUP_KINDS = {
  local: ['Outro disco', 'database', 'Disco USB, segundo disco ou partilha montada'],
  drive: ['Google Drive', 'globe', 'A tua conta Google'],
  dropbox: ['Dropbox', 'globe', 'A tua conta Dropbox'],
  onedrive: ['OneDrive', 'globe', 'Microsoft 365 ou pessoal'],
  box: ['Box', 'globe', 'A tua conta Box'],
  mega: ['MEGA', 'globe', 'Com o email e a palavra-passe MEGA'],
  s3: ['Amazon S3 e compatíveis', 'layers', 'AWS, Cloudflare R2, Wasabi, MinIO…'],
  b2: ['Backblaze B2', 'layers', 'Armazenamento de baixo custo'],
  webdav: ['Nextcloud / WebDAV', 'globe', 'Nextcloud, ownCloud ou outro WebDAV'],
  sftp: ['Outro servidor (SFTP)', 'server', 'Por SSH, com palavra-passe ou chave'],
  custom: ['Outro serviço', 'settings', 'Qualquer serviço suportado pelo rclone'],
};
const WEEKDAYS = ['Segunda-feira', 'Terça-feira', 'Quarta-feira', 'Quinta-feira', 'Sexta-feira', 'Sábado', 'Domingo'];

const authorizeSteps = (kind, name) => `<ol class="steps-list"><li>No <strong>teu computador</strong>, instala o rclone (<a href="https://rclone.org/downloads/" target="_blank" rel="noopener">rclone.org/downloads</a>).</li><li>Abre um terminal e corre <code>rclone authorize "${kind}"</code>.</li><li>O navegador abre: entra na tua conta ${name} e autoriza.</li><li>Copia o bloco que começa por <code>{"access_token"</code> e cola-o abaixo.</li></ol>`;

function destinationFields(kind, d, disks) {
  const edit = !!d, keep = edit ? 'Deixa vazio para manter o valor guardado.' : '';
  const secret = (name, label, extra = {}) => ({ name, label, type: 'password', wide: true, required: !edit, help: keep, autocomplete: 'off', ...extra });
  const folder = { name: 'folder', label: kind === 's3' || kind === 'b2' ? 'Bucket e pasta' : 'Pasta na nuvem', mono: true, wide: true, required: true, placeholder: kind === 's3' || kind === 'b2' ? 'o-meu-bucket/xdc' : 'xdc-backups' };
  if (kind === 'local') {
    const others = disks.filter(x => !x.system);
    return [
      { type: 'html', html: others.length ? `<p class="muted">Discos além do disco do sistema:</p><div class="disk-list">${others.map(x => `<button type="button" class="disk-pick" data-disk="${esc(x.mount.replace(/\/$/, '') + '/xdc')}"><strong class="mono">${esc(x.mount)}</strong><small>${fmt.bytes(x.free)} livres de ${fmt.bytes(x.total)}</small></button>`).join('')}</div>` : H.notice('Não foi encontrado outro disco montado. Podes usar uma pasta no disco do sistema, mas <strong>não protege se o disco avariar</strong>: junta também um destino na nuvem.', 'warning') },
      { name: 'path', label: 'Pasta de destino', required: true, mono: true, wide: true, placeholder: '/mnt/backup/xdc', help: 'Caminho completo. Se for um disco externo, tem de estar montado.' },
    ];
  }
  if (kind === 'mega') return [{ name: 'user', label: 'Email', required: true, wide: true, autocomplete: 'off' }, secret('password', 'Palavra-passe'), folder];
  if (kind === 'drive' || kind === 'dropbox' || kind === 'box') return [
    { type: 'html', html: authorizeSteps(kind, BACKUP_KINDS[kind][0]) },
    secret('token', 'Código de autorização', { type: 'textarea', rows: 4, mono: true, placeholder: '{"access_token":"…"}', trim: true }), folder];
  if (kind === 'onedrive' || kind === 'custom') return [
    { type: 'html', html: `<ol class="steps-list"><li>No <strong>teu computador</strong> corre <code>rclone config</code> e cria a ligação${kind === 'onedrive' ? ' do tipo «Microsoft OneDrive»' : ''}.</li><li>Depois corre <code>rclone config show NOME</code>.</li><li>Copia o bloco completo e cola-o abaixo.</li></ol>` },
    secret('config', 'Configuração rclone', { type: 'textarea', rows: 7, mono: true, placeholder: '[remote]\ntype = …', trim: true }), folder];
  if (kind === 's3') return [
    { name: 'provider', label: 'Fornecedor', type: 'select', options: ['AWS', 'Cloudflare', 'Wasabi', 'Minio', 'DigitalOcean', 'Other'].map(v => ({ value: v, label: v })) },
    { name: 'region', label: 'Região', mono: true, placeholder: 'eu-west-1' },
    { name: 'endpoint', label: 'Endpoint (fora da AWS)', mono: true, wide: true, placeholder: 'https://…' },
    { name: 'access_key_id', label: 'Chave de acesso', required: true, mono: true, wide: true, autocomplete: 'off' }, secret('secret_access_key', 'Chave secreta'), folder];
  if (kind === 'b2') return [{ name: 'account', label: 'ID da chave (keyID)', required: true, mono: true, wide: true, autocomplete: 'off' }, secret('key', 'Chave (applicationKey)'), folder];
  if (kind === 'webdav') return [
    { name: 'url', label: 'Endereço WebDAV', required: true, mono: true, wide: true, placeholder: 'https://nuvem.exemplo.com/remote.php/dav/files/utilizador' },
    { name: 'vendor', label: 'Tipo', type: 'select', options: [['nextcloud', 'Nextcloud'], ['owncloud', 'ownCloud'], ['other', 'Outro']].map(([value, label]) => ({ value, label })) },
    { name: 'user', label: 'Utilizador', required: true, autocomplete: 'off' }, secret('password', 'Palavra-passe ou palavra-passe de aplicação'), folder];
  return [
    { name: 'host', label: 'Servidor', required: true, mono: true, placeholder: 'backup.exemplo.com' },
    { name: 'port', label: 'Porta', type: 'number', min: 1, max: 65535, value: 22 },
    { name: 'user', label: 'Utilizador', required: true, mono: true, autocomplete: 'off' },
    { name: 'password', label: 'Palavra-passe', type: 'password', autocomplete: 'off', help: 'Ou indica uma chave abaixo.' },
    { name: 'key_file', label: 'Chave privada neste servidor', mono: true, wide: true, placeholder: '/root/.ssh/id_ed25519' }, folder];
}

function destinationForm(kind, d) {
  const data = App.backupCenter, [title] = BACKUP_KINDS[kind];
  const handle = UI.form({
    title: d ? 'Editar ' + d.name : 'Ligar ' + title, icon: BACKUP_KINDS[kind][1], size: 'lg', submitLabel: d ? 'Guardar' : 'Ligar e testar',
    values: d ? { name: d.name, path: d.path || '', folder: d.folder || 'xdc-backups' } : { name: title, folder: kind === 's3' || kind === 'b2' ? '' : 'xdc-backups' },
    fields: [{ name: 'name', label: 'Nome', required: true, wide: true, maxlength: 60 }, ...destinationFields(kind, d, data.disks)],
    async onSubmit(v) {
      const { name, path = '', folder = 'xdc-backups', ...rest } = v;
      const fields = Object.fromEntries(Object.entries(rest).filter(([, x]) => x !== '' && x != null).map(([k, x]) => [k, String(x)]));
      await saveDestination({ id: d?.id || null, name, kind, enabled: d ? d.enabled : true, path, folder, fields });
    },
  });
  handle?.el?.addEventListener('click', e => { const pick = e.target.closest('[data-disk]'); if (pick) { const input = $('[name=path]', handle.el); input.value = pick.dataset.disk; input.focus(); } });
}

async function saveDestination(body) {
  const r = await post('/backup/center/destinations', body);
  App.rerender();
  if (r.tools.restic) { const t = await post(`/backup/center/destinations/${r.saved}/test`); Jobs.track(t.job_id, 'Teste de ' + body.name); setTimeout(() => Jobs.open(t.job_id), 200); }
  else UI.toast('Destino guardado.', { type: 'success' });
}

/* ---------------- ligação guiada: entrar na conta, escolher a pasta ou o disco ---------------- */
const OAUTH_KINDS = { drive: 'Google', dropbox: 'Dropbox', onedrive: 'Microsoft', box: 'Box' };
const after = fn => setTimeout(fn, 190);
const spaceLine = x => x && x.free != null && x.total ? `${fmt.bytes(x.free)} livres de ${fmt.bytes(x.total)}` : '';

function folderPicker({ title, eyebrow, icon: ico, start = '', root = '', list, mkdir, space, manual = false, note = '', onPick, onClose }) {
  let path = start, done = false, info = '';
  const h = UI.dialog({ title, eyebrow, icon: ico, size: 'lg', body: H.skeleton(), footer: `<span class="left faint" data-space></span><button type="button" class="button" data-new>${icon('plus')}Nova pasta</button><button type="button" class="button primary" data-use>${icon('check')}Usar esta pasta</button>`, onClose: () => { if (!done) onClose?.(); } });
  const load = async next => {
    h.setBody(H.skeleton());
    try {
      const r = await list(next);
      path = r.path;
      const rel = path.slice(root.length).split('/').filter(Boolean), base = root.replace(/\/$/, '');
      const crumbs = `<div class="file-breadcrumb" translate="no">${icon('folder')}<button type="button" data-go="${esc(root)}">${esc(root || 'Início')}</button>${rel.map((part, i) => `<span class="faint">/</span><button type="button" data-go="${esc((base ? base + '/' : root.startsWith('/') ? '/' : '') + rel.slice(0, i + 1).join('/'))}">${esc(part)}</button>`).join('')}</div>`;
      const rows = r.folders.map(name => `<button type="button" class="xp-row" data-go="${esc(path ? path.replace(/\/$/, '') + '/' + name : name)}">${icon('folder')}<span translate="no">${esc(name)}</span><small></small></button>`).join('');
      h.setBody((note ? H.notice(esc(note), 'warning') : '') + crumbs + `<div class="xp-list">${rows || H.empty('Sem subpastas', 'Podes usar esta pasta ou criar uma nova.', 'folder')}</div>`
        + (manual ? `<label class="field">Ou escreve o caminho<input class="mono" data-manual value="${esc(path)}" placeholder="o-meu-bucket/xdc"></label>` : ''));
      info = spaceLine(r) || info;
      setText($('[data-space]', h.el), info);
    } catch (e) { h.setBody(H.notice(esc(e.message), 'danger') + `<button type="button" class="button" data-go="${esc(root)}">${icon('arrow-left')}Voltar ao início</button>`); }
  };
  h.el.addEventListener('click', e => { const go = e.target.closest('[data-go]'); if (go) load(go.dataset.go); });
  $('[data-new]', h.el).onclick = () => UI.form({ title: 'Nova pasta', eyebrow: path || 'Início', icon: 'folder', size: 'sm', submitLabel: 'Criar pasta', fields: [{ name: 'name', label: 'Nome', required: true, wide: true, mono: true, maxlength: 80 }], async onSubmit(v) { const r = await mkdir(path, v.name); load(r.path); } });
  $('[data-use]', h.el).onclick = () => { const typed = $('[data-manual]', h.el)?.value.trim(); const chosen = typed && typed !== path ? typed : path; done = true; h.close(); after(() => onPick(chosen)); };
  space?.().then(x => { info = spaceLine(x); setText($('[data-space]', h.el), info); }).catch(() => { });
  load(path);
}

function cloudFolder(source, { title, kind, start = '', warning = '', onPick, onClose }) {
  const bucket = kind === 's3' || kind === 'b2';
  folderPicker({
    title: 'Escolher a pasta', eyebrow: title, icon: 'folder', start, manual: bucket, note: warning, onPick: p => {
      if (bucket && !p) { UI.toast('Escolhe ou escreve o bucket.', { type: 'warning' }); cloudFolder(source, { title, kind, warning, onPick, onClose }); return; }
      onPick(p || 'xdc-backups');
    }, onClose,
    list: path => post(`/backup/center/browse/${source}`, { path }),
    mkdir: (path, name) => post(`/backup/center/browse/${source}/mkdir`, { path, name }),
    space: () => post(`/backup/center/browse/${source}/space`),
  });
}

function nameDestination(kind, session, target) {
  const local = kind === 'local', [title] = BACKUP_KINDS[kind];
  UI.form({
    title: 'Guardar destino', eyebrow: title, icon: BACKUP_KINDS[kind][1], submitLabel: 'Guardar e testar', values: { name: title },
    intro: H.notice(`As cópias ficam em <code class="break">${esc(local ? target.replace(/\/$/, '') + '/xdc-backups' : target)}</code>`, 'success', 'folder'),
    fields: [{ name: 'name', label: 'Nome', required: true, wide: true, maxlength: 60 }],
    onSubmit: v => saveDestination({ name: v.name, kind, enabled: true, path: local ? target : '', folder: local ? 'xdc-backups' : target, session, fields: {} }),
  });
}

function pickedCloud(kind, session, warning) {
  const cancel = () => post(`/backup/center/connect/${session}/cancel`).catch(() => { });
  cloudFolder(session, { title: BACKUP_KINDS[kind][0], kind, warning, onClose: cancel, onPick: folder => nameDestination(kind, session, folder) });
}

function connectAccount(kind) {
  const provider = OAUTH_KINDS[kind];
  let sid = null, timer = null, ready = false;
  const h = UI.dialog({
    title: 'Ligar ' + BACKUP_KINDS[kind][0], icon: BACKUP_KINDS[kind][1], size: 'lg', onClose: () => { clearInterval(timer); if (sid && !ready) post(`/backup/center/connect/${sid}/cancel`).catch(() => { }); },
    body: `<div class="connect-flow"><p class="muted">Entras na página oficial do fornecedor. A tua palavra-passe nunca passa pelo painel.</p>`
      + `<details class="connect-adv"><summary>Usar a minha própria aplicação (opcional)</summary><p class="muted">Útil se o limite partilhado do rclone for atingido.</p><div class="form-grid"><label class="field">ID da aplicação<input class="mono" data-cid autocomplete="off"></label><label class="field">Segredo<input class="mono" type="password" data-csecret autocomplete="off"></label></div></details>`
      + `<button type="button" class="button primary lg" data-signin>${icon('key')}Entrar com ${provider}</button><div data-step></div>`
      + `<button type="button" class="button ghost sm" data-manual-code>Tenho um código do rclone (avançado)</button></div>`,
  });
  const finish = r => { if (ready) return; ready = true; clearInterval(timer); h.close(); after(() => pickedCloud(kind, r.session, r.warning)); };
  const fail = e => { $('[data-step]', h.el).innerHTML = H.notice(esc(e.message), 'danger'); };
  h.el.addEventListener('click', async e => {
    if (e.target.closest('[data-manual-code]')) { h.close(); after(() => destinationForm(kind)); return; }
    const signin = e.target.closest('[data-signin]'), confirm = e.target.closest('[data-confirm]');
    if (signin) {
      signin.disabled = true;
      $('[data-step]', h.el).innerHTML = H.skeleton();
      try {
        const r = await api('/backup/center/connect', { method: 'POST', timeout: 60000, body: JSON.stringify({ kind, fields: { client_id: $('[data-cid]', h.el).value.trim(), client_secret: $('[data-csecret]', h.el).value.trim() } }) });
        sid = r.session;
        $('[data-step]', h.el).innerHTML = `<ol class="steps-list"><li><a class="button primary" href="${esc(r.auth_url)}" target="_blank" rel="noopener noreferrer">${icon('external')}Abrir a página de entrada</a></li><li>Entra na tua conta e autoriza o acesso.</li><li>No fim o navegador vai para um endereço <code>127.0.0.1:53682</code> que normalmente <strong>não abre</strong>. É esperado.</li><li>Copia esse endereço completo da barra do navegador e cola-o aqui:</li></ol>`
          + `<textarea class="mono" rows="3" data-redirect placeholder="http://127.0.0.1:53682/?state=…&code=…"></textarea><button type="button" class="button primary" data-confirm>${icon('check')}Concluir ligação</button><div data-result></div>`;
        clearInterval(timer);
        timer = setInterval(async () => { try { const s = await api(`/backup/center/connect/${sid}`, { force: true, noCache: true }); if (s.state === 'ready') finish(s); } catch { clearInterval(timer); } }, 3000);
      } catch (err) { fail(err); }
      signin.disabled = false;
    }
    if (confirm) {
      confirm.disabled = true;
      try { finish(await api(`/backup/center/connect/${sid}/finish`, { method: 'POST', timeout: 70000, body: JSON.stringify({ url: $('[data-redirect]', h.el).value.trim() }) })); }
      catch (err) { $('[data-result]', h.el).innerHTML = H.notice(esc(err.message), 'danger'); confirm.disabled = false; }
    }
  });
}

function connectKeys(kind) {
  const [title, ico] = BACKUP_KINDS[kind];
  let result = null;
  UI.form({
    title: 'Ligar ' + title, icon: ico, size: 'lg', submitLabel: 'Ligar e escolher a pasta',
    fields: destinationFields(kind, null, []).filter(f => f.name !== 'folder'),
    async onSubmit(v) {
      const fields = Object.fromEntries(Object.entries(v).filter(([, x]) => x !== '' && x != null).map(([k, x]) => [k, String(x)]));
      result = await api('/backup/center/connect', { method: 'POST', timeout: 90000, body: JSON.stringify({ kind, fields }) });
      after(() => pickedCloud(kind, result.session, result.warning));
    },
  });
}

function localBrowser(mount, start, onPick) {
  folderPicker({
    title: 'Escolher a pasta no disco', eyebrow: mount, icon: 'database', root: mount, start: start || mount, onPick,
    list: path => post('/backup/center/disks/folders', { path: path || mount }),
    mkdir: (path, name) => post('/backup/center/disks/mkdir', { path, name }),
  });
}

async function connectDisk(onPick = path => nameDestination('local', null, path)) {
  const h = UI.dialog({ title: 'Escolher o disco', icon: 'database', size: 'lg', body: H.skeleton(), footer: `<button type="button" class="button" data-again>${icon('refresh')}Procurar outra vez</button><button type="button" class="button" data-type>Escrever o caminho</button>` });
  let disks = [];
  const card = (d, i) => {
    const used = d.total ? Math.round((1 - d.free / d.total) * 100) : 0;
    const name = d.label || d.model || d.device;
    const tag = d.system ? badge('warn', 'Disco do sistema') : d.state === 'ready' ? badge('ok', 'Pronto') : d.state === 'mountable' ? badge('info', 'Por montar') : badge('mute', 'Não utilizável');
    return `<button type="button" class="disk-card ${d.state}" data-i="${i}" ${d.state === 'unusable' ? 'disabled' : ''}><span class="disk-head">${H.tile(d.transport === 'usb' ? 'upload' : 'database', d.system ? 'warn' : 'info', 'sm')}<span class="grow2"><strong translate="no">${esc(name)}</strong><small translate="no">${esc([d.mount || d.device, d.fstype, d.transport?.toUpperCase()].filter(Boolean).join(' · '))}</small></span>${tag}</span>`
      + (d.total ? `<progress max="100" value="${used}"></progress><small>${spaceLine(d)}</small>` : `<small>${fmt.bytes(d.size)}${d.note ? ' · ' + esc(d.note) : ''}</small>`) + '</button>';
  };
  const load = async () => {
    h.setBody(H.skeleton());
    try {
      disks = (await post('/backup/center/disks')).disks;
      h.setBody((disks.some(d => !d.system && d.state !== 'unusable') ? '<p class="muted">Escolhe onde guardar as cópias.</p>' : H.notice('Não há outro disco utilizável. Liga um disco USB ou um segundo disco e carrega em «Procurar outra vez». No disco do sistema as cópias <strong>não protegem se ele avariar</strong>.', 'warning'))
        + `<div class="disk-cards">${disks.map(card).join('')}</div>`);
    } catch (e) { h.setBody(H.notice(esc(e.message), 'danger')); }
  };
  h.el.addEventListener('click', async e => {
    if (e.target.closest('[data-again]')) return load();
    if (e.target.closest('[data-type]')) { h.close(); after(() => destinationForm('local')); return; }
    const pick = e.target.closest('[data-i]');
    if (!pick || pick.disabled) return;
    const d = disks[+pick.dataset.i];
    h.close();
    if (d.state === 'ready') { after(() => localBrowser(d.mount, d.system ? '/srv' : d.mount, onPick)); return; }
    after(async () => {
      const ok = await UI.confirm({ title: 'Montar este disco?', icon: 'database', confirmLabel: 'Montar', message: `O disco <code>${esc(d.label || d.device)}</code> é montado em <code>/mnt</code> e volta a ser montado em cada arranque. Nada é formatado nem apagado.` });
      if (!ok) return;
      try { const r = await post('/backup/center/disks/mount', { uuid: d.uuid }); UI.toast('Disco montado.', { type: 'success' }); after(() => localBrowser(r.mount, r.mount, onPick)); }
      catch (err) { UI.toast(err.message, { type: 'error' }); }
    });
  });
  load();
}

function changeFolder(d) {
  const save = value => UI.confirm({ title: 'Mudar a pasta?', icon: 'folder', confirmLabel: 'Mudar', message: 'As próximas cópias começam de novo na pasta escolhida. As antigas ficam onde estão.' })
    .then(ok => ok && saveDestination({ id: d.id, name: d.name, kind: d.kind, enabled: d.enabled, path: d.kind === 'local' ? value : '', folder: d.kind === 'local' ? 'xdc-backups' : value, fields: {} }).catch(e => UI.toast(e.message, { type: 'error' })));
  if (d.kind === 'local') connectDisk(save);
  else cloudFolder(d.id, { title: d.name, kind: d.kind, start: d.folder, onPick: save });
}

function connectDestination(kind) {
  if (kind === 'local') connectDisk();
  else if (OAUTH_KINDS[kind]) connectAccount(kind);
  else if (kind === 'custom') destinationForm(kind);
  else connectKeys(kind);
}

function backupHero(data) {
  const s = data.status, none = !data.destinations.length;
  const [tone, ico, title] = data.running ? ['info', 'refresh', 'Cópia em curso…'] : s.failed ? ['bad', 'x-circle', 'A última cópia falhou'] : s.overdue ? ['warn', 'warning', 'Há cópias em atraso'] : none ? ['warn', 'warning', 'O servidor ainda não está protegido'] : !data.plan.enabled ? ['warn', 'warning', 'As cópias automáticas estão desligadas'] : s.last ? ['ok', 'shield-check', 'Servidor protegido'] : ['info', 'shield', 'Pronto: a primeira cópia está agendada'];
  const facts = [s.last ? `Última cópia ${fmt.ago(s.last)}` : 'Ainda sem cópias', data.plan.enabled && s.next ? `Próxima ${fmt.date(s.next)}` : '', `${data.destinations.filter(d => d.enabled).length} destino(s) ativo(s)`].filter(Boolean);
  return `<section class="panel backup-hero">${H.tile(ico, tone)}<div class="grow2"><h2>${title}</h2><p class="muted">${facts.map(esc).join(' · ')}</p></div>${data.tools.restic && !none ? H.btn('Fazer cópia agora', 'bk-run', 'play', 'primary', data.running ? 'disabled' : '') : ''}</section>`
    + (s.local_only ? H.notice('Todas as cópias ficam no mesmo disco do servidor. Junta outro disco ou uma conta de nuvem para sobreviver a uma avaria.', 'warning') : '');
}

function destinationCard(d) {
  const [kind, ico] = BACKUP_KINDS[d.kind] || BACKUP_KINDS.custom, last = d.last;
  const state = !d.enabled ? badge('mute', 'Em pausa') : !last ? badge('info', 'Sem cópias') : last.ok ? badge('ok', 'Em dia') : badge('bad', 'Falhou');
  return `<article class="dest-card"><header>${H.tile(ico, last && !last.ok ? 'bad' : 'info', 'sm')}<div class="grow2"><strong translate="no">${esc(d.name)}</strong><small>${esc(kind)}</small></div>${state}</header>`
    + `<code class="break">${esc(d.kind === 'local' ? d.path : d.folder)}</code>`
    + `<p class="muted">${last ? (last.ok ? `${fmt.ago(last.time)} · ${fmt.bytes(last.size || 0)} protegidos · ${fmt.bytes(last.added || 0)} novos` : esc((last.error || '').slice(0, 160))) : 'A primeira cópia envia tudo; as seguintes só o que mudar.'}${d.same_disk ? ' · mesmo disco do sistema' : ''}</p>`
    + `<footer><button class="button sm" data-action="bk-run" data-id="${d.id}">${icon('play')}Copiar agora</button><button class="button sm" data-action="bk-restore" data-id="${d.id}">${icon('refresh')}Restaurar</button><span class="grow2"></span>${d.kind === 'custom' ? '' : `<button class="icon-button" data-action="bk-folder" data-id="${d.id}" aria-label="Mudar a pasta" title="Mudar a pasta">${icon('folder')}</button>`}<button class="icon-button" data-action="bk-test" data-id="${d.id}" aria-label="Testar ligação" title="Testar ligação">${icon('check-circle')}</button><button class="icon-button" data-action="bk-edit" data-id="${d.id}" aria-label="Editar destino" title="Editar">${icon('edit')}</button><button class="icon-button danger" data-action="bk-remove" data-id="${d.id}" aria-label="Remover destino" title="Remover">${icon('trash')}</button></footer></article>`;
}

function planPanel(data) {
  const p = data.plan, inc = p.include;
  const check = (name, label, help, on) => `<label class="check"><input type="checkbox" name="${name}" ${on ? 'checked' : ''}><span><strong>${label}</strong><small>${help}</small></span></label>`;
  const field = (label, control, hidden = false) => `<label class="field" ${hidden ? 'hidden' : ''}>${label}${control}</label>`;
  const num = (name, label, value, min, max) => field(label, `<input type="number" name="${name}" min="${min}" max="${max}" value="${value}">`);
  return `<section class="panel pad stack"><div class="row"><div class="grow2"><h2>Cópias automáticas</h2><p class="muted">Cifradas, comprimidas e incrementais: depois da primeira, só segue o que mudou.</p></div>${switchBtn(p.enabled, 'bk-master', 'aria-label="Cópias automáticas"')}</div>`
    + `<form id="bk-plan" class="stack"><div class="form-grid">${field('Frequência', `<select name="every">${[['hourly', 'De hora a hora'], ['daily', 'Todos os dias'], ['weekly', 'Todas as semanas']].map(([v, l]) => `<option value="${v}" ${p.every === v ? 'selected' : ''}>${l}</option>`).join('')}</select>`)}${field('Hora', `<input type="time" name="at" value="${esc(p.at)}">`)}${field('Dia da semana', `<select name="weekday">${WEEKDAYS.map((l, i) => `<option value="${i}" ${p.weekday === i ? 'selected' : ''}>${l}</option>`).join('')}</select>`, p.every !== 'weekly')}</div>`
    + `<div class="bk-include">${check('databases', 'Bases de dados', 'Dumps de PostgreSQL e MariaDB, também em containers', inc.databases)}${check('panel', 'Painel', 'Definições, contas, chaves e segredos', inc.panel)}${check('sites', 'Sites e stacks', 'Ficheiros publicados pelo painel', inc.sites)}${check('web', 'Nginx e certificados', 'Virtual hosts, Let’s Encrypt e cron', inc.web)}${check('volumes', 'Volumes Docker', 'Ficheiros dos containers; as bases de dados já vão nos dumps', inc.volumes)}</div>`
    + field('Outras pastas (uma por linha)', `<textarea name="paths" rows="3" class="mono" placeholder="/srv/app/uploads">${esc((inc.paths || []).join('\n'))}</textarea>`)
    + `<div class="form-grid">${num('daily', 'Guardar cópias diárias', p.keep.daily, 1, 90)}${num('weekly', 'Semanais', p.keep.weekly, 0, 52)}${num('monthly', 'Mensais', p.keep.monthly, 0, 60)}</div></form>`
    + `<div class="row end">${H.btn('Guardar agenda', 'bk-plan-save', 'check', 'primary')}</div></section>`;
}

SettingsTabs.backups = async function () {
  const [data, legacy, dbs] = await Promise.all([api('/backup/center', { force: true }), api('/backup/schedule', { force: true }), api('/databases').catch(() => ({ databases: [] }))]);
  App.backupCenter = data; App.dbList = dbs.databases;
  const missing = ['restic', 'rclone'].filter(t => !data.tools[t]);
  const setup = missing.length ? `<section class="panel pad stack"><div><h2>Preparar o motor de cópias</h2><p class="muted"><code>restic</code> faz cópias cifradas e incrementais; <code>rclone</code> liga à nuvem. São pacotes oficiais da distribuição.</p></div><div class="row wrap">${missing.map(t => `<button type="button" class="button primary" data-action="bk-install" data-name="${t}">${icon('download')}Instalar ${t}</button>`).join('')}</div></section>` : '';
  const dests = `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Destinos</h2><p class="muted">Podes usar vários ao mesmo tempo, por exemplo outro disco e o Google Drive.</p></div>${H.btn('Adicionar destino', 'bk-add', 'plus', 'primary')}</div>${data.destinations.length ? `<div class="dest-grid">${data.destinations.map(destinationCard).join('')}</div>` : H.empty('Sem destinos', 'Junta um disco ou uma conta de nuvem para começar.', 'database')}</section>`;
  const keyPanel = data.has_key ? `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Chave de recuperação</h2><p class="muted">Sem esta chave ninguém consegue ler as cópias, nem tu. Guarda-a fora deste servidor.</p></div>${data.key_saved ? badge('ok', 'Já consultada') : badge('warn', 'Ainda por guardar')}</div><div class="row wrap">${H.btn('Mostrar chave', 'bk-key', 'key')}${H.btn('Usar uma chave existente', 'bk-key-import', 'upload')}</div></section>`
    : `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Recuperar um servidor antigo</h2><p class="muted">Se já tens cópias feitas pelo XDC Control, importa a chave antes de ligares o destino.</p></div>${H.btn('Usar uma chave existente', 'bk-key-import', 'upload')}</div></section>`;
  const files = legacy.files || [];
  const dumps = `<section class="panel"><div class="panel-head"><div><h2>Dumps manuais de bases de dados</h2><p>Criados nas páginas de bases de dados e antes de cada restauro.</p></div></div>${files.length ? UI.table({ id: 'backup-files', rows: files, footer: false, columns: [
    { key: 'name', label: 'Ficheiro', render: (f, q) => `<span class="table-name">${H.tile('database', 'info', 'sm')}<strong class="mono">${highlight(f.name, q)}</strong></span>` },
    { key: 'size', label: 'Tamanho', align: 'right', render: f => fmt.bytes(f.size) },
    { key: 'created', label: 'Criado', render: f => `${fmt.ago(f.created)}<small>${fmt.date(f.created)}</small>` },
    { label: '', sort: false, align: 'right', render: f => `<div class="row-actions"><a class="icon-button" href="/api/backups/${encodeURIComponent(f.name)}" aria-label="Descarregar ${esc(f.name)}">${icon('download')}</a><button class="button tiny" data-action="backup-restore" data-name="${esc(f.name)}">${icon('refresh')}Restaurar</button><button class="icon-button danger" data-action="backup-delete" data-name="${esc(f.name)}" aria-label="Apagar ${esc(f.name)}">${icon('trash')}</button></div>` },
  ] }) : `<div class="panel-body">${H.empty('Sem dumps', 'Cria um backup numa base de dados.', 'database')}</div>`}</section>`;
  const old = legacy.enabled ? `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Agenda antiga ainda ligada</h2><p class="muted">A agenda só de bases de dados da versão anterior continua a correr. Com as cópias automáticas já não é precisa.</p></div>${H.btn('Desligar agenda antiga', 'bk-legacy-off', 'stop')}</div></section>` : '';
  return backupHero(data) + setup + dests + planPanel(data) + keyPanel + old + dumps;
};

async function restoreDrawer(id) {
  const d = App.backupCenter.destinations.find(x => x.id === id);
  const h = UI.dialog({ drawer: true, size: 'lg', title: 'Restaurar', eyebrow: d.name, icon: 'refresh', body: H.skeleton() });
  const fail = e => h.setBody(H.notice(esc(e.message), 'danger'));
  const list = async () => {
    const rows = await api(`/backup/center/destinations/${id}/snapshots`, { force: true });
    h.setBody(rows.length ? `<p class="muted">Escolhe o momento a que queres voltar.</p><div class="snap-list">${rows.map(s => `<button type="button" class="snap-row" data-snap="${esc(s.id)}">${icon('clock')}<span><strong>${esc(new Date(s.time).toLocaleString(LOCALE))}</strong><small translate="no">${esc(s.id)} · ${esc(s.host || '')}${s.size ? ' · ' + fmt.bytes(s.size) : ''}</small></span>${icon('chevron')}</button>`).join('')}</div>` : H.empty('Ainda sem cópias', 'Faz a primeira cópia para este destino.', 'database'));
  };
  const open = async snap => {
    h.setBody(H.skeleton());
    const r = await api(`/backup/center/destinations/${id}/snapshots/${snap}`, { force: true });
    h.setBody(`<button type="button" class="button sm" data-back>${icon('arrow-left')}Todas as cópias</button>`
      + `<h3 class="wtitle">Bases de dados</h3>${r.databases.length ? `<div class="snap-list">${r.databases.map(x => `<div class="snap-row">${icon('database')}<span><strong translate="no">${esc(x.database)}</strong><small translate="no">${esc(x.engine)} · ${esc(x.instance)} · ${fmt.bytes(x.size || 0)}</small></span><button type="button" class="button sm" data-db="${esc(x.file)}" data-dbname="${esc(x.database)}" data-engine="${x.engine}" data-snapid="${esc(snap)}">Repor</button></div>`).join('')}</div>` : '<p class="muted">Esta cópia não tem bases de dados.</p>'}`
      + `<h3 class="wtitle">Ficheiros</h3><p class="muted">São extraídos para uma pasta nova no servidor; nada é substituído.</p><label class="field">Só esta pasta ou ficheiro (opcional)<input class="mono" data-include placeholder="/srv/xdc/sites"></label><button type="button" class="button primary" data-files="${esc(snap)}">${icon('download')}Recuperar ficheiros</button>`);
  };
  const track = (r, title) => { h.close(); Jobs.track(r.job_id, title); Jobs.open(r.job_id); };
  h.el.addEventListener('click', async e => {
    const snap = e.target.closest('[data-snap]'), files = e.target.closest('[data-files]'), db = e.target.closest('[data-db]');
    try {
      if (snap) await open(snap.dataset.snap);
      else if (e.target.closest('[data-back]')) { h.setBody(H.skeleton()); await list(); }
      else if (files) track(await post('/backup/center/restore', { destination: id, snapshot: files.dataset.files, include: $('[data-include]', h.el).value.trim() }), 'Recuperar ficheiros');
      else if (db) {
        const engine = db.dataset.engine === 'postgres' ? 'PostgreSQL' : 'MariaDB / MySQL';
        const targets = (App.dbList || []).filter(x => x.name && x.engine === engine);
        if (!targets.length) { UI.toast('Não há bases de dados deste motor neste servidor.', { type: 'warning' }); return; }
        const same = targets.find(x => x.name === db.dataset.dbname) || targets[0];
        UI.form({
          title: 'Repor base de dados', icon: 'refresh', submitLabel: 'Repor', intro: H.notice('<strong>Os dados da base escolhida são substituídos.</strong> Antes disso é guardado um dump «pre-restore» do estado atual.', 'danger'),
          values: { target: `${same.name}|${same.container || ''}` },
          fields: [{ name: 'target', label: 'Base de dados de destino', type: 'select', wide: true, options: targets.map(x => ({ value: `${x.name}|${x.container || ''}`, label: x.name + (x.instance ? ' · ' + x.instance : '') })) }, { name: 'confirm', label: 'Escreve o nome da base de dados para confirmar', required: true, mono: true, wide: true, autocomplete: 'off' }],
          async onSubmit(v) { const [database, container] = v.target.split('|'); const r = await post('/backup/center/restore', { destination: id, snapshot: db.dataset.snapid, database_file: db.dataset.db, engine, database, container: container || null, confirm: v.confirm }); track(r, 'Restauro de ' + database); },
        });
      }
    } catch (err) { fail(err); }
  });
  try { await list(); } catch (e) { fail(e); }
}

document.addEventListener('change', e => {
  if (e.target.matches('#bk-plan [name=every]')) e.target.form.elements.weekday.closest('.field').hidden = e.target.value !== 'weekly';
});

Object.assign(ACTIONS, {
  'bk-install': el => operation({ title: 'Instalar ' + el.dataset.name, icon: 'download', confirmLabel: 'Instalar', message: `Instala o pacote <code>${esc(el.dataset.name)}</code> com o gestor da distribuição.`, request: () => post('/packages/' + el.dataset.name) }),
  'bk-master': el => { const on = !el.classList.contains('on'); el.classList.toggle('on', on); el.setAttribute('aria-checked', on); },
  'bk-plan-save': async () => {
    const f = $('#bk-plan'), n = k => Number(f.elements[k].value) || 0, c = k => f.elements[k].checked;
    await post('/backup/center/plan', { enabled: $('[data-action="bk-master"]').classList.contains('on'), every: f.elements.every.value, at: f.elements.at.value || '03:00', weekday: n('weekday'), include: { databases: c('databases'), panel: c('panel'), sites: c('sites'), web: c('web'), volumes: c('volumes'), paths: linesOf(f.elements.paths.value) }, keep: { daily: n('daily') || 7, weekly: n('weekly'), monthly: n('monthly') } });
    UI.toast('Agenda de cópias guardada.', { type: 'success' }); App.rerender();
  },
  'bk-add': () => {
    const rclone = App.backupCenter.tools.rclone;
    const h = UI.dialog({ title: 'Para onde copiar?', icon: 'database', size: 'lg', body: `<div class="kind-grid">${Object.entries(BACKUP_KINDS).map(([k, [name, ico, help]]) => `<button type="button" class="kind-card" data-kind="${k}" ${k !== 'local' && !rclone ? 'disabled' : ''}>${H.tile(ico, 'info', 'sm')}<strong>${name}</strong><small>${help}</small></button>`).join('')}</div>${rclone ? '' : H.notice('Para a nuvem, instala primeiro o rclone.', 'warning')}` });
    h.el.addEventListener('click', e => { const card = e.target.closest('[data-kind]'); if (card && !card.disabled) { h.close(); after(() => connectDestination(card.dataset.kind)); } });
  },
  'bk-folder': el => changeFolder(App.backupCenter.destinations.find(x => x.id === el.dataset.id)),
  'bk-edit': el => { const d = App.backupCenter.destinations.find(x => x.id === el.dataset.id); destinationForm(d.kind, d); },
  'bk-remove': el => { const d = App.backupCenter.destinations.find(x => x.id === el.dataset.id); operation({ title: 'Remover ' + d.name, danger: true, icon: 'trash', confirmLabel: 'Remover', message: 'O painel deixa de copiar para este destino. As cópias que já lá estão não são apagadas.', request: () => api('/backup/center/destinations/' + d.id, { method: 'DELETE' }), success: 'Destino removido.' }); },
  'bk-test': async el => { const r = await post(`/backup/center/destinations/${el.dataset.id}/test`); Jobs.track(r.job_id, 'Teste de ligação'); Jobs.open(r.job_id); },
  'bk-run': el => operation({ title: 'Fazer cópia agora', icon: 'database', confirmLabel: 'Copiar', message: el.dataset.id ? 'Cria já uma cópia para este destino.' : 'Cria já uma cópia para todos os destinos ativos.', request: () => post('/backup/center/run', { destination: el.dataset.id || null }) }),
  'bk-restore': el => restoreDrawer(el.dataset.id),
  'bk-key': () => UI.form({
    title: 'Mostrar chave de recuperação', icon: 'key', submitLabel: 'Mostrar', fields: [{ name: 'password', label: 'A tua palavra-passe', type: 'password', required: true, wide: true, autocomplete: 'current-password' }],
    async onSubmit(v) { const r = await post('/backup/center/key', { password: v.password }); setTimeout(() => { const h = UI.dialog({ title: 'Chave de recuperação', icon: 'key', size: 'sm', body: `${H.notice('Guarda-a num gestor de palavras-passe ou em papel, fora deste servidor.', 'warning')}${secretBox('Chave', r.key)}` }); h.setFooter('<button class="button primary" data-close>Já guardei</button>'); App.rerender(); }, 180); },
  }),
  'bk-key-import': () => UI.form({
    title: 'Usar uma chave existente', icon: 'upload', submitLabel: 'Importar', intro: H.notice('Substitui a chave atual. Os destinos criados com outra chave deixam de abrir.', 'warning'),
    fields: [{ name: 'key', label: 'Chave de recuperação', required: true, mono: true, wide: true, autocomplete: 'off' }, { name: 'password', label: 'A tua palavra-passe', type: 'password', required: true, wide: true, autocomplete: 'current-password' }],
    async onSubmit(v) { await post('/backup/center/key/import', v); UI.toast('Chave importada.', { type: 'success' }); App.rerender(); },
  }),
  'bk-legacy-off': async () => { const b = await api('/backup/schedule', { force: true }); await post('/backup/schedule', { enabled: false, every_hours: b.every_hours, at: b.at, keep: b.keep, databases: b.databases, remote: b.remote }); UI.toast('Agenda antiga desligada.', { type: 'success' }); App.rerender(); },
});
