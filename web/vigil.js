/* XDC Keel - (c) 2026 X Delta Core - XDC-SIG:f937c8aae61b4265 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server */
'use strict';
/* DefiniÃ§Ãµes â†’ Vigil: emparelhar a aplicaÃ§Ã£o Vigil (telemÃ³vel por cÃ³digo QR; o computador Ã© autorizado depois pelo telemÃ³vel),
   ver os dispositivos ligados, revogar e fechar o tÃºnel temporÃ¡rio. Contrato: docs/vigil-pairing.md. */

SETTINGS.push(['vigil', 'AplicaÃ§Ã£o Vigil', 'eye']);
SETTINGS_GROUPS.find(([g]) => g === 'Acesso e seguranÃ§a')?.[1].push('vigil');
SETTINGS_ABOUT.vigil = ['TelemÃ³veis e computadores com a aplicaÃ§Ã£o Vigil ligados a este painel.', 'orange'];

const VIGIL_PLATFORM = { android: 'Android', ios: 'iPhone', macos: 'macOS', windows: 'Windows', linux: 'Linux' };
const VIGIL_ROLE = { admin: ['info', 'Administrador'], operator: ['ok', 'Operador'] };
let VIGIL_REACH = null;   // rede privada da aplicaÃ§Ã£o (atualizado em cada abertura do separador)

// Resumo da rede privada do servidor (configura-se em DefiniÃ§Ãµes â†’ Rede privada): a Vigil sÃ³ fala com o servidor por ela.
function vigilNetworkCard(n) {
  const ts = n.tailscale || {}, label = (n.providers || []).find(x => x.id === n.provider)?.label || n.provider;
  return `<section class="panel pad stack"><div class="row wrap"><img class="vigil-mark sm" src="/assets/brand/vigil-mark.svg" alt="" width="28" height="28"><div class="grow2"><h2>Rede privada ${n.url ? badge('ok', 'Pronta') : badge('warn', 'Por configurar')}</h2>`
    + `<p class="muted">A Vigil sÃ³ fala com este servidor pela rede privada (${esc(label)}${n.provider === 'tailscale' && ts.running ? ` Â· ${esc(ts.dns || ts.ip || '')}` : ''}). O telemÃ³vel e o computador tambÃ©m tÃªm de estar nela, por exemplo com a aplicaÃ§Ã£o Tailscale ligada na mesma conta.</p></div>`
    + `<a class="button sm" href="#settings/rede">${icon('lock')}${n.url ? 'Ver a rede privada' : 'Ligar a rede privada'}</a></div>`
    + (n.url ? `<p class="muted"><small>A aplicaÃ§Ã£o liga-se a <span class="mono">${esc(n.url)}</span>.</small></p>` : '') + `</section>`;
}
SettingsTabs.vigil = async function () {
  const [d, p] = await Promise.all([api('/vigil/devices', { force: true }), api('/vigil/pair/pending', { force: true })]);
  VIGIL_REACH = d.network || null;
  const byId = Object.fromEntries(d.devices.map(x => [x.id, x]));
  // pedidos Ã  espera (por exemplo, quando a janela do cÃ³digo QR foi fechada antes de aprovar)
  const waiting = p.pending.length ? `<section class="panel pad stack"><h2>Ã€ espera de aprovaÃ§Ã£o ${badge('warn', String(p.pending.length))}</h2>${p.pending.map(r => `<div class="row wrap"><div class="grow2"><strong>${esc(r.name)}</strong> Â· ${esc(VIGIL_PLATFORM[r.platform] || r.platform)} Â· ${badge(...(VIGIL_ROLE[r.role] || ['mute', r.role]))}<br><small class="muted">Confirma que o telemÃ³vel mostra <strong class="mono">${esc(r.sas.slice(0, 3))} ${esc(r.sas.slice(3))}</strong> Â· pedido de ${esc(r.ip || '')} Â· expira ${esc(fmt.ago(r.expires))}</small></div>`
    + `<div class="row">${H.btn('Recusar', 'vigil-decide', 'close', 'sm', `data-id="${esc(r.id)}" data-approve="0"`)}${H.btn('Aprovar', 'vigil-decide', 'check', 'primary sm', `data-id="${esc(r.id)}" data-approve="1"`)}</div></div>`).join('')}</section>` : '';
  const intro = `<section class="panel pad stack"><div class="row wrap"><img class="vigil-mark" src="/assets/brand/vigil-mark.svg" alt="XDC Vigil" width="56" height="56"><div class="grow2"><h2>Emparelhar a aplicaÃ§Ã£o Vigil</h2>`
    + `<p class="muted">A Vigil mostra o estado deste servidor no telemÃ³vel e junto ao notch do computador, abre o painel com um toque e, para administradores, abre um tÃºnel temporÃ¡rio. O servidor junta-se Ã  Vigil pelo <strong>telemÃ³vel</strong>, a ler o cÃ³digo QR que aparece aqui, ou num <strong>computador sem telemÃ³vel</strong>, a colar um cÃ³digo. Depois confirmas neste ecrÃ£ o cÃ³digo de 6 dÃ­gitos que a aplicaÃ§Ã£o mostra. Com a conta Vigil, o computador recebe tambÃ©m os servidores do telemÃ³vel.</p></div>`
    + `<div class="row">${H.btn('Instalar a aplicaÃ§Ã£o', 'vigil-install', 'download')}${d.two_factor ? H.btn('Emparelhar', 'vigil-pair', 'key', 'primary') : H.btn('Ativar dois passos', '2fa-setup', 'shield-check', 'primary')}</div></div>`
    + (d.two_factor ? '' : H.notice('Para emparelhar um telemÃ³vel, a tua conta tem de ter a verificaÃ§Ã£o em dois passos ativa. Um telemÃ³vel emparelhado abre o painel: nÃ£o pode bastar a palavra-passe.', 'warning'))
    + `<div class="kv-list"><div><span>Servidor</span><strong>${esc(d.server.name)}</strong></div><div><span>ImpressÃ£o digital do painel</span><strong class="mono">${esc(d.fingerprint)}</strong></div></div>`
    + `<p class="muted"><small>A impressÃ£o digital Ã© a da chave de identidade deste painel. A aplicaÃ§Ã£o mostra-a depois de emparelhar: se nÃ£o for igual, revoga o dispositivo.</small></p></section>`;
  const hw = d.hardware || {}, found = hw.detected || {}, labels = Object.fromEntries(hw.kinds || []);
  const machine = `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Como a Vigil mostra este servidor</h2>`
    + `<p class="muted">A aplicaÃ§Ã£o mostra uma fotografia do tipo de mÃ¡quina. O painel deteta-o sozinho; se nÃ£o acertar, escolhe aqui.</p></div></div>`
    + `<div class="kv-list"><div><span>Detetado</span><strong>${esc(labels[found.kind] || found.kind || 'â€”')}${found.model ? ` <small class="muted">Â· ${esc(found.model)}</small>` : ''}${found.provider ? ` <small class="muted">Â· ${esc(found.provider)}</small>` : ''}</strong></div>`
    + `<div><span>Mostrado na Vigil</span><strong><select data-vigil-hw aria-label="Tipo de mÃ¡quina mostrado na Vigil"><option value="">AutomÃ¡tico (${esc(labels[found.kind] || 'Servidor')})</option>${(hw.kinds || []).map(([k, l]) => `<option value="${esc(k)}" ${hw.chosen === k ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></strong></div></div></section>`;
  const t = d.tunnel;
  const tunnel = t ? `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>TÃºnel temporÃ¡rio ${badge('warn', 'Aberto')}</h2><p class="muted">Aberto pela Vigil atÃ© <strong>${esc(new Date(t.expires * 1000).toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit' }))}</strong>: <span class="mono">${esc(t.url)}</span>. Fecha-se sozinho no fim do prazo.</p></div>${H.btn('Fechar agora', 'vigil-tunnel-close', 'lock', 'danger sm')}</div></section>` : '';
  const table = d.devices.length ? UI.table({ id: 'vigil-devices', rows: d.devices, search: false, footer: false, columns: [
    { key: 'name', label: 'Dispositivo', render: x => `<span class="table-name">${H.tile(x.platform in { android: 1, ios: 1 } ? 'key' : 'monitor', 'info', 'sm')}<span><strong>${esc(x.name)}</strong><small>${esc(VIGIL_PLATFORM[x.platform] || x.platform)}${x.parent ? ` Â· autorizado por ${esc(byId[x.parent]?.name || 'telemÃ³vel')}` : ' Â· cÃ³digo QR'}</small></span></span>` },
    { key: 'role', label: 'Acesso', render: x => badge(...(VIGIL_ROLE[x.role] || ['mute', x.role])) },
    { key: 'created', label: 'Emparelhado', render: x => fmt.ago(x.created) },
    { key: 'last_seen', label: 'Ãšltimo contacto', render: x => x.last_seen ? `${fmt.ago(x.last_seen)}<small class="mono">${esc(x.last_ip || '')}</small>` : '<span class="muted">nunca</span>' },
    { label: '', sort: false, align: 'right', render: x => `<button class="icon-button danger" data-action="vigil-revoke" data-id="${esc(x.id)}" data-name="${esc(x.name)}" aria-label="Revogar ${esc(x.name)}">${icon('trash')}</button>` },
  ] }) : `<div class="panel-body">${H.empty('Nenhum dispositivo', 'Emparelha um telemÃ³vel para comeÃ§ar.', 'key')}</div>`;
  return intro + (d.network ? vigilNetworkCard(d.network) : '') + waiting + tunnel + machine + `<section class="panel"><div class="panel-head"><div><h2>Dispositivos ligados</h2><p>Revogar um telemÃ³vel revoga tambÃ©m os computadores que ele autorizou. Cada aÃ§Ã£o da Vigil fica na Auditoria.</p></div></div>${table}</section>`
    + `<section class="panel pad stack"><h2>Como fica protegido</h2><div class="kv-list">`
    + `<div><span>Rede privada</span><strong>A aplicaÃ§Ã£o sÃ³ fala com este servidor pela rede privada (Tailscale ou a VPN escolhida). Da internet, nenhum pedido da aplicaÃ§Ã£o entra, mesmo assinado.</strong></div>`
    + `<div><span>CÃ³digo QR</span><strong>Uso Ãºnico, vÃ¡lido 2 minutos. SÃ³ aparece a um administrador com verificaÃ§Ã£o em dois passos ativa, depois de confirmar a palavra-passe e o cÃ³digo, e nunca numa sessÃ£o aberta pela prÃ³pria Vigil.</strong></div>`
    + `<div><span>Chaves</span><strong>Cada dispositivo tem a sua chave Ed25519 guardada no cofre do prÃ³prio aparelho; o painel sÃ³ guarda a chave pÃºblica.</strong></div>`
    + `<div><span>Pedidos</span><strong>Assinados, com hora e um nÃºmero de uso Ãºnico: um pedido copiado nÃ£o pode ser repetido.</strong></div>`
    + `<div><span>ConfirmaÃ§Ã£o</span><strong>Nenhum dispositivo entra sem aprovares aqui o cÃ³digo de 6 dÃ­gitos, e sÃ³ o administrador que gerou o cÃ³digo o pode aprovar.</strong></div></div></section>`;
};

function vigilPairDialog(offer) {
  let timer = null, stopped = false, decided = false;
  const left = () => Math.max(0, Math.round(offer.expires - Date.now() / 1000));
  const desktop = offer.target === 'desktop';
  const show = desktop
    ? `<p class="muted">Na aplicaÃ§Ã£o Vigil do computador escolhe <strong>Adicionar com cÃ³digo</strong> e cola este cÃ³digo. NÃ£o o envies por mensagem nem email: quem o tiver pode pedir acesso (que ainda tens de aprovar aqui).</p>`
      + `<div class="vigil-code"><code class="mono" id="vigil-code">${esc(offer.uri)}</code><button type="button" class="button sm" data-vigil-copy>${icon('copy')}Copiar</button></div>`
    : `<p class="muted">Na aplicaÃ§Ã£o Vigil do telemÃ³vel escolhe <strong>Adicionar servidor</strong> e aponta a cÃ¢mara a este cÃ³digo.</p>`
      + `<div class="totp-qr"><img src="${esc(offer.qr)}" alt="CÃ³digo QR de emparelhamento da Vigil" width="248" height="248"></div>`;
  const h = UI.dialog({
    title: desktop ? 'Emparelhar computador' : 'Emparelhar telemÃ³vel', icon: desktop ? 'monitor' : 'key', size: 'sm', onClose: () => { stopped = true; clearTimeout(timer); App.rerender(); },
    body: show + `<p class="muted center" id="vigil-left">VÃ¡lido durante ${left()} s Â· uso Ãºnico</p><p class="muted center"><small>EndereÃ§o: <span class="mono">${esc(offer.url)}</span></small></p>`,
  });
  h.el.addEventListener('click', async e => {
    if (!e.target.closest('[data-vigil-copy]')) return;
    try { await navigator.clipboard.writeText(offer.uri); UI.toast('CÃ³digo copiado. Cola-o na aplicaÃ§Ã£o Vigil do computador.', { type: 'success' }); }
    catch { const c = $('#vigil-code', h.el); if (c) { const r = document.createRange(); r.selectNodeContents(c); const s = getSelection(); s.removeAllRanges(); s.addRange(r); } UI.toast('Seleciona e copia o cÃ³digo (Ctrl+C).', { type: 'info' }); }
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
        h.setBody(`<p class="muted"><strong>${esc(r.name)}</strong> Â· ${esc(VIGIL_PLATFORM[r.platform] || r.platform)} Â· ${badge(...(VIGIL_ROLE[r.role] || ['mute', r.role]))}</p>`
          + `<p class="muted">Confirma que ${desktop ? 'a aplicaÃ§Ã£o no computador' : 'o telemÃ³vel'} mostra exatamente este cÃ³digo. Se for diferente, recusa: alguÃ©m pode estar a intercetar a ligaÃ§Ã£o.</p>`
          + `<p class="vigil-sas mono" aria-label="CÃ³digo de confirmaÃ§Ã£o">${esc(r.sas.slice(0, 3))} ${esc(r.sas.slice(3))}</p><p class="muted center"><small>Pedido de ${esc(r.ip || '')}</small></p>`);
        h.setFooter(`<button class="button" data-vigil="reject" data-request="${esc(r.id)}">Recusar</button><button class="button primary" data-vigil="approve" data-request="${esc(r.id)}">${icon('check')}O cÃ³digo Ã© igual Â· aprovar</button>`);
        return;   // a partir daqui decide o administrador
      }
      if (r && r.state !== 'pending') { h.setBody(H.notice(r.state === 'expired' ? 'O pedido expirou. Gera um cÃ³digo novo.' : 'Pedido terminado.', 'warning')); return; }
      const el = $('#vigil-left', h.el);
      if (left() <= 0) { h.setBody(H.notice('O cÃ³digo expirou sem ser lido. Gera um novo.', 'warning')); return; }
      if (el) el.textContent = `VÃ¡lido durante ${left()} s Â· uso Ãºnico`;
    } catch (err) { h.setBody(H.notice(esc(err.message), 'danger')); return; }
    timer = setTimeout(tick, 2000);
  };
  timer = setTimeout(tick, 1500);
}

// Primeiro passo: jÃ¡ tens a Vigil no telemÃ³vel? Se nÃ£o, instala-a daqui (APK por cÃ³digo QR, Windows e macOS por link).
function vigilStartDialog() {
  const h = UI.dialog({
    title: 'Emparelhar a aplicaÃ§Ã£o Vigil', icon: 'key', size: 'sm',
    body: `<p class="muted">Normalmente o servidor junta-se Ã  Vigil pelo telemÃ³vel, a ler um cÃ³digo QR. JÃ¡ tens a aplicaÃ§Ã£o instalada no telemÃ³vel?</p>`
      + `<p class="muted"><small>Sem telemÃ³vel? O computador tambÃ©m pode ser emparelhado com um cÃ³digo para copiar e colar na aplicaÃ§Ã£o.</small></p>`,
    footer: `<button type="button" class="button" data-vigil-start="install">${icon('download')}Ainda nÃ£o, instalar</button><button type="button" class="button" data-vigil-start="desktop">${icon('monitor')}Computador sem telemÃ³vel</button><button type="button" class="button primary" data-vigil-start="pair">${icon('check')}Sim, continuar</button>`,
  });
  h.el.addEventListener('click', e => {
    const b = e.target.closest('[data-vigil-start]'); if (!b) return;
    h.close();
    const go = b.dataset.vigilStart;
    setTimeout(() => (go === 'pair' ? vigilPairForm('phone') : go === 'desktop' ? vigilPairForm('desktop') : vigilInstallDialog()), 150);
  });
}

// Descarregar a aplicaÃ§Ã£o: pergunta onde se vai instalar e encaminha. TelemÃ³vel: cÃ³digo QR para ler com a cÃ¢mara.
// Computador: descarga direta (o painel jÃ¡ estÃ¡ aberto nesse computador). Os links apontam sempre para a Ãºltima versÃ£o.
async function vigilInstallDialog() {
  const h = UI.dialog({ title: 'Descarregar a Vigil', icon: 'download', body: H.skeleton() });
  let a;
  try { a = await api('/vigil/app', { force: true }); }
  catch (err) { h.setBody(H.notice(esc(err.message), 'danger')); return; }
  const size = p => a.assets?.[p]?.size ? ` Â· ${fmt.bytes(a.assets[p].size)}` : '';
  const head = `<div class="vigil-install-head"><img class="vigil-mark" src="/assets/brand/vigil-mark.svg" alt="" width="48" height="48"><div><strong>XDC Vigil</strong><br><small class="muted">${a.version ? `VersÃ£o ${esc(a.version)}` : 'Ãšltima versÃ£o'} Â· ligada ao servidor pela rede privada (Tailscale recomendado)</small></div></div>`;
  const pending = a.available ? '' : H.notice(`A primeira versÃ£o ainda estÃ¡ a ser publicada. Se o link nÃ£o abrir, tenta daqui a uns minutos ou vÃª <a href="${esc(a.page)}" target="_blank" rel="noopener">as versÃµes no GitHub</a>.`, 'info');
  const choose = () => {
    h.setTitle('Descarregar a Vigil');
    h.setBody(head + `<p class="muted">Onde vais instalar a Vigil?</p><div class="kind-grid vigil-where">`
      + [['android', 'Android', 'TelemÃ³vel Â· cÃ³digo QR'], ['ios', 'iPhone', 'TelemÃ³vel Â· brevemente'], ['windows', 'Windows', 'Este computador'], ['macos', 'macOS', 'Este computador']]
        .map(([k, l, d]) => `<button type="button" class="kind-card" data-where="${k}"><strong>${l}</strong><small>${d}</small></button>`).join('') + `</div>` + pending);
    h.setFooter(`<button type="button" class="button" data-vigil-back>Fechar</button><button type="button" class="button primary" data-vigil-next>${icon('check')}JÃ¡ instalei, continuar</button>`);
  };
  const show = where => {
    const back = `<button type="button" class="button sm" data-where-back>${icon('arrow-left')}Escolher outro</button>`;
    if (where === 'android') h.setBody(head + `<div class="vigil-install-qr"><img src="${esc(a.android_qr)}" alt="CÃ³digo QR para descarregar a Vigil para Android" width="180" height="180"><div><strong>Android</strong><p class="muted">Aponta a cÃ¢mara do telemÃ³vel a este cÃ³digo para descarregar o APK${size('android')}.</p>`
      + `<ol class="muted vigil-steps"><li>Abre o ficheiro descarregado.</li><li>Se o Android pedir, permite <em>Instalar apps desconhecidas</em> para o navegador.</li><li>Liga o Tailscale no telemÃ³vel (mesma conta do servidor) e abre a Vigil.</li></ol></div></div>${pending}<div class="row">${back}</div>`);
    else if (where === 'ios') h.setBody(head + H.notice('A Vigil para iPhone chega numa segunda fase, pela App Store. Por agora usa o Android ou o computador.', 'info') + `<div class="row">${back}</div>`);
    else {
      const mac = where === 'macos', url = a.links[where];
      const hint = mac ? 'Abre o ficheiro .dmg e arrasta a Vigil para AplicaÃ§Ãµes. Na primeira vez: botÃ£o direito â€º Abrir (protÃ³tipo sem certificado da Apple).'
        : 'Abre o instalador. Se o Windows mostrar Â«O Windows protegeu o computadorÂ»: Mais informaÃ§Ãµes â€º Executar mesmo assim (protÃ³tipo sem certificado).';
      h.setBody(head + `<div class="stack"><strong>${mac ? 'macOS' : 'Windows'}</strong><p class="muted">${hint} A Vigil fica numa faixa no topo do ecrÃ£.</p>`
        + `<div class="row wrap"><a class="button primary" href="${esc(url)}" rel="noopener" data-vigil-dl>${icon('download')}Descarregar${esc(size(where))}</a>${back}</div></div>${pending}`);
      setTimeout(() => { location.href = url; }, 300);   // jÃ¡ estÃ¡ neste computador: comeÃ§a logo a descarga
    }
  };
  h.el.addEventListener('click', e => {
    const w = e.target.closest('[data-where]'); if (w) { show(w.dataset.where); return; }
    if (e.target.closest('[data-where-back]')) { choose(); return; }
    if (e.target.closest('[data-vigil-back]')) h.close();
    if (e.target.closest('[data-vigil-next]')) { h.close(); setTimeout(vigilPairForm, 150); }
  });
  choose();
}
function vigilPairForm(target = 'phone') {
  ACTIONS['vigil-pair-form']({ dataset: { target } });
}

Object.assign(ACTIONS, {
  'vigil-pair': () => vigilStartDialog(),
  'vigil-install': () => vigilInstallDialog(),
  'vigil-pair-form': async el => {
    const desktop = el?.dataset?.target === 'desktop', what = desktop ? 'computador' : 'telemÃ³vel';
    if (VIGIL_REACH && !VIGIL_REACH.url) {
      UI.dialog({ title: 'Falta a rede privada', icon: 'lock', size: 'sm', body: H.notice(`A Vigil sÃ³ fala com este servidor por uma rede privada. Em <strong>DefiniÃ§Ãµes â†’ Rede privada</strong>, liga o Tailscale (recomendado) ou escolhe a tua rede. O ${what} tambÃ©m tem de estar nessa rede.`, 'warning') });
      return;
    }
    // O cÃ³digo de 6 dÃ­gitos fica no fim: ao escrevÃª-lo o formulÃ¡rio envia-se sozinho, com tudo o resto jÃ¡ escolhido.
    const fields = [
      { name: 'password', label: 'A tua palavra-passe', type: 'password', required: true, wide: true, autocomplete: 'current-password' },
      { name: 'role', label: 'Acesso do dispositivo', type: 'choice', wide: true, options: [
        { value: 'operator', label: 'Operador', description: 'VÃª o estado, as mÃ©tricas e os alertas e abre o painel.' },
        { value: 'admin', label: 'Administrador', description: desktop ? 'TambÃ©m abre tÃºneis temporÃ¡rios.' : 'TambÃ©m abre tÃºneis temporÃ¡rios e autoriza computadores.' }] },
      { name: 'otp', label: 'CÃ³digo da aplicaÃ§Ã£o de autenticaÃ§Ã£o', required: true, mono: true, maxlength: 6, pattern: '[0-9]{6}', patternMessage: 'Seis dÃ­gitos.', autocomplete: 'one-time-code', wide: true },
    ];
    UI.form({
      title: `Emparelhar ${what}`, icon: desktop ? 'monitor' : 'key', submitLabel: desktop ? 'Gerar cÃ³digo' : 'Gerar cÃ³digo QR', values: { role: 'operator' },
      intro: `<p class="muted">Por seguranÃ§a, confirma a tua palavra-passe e o cÃ³digo de 6 dÃ­gitos antes de gerar o cÃ³digo${desktop ? ' para colar na aplicaÃ§Ã£o do computador' : ' QR'}.${VIGIL_REACH?.url ? ` A aplicaÃ§Ã£o vai ligar-se a <span class="mono">${esc(VIGIL_REACH.url)}</span>.` : ''}</p>`,
      fields,
      async onSubmit(v) { const offer = await post('/vigil/pair/offer', { password: v.password, otp: v.otp || '', role: v.role, target: desktop ? 'desktop' : 'phone' }); setTimeout(() => vigilPairDialog(offer), 150); },
    });
  },
  'vigil-decide': async el => {
    const approve = el.dataset.approve === '1';
    try { await post(`/vigil/pair/pending/${el.dataset.id}`, { approve }); UI.toast(approve ? 'Dispositivo emparelhado.' : 'Pedido recusado.', { type: approve ? 'success' : 'info' }); }
    catch (e) { UI.toast(e.message, { type: 'error' }); }
    App.rerender();
  },
  'vigil-revoke': el => operation({ title: 'Revogar ' + el.dataset.name, danger: true, icon: 'trash', confirmLabel: 'Revogar', message: `<strong>${esc(el.dataset.name)}</strong> deixa de ter acesso a este painel. Os computadores que ele autorizou tambÃ©m perdem o acesso.`, request: () => api('/vigil/devices/' + encodeURIComponent(el.dataset.id), { method: 'DELETE' }), success: 'Dispositivo revogado.' }),
  'vigil-tunnel-close': () => operation({ title: 'Fechar tÃºnel', icon: 'lock', confirmLabel: 'Fechar', message: 'O endereÃ§o temporÃ¡rio deixa de funcionar de imediato.', request: () => api('/vigil/tunnel', { method: 'DELETE' }), success: 'TÃºnel fechado.' }),


});

// Tipo de mÃ¡quina mostrado na Vigil: grava logo ao escolher (Â«Â» volta Ã  deteÃ§Ã£o automÃ¡tica).
document.addEventListener('change', async e => {
  const sel = e.target.closest?.('[data-vigil-hw]'); if (!sel) return;
  sel.disabled = true;
  try { await post('/vigil/hardware', { kind: sel.value }); UI.toast('A Vigil passa a mostrar este servidor assim.', { type: 'success' }); }
  catch (err) { UI.toast(err.message, { type: 'error' }); App.rerender(); }
  finally { sel.disabled = false; }
});
