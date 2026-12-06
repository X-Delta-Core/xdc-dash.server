/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:04ff2b40ce1b5fa6 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* 0.9.1 · Rede e firewall → Videochamadas: servidor TURN (coturn) próprio para as reuniões das aplicações, fechado ao máximo. */

NetTabs.turn = ({ turn: t }) => {
  if (!t) return H.notice('A carregar…');
  if (t.error) return H.notice(esc(t.error), 'danger');
  const c = t.config, on = c.enabled && t.active;
  const state = on ? badge('ok', 'Ligado') : c.enabled ? badge('bad', 'Parado') : badge('mute', 'Desligado');
  const facts = [
    ['Endereço para a aplicação', t.urls ? `<code class="break">${esc(t.urls)}</code>` : '<span class="muted">Indica o domínio em «Configurar» (ex.: turn.exemplo.pt).</span>'],
    ['Portas abertas', `<code>${esc(t.firewall.join(' · '))}</code> <small class="muted">só UDP</small>`],
    ['Chamadas em simultâneo (com reencaminhamento)', `até ~${fmt.num(t.calls_capacity)} ligações`],
    ['Limite por ligação', `${fmt.num(Math.round(c.max_bps / 1000))} kbit/s · ${fmt.num(c.user_quota)} por credencial · ${fmt.num(c.total_quota)} no total`],
  ];
  const guard = [
    ['Só para reuniões', 'Sem contas fixas: só credenciais temporárias assinadas com o segredo, que a aplicação dá a quem está numa reunião.'],
    ['Sem acesso ao servidor', 'A rede interna, o loopback e os IPs do próprio servidor estão vedados como destino: o TURN não serve de ponte para dentro.'],
    ['Superfície mínima', 'Só UDP, sem STUN público, sem TCP, sem consola. O áudio e o vídeo vão cifrados ponta a ponta (DTLS-SRTP): o TURN só passa pacotes cifrados.'],
    ['Leve', 'Serviço isolado com máx. 256 MB e 60% de um núcleo. A aplicação tenta sempre primeiro a ligação direta; o TURN só entra quando ela falha.'],
  ];
  const actions = !t.linux ? '' : `<div class="row">${H.btn(c.enabled ? 'Configurar' : 'Ligar TURN', 'turn-setup', c.enabled ? 'settings' : 'power', c.enabled ? 'sm' : 'primary sm')}${c.enabled ? H.btn('Dar a um projeto', 'turn-link', 'link', 'sm') + H.btn('Ver segredo', 'turn-reveal', 'key', 'sm') + H.btn('Trocar segredo', 'turn-rotate', 'refresh', 'sm') + H.btn('Desligar', 'turn-off', 'power', 'danger sm') : ''}</div>`;
  return `<section class="panel"><div class="panel-head"><div><h2>Servidor TURN das videochamadas ${state}</h2><p>Para as reuniões funcionarem em qualquer rede (4G/5G, empresas, hotéis), quando a ligação direta entre participantes falha.</p></div>${actions}</div>`
    + `<div class="panel-body stack">${!t.linux ? H.notice('Disponível num servidor Linux.', 'info') : ''}${c.enabled && !t.active ? H.notice('O coturn está ligado no painel mas o serviço não está a correr. Abre «Configurar» e aplica outra vez; os registos estão em Monitorização → Logs (unidade coturn).', 'danger') : ''}`
    + H.kv(facts, 'compact')
    + `<div class="turn-guard">${guard.map(([h, p]) => `<div class="plan-step done"><b>✓</b><div><strong>${h}</strong><small>${p}</small></div></div>`).join('')}</div>`
    + `<details class="turn-howto"><summary>Como a aplicação usa o TURN</summary><div class="stack"><p class="muted">A aplicação recebe <code>XDC_TURN_URLS</code> e <code>XDC_TURN_SECRET</code> («Dar a um projeto» escreve-os no <code>.env</code> do projeto sem os mostrar). Para cada participante de uma reunião gera:</p><pre class="code">username   = &lt;expira_unix&gt;:&lt;id_da_reunião&gt;:&lt;id_do_utilizador&gt;
credential = base64(HMAC-SHA1(XDC_TURN_SECRET, username))
iceServers = [{ urls: XDC_TURN_URLS, username, credential }]</pre><p class="muted">Credenciais curtas (algumas horas) e só para quem está numa reunião. Trocar o segredo invalida todas as credenciais já dadas.</p></div></details>`
    + '</div></section>';
};

Object.assign(ACTIONS, {
  'turn-setup': async () => {
    const t = await api('/turn', { force: true }), c = t.config;
    UI.form({
      title: 'Servidor TURN', eyebrow: 'Rede · Videochamadas', icon: 'users', submitLabel: c.enabled ? 'Aplicar' : 'Instalar e ligar',
      intro: H.notice(`Instala o coturn (se faltar), escreve a configuração fechada e abre só <code>${esc(c.port)}/udp</code> e a gama de reencaminhamento na firewall.`, 'info'),
      values: { host: c.host, port: c.port, min_port: c.min_port, max_port: c.max_port, user_quota: c.user_quota, total_quota: c.total_quota, kbps: Math.round(c.max_bps / 1000) },
      fields: [
        { name: 'host', label: 'Endereço (domínio ou IP público)', mono: true, wide: true, placeholder: 'turn.exemplo.pt', help: 'Um domínio que aponte para este servidor (sem proxy da Cloudflare: o TURN precisa do IP real). Vazio: o IP público do servidor.' },
        { name: 'port', label: 'Porta do TURN (UDP)', type: 'number', min: 1024, max: 65535 },
        { name: 'min_port', label: 'Reencaminhamento: primeira porta', type: 'number', min: 10000, max: 65000 },
        { name: 'max_port', label: 'Reencaminhamento: última porta', type: 'number', min: 10000, max: 65535, help: 'Cada ligação reencaminhada usa uma porta. 40 portas chegam para ~20 participantes reencaminhados ao mesmo tempo.' },
        { name: 'user_quota', label: 'Ligações por credencial', type: 'number', min: 1, max: 100 },
        { name: 'total_quota', label: 'Ligações no total', type: 'number', min: 2, max: 2000 },
        { name: 'kbps', label: 'Limite por ligação (kbit/s)', type: 'number', min: 128, max: 50000, help: '2000 kbit/s chegam para vídeo 540p e áudio.' },
      ],
      async onSubmit(v) {
        const r = await post('/turn', { host: (v.host || '').trim(), port: +v.port, min_port: +v.min_port, max_port: +v.max_port, user_quota: +v.user_quota, total_quota: +v.total_quota, max_bps: +v.kbps * 1000 });
        if (r?.job_id) { Jobs.track(r.job_id, 'Servidor TURN'); setTimeout(() => Jobs.open(r.job_id), 200); }
        App.refreshSoon();
      },
    });
  },
  'turn-link': async () => {
    const sites = await api('/sites').then(r => r.sites).catch(() => []);
    const options = sites.filter(s => s.deployed_at).map(s => ({ value: s.id, label: s.name || s.id }));
    if (!options.length) { UI.toast('Ainda não há projetos publicados.', { type: 'warning' }); return; }
    UI.form({
      title: 'Dar o TURN a um projeto', eyebrow: 'Rede · Videochamadas', icon: 'link', submitLabel: 'Guardar e reiniciar',
      intro: H.notice('Escreve <code>XDC_TURN_URLS</code> e <code>XDC_TURN_SECRET</code> no <code>.env</code> do projeto (sem mostrar o segredo) e reinicia-o para os ler.', 'info'),
      fields: [{ name: 'site', label: 'Projeto', type: 'select', required: true, wide: true, options }],
      async onSubmit(v) {
        const r = await post('/turn/link', { site: v.site, restart: true });
        if (r?.job_id) { Jobs.track(r.job_id, 'Reiniciar ' + v.site); setTimeout(() => Jobs.open(r.job_id), 200); }
        UI.toast('Variáveis guardadas no projeto.', { type: 'success' });
      },
    });
  },
  'turn-reveal': async () => {
    const r = await post('/turn/reveal');
    UI.form({ title: 'Valores para a aplicação', eyebrow: 'Rede · Videochamadas', icon: 'key', submitLabel: 'Fechar',
      intro: H.notice('Guarda-os só no servidor da aplicação (variáveis de ambiente). O segredo nunca deve ir para o navegador.', 'warning'),
      fields: [{ type: 'html', html: `<pre class="code">XDC_TURN_URLS=${esc(r.XDC_TURN_URLS)}\nXDC_TURN_SECRET=${esc(r.XDC_TURN_SECRET)}</pre>` }],
      onSubmit() { } });
  },
  'turn-rotate': async () => {
    if (!await UI.confirm({ title: 'Trocar o segredo do TURN', message: 'As credenciais já dadas deixam de valer e as aplicações têm de receber o segredo novo («Dar a um projeto»). As chamadas em curso podem cair.', confirmLabel: 'Trocar', danger: true })) return;
    const r = await post('/turn/rotate');
    if (r?.job_id) Jobs.track(r.job_id, 'Servidor TURN');
    UI.toast('Segredo trocado. Atualiza as aplicações.', { type: 'success' }); App.refreshSoon();
  },
  'turn-off': async () => {
    if (!await UI.confirm({ title: 'Desligar o TURN', message: 'O serviço para e as portas UDP fecham. As reuniões continuam com ligação direta, mas quem estiver em redes restritivas pode deixar de conseguir entrar.', confirmLabel: 'Desligar', danger: true })) return;
    const r = await post('/turn/disable');
    if (r?.job_id) { Jobs.track(r.job_id, 'Desligar TURN'); setTimeout(() => Jobs.open(r.job_id), 200); }
    App.refreshSoon();
  },
});
