/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:8e4a503e66167938 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* Entrar com o GitHub (Device Flow) e escolher repositórios da conta ligada.
   Sem URL de retorno nem segredos no navegador: o painel mostra um código, a pessoa autoriza em github.com/login/device
   e o servidor recebe e guarda o token cifrado. Se o Client ID ainda não estiver definido, o assistente explica como obtê-lo;
   o token pessoal continua disponível como alternativa. */

const GithubLink = {
  state: null,
  async oauth(force) { if (!GithubLink.state || force) GithubLink.state = await api('/git/oauth', { force: true }).catch(() => ({ configured: false, client_id: '' })); return GithubLink.state; },

  /** Configura a OAuth App: só o Client ID (login por código) ou Client ID + Secret da app do administrador (login direto, sem código). */
  setup() {
    return new Promise(async resolve => {
      let saved = false;
      const s = await GithubLink.oauth(true);
      UI.form({
        title: 'Ligação ao GitHub', icon: 'github', submitLabel: 'Guardar', size: 'lg', onClose: () => resolve(saved),
        values: { client_id: s.default ? '' : s.client_id },
        intro: `<p class="muted">O painel já traz uma OAuth App pronta: o login faz-se com um código curto. Para <strong>entrar com um clique, sem código</strong>, cria a tua própria OAuth App e cola abaixo o Client ID e o Client Secret.</p><ol class="steps-list"><li>${'<a href="https://github.com/settings/developers" target="_blank" rel="noopener">GitHub → Settings → Developer settings → OAuth Apps → New OAuth App</a>'}.</li><li><strong>Authorization callback URL</strong>: <code>${esc(s.callback_url)}</code> <button type="button" class="icon-button" data-copy="${esc(s.callback_url)}" aria-label="Copiar endereço">${icon('copy')}</button><br><small class="muted">Se acedes por túnel SSH, regista <code>http://127.0.0.1/api/git/oauth/callback</code> (o GitHub ignora a porta em 127.0.0.1). Com domínio, acrescenta também o endereço acima.</small></li><li>Em <strong>Client secrets</strong> escolhe <strong>Generate a new client secret</strong> e copia-o: fica cifrado neste servidor.</li></ol>`,
        fields: [{ name: 'client_id', label: 'Client ID', mono: true, wide: true, placeholder: s.default ? 'Vazio = OAuth App do painel (login por código)' : 'Ov23li…', maxlength: 40 },
          { name: 'client_secret', label: 'Client Secret (opcional)', type: 'password', mono: true, wide: true, placeholder: s.web_ready ? '•••••••• (guardado; escreve para substituir)' : '40 caracteres', help: 'Só com Client ID próprio. Ativa o login direto, sem código.' }],
        async onSubmit(v) { await post('/git/oauth/config', { client_id: v.client_id || '', client_secret: v.client_secret || null }); GithubLink.state = null; saved = true; UI.toast('Ligação ao GitHub guardada.', { type: 'success' }); },
      });
    });
  },

  /** Login direto: abre o GitHub numa janela, o utilizador clica em «Authorize» e a janela fecha-se sozinha. */
  webLogin(opts = {}) {
    return new Promise(resolve => {
      let result = null, popup = null, watch = null;
      const h = UI.dialog({ title: 'Entrar com o GitHub', icon: 'github', size: 'sm', body: `<div class="gh-flow"><p class="muted">Escolhe o que o painel pode ver nesta conta.</p><div class="choice-grid">${[['repo', 'Todos os repositórios', 'Públicos e privados, incluindo organizações.'], ['public', 'Só repositórios públicos', 'O painel nunca vê código privado.']].map(([v, l, d], i) => `<label class="choice"><input type="radio" name="gh-scope" value="${v}" ${i ? '' : 'checked'}><span><strong>${l}</strong><small>${d}</small></span></label>`).join('')}</div></div>`, onClose: () => { clearInterval(watch); window.removeEventListener('message', onMessage); resolve(result); } });
      const onMessage = async e => {
        if (e.origin !== location.origin || e.data?.xdc !== 'github') return;
        clearInterval(watch);
        if (!e.data.ok) { $('[data-gh-status]', h.el) && ($('[data-gh-status]', h.el).innerHTML = `${icon('warning')}<span>${esc(e.data.message || 'A ligação falhou.')}</span>`); return; }
        GitCheck.credentials = null;
        const creds = await GitCheck.load(true);
        result = creds.find(c => c.id === e.data.credential) || creds.at(-1) || null;
        UI.toast(`Conta @${e.data.login} ligada.`, { type: 'success', title: 'GitHub' });
        h.close();
      };
      window.addEventListener('message', onMessage);
      h.setFooter(`<button class="button" data-close>Cancelar</button><button class="button primary" data-gh-go>${icon('github')}Continuar no GitHub</button>`);
      $('[data-gh-go]', h.el).onclick = async e => {
        const btn = e.currentTarget, scope = $('input[name=gh-scope]:checked', h.el).value;
        btn.disabled = true; btn.classList.add('is-busy');
        let start;
        try { start = await post('/git/oauth/web/start', { scope, label: opts.label || '', popup: true }); } catch (err) { btn.disabled = false; btn.classList.remove('is-busy'); UI.toast(err.message, { type: 'error', title: 'GitHub' }); return; }
        popup = window.open(start.url, 'xdc-github', 'width=640,height=780,menubar=no,toolbar=no');
        if (!popup) { const r = await post('/git/oauth/web/start', { scope, label: opts.label || '', popup: false }); location.href = r.url; return; }
        h.setBody(`<div class="gh-flow"><div class="gh-wait" data-gh-status>${icon('refresh')}<span>A aguardar a autorização na janela do GitHub…</span></div><p class="muted">Se a janela não abriu, <a href="${esc(start.url)}" target="_blank" rel="noopener">abre o GitHub aqui</a>.</p></div>`);
        h.setFooter('<button class="button" data-close>Cancelar</button>');
        watch = setInterval(() => { if (popup.closed) { clearInterval(watch); setTimeout(() => { if (!result) { const el = $('[data-gh-status]', h.el); if (el) el.innerHTML = `${icon('warning')}<span>A janela foi fechada antes de concluir.</span>`; } }, 700); } }, 800);
      };
    });
  },

  /** O ecrã do código: três passos, o código numa só linha (uma casa por carácter) que encolhe com a janela. */
  deviceBody(flow) {
    const code = String(flow.user_code), cells = [...code].map(c => c === '-' ? '<i></i>' : `<span>${esc(c)}</span>`).join('');
    const link = `${flow.verification_uri}?user_code=${encodeURIComponent(code)}`;
    return `<div class="gh-flow"><ol class="gh-steps">`
      + `<li><b>1</b><div><strong>Copia o código</strong><small>Já está na área de transferência.</small></div></li>`
      + `<li class="gh-code-row"><button type="button" class="gh-code mono" translate="no" data-copy="${esc(code)}" aria-label="Copiar o código ${esc(code)}" title="Clica para copiar">${cells}</button><button type="button" class="button sm" data-copy="${esc(code)}">${icon('copy')}Copiar código</button></li>`
      + `<li><b>2</b><div><strong>Abre o GitHub</strong><small>Cola o código em github.com/login/device.</small></div></li>`
      + `<li class="gh-open"><a class="button primary full" href="${esc(link)}" target="_blank" rel="noopener" data-copy="${esc(code)}">${icon('external')}Abrir o GitHub</a></li>`
      + `<li><b>3</b><div><strong>Autoriza o acesso</strong><small>Esta janela fecha sozinha quando o GitHub confirmar.</small></div></li>`
      + `</ol><div class="gh-wait" data-gh-status role="status">${icon('refresh')}<span>À espera da autorização…</span></div></div>`;
  },

  /** Fluxo completo: escolhe o âmbito, mostra o código e espera pela autorização. Resolve com a credencial criada (ou null). */
  async login(opts = {}) {
    let s = await GithubLink.oauth(true);
    if (!s.configured) { if (!(await GithubLink.setup())) return null; s = await GithubLink.oauth(true); }
    if (s.web_ready) return GithubLink.webLogin(opts);
    return new Promise(resolve => {
      let done = false, timer = null, result = null;
      const h = UI.dialog({ title: 'Entrar com o GitHub', icon: 'github', size: 'sm', body: `<div class="gh-flow"><p class="muted">Escolhe o que o painel pode ver nesta conta.</p><div class="choice-grid">${[['repo', 'Todos os repositórios', 'Públicos e privados, incluindo organizações. Necessário para projetos privados.'], ['public', 'Só repositórios públicos', 'O painel nunca vê código privado.']].map(([v, l, d], i) => `<label class="choice"><input type="radio" name="gh-scope" value="${v}" ${i ? '' : 'checked'}><span><strong>${l}</strong><small>${d}</small></span></label>`).join('')}</div></div>`, onClose: () => { clearInterval(timer); resolve(result); } });
      h.setFooter(`<button class="button" data-close>Cancelar</button><button class="button primary" data-gh-start>${icon('github')}Continuar</button>`);
      $('[data-gh-start]', h.el).onclick = async e => {
        const scope = $('input[name=gh-scope]:checked', h.el).value, btn = e.currentTarget;
        btn.disabled = true; btn.classList.add('is-busy');
        let flow;
        try { flow = await post('/git/oauth/start', { scope }); } catch (err) { btn.disabled = false; btn.classList.remove('is-busy'); UI.toast(err.message, { type: 'error', title: 'GitHub' }); return; }
        const expires = Date.now() + flow.expires_in * 1000;
        copyText(flow.user_code, 'Código copiado. Cola-o no GitHub (Ctrl+V).');
        h.setBody(GithubLink.deviceBody(flow));
        h.setFooter('<button class="button" data-close>Cancelar</button>');
        const status = html => { const el = $('[data-gh-status]', h.el); if (el) el.innerHTML = html; };
        const tick = async () => {
          if (done) return;
          if (Date.now() > expires) { clearInterval(timer); status(`${icon('warning')}<span>O código expirou. Fecha e tenta de novo.</span>`); return; }
          try {
            const r = await post('/git/oauth/poll', { flow: flow.flow, label: opts.label || '' });
            if (r.status === 'ok') { done = true; clearInterval(timer); result = r.credential; GitCheck.credentials = null; UI.toast(`Conta @${r.credential.login} ligada.`, { type: 'success', title: 'GitHub' }); h.close(); }
            else if (r.status !== 'pending') { done = true; clearInterval(timer); status(`${icon('warning')}<span>${esc(r.message || 'A ligação falhou.')}</span>`); }
          } catch (err) { status(`${icon('warning')}<span>${esc(err.message)}</span>`); }
        };
        timer = setInterval(tick, Math.max(5, flow.interval) * 1000 + 500);
      };
    });
  },

  /** Contas que servem para escolher repositórios: a credencial criada só para atualizar o painel nunca entra. */
  usable(creds) { return creds.filter(c => c.purpose !== 'panel' && c.label !== 'Atualizações do painel'); },
  best(creds) { const u = GithubLink.usable(creds); return u.find(c => (c.scopes || '').includes('repo')) || u.find(c => c.kind === 'classic') || u[0] || null; },

  /** Lista todos os repositórios da conta (públicos, privados e de organizações) e devolve {url, branch, credential, name, private} do escolhido. */
  async pick(credential) {
    let creds = await GitCheck.load(true);
    if (!GithubLink.usable(creds).length) { const c = await GitCheck.connect(); if (!c) return null; creds = await GitCheck.load(true); credential = c.id; }
    const usable = GithubLink.usable(creds);
    credential = usable.find(c => c.id === credential)?.id || GithubLink.best(creds).id;
    return new Promise(resolve => {
      let picked = null, repos = [], cred = credential, account = null, owner = '', visibility = 'all';
      const h = UI.dialog({ title: 'Escolher repositório', icon: 'github', size: 'lg', body: H.skeleton(), onClose: () => resolve(picked) });
      const draw = () => {
        const needle = ($('[data-gh-search]', h.el)?.value || '').trim().toLowerCase();
        const rows = repos.filter(r => (!owner || r.owner === owner) && (visibility === 'all' || (visibility === 'private') === r.private) && (!needle || r.full_name.toLowerCase().includes(needle) || (r.description || '').toLowerCase().includes(needle) || (r.language || '').toLowerCase().includes(needle))).slice(0, 150);
        $('[data-gh-list]', h.el).innerHTML = rows.length ? rows.map(r => `<button type="button" class="repo-row" data-gh-repo="${esc(r.full_name)}"><span class="repo-name"><strong>${esc(r.full_name)}</strong>${r.private ? badge('warn', 'Privado') : badge('info', 'Público')}${r.fork ? badge('mute', 'Fork') : ''}${r.archived ? badge('mute', 'Arquivado') : ''}</span><small class="muted">${esc(r.description || 'Sem descrição')}</small><span class="repo-meta">${r.language ? `<span>${esc(r.language)}</span>` : ''}<span>${esc(r.default_branch || '')}</span>${r.pushed_at ? `<span>${fmt.ago(Date.parse(r.pushed_at) / 1000)}</span>` : ''}</span></button>`).join('') : H.empty('Sem resultados', 'Nenhum repositório corresponde ao filtro.', 'search');
        setText('[data-gh-count]', `${rows.length} de ${repos.length} repositórios · ${account.private} privados · ${account.public} públicos`, h.el);
      };
      const load = async refresh => {
        h.setBody(H.skeleton());
        try { const r = await api(`/git/repos?credential=${encodeURIComponent(cred)}${refresh ? '&refresh=true' : ''}`, { force: true }); repos = r.repos; account = r.account; }
        catch (e) { h.setBody(H.notice(esc(e.message), 'danger')); return; }
        const owners = Object.entries(account.owners).sort((x, y) => y[1] - x[1]);
        const limited = !account.private_access ? H.notice(`<strong>Esta ligação não vê repositórios privados.</strong> Foi autorizada só para repositórios públicos. <button type="button" class="button tiny primary" data-gh-upgrade>${icon('github')}Autorizar repositórios privados</button>`, 'warning', 'lock') : '';
        const orgHint = `<small class="muted">Falta uma organização? Um dono da organização tem de aprovar a app em ${'<a href="https://github.com/settings/connections/applications/' + esc(account.client_id) + '" target="_blank" rel="noopener">GitHub → Authorized OAuth Apps</a>'} (botão «Grant» ao lado da organização).</small>`;
        h.setBody(`<div class="repo-picker">${limited}<div class="row">${usable.length > 1 ? `<select data-gh-cred aria-label="Conta GitHub">${usable.map(c => `<option value="${esc(c.id)}" ${c.id === cred ? 'selected' : ''}>@${esc(c.login)} · ${esc(c.label)}</option>`).join('')}</select>` : `<span class="muted">@${esc(account.login)}</span>`}<select data-gh-owner aria-label="Dono"><option value="">Todos os donos (${repos.length})</option>${owners.map(([o, n]) => `<option value="${esc(o)}" ${o === owner ? 'selected' : ''}>${esc(o)} (${n})</option>`).join('')}</select><select data-gh-vis aria-label="Visibilidade">${[['all', 'Todos'], ['private', 'Privados'], ['public', 'Públicos']].map(([v, l]) => `<option value="${v}" ${v === visibility ? 'selected' : ''}>${l}</option>`).join('')}</select><button type="button" class="icon-button" data-gh-refresh aria-label="Atualizar lista">${icon('refresh')}</button></div><label class="search-field">${icon('search')}<input type="search" data-gh-search placeholder="Pesquisar por nome, descrição ou linguagem…" autocomplete="off" aria-label="Pesquisar repositórios"></label><div class="repo-list" data-gh-list></div><small class="faint" data-gh-count></small>${orgHint}</div>`);
        draw();
        $('[data-gh-search]', h.el).oninput = draw;
        $('[data-gh-owner]', h.el).onchange = e => { owner = e.target.value; draw(); };
        $('[data-gh-vis]', h.el).onchange = e => { visibility = e.target.value; draw(); };
        $('[data-gh-refresh]', h.el).onclick = () => load(true);
        $('[data-gh-cred]', h.el)?.addEventListener('change', e => { cred = e.target.value; owner = ''; load(); });
        $('[data-gh-upgrade]', h.el)?.addEventListener('click', async () => { const c = await GithubLink.login(); if (c) { await GitCheck.load(true); cred = c.id; load(true); } });
        $('[data-gh-search]', h.el).focus();
      };
      h.el.addEventListener('click', e => {
        const b = e.target.closest('[data-gh-repo]'); if (!b) return;
        const r = repos.find(x => x.full_name === b.dataset.ghRepo);
        picked = { url: r.url, branch: r.default_branch, credential: cred, name: r.name, private: r.private, full_name: r.full_name }; h.close();
      });
      load();
    });
  },
};

/* The wizards' "link account" step now offers the GitHub login first; the personal token stays as the fallback. */
GitCheck.connectToken = GitCheck.connect;
GitCheck.connect = async function () {
  const s = await GithubLink.oauth(true);
  if (s.configured) return GithubLink.login();
  const choice = await new Promise(resolve => {
    let picked = null;
    const h = UI.dialog({ title: 'Ligar conta GitHub', icon: 'github', size: 'sm', body: '<p>Com <strong>Entrar com o GitHub</strong> autorizas a conta num clique e o painel lista todos os teus repositórios. Falta só definir o Client ID de uma OAuth App (2 minutos, uma vez).</p>', onClose: () => resolve(picked) });
    h.setFooter('<button class="button" data-pick="token">Usar token pessoal</button><button class="button primary" data-pick="oauth">Ativar Entrar com o GitHub</button>');
    h.el.addEventListener('click', e => { const b = e.target.closest('[data-pick]'); if (b) { picked = b.dataset.pick; h.close(); } });
  });
  if (!choice) return null;
  return choice === 'oauth' ? GithubLink.login() : GitCheck.connectToken();
};
const gitFields = GitCheck.fields, gitMount = GitCheck.mount;
GitCheck.fields = st => gitFields.call(GitCheck, { ...st }).replace('<div class="form-grid">', `<div class="form-grid"><div class="wide git-pick-row"><button type="button" class="button" data-git-pick>${icon('github')}Escolher dos meus repositórios</button><small class="muted">ou cola o URL abaixo</small></div>`);
GitCheck.mount = function (body, st, ctl, onDetected) {
  gitMount.call(GitCheck, body, st, ctl, onDetected);
  const pick = $('[data-git-pick]', body); if (!pick) return;
  pick.onclick = async () => {
    const r = await GithubLink.pick(st.credential || GithubLink.best(GitCheck.credentials || [])?.id || null);
    if (!r) return;
    st.repository = r.url; st.credential = r.credential; st.branch = r.branch || 'main'; st.verify = null; st.branches = null;
    if (!st.name) { st.name = r.name; st.id = slugify(r.name); }
    ctl.redraw(); $('[data-git-verify]', body)?.click();
  };
};

/* ---------------- Settings → GitHub: login status on top of the accounts table ---------------- */
const githubTab = SettingsTabs.github;
SettingsTabs.github = async function () {
  const [s, table] = await Promise.all([GithubLink.oauth(true), githubTab.call(SettingsTabs)]);
  const head = `<section class="panel pad stack"><div class="row"><div class="grow2"><h2>Entrar com o GitHub</h2><p class="muted">${s.web_ready ? 'Login direto ativo: clicas em «Authorize» no GitHub e a conta fica ligada, sem códigos. O painel passa a listar todos os teus repositórios.' : 'Autoriza a tua conta com um código curto. Para entrar com um clique, sem código, configura a tua própria OAuth App (Client ID + Secret).'}</p></div>${s.web_ready ? badge('ok', 'Login direto') : badge('info', 'Login por código')}</div><div class="row wrap">${H.btn('Entrar com o GitHub', 'gh-login', 'github', 'primary')}${H.btn(s.web_ready ? 'Alterar OAuth App' : 'Configurar login direto', 'gh-setup', 'settings')}${Guide.button('github-oauth', 'Como criar a OAuth App')}<small class="muted mono">Client ID ${esc(s.client_id.slice(0, 6))}…${s.default ? ' (do painel)' : ''}</small></div></section>`;
  return head + table;
};
Object.assign(ACTIONS, {
  'gh-login': async () => { const c = await GithubLink.login(); if (c) App.rerender(); },
  'gh-setup': async () => { if (await GithubLink.setup()) App.rerender(); },
});

setTimeout(() => { const m = location.hash.match(/(linked|github_error)=([^&]+)/); if (m && typeof UI !== 'undefined') { UI.toast(m[1] === 'linked' ? `Conta @${decodeURIComponent(m[2])} ligada.` : decodeURIComponent(m[2]).replace(/\+/g, ' '), { type: m[1] === 'linked' ? 'success' : 'error', title: 'GitHub' }); history.replaceState(null, '', '#settings/github'); } }, 1800);
