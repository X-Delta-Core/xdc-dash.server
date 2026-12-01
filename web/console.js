/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:53d9e93f70618d10 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* Consola do servidor: terminal completo no navegador (emulador VT100/xterm próprio, sem dependências), navegador de ficheiros
   estilo SFTP e reinício do servidor. A saída chega por Server-Sent Events e a entrada por POST (ver server/terminal.py). */

const VT_ANSI = ['#1b1d23', '#e5534b', '#57ab5a', '#c69026', '#539bf5', '#b083f0', '#39c5cf', '#adbac7', '#636e7b', '#ff938a', '#6bc46d', '#daaa3f', '#6cb6ff', '#dcbdfb', '#56d4dd', '#f0f3f6'];
const vtColor = n => {
  if (typeof n === 'string') return `rgb(${n})`;
  if (n < 16) return VT_ANSI[n];
  if (n < 232) { n -= 16; const v = x => x ? 55 + x * 40 : 0; return `rgb(${v(Math.floor(n / 36))},${v(Math.floor(n / 6) % 6)},${v(n % 6)})`; }
  const g = 8 + (n - 232) * 10; return `rgb(${g},${g},${g})`;
};
const vtEsc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
/* O CSP do painel não permite atributos style: cada combinação de cor/estilo vira uma classe criada por CSSOM. */
const vtSheet = (() => { const sheet = new CSSStyleSheet(); document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet]; return sheet; })();
const vtClass = (() => {
  const cache = new Map();
  return key => {
    if (cache.has(key)) return cache.get(key);
    const [fg, bg, fl] = key.split('|'), f = Number(fl) || 0, parse = v => v === '' ? null : v.includes(',') ? v : Number(v);
    const a = parse(fg), b = parse(bg);
    let fgc = a == null ? null : vtColor(a), bgc = b == null ? null : vtColor(b), css = '';
    if (f & 16) { [fgc, bgc] = [bgc ?? 'var(--vt-bg)', fgc ?? 'var(--vt-fg)']; }
    if (fgc) css += `color:${fgc};`; if (bgc) css += `background:${bgc};`;
    if (f & 1) css += 'font-weight:700;'; if (f & 2) css += 'opacity:.7;'; if (f & 4) css += 'font-style:italic;';
    if (f & 8 || f & 32) css += `text-decoration:${[f & 8 ? 'underline' : '', f & 32 ? 'line-through' : ''].filter(Boolean).join(' ')};`;
    const name = 'vs' + cache.size; try { vtSheet.insertRule(`.${name}{${css}}`, vtSheet.cssRules.length); } catch { }
    cache.set(key, name); return name;
  };
})();
/* ---------- emulador ---------- */
class VT {
  constructor(cols, rows, reply) {
    this.reply = reply; this.history = []; this.dirty = new Set(); this.title = ''; this.onTitle = null; this.bell = null;
    this.cols = cols; this.rows = rows; this.alt = false; this.focused = false;
    this.m = { appCursor: false, wrap: true, cursor: true, bracketed: false };
    this.reset();
  }
  reset() {
    this.grid = Array.from({ length: this.rows }, () => this.blank()); this.cx = 0; this.cy = 0; this.pen = { fg: '', bg: '', fl: 0 };
    this.top = 0; this.bottom = this.rows - 1; this.wrapPending = false; this.saved = null; this.state = 0; this.buf = ''; this.mainGrid = null; this.markAll();
  }
  blank(bg = '') { const s = bg ? `|${bg}|0` : ''; return { c: Array(this.cols).fill(' '), s: Array(this.cols).fill(s) }; }
  markAll() { for (let i = 0; i < this.rows; i++) this.dirty.add(i); this.allDirty = true; }
  key() { return `${this.pen.fg}|${this.pen.bg}|${this.pen.fl}`; }
  resize(cols, rows) {
    if (cols === this.cols && rows === this.rows) return;
    const fix = g => { g.forEach(r => { while (r.c.length < cols) { r.c.push(' '); r.s.push(''); } r.c.length = cols; r.s.length = cols; }); while (g.length < rows) g.push(this.blank()); if (g.length > rows) g.splice(0, g.length - rows).forEach(r => { if (!this.alt) this.history.push(r); }); };
    const oldRows = this.rows; this.cols = cols; this.rows = rows;
    fix(this.grid); if (this.mainGrid) fix(this.mainGrid);
    this.cy = Math.min(this.cy, rows - 1); this.cx = Math.min(this.cx, cols - 1); this.top = 0; this.bottom = rows - 1; this.wrapPending = false; this.markAll();
    if (rows < oldRows) this.cy = Math.max(0, Math.min(rows - 1, this.cy));
  }
  /* --- entrada de texto --- */
  write(text) {
    for (const ch of text) {
      switch (this.state) {
        case 0: this.ground(ch); break;
        case 1: this.escape(ch); break;
        case 2: this.csi(ch); break;
        case 3: if (ch === '\x07') this.osc(); else if (ch === '\x1b') this.state = 5; else this.buf += ch; break;
        case 4: this.state = 0; break;
        case 5: if (ch === '\\') this.osc(); else { this.state = 1; this.escape(ch); } break;
      }
    }
  }
  ground(ch) {
    const code = ch.codePointAt(0);
    if (code === 0x1b) { this.state = 1; return; }
    if (code === 0x0a || code === 0x0b || code === 0x0c) { this.lf(); return; }
    if (code === 0x0d) { this.cx = 0; this.wrapPending = false; return; }
    if (code === 0x08) { this.cx = Math.max(0, this.cx - 1); this.wrapPending = false; return; }
    if (code === 0x09) { this.cx = Math.min(this.cols - 1, (this.cx + 8) & ~7); this.wrapPending = false; return; }
    if (code === 0x07) { this.bell?.(); return; }
    if (code < 0x20 || code === 0x7f || (code >= 0x80 && code < 0xa0)) return;
    if (code >= 0x300 && code <= 0x36f) return; // acentos combinados: ignora
    if (this.wrapPending && this.m.wrap) { this.cx = 0; this.lf(); }
    this.wrapPending = false;
    const row = this.grid[this.cy]; row.c[this.cx] = ch; row.s[this.cx] = this.key() === '||0' ? '' : this.key(); this.dirty.add(this.cy);
    if (this.cx >= this.cols - 1) this.wrapPending = true; else this.cx++;
  }
  lf() { this.wrapPending = false; if (this.cy === this.bottom) this.scrollUp(1); else if (this.cy < this.rows - 1) this.cy++; }
  scrollUp(n) {
    for (let i = 0; i < n; i++) {
      const gone = this.grid.splice(this.top, 1)[0];
      if (!this.alt && this.top === 0 && this.bottom === this.rows - 1) { this.history.push(gone); if (this.history.length > 5000) this.history.shift(); }
      this.grid.splice(this.bottom, 0, this.blank(this.pen.bg));
    }
    this.markAll();
  }
  scrollDown(n) { for (let i = 0; i < n; i++) { this.grid.splice(this.bottom, 1); this.grid.splice(this.top, 0, this.blank(this.pen.bg)); } this.markAll(); }
  escape(ch) {
    this.state = 0;
    switch (ch) {
      case '[': this.state = 2; this.buf = ''; break;
      case ']': this.state = 3; this.buf = ''; break;
      case '(': case ')': case '*': case '+': case '#': this.state = 4; break;
      case '7': this.saved = { cx: this.cx, cy: this.cy, pen: { ...this.pen } }; break;
      case '8': if (this.saved) { this.cx = this.saved.cx; this.cy = this.saved.cy; this.pen = { ...this.saved.pen }; } break;
      case 'M': if (this.cy === this.top) this.scrollDown(1); else this.cy = Math.max(0, this.cy - 1); break;
      case 'D': this.lf(); break;
      case 'E': this.cx = 0; this.lf(); break;
      case 'c': this.history = []; this.reset(); break;
      default: break;
    }
  }
  osc() { this.state = 0; const m = /^(\d+);(.*)$/s.exec(this.buf); if (m && (m[1] === '0' || m[1] === '2')) { this.title = m[2]; this.onTitle?.(m[2]); } this.buf = ''; }
  csi(ch) {
    const code = ch.charCodeAt(0);
    if (code >= 0x40 && code <= 0x7e) { this.state = 0; this.doCsi(ch, this.buf); this.buf = ''; } else this.buf += ch;
  }
  doCsi(final, raw) {
    const priv = /^[?<>=]/.test(raw) ? raw[0] : '', body = priv ? raw.slice(1) : raw;
    const p = body.split(/[;:]/).map(x => x === '' ? 0 : parseInt(x, 10) || 0), n = (i, d = 1) => (p[i] > 0 ? p[i] : d);
    const clampX = () => { this.cx = Math.max(0, Math.min(this.cols - 1, this.cx)); this.wrapPending = false; }, clampY = () => { this.cy = Math.max(0, Math.min(this.rows - 1, this.cy)); };
    switch (final) {
      case 'A': this.cy = Math.max(this.top, this.cy - n(0)); this.wrapPending = false; break;
      case 'B': this.cy = Math.min(this.bottom, this.cy + n(0)); this.wrapPending = false; break;
      case 'C': this.cx += n(0); clampX(); break;
      case 'D': this.cx -= n(0); clampX(); break;
      case 'E': this.cy = Math.min(this.rows - 1, this.cy + n(0)); this.cx = 0; this.wrapPending = false; break;
      case 'F': this.cy = Math.max(0, this.cy - n(0)); this.cx = 0; this.wrapPending = false; break;
      case 'G': this.cx = n(0) - 1; clampX(); break;
      case 'H': case 'f': this.cy = n(0) - 1; this.cx = n(1) - 1; clampY(); clampX(); break;
      case 'd': this.cy = n(0) - 1; clampY(); break;
      case 'J': this.eraseDisplay(p[0] || 0); break;
      case 'K': this.eraseLine(p[0] || 0); break;
      case 'L': if (this.cy >= this.top && this.cy <= this.bottom) { for (let i = 0; i < n(0); i++) { this.grid.splice(this.bottom, 1); this.grid.splice(this.cy, 0, this.blank(this.pen.bg)); } this.markAll(); } break;
      case 'M': if (this.cy >= this.top && this.cy <= this.bottom) { for (let i = 0; i < n(0); i++) { this.grid.splice(this.cy, 1); this.grid.splice(this.bottom, 0, this.blank(this.pen.bg)); } this.markAll(); } break;
      case 'P': { const r = this.grid[this.cy], k = Math.min(n(0), this.cols - this.cx); r.c.splice(this.cx, k); r.s.splice(this.cx, k); for (let i = 0; i < k; i++) { r.c.push(' '); r.s.push(''); } this.dirty.add(this.cy); break; }
      case '@': { const r = this.grid[this.cy], k = Math.min(n(0), this.cols - this.cx); for (let i = 0; i < k; i++) { r.c.splice(this.cx, 0, ' '); r.s.splice(this.cx, 0, ''); } r.c.length = this.cols; r.s.length = this.cols; this.dirty.add(this.cy); break; }
      case 'X': { const r = this.grid[this.cy]; for (let i = 0; i < n(0) && this.cx + i < this.cols; i++) { r.c[this.cx + i] = ' '; r.s[this.cx + i] = ''; } this.dirty.add(this.cy); break; }
      case 'S': this.scrollUp(n(0)); break;
      case 'T': this.scrollDown(n(0)); break;
      case 'm': this.sgr(p.length ? p : [0]); break;
      case 'r': this.top = Math.max(0, n(0) - 1); this.bottom = Math.min(this.rows - 1, (p[1] || this.rows) - 1); if (this.top >= this.bottom) { this.top = 0; this.bottom = this.rows - 1; } this.cx = 0; this.cy = 0; this.wrapPending = false; break;
      case 's': this.saved = { cx: this.cx, cy: this.cy, pen: { ...this.pen } }; break;
      case 'u': if (this.saved) { this.cx = this.saved.cx; this.cy = this.saved.cy; } break;
      case 'h': case 'l': this.mode(priv, p, final === 'h'); break;
      case 'n': if (!priv && p[0] === 6) this.reply(`\x1b[${this.cy + 1};${this.cx + 1}R`); else if (!priv && p[0] === 5) this.reply('\x1b[0n'); break;
      case 'c': if (!priv) this.reply('\x1b[?1;2c'); else if (priv === '>') this.reply('\x1b[>0;276;0c'); break;
      default: break;
    }
  }
  mode(priv, params, on) {
    if (priv !== '?') return;
    for (const v of params) {
      if (v === 1) this.m.appCursor = on; else if (v === 7) this.m.wrap = on; else if (v === 25) { this.m.cursor = on; this.dirty.add(this.cy); } else if (v === 2004) this.m.bracketed = on;
      else if (v === 47 || v === 1047 || v === 1049) this.altScreen(on, v === 1049);
    }
  }
  altScreen(on, save) {
    if (on === this.alt) return;
    if (on) { if (save) this.saved = { cx: this.cx, cy: this.cy, pen: { ...this.pen } }; this.mainGrid = this.grid; this.grid = Array.from({ length: this.rows }, () => this.blank()); this.alt = true; this.cx = 0; this.cy = 0; }
    else { this.grid = this.mainGrid || this.grid; this.mainGrid = null; this.alt = false; if (save && this.saved) { this.cx = this.saved.cx; this.cy = this.saved.cy; } }
    this.top = 0; this.bottom = this.rows - 1; this.wrapPending = false; this.markAll(); this.altChanged = true;
  }
  eraseDisplay(mode) {
    const bg = this.pen.bg;
    if (mode === 0) { this.eraseLine(0); for (let y = this.cy + 1; y < this.rows; y++) this.grid[y] = this.blank(bg); }
    else if (mode === 1) { for (let y = 0; y < this.cy; y++) this.grid[y] = this.blank(bg); this.eraseLine(1); }
    else { for (let y = 0; y < this.rows; y++) this.grid[y] = this.blank(bg); if (mode === 3) this.history = []; }
    this.markAll();
  }
  eraseLine(mode) {
    const r = this.grid[this.cy], s = this.pen.bg ? `|${this.pen.bg}|0` : '', [a, b] = mode === 0 ? [this.cx, this.cols] : mode === 1 ? [0, this.cx + 1] : [0, this.cols];
    for (let i = a; i < b; i++) { r.c[i] = ' '; r.s[i] = s; } this.dirty.add(this.cy);
  }
  sgr(params) {
    const pen = this.pen;
    for (let i = 0; i < params.length; i++) {
      const v = params[i];
      if (v === 0) { pen.fg = ''; pen.bg = ''; pen.fl = 0; }
      else if (v === 1) pen.fl |= 1; else if (v === 2) pen.fl |= 2; else if (v === 3) pen.fl |= 4; else if (v === 4) pen.fl |= 8; else if (v === 7) pen.fl |= 16; else if (v === 9) pen.fl |= 32;
      else if (v === 22) pen.fl &= ~3; else if (v === 23) pen.fl &= ~4; else if (v === 24) pen.fl &= ~8; else if (v === 27) pen.fl &= ~16; else if (v === 29) pen.fl &= ~32;
      else if (v >= 30 && v <= 37) pen.fg = String(v - 30); else if (v === 39) pen.fg = '';
      else if (v >= 40 && v <= 47) pen.bg = String(v - 40); else if (v === 49) pen.bg = '';
      else if (v >= 90 && v <= 97) pen.fg = String(v - 90 + 8); else if (v >= 100 && v <= 107) pen.bg = String(v - 100 + 8);
      else if (v === 38 || v === 48) {
        let color = '';
        if (params[i + 1] === 5) { color = String(params[i + 2] ?? 0); i += 2; } else if (params[i + 1] === 2) { color = `${params[i + 2] ?? 0},${params[i + 3] ?? 0},${params[i + 4] ?? 0}`; i += 4; }
        if (v === 38) pen.fg = color; else pen.bg = color;
      }
    }
  }
  /* --- desenho --- */
  rowHtml(row, cursorX = -1) {
    let out = '', i = 0;
    while (i < this.cols) {
      const key = row.s[i], isCur = i === cursorX; let j = i, text = '';
      if (isCur) { text = row.c[i]; j = i + 1; } else { while (j < this.cols && row.s[j] === key && j !== cursorX) text += row.c[j++]; }
      const cls = key ? vtClass(key) : '', e = vtEsc(text);
      out += isCur ? `<span class="vt-cur ${cls}">${e}</span>` : cls ? `<span class="${cls}">${e}</span>` : e;
      i = j;
    }
    return out;
  }
}

/* ---------- componente do terminal (DOM + teclado + rato) ---------- */
class XTerm {
  constructor(host, { send, resize, title }) {
    this.host = host; this.send = send; this.onResize = resize; this.onTitle = title; this.histShown = 0; this.stick = true; this.decoder = new TextDecoder('utf-8');
    host.classList.add('vt'); host.innerHTML = `<div class="vt-scroll"><div class="vt-hist"></div><div class="vt-live"></div></div><textarea class="vt-input" aria-label="Entrada do terminal" autocapitalize="off" autocomplete="off" spellcheck="false"></textarea><span class="vt-measure" aria-hidden="true">XXXXXXXXXX</span><div class="vt-menu" hidden role="menu"></div>`;
    this.scroll = $('.vt-scroll', host); this.histEl = $('.vt-hist', host); this.liveEl = $('.vt-live', host); this.input = $('.vt-input', host); this.menu = $('.vt-menu', host);
    this.vt = new VT(100, 30, s => this.send(s)); this.vt.onTitle = t => this.onTitle?.(t);
    this.rowsEl = []; this.build(); this.bind(); this.fit(true);
    this.ro = new ResizeObserver(() => { clearTimeout(this.fitTimer); this.fitTimer = setTimeout(() => this.fit(), 80); }); this.ro.observe(this.scroll);
  }
  build() {
    this.liveEl.replaceChildren(); this.rowsEl = [];
    for (let i = 0; i < this.vt.rows; i++) { const d = document.createElement('div'); d.className = 'vt-row'; this.liveEl.appendChild(d); this.rowsEl.push(d); }
    this.vt.markAll(); this.draw();
  }
  fit(first) {
    const cw = $('.vt-measure', this.host).getBoundingClientRect().width / 10, w = this.scroll.clientWidth - 24, h = this.scroll.clientHeight;
    if (!cw || w <= 0 || h <= 0) return;
    const cols = Math.max(20, Math.floor(w / cw)), rows = Math.max(5, Math.floor((h - 14) / 19));
    if (cols === this.vt.cols && rows === this.vt.rows && !first) return;
    this.vt.resize(cols, rows); this.build(); this.onResize?.(cols, rows);
  }
  /** Recebe bytes do servidor (Uint8Array). */
  feed(bytes) { this.vt.write(this.decoder.decode(bytes, { stream: true })); this.schedule(); }
  /* requestAnimationFrame para fluidez; o temporizador garante o desenho mesmo com o separador em segundo plano. */
  schedule() {
    if (this.raf) return;
    const run = () => { if (!this.raf) return; cancelAnimationFrame(this.raf); clearTimeout(this.rafTimer); this.raf = 0; this.draw(); };
    this.raf = requestAnimationFrame(run); this.rafTimer = setTimeout(run, 60);
  }
  draw() {
    const vt = this.vt, atBottom = this.scroll.scrollHeight - this.scroll.scrollTop - this.scroll.clientHeight < 40;
    if (vt.altChanged) { vt.altChanged = false; this.histEl.hidden = vt.alt; }
    if (!vt.alt && vt.history.length !== this.histShown) {
      if (vt.history.length < this.histShown) { this.histEl.replaceChildren(); this.histShown = 0; }
      const frag = document.createDocumentFragment();
      for (let i = this.histShown; i < vt.history.length; i++) { const d = document.createElement('div'); d.className = 'vt-row'; d.innerHTML = vt.rowHtml(vt.history[i]); frag.appendChild(d); }
      this.histEl.appendChild(frag); this.histShown = vt.history.length;
      while (this.histEl.childElementCount > 5000) this.histEl.firstElementChild.remove();
    }
    const cur = vt.m.cursor && vt.focused ? vt.cy : -1;
    if (this.lastCursorRow !== undefined && this.lastCursorRow !== vt.cy) vt.dirty.add(this.lastCursorRow);
    vt.dirty.add(vt.cy); this.lastCursorRow = vt.cy;
    for (const y of vt.dirty) { const el = this.rowsEl[y]; if (el) el.innerHTML = vt.rowHtml(vt.grid[y], y === cur ? vt.cx : (vt.m.cursor && y === vt.cy && !vt.focused ? -1 : -1)); }
    vt.dirty.clear();
    if (!vt.focused && vt.m.cursor) { const el = this.rowsEl[vt.cy]; if (el) el.innerHTML = vt.rowHtml(vt.grid[vt.cy], vt.cx).replace('vt-cur', 'vt-cur vt-cur-off'); }
    if (this.stick || atBottom) this.scroll.scrollTop = this.scroll.scrollHeight;
  }
  focus() { this.input.focus({ preventScroll: true }); }
  /* --- teclado --- */
  seq(e) {
    const app = this.vt.m.appCursor, k = e.key, mod = 1 + (e.shiftKey ? 1 : 0) + (e.altKey ? 2 : 0) + (e.ctrlKey ? 4 : 0);
    const arrows = { ArrowUp: 'A', ArrowDown: 'B', ArrowRight: 'C', ArrowLeft: 'D', Home: 'H', End: 'F' };
    if (arrows[k]) return mod > 1 ? `\x1b[1;${mod}${arrows[k]}` : (app && 'ArrowUpArrowDownArrowRightArrowLeftHomeEnd'.includes(k) ? `\x1bO${arrows[k]}` : `\x1b[${arrows[k]}`);
    const tilde = { Insert: 2, Delete: 3, PageUp: 5, PageDown: 6 };
    if (tilde[k]) return mod > 1 ? `\x1b[${tilde[k]};${mod}~` : `\x1b[${tilde[k]}~`;
    const fn = { F1: 'OP', F2: 'OQ', F3: 'OR', F4: 'OS' }; if (fn[k]) return '\x1b' + fn[k];
    const fk = { F5: 15, F6: 17, F7: 18, F8: 19, F9: 20, F10: 21, F11: 23, F12: 24 }; if (fk[k]) return `\x1b[${fk[k]}~`;
    if (k === 'Enter') return '\r'; if (k === 'Backspace') return e.ctrlKey ? '\x08' : '\x7f'; if (k === 'Tab') return e.shiftKey ? '\x1b[Z' : '\t'; if (k === 'Escape') return '\x1b';
    if (e.ctrlKey && !e.metaKey && k.length === 1) {
      const c = k.toLowerCase().charCodeAt(0);
      if (c >= 97 && c <= 122) return String.fromCharCode(c - 96);
      if (k === ' ' || k === '@') return '\x00'; if (k === '[') return '\x1b'; if (k === '\\') return '\x1c'; if (k === ']') return '\x1d'; if (k === '/') return '\x1f';
    }
    if (k.length === 1 && !e.ctrlKey && !e.metaKey) return e.altKey ? '\x1b' + k : k;
    return null;
  }
  bind() {
    const { host, input } = this;
    input.addEventListener('keydown', e => {
      if (e.ctrlKey && e.shiftKey && (e.key === 'C' || e.key === 'c')) { e.preventDefault(); this.copy(); return; }
      if (e.ctrlKey && e.shiftKey && (e.key === 'V' || e.key === 'v')) { e.preventDefault(); this.paste(); return; }
      if (e.shiftKey && e.key === 'Insert') { e.preventDefault(); this.paste(); return; }
      if (e.ctrlKey && !e.shiftKey && (e.key === 'v' || e.key === 'V') && navigator.clipboard?.readText) { e.preventDefault(); this.paste(); return; } // Ctrl+V cola; Ctrl+Shift+C copia
      if (e.shiftKey && (e.key === 'PageUp' || e.key === 'PageDown')) { e.preventDefault(); this.scroll.scrollBy({ top: (e.key === 'PageUp' ? -1 : 1) * this.scroll.clientHeight * .9 }); this.stick = false; return; }
      if (e.isComposing || ['Shift', 'Control', 'Alt', 'Meta', 'CapsLock', 'Dead'].includes(e.key)) return;
      const s = this.seq(e); if (s == null) return;
      e.preventDefault(); this.stick = true; this.send(s);
    });
    input.addEventListener('input', () => { if (input.value) { this.send(input.value); input.value = ''; } }); // teclados móveis e IME
    input.addEventListener('paste', e => { e.preventDefault(); const t = e.clipboardData?.getData('text'); if (t) this.pasteText(t); });
    input.addEventListener('focus', () => { this.vt.focused = true; this.vt.dirty.add(this.vt.cy); this.schedule(); host.classList.add('focus'); });
    input.addEventListener('blur', () => { this.vt.focused = false; this.vt.dirty.add(this.vt.cy); this.schedule(); host.classList.remove('focus'); });
    this.scroll.addEventListener('scroll', () => { this.stick = this.scroll.scrollHeight - this.scroll.scrollTop - this.scroll.clientHeight < 8; });
    this.scroll.addEventListener('mouseup', () => { if (!String(getSelection()).length) this.focus(); });
    this.scroll.addEventListener('mousedown', e => { if (e.button === 0) this.hideMenu(); });
    this.scroll.addEventListener('dblclick', () => { const s = String(getSelection()).trim(); if (s) this.copy(true); });
    host.addEventListener('copy', e => { const s = this.selection(); if (s) { e.clipboardData.setData('text/plain', s); e.preventDefault(); } });
    this.scroll.addEventListener('contextmenu', e => { e.preventDefault(); this.showMenu(e); });
    document.addEventListener('click', e => { if (!this.menu.contains(e.target)) this.hideMenu(); });
    this.menu.addEventListener('click', e => {
      const a = e.target.closest('[data-vt]')?.dataset.vt; if (!a) return; this.hideMenu();
      if (a === 'copy') this.copy(); else if (a === 'paste') this.paste(); else if (a === 'all') { const r = document.createRange(); r.selectNodeContents(this.scroll); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }
      else if (a === 'clear') { this.vt.history = []; this.send('\x0c'); } else if (a === 'bottom') { this.stick = true; this.scroll.scrollTop = this.scroll.scrollHeight; }
      if (a !== 'paste') this.focus();
    });
  }
  selection() { const s = getSelection(); return s && this.scroll.contains(s.anchorNode) ? String(s).replace(/[ \t]+$/gm, '') : ''; }
  async copy(quiet) { const s = this.selection(); if (!s) { if (!quiet) UI.toast('Seleciona texto com o rato para copiar.', { type: 'info', duration: 1800 }); return; } await copyText(s, quiet ? 'Copiado.' : 'Copiado para a área de transferência.'); }
  pasteText(t) { t = t.replace(/\r?\n/g, '\r'); this.stick = true; this.send(this.vt.m.bracketed ? `\x1b[200~${t}\x1b[201~` : t); }
  async paste() {
    try { const t = await navigator.clipboard.readText(); if (t) this.pasteText(t); this.focus(); return; } catch { }
    const h = UI.dialog({ title: 'Colar no terminal', icon: 'copy', body: '<p class="muted">O navegador não deixa ler a área de transferência nesta ligação. Cola aqui o texto (Ctrl+V) e confirma.</p><textarea class="vt-paste mono" rows="6" autofocus aria-label="Texto a colar"></textarea>' });
    h.setFooter('<button class="button" data-close>Cancelar</button><button class="button primary" data-vt-send>Colar</button>');
    $('[data-vt-send]', h.el).onclick = () => { const t = $('.vt-paste', h.el).value; h.close?.(); UI.closeAll(); if (t) this.pasteText(t); this.focus(); };
  }
  showMenu(e) {
    const has = !!this.selection(), r = this.host.getBoundingClientRect();
    this.menu.innerHTML = `<button type="button" data-vt="copy" ${has ? '' : 'disabled'}>${icon('copy')}Copiar<kbd>Ctrl+Shift+C</kbd></button><button type="button" data-vt="paste">${icon('download')}Colar<kbd>Ctrl+V</kbd></button><hr><button type="button" data-vt="all">Selecionar tudo</button><button type="button" data-vt="bottom">Ir para o fim</button><button type="button" data-vt="clear">Limpar ecrã</button>`;
    this.menu.hidden = false; const w = this.menu.offsetWidth, h = this.menu.offsetHeight;
    this.menu.style.left = Math.max(4, Math.min(e.clientX - r.left, r.width - w - 4)) + 'px'; this.menu.style.top = Math.max(4, Math.min(e.clientY - r.top, r.height - h - 4)) + 'px';
  }
  hideMenu() { this.menu.hidden = true; }
  destroy() { this.ro.disconnect(); cancelAnimationFrame(this.raf); }
}

/* ---------- sessões e página ---------- */
const Consola = {
  tabs: [], active: null, view: 'terminal', info: null, folder: '',
  async open({ user, password, otp }) {
    const body = { user, password, otp: otp || '', cols: 100, rows: 30 };
    const r = await post('/terminal/sessions', body);
    const host = document.createElement('div'); host.className = 'vt-host';
    const tab = { id: r.id, user, title: user, host, alive: true, queue: Promise.resolve(), pending: '', timer: 0 };
    tab.send = s => { tab.pending += s; if (!tab.timer) tab.timer = setTimeout(() => Consola.flush(tab), 6); };
    tab.term = new XTerm(host, { send: tab.send, resize: (cols, rows) => { clearTimeout(tab.rz); tab.rz = setTimeout(() => post(`/terminal/sessions/${tab.id}/resize`, { cols, rows }).catch(() => { }), 150); }, title: t => { tab.title = t.slice(0, 40); Consola.drawTabs(); } });
    Consola.tabs.push(tab); Consola.active = tab.id; Consola.connect(tab);
    return tab;
  },
  flush(tab) { const data = tab.pending; tab.pending = ''; tab.timer = 0; if (!data) return; tab.queue = tab.queue.then(() => post(`/terminal/sessions/${tab.id}/input`, { data })).catch(e => { if (/404|encontrada/.test(e.message)) Consola.ended(tab); }); },
  connect(tab) {
    const es = new EventSource(`/api/terminal/sessions/${tab.id}/stream`); tab.es = es;
    es.onmessage = e => { const bin = atob(e.data), bytes = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i); tab.term.feed(bytes); };
    es.addEventListener('exit', () => { es.close(); Consola.ended(tab, true); });
    es.onerror = () => { if (es.readyState === EventSource.CLOSED) Consola.ended(tab); };
  },
  ended(tab, clean) {
    if (!tab.alive) return; tab.alive = false; tab.es?.close();
    tab.term.feed(new TextEncoder().encode(`\r\n\x1b[2m[${clean ? 'sessão terminada' : 'ligação perdida'}] Abre uma nova consola no botão «+».\x1b[0m\r\n`)); Consola.drawTabs();
  },
  async close(id) {
    const i = Consola.tabs.findIndex(t => t.id === id); if (i < 0) return; const tab = Consola.tabs[i];
    tab.es?.close(); tab.term.destroy(); api(`/terminal/sessions/${id}`, { method: 'DELETE' }).catch(() => { }); tab.host.remove(); Consola.tabs.splice(i, 1);
    Consola.active = Consola.tabs.at(-1)?.id || null; Consola.show();
  },
  drawTabs() {
    const bar = $('#console-tabs'); if (!bar) return;
    bar.innerHTML = Consola.tabs.map(t => `<span class="ct ${t.id === Consola.active ? 'active' : ''} ${t.alive ? '' : 'dead'}"><button type="button" data-ct="${t.id}" role="tab" aria-selected="${t.id === Consola.active}"><i class="dot"></i>${esc(t.title)}</button><button type="button" class="x" data-ct-close="${t.id}" aria-label="Fechar consola">${icon('close')}</button></span>`).join('')
      + (Consola.tabs.length < (Consola.info?.max || 3) ? `<button type="button" class="ct-new" data-action="console-new" aria-label="Nova consola" title="Nova consola">${icon('plus')}</button>` : '');
    hydrate(bar);
  },
  show() {
    const stage = $('#console-stage'); if (!stage) return;
    [...stage.children].forEach(c => { if (c.classList.contains('vt-host')) c.hidden = true; });
    const tab = Consola.tabs.find(t => t.id === Consola.active);
    $('#console-empty').hidden = !!tab;
    if (tab) { if (tab.host.parentNode !== stage) stage.appendChild(tab.host); tab.host.hidden = false; tab.term.fit(true); tab.term.focus(); }
    Consola.drawTabs();
  },
  async newDialog() {
    const info = Consola.info || await api('/terminal/info', { force: true }); Consola.info = info;
    if (!info.supported) { UI.toast('A consola está disponível em servidores Linux.', { type: 'warning' }); return; }
    const users = info.users.length ? info.users : ['root'];
    return UI.form({
      title: 'Abrir consola', icon: 'terminal', submitLabel: 'Abrir consola',
      intro: H.notice(info.root ? 'A consola abre um terminal real no servidor, com os mesmos poderes do utilizador escolhido. Fica registada na auditoria e fecha sozinha após ' + info.idle_minutes + ' minutos sem teclas.' : 'O painel não corre como administrador: o terminal abre com o utilizador do serviço.', 'warning'),
      values: { user: info.default_user || users[0] },
      fields: [
        { name: 'user', label: 'Entrar como', type: 'select', wide: true, options: users.map(u => ({ value: u, label: u === 'root' ? 'root (administrador)' : u === info.console_user ? ` (conta da consola · sudo)` : u })), help: 'A conta da consola foi criada pelo instalador, tem sudo e não aceita login por SSH.' },
        { name: 'password', label: 'Confirma a tua palavra-passe do painel', type: 'password', required: true, wide: true, autocomplete: 'current-password' },
        { name: 'otp', label: 'Código 2FA (se tiveres ativo)', wide: true, mono: true, placeholder: '123456' },
      ],
      async onSubmit(v) { await Consola.open(v); Consola.view = 'terminal'; Consola.showView(); Consola.show(); },
    });
  },
  showView() {
    $$('[data-console-view]').forEach(b => { const on = b.dataset.consoleView === Consola.view; b.classList.toggle('active', on); b.setAttribute('aria-selected', on); });
    $('#console-terminal').hidden = Consola.view !== 'terminal'; $('#console-files').hidden = Consola.view !== 'files';
    if (Consola.view === 'files') { const host = $('#console-files-host'); if (!host.dataset.ready) { host.dataset.ready = 1; FileManager.mount(host, 'server', 'root', Consola.folder); } }
    else Consola.show();
  },
};

const CONSOLE_PLACES = [['server', 'Raiz do servidor', ''], ['globe', 'Sites e apps', 'srv/xdc'], ['globe', 'Web', 'var/www'], ['settings', 'Configuração', 'etc'], ['terminal', 'Registos', 'var/log'], ['user', 'Pastas pessoais', 'home'], ['folder', 'Temporário', 'tmp']];

/* A página da consola ocupa exatamente o ecrã: quem rola é a informação (terminal e lista de ficheiros), nunca a página. */
function fitConsole() {
  const el = $('#console-page'); if (!el) return;
  const top = el.getBoundingClientRect().top + scrollY, h = Math.max(360, innerHeight - top - (innerWidth < 760 ? 12 : 20));
  el.style.setProperty('height', h + 'px');
}

Pages.console = {
  title: 'Consola',
  async render(ctx) {
    Consola.info = await api('/terminal/info', { force: true }).catch(() => ({ supported: false, users: [], max: 3 }));
    const view = ctx.id === 'ficheiros' ? 'files' : Consola.view;
    Consola.view = view;
    const supported = Consola.info.supported;
    return `<div class="console-page" id="console-page"><div class="console-top"><div class="ct-title"><h1>Consola</h1><small>Terminal e ficheiros do servidor · só administradores · registado na auditoria</small></div>`
      + `<div class="seg" role="tablist"><button type="button" role="tab" data-console-view="terminal" class="${view === 'terminal' ? 'active' : ''}">${icon('terminal')}Terminal</button><button type="button" role="tab" data-console-view="files" class="${view === 'files' ? 'active' : ''}">${icon('folder')}Ficheiros (SFTP)</button></div>`
      + `<span class="spacer"></span>${H.btn('Reiniciar', 'power-open', 'power', 'danger sm')}</div>`
      + `<section class="console-panel" id="console-terminal" ${view === 'terminal' ? '' : 'hidden'}>`
      + (supported ? `<div class="console-bar"><div class="ct-tabs" id="console-tabs" role="tablist"></div><span class="spacer"></span><small class="muted">Botão direito: copiar e colar · Ctrl+Shift+C / Ctrl+V · Shift+PgUp histórico</small></div>` : '')
      + `<div class="console-stage" id="console-stage"><div class="console-empty" id="console-empty">${supported ? H.empty('Nenhuma consola aberta', 'Abre um terminal real no servidor. Pedimos a tua palavra-passe do painel.', 'terminal', H.btn('Abrir consola', 'console-new', 'terminal', 'primary')) : H.empty('Consola disponível em Linux', 'Num servidor Linux o painel abre aqui um terminal real, com cores, vim, htop, histórico e colar com o botão direito.', 'terminal')}</div></div></section>`
      + `<section class="console-panel sftp" id="console-files" ${view === 'files' ? '' : 'hidden'}><aside class="sftp-side"><h2>Locais</h2>${CONSOLE_PLACES.map(([i, l, p]) => `<button type="button" class="sftp-place" data-console-place="${esc(p)}">${icon(i)}<span>${esc(l)}</span><small>/${esc(p)}</small></button>`).join('')}<p class="muted">As pastas essenciais do sistema (/etc, /usr, /var…) não se apagam nem renomeiam aqui.</p></aside><div class="sftp-main" id="console-files-host"></div></section></div>`;
  },
  mount(ctx) {
    document.body.classList.add('console-mode'); fitConsole();
    const refit = () => fitConsole(); window.addEventListener('resize', refit);
    $$('[data-console-view]').forEach(b => b.onclick = () => { Consola.view = b.dataset.consoleView; history.replaceState(null, '', '#console' + (Consola.view === 'files' ? '/ficheiros' : '')); Consola.showView(); });
    $$('[data-console-place]').forEach(b => b.onclick = () => { Consola.folder = b.dataset.consolePlace; $$('[data-console-place]').forEach(x => x.classList.toggle('on', x === b)); const host = $('#console-files-host'); host.dataset.ready = 1; FileManager.mount(host, 'server', 'root', Consola.folder); });
    $('#console-tabs')?.addEventListener('click', e => { const c = e.target.closest('[data-ct-close]'); if (c) { Consola.close(c.dataset.ctClose); return; } const t = e.target.closest('[data-ct]'); if (t) { Consola.active = t.dataset.ct; Consola.show(); } });
    Consola.showView();
    ctx.onLeave(() => { window.removeEventListener('resize', refit); document.body.classList.remove('console-mode'); Consola.tabs.forEach(t => t.host.remove()); });
  },
};
/* ---------- reiniciar / desligar ---------- */
const Power = {
  async open() {
    const state = await api('/power', { force: true }).catch(() => ({ supported: false }));
    if (state.pending) {
      if (await UI.confirm({ title: 'Reinício agendado', message: 'O servidor vai reiniciar dentro de instantes. Queres cancelar?', icon: 'power', confirmLabel: 'Cancelar o reinício', action: () => post('/power', { action: 'cancel', password: '-' }) })) UI.toast('Reinício cancelado.', { type: 'success' });
      return;
    }
    UI.form({
      title: 'Reiniciar ou desligar o servidor', icon: 'power', submitLabel: 'Continuar',
      intro: H.notice((state.reboot_required ? '<strong>O sistema pede um reinício</strong> para concluir atualizações. ' : '') + 'Todos os sites, aplicações e a consola ficam indisponíveis durante o reinício (normalmente 1 a 3 minutos). Se desligares, só voltas a ligar o servidor no fornecedor ou fisicamente.', 'warning'),
      values: { action: 'reboot' },
      fields: [
        { name: 'action', label: 'O que fazer', type: 'choice', wide: true, options: [{ value: 'reboot', label: 'Reiniciar', description: 'Volta a ligar sozinho' }, { value: 'poweroff', label: 'Desligar', description: 'Fica desligado' }] },
        { name: 'password', label: 'Confirma a tua palavra-passe', type: 'password', required: true, wide: true, autocomplete: 'current-password' },
        { name: 'otp', label: 'Código 2FA (se tiveres ativo)', wide: true, mono: true, placeholder: '123456' },
      ],
      async onSubmit(v) { await post('/power', { action: v.action, password: v.password, otp: v.otp || '' }); Power.wait(v.action); },
    });
  },
  /** Ecrã de espera: mostra que o servidor foi parado e recarrega o painel quando voltar. */
  wait(action) {
    const o = document.createElement('div'); o.className = 'power-overlay'; o.setAttribute('role', 'alertdialog');
    o.innerHTML = `<div class="power-card">${icon('power')}<h2>${action === 'reboot' ? 'A reiniciar o servidor…' : 'A desligar o servidor…'}</h2><p class="muted" id="power-msg">O comando foi enviado. Esta página volta sozinha quando o painel estiver novamente disponível.</p><div class="spinner"></div></div>`;
    document.body.appendChild(o); App.stopLive();
    let down = false, tries = 0;
    const tick = async () => {
      tries++;
      try { const r = await fetch('/api/health', { cache: 'no-store' }); if (r.ok && down) { location.reload(); return; } if (r.ok && tries > 25 && action === 'reboot') { setText('#power-msg', 'O servidor não chegou a reiniciar. Podes fechar este aviso.'); o.querySelector('.spinner')?.remove(); o.insertAdjacentHTML('beforeend', '<button class="button primary" id="power-close">Fechar</button>'); $('#power-close').onclick = () => { o.remove(); App.startLive(); }; return; } }
      catch { down = true; setText('#power-msg', action === 'reboot' ? 'Servidor desligado: a aguardar que volte a arrancar…' : 'Servidor desligado. Podes fechar esta janela.'); if (action !== 'reboot') return; }
      setTimeout(tick, 2500);
    };
    setTimeout(tick, 4000);
  },
};

Object.assign(ACTIONS, {
  'console-new': () => Consola.newDialog(),
  'power-open': () => Power.open(),
});
