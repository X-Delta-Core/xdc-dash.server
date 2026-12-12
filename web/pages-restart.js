/* XDC Keel - (c) 2026 X Delta Core - XDC-SIG:4156b30508c4f267 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server */
/* 0.9.3 · Reinício e manutenção: porquê há reinício pendente, agenda segura, utilizadores ativos e relatório pós-arranque.
   Carrega depois de pages-system.js (SETTINGS, SettingsTabs, setCard, setRow) e de console.js (Power). */
(() => {
  if (typeof SETTINGS === 'undefined' || typeof SettingsTabs === 'undefined') return;
  SETTINGS.push(['reinicio', 'Reinício e manutenção', 'power']);
  SETTINGS_GROUPS.find(g => g[0] === 'Sistema')?.[1].splice(1, 0, 'reinicio');
  SETTINGS_ABOUT.reinicio = ['Porque há reinício pendente, agenda segura e verificação depois do arranque.', 'orange'];

  const DAYS = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo'];
  const KIND = { kernel: 'Kernel', libc: 'libc', systemd: 'systemd', openssl: 'OpenSSL', firmware: 'Firmware', other: 'Outro' };
  const sel = (name, list, cur) => `<select name="${name}" aria-label="${name}">${list.map(([v, l]) => `<option value="${v}" ${String(v) === String(cur) ? 'selected' : ''}>${l}</option>`).join('')}</select>`;
  const uptime = r => r.uptime_days >= 1 ? `${r.uptime_days} dias ligado` : 'ligado há menos de um dia';

  const reasonHtml = r => {
    if (!r.required) return H.notice(`Não há reinício pendente (${uptime(r)}).`, 'success');
    const pk = r.packages.length ? `<ul class="plain">${r.packages.map(p => `<li><strong>${esc(p.name)}</strong> · ${badge(p.kind === 'other' ? 'info' : 'warning', KIND[p.kind] || p.kind)} ${esc(p.reason)}</li>`).join('')}</ul>` : '<p class="muted">O sistema não indicou os pacotes.</p>';
    const svc = r.services && r.services.length ? `<p>Serviços que podem ser reiniciados em vez do servidor: <strong>${r.services.map(esc).join(', ')}</strong></p>` : '';
    return H.notice(`<strong>Reinício pendente</strong> · ${uptime(r)}${r.kernel_new ? ` · kernel ${esc(r.kernel_running)} → ${esc(r.kernel_new)}` : ''}<br>${esc(r.advice)}`, r.full_needed ? 'warning' : 'info') + pk + svc;
  };
  const activityHtml = a => {
    if (!a.visitors && !a.acting) return `<p class="muted">Ninguém ligado nos últimos ${a.minutes} minutos.</p>`;
    const rows = a.sites.map(s => `<li><strong>${esc(s.name)}</strong> · ${s.visitors} visitante(s)${s.actions.map(x => ` · ${x.critical ? '⚠ ' : ''}${x.people} ${esc(x.label)}`).join('')}</li>`).join('');
    return `<p><strong>${a.visitors}</strong> utilizador(es) ligado(s) · <strong>${a.acting}</strong> a realizar ações (${a.critical} em ações críticas)</p><ul class="plain">${rows}</ul>`;
  };
  const reportHtml = rep => !rep ? '' : setCard('Último relatório pós-reinício', [
    setRow('Correu bem', '', esc((rep.ok || []).join(', ') || '—')), setRow('Recuperado automaticamente', '', esc((rep.recovered || []).join(', ') || '—')),
    setRow('Falhou', '', esc((rep.failed || []).join(', ') || '—')),
  ]);

  SettingsTabs.reinicio = async () => {
    const s = await api('/restart', { force: true }), c = s.config;
    const form = `<form id="restart-form" class="stack">` + setCard('Agenda', [
      setRow('Reinício agendado', 'Só reinicia se houver motivo. Faz backup completo antes e adia se houver compras, pagamentos ou logins em curso.', sel('mode', [['off', 'Desligado'], ['weekly', 'Semanal'], ['biweekly', 'Quinzenal'], ['monthly', 'Mensal']], c.mode)),
      setRow('Dia da semana', 'Semanal e quinzenal.', sel('weekday', DAYS.map((d, i) => [i, d]), c.weekday)),
      setRow('Dia do mês', 'Mensal (1 a 28).', `<input name="monthday" type="number" min="1" max="28" value="${c.monthday}" aria-label="Dia do mês">`),
      setRow('Hora de início', '', `<input name="at" type="time" value="${esc(c.at)}" aria-label="Hora de início">`),
      setRow('Janela de baixo tráfego', 'Horas a partir da hora de início em que pode arrancar.', `<input name="window_hours" type="number" min="1" max="12" value="${c.window_hours}" aria-label="Janela em horas">`),
      setRow('Só se for necessário', 'Reinicia apenas com reinício pendente ou uptime acima do limite.', switchBtn(c.only_if_needed, 'restart-needed', 'aria-label="Só se for necessário"')),
      setRow('Limite de uptime (dias)', 'Sem reinício pendente, reinicia quando passar este valor.', `<input name="min_uptime_days" type="number" min="1" max="365" value="${c.min_uptime_days}" aria-label="Limite de uptime">`),
      setRow('Espera máxima (minutos)', 'Depois disto desiste desta janela e tenta na seguinte.', `<input name="max_wait_minutes" type="number" min="10" max="1440" value="${c.max_wait_minutes}" aria-label="Espera máxima">`),
      setRow('Tempo de drenagem (s)', 'Espera pelos pedidos em curso antes de reiniciar.', `<input name="drain_seconds" type="number" min="0" max="300" value="${c.drain_seconds}" aria-label="Drenagem">`),
    ], H.btn('Guardar', 'restart-save', 'check', 'primary'), s.note ? esc(s.note) : '') + '</form>';
    return setCard('Estado', [`<div class="set-block">${reasonHtml(s.reasons)}</div>`], H.btn('Reiniciar agora…', 'power-open', 'power', 'primary') + (s.reasons.services ? H.btn('Reiniciar só os serviços', 'restart-services', 'refresh') : ''))
      + setCard('Utilizadores ligados agora', [`<div class="set-block">${activityHtml(s.activity)}</div>`])
      + form + reportHtml(s.report)
      + setCard('Menos reinícios', [`<div class="set-block"><p>${s.reasons.livepatch ? 'O Livepatch está instalado: corrige falhas do kernel sem reiniciar.' : 'Ubuntu: ativa o Livepatch (<code>sudo pro attach</code> / <code>canonical-livepatch enable</code>) para aplicar correções do kernel sem reiniciar.'}</p><p>Mantém <code>Unattended-Upgrade::Automatic-Reboot "false"</code> em <code>/etc/apt/apt.conf.d/50unattended-upgrades</code>: o painel decide quando reiniciar, com backup e sem cortar clientes.</p></div>`]);
  };

  Object.assign(ACTIONS, {
    'restart-needed': () => { const b = $('[data-action="restart-needed"]'); if (b) { const on = b.getAttribute('aria-checked') !== 'true'; b.setAttribute('aria-checked', on); b.classList.toggle('on', on); } },
    'restart-save': async () => {
      const f = $('#restart-form').elements, on = $('[data-action="restart-needed"]')?.getAttribute('aria-checked') === 'true';
      await post('/restart/config', { mode: f.mode.value, weekday: +f.weekday.value, monthday: +f.monthday.value, at: f.at.value, window_hours: +f.window_hours.value, min_uptime_days: +f.min_uptime_days.value, only_if_needed: on, max_wait_minutes: +f.max_wait_minutes.value, drain_seconds: +f.drain_seconds.value });
      UI.toast('Agenda de reinício guardada.', { type: 'success' });
    },
    'restart-services': async () => { try { await post('/restart/services', {}); UI.toast('Serviços afetados reiniciados.', { type: 'success' }); App.rerender(); } catch (e) { UI.toast(e.message, { type: 'error' }); } },
  });

  if (typeof Power === 'undefined') return;
  /* diálogo de reinício: motivo, utilizadores ativos e confirmação extra para ações críticas */
  Power.open = async function () {
    const state = await api('/power', { force: true }).catch(() => ({ supported: false }));
    if (state.pending) {
      if (await UI.confirm({ title: 'Reinício agendado', message: 'O servidor vai reiniciar dentro de instantes. Queres cancelar?', icon: 'power', confirmLabel: 'Cancelar o reinício', action: () => post('/power', { action: 'cancel', password: '-' }) })) UI.toast('Reinício cancelado.', { type: 'success' });
      return;
    }
    const s = await api('/restart', { force: true }).catch(() => null);
    const act = s?.activity, crit = act?.critical > 0;
    const info = s ? `${reasonHtml(s.reasons)}<p class="muted">Antes de reiniciar o painel faz um backup completo (se falhar, não reinicia) e espera pelos pedidos em curso.</p>${activityHtml(act)}` : '';
    const fields = [
      { name: 'action', label: 'O que fazer', type: 'choice', wide: true, options: [{ value: 'reboot', label: 'Reiniciar (seguro)', description: 'Backup, drenar e reiniciar' }, { value: 'poweroff', label: 'Desligar', description: 'Fica desligado' }] },
      ...(crit ? [{ name: 'force', label: `Há ${act.critical} pessoa(s) em ações críticas (login, compra, pagamento). Reiniciar mesmo assim?`, type: 'choice', wide: true, options: [{ value: 'no', label: 'Não, esperar' }, { value: 'yes', label: 'Sim, reiniciar mesmo assim' }] }] : []),
      { name: 'password', label: 'Confirma a tua palavra-passe', type: 'password', required: true, wide: true, autocomplete: 'current-password' },
      { name: 'otp', label: 'Código 2FA (se tiveres ativo)', wide: true, mono: true, placeholder: '123456' },
    ];
    UI.form({
      title: 'Reiniciar ou desligar o servidor', icon: 'power', submitLabel: 'Continuar',
      intro: H.notice('Os sites ficam indisponíveis durante o reinício (normalmente 1 a 3 minutos); o Nginx mostra a página de manutenção enquanto volta. Se desligares, só voltas a ligar no fornecedor ou fisicamente.', 'warning') + info,
      values: { action: 'reboot', force: 'no' }, fields,
      async onSubmit(v) {
        if (v.action === 'reboot' && crit && v.force !== 'yes') throw new Error('Há ações críticas em curso: escolhe «Sim, reiniciar mesmo assim» ou espera.');
        const r = await post('/power', { action: v.action, password: v.password, otp: v.otp || '', force: v.force === 'yes' });
        if (r.safe) Power.safeWait(); else Power.wait(v.action);
      },
    });
  };
  /* acompanha o backup e a drenagem; quando o servidor está a reiniciar passa ao ecrã de espera normal */
  Power.safeWait = function () {
    const o = document.createElement('div'); o.className = 'power-overlay'; o.setAttribute('role', 'alertdialog');
    o.innerHTML = `<div class="power-card">${icon('power')}<h2>A preparar o reinício…</h2><p class="muted" id="power-msg">A fazer backup completo.</p><div class="spinner"></div></div>`;
    document.body.appendChild(o); App.stopLive();
    const labels = { backup: 'A fazer backup completo…', drain: 'A esperar pelos pedidos em curso…' };
    const poll = async () => {
      try {
        const s = await api('/restart', { force: true });
        if (s.phase === 'failed') { setText('#power-msg', s.error || 'O backup falhou: o servidor não foi reiniciado.'); o.querySelector('.spinner')?.remove(); o.insertAdjacentHTML('beforeend', '<button class="button primary" id="power-close">Fechar</button>'); $('#power-close').onclick = () => { o.remove(); App.startLive(); }; return; }
        if (s.phase === 'rebooting') { o.remove(); Power.wait('reboot'); return; }
        setText('#power-msg', labels[s.phase] || 'A preparar…');
      } catch { /* o servidor pode já estar a desligar */ }
      setTimeout(poll, 2500);
    };
    setTimeout(poll, 2000);
  };
})();
