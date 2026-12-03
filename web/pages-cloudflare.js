/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:9b7d07ea035769a8 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
/* XDC Control — gestão de um domínio na Cloudflare: diagnóstico, segurança, proteção, cache, DNS, certificados, estatísticas, domínio, login por email e token. */
'use strict';

const CF_TABS = [['resumo', 'Resumo', 'check-circle'], ['definicoes', 'Segurança', 'shield'], ['protecao', 'Proteção', 'lock'], ['cache', 'Cache', 'refresh'], ['dns', 'DNS', 'globe'], ['certificados', 'Certificados', 'key'], ['estatisticas', 'Estatísticas', 'activity'], ['dominio', 'Domínio', 'server'], ['acesso', 'Login por email', 'users'], ['permissoes', 'Token', 'key']];
const CF_SETTINGS = {
  ssl: ['Modo SSL/TLS', 'Como a Cloudflare fala com o servidor de origem. Com o Cloudflare Tunnel a ligação já vai cifrada.', { off: 'Desligado (sem HTTPS)', flexible: 'Flexível (inseguro, pode criar ciclos)', full: 'Total', strict: 'Total (estrito)' }],
  always_use_https: ['Usar sempre HTTPS', 'Redireciona os pedidos HTTP para HTTPS na Cloudflare.'],
  automatic_https_rewrites: ['Reescrever ligações para HTTPS', 'Evita avisos de conteúdo misto.'],
  min_tls_version: ['Versão mínima de TLS', 'Recusa navegadores com cifragem antiga. Recomendado: 1.2.'],
  tls_1_3: ['TLS 1.3', 'A versão mais rápida e segura.', { on: 'Ligado', off: 'Desligado', zrt: 'Ligado com 0-RTT' }],
  opportunistic_encryption: ['Cifragem oportunista', 'Deixa os navegadores usar cifragem mesmo em endereços HTTP.'],
  security_level: ['Nível de segurança', '«Sob ataque» mostra uma verificação a todos os visitantes e parte pedidos automáticos a APIs.', { essentially_off: 'Quase desligado', low: 'Baixo', medium: 'Médio', high: 'Alto', under_attack: 'Sob ataque' }],
  browser_check: ['Verificar o navegador', 'Bloqueia pedidos com cabeçalhos típicos de abuso.'],
  email_obfuscation: ['Esconder emails das páginas', 'Dificulta a recolha de endereços por robôs.'],
  hotlink_protection: ['Impedir uso das tuas imagens', 'Outros sites deixam de poder mostrar as tuas imagens diretamente.'],
  http3: ['HTTP/3', 'Ligações mais rápidas, sobretudo em redes móveis.'],
  early_hints: ['Early Hints', 'O navegador começa a carregar ficheiros antes de a página chegar.'],
  websockets: ['WebSockets', 'Necessário para chats e dados em tempo real.'],
  rocket_loader: ['Rocket Loader', 'Adia o JavaScript. Pode partir aplicações React: deixa desligado.'],
  always_online: ['Sempre online', 'Mostra uma cópia antiga das páginas se o servidor estiver em baixo.'],
  development_mode: ['Modo de desenvolvimento', 'Ignora o cache durante 3 horas, para veres alterações no momento.'],
};
const CF_GROUPS = [['HTTPS e cifragem', ['ssl', 'always_use_https', 'automatic_https_rewrites', 'min_tls_version', 'tls_1_3', 'opportunistic_encryption']], ['Proteção', ['security_level', 'browser_check', 'email_obfuscation', 'hotlink_protection']], ['Desempenho', ['http3', 'early_hints', 'websockets', 'rocket_loader', 'always_online', 'development_mode']]];
const CF_ADVISED = { ssl: ['full', 'strict'], always_use_https: ['on'], automatic_https_rewrites: ['on'], min_tls_version: ['1.2', '1.3'], tls_1_3: ['on', 'zrt'], browser_check: ['on'], rocket_loader: ['off'], development_mode: ['off'], security_level: ['medium', 'high'] };
const CF_MODES = { block: 'Bloquear', managed_challenge: 'Desafio automático', js_challenge: 'Desafio JavaScript', challenge: 'Desafio interativo', whitelist: 'Permitir sempre' };
const CF_ON_OFF = { on: 'Ligado', off: 'Desligado' };
const CF_PROFILES = [['recommended', 'Recomendado', 'HTTPS obrigatório, TLS moderno, HTTP/3 e verificação de navegador.', 'check-circle'], ['normal', 'Dia a dia', 'Nível de segurança médio e cache ligado.', 'shield'], ['attack', 'Estou a ser atacado', 'Todos os visitantes passam por uma verificação.', 'warning'], ['development', 'Estou a programar', 'Ignora o cache durante 3 horas.', 'terminal']];
const CF_RANGES = [[1, '24 horas'], [7, '7 dias'], [30, '30 dias']];
const CF_METRICS = [['requests', 'Pedidos'], ['uniques', 'Visitantes'], ['bytes', 'Tráfego'], ['threats', 'Ameaças']];
const cfActions = skip => Object.entries(CF_MODES).filter(([v]) => v !== skip).map(([value, label]) => ({ value, label }));
const cfWords = v => String(v || '').split(/[\s,;]+/).filter(Boolean);

const CF = {
  zone: '', tab: 'resumo', handle: null, records: [], days: 7, metric: 'requests', hours: 24, scan: null,
  url: (path = '') => `/cloudflare/zones/${encodeURIComponent(CF.zone)}${path}`,
  get: path => api(CF.url(path), { force: true, timeout: 45000 }),
  open(zone, tab = 'resumo') {
    CF.zone = zone; CF.scan = null;
    CF.handle = UI.dialog({ title: 'Gestão na Cloudflare', eyebrow: zone, icon: 'cloud', size: 'xl', body: '', footer: '<span class="left"></span><button type="button" class="button" data-close>Fechar</button>' });
    CF.show(tab);
  },
  async show(tab) {
    CF.tab = tab;
    const handle = CF.handle;
    if (!handle) return;
    const bar = `<div class="chips mb">${CF_TABS.map(([id, label, ico]) => `<button type="button" class="chip ${id === tab ? 'active' : ''}" data-action="cf-tab" data-tab="${id}">${icon(ico)}${esc(label)}</button>`).join('')}</div>`;
    handle.setBody(bar + '<div class="typing"><i></i><i></i><i></i></div>');
    let html;
    try { html = await CF.views[tab](); } catch (e) { html = CF.problem(e.message); }
    if (CF.handle === handle && CF.tab === tab) handle.setBody(bar + `<div class="stack">${html}</div>`);
  },
  problem: message => H.notice(`${esc(message)}<br>${H.btn('Ver o que falta no token', 'cf-tab', 'key', 'sm', 'data-tab="permissoes"')} ${H.btn('Como criar o token', 'cf-guide', 'info', 'sm')}`, 'warning'),
  line: (title, detail, side = '') => `<div class="row wrap"><div class="grow2"><strong>${title}</strong>${detail ? `<br><small class="muted">${detail}</small>` : ''}</div>${side}</div>`,
  head: (title, help = '', actions = '') => `<div class="row wrap"><div class="grow2"><h3>${title}</h3>${help ? `<small class="muted">${help}</small>` : ''}</div>${actions}</div>`,
  switch: (attrs, on, label) => `<span class="switch"><input type="checkbox" ${attrs} ${on ? 'checked' : ''} aria-label="${esc(label)}"><span></span></span>`,
  chips: (items, active, action, attr) => `<div class="chips">${items.map(([v, label]) => `<button type="button" class="chip ${v === active ? 'active' : ''}" data-action="${action}" ${attr}="${v}">${esc(label)}</button>`).join('')}</div>`,
  meter: p => H.bar(p).replace(/class="bar [^"]*"/, 'class="bar"'),   // aqui mais não é pior: sem vermelho
  ranking(title, rows, value = r => r.requests, text = r => `${r.requests}`) {
    const max = Math.max(1, ...rows.map(value));
    return rows.length ? `<div class="cf-card"><strong>${title}</strong>${rows.map(r => `<div class="disk-line"><div class="row"><span class="mono truncate">${esc(r.name ?? '—')}</span><span class="spacer"></span><span class="muted">${esc(text(r))}</span></div>${CF.meter(value(r) / max * 100)}</div>`).join('')}</div>` : '';
  },
  rules(kind, rows, empty) {
    return rows.map(r => `<div class="row wrap">${badge(r.action === 'block' ? 'bad' : r.action === 'set_cache_settings' ? 'info' : 'warn', CF_MODES[r.action] || (r.action === 'set_cache_settings' ? 'Cache' : r.action))}<div class="grow2"><strong>${esc(I18n.t(r.name || ''))}</strong><br><small class="muted mono">${esc(r.expression)}</small></div>${r.managed ? CF.switch(`data-cf-rule="${esc(r.id)}" data-kind="${kind}"`, r.enabled, r.name) + `<button type="button" class="icon-button sm danger" data-action="cf-ruleset-delete" data-id="${esc(r.id)}" data-kind="${kind}" aria-label="Apagar">${icon('trash')}</button>` : badge('mute', 'Criada fora do painel')}</div>`).join('') || `<p class="muted">${empty}</p>`;
  },
  views: {
    async resumo() {
      const d = await CF.get('/health');
      const tone = d.score == null ? 'mute' : d.score >= 85 ? 'ok' : d.score >= 55 ? 'warn' : 'bad';
      const rows = d.checks.map(c => CF.line(esc(c.title), esc(c.detail), badge(c.ok === true ? 'ok' : c.ok === false ? 'warn' : 'mute', c.ok === true ? 'Certo' : c.ok === false ? 'A melhorar' : 'Sem acesso')
        + (c.fix ? H.btn('Corrigir', 'cf-fix', 'zap', 'sm primary', `data-fix="${esc(JSON.stringify(c.fix))}"`) : c.ok === true ? '' : H.btn('Abrir', 'cf-tab', '', 'sm', `data-tab="${esc(c.tab)}"`)))).join('');
      const profiles = CF_PROFILES.map(([id, title, help, ico]) => `<button type="button" class="cf-card cf-pick" data-action="cf-profile" data-profile="${id}">${H.tile(ico, id === 'attack' ? 'warn' : 'info', 'sm')}<strong>${title}</strong><small class="muted">${help}</small></button>`).join('');
      return `<div class="cf-card"><div class="row wrap"><span class="cf-score">${d.score == null ? '—' : d.score + '%'}</span><div class="grow2"><strong>Estado da proteção</strong><br><small class="muted">Cada ponto por melhorar tem a correção ao lado.</small></div>${badge(tone, tone === 'ok' ? 'Bem protegido' : tone === 'warn' ? 'Pode melhorar' : tone === 'bad' ? 'Precisa de atenção' : 'Sem dados')}</div>${d.score == null ? '' : CF.meter(d.score)}</div>`
        + rows + CF.head('Perfis de um clique', 'Mudam várias definições de uma vez. Antes de aplicar vês o que muda.') + `<div class="cf-cards">${profiles}</div>`;
    },
    async definicoes() {
      const d = await CF.get('/settings');
      const row = key => {
        const [label, help, names] = CF_SETTINGS[key], value = d.values[key], advised = CF_ADVISED[key];
        const hint = !advised ? '' : advised.includes(value) ? badge('ok', 'Recomendado') : badge('warn', 'A rever');
        const toggle = d.options[key].join() === 'on,off';
        const control = toggle ? CF.switch(`data-cf-toggle="${key}"`, value === 'on', label)
          : `<span class="cf-select"><select data-cf-setting="${key}" aria-label="${esc(label)}">${d.options[key].map(v => `<option value="${esc(v)}" ${value === v ? 'selected' : ''}>${esc((names || CF_ON_OFF)[v] || v)}</option>`).join('')}</select></span>`;
        return CF.line(esc(label), esc(help), hint + control);
      };
      return CF_GROUPS.map(([title, keys]) => { const known = keys.filter(k => k in d.values); return known.length ? `<div class="cf-card">${CF.head(title)}${known.map(row).join('')}</div>` : ''; }).join('')
        + '<small class="muted">Só aparecem as definições que o teu plano e o token permitem ler.</small>';
    },
    async protecao() {
      const [waf, ips, events] = await Promise.allSettled([CF.get('/waf'), CF.get('/rules'), CF.get('/events?hours=' + CF.hours)]);
      const failed = r => CF.problem(r.reason.message);
      let html = H.notice('Tudo aqui atua na Cloudflare, antes de o pedido chegar ao servidor.');
      let block = CF.head('Regras de firewall', 'O plano gratuito permite 5 regras.')
        + `<div class="row wrap">${H.btn('Bloquear sondagens', 'cf-waf-probes', 'shield', 'sm primary')}${H.btn('Proteger uma área', 'cf-waf-area', 'lock', 'sm')}${H.btn('Só alguns países', 'cf-waf-countries', 'globe', 'sm')}${H.btn('Regra avançada', 'cf-waf-custom', 'terminal', 'sm')}</div>`;
      if (waf.status === 'rejected') block += failed(waf);
      else block += waf.value.errors.waf ? CF.problem(waf.value.errors.waf) : CF.rules('waf', waf.value.waf || [], 'Ainda sem regras.');
      html += `<div class="cf-card">${block}</div>`;
      block = CF.head('Limite de pedidos', 'Trava quem faz demasiados pedidos seguidos, por exemplo a adivinhar palavras-passe. O plano gratuito permite 1 regra.', H.btn('Criar limite', 'cf-rate', 'clock', 'sm'));
      if (waf.status === 'fulfilled') block += waf.value.errors.ratelimit ? CF.problem(waf.value.errors.ratelimit) : CF.rules('ratelimit', waf.value.ratelimit || [], 'Sem limite criado.');
      html += `<div class="cf-card">${block}</div>`;
      block = CF.head('IPs, redes e países', '', H.btn('Nova regra', 'cf-rule-new', 'plus', 'sm'));
      block += ips.status === 'rejected' ? failed(ips) : ips.value.rules.map(r => `<div class="row wrap">${badge(r.mode === 'whitelist' ? 'ok' : r.mode === 'block' ? 'bad' : 'warn', CF_MODES[r.mode] || r.mode)}<div class="grow2"><strong class="mono">${esc(r.value)}</strong><br><small class="muted">${esc(r.note)}</small></div><button type="button" class="icon-button sm danger" data-action="cf-rule-delete" data-id="${esc(r.id)}" data-value="${esc(r.value)}" aria-label="Apagar">${icon('trash')}</button></div>`).join('') || '<p class="muted">Sem regras.</p>';
      html += `<div class="cf-card">${block}</div>`;
      block = CF.head('Eventos de segurança', 'Pedidos que a Cloudflare travou ou desafiou.', CF.chips([[24, '24 horas'], [168, '7 dias']], CF.hours, 'cf-hours', 'data-hours'));
      if (events.status === 'rejected') block += failed(events);
      else if (!events.value.total) block += '<p class="muted">Nada travado neste período.</p>';
      else {
        const e = events.value;
        block += `<div class="cf-cards"><div class="cf-card"><strong>IPs mais ativos</strong>${e.ips.map(i => `<div class="row"><span class="mono truncate">${esc(i.name)}</span><span class="spacer"></span><span class="muted">${i.count}</span>${H.btn('Bloquear', 'cf-block-ip', '', 'tiny', `data-ip="${esc(i.name)}"`)}</div>`).join('')}</div>${CF.ranking('Países', e.countries, r => r.count, r => `${r.count}`)}</div>`
          + `<details><summary>Ver os últimos pedidos</summary><div class="stack">${e.events.slice(0, 50).map(v => `<div class="row wrap">${badge(v.action === 'block' ? 'bad' : 'warn', CF_MODES[v.action] || v.action)}<div class="grow2"><strong class="mono truncate">${esc(v.host)}${esc(v.path)}</strong><br><small class="muted mono">${esc(v.ip)} · ${esc(v.country)} · ${esc(fmt.date(Date.parse(v.when) / 1000))} · ${esc(v.source)}</small></div></div>`).join('')}</div></details>`;
      }
      return html + `<div class="cf-card">${block}</div>`;
    },
    async cache() {
      const [info, rules] = await Promise.allSettled([CF.get('/permissions'), CF.get('/cache-rules')]);
      const auto = info.status === 'fulfilled' ? CF.line('Limpar sozinho depois de publicar', 'Os visitantes veem logo a versão nova dos sites que passam pela Cloudflare.', CF.switch('data-cf-auto', info.value.auto_purge, 'Limpeza automática')) : CF.problem(info.reason.message);
      return `<div class="cf-card">${auto}<div class="row wrap">${H.btn('Limpar endereços', 'cf-purge-urls', 'link', 'sm')}${H.btn('Limpar todo o cache', 'cf-purge-all', 'trash', 'sm danger')}</div></div>`
        + `<div class="cf-card">${CF.head('Regras de cache', 'Diz à Cloudflare o que guardar e o que pedir sempre ao servidor.')}<div class="row wrap">${H.btn('Nunca guardar (API, área privada)', 'cf-cache-bypass', 'x-circle', 'sm primary')}${H.btn('Guardar ficheiros estáticos', 'cf-cache-static', 'zap', 'sm')}</div>${rules.status === 'rejected' ? CF.problem(rules.reason.message) : CF.rules('cache', rules.value.rules, 'Sem regras de cache.')}</div>`;
    },
    async dns() {
      const d = await CF.get('/dns');
      CF.records = d.records;
      const rows = d.records.map(r => `<div class="row wrap"><span class="badge mute">${esc(r.type)}</span><div class="grow2"><strong class="mono">${esc(r.name)}</strong><br><small class="muted mono">${esc(r.content)}</small></div>${r.managed ? badge('info', 'Painel') : ''}${r.proxied ? badge('warn', 'Proxy') : ''}${['A', 'AAAA', 'CNAME', 'TXT', 'MX'].includes(r.type) ? `<button type="button" class="icon-button sm" data-action="cf-dns-edit" data-id="${esc(r.id)}" aria-label="Editar">${icon('edit')}</button>` : ''}<button type="button" class="icon-button sm danger" data-action="cf-dns-delete" data-id="${esc(r.id)}" aria-label="Apagar">${icon('trash')}</button></div>`).join('');
      return `<div class="row wrap">${H.btn('Novo registo', 'cf-dns-new', 'plus', 'sm primary')}</div>` + (rows || H.empty('Sem registos', '', 'globe'));
    },
    async certificados() {
      const d = await CF.get('/certificates');
      const packs = d.errors.packs ? CF.problem(d.errors.packs) : d.packs.map(p => CF.line(`<span class="mono">${esc(p.hosts.join(', '))}</span>`, `${esc(p.type || '')}${p.expires_on ? ` · ${esc(fmt.date(Date.parse(p.expires_on) / 1000))}` : ''}`, badge(p.status === 'active' ? 'ok' : 'warn', p.status === 'active' ? 'Ativo' : p.status || '—'))).join('') || '<p class="muted">Sem certificados listados.</p>';
      let sec = d.errors.dnssec ? CF.problem(d.errors.dnssec) : '';
      if (d.dnssec) {
        const on = ['active', 'pending'].includes(d.dnssec.status);
        sec = CF.line('DNSSEC', 'Assina as respostas DNS para ninguém as poder falsificar.', badge(d.dnssec.status === 'active' ? 'ok' : on ? 'warn' : 'mute', d.dnssec.status === 'active' ? 'Ativo' : on ? 'Falta o registo DS' : 'Desligado') + CF.switch('data-cf-dnssec', on, 'DNSSEC'))
          + (on && d.dnssec.ds ? H.notice(`Se o domínio estiver registado fora da Cloudflare, cria no registador este registo DS:<br><code>${esc(d.dnssec.ds)}</code><br>${H.btn('Copiar', 'cf-copy', 'copy', 'sm', `data-text="${esc(d.dnssec.ds)}"`)}`, 'warning') : '');
      }
      const hsts = d.errors.hsts ? CF.problem(d.errors.hsts) : d.hsts ? CF.line('HSTS', 'Os navegadores passam a usar só HTTPS neste domínio durante 6 meses. Não inclui subdomínios.', CF.switch('data-cf-hsts', d.hsts.enabled, 'HSTS')) : '';
      return `<div class="cf-card">${CF.head('Certificados na Cloudflare', 'Renovados sozinhos.')}${packs}</div><div class="cf-card">${sec}${hsts}</div>`;
    },
    async estatisticas() {
      const d = await CF.get('/analytics?days=' + CF.days);
      const t = d.totals, cached = t.requests ? Math.round(t.cachedRequests / t.requests * 100) : 0;
      const show = v => CF.metric === 'bytes' ? fmt.bytes(v) : String(v);
      const max = Math.max(1, ...d.days.map(x => x[CF.metric] || 0));
      const series = d.days.map(x => `<div class="disk-line"><div class="row"><span class="mono">${esc(d.hourly ? fmt.date(Date.parse(x.date) / 1000) : x.date)}</span><span class="spacer"></span><span class="muted">${esc(show(x[CF.metric] || 0))}</span></div>${CF.meter((x[CF.metric] || 0) / max * 100)}</div>`).join('');
      return `<div class="row wrap">${CF.chips(CF_RANGES, CF.days, 'cf-days', 'data-days')}<span class="spacer"></span>${CF.chips(CF_METRICS, CF.metric, 'cf-metric', 'data-metric')}</div>`
        + `<div class="stat-strip"><div><small>Pedidos</small><strong>${t.requests}</strong></div><div><small>Tráfego</small><strong>${fmt.bytes(t.bytes)}</strong></div><div><small>Servido do cache</small><strong>${cached}%</strong></div><div><small>Ameaças travadas</small><strong>${t.threats}</strong></div></div>`
        + (d.days.length ? `<div class="cf-card cf-series">${series}</div><div class="cf-cards">${CF.ranking('Países', d.countries)}${CF.ranking('Códigos de resposta', d.statuses)}${CF.ranking('Tipos de conteúdo', d.types)}</div>` : H.empty('Sem tráfego registado', 'As estatísticas contam os pedidos que passam pelo proxy da Cloudflare.', 'activity'));
    },
    async dominio() {
      const d = await CF.get('/domain');
      const day = v => v ? fmt.date(Date.parse(v) / 1000) : '—';
      let zone = d.errors.zone ? CF.problem(d.errors.zone) : '';
      if (d.zone) zone = CF.head('Domínio na Cloudflare', '', badge(d.zone.status === 'active' && !d.zone.paused ? 'ok' : 'warn', d.zone.paused ? 'Em pausa' : d.zone.status === 'active' ? 'Ativa' : d.zone.status || '—')) + H.kv([['Plano', esc(d.zone.plan || '—')], ['Nameservers', `<span class="mono">${esc(d.zone.name_servers.join(', '))}</span>`], ['Registador de origem', esc(d.zone.registrar || '—')]]);
      let tunnel = d.errors.tunnel ? CF.problem(d.errors.tunnel) : '<p class="muted">Sem túnel criado pelo painel.</p>';
      if (d.tunnel) tunnel = CF.line(`<span class="mono">${esc(d.tunnel.name || '')}</span>`, `${d.tunnel.connections} ligações${d.tunnel.places.length ? ' · ' + esc(d.tunnel.places.join(', ')) : ''}`, badge(d.tunnel.status === 'healthy' ? 'ok' : 'bad', d.tunnel.status === 'healthy' ? 'Saudável' : d.tunnel.status || '—'));
      const r = d.registration;
      let reg = d.errors.registration ? CF.problem(d.errors.registration) : '';
      if (r) reg = r.registered_here ? CF.line('Registo do domínio', `Expira em ${esc(day(r.expires_at))}`, badge(r.auto_renew ? 'ok' : 'warn', r.auto_renew ? 'Renovação automática' : 'Renovação manual'))
        : H.notice('Este domínio não está registado na Cloudflare: confirma a validade no teu registador.');
      if (r?.others?.length) reg += r.others.map(o => CF.line(`<span class="mono">${esc(o.name)}</span>`, `Expira em ${esc(day(o.expires_at))}`)).join('');
      const scan = !CF.scan ? '' : CF.scan.pending ? H.notice(`Análise em curso. ${H.btn('Ver resultado', 'cf-scan-result', 'refresh', 'sm')}`) : H.notice(`${CF.scan.malicious ? '<strong>A Cloudflare marcou o endereço como malicioso.</strong>' : 'Não foi encontrado nada de malicioso.'} <a href="${esc(CF.scan.report)}" target="_blank" rel="noopener noreferrer">Ver relatório</a>`, CF.scan.malicious ? 'danger' : 'success');
      return `<div class="cf-card">${zone}</div><div class="cf-card">${CF.head('Cloudflare Tunnel')}${tunnel}</div><div class="cf-card">${CF.head('Registo')}${reg}</div><div class="cf-card">${CF.head('Analisar um endereço', 'A Cloudflare abre a página e procura conteúdo malicioso. O resultado não aparece na lista pública.', H.btn('Analisar', 'cf-scan', 'search', 'sm'))}${scan}</div>`;
    },
    async acesso() {
      const d = await CF.get('/access');
      const rows = d.apps.map(a => `<div class="row wrap"><div class="grow2"><strong class="mono">${esc(a.domain)}</strong><br><small class="muted">${esc(a.name || '')}</small></div>${a.managed ? `<button type="button" class="icon-button sm danger" data-action="cf-access-delete" data-id="${esc(a.id)}" data-domain="${esc(a.domain)}" aria-label="Retirar">${icon('trash')}</button>` : badge('mute', 'Criada fora do painel')}</div>`).join('');
      return H.notice('A Cloudflare pede um código enviado por email antes de deixar entrar. Usa em áreas privadas (administração, ferramentas). Não protejas o site público nem uma API usada por aplicações: deixavam de funcionar. Precisa do Zero Trust ativado na tua conta (plano gratuito).', 'warning') + `<div class="row wrap">${H.btn('Proteger um endereço', 'cf-access-new', 'plus', 'sm primary')}</div>` + (rows || H.empty('Nada protegido', '', 'lock'));
    },
    async permissoes() {
      const d = await CF.get('/permissions');
      const state = c => c.ok === true ? badge('ok', 'Disponível') : c.ok === false ? badge(c.required ? 'bad' : 'warn', 'Em falta') : c.pending ? badge('warn', 'Por ativar') : badge('mute', 'Verificado ao usar');
      const rows = scope => d.capabilities.filter(c => c.scope === scope).map(c => CF.line(esc(c.permission), `${esc(c.use)}${c.required ? ' <strong>Obrigatória.</strong>' : ''}${c.ok === false || c.pending ? `<br>${esc(c.detail)}` : ''}`, state(c))).join('');
      const missing = d.capabilities.filter(c => c.ok === false).length;
      const expiry = !d.expires_on ? H.notice('Este token não tem data de fim. Dá-lhe uma validade (por exemplo 1 ano): o painel avisa antes.', 'warning') : d.days_left < 15 ? H.notice(`O token expira dentro de ${d.days_left} dias. Cria outro e usa «Atualizar token».`, 'warning') : H.notice(`O token expira em ${fmt.date(Date.parse(d.expires_on) / 1000)}.`);
      return H.notice(missing ? `Faltam ${missing} permissões. Edita o token na Cloudflare e verifica outra vez.` : 'O token tem acesso a tudo o que foi possível verificar.', missing ? 'warning' : 'success') + expiry
        + `<div class="row wrap">${H.btn('Como criar o token', 'cf-guide', 'info', 'sm primary')}${H.btn('Atualizar token', 'cf-token', 'key', 'sm')}${H.btn('Verificar outra vez', 'cf-tab', 'refresh', 'sm', 'data-tab="permissoes"')}</div>`
        + `<div class="cf-card">${CF.head('Permissões da zona (domínio)')}${rows('zone')}</div><div class="cf-card">${CF.head('Permissões da conta')}${rows('account')}</div>`;
    },
  },
  async guide() {
    let d;
    try { d = await api('/cloudflare/zones/token-guide'); } catch (e) { UI.toast(e.message, { type: 'error', title: 'Cloudflare' }); return; }
    const list = rows => rows.map(c => `<li><strong>${esc(c.permission)}</strong> ${badge(c.required ? 'bad' : 'mute', c.required ? 'Obrigatória' : 'Opcional')}<br><small class="muted">${esc(c.use)}</small></li>`).join('');
    const manual = d.capabilities.filter(c => !c.template);
    const step = (n, title, body) => `<div class="cf-card"><div class="row"><span class="badge info">${n}</span><h3>${title}</h3></div>${body}</div>`;
    UI.dialog({ title: 'Como criar o token', eyebrow: 'Cloudflare', icon: 'key', size: 'lg', footer: '<span class="left"></span><button type="button" class="button" data-close>Fechar</button>', body: `<div class="stack">${
      step(1, 'Abrir a Cloudflare já preenchida', `<p class="muted">O link marca o nome e a maior parte das permissões. Confirma o que aparece antes de continuar.</p><div><a class="button primary" href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">${icon('external')}Criar token na Cloudflare</a></div><details><summary>Permissões que o link pede</summary><ul class="cf-list">${list(d.capabilities.filter(c => c.template))}</ul></details>`)
    }${step(2, 'Juntar à mão', `<p class="muted">A Cloudflare não deixa pré-marcar estas.</p><strong>Política da zona</strong><ul class="cf-list">${list(manual.filter(c => c.scope === 'zone'))}</ul><strong>Nova política → Conta</strong><ul class="cf-list">${list(manual.filter(c => c.scope === 'account'))}</ul>`)
    }${step(3, 'Limitar o token', '<ul class="cf-list"><li>Zona: <strong>apenas o teu domínio</strong>, não «todas as zonas».</li><li>Conta: <strong>apenas a tua conta</strong>.</li><li>Validade: cerca de 1 ano.</li><li>Filtro por IP: deixa vazio se o IP de casa mudar.</li></ul>')
    }${step(4, 'Colar no painel', '<p class="muted">A Cloudflare mostra o token uma única vez. Cola-o em «Atualizar token» no cartão do domínio e confirma em «Gerir na Cloudflare → Token».</p>')
    }<details><summary>O que podes desmarcar</summary><ul class="cf-list">${d.unused.map(u => `<li><strong>${esc(u.permission)}</strong><br><small class="muted">${esc(u.reason)}</small></li>`).join('')}</ul></details></div>` });
  },
  async send(request, success) {
    try { await request(); UI.toast(success, { type: 'success' }); }
    catch (e) { UI.toast(e.message, { type: 'error', title: 'Cloudflare' }); }
    CF.show(CF.tab);
  },
  form(opts, request, success) {
    UI.form({ ...opts, eyebrow: CF.zone, async onSubmit(v) { await request(v); UI.toast(success, { type: 'success' }); CF.show(CF.tab); } });
  },
  async confirm(opts, request, success) {
    const ok = await UI.confirm({ ...opts, action: async () => { await request(); return { ok: true }; } });
    if (ok) { UI.toast(success, { type: 'success' }); CF.show(CF.tab); }
  },
  patch: (path, body, method = 'PATCH') => api(CF.url(path), { method, body: JSON.stringify(body) }),
  async setting(key, value) {
    if (value === 'under_attack' || (key === 'ssl' && (value === 'off' || value === 'flexible'))) {
      const ok = await UI.confirm({ title: 'Confirmar alteração', icon: 'warning', danger: true, confirmLabel: 'Alterar', message: 'Este valor pode deixar sites ou APIs inacessíveis ou menos seguros. Alterar mesmo assim?' });
      if (!ok) { CF.show(CF.tab); return; }
    }
    CF.send(() => CF.patch('/settings', { key, value }), 'Definição guardada na Cloudflare.');
  },
  async dnssec(on) {
    const ok = await UI.confirm(on
      ? { title: 'Ligar DNSSEC', icon: 'shield', confirmLabel: 'Ligar', message: 'Depois de ligar, se o domínio estiver registado fora da Cloudflare, tens de criar o registo DS no registador.' }
      : { title: 'Desligar DNSSEC', icon: 'warning', danger: true, confirmLabel: 'Desligar', message: 'Apaga primeiro o registo DS no registador e espera um dia. Desligar com o DS ainda publicado deixa o domínio inacessível.' });
    if (!ok) { CF.show(CF.tab); return; }
    CF.send(() => CF.patch('/dnssec', { enabled: on }, 'PUT'), 'DNSSEC atualizado.');
  },
  waf(preset) {
    const target = [{ name: 'host', label: 'Endereço (opcional)', mono: true, wide: true, placeholder: 'api.' + CF.zone }, { name: 'path', label: 'Caminho (opcional)', mono: true, wide: true, placeholder: '/admin', help: 'Indica o endereço, o caminho ou os dois.' }];
    const action = { name: 'action', label: 'Ação', type: 'select', options: cfActions('whitelist') };
    const fields = preset === 'area' ? [...target, action]
      : preset === 'countries' ? [...target, { name: 'countries', label: 'Países que podem entrar', required: true, mono: true, wide: true, placeholder: 'PT ES', help: 'Códigos de duas letras. Todos os outros recebem a ação escolhida.' }, action, { name: 'confirm', label: 'Sei que fora destes países este endereço deixa de abrir normalmente', type: 'checkbox', required: true }]
        : [{ name: 'name', label: 'Nome da regra', required: true, wide: true }, { name: 'expression', label: 'Expressão da Cloudflare', type: 'textarea', rows: 4, wide: true, required: true, mono: true, placeholder: '(http.host eq "' + CF.zone + '" and ip.src.country eq "XX")' }, action, { name: 'confirm', label: 'Sei que uma expressão errada pode bloquear visitantes verdadeiros', type: 'checkbox', required: true }];
    CF.form({ title: { area: 'Proteger uma área', countries: 'Só alguns países', custom: 'Regra avançada' }[preset], icon: 'shield', submitLabel: 'Criar regra', values: { action: preset === 'countries' ? 'block' : 'managed_challenge' }, fields },
      v => post(CF.url('/waf'), { preset, action: v.action, host: v.host || '', path: v.path || '', countries: cfWords(v.countries), expression: v.expression || '', name: v.name || '' }), 'Regra criada.');
  },
  cacheRule(preset) {
    CF.form({ title: preset === 'bypass' ? 'Nunca guardar em cache' : 'Guardar ficheiros estáticos', icon: 'refresh', submitLabel: 'Criar regra', fields: [{ name: 'host', label: 'Endereço (opcional)', mono: true, wide: true, placeholder: 'api.' + CF.zone }, { name: 'path', label: 'Caminho (opcional)', mono: true, wide: true, placeholder: '/api/' }] },
      v => post(CF.url('/cache-rules'), { preset, host: v.host || '', path: v.path || '' }), 'Regra criada.');
  },
  dnsForm(record) {
    CF.form({ title: record ? 'Editar registo' : 'Novo registo', icon: 'globe', submitLabel: 'Guardar',
      values: record ? { type: record.type, name: record.name, content: record.content, proxied: !!record.proxied, priority: record.priority ?? 10 } : { type: 'A', proxied: true, priority: 10 },
      fields: [{ name: 'type', label: 'Tipo', type: 'select', options: ['A', 'AAAA', 'CNAME', 'TXT', 'MX'] },
        { name: 'name', label: 'Nome', required: true, mono: true, placeholder: '@ ou loja', help: '@ é o próprio domínio.' },
        { name: 'content', label: 'Conteúdo', required: true, mono: true, wide: true },
        { name: 'priority', label: 'Prioridade', type: 'number', min: 0, max: 65535, showIf: d => d.type === 'MX' },
        { name: 'proxied', label: 'Passar pela Cloudflare (proxy)', type: 'switch', showIf: d => ['A', 'AAAA', 'CNAME'].includes(d.type) }] },
    v => { const body = { type: v.type, name: v.name, content: v.content, proxied: !!v.proxied, priority: v.type === 'MX' ? v.priority : null }; return record ? CF.patch('/dns/' + encodeURIComponent(record.id), body, 'PUT') : post(CF.url('/dns'), body); }, 'Registo guardado.');
  },
};

document.addEventListener('change', e => {
  const el = e.target;
  if (!el.matches) return;
  if (el.matches('[data-cf-setting]')) CF.setting(el.dataset.cfSetting, el.value);
  else if (el.matches('[data-cf-toggle]')) CF.setting(el.dataset.cfToggle, el.checked ? 'on' : 'off');
  else if (el.matches('[data-cf-auto]')) CF.send(() => CF.patch('/auto-purge', { enabled: el.checked }, 'PUT'), 'Preferência guardada.');
  else if (el.matches('[data-cf-rule]')) CF.send(() => CF.patch(`/rulesets/${el.dataset.kind}/${encodeURIComponent(el.dataset.cfRule)}`, { enabled: el.checked }), 'Regra atualizada.');
  else if (el.matches('[data-cf-dnssec]')) CF.dnssec(el.checked);
  else if (el.matches('[data-cf-hsts]')) CF.send(() => CF.patch('/hsts', { enabled: el.checked }, 'PUT'), 'HSTS atualizado.');
});

Object.assign(ACTIONS, {
  'cf-manage': el => CF.open(el.dataset.zone),
  'cf-guide': () => CF.guide(),
  'cf-tab': el => CF.show(el.dataset.tab),
  'cf-token': () => { const zone = CF.zone; UI.closeAll(); ACTIONS['zone-token']({ dataset: { zone } }); },
  'cf-days': el => { CF.days = Number(el.dataset.days); CF.show('estatisticas'); },
  'cf-metric': el => { CF.metric = el.dataset.metric; CF.show('estatisticas'); },
  'cf-hours': el => { CF.hours = Number(el.dataset.hours); CF.show('protecao'); },
  'cf-copy': el => navigator.clipboard?.writeText(el.dataset.text).then(() => UI.toast('Copiado.', { type: 'success', duration: 1500 }), () => UI.toast('Não foi possível copiar.', { type: 'warning' })),
  'cf-fix': el => { const fix = JSON.parse(el.dataset.fix); if (fix.type === 'setting') CF.setting(fix.key, fix.value); else CF.send(() => post(CF.url('/waf'), { preset: fix.preset, action: 'block' }), 'Regra criada.'); },
  'cf-profile': el => {
    const [id, title, help] = CF_PROFILES.find(p => p[0] === el.dataset.profile);
    CF.confirm({ title, icon: id === 'attack' ? 'warning' : 'shield', danger: id === 'attack', confirmLabel: 'Aplicar',
      message: id === 'attack' ? 'Todos os visitantes passam a ver uma verificação e as aplicações que chamam a tua API deixam de conseguir. Volta a «Dia a dia» quando o ataque passar.' : help },
    async () => { const r = await post(CF.url('/profile'), { profile: id }); const failed = r.results.filter(x => !x.ok); if (failed.length) UI.toast(`Não aplicadas: ${failed.map(x => CF_SETTINGS[x.key]?.[0] || x.key).join(', ')}`, { type: 'warning' }); }, 'Perfil aplicado.');
  },
  'cf-waf-probes': () => CF.confirm({ title: 'Bloquear sondagens', icon: 'shield', confirmLabel: 'Criar regra', message: 'Bloqueia pedidos a <code>/.env</code>, <code>/.git</code>, <code>/wp-login.php</code>, <code>/xmlrpc.php</code> e <code>/phpmyadmin</code>. Não uses se tiveres um WordPress neste domínio.' }, () => post(CF.url('/waf'), { preset: 'probes', action: 'block' }), 'Regra criada.'),
  'cf-waf-area': () => CF.waf('area'),
  'cf-waf-countries': () => CF.waf('countries'),
  'cf-waf-custom': () => CF.waf('custom'),
  'cf-rate': () => CF.form({ title: 'Limite de pedidos', icon: 'clock', submitLabel: 'Criar limite', values: { path: '/api/auth/', requests: 20 }, intro: H.notice('Quando um IP passa o limite em 10 segundos fica bloqueado nesse caminho durante 10 segundos.'), fields: [{ name: 'path', label: 'Caminho', required: true, mono: true, wide: true }, { name: 'requests', label: 'Pedidos permitidos em 10 segundos', type: 'number', min: 1, max: 1000, required: true }] }, v => post(CF.url('/ratelimit'), { path: v.path, requests: Number(v.requests) }), 'Limite criado.'),
  'cf-ruleset-delete': el => CF.confirm({ title: 'Apagar regra', icon: 'trash', danger: true, confirmLabel: 'Apagar', message: 'A regra deixa de atuar na Cloudflare.' }, () => api(CF.url(`/rulesets/${el.dataset.kind}/${encodeURIComponent(el.dataset.id)}`), { method: 'DELETE' }), 'Regra apagada.'),
  'cf-cache-bypass': () => CF.cacheRule('bypass'),
  'cf-cache-static': () => CF.cacheRule('static'),
  'cf-block-ip': el => CF.confirm({ title: 'Bloquear IP', icon: 'lock', danger: true, confirmLabel: 'Bloquear', message: `Bloquear <code>${esc(el.dataset.ip)}</code> em todo o domínio.` }, () => post(CF.url('/rules'), { mode: 'block', value: el.dataset.ip, note: 'XDC Control' }), 'Regra criada.'),
  'cf-scan': () => CF.form({ title: 'Analisar um endereço', icon: 'search', submitLabel: 'Analisar', values: { url: `https://${CF.zone}/` }, fields: [{ name: 'url', label: 'Endereço https', required: true, mono: true, wide: true }] }, async v => { const r = await post(CF.url('/scan'), { url: v.url }); CF.scan = { id: r.id, pending: true }; }, 'Análise pedida. Demora cerca de um minuto.'),
  'cf-scan-result': async () => { try { CF.scan = { id: CF.scan.id, ...await CF.get('/scan/' + encodeURIComponent(CF.scan.id)) }; } catch (e) { UI.toast(e.message, { type: 'error', title: 'Cloudflare' }); } CF.show('dominio'); },
  'cf-purge-all': () => CF.confirm({ title: 'Limpar todo o cache', icon: 'trash', confirmLabel: 'Limpar', message: 'A Cloudflare volta a pedir tudo ao servidor. Por uns minutos os sites podem responder mais devagar.' }, () => post(CF.url('/purge'), { urls: [] }), 'Cache limpo.'),
  'cf-purge-urls': () => CF.form({ title: 'Limpar endereços', icon: 'refresh', submitLabel: 'Limpar', fields: [{ name: 'urls', label: 'Endereços completos, um por linha', type: 'textarea', rows: 6, wide: true, required: true, mono: true, placeholder: 'https://exemplo.pt/logo.png' }] }, v => post(CF.url('/purge'), { urls: cfWords(v.urls) }), 'Cache limpo.'),
  'cf-dns-new': () => CF.dnsForm(null),
  'cf-dns-edit': el => CF.dnsForm(CF.records.find(r => r.id === el.dataset.id)),
  'cf-dns-delete': el => { const r = CF.records.find(x => x.id === el.dataset.id); if (!r) return; CF.confirm({ title: 'Apagar registo DNS', icon: 'trash', danger: true, confirmLabel: 'Apagar', message: `<code>${esc(r.type)} ${esc(r.name)}</code> → <code>${esc(r.content)}</code>.${r.type === 'MX' || r.type === 'TXT' ? ' Pode afetar o email do domínio.' : ''}` }, () => api(CF.url('/dns/' + encodeURIComponent(r.id)), { method: 'DELETE' }), 'Registo apagado.'); },
  'cf-rule-new': () => CF.form({ title: 'Nova regra de acesso', icon: 'shield', submitLabel: 'Criar regra', values: { mode: 'block' }, fields: [{ name: 'value', label: 'IP, rede, país ou ASN', required: true, mono: true, placeholder: '203.0.113.7 · 203.0.113.0/24 · PT · AS13335' }, { name: 'mode', label: 'Ação', type: 'select', options: cfActions() }, { name: 'note', label: 'Nota', maxlength: 200, wide: true }] }, v => post(CF.url('/rules'), v), 'Regra criada.'),
  'cf-rule-delete': el => CF.confirm({ title: 'Apagar regra', icon: 'trash', danger: true, confirmLabel: 'Apagar', message: `Apagar a regra de <code>${esc(el.dataset.value)}</code>.` }, () => api(CF.url('/rules/' + encodeURIComponent(el.dataset.id)), { method: 'DELETE' }), 'Regra apagada.'),
  'cf-access-new': () => CF.form({ title: 'Proteger um endereço', icon: 'lock', submitLabel: 'Proteger', fields: [{ name: 'host', label: 'Endereço', required: true, mono: true, placeholder: 'admin.' + CF.zone }, { name: 'path', label: 'Caminho (opcional)', mono: true, placeholder: 'admin' }, { name: 'emails', label: 'Emails que podem entrar, um por linha', type: 'textarea', rows: 4, wide: true }, { name: 'domains', label: 'Ou domínios de email, um por linha', type: 'textarea', rows: 2, wide: true }, { name: 'confirm', label: 'Sei que quem não estiver na lista deixa de conseguir abrir este endereço', type: 'checkbox', required: true }] }, v => post(CF.url('/access'), { host: v.host, path: v.path || '', emails: cfWords(v.emails), domains: cfWords(v.domains) }), 'Endereço protegido.'),
  'cf-access-delete': el => CF.confirm({ title: 'Retirar proteção', icon: 'trash', danger: true, confirmLabel: 'Retirar', message: `<code>${esc(el.dataset.domain)}</code> volta a abrir sem login.` }, () => api(CF.url('/access/' + encodeURIComponent(el.dataset.id)), { method: 'DELETE' }), 'Proteção retirada.'),
});
