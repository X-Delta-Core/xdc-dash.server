/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:897073dbd4c1a4df - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
// Applied before first paint so there is no theme flash.
// Themes: azul (default), indigo, esmeralda, ambar, rubi, claro, custom (accent in xdc-accent).
(() => {
  const legacy = { dark: 'azul', light: 'claro', system: 'azul', vermelho: 'rubi', roxo: 'indigo', verde: 'esmeralda', limao: 'ambar' };
  let theme = localStorage.getItem('xdc-theme') || 'azul';
  theme = legacy[theme] || theme;
  const valid = ['azul', 'indigo', 'esmeralda', 'ambar', 'rubi', 'claro', 'custom'];
  if (!valid.includes(theme)) theme = 'azul';
  localStorage.setItem('xdc-theme', theme);
  const root = document.documentElement;
  root.classList.add('t-' + theme);
  if (localStorage.getItem('xdc-side') === 'pinned') root.classList.add('side-pinned');   // barra lateral fixada
  const accent = localStorage.getItem('xdc-accent');
  if (theme === 'custom' && /^#[0-9a-f]{6}$/i.test(accent || '')) {
    const n = parseInt(accent.slice(1), 16);
    const light = (0.299 * (n >> 16) + 0.587 * (n >> 8 & 255) + 0.114 * (n & 255)) / 255 > 0.6;
    root.style.setProperty('--acc', accent);
    root.style.setProperty('--acc-ink', light ? '#0b0c0f' : '#ffffff');
  }
})();
