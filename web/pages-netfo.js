/* XDC Keel - (c) 2026 X Delta Core - XDC-SIG:01aa6e80d99b5f11 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server */
'use strict';
/* Servidor → Ligações: cabo, Wi-Fi e modem 4G/5G com failover automático (server/netfailover.py). */

SERVER_TABS.push(['ligacoes', 'Ligações']);
ServerLoad.ligacoes = async () => {
  const d = await api('/netfo/state', { force: true });
  if (d.pending && d.pending.seconds <= 50) post('/netfo/confirm', {}).catch(() => {});   // o painel respondeu depois da alteração: confirma a reversão automática
  return d;
};

const NetFo = {
  KIND_ICON: { ethernet: 'network', wifi: 'wifi', modem: 'signal' },
  KIND_NAME: { ethernet: 'Cabo', wifi: 'Wi-Fi', modem: 'Modem 4G/5G' },
  bars: s => s == null ? '' : `${s}%`,
  /** Pede a palavra-passe e envia; se a ação puder cortar o acesso, mostra o aviso e reenvia com `ack`. */
  ask({ title, icon: ic = 'network', intro, fields = [], values = {}, path, submitLabel = 'Aplicar', body = v => v }) {
    UI.form({
      title, icon: ic, submitLabel, intro, values,
      fields: [...fields, { name: 'password', label: 'Confirma a tua palavra-passe', type: 'password', required: true, wide: true, autocomplete: 'current-password' }, { name: 'otp', label: 'Código 2FA (se tiveres ativo)', wide: true, mono: true, placeholder: '123456' }],
      async onSubmit(v) {
        const payload = { ...body(v), password: v.password, otp: v.otp || '' };
        const r = await post(path, payload);
        if (r && r.needs_ack) {
          await UI.confirm({ title: 'Podes perder o acesso', message: r.message, icon: 'warning', confirmLabel: 'Continuar mesmo assim', action: () => post(path, { ...payload, ack: true }) });
        }
        UI.toast('Alteração aplicada. Se o painel deixar de responder, é desfeita em 60 s.', { type: 'success' });
        App.rerender?.();
      },
    });
  },
  async wifi() {
    const w = await api('/netfo/wifi', { force: true }).catch(() => ({ networks: [], saved: [] }));
    UI.form({
      title: 'Ligar a uma rede Wi-Fi', icon: 'wifi', submitLabel: 'Seguinte',
      intro: w.networks.length ? '' : H.notice('Não foram encontradas redes. Confirma que o servidor tem um adaptador Wi-Fi.', 'warning'),
      values: { ssid: w.networks[0]?.ssid || '' },
      fields: [{ name: 'ssid', label: 'Rede', type: 'choice', wide: true, options: w.networks.map(n => ({ value: n.ssid, label: n.ssid, description: `${n.signal}% · ${n.security}${n.in_use ? ' · ligada' : ''}` })) }],
      async onSubmit(v) {
        const net = w.networks.find(n => n.ssid === v.ssid);
        setTimeout(() => NetFo.ask({ title: `Ligar a «${v.ssid}»`, icon: 'wifi', submitLabel: 'Ligar', path: '/netfo/wifi/connect', values: { ssid: v.ssid },
          intro: H.notice('A palavra-passe do Wi-Fi é enviada ao sistema sem ser guardada nos registos nem na auditoria. A rede fica guardada para voltar a ligar sozinha.', 'info'),
          fields: net && net.security === 'Aberta' ? [] : [{ name: 'psk', label: 'Palavra-passe do Wi-Fi', type: 'password', required: true, wide: true, autocomplete: 'off' }],
          body: x => ({ ssid: v.ssid, psk: x.psk || '' }) }), 50);
      },
    });
  },
  settings(d) {
    const c = d.config;
    NetFo.ask({
      title: 'Prioridades e failover', icon: 'network', path: '/netfo/config', submitLabel: 'Guardar',
      intro: H.notice('Quando a ligação principal deixa de ter internet, o painel passa à seguinte por si, e volta à principal quando ela recuperar de forma estável.', 'info'),
      values: { enabled: c.enabled, o1: c.order[0], o2: c.order[1], o3: c.order[2], modem_backup_only: c.modem_backup_only, limit_mb: c.limit_mb, fails: c.fails, recover: c.recover },
      fields: [
        { name: 'enabled', label: 'Failover automático ligado', type: 'switch', wide: true },
        ...[['o1', '1.ª escolha'], ['o2', '2.ª escolha'], ['o3', '3.ª escolha']].map(([n, l]) => ({ name: n, label: l, type: 'choice', options: ['ethernet', 'wifi', 'modem'].map(k => ({ value: k, label: NetFo.KIND_NAME[k] })) })),
        { name: 'modem_backup_only', label: 'Usar o 4G/5G só como reserva (poupa dados)', type: 'switch', wide: true },
        { name: 'limit_mb', label: 'Aviso de dados móveis por mês (MB, 0 = sem aviso)', type: 'number', min: 0 },
        { name: 'fails', label: 'Falhas seguidas até trocar', type: 'number', min: 1, max: 20 },
        { name: 'recover', label: 'Testes bem-sucedidos até voltar à principal', type: 'number', min: 1, max: 60 },
      ],
      body: v => { const order = [...new Set([v.o1, v.o2, v.o3])]; return { enabled: v.enabled, order, modem_backup_only: v.modem_backup_only, limit_mb: Number(v.limit_mb) || 0, fails: Number(v.fails) || 3, recover: Number(v.recover) || 6 }; },
    });
  },
};

Object.assign(ServerTabs, {
  ligacoes(sys, procs, st) {
    const d = st.extra; if (!d) return H.skeleton();
    if (!d.supported) return `<section class="panel">${H.empty('Ligações disponíveis em Linux', 'Num servidor Linux o painel gere o cabo, o Wi-Fi e o modem 4G/5G, e passa sozinho à ligação seguinte se a principal falhar.', 'network')}</section>`;
    const c = d.config, mb = n => fmt.bytes(n);
    const cards = d.interfaces.map(i => {
      const on = d.active === i.name, ok = d.health[i.name];
      const state = !i.state.startsWith('connected') ? badge('mute', 'Desligada') : ok === false ? badge('bad', 'Sem internet') : on ? badge('ok', 'Em uso') : badge('info', 'Disponível');
      return `<div class="panel stat-card"><div class="row">${H.tile(NetFo.KIND_ICON[i.kind] || 'network', on ? 'ok' : 'mute', 'lg')}<div><strong>${esc(i.label)}</strong> <span class="mono muted">${esc(i.name)}</span>${d.you === i.name ? ' ' + badge('warn', 'Estás a usar esta') : ''}</div><span class="spacer"></span>${state}</div>`
        + `<div class="kv-list"><div><span>IP</span><strong class="mono">${esc(i.ip || '—')}</strong></div><div><span>Gateway</span><strong class="mono">${esc(i.gateway || '—')}</strong></div><div><span>Métrica</span><strong>${i.metric ?? '—'}</strong></div>`
        + (i.ssid ? `<div><span>Rede</span><strong>${esc(i.ssid)}${i.signal != null ? ` · ${i.signal}%` : ''}</strong></div>` : '') + `<div><span>Tráfego</span><strong>↓ ${mb(i.rx)} · ↑ ${mb(i.tx)}</strong></div></div></div>`;
    }).join('');
    const modemData = d.data.bytes ? `<div><span>Dados móveis este mês</span><strong>${mb(d.data.bytes)}${d.data.limit_mb ? ` de ${d.data.limit_mb} MB` : ''}</strong></div>` : '';
    return (d.pending ? H.notice(`<strong>Alteração por confirmar:</strong> ${esc(d.pending.description)}. Se o painel deixar de responder, é desfeita em ${d.pending.seconds} s. ${H.btn('Está tudo bem', 'netfo-confirm', 'check', 'sm')}`, 'warning') : '')
      + (d.nmcli ? '' : H.notice('O NetworkManager (<code>nmcli</code>) não está instalado: o painel mostra as ligações mas só pode gerir o Wi-Fi e as métricas com ele.', 'warning'))
      + `<section class="panel"><div class="panel-head"><div><h2>Ligações do servidor</h2><p>${c.enabled ? `Failover automático ligado: ${c.order.map(k => NetFo.KIND_NAME[k]).join(' › ')}.` : 'Failover automático desligado: o sistema usa só a ligação que tiver a rota principal.'}</p></div>${H.btn('Prioridades', 'netfo-settings', 'settings', 'primary sm')}${H.btn('Wi-Fi', 'netfo-wifi', 'wifi', 'sm')}</div>`
      + `<div class="panel-body grid-3">${cards || H.empty('Sem interfaces de rede', 'Não foi encontrada nenhuma interface.', 'network')}</div>${modemData ? `<div class="panel-body"><div class="kv-list">${modemData}</div></div>` : ''}</section>`
      + `<section class="panel"><div class="panel-head"><div><h2>Redes Wi-Fi guardadas</h2><p>Ligam sozinhas por ordem de prioridade. Funcionam como reserva mesmo quando o cabo é a ligação principal.</p></div></div>`
      + (d.saved_wifi.length ? `<div class="kv-list">${d.saved_wifi.map(w => `<div><span>${esc(w.name)} ${w.active ? badge('ok', 'Ligada') : ''}</span><strong class="row-actions">prioridade ${w.priority}<button class="icon-button" data-action="netfo-prio" data-name="${esc(w.name)}" data-prio="${w.priority}" aria-label="Mudar prioridade" title="Mudar prioridade">${icon('edit')}</button><button class="icon-button danger" data-action="netfo-forget" data-name="${esc(w.name)}" aria-label="Esquecer rede" title="Esquecer rede">${icon('trash')}</button></strong></div>`).join('')}</div>` : `<div class="panel-body">${H.empty('Sem redes guardadas', 'Liga-te a uma rede Wi-Fi para a guardar como reserva.', 'wifi', H.btn('Ligar a uma rede', 'netfo-wifi', 'wifi', 'primary'))}</div>`) + `</section>`
      + `<section class="panel"><div class="panel-head"><div><h2>Histórico de trocas</h2><p>Cada troca fica registada com o motivo e a duração do corte, e gera um alerta.</p></div></div>`
      + (d.history.length ? UI.table({ id: 'netfo-hist', rows: d.history, search: false, footer: false, columns: [
        { key: 'ts', label: 'Quando', render: e => fmt.ago(e.ts) },
        { key: 'from', label: 'De', render: e => `<span class="mono">${esc(e.from)}</span>` },
        { key: 'to', label: 'Para', render: e => `<span class="mono">${esc(e.to)}</span>` },
        { key: 'reason', label: 'Motivo', render: e => esc(e.reason) },
        { key: 'outage', label: 'Corte', render: e => e.outage ? `${e.outage} s` : '—' },
      ] }) : `<div class="panel-body"><p class="muted">Ainda não houve nenhuma troca de ligação.</p></div>`) + `</section>`;
  },
});

Object.assign(ACTIONS, {
  'netfo-settings': async () => NetFo.settings(await api('/netfo/state', { force: true })),
  'netfo-wifi': () => NetFo.wifi(),
  'netfo-confirm': async () => { await post('/netfo/confirm', {}); UI.toast('Alteração confirmada.', { type: 'success' }); App.rerender(); },
  'netfo-forget': el => NetFo.ask({ title: 'Esquecer rede', icon: 'trash', path: '/netfo/wifi/forget', submitLabel: 'Esquecer', intro: H.notice(`O servidor deixa de se ligar à rede «${esc(el.dataset.name)}».`, 'warning'), body: () => ({ name: el.dataset.name }) }),
  'netfo-prio': el => NetFo.ask({ title: `Prioridade de «${el.dataset.name}»`, icon: 'wifi', path: '/netfo/wifi/priority', submitLabel: 'Guardar', values: { priority: Number(el.dataset.prio) || 0 },
    intro: H.notice('Números maiores ligam primeiro (por exemplo, 100 antes de 0).', 'info'), fields: [{ name: 'priority', label: 'Prioridade', type: 'number', min: -999, max: 999 }],
    body: v => ({ name: el.dataset.name, priority: Number(v.priority) || 0 }) }),
});
