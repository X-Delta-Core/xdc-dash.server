/* XDC Keel - (c) 2026 X Delta Core - XDC-SIG:625232bb4785efa9 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server */
'use strict';
/* Cópias de segurança: destinos (outro disco e nuvem, em simultâneo), agenda, restauro e chave de recuperação. */

const BACKUP_KINDS = {
  local: ['Outro disco', 'database', 'Disco USB, segundo disco ou partilha montada', 'local'],
  drive: ['Google Drive', 'globe', 'A tua conta Google', 'cloud'],
  dropbox: ['Dropbox', 'globe', 'A tua conta Dropbox', 'cloud'],
  onedrive: ['OneDrive', 'globe', 'Microsoft 365 ou pessoal', 'cloud'],
  box: ['Box', 'globe', 'A tua conta Box', 'cloud'],
  mega: ['MEGA', 'globe', 'Com o email e a palavra-passe MEGA', 'cloud'],
  s3: ['Amazon S3 e compatíveis', 'layers', 'AWS, Cloudflare R2, Wasabi, MinIO…', 'cloud'],
  b2: ['Backblaze B2', 'layers', 'Armazenamento de baixo custo', 'cloud'],
  webdav: ['Nextcloud / WebDAV', 'globe', 'Nextcloud, ownCloud ou outro WebDAV', 'remote'],
  sftp: ['Outro servidor (SFTP)', 'server', 'Por SSH, com palavra-passe ou chave', 'remote'],
  custom: ['Outro serviço', 'settings', 'Qualquer serviço suportado pelo rclone', 'cloud'],
};
const BK_CATEGORIES = { local: ['Local', 'database', 'Um disco neste servidor: USB, segundo disco ou partilha montada. O mais rápido.'], remote: ['Servidor remoto', 'server', 'Outro servidor teu, por SFTP ou WebDAV (Nextcloud). Fora deste servidor.'], cloud: ['Nuvem', 'globe', 'Google Drive, Dropbox, OneDrive, S3, Backblaze, MEGA… Sobrevive a qualquer avaria.'] };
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

const BK_SOURCES = [['databases', 'Bases de dados', 'database'], ['panel', 'Painel', 'settings'], ['sites', 'Sites e stacks', 'globe'], ['web', 'Nginx e certificados', 'lock'], ['volumes', 'Volumes Docker', 'box']];
const bkWhen = t => t.every === 'hours' ? `De ${t.hours} em ${t.hours} horas` : t.every === 'hourly' ? 'De hora a hora' : t.every === 'weekly' ? `${WEEKDAYS[t.weekday]}, às ${t.at}` : t.every === 'monthly' ? `No dia ${t.day} de cada mês, às ${t.at}` : `Todos os dias às ${t.at}`;
const bkWhat = t => [...BK_SOURCES.filter(([k]) => t.include[k]).map(([, l]) => l), ...(t.include.paths?.length ? [`${t.include.paths.length} pasta(s)`] : [])];

function backupHero(data) {
  const s = data.status, none = !data.destinations.length, noTasks = !data.tasks.length;
  const [tone, ico, title] = data.running ? ['info', 'refresh', 'Cópia em curso…'] : s.failed ? ['bad', 'x-circle', 'A última cópia falhou'] : s.overdue ? ['warn', 'warning', 'Há cópias em atraso'] : none ? ['warn', 'warning', 'O servidor ainda não está protegido'] : noTasks ? ['warn', 'warning', 'Falta criar uma tarefa de cópia'] : !s.active_tasks ? ['warn', 'warning', 'Todas as tarefas estão em pausa'] : s.last ? ['ok', 'shield-check', 'Servidor protegido'] : ['info', 'shield', 'Pronto: a primeira cópia está agendada'];
  const facts = [s.last ? `Última cópia ${fmt.ago(s.last)}` : 'Ainda sem cópias', s.next ? `Próxima ${fmt.date(s.next)}` : '', plural(s.active_tasks, 'tarefa ativa', 'tarefas ativas'), plural(data.destinations.filter(d => d.enabled).length, 'destino', 'destinos')].filter(Boolean);
  return `<section class="panel backup-hero">${H.tile(ico, tone)}<div class="grow2"><h2>${title}</h2><p class="muted">${facts.map(esc).join(' · ')}</p></div>${data.tools.restic && s.active_tasks ? H.btn('Executar todas agora', 'bk-run', 'play', 'primary', data.running ? 'disabled' : '') : ''}</section>`
    + (s.local_only ? H.notice('Todas as cópias ficam no mesmo disco do servidor. Junta outro disco ou uma conta de nuvem para sobreviver a uma avaria.', 'warning') : '');
}

// Espaço do destino: as cópias deste servidor, o resto da conta ocupado e o livre. Medido no servidor (rclone about/size).
function spaceBlock(s) {
  if (s === undefined) return `<div class="dest-space-head"><span class="muted">A medir o espaço…</span></div><div class="dest-space-bar loading"></div>`;
  if (s === null || (!s.supported && s.backups == null)) return `<div class="dest-space-head"><span class="muted">Este destino não indica o espaço.</span><span class="grow2"></span><button class="icon-button" data-action="bk-space" aria-label="Medir de novo" title="Medir de novo">${icon('refresh')}</button></div>`;
  const total = s.total || 0, mine = Math.min(s.backups || 0, total || Infinity), rest = Math.max(0, (s.occupied ?? 0) - mine);
  const pct = n => total ? Math.max(0, Math.min(100, n / total * 100)).toFixed(2) : 0;
  const bar = total ? `<div class="dest-space-bar" role="img" aria-label="${esc(`${fmt.bytes(s.occupied || 0)} ocupados de ${fmt.bytes(total)}`)}"><i class="mine${mine > 0 ? ' some' : ''}" data-w="${pct(mine)}"></i><i class="rest" data-w="${pct(rest)}"></i></div>` : '';
  const used = total ? Math.round((s.occupied || 0) / total * 100) : null;
  const rows = [
    ['mine', 'Cópias deste servidor', s.backups != null ? `${fmt.bytes(s.backups)}${s.backup_files ? ` · ${s.backup_files} ficheiros` : ''}` : '—'],
    ['rest', 'Ocupado no total', s.occupied != null ? `${fmt.bytes(s.occupied)}${total ? ` de ${fmt.bytes(total)} (${used}%)` : ''}` : '—'],
    ['free', 'Livre', s.free != null ? fmt.bytes(s.free) : '—'],
  ];
  return `<div class="dest-space-head"><strong>Espaço</strong><small class="muted">medido ${fmt.ago(s.measured)}</small><span class="grow2"></span><button class="icon-button" data-action="bk-space" aria-label="Medir de novo" title="Medir de novo">${icon('refresh')}</button></div>${bar}`
    + `<dl class="dest-space-list">${rows.map(([k, label, value]) => `<div><dt><i class="dot ${k}"></i>${label}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>`
    + (s.trashed ? `<small class="muted">${fmt.bytes(s.trashed)} estão no lixo da conta e também contam.</small>` : '')
    + (used != null && used >= 90 ? H.notice('A conta está quase cheia: as próximas cópias podem falhar.', 'warning') : '');
}

async function loadSpace(id, refresh) {
  App.bkSpace = App.bkSpace || {};
  const slot = () => document.querySelector(`[data-space="${id}"]`);
  if (refresh && slot()) { delete App.bkSpace[id]; slot().innerHTML = spaceBlock(undefined); }
  try { App.bkSpace[id] = await api(`/backup/center/destinations/${id}/space${refresh ? '?refresh=true' : ''}`, { force: true }); }
  catch { App.bkSpace[id] = null; }
  const el = slot();
  if (el) { el.innerHTML = spaceBlock(App.bkSpace[id]); hydrate(el); }
}

function loadSpaces(data) {
  for (const d of data.destinations) if (!App.bkSpace || !(d.id in App.bkSpace)) loadSpace(d.id);
}

function destinationCard(d, data) {
  const [kind, ico] = BACKUP_KINDS[d.kind] || BACKUP_KINDS.custom, last = d.last, cat = BK_CATEGORIES[d.category] || BK_CATEGORIES.cloud;
  const state = !d.enabled ? badge('mute', 'Em pausa') : !last ? badge('info', 'Sem cópias') : last.ok ? badge('ok', 'Em dia') : badge('bad', 'Falhou');
  const users = (d.used_by || []).map(id => data.tasks.find(t => t.id === id)?.name).filter(Boolean);
  return `<article class="dest-card"><header>${H.tile(ico, last && !last.ok ? 'bad' : 'info', 'sm')}<div class="grow2"><strong translate="no">${esc(d.name)}</strong><small>${esc(cat[0])} · ${esc(kind)}</small></div>${state}</header>`
    + `<code class="break">${esc(d.kind === 'local' ? d.path : d.folder)}</code>`
    + `<p class="muted">${last ? (last.ok ? `${fmt.ago(last.time)} · ${fmt.bytes(last.size || 0)} protegidos · ${fmt.bytes(last.added || 0)} novos${last.seconds ? ` · ${Math.round(last.seconds)} s` : ''}` : esc((last.error || '').slice(0, 200))) : 'A primeira cópia envia tudo; as seguintes só o que mudar.'}${d.same_disk ? ' · mesmo disco do sistema' : ''}${users.length ? `<br>Usado por: ${esc(users.join(', '))}` : '<br>Ainda não é usado por nenhuma tarefa.'}</p>`
    + `<div class="dest-space" data-space="${d.id}">${spaceBlock(App.bkSpace?.[d.id])}</div>`
    + `<footer><button class="button sm" data-action="bk-run" data-id="${d.id}" ${users.length ? '' : 'disabled'}>${icon('play')}Copiar agora</button><button class="button sm" data-action="bk-restore" data-id="${d.id}">${icon('refresh')}Restaurar</button><span class="grow2"></span>${d.kind === 'custom' ? '' : `<button class="icon-button" data-action="bk-folder" data-id="${d.id}" aria-label="Mudar a pasta" title="Mudar a pasta">${icon('folder')}</button>`}<button class="icon-button" data-action="bk-test" data-id="${d.id}" aria-label="Testar ligação" title="Testar ligação">${icon('check-circle')}</button><button class="icon-button" data-action="bk-verify" data-id="${d.id}" aria-label="Verificar as cópias" title="Verificar a integridade das cópias">${icon('shield-check')}</button><button class="icon-button" data-action="bk-edit" data-id="${d.id}" aria-label="Editar destino" title="Editar">${icon('edit')}</button><button class="icon-button danger" data-action="bk-remove" data-id="${d.id}" aria-label="Remover destino" title="Remover">${icon('trash')}</button></footer></article>`;
}

function taskCard(t, data) {
  const st = t.state || {}, runs = st.runs || {};
  const dests = t.destinations.map(id => data.destinations.find(d => d.id === id)).filter(Boolean).map(d => {
    const r = runs[d.id], tone = !d.enabled ? 'mute' : !r ? 'info' : r.ok ? 'ok' : 'bad';
    return `<span class="chip ${tone === 'ok' ? 'ok' : tone === 'bad' ? 'bad' : ''}" title="${esc(r ? (r.ok ? 'Última cópia ' + fmt.ago(r.time) : r.error || 'Falhou') : 'Ainda sem cópia')}">${icon((BACKUP_KINDS[d.kind] || BACKUP_KINDS.custom)[1])}${esc(d.name)}</span>`;
  }).join('');
  const state = !t.enabled ? badge('mute', 'Em pausa') : st.ok === false ? badge('bad', 'Falhou') : st.last_ok ? badge('ok', 'Em dia') : badge('info', 'Agendada');
  const line = st.last_attempt ? `Última execução ${fmt.ago(st.last_attempt)}${st.seconds ? ` · ${Math.round(st.seconds)} s` : ''}${st.failed_databases?.length ? ` · bases com erro: ${esc(st.failed_databases.join(', '))}` : ''}` : 'Ainda não correu';
  return `<article class="task-card ${t.enabled ? '' : 'paused'}"><header>${H.tile('clock', st.ok === false ? 'bad' : 'info', 'sm')}<div class="grow2"><strong>${esc(t.name)}</strong><small>${esc(bkWhen(t))}</small></div>${state}${switchBtn(t.enabled, 'bk-task-toggle', `data-id="${t.id}" aria-label="Ativar ou pausar ${esc(t.name)}"`)}</header>`
    + `<div class="chip-row">${bkWhat(t).map(x => `<span class="chip">${esc(x)}</span>`).join('') || '<span class="muted">Nada escolhido</span>'}</div>`
    + `<div class="chip-row"><small class="muted">Para:</small> ${dests || '<span class="muted">sem destinos</span>'}</div>`
    + `<p class="muted">${line}${t.enabled && t.next ? ` · próxima ${esc(fmt.date(t.next))}` : ''}${st.ok === false && Object.values(runs).find(r => r && !r.ok) ? `<br><span class="tone-bad">${esc((Object.values(runs).find(r => r && !r.ok).error || '').slice(0, 220))}</span>` : ''}</p>`
    + `<footer><button class="button sm" data-action="bk-task-run" data-id="${t.id}" ${data.tools.restic && t.destinations.length ? '' : 'disabled'}>${icon('play')}Executar agora</button><span class="grow2"></span><button class="icon-button" data-action="bk-task-edit" data-id="${t.id}" aria-label="Editar tarefa" title="Editar">${icon('edit')}</button><button class="icon-button danger" data-action="bk-task-remove" data-id="${t.id}" aria-label="Eliminar tarefa" title="Eliminar">${icon('trash')}</button></footer></article>`;
}

const BK_TEMPLATES = [
  ['Bases de dados todos os dias', 'database', 'Dumps de PostgreSQL e MariaDB, de madrugada.', { name: 'Bases de dados', every: 'daily', at: '03:00', include: { databases: true, panel: false, sites: false, web: false, volumes: false, paths: [] }, keep: { daily: 14, weekly: 4, monthly: 6 } }],
  ['Sites e ficheiros todas as semanas', 'globe', 'Sites, stacks, Nginx e certificados, ao domingo.', { name: 'Sites e ficheiros', every: 'weekly', weekday: 6, at: '04:00', include: { databases: false, panel: false, sites: true, web: true, volumes: false, paths: [] }, keep: { daily: 7, weekly: 8, monthly: 6 } }],
  ['Tudo, todas as noites', 'shield-check', 'Bases de dados, painel, sites e Nginx numa só tarefa.', { name: 'Cópia completa', every: 'daily', at: '03:30', include: { databases: true, panel: true, sites: true, web: true, volumes: false, paths: [] }, keep: { daily: 7, weekly: 4, monthly: 6 } }],
  ['Painel de hora a hora', 'settings', 'Definições e contas do painel, a cada 6 horas.', { name: 'Painel', every: 'hours', hours: 6, include: { databases: false, panel: true, sites: false, web: false, volumes: false, paths: [] }, keep: { daily: 7, weekly: 2, monthly: 1 } }],
  ['Personalizada', 'plus', 'Escolhes tudo: o quê, quando e para onde.', {}],
];

function taskForm(t) {
  const data = App.backupCenter, inc = t?.include || { databases: true, panel: true, sites: true, web: true, volumes: false, paths: [] }, keep = t?.keep || { daily: 7, weekly: 4, monthly: 6 };
  const dests = data.destinations;
  const chosen = new Set(t?.destinations || (dests.length === 1 ? [dests[0].id] : dests.filter(d => d.enabled).map(d => d.id)));
  const values = { name: t?.name || 'Cópia', enabled: t ? t.enabled : true, every: t?.every === 'hourly' ? 'hours' : t?.every || 'daily', hours: t?.hours || 6, at: t?.at || '03:00', weekday: t?.weekday ?? 6, day: t?.day || 1, databases: inc.databases, panel: inc.panel, sites: inc.sites, web: inc.web, volumes: inc.volumes, paths: (inc.paths || []).join('\n'), daily: keep.daily, weekly: keep.weekly, monthly: keep.monthly };
  for (const d of dests) values['dest_' + d.id] = chosen.has(d.id);
  const ev = v => v.every;
  UI.form({
    title: t?.id ? 'Editar tarefa' : 'Nova tarefa de cópia', icon: 'clock', size: 'lg', submitLabel: t?.id ? 'Guardar' : 'Criar tarefa', values,
    fields: [
      { name: 'name', label: 'Nome da tarefa', required: true, wide: true, maxlength: 60, placeholder: 'Bases de dados' },
      { type: 'section', label: 'Quando' },
      { name: 'every', label: 'Repetir', type: 'select', options: [['hours', 'De X em X horas'], ['daily', 'Todos os dias'], ['weekly', 'Todas as semanas'], ['monthly', 'Todos os meses']].map(([value, label]) => ({ value, label })) },
      { name: 'hours', label: 'A cada', type: 'select', showIf: v => ev(v) === 'hours', options: [1, 2, 3, 4, 6, 8, 12].map(h => ({ value: h, label: h === 1 ? '1 hora' : h + ' horas' })) },
      { name: 'at', label: 'Hora', type: 'time', showIf: v => ev(v) !== 'hours' },
      { name: 'weekday', label: 'Dia da semana', type: 'select', showIf: v => ev(v) === 'weekly', options: WEEKDAYS.map((label, i) => ({ value: i, label })) },
      { name: 'day', label: 'Dia do mês', type: 'number', min: 1, max: 28, showIf: v => ev(v) === 'monthly', help: 'Até ao dia 28, para existir em todos os meses.' },
      { type: 'section', label: 'O que copiar' },
      ...BK_SOURCES.map(([k, label]) => ({ name: k, type: 'checkbox', label, wide: false })),
      { name: 'paths', label: 'Outras pastas (uma por linha)', type: 'textarea', rows: 3, mono: true, wide: true, placeholder: '/srv/app/uploads', trim: false },
      { type: 'section', label: 'Para onde' },
      ...(dests.length ? dests.map(d => ({ name: 'dest_' + d.id, type: 'checkbox', label: `${esc(d.name)} <small class="muted">${esc((BK_CATEGORIES[d.category] || BK_CATEGORIES.cloud)[0])}</small>`, wide: false })) : [{ type: 'html', html: H.notice('Ainda não tens destinos. Fecha esta janela e adiciona primeiro um disco ou uma conta de nuvem.', 'warning') }]),
      { type: 'html', html: '<p class="muted">Podes escolher mais do que um: por exemplo um disco e a nuvem ao mesmo tempo.</p>' },
      { type: 'section', label: 'Quanto tempo guardar' },
      { name: 'daily', label: 'Diárias', type: 'number', min: 1, max: 90 }, { name: 'weekly', label: 'Semanais', type: 'number', min: 0, max: 52 }, { name: 'monthly', label: 'Mensais', type: 'number', min: 0, max: 60 },
      { name: 'enabled', type: 'switch', label: 'Tarefa ativa', wide: true },
    ],
    async onSubmit(v) {
      const body = {
        id: t?.id || null, name: v.name, enabled: v.enabled, every: v.every, hours: Number(v.hours) || 6, at: v.at || '03:00', weekday: Number(v.weekday) || 0, day: Number(v.day) || 1,
        include: { databases: v.databases, panel: v.panel, sites: v.sites, web: v.web, volumes: v.volumes, paths: linesOf(v.paths || '') },
        keep: { daily: Number(v.daily) || 7, weekly: Number(v.weekly) || 0, monthly: Number(v.monthly) || 0 }, destinations: dests.filter(d => v['dest_' + d.id]).map(d => d.id),
      };
      await post('/backup/center/tasks', body);
      UI.toast('Tarefa guardada.', { type: 'success' });
      App.rerender();
    },
  });
}

function newTask() {
  const h = UI.dialog({ title: 'Nova tarefa de cópia', icon: 'clock', size: 'lg', body: `<p class="muted">Cada tarefa tem a sua agenda e os seus destinos. Começa por um modelo e ajusta o que quiseres.</p><div class="kind-grid">${BK_TEMPLATES.map(([name, ico, help], i) => `<button type="button" class="kind-card" data-tpl="${i}">${H.tile(ico, 'info', 'sm')}<strong>${name}</strong><small>${help}</small></button>`).join('')}</div>` });
  h.el.addEventListener('click', e => {
    const card = e.target.closest('[data-tpl]'); if (!card) return;
    h.close();
    after(() => taskForm({ ...BK_TEMPLATES[+card.dataset.tpl][3], id: null, enabled: true, destinations: null }));
  });
}

function destinationsPanel(data) {
  const cat = App.bkCat || 'all', rows = data.destinations.filter(d => cat === 'all' || d.category === cat);
  const filter = seg([['all', 'Todos'], ...Object.entries(BK_CATEGORIES).map(([k, v]) => [k, v[0]])], cat, 'bk-cat', 'cat');
  return `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Destinos</h2><p class="muted">Onde ficam as cópias. Escolhe um disco local, um servidor teu ou a nuvem, e usa o mesmo destino em várias tarefas.</p></div>${data.destinations.length ? filter : ''}${H.btn('Adicionar destino', 'bk-add', 'plus', 'primary')}</div>`
    + `${rows.length ? `<div class="dest-grid">${rows.map(d => destinationCard(d, data)).join('')}</div>` : H.empty(data.destinations.length ? 'Nada nesta categoria' : 'Sem destinos', 'Junta um disco, um servidor ou uma conta de nuvem para começar.', 'database')}</section>`;
}

function tasksPanel(data) {
  return `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Tarefas automáticas</h2><p class="muted">Cifradas, comprimidas e incrementais. Cria as que precisares: por exemplo as bases de dados todos os dias e os sites uma vez por semana, cada uma para o disco e para a nuvem.</p></div>${H.btn('Nova tarefa', 'bk-task-new', 'plus', 'primary', data.destinations.length ? '' : 'disabled title="Adiciona primeiro um destino"')}</div>`
    + `${data.tasks.length ? `<div class="task-grid">${data.tasks.map(t => taskCard(t, data)).join('')}</div>` : H.empty('Sem tarefas', data.destinations.length ? 'Cria a primeira tarefa a partir de um modelo.' : 'Adiciona primeiro um destino e depois cria as tarefas.', 'clock')}</section>`;
}

SettingsTabs.backups = async function () {
  const [data, legacy, dbs] = await Promise.all([api('/backup/center', { force: true }), api('/backup/schedule', { force: true }), api('/databases').catch(() => ({ databases: [] }))]);
  App.backupCenter = data; App.dbList = dbs.databases;
  const missing = ['restic', 'rclone'].filter(t => !data.tools[t]);
  const setup = missing.length ? `<section class="panel pad stack"><div><h2>Preparar o motor de cópias</h2><p class="muted"><code>restic</code> faz cópias cifradas e incrementais; <code>rclone</code> liga à nuvem. São pacotes oficiais da distribuição.</p></div><div class="row wrap">${missing.map(t => `<button type="button" class="button primary" data-action="bk-install" data-name="${t}">${icon('download')}Instalar ${t}</button>`).join('')}</div></section>` : '';
  const keyPanel = data.has_key ? `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Chave de recuperação</h2><p class="muted">Sem esta chave ninguém consegue ler as cópias, nem tu. Guarda-a fora deste servidor.</p></div>${data.key_saved ? badge('ok', 'Já consultada') : badge('warn', 'Ainda por guardar')}</div><div class="row wrap">${H.btn('Mostrar chave', 'bk-key', 'key')}${H.btn('Usar uma chave existente', 'bk-key-import', 'upload')}</div></section>`
    : `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Recuperar um servidor antigo</h2><p class="muted">Se já tens cópias feitas pelo XDC Control, importa a chave antes de ligares o destino.</p></div>${H.btn('Usar uma chave existente', 'bk-key-import', 'upload')}</div></section>`;
  const files = legacy.files || [];
  const dumps = `<section class="panel"><div class="panel-head"><div><h2>Dumps manuais de bases de dados</h2><p>Criados nas páginas de bases de dados e antes de cada restauro.</p></div></div>${files.length ? UI.table({ id: 'backup-files', rows: files, footer: false, columns: [
    { key: 'name', label: 'Ficheiro', render: (f, q) => `<span class="table-name">${H.tile('database', 'info', 'sm')}<strong class="mono">${highlight(f.name, q)}</strong></span>` },
    { key: 'size', label: 'Tamanho', align: 'right', render: f => fmt.bytes(f.size) },
    { key: 'created', label: 'Criado', render: f => `${fmt.ago(f.created)}<small>${fmt.date(f.created)}</small>` },
    { label: '', sort: false, align: 'right', render: f => `<div class="row-actions"><a class="icon-button" href="/api/backups/${encodeURIComponent(f.name)}" aria-label="Descarregar ${esc(f.name)}">${icon('download')}</a><button class="button tiny" data-action="backup-restore" data-name="${esc(f.name)}">${icon('refresh')}Restaurar</button><button class="icon-button danger" data-action="backup-delete" data-name="${esc(f.name)}" aria-label="Apagar ${esc(f.name)}">${icon('trash')}</button></div>` },
  ] }) : `<div class="panel-body">${H.empty('Sem dumps', 'Cria um backup numa base de dados.', 'database')}</div>`}</section>`;
  const old = legacy.enabled ? `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Agenda antiga ainda ligada</h2><p class="muted">A agenda só de bases de dados da versão anterior continua a correr. Com as tarefas automáticas já não é precisa.</p></div>${H.btn('Desligar agenda antiga', 'bk-legacy-off', 'stop')}</div></section>` : '';
  if (data.tools.rclone || data.destinations.some(d => d.kind === 'local')) setTimeout(() => loadSpaces(data), 0);
  return backupHero(data) + setup + tasksPanel(data) + destinationsPanel(data) + keyPanel + old + dumps;
};
async function restoreDrawer(id) {
  const d = App.backupCenter.destinations.find(x => x.id === id);
  const h = UI.dialog({ drawer: true, size: 'lg', title: 'Restaurar', eyebrow: d.name, icon: 'refresh', body: H.skeleton() });
  const fail = e => h.setBody(H.notice(esc(e.message), 'danger'));
  const list = async () => {
    const rows = await api(`/backup/center/destinations/${id}/snapshots`, { force: true });
    h.setBody(rows.length ? `<p class="muted">Escolhe o momento a que queres voltar.</p><div class="snap-list">${rows.map(s => `<button type="button" class="snap-row" data-snap="${esc(s.id)}">${icon('clock')}<span><strong>${esc(new Date(s.time).toLocaleString(LOCALE))}</strong><small translate="no">${esc(s.task || '')} · ${esc(s.id)} · ${esc(s.host || '')}${s.size ? ' · ' + fmt.bytes(s.size) : ''}</small></span>${icon('chevron')}</button>`).join('')}</div>` : H.empty('Ainda sem cópias', 'Faz a primeira cópia para este destino.', 'database'));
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

function addDestination() {
  const rclone = App.backupCenter.tools.rclone;
  const h = UI.dialog({ title: 'Para onde copiar?', icon: 'database', size: 'lg', body: '' });
  const categories = () => {
    h.setBody(`<p class="muted">Escolhe o tipo de destino. Podes juntar vários e usar cada um em várias tarefas.</p><div class="kind-grid cat-grid">${Object.entries(BK_CATEGORIES).map(([k, [name, ico, help]]) => `<button type="button" class="kind-card" data-cat="${k}" ${k !== 'local' && !rclone ? 'disabled' : ''}>${H.tile(ico, 'info', 'sm')}<strong>${name}</strong><small>${help}</small></button>`).join('')}</div>${rclone ? '' : H.notice('Para servidores remotos e nuvem, instala primeiro o rclone.', 'warning')}`);
  };
  const services = cat => {
    h.setBody(`<button type="button" class="button sm" data-back>${icon('arrow-left')}Tipos de destino</button><h3 class="wtitle">${esc(BK_CATEGORIES[cat][0])}</h3><div class="kind-grid">${Object.entries(BACKUP_KINDS).filter(([, v]) => v[3] === cat).map(([k, [name, ico, help]]) => `<button type="button" class="kind-card" data-kind="${k}">${H.tile(ico, 'info', 'sm')}<strong>${name}</strong><small>${help}</small></button>`).join('')}</div>`);
  };
  h.el.addEventListener('click', e => {
    const cat = e.target.closest('[data-cat]'), card = e.target.closest('[data-kind]');
    if (cat && !cat.disabled) services(cat.dataset.cat);
    else if (e.target.closest('[data-back]')) categories();
    else if (card) { h.close(); after(() => connectDestination(card.dataset.kind)); }
  });
  categories();
}

Object.assign(ACTIONS, {
  'bk-install': el => operation({ title: 'Instalar ' + el.dataset.name, icon: 'download', confirmLabel: 'Instalar', message: `Instala o pacote <code>${esc(el.dataset.name)}</code> com o gestor da distribuição.`, request: () => post('/packages/' + el.dataset.name) }),
  'bk-cat': el => { App.bkCat = el.dataset.cat; App.rerender(); },
  'bk-add': addDestination,
  'bk-task-new': newTask,
  'bk-task-edit': el => taskForm(App.backupCenter.tasks.find(x => x.id === el.dataset.id)),
  'bk-task-toggle': async el => { const on = !el.classList.contains('on'); el.classList.toggle('on', on); el.setAttribute('aria-checked', on); try { await post(`/backup/center/tasks/${el.dataset.id}/toggle`, { enabled: on }); App.rerender(); } catch (e) { UI.toast(e.message, { type: 'error' }); App.rerender(); } },
  'bk-task-run': el => { const t = App.backupCenter.tasks.find(x => x.id === el.dataset.id); operation({ title: 'Executar «' + t.name + '»', icon: 'play', confirmLabel: 'Executar', message: `Corre já esta tarefa para ${t.destination_names.map(esc).join(' e ') || 'os destinos escolhidos'}.`, request: () => post(`/backup/center/tasks/${t.id}/run`, {}) }); },
  'bk-task-remove': el => { const t = App.backupCenter.tasks.find(x => x.id === el.dataset.id); operation({ title: 'Eliminar «' + t.name + '»', danger: true, icon: 'trash', confirmLabel: 'Eliminar', message: 'A tarefa deixa de correr. As cópias que já existem nos destinos não são apagadas.', request: () => api('/backup/center/tasks/' + t.id, { method: 'DELETE' }), success: 'Tarefa eliminada.' }); },
  'bk-folder': el => changeFolder(App.backupCenter.destinations.find(x => x.id === el.dataset.id)),
  'bk-edit': el => { const d = App.backupCenter.destinations.find(x => x.id === el.dataset.id); destinationForm(d.kind, d); },
  'bk-remove': el => { const d = App.backupCenter.destinations.find(x => x.id === el.dataset.id); operation({ title: 'Remover ' + d.name, danger: true, icon: 'trash', confirmLabel: 'Remover', message: 'O painel deixa de copiar para este destino e as tarefas que só o usavam ficam em pausa. As cópias que já lá estão não são apagadas.', request: () => api('/backup/center/destinations/' + d.id, { method: 'DELETE' }), success: 'Destino removido.' }); },
  'bk-test': async el => { const r = await post(`/backup/center/destinations/${el.dataset.id}/test`); Jobs.track(r.job_id, 'Teste de ligação'); Jobs.open(r.job_id); },
  'bk-space': el => { const card = el.closest('[data-space]'); if (card) loadSpace(card.dataset.space, true); },
  'bk-verify': async el => { const r = await post(`/backup/center/destinations/${el.dataset.id}/verify`); Jobs.track(r.job_id, 'Verificação das cópias'); Jobs.open(r.job_id); },
  'bk-run': el => operation({ title: 'Executar agora', icon: 'database', confirmLabel: 'Executar', message: el.dataset.id ? 'Corre já as tarefas que usam este destino.' : 'Corre já todas as tarefas ativas, uma a seguir à outra.', request: () => post('/backup/center/run', { destination: el.dataset.id || null }) }),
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