/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:f8b832796efa1479 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* Administração: utilizadores e 2FA, alertas (email e Telegram), backups agendados com restauro e cópia externa,
   criação de containers e stacks Compose, utilizadores de bases de dados. */

const ROLE_LABEL = { admin: ['info', 'Administrador'], operator: ['ok', 'Operador'], viewer: ['mute', 'Só leitura'] };
const ROLE_HELP = { admin: 'Tudo, incluindo utilizadores, firewall, segredos e atualizações do painel.', operator: 'Deploys, serviços, bases de dados, containers e domínios. Sem utilizadores, firewall nem definições.', viewer: 'Consulta tudo; não pode alterar nada.' };
const linesOf = s => String(s || '').split('\n').map(x => x.trim()).filter(Boolean);
const secretBox = (label, value) => `<div class="secret"><small class="muted">${esc(label)}</small><div class="copy-field"><input value="${esc(value)}" readonly aria-label="${esc(label)}"><button type="button" class="button" data-copy="${esc(value)}">${icon('copy')}Copiar</button></div></div>`;

/* ---------------- settings sections ---------------- */
SETTINGS.splice(5, 0, ['utilizadores', 'Utilizadores e 2FA', 'users'], ['alertas', 'Alertas', 'bell'], ['backups', 'Backups', 'database']);

Object.assign(SettingsTabs, {
  async utilizadores() {
    const me = await api('/auth/me', { force: true });
    const [users, pol] = me.role === 'admin' ? await Promise.all([api('/users', { force: true }), api('/security/2fa-policy', { force: true }).catch(() => null)]) : [[], null];
    App.me = me;
    // 0.9 · exigir 2FA: a quem liga a regra pede-se o 2FA primeiro (o servidor recusa), para ninguém ficar fora do painel
    const policy = pol ? `<section class="panel pad stack"><div class="row"><div class="grow2"><h2>Exigir verificação em dois passos</h2><p class="muted">Quem a regra abranger e ainda não tiver 2FA entra, mas só pode ativá-lo (ou sair) até o fazer.${pol.without.length ? ` Hoje sem 2FA: <strong>${pol.without.map(esc).join(', ')}</strong>.` : ' Todas as contas já têm 2FA.'}</p></div></div>`
      + `<div class="button-group" role="group" aria-label="Exigir 2FA">${[['off', 'Não exigir'], ['admins', 'Administradores'], ['all', 'Todas as contas']].map(([v, l]) => `<button type="button" aria-pressed="${pol.policy === v}" class="${pol.policy === v ? 'active' : ''}" data-action="2fa-policy" data-policy="${v}" ${v !== 'off' && !me.totp_enabled ? 'disabled title="Ativa primeiro o 2FA na tua conta"' : ''}>${l}</button>`).join('')}</div></section>` : '';
    return `<section class="panel pad stack"><div class="row"><div class="grow2"><h2>A minha conta</h2><p class="muted"><strong>${esc(me.username)}</strong> · ${badge(ROLE_LABEL[me.role][0], ROLE_LABEL[me.role][1])}</p></div>${me.totp_enabled ? badge('ok', '2FA ativo') : badge('warn', '2FA desligado')}</div>`
      + `<p class="muted">A autenticação em dois passos pede um código de 6 dígitos da tua aplicação (Google Authenticator, Authy, 1Password…) depois da palavra-passe. Guarda os códigos de recuperação: cada um funciona uma vez.</p><div class="row wrap">${Guide.button('totp')}${me.totp_enabled ? H.btn('Desativar 2FA', '2fa-disable', 'lock', 'danger') : H.btn('Ativar 2FA', '2fa-setup', 'shield-check', 'primary')}</div></section>`
      + policy
      + (me.role === 'admin' ? `<section class="panel"><div class="panel-head"><div><h2>Utilizadores</h2><p>Cada pessoa tem a sua conta, função e 2FA. As ações ficam registadas com o nome de quem as fez.</p></div>${H.btn('Novo utilizador', 'user-new', 'plus', 'primary sm')}</div>${UI.table({ id: 'users', rows: users, search: false, footer: false, columns: [
        { key: 'username', label: 'Utilizador', render: u => `<span class="table-name">${H.tile('users', 'info', 'sm')}<span><strong>${esc(u.username)}</strong>${u.id === me.id ? ' <small class="muted">(tu)</small>' : ''}<small>${u.last_login ? 'último acesso ' + fmt.ago(u.last_login) : 'sem acessos'}</small></span></span>` },
        { key: 'role', label: 'Função', render: u => badge(ROLE_LABEL[u.role][0], ROLE_LABEL[u.role][1]) },
        { key: 'totp_enabled', label: '2FA', render: u => u.totp_enabled ? badge('ok', 'Ativo') : badge('mute', 'Desligado') },
        { label: '', sort: false, align: 'right', render: u => `<div class="row-actions"><button class="button tiny" data-action="user-edit" data-id="${u.id}" data-name="${esc(u.username)}" data-role="${esc(u.role)}">${icon('edit')}Editar</button>${u.totp_enabled ? `<button class="button tiny" data-action="user-2fa-reset" data-id="${u.id}" data-name="${esc(u.username)}">Repor 2FA</button>` : ''}${u.id === me.id ? '' : `<button class="icon-button danger" data-action="user-delete" data-id="${u.id}" data-name="${esc(u.username)}" aria-label="Apagar ${esc(u.username)}">${icon('trash')}</button>`}</div>` },
      ] })}</section>` : H.notice('Só os administradores gerem utilizadores.', '', 'lock'))
      + `<section class="panel pad stack"><h2>Funções</h2><div class="kv-list">${Object.entries(ROLE_LABEL).map(([k, [t, l]]) => `<div><span>${badge(t, l)}</span><strong>${esc(ROLE_HELP[k])}</strong></div>`).join('')}</div></section>`;
  },

  async alertas() {
    const a = await api('/alerts', { force: true }), e = a.email, t = a.telegram;
    const field = (label, control, help = '', cls = '') => `<label class="field ${cls}">${label}${control}${help ? `<span class="help">${help}</span>` : ''}</label>`;
    const level = (k, l) => `<label class="check"><input type="checkbox" name="lvl-${k}" ${a.levels.includes(k) ? 'checked' : ''}><span>${l}</span></label>`;
    // 0.9.1 · janela de manutenção: alertas em silêncio durante um trabalho planeado, acaba sozinha
    const m = a.maintenance, until = m ? new Date(m.until * 1000).toLocaleString(LOCALE, { weekday: 'short', hour: '2-digit', minute: '2-digit' }) : '';
    const maint = `<section class="panel pad stack maint-card ${m ? 'is-on' : ''}"><div class="row wrap"><div class="grow2"><h2>Janela de manutenção ${m ? badge('warn', 'Ativa') : ''}</h2><p class="muted">${m ? `Nenhum alerta é enviado até <strong>${esc(until)}</strong>${m.reason ? ` · ${esc(m.reason)}` : ''} (pedida por ${esc(m.by || 'admin')}). O que continuar por resolver é enviado quando a janela acabar.` : 'Vais atualizar o sistema, reiniciar ou migrar dados? Põe os alertas em silêncio durante esse tempo para não receberes avisos falsos. A janela acaba sozinha.'}</p></div>`
      + (m ? H.btn('Terminar agora', 'maint-end', 'check', 'sm') : `<div class="button-group" role="group" aria-label="Duração">${[[30, '30 min'], [60, '1 hora'], [120, '2 horas'], [240, '4 horas'], [720, '12 horas']].map(([n, l]) => `<button type="button" class="button sm" data-action="maint-start" data-min="${n}">${l}</button>`).join('')}</div>`)
      + '</div></section>';
    return maint + `<section class="panel pad stack"><div class="row"><div class="grow2"><h2>Alertas do servidor</h2><p class="muted">Recebe aviso quando algo precisa de atenção: CPU e memória altas, disco a encher, certificados a expirar, serviços falhados ou operações com erro. Cada alerta repete-se no máximo uma vez por intervalo.</p></div>${switchBtn(a.enabled, 'alerts-master', 'aria-label="Alertas ativos"')}</div>`
      + `<form class="form-grid" id="alerts-form"><div class="wide"><span class="field-label"><span>Enviar alertas de nível</span></span><div class="row wrap">${level('warning', 'Aviso')}${level('danger', 'Crítico')}${level('update', 'Atualizações')}${level('info', 'Informação')}</div></div>${field('Repetir o mesmo alerta, no máximo, a cada (horas)', `<input name="cooldown" type="number" min="1" max="168" value="${a.cooldown_hours}">`)}</form></section>`
      + `<section class="panel pad stack"><div class="row"><div class="grow2"><h2>Email (SMTP)</h2><p class="muted">Usa o servidor de email do teu fornecedor. A palavra-passe fica cifrada no servidor e nunca volta ao navegador.</p></div>${Guide.button('smtp')}${switchBtn(e.enabled, 'alerts-email-toggle', 'aria-label="Email ativo"')}</div>`
      + `<form class="form-grid" id="alerts-email">${field('Servidor SMTP', `<input name="host" value="${esc(e.host)}" placeholder="smtp.exemplo.pt" class="mono">`)}${field('Porta', `<input name="port" type="number" min="1" max="65535" value="${e.port}">`)}${field('Segurança', `<select name="security">${[['starttls', 'STARTTLS (587)'], ['ssl', 'SSL/TLS (465)'], ['none', 'Nenhuma (só rede local)']].map(([v, l]) => `<option value="${v}" ${e.security === v ? 'selected' : ''}>${l}</option>`).join('')}</select>`)}${field('Utilizador', `<input name="username" value="${esc(e.username)}" autocomplete="off">`)}${field('Palavra-passe', `<input name="password" type="password" autocomplete="new-password" placeholder="${a.smtp_password_set ? '•••••••• (guardada; escreve para substituir)' : ''}">`)}${field('Remetente', `<input name="sender" type="email" value="${esc(e.sender)}" placeholder="alertas@exemplo.pt">`)}${field('Destinatários', `<input name="to" value="${esc(e.to)}" placeholder="eu@exemplo.pt, equipa@exemplo.pt">`, 'Separados por vírgula.', 'wide')}<div class="wide row end">${H.btn('Enviar teste', 'alerts-test', 'send', '', 'data-channel="email"')}</div></form></section>`
      + `<section class="panel pad stack"><div class="row"><div class="grow2"><h2>Telegram</h2><p class="muted">Cria um bot com o @BotFather, copia o token, envia uma mensagem ao bot e indica o ID do chat. O token fica cifrado no servidor.</p></div>${Guide.button('telegram')}${switchBtn(t.enabled, 'alerts-telegram-toggle', 'aria-label="Telegram ativo"')}</div>`
      + `<form class="form-grid" id="alerts-telegram">${field('Token do bot', `<input name="token" type="password" autocomplete="off" class="mono" placeholder="${a.telegram_token_set ? '•••••••• (guardado; escreve para substituir)' : '123456:ABC…'}">`)}${field('ID do chat', `<input name="chat_id" value="${esc(t.chat_id)}" placeholder="123456789 ou -100…" class="mono">`)}<div class="wide row end">${H.btn('Enviar teste', 'alerts-test', 'send', '', 'data-channel="telegram"')}</div></form></section>`
      + Alerts.webhook(a, field)
      + `<div class="row end">${H.btn('Guardar alertas', 'alerts-save', 'check', 'primary')}</div>`
      + `<section class="panel"><div class="panel-head"><div><h2>Últimos envios</h2></div></div>${a.history.length ? UI.table({ id: 'alert-history', rows: a.history, search: false, footer: false, columns: [{ key: 'time', label: 'Quando', render: h => fmt.ago(h.time) }, { key: 'count', label: 'Alertas', render: h => `${h.count}<small>${esc((h.titles || []).join(' · '))}</small>` }, { key: 'results', label: 'Resultado', render: h => Object.entries(h.results || {}).map(([k, v]) => badge(v ? 'bad' : 'ok', `${k}${v ? ': falhou' : ''}`)).join(' ') || '—' }] }) : `<div class="panel-body">${H.empty('Ainda sem envios', 'Quando um alerta for enviado aparece aqui.', 'bell')}</div>`}</section>`;
  },
});

/* ---------------- alertas por webhook: genérico (assinado), Discord, Slack, Teams, ntfy, Gotify ---------------- */
const WEBHOOK_KINDS = {
  discord: ['Discord', 'Definições do canal → Integrações → Webhooks → Novo webhook → Copiar URL.', 'https://discord.com/api/webhooks/…'],
  slack: ['Slack', 'Cria uma app com «Incoming Webhooks» e copia o URL do canal.', 'https://hooks.slack.com/services/…'],
  teams: ['Microsoft Teams', 'No canal: Fluxos de trabalho → «Publicar num canal quando é recebido um pedido webhook».', 'https://…'],
  ntfy: ['ntfy', 'O endereço do tópico (ntfy.sh ou o teu servidor). Token opcional, para tópicos protegidos.', 'https://ntfy.sh/o-meu-servidor-a8f3'],
  gotify: ['Gotify', 'O endereço do teu servidor Gotify e o token de uma aplicação.', 'https://gotify.exemplo.pt'],
  generic: ['Webhook genérico (JSON)', 'Recebe {event, subject, body, level, time}. Com um segredo, o pedido leva X-XDC-Signature: sha256=HMAC do corpo.', 'https://exemplo.pt/hooks/alertas'],
};
// trocar de serviço: o texto de ajuda, o exemplo de endereço e o campo do token seguem a escolha (sem perder o resto da página)
document.addEventListener('change', e => {
  const s = e.target.closest?.('#alerts-webhook select[name=kind]'); if (!s) return;
  const form = s.form, k = s.value, [, help, example] = WEBHOOK_KINDS[k];
  const h = s.closest('.field')?.querySelector('.help'); if (h) h.textContent = help;
  if (!form.url.placeholder.startsWith('•')) form.url.placeholder = example;
  const secret = form.secret, label = k === 'gotify' ? 'Token da aplicação' : k === 'ntfy' ? 'Token de acesso (opcional)' : k === 'generic' ? 'Segredo para assinar (opcional)' : '';
  const box = secret.closest('.field');
  if (box) { box.classList.toggle('is-hidden', !label); if (label) box.firstChild.textContent = label; }
});
const Alerts = {
  webhook(a, field) {
    const w = a.webhook || { enabled: false, kind: 'generic' }, k = WEBHOOK_KINDS[w.kind] ? w.kind : 'generic';
    const secretLabel = k === 'gotify' ? 'Token da aplicação' : k === 'ntfy' ? 'Token de acesso (opcional)' : k === 'generic' ? 'Segredo para assinar (opcional)' : '';
    return `<section class="panel pad stack"><div class="row"><div class="grow2"><h2>Webhook · Discord, Slack, Teams, ntfy</h2><p class="muted">Envia os alertas para a ferramenta que já usas. O endereço (que no Discord e no Slack inclui a chave) e o token ficam cifrados no servidor e nunca voltam ao navegador.</p></div>${switchBtn(w.enabled, 'alerts-webhook-toggle', 'aria-label="Webhook ativo"')}</div>`
      + `<form class="form-grid" id="alerts-webhook">${field('Serviço', `<select name="kind">${Object.entries(WEBHOOK_KINDS).map(([v, [l]]) => `<option value="${v}" ${v === k ? 'selected' : ''}>${l}</option>`).join('')}</select>`, esc(WEBHOOK_KINDS[k][1]))}`
      + `${field('Endereço', `<input name="url" type="url" autocomplete="off" class="mono" placeholder="${a.webhook_url_set ? `•••••••• (${esc(w.host || 'guardado')}; escreve para substituir)` : esc(WEBHOOK_KINDS[k][2])}">`)}`
      + field(secretLabel || 'Token', `<input name="secret" type="password" autocomplete="off" class="mono" placeholder="${a.webhook_secret_set ? '•••••••• (guardado; escreve para substituir)' : ''}">`, '', secretLabel ? '' : 'is-hidden')
      + `<div class="wide row end">${H.btn('Enviar teste', 'alerts-test', 'send', '', 'data-channel="webhook"')}</div></form></section>`;
  },
};

/* ---------------- actions: users and 2FA ---------------- */
const recoveryDialog = codes => { const h = UI.dialog({ title: '2FA ativo', icon: 'shield-check', size: 'sm', onClose: () => { if (Net.twofaReload) location.reload(); }, body:`${H.notice('Guarda estes códigos de recuperação num sítio seguro. Cada um funciona uma só vez e não voltam a ser mostrados.', 'warning')}<pre class="code recovery">${codes.map(esc).join('\n')}</pre>` }); h.setFooter(`<button class="button" data-copy="${esc(codes.join('\n'))}">${icon('copy')}Copiar</button><button class="button primary" data-close>Guardei os códigos</button>`); };
Object.assign(ACTIONS, {
  '2fa-setup': async () => {
    const s = await post('/auth/2fa/setup');
    UI.form({
      title: 'Ativar autenticação em dois passos', icon: 'shield-check', submitLabel: 'Confirmar e ativar',
      intro: (s.qr ? `<p class="muted">1. Na tua aplicação de autenticação (Google Authenticator, Microsoft Authenticator, Authy…) escolhe «Adicionar conta» → «Ler código QR» e aponta a câmara:</p><div class="totp-qr"><img src="${esc(s.qr)}" alt="Código QR para adicionar a conta à aplicação de autenticação" width="232" height="232"></div><p class="muted">Sem câmara? Escolhe «Introduzir chave de configuração» e cola a chave abaixo (tipo: baseado no tempo).</p>` : `<p class="muted">1. Na tua aplicação de autenticação escolhe «Adicionar conta» → «Introduzir chave de configuração» e cola a chave abaixo (tipo: baseado no tempo).</p>`)
        + `${secretBox('Chave secreta', s.secret)}${secretBox('Ligação otpauth (alternativa)', s.uri)}<p class="muted mt">2. Escreve o código de 6 dígitos que a aplicação mostra.</p>`,
      fields: [{ name: 'code', label: 'Código de 6 dígitos', required: true, mono: true, maxlength: 6, pattern: '[0-9]{6}', patternMessage: 'Seis dígitos.', autocomplete: 'one-time-code', wide: true }],
      async onSubmit(v) { const r = await post('/auth/2fa/enable', { code: v.code }); setTimeout(() => recoveryDialog(r.recovery_codes), 150); App.rerender(); },
    });
  },
  '2fa-disable': () => UI.form({
    title: 'Desativar 2FA', icon: 'lock', submitLabel: 'Desativar', intro: H.notice('A conta fica protegida só pela palavra-passe.', 'warning'),
    fields: [{ name: 'password', label: 'Palavra-passe', type: 'password', required: true, wide: true, autocomplete: 'current-password' }, { name: 'code', label: 'Código 2FA ou de recuperação', required: true, mono: true, wide: true }],
    async onSubmit(v) { await post('/auth/2fa/disable', v); UI.toast('2FA desativado.', { type: 'success' }); App.rerender(); },
  }),
  '2fa-policy': async el => {
    const v = el.dataset.policy;
    const done = () => post('/security/2fa-policy', { policy: v }).then(() => { UI.toast(v === 'off' ? 'O 2FA deixou de ser obrigatório.' : 'Regra guardada.', { type: 'success' }); App.rerender(); }, e => UI.toast(e.message, { type: 'error' }));
    if (v === 'off') return done();
    const ok = await UI.confirm({ title: v === 'all' ? 'Exigir 2FA a todas as contas' : 'Exigir 2FA aos administradores', confirmLabel: 'Exigir', message: 'No próximo pedido, cada conta abrangida sem 2FA vê um aviso e só pode ativá-lo (ou sair) até o fazer. Tu já tens 2FA, por isso continuas a entrar.' });
    if (ok) done();
  },
  'user-new': () => UI.form({
    title: 'Novo utilizador', icon: 'users', submitLabel: 'Criar utilizador',
    fields: [{ name: 'username', label: 'Nome de utilizador', required: true, minlength: 3, maxlength: 64, pattern: '[A-Za-z0-9._@-]+', patternMessage: 'Letras, números e . _ @ -', wide: true },
      { name: 'password', label: 'Palavra-passe inicial', type: 'password', required: true, minlength: 12, wide: true, help: 'Pelo menos 12 caracteres. A pessoa deve alterá-la no primeiro acesso.' },
      { name: 'role', label: 'Função', type: 'choice', wide: true, options: Object.entries(ROLE_LABEL).map(([value, [, label]]) => ({ value, label, description: ROLE_HELP[value] })), value: 'operator' }],
    async onSubmit(v) { await post('/users', v); UI.toast('Utilizador criado.', { type: 'success' }); App.rerender(); },
  }),
  'user-edit': el => UI.form({
    title: 'Editar ' + el.dataset.name, icon: 'users', submitLabel: 'Guardar', values: { role: el.dataset.role },
    fields: [{ name: 'role', label: 'Função', type: 'choice', wide: true, options: Object.entries(ROLE_LABEL).map(([value, [, label]]) => ({ value, label, description: ROLE_HELP[value] })) },
      { name: 'password', label: 'Nova palavra-passe (opcional)', type: 'password', minlength: 12, wide: true, help: 'Deixa vazio para manter. Ao alterar, as sessões desta pessoa terminam.' }],
    async onSubmit(v) { await patch('/users/' + el.dataset.id, { role: v.role, password: v.password || null }); UI.toast('Utilizador atualizado.', { type: 'success' }); App.rerender(); },
  }),
  'user-delete': el => operation({ title: 'Apagar ' + el.dataset.name, danger: true, icon: 'trash', confirmLabel: 'Apagar', message: `A conta <strong>${esc(el.dataset.name)}</strong> e as suas sessões são removidas.`, request: () => api('/users/' + el.dataset.id, { method: 'DELETE' }), success: 'Utilizador apagado.' }),
  'user-2fa-reset': el => operation({ title: 'Repor 2FA de ' + el.dataset.name, danger: true, icon: 'lock', confirmLabel: 'Repor', message: 'O 2FA desta conta é desligado; a pessoa pode voltar a ativá-lo depois de entrar.', request: () => post(`/users/${el.dataset.id}/2fa/reset`), success: '2FA reposto.' }),

  /* ---------- alerts ---------- */
  'alerts-master': el => { const on = !el.classList.contains('on'); el.classList.toggle('on', on); el.setAttribute('aria-checked', on); },
  'alerts-email-toggle': el => { const on = !el.classList.contains('on'); el.classList.toggle('on', on); el.setAttribute('aria-checked', on); },
  'alerts-telegram-toggle': el => { const on = !el.classList.contains('on'); el.classList.toggle('on', on); el.setAttribute('aria-checked', on); },
  'alerts-webhook-toggle': el => { const on = !el.classList.contains('on'); el.classList.toggle('on', on); el.setAttribute('aria-checked', on); },
  'alerts-save': async () => {
    const f = $('#alerts-form'), e = $('#alerts-email'), t = $('#alerts-telegram'), w = $('#alerts-webhook'), master = $('[data-action="alerts-master"]');
    const body = {
      enabled: master.classList.contains('on'), levels: ['warning', 'danger', 'update', 'info'].filter(k => f.elements['lvl-' + k].checked), cooldown_hours: Number(f.cooldown.value) || 6,
      email: { enabled: $('[data-action="alerts-email-toggle"]').classList.contains('on'), host: e.host.value.trim(), port: Number(e.port.value) || 587, security: e.security.value, username: e.username.value.trim(), sender: e.sender.value.trim(), to: e.to.value.trim(), password: e.password.value || null },
      telegram: { enabled: $('[data-action="alerts-telegram-toggle"]').classList.contains('on'), chat_id: t.chat_id.value.trim(), token: t.token.value || null },
      webhook: { enabled: $('[data-action="alerts-webhook-toggle"]').classList.contains('on'), kind: w.kind.value, url: w.url.value.trim() || null, secret: w.secret.value || null },
    };
    await post('/alerts', body); UI.toast('Alertas guardados.', { type: 'success' }); App.rerender();
  },
  'alerts-test': async el => {
    await ACTIONS['alerts-save']();
    try { await post('/alerts/test', { channel: el.dataset.channel }); UI.toast('Teste enviado. Verifica a caixa de entrada ou o chat.', { type: 'success' }); } catch (e) { UI.toast(e.message, { type: 'error', title: 'Teste falhou' }); }
  },

  /* ---------- backups ---------- */
  'backup-delete': el => operation({ title: 'Apagar backup', danger: true, icon: 'trash', confirmLabel: 'Apagar', message: `<code>${esc(el.dataset.name)}</code> é apagado do servidor.`, request: () => api(`/backup/files/${encodeURIComponent(el.dataset.name)}`, { method: 'DELETE' }), success: 'Backup apagado.' }),
  'backup-restore': el => {
    const dbs = (App.dbList || []).filter(d => d.name), guess = dbs.find(d => el.dataset.name.startsWith(d.name + '-')) || dbs[0];
    if (!dbs.length) { UI.toast('Não há bases de dados para restaurar neste servidor.', { type: 'warning' }); return; }
    UI.form({
      title: 'Restaurar backup', icon: 'refresh', submitLabel: 'Restaurar', intro: H.notice(`<strong>Isto substitui os dados da base escolhida</strong> pelo conteúdo de <code>${esc(el.dataset.name)}</code>. Antes de restaurar é criado automaticamente um backup «pre-restore» da base atual.`, 'danger'),
      values: { target: guess ? `${guess.engine}:${guess.name}${guess.container ? ':' + guess.container : ''}` : '' },
      fields: [{ name: 'target', label: 'Base de dados de destino', type: 'select', wide: true, options: dbs.map(d => ({ value: `${d.engine}:${d.name}${d.container ? ':' + d.container : ''}`, label: `${d.name} · ${d.engine}${d.container ? ' · container ' + d.container : ''}` })) },
        { name: 'confirm', label: 'Escreve o nome da base de dados para confirmar', required: true, mono: true, wide: true, autocomplete: 'off' }],
      async onSubmit(v) { const [engine, database, container] = v.target.split(':'); const r = await post(`/backup/files/${encodeURIComponent(el.dataset.name)}/restore`, { engine, database, container: container || null, confirm: v.confirm }); Jobs.track(r.job_id, 'Restauro de ' + database); UI.toast('Restauro em curso.', { type: 'success' }); },
    });
  },

  /* ---------- containers and stacks ---------- */
  'container-new': () => UI.form({
    title: 'Novo container', icon: 'box', submitLabel: 'Criar e iniciar', size: 'lg',
    intro: H.notice('As portas ficam publicadas só em <code>127.0.0.1</code>; expõe-nas ao público através de um subdomínio com proxy. Privilégios elevados e o socket do Docker são recusados.', '', 'shield-check'),
    values: { restart: 'unless-stopped' },
    fields: [{ name: 'image', label: 'Imagem', required: true, mono: true, placeholder: 'nginx:1.27 ou ghcr.io/org/app:1.0', wide: true },
      { name: 'name', label: 'Nome', required: true, mono: true, pattern: '[a-z0-9][a-z0-9_.-]{1,62}', patternMessage: 'Minúsculas, números, ponto, hífen ou sublinhado.' },
      { name: 'restart', label: 'Reinício', type: 'select', options: [['unless-stopped', 'Sempre, exceto se parado'], ['always', 'Sempre'], ['on-failure', 'Só em falha'], ['no', 'Nunca']].map(([value, label]) => ({ value, label })) },
      { name: 'ports', label: 'Portas (uma por linha)', type: 'textarea', rows: 3, mono: true, placeholder: '8080:80', help: 'host:container, publicadas em 127.0.0.1.' },
      { name: 'volumes', label: 'Volumes (um por linha)', type: 'textarea', rows: 3, mono: true, placeholder: 'dados:/var/lib/app', help: 'Volume nomeado ou pasta fora de áreas do sistema.' },
      { name: 'env', label: 'Variáveis de ambiente (CHAVE=valor)', type: 'textarea', rows: 4, mono: true, wide: true },
      { name: 'memory', label: 'Limite de memória', mono: true, placeholder: '512m', pattern: '[0-9]{2,6}[mg]', patternMessage: 'Ex.: 512m ou 2g.' },
      { name: 'command', label: 'Comando (opcional)', mono: true }],
    async onSubmit(v) {
      const env = Object.fromEntries(linesOf(v.env).map(l => { const i = l.indexOf('='); return i > 0 ? [l.slice(0, i), l.slice(i + 1)] : [l, '']; }));
      const r = await post('/containers', { image: v.image, name: v.name, restart: v.restart, ports: linesOf(v.ports), volumes: linesOf(v.volumes), env, memory: v.memory || '', command: v.command || '' });
      Jobs.track(r.job_id, 'Criar container ' + v.name); UI.toast('A criar o container…', { type: 'success' }); App.refreshSoon();
    },
  }),
  'stack-new': el => UI.form({
    title: el.dataset.name ? 'Editar stack ' + el.dataset.name : 'Publicar stack Compose', icon: 'layers', size: 'lg', submitLabel: 'Validar e publicar',
    intro: H.notice('O ficheiro é validado com <code>docker compose config</code> antes de arrancar. Serviços privilegiados, rede do host e montagens do sistema são recusados.', '', 'shield-check'),
    values: { name: el.dataset.name || '', compose: el.dataset.name ? (App.ctx.state.stacksData || []).find(s => s.name === el.dataset.name)?.compose || '' : 'services:\n  web:\n    image: nginx:1.27\n    restart: unless-stopped\n    ports:\n      - "127.0.0.1:8080:80"\n' },
    onChange(d, h) { const tpl = STACK_TEMPLATES[d.template]; if (!tpl || h.__tpl === d.template) return; h.__tpl = d.template; const set = (n, v) => { const f = $('[name=${n}]', h.el); if (f && !f.readOnly) f.value = v; }; set('name', tpl.name); set('compose', tpl.compose); set('env', tpl.env()); },
    fields: [...(el.dataset.name ? [] : [{ name: 'template', label: 'Começar de um modelo', type: 'select', wide: true, help: 'Escolhe um modelo e o painel preenche o Compose e gera as palavras-passe. Podes editar tudo antes de publicar.', options: [{ value: '', label: 'Em branco / colar o meu Compose' }, ...Object.entries(STACK_TEMPLATES).map(([value, t]) => ({ value, label: t.label }))] }]), { name: 'name', label: 'Nome da stack', required: true, mono: true, readonly: !!el.dataset.name, pattern: '[a-z0-9][a-z0-9_.-]{1,62}', patternMessage: 'Minúsculas, números, ponto, hífen ou sublinhado.', wide: true },
      { name: 'compose', label: 'docker-compose.yml', type: 'textarea', rows: 14, required: true, mono: true, wide: true, trim: false },
      { name: 'env', label: 'Ficheiro .env (opcional)', type: 'textarea', rows: 4, mono: true, wide: true, help: 'Guardado com permissões 0600.' }],
    async onSubmit(v) { const r = await post('/stacks', { name: v.name, compose: v.compose, env: v.env || '' }); (r.warnings || []).forEach(w => UI.toast(w, { type: 'warning', title: 'Compose' })); if (r.job_id) Jobs.track(r.job_id, 'Stack ' + v.name); UI.toast('Stack enviada para publicação.', { type: 'success' }); App.refreshSoon(); },
  }),
  'stack-op': el => operation({ title: `${{ up: 'Atualizar e iniciar', down: 'Parar e remover containers de', restart: 'Reiniciar', pull: 'Atualizar imagens de', stop: 'Parar' }[el.dataset.op]} ${el.dataset.name}`, icon: el.dataset.op === 'down' ? 'stop' : 'layers', danger: el.dataset.op === 'down', confirmLabel: 'Executar', message: `Executar <code>${esc(el.dataset.op)}</code> na stack <strong>${esc(el.dataset.name)}</strong>.`, details: el.dataset.op === 'down' ? ['Os volumes são mantidos.'] : [], request: () => post(`/stacks/${encodeURIComponent(el.dataset.name)}/${el.dataset.op}`) }),
  'stack-del': el => operation({ title: 'Apagar stack ' + el.dataset.name, danger: true, icon: 'trash', confirmLabel: 'Apagar', typeToConfirm: el.dataset.name, message: 'Os containers são removidos e o ficheiro Compose apagado. Os volumes nomeados são mantidos.', request: () => api('/stacks/' + encodeURIComponent(el.dataset.name), { method: 'DELETE' }) }),
  'stack-logs': async el => {
    const h = UI.dialog({ drawer: true, size: 'lg', title: el.dataset.name, eyebrow: 'Logs da stack', icon: 'terminal', body: H.skeleton() });
    try { const r = await api(`/stacks/${encodeURIComponent(el.dataset.name)}/logs?lines=300`, { force: true }); h.setBody(`<pre class="log">${esc(r.log || 'Sem entradas.')}</pre>`); const pre = $('pre', h.el); pre.scrollTop = pre.scrollHeight; } catch (e) { h.setBody(H.notice(esc(e.message), 'danger')); }
  },

  /* ---------- database users ---------- */
  'dbuser-reset': el => {
    const { engine, db, user } = el.dataset;
    UI.form({
      title: 'Repor palavra-passe de ' + user, icon: 'key', submitLabel: 'Repor palavra-passe',
      intro: H.notice('As aplicações que usam este utilizador deixam de ligar até atualizares a variável de ambiente (ex.: <code>DATABASE_URL</code>). A nova palavra-passe é mostrada uma só vez.', 'warning'),
      fields: [{ name: 'password', label: 'Nova palavra-passe (opcional)', type: 'password', wide: true, help: 'Deixa vazio para gerar uma palavra-passe forte.' }],
      async onSubmit(v) { const r = await post(`/db/${engine}/${encodeURIComponent(db)}/users/${encodeURIComponent(user)}/password`, { password: v.password || null }); setTimeout(() => credentialsDialog(r), 150); },
    });
  },
  'dbuser-perms': el => {
    const { engine, db, user } = el.dataset;
    UI.form({
      title: 'Permissões de ' + user, icon: 'shield', submitLabel: 'Aplicar permissões', intro: `<p class="muted">Nível de acesso à base <code>${esc(db)}</code>. Substitui as permissões atuais nesta base.</p>`, values: { level: 'readwrite' },
      fields: [{ name: 'level', label: 'Nível', type: 'choice', wide: true, options: [{ value: 'readonly', label: 'Só leitura', description: 'SELECT' }, { value: 'readwrite', label: 'Leitura e escrita', description: 'SELECT, INSERT, UPDATE, DELETE' }, { value: 'owner', label: 'Controlo total', description: 'Também altera a estrutura' }] }],
      async onSubmit(v) { await post(`/db/${engine}/${encodeURIComponent(db)}/users/${encodeURIComponent(user)}/permissions`, { level: v.level }); UI.toast('Permissões atualizadas.', { type: 'success' }); },
    });
  },
  'dbuser-new': el => {
    const { engine, db } = el.dataset;
    UI.form({
      title: 'Novo utilizador em ' + db, icon: 'users', submitLabel: 'Criar utilizador', values: { level: 'readwrite' },
      fields: [{ name: 'user', label: 'Nome', required: true, mono: true, pattern: '[A-Za-z_][A-Za-z0-9_]{0,62}', patternMessage: 'Letras, números e sublinhado.', wide: true },
        { name: 'level', label: 'Nível', type: 'choice', wide: true, options: [{ value: 'readonly', label: 'Só leitura' }, { value: 'readwrite', label: 'Leitura e escrita' }, { value: 'owner', label: 'Controlo total' }] }],
      async onSubmit(v) { const r = await post(`/db/${engine}/${encodeURIComponent(db)}/users`, { user: v.user, level: v.level }); App.rerender(); setTimeout(() => credentialsDialog(r), 150); },
    });
  },
  'dbuser-delete': el => operation({ title: 'Remover ' + el.dataset.user, danger: true, icon: 'trash', confirmLabel: 'Remover', typeToConfirm: el.dataset.user, message: `O utilizador <code>${esc(el.dataset.user)}</code> perde o acesso. Os dados não são apagados.`, request: () => api(`/db/${el.dataset.engine}/${encodeURIComponent(el.dataset.db)}/users/${encodeURIComponent(el.dataset.user)}`, { method: 'DELETE' }), success: 'Utilizador removido.' }),
});
function credentialsDialog(r) {
  const h = UI.dialog({ title: 'Credenciais de ' + r.user, icon: 'key', size: 'sm', body: `${H.notice('Guarda estes dados agora: a palavra-passe não volta a ser mostrada.', 'warning')}${secretBox('Palavra-passe', r.password)}${secretBox('URL de ligação', r.url)}${r.note ? `<p class="muted mt">${esc(r.note)}</p>` : ''}` });
  h.setFooter('<button class="button primary" data-close>Concluído</button>');
}

/* Modelos prontos de stacks: o painel gera as palavras-passe e só publica em 127.0.0.1 (acesso externo, só por Nginx ou túnel). */
const randomSecret = (n = 24) => Array.from(crypto.getRandomValues(new Uint8Array(n)), b => 'abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'[b % 56]).join('');
const STACK_TEMPLATES = {
  postgres: { label: 'PostgreSQL 16', name: 'postgres', compose: 'services:\n  db:\n    image: postgres:16-alpine\n    restart: unless-stopped\n    environment:\n      POSTGRES_USER: app\n      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}\n      POSTGRES_DB: app\n    volumes:\n      - pgdata:/var/lib/postgresql/data\n    ports:\n      - "127.0.0.1:5432:5432"\nvolumes:\n  pgdata:\n', env: () => `POSTGRES_PASSWORD=${randomSecret()}\n` },
  mariadb: { label: 'MariaDB 11', name: 'mariadb', compose: 'services:\n  db:\n    image: mariadb:11\n    restart: unless-stopped\n    environment:\n      MARIADB_ROOT_PASSWORD: ${MARIADB_ROOT_PASSWORD}\n      MARIADB_DATABASE: app\n    volumes:\n      - mariadata:/var/lib/mysql\n    ports:\n      - "127.0.0.1:3306:3306"\nvolumes:\n  mariadata:\n', env: () => `MARIADB_ROOT_PASSWORD=${randomSecret()}\n` },
  redis: { label: 'Redis 7', name: 'redis', compose: 'services:\n  redis:\n    image: redis:7-alpine\n    restart: unless-stopped\n    command: ["redis-server", "--requirepass", "${REDIS_PASSWORD}", "--appendonly", "yes"]\n    volumes:\n      - redisdata:/data\n    ports:\n      - "127.0.0.1:6379:6379"\nvolumes:\n  redisdata:\n', env: () => `REDIS_PASSWORD=${randomSecret()}\n` },
  kuma: { label: 'Uptime Kuma (monitorização)', name: 'uptime-kuma', compose: 'services:\n  kuma:\n    image: louislam/uptime-kuma:1\n    restart: unless-stopped\n    volumes:\n      - kumadata:/app/data\n    ports:\n      - "127.0.0.1:3001:3001"\nvolumes:\n  kumadata:\n', env: () => '' },
  nginx: { label: 'Nginx (site de teste)', name: 'web', compose: 'services:\n  web:\n    image: nginx:1.27\n    restart: unless-stopped\n    ports:\n      - "127.0.0.1:8080:80"\n', env: () => '' },
};

Object.assign(ACTIONS, {
  // 0.9.1 · janela de manutenção dos alertas
  'maint-start': async el => {
    const minutes = +el.dataset.min;
    UI.form({ title: 'Janela de manutenção', eyebrow: 'Alertas', icon: 'clock', submitLabel: 'Silenciar alertas',
      intro: H.notice(`Durante ${minutes >= 60 ? minutes / 60 + (minutes === 60 ? ' hora' : ' horas') : minutes + ' minutos'} nenhum alerta é enviado (email, Telegram, webhook). Acaba sozinha.`, 'info'),
      fields: [{ name: 'reason', label: 'Motivo (opcional)', maxlength: 140, wide: true, placeholder: 'Ex.: atualização do sistema e reinício' }],
      async onSubmit(v) { await post('/alerts/maintenance', { minutes, reason: v.reason || '' }); UI.toast('Alertas em silêncio.', { type: 'success' }); App.rerender(); } });
  },
  'maint-end': async () => { await api('/alerts/maintenance', { method: 'DELETE' }); UI.toast('Janela de manutenção terminada: os alertas voltam a ser enviados.', { type: 'success' }); App.rerender(); },
});