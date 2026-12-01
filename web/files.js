/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:24527346717a5583 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* Gestor de ficheiros: listar, enviar (arrastar ou escolher, com progresso), criar pastas, renomear, descarregar e apagar
   nas pastas dos subdomínios e na pasta partilhada dos sites. Sem SFTP. */

const FileManager = {
  /** Mostra o gestor dentro de `host`. kind: 'domain' | 'site'. */
  async mount(host, kind, ident, startPath = '') {
    const st = { kind, ident, path: startPath, uploads: [], busy: false };
    host._fm = st;
    const base = () => `/files/${kind}/${encodeURIComponent(ident)}`;
    const crumbs = d => { const parts = st.path ? st.path.split('/') : []; return `<nav class="fm-crumbs" aria-label="Caminho"><button type="button" data-fm-go="">${icon('folder')}${esc(d.label || ident)}</button>${parts.map((p, i) => `<span class="slash">/</span><button type="button" data-fm-go="${esc(parts.slice(0, i + 1).join('/'))}">${esc(p)}</button>`).join('')}</nav>`; };
    const draw = async () => {
      let d;
      try { d = await api(`${base()}?path=${encodeURIComponent(st.path)}`, { force: true }); }
      catch (e) { host.innerHTML = H.notice(esc(e.message), 'danger'); return; }
      st.data = d;
      const parent = st.path.includes('/') ? st.path.slice(0, st.path.lastIndexOf('/')) : '';
      const rows = d.entries.map(e => `<div class="fm-row" role="row"><span class="fm-name">${icon(e.directory ? 'folder' : e.symlink ? 'link' : 'file')}${e.directory ? `<button type="button" class="link" data-fm-go="${esc(st.path ? st.path + '/' + e.name : e.name)}">${esc(e.name)}</button>` : `<span class="truncate">${esc(e.name)}</span>`}${e.symlink ? '<small class="muted">ligação</small>' : ''}</span><span class="fm-size num">${e.directory ? '—' : fmt.bytes(e.size)}</span><span class="fm-date muted">${fmt.ago(e.modified)}</span><span class="fm-actions">${!e.directory && !e.symlink ? `<a class="icon-button" href="/api/files/${kind}/${encodeURIComponent(ident)}/download?path=${encodeURIComponent(st.path ? st.path + '/' + e.name : e.name)}" aria-label="Descarregar ${esc(e.name)}">${icon('download')}</a>` : ''}<button type="button" class="icon-button" data-fm-rename="${esc(e.name)}" aria-label="Renomear ${esc(e.name)}">${icon('edit')}</button><button type="button" class="icon-button danger" data-fm-delete="${esc(e.name)}" aria-label="Apagar ${esc(e.name)}">${icon('trash')}</button></span></div>`).join('');
      host.innerHTML = `<div class="fm"><div class="fm-bar">${crumbs(d)}<span class="spacer"></span><label class="button primary sm">${icon('upload')}Enviar ficheiros<input type="file" multiple hidden data-fm-input></label><button type="button" class="button sm" data-fm-mkdir>${icon('plus')}Nova pasta</button></div>`
        + (d.exists === false ? H.notice('Esta pasta ainda não existe no servidor. Cria-se ao enviares o primeiro ficheiro.', '', 'folder') : '')
        + `<div class="fm-drop" data-fm-drop tabindex="0" role="button" aria-label="Largar ficheiros aqui para enviar">${icon('upload')}<span>Larga ficheiros aqui ou <strong>escolhe do computador</strong> · máx. ${fmt.bytes(d.max_upload || 209715200)} cada</span></div>`
        + `<div class="fm-uploads" data-fm-uploads></div>`
        + `<div class="fm-list" role="table"><div class="fm-row fm-head" role="row"><span>Nome</span><span class="fm-size">Tamanho</span><span class="fm-date">Alterado</span><span></span></div>${st.path ? `<div class="fm-row" role="row"><span class="fm-name">${icon('folder')}<button type="button" class="link" data-fm-go="${esc(parent)}">..</button></span><span></span><span></span><span></span></div>` : ''}${rows || `<div class="fm-empty">${H.empty('Pasta vazia', 'Envia ficheiros para esta pasta.', 'folder')}</div>`}</div>`
        + `<small class="faint">${esc(d.root)}${d.used != null ? ' · ' + fmt.bytes(d.used) + ' nesta pasta' : ''}</small></div>`;
      hydrate(host); renderUploads();
    };
    const renderUploads = () => {
      const box = $('[data-fm-uploads]', host); if (!box) return;
      box.innerHTML = st.uploads.map(u => `<div class="fm-up ${u.error ? 'err' : u.done ? 'done' : ''}"><span class="truncate">${esc(u.name)}</span><span class="fm-bar-track"><i data-w="${u.pct}"></i></span><small>${u.error ? esc(u.error) : u.done ? 'Enviado' : u.pct + '%'}</small></div>`).join('');
      hydrate(box);
    };
    const upload = file => new Promise(resolve => {
      const u = { name: file.name, pct: 0, done: false, error: '' };
      st.uploads.push(u); renderUploads();
      const xhr = new XMLHttpRequest();
      xhr.open('PUT', `/api${base()}/upload?path=${encodeURIComponent(st.path)}&name=${encodeURIComponent(file.name)}`);
      xhr.setRequestHeader('x-csrf-token', Net.csrf);
      xhr.upload.onprogress = e => { if (e.lengthComputable) { u.pct = Math.round(e.loaded / e.total * 100); renderUploads(); } };
      xhr.onload = () => { if (xhr.status < 300) { u.done = true; u.pct = 100; } else { try { u.error = JSON.parse(xhr.responseText).detail; } catch { u.error = 'Falhou (' + xhr.status + ')'; } } renderUploads(); resolve(); };
      xhr.onerror = () => { u.error = 'Sem ligação.'; renderUploads(); resolve(); };
      xhr.send(file);
    });
    const sendAll = async files => {
      if (!files.length) return;
      for (const f of files) await upload(f);
      const ok = st.uploads.filter(u => u.done).length;
      Net.cache.clear(); await draw();
      if (ok) UI.toast(`${ok} ${ok === 1 ? 'ficheiro enviado' : 'ficheiros enviados'}.`, { type: 'success' });
      st.uploads = st.uploads.filter(u => u.error);
      if (st.uploads.length) renderUploads();
    };
    host.onclick = async e => {
      const go = e.target.closest('[data-fm-go]'); if (go) { st.path = go.dataset.fmGo; draw(); return; }
      if (e.target.closest('[data-fm-drop]')) { $('[data-fm-input]', host)?.click(); return; }
      if (e.target.closest('[data-fm-mkdir]')) {
        UI.form({ title: 'Nova pasta', icon: 'folder', submitLabel: 'Criar', fields: [{ name: 'name', label: 'Nome da pasta', required: true, maxlength: 80, wide: true }], async onSubmit(v) { await post(`${base()}/mkdir`, { path: st.path, name: v.name.trim() }); Net.cache.clear(); await draw(); } });
        return;
      }
      const ren = e.target.closest('[data-fm-rename]');
      if (ren) {
        const old = ren.dataset.fmRename;
        UI.form({ title: 'Renomear', icon: 'edit', submitLabel: 'Renomear', values: { name: old }, fields: [{ name: 'name', label: 'Novo nome', required: true, maxlength: 120, wide: true }], async onSubmit(v) { await post(`${base()}/rename`, { path: st.path ? st.path + '/' + old : old, name: v.name.trim() }); Net.cache.clear(); await draw(); } });
        return;
      }
      const del = e.target.closest('[data-fm-delete]');
      if (del) {
        const name = del.dataset.fmDelete;
        if (await UI.confirm({ title: 'Apagar ' + name, message: `<code>${esc(name)}</code> é apagado do servidor e não pode ser recuperado.`, icon: 'trash', danger: true, confirmLabel: 'Apagar' })) {
          try { await api(`${base()}?path=${encodeURIComponent(st.path ? st.path + '/' + name : name)}`, { method: 'DELETE' }); Net.cache.clear(); await draw(); UI.toast('Apagado.', { type: 'success' }); } catch (err) { UI.toast(err.message, { type: 'error' }); }
        }
      }
    };
    host.onchange = e => { if (e.target.matches('[data-fm-input]')) { sendAll([...e.target.files]); e.target.value = ''; } };
    host.ondragover = e => { if (e.dataTransfer?.types?.includes('Files')) { e.preventDefault(); $('[data-fm-drop]', host)?.classList.add('over'); } };
    host.ondragleave = e => { if (!host.contains(e.relatedTarget)) $('[data-fm-drop]', host)?.classList.remove('over'); };
    host.ondrop = e => { if (e.dataTransfer?.files?.length) { e.preventDefault(); $('[data-fm-drop]', host)?.classList.remove('over'); sendAll([...e.dataTransfer.files]); } };
    host.onkeydown = e => { if ((e.key === 'Enter' || e.key === ' ') && e.target.matches('[data-fm-drop]')) { e.preventDefault(); $('[data-fm-input]', host)?.click(); } };
    host.innerHTML = H.skeleton();
    await draw();
  },
  /** Gaveta com o gestor de ficheiros (usada pelos subdomínios com destino «pasta»). */
  open(kind, ident, title) {
    const h = UI.dialog({ drawer: true, size: 'lg', title: title || 'Ficheiros', eyebrow: 'Gestor de ficheiros', icon: 'folder', body: '<div id="fm-host"></div>' });
    FileManager.mount($('#fm-host', h.el), kind, ident);
  },
};
Object.assign(ACTIONS, { 'files-open': el => FileManager.open(el.dataset.kind, el.dataset.id, el.dataset.title) });
