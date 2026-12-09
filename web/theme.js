/* XDC Keel - (c) 2026 X Delta Core - XDC-SIG:897073dbd4c1a4df - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server */
// Applied before first paint so there is no theme flash.
// Themes: azul (default), indigo, esmeralda, ambar, rubi, claro, custom (accent in xdc-accent, background in xdc-mode).
window.XdcTheme = (() => {
  const root = document.documentElement, system = matchMedia('(prefers-color-scheme: light)');
  const rgb = h => { const n = parseInt(h.slice(1), 16); return [n >> 16, n >> 8 & 255, n & 255]; };
  const hex = c => '#' + c.map(v => Math.round(v).toString(16).padStart(2, '0')).join('');
  const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
  const contrast = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
  /** A mesma cor, aproximada do preto ou do branco só o necessário para se ler sobre o fundo. */
  const readable = (color, background, target) => {
    let c = rgb(color); const bg = rgb(background);
    for (let i = 0; i < 24 && contrast(c, bg) < 4.5; i++) c = c.map((v, k) => v + (target[k] - v) * .1);
    return hex(c);
  };
  const stored = (k, fallback) => { try { return localStorage.getItem(k) || fallback; } catch { return fallback; } };
  // 0.9 · a aparência (claro, escuro, automático) vale para todas as cores, não só para a personalizada. Novas instalações abrem em
  // «Automático» (segue o sistema); quem já usava o painel fica como estava (escuro), até mudar em Definições → Aparência.
  if (!stored('xdc-theme', '') && !stored('xdc-mode', '')) { try { localStorage.setItem('xdc-mode', 'auto'); } catch { } }
  const ACCENTS = { azul: '#3d7bff', indigo: '#7c6cff', esmeralda: '#10b981', ambar: '#f5a524', rubi: '#f43f5e' };
  const mode = () => { const m = stored('xdc-mode', 'dark'); return ['dark', 'light', 'auto'].includes(m) ? m : 'dark'; };
  const isLight = theme => theme === 'claro' || mode() === 'light' || (mode() === 'auto' && system.matches);
  function apply(theme, accent) {
    root.classList.remove(...[...root.classList].filter(c => c.startsWith('t-')));
    root.classList.add('t-' + theme);
    for (const p of ['--acc', '--acc-ink', '--acc2']) root.style.removeProperty(p);
    const light = isLight(theme);
    const keelDefault = root.dataset.brand === 'keel' && !root.hasAttribute('data-custom-brand-logo') && !stored('xdc-theme', '');
    if (light && ACCENTS[theme]) { accent = ACCENTS[theme]; }        // cor do tema sobre fundo claro: o mesmo caminho da personalizada
    if (keelDefault) accent = light ? '#80622a' : '#ddba72';
    if (keelDefault || theme === 'custom' || (light && ACCENTS[theme])) {
      if (light) root.classList.add('t-claro');
      if (/^#[0-9a-f]{6}$/i.test(accent || '')) {
        root.style.setProperty('--acc', accent);
        root.style.setProperty('--acc-ink', lum(rgb(accent)) > .36 ? '#0b0c0f' : '#ffffff');
        root.style.setProperty('--acc2', light ? readable(accent, '#ffffff', [0, 0, 0]) : readable(accent, '#16181e', [255, 255, 255]));
      }
    }
    document.querySelector('meta[name=theme-color]')?.setAttribute('content', light ? '#f2f4f7' : '#0b0c0f');
  }
  const legacy = { dark: 'azul', light: 'claro', system: 'azul', vermelho: 'rubi', roxo: 'indigo', verde: 'esmeralda', limao: 'ambar' };
  let theme = stored('xdc-theme', 'azul');
  theme = legacy[theme] || theme;
  if (!['azul', 'indigo', 'esmeralda', 'ambar', 'rubi', 'claro', 'custom'].includes(theme)) theme = 'azul';
  if (stored('xdc-theme', '')) { try { localStorage.setItem('xdc-theme', theme); } catch { } }
  if (stored('xdc-side', '') === 'pinned') root.classList.add('side-pinned');   // barra lateral fixada
  // modo leve: escolhido pelo utilizador ou, em «automático», ligado em máquinas com pouco processador ou memória
  const effects = () => stored('xdc-fx', 'auto'), weak = () => (navigator.hardwareConcurrency || 8) <= 2 || (navigator.deviceMemory || 8) <= 2;
  const setEffects = v => { try { localStorage.setItem('xdc-fx', v); } catch { } root.classList.toggle('lite', v === 'lite' || (v === 'auto' && weak())); };
  setEffects(effects());
  apply(theme, stored('xdc-accent', '#ff4fa3'));
  system.addEventListener?.('change', () => { if (mode() === 'auto') apply(stored('xdc-theme', 'azul'), stored('xdc-accent', '#ff4fa3')); });
  return { apply, mode, isLight, effects, setEffects };
})();
