/* XDC Keel - (c) 2026 X Delta Core - XDC-SIG:f937c8aae61b4265 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server */
'use strict';
/* Definições → Vigil: emparelhar a aplicação Vigil (telemóvel por código QR; o computador é autorizado depois pelo telemóvel),
   ver os dispositivos ligados, revogar e fechar o túnel temporário. Contrato: docs/vigil-pairing.md. */

SETTINGS.push(['vigil', 'Aplicação Vigil', 'key']);
SETTINGS_GROUPS.find(([g]) => g === 'Acesso e segurança')?.[1].push('vigil');
SETTINGS_ABOUT.vigil = ['Telemóveis e computadores com a aplicação Vigil ligados a este painel.', 'orange'];

const VIGIL_PLATFORM = { android: 'Android', ios: 'iPhone', macos: 'macOS', windows: 'Windows', linux: 'Linux' };
const VIGIL_ROLE = { admin: ['info', 'Administrador'], operator: ['ok', 'Operador'] };
const vigilLocal = () => /^(127\.|localhost$|\[?::1\]?$)/.test(location.hostname);

SettingsTabs.vigil = async function () {
  const [d, p] = await Promise.all([api('/vigil/devices', { force: true }), api('/vigil/pair/pending', { force: true })]);
  const byId = Object.fromEntries(d.devices.map(x => [x.id, x]));
  // pedidos à espera (por exemplo, quando a janela do código QR foi fechada antes de aprovar)
  const waiting = p.pending.length ? `<section class="panel pad stack"><h2>À espera de aprovação ${badge('warn', String(p.pending.length))}</h2>${p.pending.map(r => `<div class="row wrap"><div class="grow2"><strong>${esc(r.name)}</strong> · ${esc(VIGIL_PLATFORM[r.platform] || r.platform)} · ${badge(...(VIGIL_ROLE[r.role] || ['mute', r.role]))}<br><small class="muted">Confirma que o telemóvel mostra <strong class="mono">${esc(r.sas.slice(0, 3))} ${esc(r.sas.slice(3))}</strong> · pedido de ${esc(r.ip || '')} · expira ${esc(fmt.ago(r.expires))}</small></div>`
    + `<div class="row">${H.btn('Recusar', 'vigil-decide', 'close', 'sm', `data-id="${esc(r.id)}" data-approve="0"`)}${H.btn('Aprovar', 'vigil-decide', 'check', 'primary sm', `data-id="${esc(r.id)}" data-approve="1"`)}</div></div>`).join('')}</section>` : '';
  const intro = `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Emparelhar a aplicação Vigil</h2>`
    + `<p class="muted">A Vigil mostra o estado deste servidor no telemóvel e junto ao notch do computador, abre o painel com um toque e, para administradores, abre um túnel temporário. Um servidor só se junta à Vigil pelo <strong>telemóvel</strong>, a ler o código QR que aparece aqui. Depois confirmas neste ecrã o código de 6 dígitos que o telemóvel mostra. O computador recebe os servidores pelo telemóvel.</p></div>`
    + `${H.btn('Emparelhar telemóvel', 'vigil-pair', 'key', 'primary')}</div>`
    + `<div class="kv-list"><div><span>Servidor</span><strong>${esc(d.server.name)}</strong></div><div><span>Impressão digital do painel</span><strong class="mono">${esc(d.fingerprint)}</strong></div></div>`
    + `<p class="muted"><small>A impressão digital é a da chave de identidade deste painel. A aplicação mostra-a depois de emparelhar: se não for igual, revoga o dispositivo.</small></p></section>`;
  const t = d.tunnel;
  const tunnel = t ? `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Túnel temporário ${badge('warn', 'Aberto')}</h2><p class="muted">Aberto pela Vigil até <strong>${esc(new Date(t.expires * 1000).toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit' }))}</strong>: <span class="mono">${esc(t.url)}</span>. Fecha-se sozinho no fim do prazo.</p></div>${H.btn('Fechar agora', 'vigil-tunnel-close', 'lock', 'danger sm')}</div></section>` : '';
  const table = d.devices.length ? UI.table({ id: 'vigil-devices', rows: d.devices, search: false, footer: false, columns: [
    { key: 'name', label: 'Dispositivo', render: x => `<span class="table-name">${H.tile(x.platform in { android: 1, ios: 1 } ? 'key' : 'monitor', 'info', 'sm')}<span><strong>${esc(x.name)}</strong><small>${esc(VIGIL_PLATFORM[x.platform] || x.platform)}${x.parent ? ` · autorizado por ${esc(byId[x.parent]?.name || 'telemóvel')}` : ' · código QR'}</small></span></span>` },
    { key: 'role', label: 'Acesso', render: x => badge(...(VIGIL_ROLE[x.role] || ['mute', x.role])) },
    { key: 'created', label: 'Emparelhado', render: x => fmt.ago(x.created) },
    { key: 'last_seen', label: 'Último contacto', render: x => x.last_seen ? `${fmt.ago(x.last_seen)}<small class="mono">${esc(x.last_ip || '')}</small>` : '<span class="muted">nunca</span>' },
    { label: '', sort: false, align: 'right', render: x => `<button class="icon-button danger" data-action="vigil-revoke" data-id="${esc(x.id)}" data-name="${esc(x.name)}" aria-label="Revogar ${esc(x.name)}">${icon('trash')}</button>` },
  ] }) : `<div class="panel-body">${H.empty('Nenhum dispositivo', 'Emparelha um telemóvel para começar.', 'key')}</div>`;
  return intro + waiting + tunnel +`<section class="panel"><div class="panel-head"><div><h2>Dispositivos ligados</h2><p>Revogar um telemóvel revoga também os computadores que ele autorizou. Cada ação da Vigil fica na Auditoria.</p></div></div>${table}</section>`
    + `<section class="panel pad stack"><h2>Como fica protegido</h2><div class="kv-list">`
    + `<div><span>Código QR</span><strong>Uso único, válido 2 minutos, só depois de confirmares a palavra-passe e o 2FA.</strong></div>`
    + `<div><span>Chaves</span><strong>Cada dispositivo tem a sua chave Ed25519 guardada no cofre do próprio aparelho; o painel só guarda a chave pública.</strong></div>`
    + `<div><span>Pedidos</span><strong>Assinados, com hora e um número de uso único: um pedido copiado não pode ser repetido.</strong></div>`
    + `<div><span>Confirmação</span><strong>Nenhum dispositivo entra sem aprovares aqui o código de 6 dígitos.</strong></div></div></section>`;
};

function vigilPairDialog(offer) {
  let timer = null, stopped = false, decided = false;
  const left = () => Math.max(0, Math.round(offer.expires - Date.now() / 1000));
  const h = UI.dialog({
    title: 'Emparelhar telemóvel', icon: 'key', size: 'sm', onClose: () => { stopped = true; clearTimeout(timer); App.rerender(); },
    body: `<p class="muted">Na aplicação Vigil do telemóvel escolhe <strong>Adicionar servidor</strong> e aponta a câmara a este código.</p>`
      + `<div class="totp-qr"><img src="${esc(offer.qr)}" alt="Código QR de emparelhamento da Vigil" width="248" height="248"></div>`
      + `<p class="muted center" id="vigil-left">Válido durante ${left()} s · uso único</p><p class="muted center"><small>Endereço: <span class="mono">${esc(offer.url)}</span></small></p>`,
  });
  h.el.addEventListener('click', async e => {
    const b = e.target.closest('[data-vigil]'); if (!b || decided) return;
    decided = true; b.disabled = true;
    try {
      await post(`/vigil/pair/pending/${b.dataset.request}`, { approve: b.dataset.vigil === 'approve' });
      UI.toast(b.dataset.vigil === 'approve' ? 'Dispositivo emparelhado.' : 'Pedido recusado.', { type: b.dataset.vigil === 'approve' ? 'success' : 'info' });
      h.close();
    } catch (err) { decided = false; b.disabled = false; UI.toast(err.message, { type: 'error' }); }
  });
  const tick = async () => {
    if (stopped) return;
    try {
      const s = await api(`/vigil/pair/offer/${offer.id}`, { force: true }), r = s.request;
      if (r && r.state === 'pending') {
        h.setTitle('Confirmar dispositivo');
        h.setBody(`<p class="muted"><strong>${esc(r.name)}</strong> · ${esc(VIGIL_PLATFORM[r.platform] || r.platform)} · ${badge(...(VIGIL_ROLE[r.role] || ['mute', r.role]))}</p>`
          + `<p class="muted">Confirma que o telemóvel mostra exatamente este código. Se for diferente, recusa: alguém pode estar a intercetar a ligação.</p>`
          + `<p class="vigil-sas mono" aria-label="Código de confirmação">${esc(r.sas.slice(0, 3))} ${esc(r.sas.slice(3))}</p><p class="muted center"><small>Pedido de ${esc(r.ip || '')}</small></p>`);
        h.setFooter(`<button class="button" data-vigil="reject" data-request="${esc(r.id)}">Recusar</button><button class="button primary" data-vigil="approve" data-request="${esc(r.id)}">${icon('check')}O código é igual · aprovar</button>`);
        return;   // a partir daqui decide o administrador
      }
      if (r && r.state !== 'pending') { h.setBody(H.notice(r.state === 'expired' ? 'O pedido expirou. Gera um código novo.' : 'Pedido terminado.', 'warning')); return; }
      const el = $('#vigil-left', h.el);
      if (left() <= 0) { h.setBody(H.notice('O código expirou sem ser lido. Gera um novo.', 'warning')); return; }
      if (el) el.textContent = `Válido durante ${left()} s · uso único`;
    } catch (err) { h.setBody(H.notice(esc(err.message), 'danger')); return; }
    timer = setTimeout(tick, 2000);
  };
  timer = setTimeout(tick, 1500);
}

Object.assign(ACTIONS, {
  'vigil-pair': async () => {
    const me = await api('/auth/me', { force: true });
    const fields = [
      { name: 'password', label: 'A tua palavra-passe', type: 'password', required: true, wide: true, autocomplete: 'current-password' },
      ...(me.totp_enabled ? [{ name: 'otp', label: 'Código 2FA', required: true, mono: true, maxlength: 6, pattern: '[0-9]{6}', patternMessage: 'Seis dígitos.', autocomplete: 'one-time-code', wide: true }] : []),
      { name: 'role', label: 'Acesso do dispositivo', type: 'choice', wide: true, options: [
        { value: 'operator', label: 'Operador', description: 'Vê o estado, as métricas e os alertas e abre o painel.' },
        { value: 'admin', label: 'Administrador', description: 'Também abre túneis temporários e autoriza computadores.' }] },
      { name: 'url', label: 'Endereço do painel para o telemóvel', wide: true, mono: true, required: vigilLocal(), placeholder: 'https://painel.exemplo.pt',
        help: vigilLocal() ? 'Estás no painel por túnel SSH (127.0.0.1), que o telemóvel não alcança. Indica o endereço público do painel.' : 'Deixa vazio para usar o endereço por onde abriste o painel.' },
    ];
    UI.form({
      title: 'Emparelhar telemóvel', icon: 'key', submitLabel: 'Gerar código QR', values: { role: 'operator' },
      intro: `<p class="muted">Por segurança, confirma a tua identidade antes de gerar o código.${me.totp_enabled ? '' : ' Recomendamos ativar o 2FA na tua conta (Utilizadores e 2FA).'}</p>`,
      fields,
      async onSubmit(v) { const offer = await post('/vigil/pair/offer', { password: v.password, otp: v.otp || '', role: v.role, url: (v.url || '').trim() }); setTimeout(() => vigilPairDialog(offer), 150); },
    });
  },
  'vigil-decide': async el => {
    const approve = el.dataset.approve === '1';
    try { await post(`/vigil/pair/pending/${el.dataset.id}`, { approve }); UI.toast(approve ? 'Dispositivo emparelhado.' : 'Pedido recusado.', { type: approve ? 'success' : 'info' }); }
    catch (e) { UI.toast(e.message, { type: 'error' }); }
    App.rerender();
  },
  'vigil-revoke': el => operation({ title: 'Revogar ' + el.dataset.name, danger: true, icon: 'trash', confirmLabel: 'Revogar', message: `<strong>${esc(el.dataset.name)}</strong> deixa de ter acesso a este painel. Os computadores que ele autorizou também perdem o acesso.`, request: () => api('/vigil/devices/' + encodeURIComponent(el.dataset.id), { method: 'DELETE' }), success: 'Dispositivo revogado.' }),
  'vigil-tunnel-close': () => operation({ title: 'Fechar túnel', icon: 'lock', confirmLabel: 'Fechar', message: 'O endereço temporário deixa de funcionar de imediato.', request: () => api('/vigil/tunnel', { method: 'DELETE' }), success: 'Túnel fechado.' }),
});
