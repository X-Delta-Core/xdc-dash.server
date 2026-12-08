/* XDC Keel - (c) 2026 X Delta Core - XDC-SIG:f937c8aae61b4265 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server */
'use strict';
/* Definições → Vigil: emparelhar a aplicação Vigil (telemóvel por código QR; o computador é autorizado depois pelo telemóvel),
   ver os dispositivos ligados, revogar e fechar o túnel temporário. Contrato: docs/vigil-pairing.md. */

SETTINGS.push(['vigil', 'Aplicação Vigil', 'key']);
SETTINGS_GROUPS.find(([g]) => g === 'Acesso e segurança')?.[1].push('vigil');
SETTINGS_ABOUT.vigil = ['Telemóveis e computadores com a aplicação Vigil ligados a este painel.', 'orange'];

const VIGIL_PLATFORM = { android: 'Android', ios: 'iPhone', macos: 'macOS', windows: 'Windows', linux: 'Linux' };
const VIGIL_ROLE = { admin: ['info', 'Administrador'], operator: ['ok', 'Operador'] };
let VIGIL_REACH = null;   // por onde a aplicação chega a este painel (atualizado em cada abertura do separador)

// Cartão «Como a aplicação chega a este painel». Num painel só por túnel SSH, o telemóvel não alcança 127.0.0.1: cria-se um
// endereço só para a aplicação no Cloudflare Tunnel de um domínio (as outras rotas do painel continuam fechadas).
function vigilReachCard(r) {
  const a = r.address;
  let body;
  if (r.origin) body = `<div class="kv-list"><div><span>Endereço</span><strong class="mono">${esc(r.origin)}</strong></div></div><p class="muted"><small>O endereço público do painel (XDC_ORIGIN). A aplicação usa este.</small></p>`;
  else if (a) body = `<div class="kv-list"><div><span>Endereço da aplicação</span><strong class="mono">https://${esc(a.host)}</strong></div></div>`
    + `<p class="muted"><small>Só responde às rotas assinadas da aplicação (emparelhar, estado e alertas). O login, o terminal e o resto do painel continuam só pelo túnel SSH.</small></p>`
    + `<div class="row">${H.btn('Retirar endereço', 'vigil-address-remove', 'trash', 'danger sm')}</div>`;
  else if (r.zones.length) body = `<p class="muted">Este painel só abre pelo túnel SSH, que o telemóvel não alcança. Cria um endereço só para a aplicação num domínio teu com Cloudflare Tunnel: fica <span class="mono">vigil-${esc(r.slug)}.&lt;domínio&gt;</span> e aceita apenas os pedidos assinados da aplicação.</p>`
    + `<div class="row wrap"><select data-vigil-zone aria-label="Domínio para o endereço da aplicação">${r.zones.map(z => `<option value="${esc(z)}">vigil-${esc(r.slug)}.${esc(z)}</option>`).join('')}</select>${H.btn('Criar endereço', 'vigil-address-create', 'globe', 'primary sm')}</div>`;
  else body = H.notice('Este painel só abre pelo túnel SSH e nenhum domínio usa o Cloudflare Tunnel. Em <strong>Domínios</strong>, liga um domínio à Cloudflare e ativa o túnel; depois volta aqui e cria o endereço da aplicação.', 'warning');
  return `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Como a aplicação chega a este painel ${r.url ? badge('ok', 'Pronto') : badge('warn', 'Falta o endereço')}</h2></div></div>${body}</section>`;
}

SettingsTabs.vigil = async function () {
  const [d, p] = await Promise.all([api('/vigil/devices', { force: true }), api('/vigil/pair/pending', { force: true })]);
  VIGIL_REACH = d.reach || null;
  const byId = Object.fromEntries(d.devices.map(x => [x.id, x]));
  // pedidos à espera (por exemplo, quando a janela do código QR foi fechada antes de aprovar)
  const waiting = p.pending.length ? `<section class="panel pad stack"><h2>À espera de aprovação ${badge('warn', String(p.pending.length))}</h2>${p.pending.map(r => `<div class="row wrap"><div class="grow2"><strong>${esc(r.name)}</strong> · ${esc(VIGIL_PLATFORM[r.platform] || r.platform)} · ${badge(...(VIGIL_ROLE[r.role] || ['mute', r.role]))}<br><small class="muted">Confirma que o telemóvel mostra <strong class="mono">${esc(r.sas.slice(0, 3))} ${esc(r.sas.slice(3))}</strong> · pedido de ${esc(r.ip || '')} · expira ${esc(fmt.ago(r.expires))}</small></div>`
    + `<div class="row">${H.btn('Recusar', 'vigil-decide', 'close', 'sm', `data-id="${esc(r.id)}" data-approve="0"`)}${H.btn('Aprovar', 'vigil-decide', 'check', 'primary sm', `data-id="${esc(r.id)}" data-approve="1"`)}</div></div>`).join('')}</section>` : '';
  const intro = `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Emparelhar a aplicação Vigil</h2>`
    + `<p class="muted">A Vigil mostra o estado deste servidor no telemóvel e junto ao notch do computador, abre o painel com um toque e, para administradores, abre um túnel temporário. O servidor junta-se à Vigil pelo <strong>telemóvel</strong>, a ler o código QR que aparece aqui, ou num <strong>computador sem telemóvel</strong>, a colar um código. Depois confirmas neste ecrã o código de 6 dígitos que a aplicação mostra. Com a conta Vigil, o computador recebe também os servidores do telemóvel.</p></div>`
    + `<div class="row">${H.btn('Instalar a aplicação', 'vigil-install', 'download')}${d.two_factor ? H.btn('Emparelhar', 'vigil-pair', 'key', 'primary') : H.btn('Ativar dois passos', '2fa-setup', 'shield-check', 'primary')}</div></div>`
    + (d.two_factor ? '' : H.notice('Para emparelhar um telemóvel, a tua conta tem de ter a verificação em dois passos ativa. Um telemóvel emparelhado abre o painel: não pode bastar a palavra-passe.', 'warning'))
    + `<div class="kv-list"><div><span>Servidor</span><strong>${esc(d.server.name)}</strong></div><div><span>Impressão digital do painel</span><strong class="mono">${esc(d.fingerprint)}</strong></div></div>`
    + `<p class="muted"><small>A impressão digital é a da chave de identidade deste painel. A aplicação mostra-a depois de emparelhar: se não for igual, revoga o dispositivo.</small></p></section>`;
  const hw = d.hardware || {}, found = hw.detected || {}, labels = Object.fromEntries(hw.kinds || []);
  const machine = `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Como a Vigil mostra este servidor</h2>`
    + `<p class="muted">A aplicação mostra uma fotografia do tipo de máquina. O painel deteta-o sozinho; se não acertar, escolhe aqui.</p></div></div>`
    + `<div class="kv-list"><div><span>Detetado</span><strong>${esc(labels[found.kind] || found.kind || '—')}${found.model ? ` <small class="muted">· ${esc(found.model)}</small>` : ''}${found.provider ? ` <small class="muted">· ${esc(found.provider)}</small>` : ''}</strong></div>`
    + `<div><span>Mostrado na Vigil</span><strong><select data-vigil-hw aria-label="Tipo de máquina mostrado na Vigil"><option value="">Automático (${esc(labels[found.kind] || 'Servidor')})</option>${(hw.kinds || []).map(([k, l]) => `<option value="${esc(k)}" ${hw.chosen === k ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></strong></div></div></section>`;
  const t = d.tunnel;
  const tunnel = t ? `<section class="panel pad stack"><div class="row wrap"><div class="grow2"><h2>Túnel temporário ${badge('warn', 'Aberto')}</h2><p class="muted">Aberto pela Vigil até <strong>${esc(new Date(t.expires * 1000).toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit' }))}</strong>: <span class="mono">${esc(t.url)}</span>. Fecha-se sozinho no fim do prazo.</p></div>${H.btn('Fechar agora', 'vigil-tunnel-close', 'lock', 'danger sm')}</div></section>` : '';
  const table = d.devices.length ? UI.table({ id: 'vigil-devices', rows: d.devices, search: false, footer: false, columns: [
    { key: 'name', label: 'Dispositivo', render: x => `<span class="table-name">${H.tile(x.platform in { android: 1, ios: 1 } ? 'key' : 'monitor', 'info', 'sm')}<span><strong>${esc(x.name)}</strong><small>${esc(VIGIL_PLATFORM[x.platform] || x.platform)}${x.parent ? ` · autorizado por ${esc(byId[x.parent]?.name || 'telemóvel')}` : ' · código QR'}</small></span></span>` },
    { key: 'role', label: 'Acesso', render: x => badge(...(VIGIL_ROLE[x.role] || ['mute', x.role])) },
    { key: 'created', label: 'Emparelhado', render: x => fmt.ago(x.created) },
    { key: 'last_seen', label: 'Último contacto', render: x => x.last_seen ? `${fmt.ago(x.last_seen)}<small class="mono">${esc(x.last_ip || '')}</small>` : '<span class="muted">nunca</span>' },
    { label: '', sort: false, align: 'right', render: x => `<button class="icon-button danger" data-action="vigil-revoke" data-id="${esc(x.id)}" data-name="${esc(x.name)}" aria-label="Revogar ${esc(x.name)}">${icon('trash')}</button>` },
  ] }) : `<div class="panel-body">${H.empty('Nenhum dispositivo', 'Emparelha um telemóvel para começar.', 'key')}</div>`;
  return intro + (d.reach ? vigilReachCard(d.reach) : '') + waiting + tunnel + machine + `<section class="panel"><div class="panel-head"><div><h2>Dispositivos ligados</h2><p>Revogar um telemóvel revoga também os computadores que ele autorizou. Cada ação da Vigil fica na Auditoria.</p></div></div>${table}</section>`
    + `<section class="panel pad stack"><h2>Como fica protegido</h2><div class="kv-list">`
    + `<div><span>Código QR</span><strong>Uso único, válido 2 minutos. Só aparece a um administrador com verificação em dois passos ativa, depois de confirmar a palavra-passe e o código, e nunca numa sessão aberta pela própria Vigil.</strong></div>`
    + `<div><span>Chaves</span><strong>Cada dispositivo tem a sua chave Ed25519 guardada no cofre do próprio aparelho; o painel só guarda a chave pública.</strong></div>`
    + `<div><span>Pedidos</span><strong>Assinados, com hora e um número de uso único: um pedido copiado não pode ser repetido.</strong></div>`
    + `<div><span>Confirmação</span><strong>Nenhum dispositivo entra sem aprovares aqui o código de 6 dígitos, e só o administrador que gerou o código o pode aprovar.</strong></div></div></section>`;
};

function vigilPairDialog(offer) {
  let timer = null, stopped = false, decided = false;
  const left = () => Math.max(0, Math.round(offer.expires - Date.now() / 1000));
  const desktop = offer.target === 'desktop';
  const show = desktop
    ? `<p class="muted">Na aplicação Vigil do computador escolhe <strong>Adicionar com código</strong> e cola este código. Não o envies por mensagem nem email: quem o tiver pode pedir acesso (que ainda tens de aprovar aqui).</p>`
      + `<div class="vigil-code"><code class="mono" id="vigil-code">${esc(offer.uri)}</code><button type="button" class="button sm" data-vigil-copy>${icon('copy')}Copiar</button></div>`
    : `<p class="muted">Na aplicação Vigil do telemóvel escolhe <strong>Adicionar servidor</strong> e aponta a câmara a este código.</p>`
      + `<div class="totp-qr"><img src="${esc(offer.qr)}" alt="Código QR de emparelhamento da Vigil" width="248" height="248"></div>`;
  const h = UI.dialog({
    title: desktop ? 'Emparelhar computador' : 'Emparelhar telemóvel', icon: desktop ? 'monitor' : 'key', size: 'sm', onClose: () => { stopped = true; clearTimeout(timer); App.rerender(); },
    body: show + `<p class="muted center" id="vigil-left">Válido durante ${left()} s · uso único</p><p class="muted center"><small>Endereço: <span class="mono">${esc(offer.url)}</span></small></p>`,
  });
  h.el.addEventListener('click', async e => {
    if (!e.target.closest('[data-vigil-copy]')) return;
    try { await navigator.clipboard.writeText(offer.uri); UI.toast('Código copiado. Cola-o na aplicação Vigil do computador.', { type: 'success' }); }
    catch { const c = $('#vigil-code', h.el); if (c) { const r = document.createRange(); r.selectNodeContents(c); const s = getSelection(); s.removeAllRanges(); s.addRange(r); } UI.toast('Seleciona e copia o código (Ctrl+C).', { type: 'info' }); }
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
          + `<p class="muted">Confirma que ${desktop ? 'a aplicação no computador' : 'o telemóvel'} mostra exatamente este código. Se for diferente, recusa: alguém pode estar a intercetar a ligação.</p>`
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

// Primeiro passo: já tens a Vigil no telemóvel? Se não, instala-a daqui (APK por código QR, Windows e macOS por link).
function vigilStartDialog() {
  const h = UI.dialog({
    title: 'Emparelhar a aplicação Vigil', icon: 'key', size: 'sm',
    body: `<p class="muted">Normalmente o servidor junta-se à Vigil pelo telemóvel, a ler um código QR. Já tens a aplicação instalada no telemóvel?</p>`
      + `<p class="muted"><small>Sem telemóvel? O computador também pode ser emparelhado com um código para copiar e colar na aplicação.</small></p>`,
    footer: `<button type="button" class="button" data-vigil-start="install">${icon('download')}Ainda não, instalar</button><button type="button" class="button" data-vigil-start="desktop">${icon('monitor')}Computador sem telemóvel</button><button type="button" class="button primary" data-vigil-start="pair">${icon('check')}Sim, continuar</button>`,
  });
  h.el.addEventListener('click', e => {
    const b = e.target.closest('[data-vigil-start]'); if (!b) return;
    h.close();
    const go = b.dataset.vigilStart;
    setTimeout(() => (go === 'pair' ? vigilPairForm('phone') : go === 'desktop' ? vigilPairForm('desktop') : vigilInstallDialog()), 150);
  });
}

async function vigilInstallDialog() {
  const h = UI.dialog({ title: 'Instalar a Vigil', icon: 'download', body: H.skeleton() });
  let a;
  try { a = await api('/vigil/app', { force: true }); }
  catch (err) { h.setBody(H.notice(esc(err.message), 'danger')); return; }
  const size = x => x?.size ? ` · ${fmt.bytes(x.size)}` : '';
  const none = `<p class="muted">Ainda não há versão publicada. Acompanha em <a href="${esc(a.page)}" target="_blank" rel="noopener">${esc(a.page.replace('https://', ''))}</a>.</p>`;
  const android = a.assets.android
    ? `<div class="vigil-install-qr"><img src="${esc(a.android_qr)}" alt="Código QR para descarregar a Vigil para Android" width="180" height="180"><div><strong>Android</strong><p class="muted">Aponta a câmara do telemóvel a este código para descarregar o APK${size(a.assets.android)}.</p>`
      + `<ol class="muted vigil-steps"><li>Abre o ficheiro descarregado.</li><li>Se o Android pedir, permite <em>Instalar apps desconhecidas</em> para o navegador.</li><li>Abre a Vigil e volta aqui para gerar o código QR.</li></ol></div></div>`
    : none;
  const desktop = ['windows', 'macos'].map(p => {
    const x = a.assets[p], name = p === 'windows' ? 'Windows' : 'macOS';
    const hint = p === 'windows' ? 'O Windows pode mostrar «O Windows protegeu o computador»: escolhe Mais informações → Executar mesmo assim (protótipo sem certificado).'
      : 'Arrasta a Vigil para Aplicações. Na primeira vez, abre com clique direito → Abrir (protótipo sem certificado da Apple).';
    return x ? `<div class="row wrap"><div class="grow2"><strong>${name}</strong><br><small class="muted">${hint}</small></div><a class="button sm" href="${esc(x.url)}" rel="noopener">${icon('download')}Descarregar${esc(size(x))}</a></div>` : '';
  }).join('');
  h.setBody(`${a.version ? `<p class="muted">Versão ${esc(a.version)} · descarregada diretamente do <a href="${esc(a.repository)}" target="_blank" rel="noopener">repositório da Vigil</a>. A aplicação só confia em atualizações assinadas.</p>` : ''}`
    + `<section class="stack vigil-install"><h3>Telemóvel</h3>${android}<div class="row wrap"><div class="grow2"><strong>iPhone</strong><br><small class="muted">Chega numa segunda fase, pela App Store.</small></div>${badge('mute', 'Brevemente')}</div></section>`
    + (desktop ? `<section class="stack vigil-install"><h3>Computador</h3>${desktop}<small class="muted">O computador recebe os servidores pelo telemóvel depois de emparelhado.</small></section>` : '')
    + (a.error ? H.notice('Não foi possível confirmar a versão no GitHub agora: ' + esc(a.error), 'warning') : ''));
  h.setFooter(`<button type="button" class="button" data-vigil-back>Fechar</button><button type="button" class="button primary" data-vigil-next>${icon('check')}Já instalei, continuar</button>`);
  $('[data-vigil-back]', h.el).onclick = () => h.close();
  $('[data-vigil-next]', h.el).onclick = () => { h.close(); setTimeout(vigilPairForm, 150); };
}

function vigilPairForm(target = 'phone') {
  ACTIONS['vigil-pair-form']({ dataset: { target } });
}

Object.assign(ACTIONS, {
  'vigil-pair': () => vigilStartDialog(),
  'vigil-install': () => vigilInstallDialog(),
  'vigil-pair-form': async el => {
    const desktop = el?.dataset?.target === 'desktop', what = desktop ? 'computador' : 'telemóvel';
    if (VIGIL_REACH && !VIGIL_REACH.url) {
      UI.dialog({ title: 'Falta o endereço da aplicação', icon: 'globe', size: 'sm', body: H.notice(`O ${what} não alcança este painel, que só abre pelo túnel SSH. Em <strong>Definições → Aplicação Vigil → Como a aplicação chega a este painel</strong>, cria primeiro o endereço da aplicação.`, 'warning') });
      return;
    }
    // O código de 6 dígitos fica no fim: ao escrevê-lo o formulário envia-se sozinho, com tudo o resto já escolhido.
    const fields = [
      { name: 'password', label: 'A tua palavra-passe', type: 'password', required: true, wide: true, autocomplete: 'current-password' },
      { name: 'role', label: 'Acesso do dispositivo', type: 'choice', wide: true, options: [
        { value: 'operator', label: 'Operador', description: 'Vê o estado, as métricas e os alertas e abre o painel.' },
        { value: 'admin', label: 'Administrador', description: desktop ? 'Também abre túneis temporários.' : 'Também abre túneis temporários e autoriza computadores.' }] },
      { name: 'otp', label: 'Código da aplicação de autenticação', required: true, mono: true, maxlength: 6, pattern: '[0-9]{6}', patternMessage: 'Seis dígitos.', autocomplete: 'one-time-code', wide: true },
    ];
    UI.form({
      title: `Emparelhar ${what}`, icon: desktop ? 'monitor' : 'key', submitLabel: desktop ? 'Gerar código' : 'Gerar código QR', values: { role: 'operator' },
      intro: `<p class="muted">Por segurança, confirma a tua palavra-passe e o código de 6 dígitos antes de gerar o código${desktop ? ' para colar na aplicação do computador' : ' QR'}.${VIGIL_REACH?.url ? ` A aplicação vai ligar-se a <span class="mono">${esc(VIGIL_REACH.url)}</span>.` : ''}</p>`,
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
  'vigil-revoke': el => operation({ title: 'Revogar ' + el.dataset.name, danger: true, icon: 'trash', confirmLabel: 'Revogar', message: `<strong>${esc(el.dataset.name)}</strong> deixa de ter acesso a este painel. Os computadores que ele autorizou também perdem o acesso.`, request: () => api('/vigil/devices/' + encodeURIComponent(el.dataset.id), { method: 'DELETE' }), success: 'Dispositivo revogado.' }),
  'vigil-tunnel-close': () => operation({ title: 'Fechar túnel', icon: 'lock', confirmLabel: 'Fechar', message: 'O endereço temporário deixa de funcionar de imediato.', request: () => api('/vigil/tunnel', { method: 'DELETE' }), success: 'Túnel fechado.' }),
  'vigil-address-create': async el => {
    const zone = $('[data-vigil-zone]')?.value; if (!zone) return;
    el.disabled = true;
    try { const r = await post('/vigil/address', { zone }); UI.toast(`Endereço da aplicação criado: ${r.url}`, { type: 'success' }); }
    catch (e) { UI.toast(e.message, { type: 'error' }); }
    finally { el.disabled = false; App.rerender(); }
  },
  'vigil-address-remove': () => operation({ title: 'Retirar o endereço da aplicação', danger: true, icon: 'trash', confirmLabel: 'Retirar', message: 'Os dispositivos emparelhados por este endereço deixam de chegar ao painel até criares um endereço novo e os emparelhares outra vez.', request: () => api('/vigil/address', { method: 'DELETE' }), success: 'Endereço retirado.' }),
});

// Tipo de máquina mostrado na Vigil: grava logo ao escolher («» volta à deteção automática).
document.addEventListener('change', async e => {
  const sel = e.target.closest?.('[data-vigil-hw]'); if (!sel) return;
  sel.disabled = true;
  try { await post('/vigil/hardware', { kind: sel.value }); UI.toast('A Vigil passa a mostrar este servidor assim.', { type: 'success' }); }
  catch (err) { UI.toast(err.message, { type: 'error' }); App.rerender(); }
  finally { sel.disabled = false; }
});
