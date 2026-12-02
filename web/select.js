/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:8b88d0c4d34510ce - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* XDC Control — menus de seleção. O <select> continua a ser o campo verdadeiro (valor, formulários, eventos);
   só a lista que abre é desenhada pelo painel, igual em todos os navegadores e temas: marca no escolhido, grupos,
   pesquisa nas listas longas e teclado completo. Em ecrãs tácteis fica o seletor do próprio telemóvel. */
const SelectMenu = (() => {
  const SEARCH_FROM = 9;
  let current = null;
  const touch = matchMedia('(pointer: coarse)');
  const eligible = el => el?.tagName === 'SELECT' && !el.multiple && el.size <= 1 && !el.disabled && !el.hasAttribute('data-native') && !touch.matches;
  const plain = s => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

  function close(refocus) {
    if (!current) return;
    const { menu, select, stop } = current; current = null;
    stop(); menu.remove(); select.removeAttribute('aria-expanded');
    if (refocus && select.isConnected) select.focus({ preventScroll: true });
  }

  function choose(index) {
    const { select } = current, changed = select.selectedIndex !== index;
    close(true);
    if (!changed || !select.isConnected) return;
    select.selectedIndex = index;
    select.dispatchEvent(new Event('input', { bubbles: true }));
    select.dispatchEvent(new Event('change', { bubbles: true }));
  }

  function build(select) {
    const menu = document.createElement('div'); menu.className = 'sel-menu'; menu.setAttribute('translate', 'no');
    const list = document.createElement('div'); list.className = 'sel-list'; list.setAttribute('role', 'listbox');
    const add = option => {
      if (option.hidden) return;
      const row = document.createElement('button');
      row.type = 'button'; row.className = 'sel-row'; row.setAttribute('role', 'option'); row.dataset.index = option.index;
      row.setAttribute('aria-selected', option.selected); row.disabled = option.disabled || option.parentElement.disabled === true;
      row.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7"/></svg><span></span>';
      row.lastChild.textContent = option.label || option.text || '—';
      if (option.dataset.flag && typeof flagIcon === 'function') row.lastChild.insertAdjacentHTML('beforebegin', flagIcon(option.dataset.flag));
      list.appendChild(row);
    };
    for (const child of select.children) {
      if (child.tagName === 'OPTGROUP') { const head = document.createElement('div'); head.className = 'sel-group'; head.textContent = child.label; list.appendChild(head); [...child.children].forEach(add); }
      else if (child.tagName === 'OPTION') add(child);
    }
    let search = null;
    if (select.options.length >= SEARCH_FROM) {
      search = document.createElement('input'); search.type = 'search'; search.className = 'sel-search';
      search.placeholder = typeof I18n === 'object' ? I18n.t('Procurar…') : 'Procurar…'; search.setAttribute('aria-label', search.placeholder);
      menu.appendChild(search);
      search.addEventListener('input', () => {
        const q = plain(search.value.trim());
        list.querySelectorAll('.sel-row').forEach(r => { r.hidden = !!q && !plain(r.textContent).includes(q); });
        list.querySelectorAll('.sel-group').forEach(g => { g.hidden = !!q; });
      });
      search.addEventListener('change', e => e.stopPropagation());
      search.addEventListener('input', e => e.stopPropagation());
    }
    menu.appendChild(list);
    return { menu, list, search };
  }

  function place(select, menu, list) {
    const box = select.getBoundingClientRect(), vw = document.documentElement.clientWidth, vh = window.innerHeight;
    menu.style.minWidth = Math.max(box.width, 180) + 'px';
    const below = vh - box.bottom - 14, above = box.top - 14, extra = menu.offsetHeight - list.offsetHeight;
    const up = below < Math.min(menu.offsetHeight, 260) && above > below;
    list.style.maxHeight = Math.max(120, Math.min(340, (up ? above : below) - extra)) + 'px';
    const width = menu.offsetWidth, height = menu.offsetHeight;
    menu.style.left = Math.max(8, Math.min(box.left, vw - width - 8)) + 'px';
    menu.style.top = (up ? Math.max(8, box.top - height - 6) : box.bottom + 6) + 'px';
    menu.classList.toggle('up', up);
  }

  const rows = () => [...current.list.querySelectorAll('.sel-row')].filter(r => !r.hidden && !r.disabled);
  function move(step, edge) {
    const all = rows(); if (!all.length) return;
    const at = all.indexOf(document.activeElement);
    const next = edge === 'first' ? 0 : edge === 'last' ? all.length - 1 : at < 0 ? 0 : (at + step + all.length) % all.length;
    all[next].focus();
  }

  function keys(e) {
    e.stopPropagation();   // os atalhos do painel e o Esc da janela não podem agir por baixo do menu
    const inSearch = e.target === current.search;
    if (e.key === 'Escape') { e.preventDefault(); close(true); }
    else if (e.key === 'Tab') close(true);
    else if (e.key === 'ArrowDown') { e.preventDefault(); move(1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); move(-1); }
    else if (!inSearch && (e.key === 'Home' || e.key === 'End')) { e.preventDefault(); move(0, e.key === 'Home' ? 'first' : 'last'); }
    else if (inSearch && e.key === 'Enter') { e.preventDefault(); const first = rows()[0]; if (first) choose(Number(first.dataset.index)); }
    else if (!inSearch && e.key.length === 1 && e.key !== ' ') {
      const all = rows(), at = all.indexOf(document.activeElement), letter = plain(e.key);
      const hit = [...all.slice(at + 1), ...all.slice(0, at + 1)].find(r => plain(r.textContent.trim()).startsWith(letter));
      if (hit) { e.preventDefault(); hit.focus(); }
    }
  }

  function open(select) {
    close();
    const { menu, list, search } = build(select);
    // Dentro de uma janela modal o resto da página fica inerte: o menu tem de ser filho dela.
    (select.closest('dialog') || document.body).appendChild(menu);
    if (menu.showPopover) { menu.popover = 'manual'; menu.showPopover(); }
    const outside = e => { if (!menu.contains(e.target) && e.target !== select) close(); };
    const scrolled = e => { if (!menu.contains(e.target)) close(); };
    const gone = () => close();
    document.addEventListener('pointerdown', outside, true);
    window.addEventListener('scroll', scrolled, true);
    window.addEventListener('resize', gone); window.addEventListener('hashchange', gone);
    const alive = setInterval(() => { if (!select.isConnected || !menu.isConnected) close(); }, 250);
    current = {
      menu, list, search, select,
      stop() { clearInterval(alive); document.removeEventListener('pointerdown', outside, true); window.removeEventListener('scroll', scrolled, true); window.removeEventListener('resize', gone); window.removeEventListener('hashchange', gone); },
    };
    select.setAttribute('aria-expanded', 'true');
    menu.addEventListener('keydown', keys);
    menu.addEventListener('click', e => { e.stopPropagation(); e.preventDefault(); const row = e.target.closest('.sel-row'); if (row && !row.disabled) choose(Number(row.dataset.index)); });
    place(select, menu, list);
    const chosen = list.querySelector('[aria-selected="true"]');
    if (chosen) list.scrollTop = chosen.offsetTop - list.clientHeight / 2 + chosen.offsetHeight / 2;
    (search || chosen || list.querySelector('.sel-row:not(:disabled)'))?.focus({ preventScroll: true });
  }

  document.addEventListener('mousedown', e => {
    if (e.button !== 0 || !eligible(e.target)) return;
    e.preventDefault(); e.target.focus({ preventScroll: true });
    if (current?.select === e.target) close(); else open(e.target);
  });
  document.addEventListener('keydown', e => {
    if (!eligible(e.target) || e.ctrlKey || e.metaKey || !['Enter', ' ', 'ArrowDown', 'ArrowUp'].includes(e.key)) return;
    e.preventDefault(); e.stopPropagation(); open(e.target);
  }, true);

  return { open, close };
})();
