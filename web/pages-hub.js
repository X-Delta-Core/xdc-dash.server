/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:f9489acdc1aa48ba - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* 0.9 · menu novo: «Monitorização» e «Backups» deixam de estar escondidos em Definições e no Servidor.
   Monitorização junta disponibilidade (monitores), alertas e canais, logs do sistema e operações do painel; Backups é a página
   que antes estava em Definições → Backups. As secções continuam a ser as mesmas (o mesmo código e as mesmas ações), só mudam de
   sítio. Os endereços antigos (#settings/backups, #settings/alertas, #settings/logs, #settings/tarefas, #server/uptime) continuam a
   funcionar: o router troca-os pelos novos sem deixar rasto no histórico. */

const MONITORING_TABS = [['visitas', 'Visitas', 'users'], ['disponibilidade', 'Disponibilidade', 'activity'], ['alertas', 'Alertas e canais', 'bell'], ['logs', 'Logs do sistema', 'terminal'], ['operacoes', 'Operações e tarefas', 'clock']];
const MONITORING_INTRO = {
  visitas: 'Quem visita os teus sites, de onde vem e o que vê: todos os sites juntos ou um a um, de 24 horas a todo o tempo.',
  disponibilidade: 'Se cada site e serviço responde, quanto demora e quando falhou.',
  alertas: 'Para onde vão os avisos quando algo falha e quando volta ao normal.',
  logs: 'O que os serviços do servidor escrevem nos registos, com pesquisa.',
  operacoes: 'O que o painel fez: publicações, backups, tarefas agendadas e quem as pediu.',
};

/** Endereço antigo → novo (ou null). Também serve aos contadores da barra lateral, para os avisos contarem na página certa. */
const MOVED = { 'settings/backups': 'backups', 'settings/alertas': 'monitoring/alertas', 'settings/logs': 'monitoring/logs', 'settings/tarefas': 'monitoring/operacoes', 'server/uptime': 'monitoring/disponibilidade' };
const movedRoute = raw => { const [path, query] = String(raw || '').replace(/^#/, '').split('?'); const to = MOVED[path]; return to ? to + (query ? '?' + query : '') : null; };

Pages.monitoring = {
  title: 'Monitorização',
  async render(ctx) {
    const tab = MONITORING_TABS.some(t => t[0] === ctx.id) ? ctx.id : 'visitas';
    ctx.state = { ...ctx.state, tab, sec: tab === 'operacoes' ? 'tarefas' : tab };
    let body;
    try {
      if (tab === 'visitas') body = await Visits.render(ctx);
      else if (tab === 'disponibilidade') { ctx.state.extra = await ServerLoad.uptime(); body = ServerTabs.uptime(null, null, ctx.state); }
      else body = await SettingsTabs[ctx.state.sec](ctx);
    } catch (e) { body = H.notice(esc(e.message), 'danger'); }
    return `<div class="page-head"><div><h1>Monitorização</h1><p>${MONITORING_INTRO[tab]}</p></div></div>`
      + `<div class="tabs monitoring-tabs" role="tablist">${MONITORING_TABS.map(([id, l, i]) => `<a href="#monitoring/${id}" role="tab" class="${id === tab ? 'active' : ''}" aria-selected="${id === tab}">${icon(i)}${l}</a>`).join('')}</div>`
      + `<div class="stack" id="settings-body">${body}</div>`;
  },
  mount(ctx) {
    if (ctx.state.tab === 'visitas') Visits.mount(ctx);
    else if (ctx.state.tab === 'disponibilidade') ctx.every(30000, async () => { if (UI.stack.length || App.paused) return; try { ctx.state.extra = await ServerLoad.uptime(); patchInto($('#settings-body'), ServerTabs.uptime(null, null, ctx.state)); } catch { } });
    else SettingsTabs[ctx.state.sec + 'Mount']?.(ctx);
  },
};

Pages.backups = {
  title: 'Backups',
  async render(ctx) {
    ctx.state = { ...ctx.state, sec: 'backups' };
    let body;
    try { body = await SettingsTabs.backups(ctx); } catch (e) { body = H.notice(esc(e.message), 'danger'); }
    return `<div class="page-head"><div><h1>Backups</h1><p>Cópias do servidor para outro disco e para a nuvem, chave de recuperação, restauro e teste de restauro.</p></div></div>`
      + `<div class="stack settings-body" id="settings-body">${body}</div>`;
  },
  mount(ctx) { SettingsTabs.backupsMount?.(ctx); },
};
