'use strict';
/* Página de retorno do login com o GitHub: avisa a janela do painel e fecha-se. */
(() => {
  let result = {};
  try { result = JSON.parse(document.body.dataset.result || '{}'); } catch { }
  if (window.opener) { try { window.opener.postMessage(result, location.origin); } catch { } setTimeout(() => window.close(), result.ok ? 600 : 4000); }
  else if (result.ok) location.replace('/#settings/github?linked=' + encodeURIComponent(result.login || ''));
})();
