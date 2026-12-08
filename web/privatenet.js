/* XDC Keel - (c) 2026 X Delta Core - XDC-SIG:a37ddf77edb56c2b - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server */
'use strict';
/* Definições → Rede privada: por onde tu, o teu computador e a aplicação Vigil chegam ao painel sem o abrir à internet.
   Tailscale recomendado: «Iniciar sessão no Tailscale» faz o mesmo que `tailscale up` no terminal (link de login com a tua conta).
   Também por chave de autenticação, ou NetBird, ZeroTier, a rede local e outra VPN. Servidor: server/privatenet.py. */

SETTINGS.push(['rede', 'Rede privada', 'lock']);
SETTINGS_GROUPS.find(([g]) => g === 'Acesso e segurança')?.[1].unshift('rede');
SETTINGS_ABOUT.rede = ['Tailscale e outras redes privadas: abrir o painel e usar a Vigil sem expor o servidor à internet.', 'green'];

let NET_POLL = null;

function netTailscale(n) {
  const ts = n.tailscale || {};
  const state = !ts.installed ? badge('mute', 'Não instalado') : ts.running ? badge('ok', 'Ligado') : ts.login_url ? badge('warn', 'À espera do login') : badge('warn', 'Desligado');
  let html = `<div class="kv-list"><div><span>Tailscale</span><strong>${state}</strong></div>`;
  if (ts.running) {
    const open = ts.serve && ts.dns ? `https://${ts.dns}` : ts.ip ? `http://${ts.ip}:${location.port || 8095}` : '';
    html += `<div><span>Este servidor</span><strong class="mono">${esc(ts.dns || '')}${ts.ip ? ` · ${esc(ts.ip)}` : ''}</strong></div>`
      + (ts.tailnet ? `<div><span>Tailnet</span><strong>${esc(ts.tailnet)}</strong></div>` : '')
      + `<div><span>HTTPS na tailnet</span><strong>${ts.serve ? badge('ok', 'Ativo') : badge('mute', 'Desligado')} ${H.btn(ts.serve ? 'Desligar' : 'Ativar', 'net-serve', 'lock', 'sm', `data-on="${ts.serve ? 0 : 1}"`)}</strong></div>`
      + (open ? `<div><span>Abrir o painel</span><strong><a class="mono" href="${esc(open)}" target="_blank" rel="noopener">${esc(open)}</a></strong></div>` : '')
      + `</div>`;
    if (!ts.serve) html += `<p class="muted"><small>Para HTTPS dentro da tailnet, ativa MagicDNS e «HTTPS Certificates» na <a href="https://login.tailscale.com/admin/dns" target="_blank" rel="noopener">consola do Tailscale (DNS)</a> e carrega em Ativar.</small></p>`;
    return html;
  }
  html += `</div>`;
  if (ts.login_url) {
    html += `<div class="net-login"><img src="${esc(n.login_qr || '')}" alt="Código QR do login do Tailscale" width="168" height="168"><div>`
      + `<strong>Entra com a tua conta do Tailscale</strong><p class="muted">Abre o link (ou lê o código com o telemóvel), escolhe a conta e aprova este servidor. Esta página atualiza-se sozinha quando ficar ligado.</p>`
      + `<a class="button primary sm" href="${esc(ts.login_url)}" target="_blank" rel="noopener">${icon('external')}Abrir o login do Tailscale</a></div></div>`;
    return html;
  }
  html += `<p class="muted">Liga este servidor à tua rede Tailscale como no terminal (<span class="mono">tailscale up</span>): o painel ${ts.installed ? '' : 'instala o Tailscale com o script oficial, '}dá-te o link de login, entras com a tua conta (Google, Microsoft, GitHub ou email) e o servidor fica na tua tailnet.</p>`
    + `<div class="row wrap net-row"><input data-net-name class="mono" maxlength="63" placeholder="nome na tailnet (opcional)" aria-label="Nome deste servidor na tailnet">${H.btn('Iniciar sessão no Tailscale', 'net-login', 'key', 'primary')}</div>`
    + `<details class="net-more"><summary>Usar uma chave de autenticação (sem browser)</summary>`
    + `<p class="muted">Cria a chave em <a href="https://login.tailscale.com/admin/settings/keys" target="_blank" rel="noopener">login.tailscale.com → Settings → Keys</a>.</p>`
    + `<div class="row wrap net-row"><input type="password" data-net-key class="mono" placeholder="tskey-auth-…" autocomplete="off" aria-label="Chave de autenticação do Tailscale">${H.btn('Ligar com a chave', 'net-key', 'check', 'sm')}</div></details>`;
  return html;
}

function netOther(n) {
  const p = n.provider, found = n[p] || {};
  const hint = { netbird: 'Instala o NetBird no servidor e liga-o à tua conta (netbird up); a interface wt0 aparece aqui.', zerotier: 'Junta o servidor à tua rede ZeroTier (zerotier-cli join <rede>); o intervalo é lido da interface zt….', lan: 'O painel e a Vigil passam a abrir a partir da rede local do servidor.', other: 'WireGuard, Headscale ou outra VPN: indica o intervalo da rede e o endereço do servidor nela.' }[p] || '';
  return `<p class="muted">${esc(hint)}${found.ip ? ` Detetado: <span class="mono">${esc(found.interface)} ${esc(found.ip)}</span>.` : ''}</p>`
    + `<div class="row wrap net-row"><input data-net-addr class="mono" value="${esc(n.address || '')}" placeholder="${esc(n.url || 'http://10.147.17.5:8095')}" aria-label="Endereço do servidor na rede privada (opcional)"><input data-net-cidrs class="mono" value="${esc((n.cidrs || []).join(', '))}" placeholder="intervalos extra, p.ex. 10.147.17.0/24" aria-label="Intervalos da rede privada">${H.btn('Guardar', 'net-save', 'check', 'primary sm')}</div>`;
}

SettingsTabs.rede = async function () {
  clearTimeout(NET_POLL);
  const n = await api('/privatenet', { force: true });
  const options = (n.providers || []).map(x => `<option value="${esc(x.id)}" ${x.id === n.provider ? 'selected' : ''}>${esc(x.label)}${x.recommended ? ' (recomendado)' : ''}</option>`).join('');
  const ready = !!n.url;
  // à espera do login do Tailscale: volta a perguntar de 3 em 3 s até ficar ligado
  if (n.provider === 'tailscale' && n.tailscale?.login_url && !n.tailscale?.running) NET_POLL = setTimeout(() => { if (location.hash === '#settings/rede') App.rerender(); }, 3000);
  return `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Rede privada ${ready ? badge('ok', 'Pronta') : badge('warn', 'Por configurar')}</h2>`
    + `<p class="muted">Uma rede privada entre os teus aparelhos e este servidor. Por ela abres o painel no teu computador (com login e 2FA) sem o expor à internet, e é por ela que a aplicação Vigil fala com o servidor. Recomendado: Tailscale.</p></div></div>`
    + `<div class="row wrap"><label class="grow2"><small class="muted">Rede</small><br><select data-net-provider aria-label="Rede privada">${options}</select></label></div>`
    + (n.provider === 'tailscale' ? netTailscale(n) : netOther(n))
    + `</section>`
    + `<section class="panel pad stack"><h2>O que passa pela rede privada</h2><div class="kv-list">`
    + `<div><span>Painel</span><strong>${switchBtn(n.panel, 'net-panel', 'aria-label="Abrir o painel pela rede privada"')} ${n.panel ? 'Abre pela rede privada, com login e verificação em dois passos.' : 'Só pelo túnel SSH.'}</strong></div>`
    + `<div><span>Aplicação Vigil</span><strong>${n.url ? `Liga-se a <span class="mono">${esc(n.url)}</span>.` : 'Ainda sem endereço: liga a rede primeiro.'} Da internet, nenhum pedido da aplicação entra.</strong></div>`
    + `<div><span>Intervalos aceites</span><strong class="mono">${esc((n.ranges || []).join(', ') || '—')}</strong></div></div></section>`;
};

Object.assign(ACTIONS, {
  'net-login': async el => {
    const name = ($('[data-net-name]')?.value || '').trim().toLowerCase();
    el.disabled = true;
    try { const r = await post('/privatenet/tailscale/login', { hostname: name }); Jobs.track(r.job_id, 'Tailscale'); setTimeout(() => App.rerender(), 4000); }
    catch (e) { UI.toast(e.message, { type: 'error' }); }
    finally { el.disabled = false; }
  },
  'net-key': async el => {
    const authkey = ($('[data-net-key]')?.value || '').trim(), hostname = ($('[data-net-name]')?.value || '').trim().toLowerCase();
    if (!/^tskey-(auth|client)-[A-Za-z0-9_-]{10,}$/.test(authkey)) { UI.toast('Cola a chave de autenticação do Tailscale (começa por tskey-auth-).', { type: 'error' }); return; }
    el.disabled = true;
    try { const r = await post('/privatenet/tailscale/key', { authkey, hostname, serve: true }); Jobs.track(r.job_id, 'Tailscale'); Jobs.open(r.job_id); }
    catch (e) { UI.toast(e.message, { type: 'error' }); }
    finally { el.disabled = false; }
  },
  'net-serve': async el => {
    try { const r = await post('/privatenet/tailscale/serve', { on: el.dataset.on === '1' }); Jobs.track(r.job_id, 'HTTPS na tailnet'); Jobs.open(r.job_id); }
    catch (e) { UI.toast(e.message, { type: 'error' }); }
  },
  'net-save': async el => {
    const box = el.closest('section'), provider = $('[data-net-provider]')?.value;
    const cidrs = ($('[data-net-cidrs]', box)?.value || '').split(/[,\s]+/).filter(Boolean), address = ($('[data-net-addr]', box)?.value || '').trim();
    try { await post('/privatenet', { provider, cidrs, address, panel: true }); UI.toast('Rede privada guardada.', { type: 'success' }); App.rerender(); }
    catch (e) { UI.toast(e.message, { type: 'error' }); }
  },
  'net-panel': async () => {
    const n = await api('/privatenet', { force: true });
    try { await post('/privatenet', { provider: n.provider, cidrs: n.cidrs || [], address: n.address || '', panel: !n.panel }); App.rerender(); }
    catch (e) { UI.toast(e.message, { type: 'error' }); }
  },
});

document.addEventListener('change', async e => {
  const sel = e.target.closest?.('[data-net-provider]'); if (!sel) return;
  try { await post('/privatenet', { provider: sel.value, cidrs: [], address: '', panel: true }); App.rerender(); }
  catch (err) { UI.toast(err.message, { type: 'error' }); }
});
