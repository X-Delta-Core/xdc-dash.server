/* Demo scrubber: substitui no DOM e nas respostas JSON qualquer dado da máquina real por valores de demonstração. */
(() => {
  const CFG = window.__SCRUB_CFG__ || {};
  const keep = new Set(['0.0.0.0', '127.0.0.1', '255.255.255.255', '255.255.255.0', '255.255.240.0', '255.0.0.0', '255.255.0.0', '1.1.1.1']);
  const map = new Map(); let n = 10;
  const ip4 = /\b(?:\d{1,3}\.){3}\d{1,3}\b/g;
  const ip6 = /\b(?:[0-9a-fA-F]{1,4}:){2,7}[0-9a-fA-F]{1,4}\b/g;
  const mac = /\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b/g;
  const mail = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;
  const fake4 = ip => {
    if (keep.has(ip) || /^(?:\d+\.){3}\d+$/.test(ip) === false) return ip;
    if (ip.startsWith('255.') || ip.startsWith('0.') || /^(10\.0\.0\.|203\.0\.113\.)/.test(ip)) return ip;
    if (!map.has(ip)) { const k = n++; const priv = /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|100\.)/.test(ip); const f = priv ? `10.0.0.${k}` : `203.0.113.${k}`; map.set(ip, f); keep.add(f); }
    return map.get(ip);
  };
  const words = (CFG.words || []).filter(Boolean).map(([a, b]) => [new RegExp(a.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), b]);
  const clean = s => {
    if (typeof s !== 'string' || !s) return s;
    let t = s;
    for (const [re, b] of words) t = t.replace(re, b);
    t = t.replace(mail, m => /example\.(com|org)$/.test(m) ? m : 'admin@example.com');
    t = t.replace(mac, () => '02:00:00:00:00:01');
    t = t.replace(ip6, m => (m.includes('::') || m.split(':').length > 3) ? '2001:db8::1' : m);
    t = t.replace(ip4, fake4);
    return t;
  };
  window.__scrub = clean;
  const walkText = root => {
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let node = w.nextNode(); node; node = w.nextNode()) { const v = clean(node.nodeValue); if (v !== node.nodeValue) node.nodeValue = v; }
    if (root.querySelectorAll) for (const el of [root, ...root.querySelectorAll('[title],[value],[placeholder],[aria-label],[data-copy]')]) {
      for (const a of ['title', 'value', 'placeholder', 'aria-label', 'data-copy']) { const v = el.getAttribute?.(a); if (v) { const c = clean(v); if (c !== v) el.setAttribute(a, c); } }
      if ('value' in el && typeof el.value === 'string' && el.value && el.tagName !== 'TEXTAREA' && el.type !== 'password') { const c = clean(el.value); if (c !== el.value) el.value = c; }
    }
  };
  const start = () => {
    walkText(document.body);
    new MutationObserver(ms => { for (const m of ms) { if (m.type === 'characterData') { const v = clean(m.target.nodeValue); if (v !== m.target.nodeValue) m.target.nodeValue = v; } else m.addedNodes.forEach(nd => nd.nodeType === 3 ? (nd.nodeValue = clean(nd.nodeValue)) : nd.nodeType === 1 && walkText(nd)); } })
      .observe(document.body, { childList: true, subtree: true, characterData: true });
    const t0 = document.title; document.title = clean(t0);
  };
  if (document.body) start(); else document.addEventListener('DOMContentLoaded', start);
})();
