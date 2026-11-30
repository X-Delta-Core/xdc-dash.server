'use strict';
/* Page modules. Each page: { title, render(ctx) -> html, mount?(ctx, root) }.
   ctx gives lifecycle helpers: every(ms, fn), onLive(fn), onLeave(fn), rerender(), go(hash). */

const RUNTIMES = { static: ['Site estático', 'globe', 'Ficheiros servidos diretamente pelo Nginx.'], node: ['Node.js', 'box', 'Processo npm start gerido pelo systemd.'], php: ['PHP-FPM', 'terminal', 'Pedidos PHP processados pelo PHP-FPM.'] };
const CATALOG = {
  nginx: ['Nginx', 'Web server e reverse proxy para múltiplos domínios.', 'globe', 'nginx'],
  postgresql: ['PostgreSQL', 'Base de dados relacional com inventário e backups.', 'database'],
  mariadb: ['MariaDB', 'Motor de base de dados compatível com MySQL.', 'database'],
  redis: ['Redis', 'Cache em memória e filas para as aplicações.', 'layers'],
  certbot: ['Certbot', 'Certificados TLS e renovação com Let’s Encrypt.', 'lock', 'certbot'],
  fail2ban: ['Fail2ban', 'Proteção contra tentativas repetidas de acesso.', 'shield'],
  nodejs: ['Node.js + npm', 'Runtime e dependências para aplicações JavaScript.', 'box'],
  php: ['PHP-FPM', 'Processamento PHP para os teus sites.', 'terminal'],
};
const slugify = s => String(s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').replace(/^[^a-z]+/, '').slice(0, 31);
const DOMAIN_RE = /^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/;
const jobKind = kind => {
  const p = String(kind || '').split('.');
  const map = { deploy: 'Deploy', rollback: 'Rollback', tls: 'Certificado TLS', install: 'Instalação', backup: 'Backup', start: 'Iniciar', stop: 'Parar', restart: 'Reiniciar', reload: 'Recarregar' };
  if (p[0] === 'site') return [`${map[p[2]] || p[2]} · ${p[1]}`, p[2] === 'tls' ? 'lock' : p[2] === 'rollback' ? 'refresh' : 'rocket'];
  if (p[0] === 'package') return [`Instalar ${p[2]}`, 'download'];
  if (p[0] === 'service') return [`${map[p[2]] || p[2]} ${p[1]}`, 'layers'];
  if (p[0] === 'container') return [`${map[p[2]] || p[2]} container ${p[1].slice(0, 12)}`, 'box'];
  if (p[0] === 'database') return [`Backup ${p.slice(2).join('.')}`, 'database'];
  if (p[0] === 'api') return [`${map[p[2]] || ({ nginx: 'Nginx', delete: 'Remover' }[p[2]] || p[2])} · API ${p[1]}`, 'plug'];
  if (p[0] === 'panel') return [p[1] === 'rollback' ? 'Repor versão do painel' : 'Atualizar o painel', 'download'];
  if (p[0] === 'firewall') return [`Firewall · ${p.slice(1).join(' ')}`, 'shield'];
  if (p[0] === 'domain') return [`${({ create: 'Criar', delete: 'Remover', connect: 'Ligar', tls: 'HTTPS' }[p.at(-1)] || p.at(-1))} ${p.slice(1, -1).join('.')}`, 'globe'];
  if (p[0] === 'certificate') return [`Renovar certificado ${p.slice(1, -1).join('.')}`, 'lock'];
  return [kind, 'activity'];
};
const jobDuration = j => j.finished ? fmt.duration(j.finished - j.created) : j.status === 'running' ? fmt.duration(Date.now() / 1000 - j.created) : '—';

/* ---------------- shared widgets ---------------- */
function jobsTable(id, jobs, compact = false) {
  return UI.table({
    id, rows: jobs, pageSize: compact ? 6 : 20, search: !compact, footer: !compact, sort: ['created', 'desc'],
    filters: compact ? null : { get: j => j.status, options: [{ value: 'running', label: 'Em execução' }, { value: 'success', label: 'Concluídas' }, { value: 'failed', label: 'Falhadas' }, { value: 'interrupted', label: 'Interrompidas' }] },
    searchKeys: j => [j.kind, j.id, j.status], searchPlaceholder: 'Pesquisar operações…',
    onRow: j => Jobs.open(j.id),
    columns: [
      { key: 'kind', label: 'Operação', render: (j, q) => { const [label, ico] = jobKind(j.kind); return `<span class="table-name">${H.tile(ico, j.status === 'failed' ? 'red' : j.status === 'success' ? 'teal' : '', 'sm')}<span><strong>${highlight(label, q)}</strong><small class="mono">${esc(j.id)}</small></span></span>`; } },
      { key: 'status', label: 'Estado', render: j => badge(j.status) },
      { key: 'created', label: 'Início', render: j => `<span title="${esc(fmt.date(j.created))}">${fmt.ago(j.created)}</span>` },
      ...(compact ? [] : [{ key: 'duration', label: 'Duração', sort: j => (j.finished || Date.now() / 1000) - j.created, render: j => `<span class="num">${jobDuration(j)}</span>` }]),
      { label: '', sort: false, align: 'right', render: j => `<button class="button tiny" data-action="job" data-id="${esc(j.id)}">${icon('terminal')}Log</button>` },
    ],
    empty: H.empty('Ainda sem operações', 'Deploys, instalações e backups aparecem aqui com o respetivo log.', 'git'),
  });
}
function sitesTable(id, sites, compact = false) {
  return UI.table({
    id, rows: sites, pageSize: compact ? 5 : 20, search: !compact, footer: !compact, searchPlaceholder: 'Pesquisar sites, domínios, repositórios…',
    searchKeys: s => [s.name, s.domain, s.id, s.repository, s.runtime], onRow: s => App.go('sites/' + s.id),
    filters: compact ? null : { get: s => s.runtime, options: Object.entries(RUNTIMES).map(([v, [l]]) => ({ value: v, label: l })) },
    columns: [
      { key: 'name', label: 'Site / aplicação', render: (s, q) => `<span class="table-name">${H.tile(RUNTIMES[s.runtime]?.[1] || 'globe', s.runtime === 'node' ? 'teal' : s.runtime === 'php' ? 'violet' : '', 'sm')}<span><strong>${highlight(s.name, q)}</strong><small>${highlight(s.domain, q)}</small></span></span>` },
      { key: 'status', label: 'Estado', render: s => badge(s.status) },
      ...(compact ? [] : [{ key: 'runtime', label: 'Runtime', render: s => `<span class="badge plain">${esc(RUNTIMES[s.runtime]?.[0] || s.runtime)}</span>` }, { key: 'branch', label: 'Branch', render: s => `<code>${esc(s.branch)}</code>` }]),
      { key: 'deployed_at', label: 'Último deploy', render: s => s.deployed_at ? `<strong class="mono">${esc(s.commit?.slice(0, 7) || '—')}</strong><small>${fmt.ago(s.deployed_at)}</small>` : '<span class="faint">Por publicar</span>' },
      { label: '', sort: false, align: 'right', render: s => `<a class="icon-button" href="#sites/${esc(s.id)}" aria-label="Gerir ${esc(s.name)}">${icon('chevron')}</a>` },
    ],
    empty: H.empty('O teu próximo projeto começa aqui', 'Adiciona um domínio e um repositório GitHub. O XDC prepara a estrutura para publicares o site.', 'globe', H.btn('Criar primeiro site', 'new-site', 'plus', 'primary')),
  });
}
function processTable(id, rows, compact = false) {
  return UI.table({
    id, rows, pageSize: compact ? 6 : 25, search: !compact, footer: !compact, sort: compact ? null : ['memory', 'desc'], searchPlaceholder: 'Pesquisar por nome, PID ou utilizador…',
    searchKeys: p => [p.name, p.pid, p.user], onRow: p => Processes.open(p.pid),
    columns: [
      { key: 'name', label: 'Processo', render: (p, q) => `<strong>${highlight(p.name, q)}</strong><small>${highlight(p.user || '—', q)}</small>` },
      { key: 'pid', label: 'PID', align: 'right', render: (p, q) => `<span class="num">${highlight(p.pid, q)}</span>` },
      { key: 'cpu', label: 'CPU', align: 'right', render: p => `<span class="num">${fmt.pct(p.cpu)}</span>` },
      { key: 'memory', label: 'Memória', align: 'right', render: p => `<span class="num">${fmt.bytes(p.memory)}</span>` },
    ],
    empty: H.empty('A recolher processos', 'A recolha corre em segundo plano a cada 15 segundos.', 'cpu'),
  });
}
function recommendationsMarkup(alerts = []) {
  return alerts.length ? alerts.map(a => `<div class="recommendation ${a.level}"><i>${icon(a.level === 'warning' ? 'warning' : 'info')}</i><div><h3>${esc(a.title)}</h3><p>${esc(a.detail)}</p></div></div>`).join('')
    : `<div class="healthy">${icon('check-circle')}<div><strong>Recursos dentro dos limites</strong><p>Sem pressão elevada de CPU, memória ou armazenamento na amostra atual.</p></div></div>`;
}

/* ---------------- process & job drawers ---------------- */
const Processes = {
  async open(pid) {
    const h = UI.dialog({ drawer: true, title: 'Processo ' + pid, eyebrow: 'Inspeção de processo', icon: 'cpu', body: H.skeleton().replace('metrics-grid', 'grid grid-2') });
    const load = async () => {
      try {
        const p = await api('/processes/' + encodeURIComponent(pid));
        h.setTitle(`${p.name} · ${p.pid}`);
        const mem = p.memory || {}, cpu = p.cpu_times || {};
        h.setBody(`<div class="grid grid-2 mb">
            <div class="panel"><div class="panel-body pad"><small class="muted">Memória residente</small><div class="metric-value">${fmt.bytes(mem.rss)}</div><small class="muted">${fmt.pct(p.memory_percent, 2)} da RAM total</small></div></div>
            <div class="panel"><div class="panel-body pad"><small class="muted">Tempo de CPU</small><div class="metric-value">${fmt.duration((cpu.user || 0) + (cpu.system || 0))}</div><small class="muted">utilizador ${fmt.num(cpu.user, 1)} s · sistema ${fmt.num(cpu.system, 1)} s</small></div></div>
          </div>
          ${H.panel('Identificação', `<div class="panel-body">${H.kv([['Estado', badge(p.status)], ['Utilizador', esc(p.username)], ['Iniciado', `${esc(fmt.date(p.created))} <small class="muted">(${fmt.ago(p.created)})</small>`], ['Threads', fmt.num(p.threads)], ['Prioridade (nice)', esc(p.nice ?? '—')], ['Processo pai', p.parent ? `<button class="file-link" data-action="process" data-pid="${p.parent.pid}">${esc(p.parent.name)} · ${p.parent.pid}</button>` : '—'], ['Ligações de rede', fmt.num(p.connections)], ['Ficheiros abertos', fmt.num(p.open_files)], ['Memória virtual', fmt.bytes(mem.vms)], p.io ? ['I/O lido / escrito', `${fmt.bytes(p.io.read_bytes)} / ${fmt.bytes(p.io.write_bytes)}`] : null])}</div>`)}
          ${p.exe || p.cmdline ? H.panel('Execução', `<div class="panel-body">${H.kv([['Executável', `<code class="break">${esc(p.exe || '—')}</code>`], ['Diretório', `<code class="break">${esc(p.cwd || '—')}</code>`]], 'left')}${p.cmdline ? `<pre class="mt">${esc(p.cmdline)}</pre>` : ''}</div>`) : ''}
          ${p.children?.length ? H.panel(`Processos filho <span class="count">${p.children.length}</span>`, `<div class="panel-body">${p.children.map(c => `<button class="chip" data-action="process" data-pid="${c.pid}">${esc(c.name)} · ${c.pid}</button>`).join(' ')}</div>`) : ''}
          <p class="faint mb"><small>Inspeção apenas de leitura. O painel não envia sinais a processos.</small></p>`);
        h.setFooter(`<span class="left">${icon('clock')} Atualizado ${fmt.time(Date.now() / 1000)}</span><button class="button" data-close>Fechar</button><button class="button" data-refresh>${icon('refresh')}Atualizar</button>`);
        $('[data-refresh]', h.el).onclick = load;
      } catch (e) { h.setBody(H.empty('Processo indisponível', esc(e.message), 'warning')); }
    };
    await load();
  },
};

const Jobs = {
  async open(id) {
    let timer, follow = true, lastLog = null;
    const h = UI.dialog({ drawer: true, size: 'lg', title: 'Operação', eyebrow: 'Detalhes da operação', icon: 'terminal', body: H.skeleton(), onClose: () => clearInterval(timer) });
    const render = async first => {
      const jobs = await api('/jobs'); const j = jobs.find(x => x.id === id);
      if (!j) { h.setBody(H.empty('Operação não encontrada', 'Pode ter sido removida do histórico recente.', 'warning')); clearInterval(timer); return; }
      const [label, ico] = jobKind(j.kind);
      if (first) {
        h.setTitle(label);
        h.setBody(`<div class="job-meta"><div><small>Estado</small><strong data-j="status">${badge(j.status)}</strong></div><div><small>Início</small><strong>${esc(fmt.date(j.created))}</strong></div><div><small>Duração</small><strong class="num" data-j="duration">${jobDuration(j)}</strong></div></div>
          <div class="row mb"><span class="muted"><small>ID <code>${esc(j.id)}</code> · <code>${esc(j.kind)}</code></small></span><span class="spacer"></span><label class="check field" data-j-follow><span class="switch"><input type="checkbox" checked data-follow><span></span></span><small>Seguir log</small></label></div>
          <pre class="log" data-j="log"></pre>`);
        h.setFooter(`<span class="left" data-j="foot"></span><button class="button" data-copy-log>${icon('copy')}Copiar</button><button class="button" data-dl-log>${icon('download')}Descarregar</button><button class="button primary" data-close>Fechar</button>`);
        $('[data-follow]', h.el).onchange = e => follow = e.target.checked;
        $('[data-copy-log]', h.el).onclick = () => copyText(j.log || '');
        $('[data-dl-log]', h.el).onclick = () => downloadFile(lastLog || '', `xdc-${j.kind}-${j.id}.log`);
      }
      $('[data-j="status"]', h.el).innerHTML = badge(j.status);
      setText($('[data-j="duration"]', h.el), jobDuration(j));
      setText($('[data-j="foot"]', h.el), ['running', 'queued'].includes(j.status) ? 'A atualizar automaticamente…' : 'Operação terminada');
      if (j.log !== lastLog) {
        lastLog = j.log; const pre = $('[data-j="log"]', h.el);
        pre.innerHTML = (j.log || 'A aguardar execução…').split('\n').map(l => { const e = esc(l); return /error|erro|failed|falhou|fatal/i.test(l) ? `<span class="l-err">${e}</span>` : /warn|aviso/i.test(l) ? `<span class="l-warn">${e}</span>` : /conclu|success|ok\b|✓/i.test(l) ? `<span class="l-ok">${e}</span>` : e; }).join('\n');
        if (follow) pre.scrollTop = pre.scrollHeight;
      }
      if (!['running', 'queued'].includes(j.status)) clearInterval(timer);
    };
    try { await render(true); timer = setInterval(() => render(false).catch(() => {}), 2000); } catch (e) { h.setBody(H.empty('Não foi possível abrir a operação', esc(e.message), 'warning')); }
  },
};

/** Confirm, run, then follow the queued job. */
async function operation({ title, message, details, danger, confirmLabel = 'Executar', icon: ico, request, typeToConfirm, success = 'Operação concluída.' }) {
  const result = await UI.confirm({ title, message, details, danger, confirmLabel, icon: ico, typeToConfirm, action: request });
  if (!result) return;
  if (result.job_id) { Jobs.track(result.job_id, title); Jobs.open(result.job_id); }
  else UI.toast(success, { type: 'success' });
  App.refreshSoon();
}

/* ---------------- forms ---------------- */
const Forms = {
  async editSite(id) {
    const { site: s } = await api('/sites/' + encodeURIComponent(id), { force: true });
    UI.form({
      title: 'Editar projeto', eyebrow: s.id, icon: 'edit', values: s, submitLabel: 'Guardar alterações', footnote: 'Publica para aplicar as alterações.',
      fields: [
        { name: 'name', label: 'Nome', required: true, maxlength: 80, wide: true },
        { name: 'repository', label: 'Repositório GitHub', type: 'url', required: true, wide: true },
        { name: 'branch', label: 'Branch', required: true },
        { name: 'build', label: 'Build', type: 'select', options: [{ value: 'none', label: 'Sem build' }, { value: 'npm', label: 'npm ci + npm run build' }] },
        { name: 'credential', label: 'Conta GitHub', type: 'select', value: s.credential || '', options: [{ value: '', label: 'Repositório público' }, ...(await GitCheck.load(true)).map(c => ({ value: c.id, label: `${c.label} · @${c.login}` }))] },
        { name: 'auto_deploy', label: 'Publicar automaticamente quando houver commits novos', type: 'switch', value: !!s.auto_deploy, help: 'O painel verifica o GitHub a cada 10 minutos.' },
      ],
      async onSubmit(data) { await patch('/sites/' + id, { ...data, credential: data.credential || null }); UI.toast('Projeto atualizado. Publica para aplicar.', { type: 'success' }); App.rerender(); },
    });
  },
  async environment(id) {
    const data = await api('/sites/' + id + '/environment', { force: true });
    UI.form({
      title: 'Variáveis de ambiente', eyebrow: id, icon: 'key', size: 'lg', submitLabel: 'Substituir variáveis',
      intro: H.notice('Os valores atuais nunca são enviados ao navegador. Ao guardar, o conjunto completo é substituído. Requer um primeiro deploy.', 'warning'),
      fields: [
        { type: 'html', name: 'current', html: `<p class="mb"><small class="muted">Variáveis definidas:</small> ${data.keys.length ? data.keys.map(k => `<code>${esc(k)}</code>`).join(' ') : '<span class="faint">nenhuma</span>'}</p>` },
        { name: 'variables', label: 'Conjunto completo', type: 'textarea', rows: 10, wide: true, trim: false, placeholder: 'DATABASE_URL=postgresql://…\nAPI_KEY=…', help: 'Uma variável por linha, no formato NOME=valor. Linhas iniciadas por # são ignoradas.', validate: v => { for (const line of String(v).split('\n')) { if (!line.trim() || line.trimStart().startsWith('#')) continue; const at = line.indexOf('='); if (at < 1) return 'Usa NOME=valor em cada linha.'; if (!/^[A-Z_][A-Z0-9_]*$/.test(line.slice(0, at).trim())) return `Nome inválido: ${line.slice(0, at).trim()}`; } return null; } },
        { name: 'confirm', label: 'Confirmo que quero substituir todas as variáveis', type: 'checkbox', required: true },
      ],
      async onSubmit(v) {
        const values = {};
        for (const line of v.variables.split('\n')) { if (!line.trim() || line.trimStart().startsWith('#')) continue; const at = line.indexOf('='); values[line.slice(0, at).trim()] = line.slice(at + 1); }
        await post('/sites/' + id + '/environment', { values });
        UI.toast('Reinicia ou publica a aplicação para as carregar.', { type: 'success', title: 'Variáveis guardadas' });
      },
    });
  },
  tls(id, domain) {
    UI.form({
      title: 'Ativar HTTPS', eyebrow: domain, icon: 'lock', tone: 'teal', submitLabel: 'Emitir certificado',
      intro: H.notice(`O domínio <strong>${esc(domain)}</strong> deve apontar para este servidor e as portas 80/443 devem estar acessíveis.`),
      fields: [
        { name: 'email', label: 'Email para avisos do certificado', type: 'email', required: true, placeholder: 'admin@exemplo.pt', wide: true, autocomplete: 'email' },
        { name: 'terms', label: 'Aceito os termos de serviço do Let’s Encrypt', type: 'checkbox', required: true },
      ],
      async onSubmit(data) { const r = await post('/sites/' + id + '/tls', { email: data.email }); Jobs.track(r.job_id, 'Certificado TLS'); Jobs.open(r.job_id); },
    });
  },
  async webhook(id) {
    const ok = await UI.confirm({ title: 'Configurar deploy automático', icon: 'git', message: 'Será gerado um novo segredo para o webhook GitHub.', details: ['Se já existir um webhook, o segredo anterior deixa de funcionar.', 'O segredo é mostrado apenas uma vez.'], confirmLabel: 'Gerar segredo', action: () => post('/sites/' + id + '/webhook') });
    if (!ok) return;
    UI.form({
      title: 'Webhook GitHub', eyebrow: 'Deploy automático', icon: 'git', tone: 'teal', submitLabel: 'Concluído',
      intro: H.notice('No GitHub: <strong>Settings → Webhooks → Add webhook</strong>. Content type <code>application/json</code>, apenas o evento <code>push</code>. Copia o segredo antes de fechar.', 'warning'),
      fields: [{ name: 'url', label: 'Payload URL', type: 'copy', value: location.origin + ok.path, wide: true }, { name: 'secret', label: 'Secret · mostrado apenas agora', type: 'copy', value: ok.secret, wide: true }],
      dismissible: false, onSubmit: () => true,
    });
  },
  cloudflare() {
    UI.form({
      title: 'Ligar Cloudflare', eyebrow: 'Integração DNS', icon: 'cloud', tone: 'orange', submitLabel: 'Validar e ligar',
      intro: H.notice('O token fica guardado apenas no servidor. A integração cria registos sem alterar os existentes.'),
      fields: [
        { name: 'zone_id', label: 'Zone ID', required: true, pattern: '[a-f0-9]{32}', patternMessage: '32 caracteres hexadecimais (painel da zona → API).', mono: true, wide: true },
        { name: 'token', label: 'API Token', type: 'password', required: true, minlength: 20, wide: true, help: 'Permissões <code>Zone:Read</code> e <code>DNS:Edit</code> limitadas à zona pretendida.' },
      ],
      async onSubmit(data) { await post('/cloudflare/config', data); UI.toast('Cloudflare ligada com sucesso.', { type: 'success' }); App.rerender(); },
    });
  },
  dnsRecord() {
    UI.form({
      title: 'Criar registo DNS', eyebrow: 'Cloudflare', icon: 'cloud', tone: 'orange', submitLabel: 'Criar registo',
      fields: [
        { name: 'type', label: 'Tipo', type: 'choice', wide: true, value: 'A', options: [{ value: 'A', label: 'A', description: 'Endereço IPv4' }, { value: 'AAAA', label: 'AAAA', description: 'Endereço IPv6' }, { value: 'CNAME', label: 'CNAME', description: 'Alias para outro domínio' }] },
        { name: 'name', label: 'Nome completo', required: true, placeholder: 'app.exemplo.pt', validate: v => DOMAIN_RE.test(v.toLowerCase()) ? null : 'Domínio inválido.' },
        { name: 'content', label: 'Destino', required: true, placeholder: 'IP do servidor ou domínio', validate: (v, d) => d.type === 'A' ? (/^(\d{1,3}\.){3}\d{1,3}$/.test(v) ? null : 'IPv4 inválido.') : d.type === 'AAAA' ? (v.includes(':') ? null : 'IPv6 inválido.') : (DOMAIN_RE.test(v.toLowerCase()) ? null : 'Domínio inválido.') },
        { name: 'proxied', label: 'Ativar proxy Cloudflare', type: 'switch', help: 'Oculta o IP de origem e ativa a CDN.' },
      ],
      async onSubmit(data) { await post('/cloudflare/records', data); UI.toast('Registo DNS criado.', { type: 'success' }); App.rerender(); },
    });
  },
  async browseFiles(id, path = '') {
    const data = await api('/sites/' + encodeURIComponent(id) + '/files?path=' + encodeURIComponent(path), { force: true });
    const parts = path ? path.split('/') : [];
    const crumbs = `<div class="file-breadcrumb">${icon('folder')}<button data-action="browse-files" data-id="${esc(id)}" data-path="">${esc(id)}</button>${parts.map((p, i) => `<span class="faint">/</span><button data-action="browse-files" data-id="${esc(id)}" data-path="${esc(parts.slice(0, i + 1).join('/'))}">${esc(p)}</button>`).join('')}</div>`;
    const body = crumbs + (data.entries.length ? `<div class="panel">${UI.table({
      id: 'files', rows: data.entries, pageSize: 50, searchPlaceholder: 'Filtrar ficheiros…', footer: false,
      columns: [
        { key: 'name', label: 'Nome', render: (e, q) => e.directory ? `<button class="file-link" data-action="browse-files" data-id="${esc(id)}" data-path="${esc([path, e.name].filter(Boolean).join('/'))}">${icon('folder')}${highlight(e.name, q)}</button>` : `<span class="table-name">${icon('file')}<span>${highlight(e.name, q)}${e.symlink ? '<small>Ligação simbólica</small>' : ''}</span></span>` },
        { key: 'size', label: 'Tamanho', align: 'right', render: e => e.directory ? '<span class="faint">—</span>' : fmt.bytes(e.size) },
        { key: 'modified', label: 'Modificado', render: e => `<span title="${esc(fmt.date(e.modified))}">${fmt.ago(e.modified)}</span>` },
      ] })}</div>` : H.empty('Pasta vazia', 'Os ficheiros aparecem após o primeiro deploy.', 'folder'));
    const existing = UI.top();
    if (existing?.el.dataset.files === id) { existing.setBody(body); UI.mountTables(existing.el); return; }
    const h = UI.dialog({ title: 'Ficheiros do projeto', eyebrow: id, icon: 'folder', size: 'lg', drawer: true, body });
    h.el.dataset.files = id; UI.mountTables(h.el);
  },
};

/* ---------------- pages ---------------- */
const Pages = {};
const ACTIONS = {};
const PERIODS = [[1, '1 h'], [6, '6 h'], [24, '24 h'], [168, '7 d']];
const xlabels = hours => { const now = Date.now() / 1000; return Array.from({ length: 6 }, (_, i) => { const t = now - hours * 3600 * (1 - i / 5); return i === 5 ? 'agora' : new Date(t * 1000).toLocaleString(LOCALE, hours > 24 ? { day: '2-digit', month: 'short' } : { hour: '2-digit', minute: '2-digit' }); }); };
const avg = a => a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0;
const seg = (items, active, action, attr = 'value') => `<div class="button-group" role="group">${items.map(([v, l]) => `<button type="button" data-action="${action}" data-${attr}="${esc(v)}" aria-pressed="${String(v) === String(active)}" class="${String(v) === String(active) ? 'active' : ''}">${esc(l)}</button>`).join('')}</div>`;
const vtabs = (items, active, action) => `<div class="tabs" role="tablist">${items.map(([id, label, n]) => `<button type="button" role="tab" data-action="${action}" data-tab="${id}" class="${id === active ? 'active' : ''}" aria-selected="${id === active}">${esc(label)}${n != null ? `<span class="count">${n}</span>` : ''}</button>`).join('')}</div>`;
const switchBtn = (on, action, extra = '') => `<button type="button" class="switch-btn ${on ? 'on' : ''}" role="switch" aria-checked="${!!on}" data-action="${action}" ${extra}><span></span></button>`;

Pages.overview = {
  title: 'Visão geral',
  async render(ctx) {
    const st = ctx.state;
    if (!st.data || ctx.forced || st.hours !== App.hours) {
      const [data, hist, notes, svc] = await Promise.all([App.live ? Promise.resolve(App.live) : api('/live'), api('/metrics?hours=' + App.hours).catch(() => []), api('/notifications').catch(() => []), api('/services/detail').catch(() => ({ services: [] }))]);
      Object.assign(st, { data, hist: hist.length ? hist : [data.metrics], notes, svc, hours: App.hours });
      App.live = data;
    }
    return Overview.html(ctx);
  },
  mount(ctx) {
    ctx.onLive(data => {
      const st = ctx.state; if (!st.data || App.paused) return;
      st.data = data; const m = data.metrics;
      if (App.hours <= 24 && (!st.hist.length || m.time > st.hist.at(-1).time)) { st.hist.push(m); const from = m.time - App.hours * 3600; while (st.hist.length > 2 && st.hist[0].time < from) st.hist.shift(); }
      if (UI.stack.length) return;
      patchInto($('#content'), Overview.html(ctx)); UI.mountTables($('#content'));
    });
    ctx.every(60000, async () => { if (App.paused || UI.stack.length) return; try { [ctx.state.notes, ctx.state.svc] = await Promise.all([api('/notifications', { force: true }), api('/services/detail', { force: true })]); } catch { } });
  },
};
const Overview = {
  html(ctx) {
    const { data, hist, notes, svc } = ctx.state, hours = App.hours, m = data.metrics, h = data.host;
    const times = hist.map(x => x.time);
    const cpu = hist.map(x => x.cpu), mem = hist.map(x => x.memory.percent), rx = hist.map(x => x.network.rx / 1048576), tx = hist.map(x => x.network.tx / 1048576);
    const rd = hist.map(x => (x.io?.read || 0) / 1048576), wr = hist.map(x => (x.io?.write || 0) / 1048576);
    const step = Math.max(1, Math.floor(rd.length / 28)), pairs = [];
    for (let i = 0; i < rd.length; i += step) pairs.push([avg(rd.slice(i, i + step)), avg(wr.slice(i, i + step))]);
    const loads = (App.history || []).filter(x => x.load).map(x => x.load);
    const alerts = notes.filter(n => ['warning', 'danger'].includes(n.level)), updates = notes.filter(n => n.level === 'update');
    const traffic = fmt.bytes((m.network.rx || 0) + (m.network.tx || 0)).split(' ');
    const kpi = (label, value, unit, sub, vals, cls, href, max) => `<a class="panel kpi" href="${href}"><div class="k-top"><span>${label}</span><span class="k-dot ${cls}"></span></div><div class="k-val"><span data-tween>${value}</span><small>${unit}</small></div><div class="k-sub">${sub}</div>${Chart.spark(vals.slice(-60), cls, max)}</a>`;
    const essentials = svc.services.filter(s => s.manageable || s.active === 'failed').slice(0, 8);
    const big = (title, sub, series, limit, stats, legend) => `<section class="panel grow"><div class="panel-head"><div><h2>${title}</h2><p>${sub}</p></div><div class="legend">${legend}</div></div><div class="chart-box">${Chart.lines(series, { max: 100, limit, label: title, times, format: 'pct' })}<div class="axis">${xlabels(hours).map(x => `<span>${x}</span>`).join('')}</div></div><div class="stat-strip">${stats.map(([k, v]) => `<div><small>${k}</small><strong data-tween>${v}</strong></div>`).join('')}</div></section>`;
    return `<div class="page-head"><div><span class="eyebrow">Monitorização em tempo real</span><h1>${greeting()}, administrador</h1><p>${esc(h.hostname)} ${alerts.length ? `tem ${alerts.length} ${alerts.length === 1 ? 'alerta que precisa' : 'alertas que precisam'} da tua atenção.` : 'está saudável.'}${updates.length ? ` ${updates.length} ${updates.length === 1 ? 'atualização disponível' : 'atualizações disponíveis'}.` : ''}</p></div><div class="head-actions">${seg(PERIODS, hours, 'period', 'hours')}<button class="button" data-action="pause-live" aria-pressed="${App.paused}">${icon(App.paused ? 'play' : 'pause')}<span>${App.paused ? 'Retomar' : 'Pausar'}</span></button>${H.btn('Novo projeto', 'new-site', 'plus', 'primary')}</div></div>`
      + `<div class="kpi6">${kpi('CPU', fmt.num(m.cpu, 1), '%', `${h.cores} núcleos · ${fmt.num(m.process_count)} proc.`, cpu, 'k1', '#server/cpu', 100)}${kpi('Memória', fmt.num(m.memory.percent, 1), '%', `${fmt.bytes(m.memory.used)} de ${fmt.bytes(m.memory.total)}`, mem, 'k2', '#server/memoria', 100)}${kpi('Disco', fmt.num(m.disk.percent, 1), '%', `${fmt.bytes(m.disk.free)} livres`, hist.map(x => x.disk.percent), 'k3', '#server/armazenamento', 100)}${kpi('Rede', traffic[0], (traffic[1] || 'B') + '/s', `↓ ${fmt.rate(m.network.rx)} · ↑ ${fmt.rate(m.network.tx)}`, rx.map((v, i) => v + tx[i]), 'k4', '#server/rede')}${kpi('Swap', fmt.num(m.swap.percent, 1), '%', m.swap.total ? `${fmt.bytes(m.swap.used)} de ${fmt.bytes(m.swap.total)}` : 'sem swap', hist.map(() => m.swap.percent), 'k1', '#server/memoria', 100)}${kpi('Sites', (data.sites || []).length, '', `${(data.sites || []).filter(s => s.status === 'deployed').length} publicados`, [], 'k2', '#sites')}</div>`
      + `<div class="row-wrap">${big('Processador', 'Utilização total do CPU', [{ vals: cpu, cls: 'k1', area: true, name: 'CPU' }], 85, [['Média', fmt.pct(avg(cpu))], ['Pico', fmt.pct(Math.max(0, ...cpu))], ['Agora', fmt.pct(m.cpu)]], `<span><i></i>CPU&nbsp;<strong class="num" data-tween>${fmt.num(m.cpu, 1)}</strong>%</span>`)}${big('Memória', 'Memória em uso pelas aplicações', [{ vals: mem, cls: 'k2', area: true, name: 'Memória' }], 90, [['Em uso', fmt.bytes(m.memory.used)], ['Disponível', fmt.bytes(m.memory.available)], ['Swap', m.swap.total ? fmt.bytes(m.swap.used) : '—']], `<span><i class="k2"></i>Memória&nbsp;<strong class="num" data-tween>${fmt.num(m.memory.percent, 1)}</strong>%</span>`)}</div>`
      + `<div class="g-auto-l"><section class="panel"><div class="panel-head"><div><h2>Tráfego de rede</h2><p>Entrada e saída · MB/s</p></div><span class="badge info">${fmt.rate((m.network.rx || 0) + (m.network.tx || 0))}</span></div><div class="chart-box">${Chart.lines([{ vals: rx, cls: 'k1', area: true, name: 'Entrada' }, { vals: tx, cls: 'k2', dash: true, name: 'Saída' }], { w: 400, h: 140, cls: 'h-140', label: 'Tráfego de rede', times, format: 'rate' })}<div class="legend"><span><i></i>Entrada ${fmt.rate(m.network.rx)}</span><span><i class="k2"></i>Saída ${fmt.rate(m.network.tx)}</span></div></div></section>`
      + `<section class="panel"><div class="panel-head"><div><h2>Disco · leitura e escrita</h2><p>MB/s no intervalo</p></div></div><div class="chart-box">${Chart.bars(pairs.length ? pairs : [[0, 0]])}<div class="legend"><span><i></i>Leitura ${fmt.rate(m.io?.read)}</span><span><i class="k3"></i>Escrita ${fmt.rate(m.io?.write)}</span></div></div></section>`
      + `<section class="panel"><div class="panel-head"><div><h2>Carga média</h2><p>1 · 5 · 15 min, para ${h.cores} núcleos</p></div>${m.load ? `<span class="badge ${m.load[0] > h.cores ? 'warn' : 'ok'}">${m.load[0] > h.cores ? 'Elevada' : 'Normal'}</span>` : ''}</div><div class="chart-box">${m.load ? Chart.lines([{ vals: loads.map(l => l[0]), cls: 'k1', name: '1 min' }, { vals: loads.map(l => l[1]), cls: 'k4', name: '5 min' }, { vals: loads.map(l => l[2]), cls: 'k2', name: '15 min' }], { w: 400, h: 140, cls: 'h-140', max: Math.max(1, h.cores), label: 'Carga média', times: (App.history || []).filter(x => x.load).map(x => x.time) }) + `<div class="legend"><span><i></i>1 min ${m.load[0].toFixed(2)}</span><span><i class="k4"></i>5 min ${m.load[1].toFixed(2)}</span><span><i class="k2"></i>15 min ${m.load[2].toFixed(2)}</span></div>` : H.empty('Indisponível', 'A carga média só existe em Linux.', 'gauge')}</div></section></div>`
      + `<div class="row-wrap"><section class="panel half"><div class="panel-head"><div><span class="eyebrow">Análise contínua</span><h2>${notes.length ? `${notes.length} ${notes.length === 1 ? 'ponto de atenção' : 'pontos de atenção'}` : 'Tudo dentro dos limites'}</h2></div><button class="section-link" data-action="open-notify">Ver todos ${icon('chevron')}</button></div><div class="panel-body stack">${notes.length ? notes.slice(0, 5).map(i => `<div class="insight"><span class="tile sm ${i.level === 'update' ? 'info' : i.level === 'danger' ? 'bad' : 'warn'}">${icon(i.level === 'update' ? 'download' : i.level === 'danger' ? 'x-circle' : 'warning')}</span><div><h3>${esc(i.title)}</h3><p>${esc(i.detail)}</p></div>${i.kind === 'panel-update' ? `<button class="button sm primary" data-action="panel-update" data-sha="${esc(i.sha)}">Atualizar</button>` : i.href ? `<a class="button sm" href="${esc(i.href)}">Abrir</a>` : ''}</div>`).join('') : H.empty('Sem alertas', 'Métricas, serviços, certificados, atualizações e tarefas estão em ordem.', 'check-circle')}</div></section>`
      + `<section class="panel half"><div class="panel-head"><div><h2>Serviços essenciais</h2><p>systemd</p></div><a class="section-link" href="#services">Gerir ${icon('chevron')}</a></div><div class="panel-body">${essentials.length ? `<div class="g-2">${essentials.map(s => `<a class="svc-tile" href="#services"><span class="sdot ${s.active === 'active' ? '' : s.active === 'failed' ? 'bad' : 'mute'}"></span><span><strong>${esc(s.name)}</strong><small>${s.active === 'active' ? (s.memory ? fmt.bytes(s.memory) : 'ativo') : esc(STATUS[s.active] || s.active)}</small></span></a>`).join('')}</div>` : H.empty('Sem systemd', 'A gestão de serviços fica disponível num servidor Linux.', 'layers')}</div></section>`
      + `<section class="panel side-col"><div class="panel-head"><div><h2>Capacidade</h2><p>Recursos do host</p></div></div><div class="panel-body stack">${[['Disco /', m.disk.percent, `${fmt.bytes(m.disk.used)} / ${fmt.bytes(m.disk.total)}`, 'orange'], ['Memória', m.memory.percent, `${fmt.bytes(m.memory.available)} disponíveis`, 'teal'], ['Swap', m.swap.percent, m.swap.total ? fmt.bytes(m.swap.total) : 'sem swap', 'violet'], ['CPU', m.cpu, `${fmt.num(m.process_count)} processos`, '']].map(([k, v, d, c]) => `<div><div class="resource-top"><strong>${k}</strong><span data-tween>${fmt.pct(v)}</span></div>${H.bar(v, c)}<div class="resource-foot">${d}</div></div>`).join('')}</div></section></div>`
      + `<div class="row-wrap"><section class="panel grow">${sitesTable('ov-sites', data.sites || [], true)}</section><section class="panel side-col"><div class="panel-head"><div><h2>Atividade</h2><p>Operações recentes</p></div><a class="section-link" href="#settings/tarefas">Histórico ${icon('chevron')}</a></div>${jobsTable('ov-jobs', data.jobs || [], true)}</section></div>`
      + `<section class="panel"><div class="panel-head"><div><h2>Processos com mais memória</h2><p>Atualizado a cada 15 s</p></div><a class="section-link" href="#server/processos">Todos ${icon('chevron')}</a></div>${processTable('ov-proc', (data.processes || []).slice(0, 6), true)}</section>`;
  },
};
const greeting = () => { const hr = new Date().getHours(); return hr < 12 ? 'Bom dia' : hr < 20 ? 'Boa tarde' : 'Boa noite'; };
ACTIONS['open-notify'] = () => Notify.center('alertas');

/* ---------------- server ---------------- */
const SERVER_TABS = [['resumo', 'Resumo'], ['cpu', 'CPU'], ['memoria', 'Memória'], ['armazenamento', 'Armazenamento'], ['rede', 'Rede'], ['processos', 'Processos'], ['sistema', 'Sistema']];
Pages.server = {
  title: 'Servidor',
  async render(ctx) {
    const tab = SERVER_TABS.some(t => t[0] === ctx.id) ? ctx.id : 'resumo';
    const [sys, procs] = await Promise.all([api('/system'), tab === 'processos' ? api('/processes', { force: true }) : Promise.resolve(ctx.state.procs || [])]);
    ctx.state = { ...ctx.state, tab, sys, procs };
    return Pages.server.html(ctx);
  },
  html(ctx) {
    const { tab, sys, procs } = ctx.state, h = sys.host, x = sys.extra || {};
    const ips = h.addresses.filter(a => !a.address.startsWith('127.') && a.address !== '::1' && !a.address.startsWith('fe80')).slice(0, 2).map(a => a.address).join(' · ');
    return `<div class="page-head"><div class="row">${H.tile('server', 'info', 'lg')}<div><h1>${esc(h.hostname)}</h1><p>${esc(h.os)} · kernel ${esc(h.kernel)} · ${esc(h.arch)}${ips ? ' · ' + esc(ips) : ''}</p></div></div><div class="head-actions">${x.reboot_required ? badge('warn', 'Reinício pendente') : ''}<span class="badge ok">Ligado há ${fmt.duration(Date.now() / 1000 - sys.boot_time)}</span>${H.btn('Exportar inventário', 'export-system', 'download')}</div></div>`
      + `<div class="tabs" role="tablist">${SERVER_TABS.map(([id, l]) => `<a href="#server/${id}" role="tab" class="${id === tab ? 'active' : ''}" aria-selected="${id === tab}">${l}</a>`).join('')}</div>`
      + `<div id="server-tab">${ServerTabs[tab](sys, procs)}</div>`;
  },
  mount(ctx) {
    ctx.every(5000, async () => {
      if (UI.stack.length || App.paused) return;
      try {
        if (ctx.state.tab === 'processos') UI.updateTable('procs', await api('/processes', { force: true }));
        else { ctx.state.sys = await api('/system'); patchInto($('#content'), Pages.server.html(ctx)); UI.mountTables($('#content')); }
      } catch { }
    });
  },
};
const ring = (p, label, detail, k) => `<div class="panel pad row ring-card"><div class="ring ${k}" data-p="${p}"><strong data-tween>${fmt.num(p, 0)}</strong><small>%</small></div><div><small class="muted">${label}</small><div class="stat-big">${detail}</div></div></div>`;
const ServerTabs = {
  resumo(sys) {
    const h = sys.host, c = h.capabilities, root = h.disks.find(d => d.mount === '/') || h.disks[0], x = sys.extra || {};
    const hist = App.history.slice(-120), times = hist.map(p => p.time);
    return `<div class="g-auto">${ring(avg(sys.cpu.per_cpu), 'CPU', `${sys.cpu.logical} núcleos`, '')}${ring(sys.memory.percent, 'Memória', `${fmt.bytes(sys.memory.used)} / ${fmt.bytes(sys.memory.total)}`, 'k2')}${ring(root?.percent || 0, 'Disco ' + (root?.mount || ''), root ? fmt.bytes(root.free) + ' livres' : '—', 'k3')}${ring(sys.swap.percent, 'Swap', sys.swap.total ? fmt.bytes(sys.swap.total) : 'sem swap', 'k4')}</div>`
      + `<section class="panel"><div class="panel-head"><div><h2>Tempo real</h2><p>CPU e memória nos últimos minutos</p></div><div class="legend"><span><i></i>CPU</span><span><i class="k2"></i>Memória</span></div></div><div class="chart-box">${Chart.lines([{ vals: hist.map(p => p.cpu), cls: 'k1', area: true, name: 'CPU' }, { vals: hist.map(p => p.memory.percent), cls: 'k2', name: 'Memória' }], { max: 100, h: 160, cls: 'h-160', label: 'CPU e memória', times, format: 'pct' })}</div></section>`
      + `<div class="row-wrap"><section class="panel half pad"><h2>Informação do sistema</h2><div class="kv-list mt">${[['Hostname', h.hostname], ['Sistema operativo', h.os], ['Kernel', h.kernel], ['Arquitetura', h.arch], ['Virtualização', x.virtualization || '—'], ['Hardware', [x.vendor, x.product].filter(Boolean).join(' ') || '—'], ['Processador', sys.cpu.model], ['Núcleos', `${sys.cpu.physical || '—'} físicos · ${sys.cpu.logical} lógicos`], ['Memória', fmt.bytes(sys.memory.total)], ['Fuso horário', `${x.timezone || sys.timezone}${x.ntp_synced === true ? ' · NTP sincronizado' : x.ntp_synced === false ? ' · NTP NÃO sincronizado' : ''}`], ['Arranque', fmt.date(sys.boot_time)], ['Painel', 'v' + sys.version + ' · Python ' + sys.python]].map(([k, v]) => `<div><span>${k}</span><strong>${esc(v)}</strong></div>`).join('')}</div></section>`
      + `<section class="panel half pad"><h2>Estado e capacidades</h2><div class="kv-list mt">${[['Linux', c.linux], ['Privilégios administrativos', c.privileged], ['systemd', c.systemd], ['Gestor de pacotes', c.package_manager], ['Nginx', c.nginx], ['Git', c.git], ['Certbot', c.certbot], ['Docker', c.docker]].map(([k, v]) => `<div><span>${k}</span>${badge(v ? 'active' : 'inactive', typeof v === 'string' ? v : v ? 'Disponível' : 'Indisponível')}</div>`).join('')}<div><span>Unidades systemd falhadas</span>${x.failed_units == null ? '<strong>—</strong>' : badge(x.failed_units ? 'bad' : 'ok', String(x.failed_units))}</div><div><span>Reinício pendente</span>${badge(x.reboot_required ? 'warn' : 'ok', x.reboot_required ? 'Sim' : 'Não')}</div><div><span>Ligações TCP</span><strong>${fmt.num(sys.connections.ESTABLISHED || 0)} estabelecidas · ${fmt.num(sys.connections.LISTEN || 0)} à escuta</strong></div><div><span>Sessões no sistema</span><strong>${esc(sys.users.map(u => u.name + (u.host ? ' @ ' + u.host : '')).join(', ') || '—')}</strong></div></div></section></div>`;
  },
  cpu(sys) {
    const c = sys.cpu, t = c.times || {};
    const parts = [['user', 'Utilizador', ''], ['system', 'Sistema', 'k3'], ['iowait', 'Espera I/O', 'k4'], ['steal', 'Steal (VM)', 'k2'], ['idle', 'Inativo', 'mute']].filter(([k]) => t[k] != null);
    const hist = App.history.slice(-120), temps = sys.temperatures.map(x => x.current);
    return `<section class="panel"><div class="panel-head"><div><h2>${esc(c.model)}</h2><p>${c.physical || '—'} físicos · ${c.logical} lógicos${c.frequency ? ` · ${fmt.num(c.frequency.current)} MHz${c.frequency.max ? ' (máx. ' + fmt.num(c.frequency.max) + ')' : ''}` : ''}</p></div>${temps.length ? `<span class="badge ${Math.max(...temps) > 80 ? 'warn' : 'ok'}">${fmt.num(Math.max(...temps), 0)} °C</span>` : ''}</div><div class="chart-box">${Chart.lines([{ vals: hist.map(p => p.cpu), cls: 'k1', area: true, name: 'CPU' }], { max: 100, h: 150, cls: 'h-150', label: 'CPU', times: hist.map(p => p.time), format: 'pct' })}</div><div class="stat-strip">${[['Utilização média', fmt.pct(avg(c.per_cpu))], ['Carga 1 · 5 · 15', c.load ? c.load.map(v => v.toFixed(2)).join(' · ') : 'indisponível'], ['Trocas de contexto', fmt.num(c.stats?.ctx_switches)]].map(([k, v]) => `<div><small>${k}</small><strong>${v}</strong></div>`).join('')}</div></section>`
      + `<div class="row-wrap"><section class="panel grow pad"><h2>Utilização por núcleo</h2><div class="core-grid mt">${c.per_cpu.map((v, i) => `<div class="core ${level(v)}" data-w="${v}"><small>CPU ${i}</small><strong data-tween>${fmt.pct(v, 0)}</strong></div>`).join('')}</div></section>`
      + `<section class="panel side-col pad"><h2>Distribuição do tempo</h2><div class="stacked mt">${parts.map(([k, , cls]) => `<span class="${cls}" data-w="${t[k]}"></span>`).join('')}</div><div class="kv-list mt">${parts.map(([k, l]) => `<div><span>${l}</span><strong data-tween>${fmt.pct(t[k])}</strong></div>`).join('')}</div>${sys.temperatures.length ? `<h2 class="mt">Temperaturas</h2><div class="kv-list">${sys.temperatures.slice(0, 8).map(x => `<div><span>${esc(x.label)}</span><strong>${fmt.num(x.current, 0)} °C${x.high ? ` <small class="muted">/ ${fmt.num(x.high, 0)}</small>` : ''}</strong></div>`).join('')}</div>` : ''}</section></div>`;
  },
  memoria(sys) {
    const m = sys.memory, s = sys.swap;
    const segs = [['used', 'Em uso', 'k2'], ['buffers', 'Buffers', 'k4'], ['cached', 'Cache', 'k1'], ['free', 'Livre', 'mute']].filter(([k]) => m[k] != null);
    const hist = App.history.slice(-120);
    return `<div class="row-wrap"><section class="panel half pad"><div class="row"><h2 class="grow2">Memória RAM · ${fmt.bytes(m.total)}</h2>${Chart.donut(segs.map(([k, , cls]) => ({ v: m[k], cls })), 96, 12)}</div><div class="stacked mt">${segs.map(([k, , cls]) => `<span class="${cls}" data-w="${m[k] / m.total * 100}"></span>`).join('')}</div><div class="legend mt">${segs.map(([k, l, cls]) => `<span><i class="${cls}"></i>${l} ${fmt.bytes(m[k])}</span>`).join('')}</div><div class="kv-list mt"><div><span>Disponível</span><strong>${fmt.bytes(m.available)}</strong></div><div><span>Em uso</span><strong data-tween>${fmt.pct(m.percent)}</strong></div>${m.shared != null ? `<div><span>Partilhada</span><strong>${fmt.bytes(m.shared)}</strong></div>` : ''}</div></section>`
      + `<section class="panel half pad"><h2>Swap · ${s.total ? fmt.bytes(s.total) : 'não configurada'}</h2>${s.total ? `${H.bar(s.percent, 'violet thick')}<div class="kv-list mt"><div><span>Em uso</span><strong>${fmt.bytes(s.used)}</strong></div><div><span>Entradas / saídas</span><strong>${fmt.bytes(s.sin)} / ${fmt.bytes(s.sout)}</strong></div></div>` : H.empty('Sem swap', 'Uma pequena área de swap evita terminações por falta de memória em picos.', 'memory')}</section></div>`
      + `<section class="panel"><div class="panel-head"><div><h2>Memória em tempo real</h2></div></div><div class="chart-box">${Chart.lines([{ vals: hist.map(p => p.memory.percent), cls: 'k2', area: true, name: 'Memória' }, { vals: hist.map(p => p.swap?.percent ?? 0), cls: 'k4', dash: true, name: 'Swap' }], { max: 100, h: 150, cls: 'h-150', times: hist.map(p => p.time), format: 'pct', label: 'Memória' })}</div></section>`;
  },
  armazenamento(sys) {
    const ino = Object.fromEntries((sys.extra?.inodes || []).map(i => [i.mount, i]));
    return `<div class="g-auto-l">${sys.host.disks.map(d => `<div class="panel pad stack"><div class="row"><div class="grow2"><strong class="mono">${esc(d.mount)}</strong><small class="muted"> ${esc(d.device)}</small></div><span class="badge plain">${esc(d.filesystem)}</span></div>${H.bar(d.percent, 'orange thick')}<div class="row"><strong class="num" data-tween>${fmt.pct(d.percent)}</strong><span class="spacer"></span><small class="muted">${fmt.bytes(d.used)} de ${fmt.bytes(d.total)} · ${fmt.bytes(d.free)} livres</small></div>${ino[d.mount] ? `<small class="muted">Inodes: ${fmt.pct(ino[d.mount].percent)} usados (${fmt.num(ino[d.mount].free)} livres)</small>` : ''}</div>`).join('') || H.empty('Sem volumes', 'Não foram detetados volumes montados.', 'disk')}</div>`
      + `<section class="panel"><div class="panel-head"><div><h2>I/O por dispositivo</h2><p>Leitura e escrita agora</p></div></div>${UI.table({ id: 'disk-io', rows: sys.disk_io || [], search: false, footer: false, columns: [{ key: 'name', label: 'Dispositivo', render: d => `<strong class="mono">${esc(d.name)}</strong>` }, { key: 'read', label: 'Leitura', align: 'right', render: d => fmt.rate(d.read) }, { key: 'write', label: 'Escrita', align: 'right', render: d => fmt.rate(d.write) }, { key: 'read_total', label: 'Total lido', align: 'right', render: d => fmt.bytes(d.read_total) }, { key: 'write_total', label: 'Total escrito', align: 'right', render: d => fmt.bytes(d.write_total) }], empty: H.empty('Sem dados', 'Os contadores de I/O aparecem após a segunda leitura.', 'disk') })}</section>`;
  },
  rede(sys) {
    const x = sys.extra || {};
    return `<div class="g-auto-l">${sys.interfaces.map(n => `<section class="panel"><div class="panel-head"><div class="row">${H.tile('network', n.up ? 'info' : 'mute', 'sm')}<div><h2 class="mono">${esc(n.name)}</h2><p class="mono">${esc(sys.host.addresses.filter(a => a.interface === n.name).map(a => a.address).slice(0, 3).join(' · ') || '—')}</p></div></div>${badge(n.up ? 'active' : 'inactive', n.up ? (n.speed ? n.speed + ' Mb/s' : 'Ligada') : 'Desligada')}</div><div class="stat-strip">${[['↓ agora', fmt.rate(n.rx)], ['↑ agora', fmt.rate(n.tx)], ['Total', fmt.bytes(n.received + n.sent)]].map(([k, v]) => `<div><small>${k}</small><strong>${v}</strong></div>`).join('')}</div>${n.errors || n.drops ? `<div class="panel-body">${H.notice(`${n.errors} erros · ${n.drops} pacotes descartados`, 'warning')}</div>` : ''}</section>`).join('')}</div>`
      + `<section class="panel pad"><h2>Resolução de nomes e ligações</h2><div class="kv-list mt"><div><span>Servidores DNS</span><strong class="mono">${esc((x.dns || []).join(', ') || '—')}</strong></div><div><span>Ligações por estado</span><strong>${Object.entries(sys.connections).slice(0, 6).map(([k, v]) => `${esc(k)} ${v}`).join(' · ') || '—'}</strong></div></div><a class="section-link mt" href="#network">Firewall e portas ${icon('chevron')}</a></section>`;
  },
  processos(sys, procs) {
    return H.notice('Os 60 processos com mais memória, recolhidos a cada 15 segundos. Clica num processo para o inspecionar (só leitura).') + `<section class="panel">${processTable('procs', procs)}</section>`;
  },
  sistema(sys) {
    const h = sys.host, x = sys.extra || {};
    return `<div class="row-wrap"><section class="panel half pad"><h2>Sistema operativo</h2><div class="kv-list mt">${[['Distribuição', h.os], ['Kernel', h.kernel], ['Build do kernel', x.kernel_full || '—'], ['Gestor de pacotes', x.package_manager || '—'], ['Fuso horário', x.timezone || sys.timezone], ['Sincronização NTP', x.ntp_synced == null ? '—' : x.ntp_synced ? 'Sim' : 'Não'], ['Reinício pendente', x.reboot_required ? 'Sim' : 'Não']].map(([k, v]) => `<div><span>${k}</span><strong>${esc(v)}</strong></div>`).join('')}</div></section>`
      + `<section class="panel half pad"><h2>Hardware</h2><div class="kv-list mt">${[['Fabricante', x.vendor || '—'], ['Modelo', x.product || '—'], ['Virtualização', x.virtualization || '—'], ['Processador', sys.cpu.model], ['Memória', fmt.bytes(sys.memory.total)], ['Bateria', sys.battery ? `${fmt.pct(sys.battery.percent, 0)}${sys.battery.plugged ? ' · ligada à corrente' : ''}` : '—']].map(([k, v]) => `<div><span>${k}</span><strong>${esc(v)}</strong></div>`).join('')}</div></section></div>`;
  },
};

/* ---------------- network & firewall ---------------- */
Pages.network = {
  title: 'Rede e firewall',
  async render(ctx) {
    const tab = ['fw', 'recomendado', 'ports', 'if'].includes(ctx.id) ? ctx.id : 'fw';
    const [sys, fw, ports, recs] = await Promise.all([api('/system'), api('/firewall', { force: true }), api('/ports'), api('/firewall/recommendations', { force: true }).catch(() => ({ recommendations: [], score: null }))]);
    ctx.state = { tab, recs };
    const publicPorts = ports.filter(p => p.exposure !== 'local').length, pending = recs.recommendations.filter(r => !r.applied && r.op !== 'info' && !r.optional);
    const head = `<div class="page-head"><div><span class="eyebrow">Rede</span><h1>Rede e firewall</h1><p>Regras UFW, política padrão, recomendações automáticas para este servidor, fail2ban e portas expostas.</p></div><div class="head-actions">${fw.engine === 'ufw' ? `${H.btn(fw.active ? 'Desativar firewall' : 'Ativar firewall', 'fw-state', 'power', fw.active ? 'danger' : '', `data-on="${fw.active ? 0 : 1}"`)}${H.btn('Nova regra', 'fw-add', 'plus', 'primary')}` : fw.installable ? H.btn('Instalar UFW', 'install', 'download', 'primary', 'data-name="ufw"') : ''}</div></div>`
      + `<div class="g-auto-s">${[['Proteção', recs.score == null ? '—' : recs.score + '/100', 'shield-check', recs.score >= 80 ? 'ok' : recs.score >= 50 ? 'warn' : 'bad'], ['Firewall', fw.engine ? (fw.active ? 'Ativa' : 'Inativa') : 'Ausente', 'shield', fw.active ? 'ok' : 'bad'], ['Portas públicas', publicPorts, 'globe', publicPorts > 6 ? 'warn' : 'ok'], ['IPs bloqueados', fw.jails.reduce((a, j) => a + j.banned, 0), 'lock', 'warn']].map(([k, v, i, t]) => `<div class="panel pad row stat-card">${H.tile(i, t)}<div><div class="stat-big">${v}</div><small class="muted">${k}</small></div></div>`).join('')}</div>`
      + `<div class="tabs" role="tablist">${[['fw', 'Firewall', fw.rules.length], ['recomendado', 'Recomendado', pending.length || null], ['ports', 'Portas', ports.length], ['if', 'Interfaces']].map(([id, l, n]) => `<a href="#network/${id}" class="${id === tab ? 'active' : ''}" role="tab">${l}${n != null ? `<span class="count">${n}</span>` : ''}</a>`).join('')}</div>`;
    if (tab === 'if') return head + ServerTabs.rede(sys);
    if (tab === 'recomendado') return head + FwRec.recommended(recs);
    if (tab === 'fw') return head + (pending.length ? H.notice(`<strong>${pending.length} ${pending.length === 1 ? 'recomendação pendente' : 'recomendações pendentes'}</strong> para este servidor. <a class="section-link" href="#network/recomendado">Rever e aplicar</a>`, pending.some(r => r.level === 'critical') ? 'danger' : 'warning', 'shield-check') : '')
      + `<div class="row-wrap"><section class="panel grow"><div class="panel-head"><div><h2>Regras ${fw.engine ? fw.engine.toUpperCase() : ''}</h2><p>${fw.engine ? 'Validadas antes de aplicar; regras que cortem o SSH são recusadas.' : 'Nenhuma firewall detetada neste servidor.'}</p></div>${fw.engine ? badge(fw.active ? 'active' : 'inactive', fw.active ? 'Ativa' : 'Inativa') : ''}</div>${fw.rules.length ? UI.table({ id: 'fw', rows: fw.rules, search: fw.rules.length > 8, footer: false, columns: [{ key: 'n', label: '#', render: r => `<span class="num">${r.n}</span>` }, { key: 'action', label: 'Ação', render: r => badge(r.action === 'ALLOW' ? 'active' : r.action === 'LIMIT' ? 'pending' : 'failed', { ALLOW: 'Permitir', LIMIT: 'Limitar', DENY: 'Negar', REJECT: 'Rejeitar' }[r.action] || r.action) }, { key: 'to', label: 'Porta / destino', render: r => `<strong class="mono">${esc(r.to)}</strong>` }, { key: 'from', label: 'Origem', render: r => `<span class="mono">${esc(r.from)}</span>` }, { key: 'comment', label: 'Comentário' }, { label: '', sort: false, align: 'right', render: r => `<button class="button tiny danger" data-action="fw-del" data-n="${r.n}" data-to="${esc(r.to)}">${icon('trash')}Remover</button>` }] }) : `<div class="panel-body">${fw.raw ? `<pre class="log">${esc(fw.raw)}</pre>` : H.empty('Sem regras', fw.engine ? 'Adiciona regras ou aplica as recomendações.' : 'Instala o UFW para gerir a firewall a partir do painel.', 'shield', fw.engine ? '<a class="button sm primary" href="#network/recomendado">Ver recomendações</a>' : '<a class="button sm primary" href="#network/recomendado">Ver configuração recomendada</a>')}</div>`}</section>`
      + `<section class="panel side-col pad stack"><h2>Política</h2>${fw.engine === 'ufw' ? `<div class="kv-list">${[['Entradas', badge(['deny', 'reject'].includes(fw.defaults.incoming) ? 'ok' : 'warn', fw.defaults.incoming || '—')], ['Saídas', esc(fw.defaults.outgoing || '—')], ['Encaminhadas', esc(fw.defaults.routed || '—')], ['Registo', esc(fw.logging || '—')], ['Porta SSH', `<code>${fw.ssh_port}</code>`]].map(([k, v]) => `<div><span>${k}</span><strong>${v}</strong></div>`).join('')}</div><div class="row wrap">${H.btn('Negar entradas', 'fw-default', 'shield', 'sm', 'data-v="deny"')}${H.btn('Permitir entradas', 'fw-default', '', 'sm danger', 'data-v="allow"')}</div>` : `<div class="kv-list"><div><span>Porta SSH</span><strong><code>${fw.ssh_port}</code></strong></div></div>${H.empty('Sem UFW', 'Instala a firewall para definir a política padrão.', 'shield')}`}<h2 class="mt">Fail2ban</h2>${fw.jails.length ? `<div class="kv-list">${fw.jails.map(j => `<div><span>${esc(j.jail)}</span><strong>${j.banned} bloqueados · ${j.total} no total</strong></div>`).join('')}</div>` : H.empty('Inativo', 'Protege o SSH e o Nginx contra força bruta.', 'lock', H.btn('Instalar Fail2ban', 'install', 'download', 'sm', 'data-name="fail2ban"'))}</section></div>`;
    return head + `<section class="panel">${UI.table({ id: 'ports', rows: ports, searchPlaceholder: 'Pesquisar porta ou processo…', filters: { get: p => p.exposure, options: [{ value: 'public', label: 'Públicas' }, { value: 'docker', label: 'Docker' }, { value: 'local', label: 'Locais' }] }, columns: [{ key: 'port', label: 'Porta', render: p => `<strong class="mono">${p.port}</strong>` }, { key: 'proto', label: 'Protocolo' }, { key: 'process', label: 'Processo', render: (p, q) => `<strong>${highlight(p.process, q)}</strong>` }, { key: 'address', label: 'Endereço', render: p => `<span class="mono">${esc(p.address)}</span>` }, { key: 'exposure', label: 'Exposição', render: p => badge(p.exposure === 'public' ? 'warn' : p.exposure === 'docker' ? 'pending' : 'ok', p.exposure === 'public' ? 'Pública' : p.exposure === 'docker' ? 'Exposta pelo Docker' : 'Local') }, { label: '', sort: false, align: 'right', render: p => p.exposure === 'public' ? `<button class="button tiny" data-action="fw-add" data-port="${p.port}/${p.proto.toLowerCase()}" data-act="deny">${icon('shield')}Bloquear</button>` : '' }] })}</section>`;
  },
};
const FwRec = {
  recommended(recs) {
    const items = recs.recommendations;
    if (!items.length) return `<section class="panel">${H.empty('Sem recomendações', 'A configuração da firewall está alinhada com os serviços deste servidor.', 'shield-check')}</section>`;
    const lv = { critical: ['bad', 'Crítico'], warning: ['warn', 'Recomendado'], info: ['info', 'Opcional'] };
    return `<section class="panel"><div class="panel-head"><div><h2>Configuração recomendada para este servidor</h2><p>Analisa portas à escuta, serviços, a porta SSH (${recs.ssh_port}), o painel e o Docker. O SSH é sempre permitido antes de ativar a política de bloqueio${recs.your_ip ? ` · o teu IP: <code>${esc(recs.your_ip)}</code>` : ''}.</p></div><div class="row">${H.btn('Selecionar críticas', 'fw-rec-select', 'check', 'sm')}${H.btn('Aplicar selecionadas', 'fw-rec-apply', 'shield-check', 'primary sm')}</div></div><div class="panel-body stack">${items.map(r => `<label class="rec ${r.applied ? 'applied' : ''}"><input type="checkbox" data-rec="${esc(r.id)}" ${r.applied || r.op === 'info' ? 'disabled' : ''} ${!r.applied && r.level === 'critical' && r.op !== 'info' ? 'checked' : ''}><span class="tile sm ${r.applied ? 'ok' : lv[r.level][0]}">${icon(r.applied ? 'check' : r.level === 'critical' ? 'warning' : r.op === 'install' ? 'download' : 'shield')}</span><div class="grow2"><strong>${esc(r.title)}</strong><small>${esc(r.detail)}</small>${r.rule ? `<code class="rule">ufw ${esc(r.rule.action)} from ${esc(r.rule.source)} to any port ${esc(r.rule.port)}</code>` : ''}</div>${r.applied ? badge('ok', 'Aplicada') : badge(lv[r.level][0], lv[r.level][1])}</label>`).join('')}</div></section>`;
  },
};
Object.assign(ACTIONS, {
  'fw-add': el => UI.form({
    title: 'Nova regra de firewall', eyebrow: 'UFW', icon: 'shield', submitLabel: 'Adicionar regra',
    intro: H.notice('Regras que neguem a porta SSH são recusadas para não perderes o acesso.', 'warning'),
    values: { port: el.dataset.port || '', action: el.dataset.act || 'allow' },
    fields: [
      { name: 'preset', label: 'Atalho', type: 'select', wide: true, options: [{ value: '', label: 'Personalizado' }, { value: '80/tcp', label: 'HTTP (80/tcp)' }, { value: '443/tcp', label: 'HTTPS (443/tcp)' }, { value: '22/tcp', label: 'SSH (22/tcp)' }, { value: '3306/tcp', label: 'MySQL (3306/tcp)' }, { value: '5432/tcp', label: 'PostgreSQL (5432/tcp)' }, { value: '51820/udp', label: 'WireGuard (51820/udp)' }] },
      { name: 'action', label: 'Ação', type: 'choice', wide: true, value: el.dataset.act || 'allow', options: [{ value: 'allow', label: 'Permitir' }, { value: 'limit', label: 'Limitar', description: 'Bloqueia após 6 ligações em 30 s' }, { value: 'deny', label: 'Negar', description: 'Descarta em silêncio' }, { value: 'reject', label: 'Rejeitar', description: 'Responde a recusar' }] },
      { name: 'port', label: 'Porta / protocolo', required: true, placeholder: '8443/tcp', pattern: '[0-9]{1,5}(:[0-9]{1,5})?/(tcp|udp)', patternMessage: 'Formato 8443/tcp ou 6000:6010/udp.', mono: true },
      { name: 'source', label: 'Origem', value: 'any', placeholder: 'any ou 203.0.113.0/24', mono: true, help: 'IP ou rede autorizada; "any" para todos.' },
      { name: 'comment', label: 'Comentário', maxlength: 60, wide: true },
    ],
    onChange(d, h) { if (d.preset) { const p = $('[name=port]', h.el); if (p && p.value !== d.preset) p.value = d.preset; } },
    async onSubmit(v) { const r = await post('/firewall/rules', { action: v.action, port: v.port, source: v.source || 'any', comment: v.comment || '' }); if (r.job_id) Jobs.track(r.job_id, 'Regra de firewall'); UI.toast('Regra enviada para aplicação.', { type: 'success' }); App.refreshSoon(); },
  }),
  'fw-del': el => operation({ title: 'Remover regra ' + el.dataset.n, danger: true, confirmLabel: 'Remover', icon: 'shield', message: `A regra <code>${esc(el.dataset.to || '')}</code> deixa de ser aplicada imediatamente.`, request: () => api('/firewall/rules/' + el.dataset.n, { method: 'DELETE' }), success: 'Regra removida.' }),
  'fw-state': el => operation({ title: el.dataset.on === '1' ? 'Ativar firewall' : 'Desativar firewall', danger: el.dataset.on !== '1', icon: 'power', confirmLabel: el.dataset.on === '1' ? 'Ativar' : 'Desativar', message: el.dataset.on === '1' ? 'A regra SSH é garantida antes de ativar.' : 'O servidor fica sem filtragem de entradas.', typeToConfirm: el.dataset.on === '1' ? undefined : 'desativar', request: () => post('/firewall/state', { enabled: el.dataset.on === '1' }) }),
  'fw-default': el => operation({ title: el.dataset.v === 'allow' ? 'Permitir todas as entradas' : 'Negar entradas por omissão', danger: el.dataset.v === 'allow', icon: 'shield', confirmLabel: 'Aplicar', message: el.dataset.v === 'allow' ? 'Tudo o que não tiver regra fica acessível da Internet.' : 'Só as portas com regra explícita ficam acessíveis. A regra SSH é garantida antes.', request: () => post('/firewall/default', { incoming: el.dataset.v }) }),
  'fw-rec-select': () => $$('[data-rec]:not(:disabled)').forEach(c => { const r = App.ctx.state.recs.recommendations.find(x => x.id === c.dataset.rec); c.checked = r?.level === 'critical'; }),
  'fw-rec-apply': () => {
    const ids = $$('[data-rec]:checked:not(:disabled)').map(c => c.dataset.rec);
    if (!ids.length) { UI.toast('Seleciona pelo menos uma recomendação.', { type: 'warning' }); return; }
    const recs = App.ctx.state.recs.recommendations.filter(r => ids.includes(r.id));
    operation({ title: 'Aplicar recomendações da firewall', icon: 'shield-check', confirmLabel: `Aplicar ${ids.length}`, message: 'As alterações são aplicadas por esta ordem: instalações, SSH, regras, política padrão e ativação.', details: recs.map(r => esc(r.title)), request: () => post('/firewall/apply', { ids }) });
  },
});
