/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:cbb346019a14313d - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
// XDC Control - ecrã do monitor do servidor.
// Página estática, sem teclado nem rato: pergunta /status.json de 2 em 2 segundos, roda sozinha por 4 vistas e
// nunca tem barras de deslocação (as listas compridas passam de página a página). Só lê: não aceita comandos.
// Todo o texto vindo do servidor entra por textContent, nunca como HTML.
(() => {
  'use strict';
  // ---------------------------------------------------------------- textos: [en, pt, es, fr, de] (pt-br parte do pt)
  const COLS = ['en', 'pt', 'es', 'fr', 'de'];
  const TEXT = {
    cpu: ['CPU', 'CPU', 'CPU', 'CPU', 'CPU'], mem: ['Memory', 'Memória', 'Memoria', 'Mémoire', 'Speicher'], disk: ['Disk', 'Disco', 'Disco', 'Disque', 'Festplatte'],
    swap: ['Swap', 'Swap', 'Swap', 'Swap', 'Swap'], net: ['Network', 'Rede', 'Red', 'Réseau', 'Netzwerk'], cores: ['cores', 'núcleos', 'núcleos', 'cœurs', 'Kerne'],
    load: ['load', 'carga', 'carga', 'charge', 'Last'], up: ['up', 'ligado há', 'activo desde hace', 'actif depuis', 'läuft seit'], free: ['free', 'livres', 'libres', 'libres', 'frei'],
    used: ['used', 'usados', 'usados', 'utilisés', 'belegt'],
    sites: ['Sites & monitors', 'Sites e monitores', 'Sitios y monitores', 'Sites et moniteurs', 'Sites & Monitore'], services: ['Services', 'Serviços', 'Servicios', 'Services', 'Dienste'],
    disks: ['Disks', 'Discos', 'Discos', 'Disques', 'Laufwerke'], procs: ['Top processes', 'Processos principais', 'Procesos principales', 'Processus principaux', 'Top-Prozesse'],
    backups: ['Backups', 'Backups', 'Copias', 'Sauvegardes', 'Backups'], alerts: ['Alerts', 'Avisos', 'Avisos', 'Alertes', 'Warnungen'],
    access: ['Panel access', 'Acesso ao painel', 'Acceso al panel', 'Accès au panneau', 'Panel-Zugang'],
    ok: ['OK', 'OK', 'OK', 'OK', 'OK'], down: ['DOWN', 'FALHA', 'FALLO', 'PANNE', 'AUSFALL'], warn: ['WARN', 'AVISO', 'AVISO', 'ALERTE', 'WARNUNG'], wait: ['..', '..', '..', '..', '..'], run: ['RUN', 'A CORRER', 'EN CURSO', 'EN COURS', 'LÄUFT'],
    no_sites: ['No sites or monitors yet.', 'Ainda não há sites nem monitores.', 'Aún no hay sitios ni monitores.', 'Aucun site ni moniteur.', 'Noch keine Sites oder Monitore.'],
    all_good: ['Everything within limits.', 'Tudo dentro dos limites.', 'Todo dentro de los límites.', 'Tout est dans les limites.', 'Alles im grünen Bereich.'],
    more: ['more', 'mais', 'más', 'de plus', 'weitere'], nothing: ['Nothing to show.', 'Nada a mostrar.', 'Nada que mostrar.', 'Rien à afficher.', 'Nichts anzuzeigen.'],
    containers: ['Containers', 'Containers', 'Contenedores', 'Conteneurs', 'Container'], running: ['running', 'a correr', 'en marcha', 'actifs', 'laufen'], stopped: ['stopped', 'parados', 'detenidos', 'arrêtés', 'gestoppt'],
    bk_off: ['Auto backups are OFF', 'Backup automático OFF', 'Copia automática OFF', 'Sauvegarde auto OFF', 'Auto-Backup AUS'], bk_never: ['No backup made yet', 'Sem backups feitos', 'Aún sin copias', 'Aucune sauvegarde', 'Noch kein Backup'],
    bk_last: ['Last backup', 'Último backup', 'Última copia', 'Dernière sauvegarde', 'Letztes Backup'], bk_next: ['Next backup', 'Próximo backup', 'Próxima copia', 'Prochaine sauvegarde', 'Nächstes Backup'],
    bk_failed: ['Last backup FAILED', 'O último backup FALHOU', 'La última copia FALLÓ', 'La dernière sauvegarde a ÉCHOUÉ', 'Letztes Backup FEHLGESCHLAGEN'],
    bk_old: ['Backups are overdue', 'Há backups em atraso', 'Copias atrasadas', 'Sauvegardes en retard', 'Backups überfällig'],
    bk_local: ['Copy only on this server: add another disk or cloud.', 'Só há cópia neste servidor: junta outro disco ou a nuvem.', 'Solo hay copia en este servidor: añade otro disco o la nube.', 'Copie uniquement sur ce serveur : ajoutez un disque ou le cloud.', 'Kopie nur auf diesem Server: weitere Platte oder Cloud hinzufügen.'],
    ago: ['{} ago', 'há {}', 'hace {}', 'il y a {}', 'vor {}'],
    temp: ['Temp', 'Temp', 'Temp', 'Temp', 'Temp'], fan: ['Fan', 'Ventoinha', 'Ventilador', 'Ventilateur', 'Lüfter'], updates: ['updates', 'atualizações', 'actualizaciones', 'mises à jour', 'Updates'],
    uptodate: ['System up to date', 'Sistema atualizado', 'Sistema actualizado', 'Système à jour', 'System aktuell'], security: ['security', 'de segurança', 'de seguridad', 'de sécurité', 'Sicherheit'],
    reboot: ['Restart pending', 'Reinício pendente', 'Reinicio pendiente', 'Redémarrage en attente', 'Neustart ausstehend'], fw_on: ['Firewall on', 'Firewall ativa', 'Cortafuegos activo', 'Pare-feu actif', 'Firewall aktiv'],
    fw_off: ['Firewall off', 'Firewall desligada', 'Cortafuegos apagado', 'Pare-feu coupé', 'Firewall aus'],
    panel_on: ['Panel online', 'Painel online', 'Panel en línea', 'Panneau en ligne', 'Panel online'], panel_off: ['Panel offline', 'Painel offline', 'Panel sin conexión', 'Panneau hors ligne', 'Panel offline'],
    panel_down: ['The panel service is not responding.', 'O serviço do painel não responde.', 'El servicio del panel no responde.', 'Le service du panneau ne répond pas.', 'Der Panel-Dienst antwortet nicht.'],
    panel_update: ['Panel update available', 'Atualização do painel disponível', 'Actualización del panel disponible', 'Mise à jour du panneau disponible', 'Panel-Update verfügbar'],
    stale: ['Data is out of date', 'Dados desatualizados', 'Datos desactualizados', 'Données périmées', 'Daten veraltet'],
    lost: ['Lost contact with the status service.', 'Sem contacto com o serviço do ecrã.', 'Sin contacto con el servicio de pantalla.', "Contact perdu avec le service d'écran.", 'Kein Kontakt zum Bildschirmdienst.'],
    live: ['Live', 'Ao vivo', 'En vivo', 'En direct', 'Live'], updated: ['updated', 'atualizado', 'actualizado', 'mis à jour', 'aktualisiert'],
    waiting: ['Waiting for the first reading…', 'À espera da primeira leitura…', 'Esperando la primera lectura…', 'En attente de la première mesure…', 'Warte auf die erste Messung…'],
    tunnel: ['From your computer, open an SSH tunnel, then browse to:', 'No teu computador, abre um túnel SSH e depois visita:', 'Desde tu ordenador abre un túnel SSH y visita:', 'Depuis votre ordinateur, ouvrez un tunnel SSH puis allez sur :', 'Öffne auf deinem Computer einen SSH-Tunnel und rufe dann auf:'],
    direct: ['Open in a browser:', 'Abre no navegador:', 'Abre en el navegador:', 'Ouvrez dans le navigateur :', 'Im Browser öffnen:'], no_ip: ['IP not detected', 'IP não detetado', 'IP no detectada', 'IP non détectée', 'IP nicht erkannt'],
    // vistas
    v_overview: ['Overview', 'Visão geral', 'Resumen', "Vue d'ensemble", 'Übersicht'], v_apps: ['Apps & containers', 'Aplicações e containers', 'Apps y contenedores', 'Apps et conteneurs', 'Apps & Container'],
    v_security: ['Security', 'Segurança', 'Seguridad', 'Sécurité', 'Sicherheit'], v_system: ['System', 'Sistema', 'Sistema', 'Système', 'System'],
    // aplicações
    apps: ['Sites & APIs', 'Sites e APIs', 'Sitios y APIs', 'Sites et API', 'Sites & APIs'], ops: ['Operations', 'Operações', 'Operaciones', 'Opérations', 'Vorgänge'], activity: ['Recent activity', 'Atividade recente', 'Actividad reciente', 'Activité récente', 'Letzte Aktivität'],
    no_apps: ['No sites or APIs published yet.', 'Ainda não há sites nem APIs publicados.', 'Aún no hay sitios ni APIs publicados.', 'Aucun site ni API publié.', 'Noch keine Sites oder APIs veröffentlicht.'],
    no_docker: ['Docker is not installed.', 'O Docker não está instalado.', 'Docker no está instalado.', "Docker n'est pas installé.", 'Docker ist nicht installiert.'],
    no_ops: ['No operations yet.', 'Ainda sem operações.', 'Aún sin operaciones.', 'Aucune opération.', 'Noch keine Vorgänge.'], no_audit: ['No activity yet.', 'Ainda sem atividade.', 'Aún sin actividad.', 'Aucune activité.', 'Noch keine Aktivität.'],
    st_apps: ['Published', 'Publicados', 'Publicados', 'Publiés', 'Veröffentlicht'], st_up: ['Online', 'Online', 'En línea', 'En ligne', 'Online'], st_ct: ['Containers running', 'Containers a correr', 'Contenedores activos', 'Conteneurs actifs', 'Container aktiv'],
    st_jobs: ['Running operations', 'Operações em curso', 'Operaciones en curso', 'Opérations en cours', 'Laufende Vorgänge'], of: ['of', 'de', 'de', 'sur', 'von'], failed24: ['failed in 24 h', 'falhadas em 24 h', 'fallidas en 24 h', 'échouées en 24 h', 'fehlgeschlagen in 24 h'],
    // segurança
    st_banned: ['IPs banned now', 'IPs banidos agora', 'IPs bloqueadas ahora', 'IP bannies', 'Gesperrte IPs'], st_failed: ['Failed attempts', 'Tentativas falhadas', 'Intentos fallidos', 'Tentatives échouées', 'Fehlversuche'],
    st_ssh: ['Open sessions', 'Sessões abertas', 'Sesiones abiertas', 'Sessions ouvertes', 'Offene Sitzungen'], st_ext: ['External connections', 'Ligações externas', 'Conexiones externas', 'Connexions externes', 'Externe Verbindungen'],
    jails: ['Fail2ban jails', 'Proteções fail2ban', 'Protecciones fail2ban', 'Jails fail2ban', 'Fail2ban-Jails'], logins: ['Signed-in users', 'Utilizadores com sessão', 'Usuarios con sesión', 'Utilisateurs connectés', 'Angemeldete Benutzer'],
    remotes: ['Busiest remote addresses', 'Origens mais ativas', 'Orígenes más activos', 'Origines les plus actives', 'Aktivste Gegenstellen'], certs: ['HTTPS certificates', 'Certificados HTTPS', 'Certificados HTTPS', 'Certificats HTTPS', 'HTTPS-Zertifikate'],
    exposed: ['Ports open to the network', 'Portas abertas à rede', 'Puertos abiertos a la red', 'Ports ouverts au réseau', 'Für das Netz offene Ports'],
    no_f2b: ['Fail2ban is not installed.', 'O fail2ban não está instalado.', 'Fail2ban no está instalado.', "Fail2ban n'est pas installé.", 'Fail2ban ist nicht installiert.'], no_logins: ['Nobody signed in.', 'Ninguém com sessão aberta.', 'Nadie con sesión abierta.', 'Personne de connecté.', 'Niemand angemeldet.'],
    no_remotes: ['No external connections.', 'Sem ligações externas.', 'Sin conexiones externas.', 'Aucune connexion externe.', 'Keine externen Verbindungen.'], no_certs: ['No certificates found.', 'Sem certificados.', 'Sin certificados.', 'Aucun certificat.', 'Keine Zertifikate.'],
    no_exposed: ['No risky ports exposed.', 'Nenhuma porta de risco exposta.', 'Ningún puerto de riesgo expuesto.', 'Aucun port à risque exposé.', 'Keine riskanten Ports offen.'],
    banned: ['banned', 'banidos', 'bloqueadas', 'bannies', 'gesperrt'], failing: ['failing', 'a falhar', 'fallando', 'en échec', 'fehlschlagend'], total: ['total', 'total', 'total', 'total', 'gesamt'],
    days: ['d', 'd', 'd', 'j', 'T'], expired: ['EXPIRED', 'EXPIRADO', 'CADUCADO', 'EXPIRÉ', 'ABGELAUFEN'],
    // sistema
    st_uptime: ['Uptime', 'Tempo ligado', 'Tiempo activo', 'Disponibilité', 'Laufzeit'], st_load: ['Load (1 min)', 'Carga (1 min)', 'Carga (1 min)', 'Charge (1 min)', 'Last (1 Min.)'], st_inodes: ['Inodes used', 'Inodes usados', 'Inodos usados', 'Inodes utilisés', 'Inodes belegt'],
    st_inet: ['Internet', 'Internet', 'Internet', 'Internet', 'Internet'], percore: ['CPU per core', 'CPU por núcleo', 'CPU por núcleo', 'CPU par cœur', 'CPU pro Kern'], netif: ['Network interfaces', 'Placas de rede', 'Tarjetas de red', 'Interfaces réseau', 'Netzwerkschnittstellen'],
    diskio: ['Disk activity', 'Atividade do disco', 'Actividad del disco', 'Activité du disque', 'Festplattenaktivität'], maint: ['Maintenance & time', 'Manutenção e hora', 'Mantenimiento y hora', 'Maintenance et heure', 'Wartung & Zeit'],
    read: ['Read', 'Leitura', 'Lectura', 'Lecture', 'Lesen'], write: ['Write', 'Escrita', 'Escritura', 'Écriture', 'Schreiben'], offline: ['offline', 'sem ligação', 'sin conexión', 'hors ligne', 'offline'],
    clock_ok: ['Clock synchronised', 'Relógio sincronizado', 'Reloj sincronizado', 'Horloge synchronisée', 'Uhr synchronisiert'], clock_bad: ['Clock NOT synchronised', 'Relógio SEM sincronização', 'Reloj SIN sincronizar', 'Horloge NON synchronisée', 'Uhr NICHT synchronisiert'],
    display: ['Monitor', 'Monitor', 'Monitor', 'Moniteur', 'Monitor'],
    tz: ['Time zone', 'Fuso horário', 'Zona horaria', 'Fuseau horaire', 'Zeitzone'], pending: ['pending', 'pendentes', 'pendientes', 'en attente', 'ausstehend'], sec: ['security', 'segurança', 'seguridad', 'sécurité', 'Sicherheit'],
    // incidentes
    inc_site: ['is down', 'está em baixo', 'está caído', 'est en panne', 'ist ausgefallen'], inc_cert: ['certificate expires in', 'certificado expira em', 'el certificado caduca en', 'le certificat expire dans', 'Zertifikat läuft ab in'],
    inc_disk: ['disk almost full', 'disco quase cheio', 'disco casi lleno', 'disque presque plein', 'Festplatte fast voll'], inc_temp: ['overheating', 'temperatura crítica', 'temperatura crítica', 'surchauffe', 'Überhitzung'],
    inc_svc: ['service failed', 'serviço com falha', 'servicio con fallo', 'service en échec', 'Dienst ausgefallen'], inc_net: ['No internet connection', 'Sem ligação à internet', 'Sin conexión a internet', 'Pas de connexion internet', 'Keine Internetverbindung'],
    inc_more: ['more incidents', 'incidentes a mais', 'incidentes más', 'incidents de plus', 'weitere Vorfälle'],
  };
  const LANG_INDEX = { en: 0, pt: 1, 'pt-br': 1, es: 2, fr: 3, de: 4 };
  const BR = { running: 'rodando', reboot: 'Reinicialização pendente', fw_on: 'Firewall ativo', fw_off: 'Firewall desligado', bk_local: 'Só há cópia neste servidor: adicione outro disco ou a nuvem.', waiting: 'Aguardando a primeira leitura…', tunnel: 'No seu computador, abra um túnel SSH e depois acesse:', direct: 'Abra no navegador:', no_logins: 'Ninguém logado.', logins: 'Usuários logados', st_ssh: 'Sessões abertas', percore: 'CPU por núcleo', netif: 'Placas de rede' };
  const THEMES = ['azul', 'indigo', 'esmeralda', 'ambar', 'rubi', 'claro'];
  const $ = id => document.getElementById(id);
  const query = new URLSearchParams(location.search);
  // Pré-visualização dentro do painel: o mesmo desenho, lendo os dados pela API autenticada do painel.
  const SOURCE = /^\/api\/screen\/status\.json$/.test(query.get('src') || '') ? query.get('src') : '/status.json';
  const PREVIEW = SOURCE !== '/status.json';
  const state = { lang: 'en', lastOk: 0, data: null, config: null, view: 0, viewSince: Date.now(), tick: 0, skew: 0, build: null, logo: '', defaultLogo: null, shift: 0, active: 'overview' };
  const t = (key, extra) => {
    const row = TEXT[key];
    if (!row) return key;
    const text = state.lang === 'pt-br' && BR[key] ? BR[key] : row[LANG_INDEX[state.lang] ?? 0];
    return extra === undefined ? text : text.replace('{}', extra);
  };

  // ---------------------------------------------------------------- formatação
  const size = n => {
    n = Number(n) || 0;
    for (const unit of ['B', 'KB', 'MB', 'GB', 'TB']) {
      if (n < 1024 || unit === 'TB') return unit === 'B' || unit === 'KB' || n >= 100 ? `${Math.round(n)} ${unit}` : `${n.toFixed(1)} ${unit}`;
      n /= 1024;
    }
  };
  const span = s => {
    s = Math.max(0, Math.floor(s));
    const d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
    return d ? `${d}d ${h}h` : h ? `${h}h ${m}min` : m ? `${m}min` : `${s}s`;
  };
  const tone = (p, warn = 75, crit = 90) => p >= crit ? 'bad' : p >= warn ? 'warn' : 'ok';
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
  const locale = () => ({ 'pt-br': 'pt-BR', pt: 'pt-PT' }[state.lang] || state.lang);
  const hhmm = ts => new Date(ts * 1000).toLocaleTimeString(locale(), { hour: '2-digit', minute: '2-digit', hour12: false });
  const when = ts => ts ? t('ago', span(Date.now() / 1000 - state.skew - ts)) : '';
  const mask = ip => !state.config?.mask_ips ? String(ip) : String(ip).includes(':') ? String(ip).replace(/(:[^:]*){2}$/, ':…') : String(ip).replace(/\.\d+$/, '.•');

  // ---------------------------------------------------------------- peças
  const tag = (kind, label) => el('span', `tag ${kind}`, label);
  const badge = up => up === true ? tag('ok', t('ok')) : up === false ? tag('bad', t('down')) : up === 'warn' ? tag('warn', t('warn')) : tag('', t('wait'));
  const row = (lead, name, detail) => { const li = el('li'); li.append(typeof lead === 'object' && lead instanceof Node ? lead : badge(lead), el('span', 'n', name)); if (detail) li.append(el('span', 'd', detail)); return li; };

  /** Preenche uma lista. Se não cabe, mostra-a por páginas que rodam sozinhas (nada fica escondido para sempre). */
  function fill(list, rows, empty) {
    if (!rows.length) { list.replaceChildren(el(list.tagName === 'UL' ? 'li' : 'div', 'empty', empty || t('nothing'))); return; }
    list.replaceChildren(...rows);
    if (list.scrollHeight <= list.clientHeight + 1) return;
    const tagName = rows[0].tagName.toLowerCase(), reserve = parseFloat(getComputedStyle(document.documentElement).fontSize) * 2.2;
    let per = rows.findIndex(r => r.offsetTop + r.offsetHeight > list.clientHeight - reserve);
    per = Math.max(1, per < 0 ? rows.length : per);
    const pages = Math.ceil(rows.length / per), page = state.tick % pages;
    const info = el(tagName, 'more');
    const dots = el('span', 'pg');
    for (let i = 0; i < pages; i++) dots.append(el('i', i === page ? 'on' : ''));
    info.append(el('span', '', `${page * per + 1}–${Math.min(rows.length, (page + 1) * per)} / ${rows.length}`), dots);
    list.replaceChildren(...rows.slice(page * per, (page + 1) * per), info);
    // caixa minúscula (ecrã vertical, letra grande): nem uma linha com o indicador cabe, por isso fica só a linha, ou nada
    if (list.scrollHeight > list.clientHeight + 1) list.replaceChildren(rows[page % rows.length]);
    if (list.scrollHeight > list.clientHeight + 1) list.replaceChildren();
  }

  function spark(svg, series) {
    const NS = 'http://www.w3.org/2000/svg', top = Math.max(1, ...series.flatMap(s => s.values));
    svg.replaceChildren();
    for (const { values, cls, max } of series) {
      const ceiling = max || top, pts = values.length ? values : [0], step = 100 / Math.max(pts.length - 1, 1);
      const xy = pts.map((v, i) => [(i * step).toFixed(2), (38 - Math.min(1, Math.max(0, v / ceiling)) * 34).toFixed(2)]);
      const line = xy.map((p, i) => `${i ? 'L' : 'M'}${p[0]} ${p[1]}`).join(' ');
      const area = document.createElementNS(NS, 'path'), stroke = document.createElementNS(NS, 'path');
      area.setAttribute('d', `${line} L100 40 L0 40 Z`); area.setAttribute('class', `ar ${cls}`);
      stroke.setAttribute('d', line); stroke.setAttribute('class', `ln ${cls}`);
      svg.append(area, stroke);
    }
  }
  function kpi(id, { value, unit, top, sub, level }) {
    const card = $(id);
    card.className = `card kpi ${level || 'ok'}`;
    const v = card.querySelector('.k-val');
    v.textContent = value;
    if (unit) v.append(el('small', '', unit));
    card.querySelector('.k-top small').textContent = top || '';
    card.querySelector('.k-sub').textContent = sub || '';
    return card;
  }
  function stat(id, value, sub, level) {
    const card = $(id);
    card.className = `card stat ${level || ''}`;
    card.querySelector('b').textContent = value;
    card.querySelector('small').textContent = sub || '';
  }
  const setBar = (bar, percent, level) => { bar.className = `bar ${level}`; bar.firstElementChild.style.width = `${Math.max(0, Math.min(100, percent))}%`; };
  const meter = (percent, level) => { const bar = el('div', `bar ${level}`), f = el('i'); bar.append(f); f.style.width = `${Math.max(0, Math.min(100, percent))}%`; return bar; };

  // ---------------------------------------------------------------- cabeçalho, faixa e incidentes
  function renderBrand(brand) {
    const name = (brand && brand.name) || 'XDC Control', sub = (brand && brand.subtitle) || 'X DELTA CORE';
    $('brand-name').textContent = name; $('brand-sub').textContent = sub; $('f-brand').textContent = name;
    document.title = name;
    const slot = $('brand-logo');
    let wanted = brand && brand.logo ? brand.logo : '';
    if (PREVIEW && wanted) wanted = wanted.replace(/^\/logo/, '/api/branding/logo');
    if (wanted === state.logo) return;
    state.logo = wanted;
    if (!state.defaultLogo) state.defaultLogo = [...slot.childNodes];
    if (!wanted) { slot.classList.remove('custom'); slot.replaceChildren(...state.defaultLogo); return; }
    const img = new Image();
    img.alt = ''; img.src = wanted;
    img.onerror = () => { state.logo = ''; slot.classList.remove('custom'); slot.replaceChildren(...state.defaultLogo); };
    slot.classList.add('custom'); slot.replaceChildren(img);
  }

  /** O que merece atenção já: falhas a vermelho. Aparecem em todas as vistas. */
  function incidents(data) {
    const out = [], m = data.metric || {}, h = data.health || {}, seen = new Set();
    const add = (text, level = 'bad') => { if (!seen.has(text)) { seen.add(text); out.push({ text, level }); } };
    if (data.panel === false) add(t('panel_down'));
    for (const s of data.sites || []) if (s.up === false) add(`${s.name} ${t('inc_site')}`);
    for (const s of data.services || []) if (s.up === false) add(`${s.name}: ${t('inc_svc')}`);
    for (const a of data.alerts || []) if (a.level === 'danger') add(a.title);
    for (const c of data.certs || []) if (c.days < 0) add(`${c.name}: ${t('expired')}`); else if (c.days < 7) add(`${c.name}: ${t('inc_cert')} ${c.days}${t('days')}`);
    if ((m.disk?.percent ?? 0) >= 92) add(`${t('disk')}: ${t('inc_disk')} (${Math.round(m.disk.percent)}%)`);
    if ((h.temp ?? 0) >= 85) add(`${t('temp')} ${Math.round(h.temp)}°C: ${t('inc_temp')}`);
    if (data.network?.internet === false) add(t('inc_net'), 'warn');
    return out.sort((a, b) => (a.level === 'bad' ? 0 : 1) - (b.level === 'bad' ? 0 : 1));
  }
  function renderIncidents(list) {
    const box = $('incident'), serious = list.filter(i => i.level === 'bad');
    $('screen').classList.toggle('has-incident', serious.length > 0);
    if (!serious.length) { box.hidden = true; return; }
    box.hidden = false;
    const shown = serious.slice(0, 2), more = serious.length - shown.length;
    box.replaceChildren(el('i', 'dot bad'), ...shown.map(i => el('b', '', i.text)), ...(more > 0 ? [el('em', '', `+${more} ${t('inc_more')}`)] : []));
  }

  function renderStrip(data, m) {
    const strip = $('strip'), chips = [], h = data.health || {};
    const chip = (kind, text, bold) => { const c = el('span', `chip ${kind}`); if (bold) c.append(`${text} `, el('b', '', bold)); else c.textContent = text; chips.push(c); };
    if (h.temp != null) chip(tone(h.temp, 70, 85), t('temp'), `${Math.round(h.temp)}°C`);
    if (h.fan) chip('', t('fan'), `${Math.round(h.fan)} rpm`);
    if (h.updates != null) chip(h.updates ? 'warn' : 'ok', h.updates ? `${h.updates} ${t('updates')}${h.security ? ` (${h.security} ${t('security')})` : ''}` : t('uptodate'));
    if (h.reboot) chip('warn', t('reboot'));
    if (h.firewall != null) chip(h.firewall ? 'ok' : 'bad', h.firewall ? t('fw_on') : t('fw_off'));
    if (data.panel_update) chip('warn', t('panel_update'));
    if (data.network?.internet === false) chip('bad', t('inc_net'));
    const age = data.time ? Date.now() / 1000 - state.skew - data.time : 0;
    const lost = state.lastOk && Date.now() - state.lastOk > 10000;
    const tail = [];
    if (lost) tail.push(el('span', 'banner', t('lost')));
    else if (age > 20) tail.push(el('span', 'banner', t('stale')));
    if (m) tail.push(el('span', 'chip', `${t('up')} ${span(m.uptime || 0)}`));
    // sem barra de deslocação: se os avisos não cabem, os últimos saem e fica «+N»
    const build = hidden => strip.replaceChildren(...chips.slice(0, chips.length - hidden), ...(hidden ? [el('span', 'chip', `+${hidden}`)] : []), el('span', 'spacer'), ...tail);
    let hidden = 0;
    build(0);
    while (strip.scrollWidth > strip.clientWidth + 1 && hidden < chips.length) build(++hidden);
  }

  // ---------------------------------------------------------------- vistas
  function overview(data, hist, m) {
    const cpu = m.cpu || 0, mem = m.memory || {}, disk = m.disk || {}, swap = m.swap || {}, net = m.network || {};
    kpi('k-cpu', { value: cpu.toFixed(0), unit: '%', top: m.cores ? `${m.cores} ${t('cores')}` : '', sub: m.load ? `${t('load')} ${m.load.map(v => v.toFixed(2)).join('  ')}` : '', level: tone(cpu) });
    spark($('k-cpu').querySelector('svg'), [{ values: hist.cpu || [], cls: 'k1', max: 100 }]);
    kpi('k-mem', { value: (mem.percent || 0).toFixed(0), unit: '%', top: size(mem.total), sub: `${size(mem.used)} ${t('used')}`, level: tone(mem.percent || 0) });
    spark($('k-mem').querySelector('svg'), [{ values: hist.mem || [], cls: 'k4', max: 100 }]);
    const diskCard = kpi('k-disk', { value: (disk.percent || 0).toFixed(0), unit: '%', top: disk.total ? size(disk.total) : '', sub: `${size(disk.free)} ${t('free')}`, level: tone(disk.percent || 0, 80, 90) });
    const bars = diskCard.querySelectorAll('.bar');
    setBar(bars[0], disk.percent || 0, tone(disk.percent || 0, 80, 90));
    diskCard.querySelector('.k-swap').textContent = `${t('swap')}  ${(swap.percent || 0).toFixed(0)}%${swap.total ? `  ·  ${size(swap.total)}` : ''}`;
    setBar(bars[1], swap.percent || 0, tone(swap.percent || 0, 50, 80));
    const peak = Math.max(1024, ...(hist.rx || []), ...(hist.tx || []));
    kpi('k-net', { value: `↓ ${size(net.rx)}/s`, sub: `↑ ${size(net.tx)}/s` });
    spark($('k-net').querySelector('svg'), [{ values: hist.rx || [], cls: 'k2', max: peak }, { values: hist.tx || [], cls: 'k3', max: peak }]);

    const sites = [...(data.sites || [])].sort((a, b) => (a.up === true) - (b.up === true) || String(a.name).localeCompare(String(b.name)));
    $('sites-count').textContent = sites.length ? `${sites.filter(s => s.up === true).length}/${sites.length}` : '';
    $('sites').classList.toggle('two', sites.length > 5);
    fill($('sites'), sites.map(s => row(s.up, String(s.name || ''), s.up && s.latency != null ? `${Math.round(s.latency)} ms` : String(s.detail || ''))), t('no_sites'));

    const services = (data.services || []).map(s => row(s.up, String(s.name))), c = data.containers;
    if (c) services.unshift(row(c.stopped ? 'warn' : true, `${t('containers')}: ${c.running} ${t('running')}, ${c.stopped} ${t('stopped')}`));
    $('services-count').textContent = (data.services || []).length ? `${data.services.filter(s => s.up === true).length}/${data.services.length}` : '';
    fill($('services'), services, '—');

    fill($('disks'), (data.disks || []).map(d => {
      const r = el('div', 'diskrow');
      r.append(el('span', 'n', String(d.mount)), meter(d.percent, tone(d.percent, 80, 90)), el('span', 'p', `${Math.round(d.percent)}%`), el('span', 'f', `${size(d.free)} ${t('free')}`));
      return r;
    }), '—');
    fill($('procs'), (data.processes || []).map(p => { const r = el('div', 'proc'); r.append(el('span', 'n', String(p.name)), el('span', '', `${p.cpu.toFixed(1)}%`), el('span', '', size(p.memory))); return r; }), '—');

    const b = data.backup || {}, rows = [], now = data.time || Date.now() / 1000;
    if (b.failed) rows.push(row(false, t('bk_failed')));
    if (!b.enabled) rows.push(row('warn', t('bk_off')));
    else if (b.overdue) rows.push(row('warn', t('bk_old')));
    if (b.last) rows.push(row(!(b.failed || b.overdue) ? true : 'warn', `${t('bk_last')}: ${t('ago', span(now - b.last))}`));
    else rows.push(row('warn', t('bk_never')));
    if (b.next) rows.push(el('li', 'note', `${t('bk_next')}: ${new Date(b.next * 1000).toLocaleString(locale(), { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })}`));
    if (b.local_only) rows.push(el('li', 'note', t('bk_local')));
    fill($('backups'), rows, '—');

    const alerts = (data.alerts || []).map(a => row(a.level === 'danger' ? false : 'warn', String(a.title || '')));
    if (data.panel === false) alerts.unshift(row(false, t('panel_down')));
    $('alerts-count').textContent = alerts.length ? String(alerts.length) : '';
    fill($('alerts'), alerts.length ? alerts : [row(true, t('all_good'))], t('all_good'));

    const access = String(data.access || ''), parts = access.split(/\s*->\s*/), nodes = [];
    if (parts.length > 1) nodes.push(el('span', '', t('tunnel')), el('code', '', parts[0]), el('code', '', parts[1]));
    else if (access) nodes.push(el('span', '', t('direct')), el('code', '', access));
    const box = $('access');
    box.replaceChildren(...nodes);
    // caixa baixa (ecrã pequeno): sem espaço para a frase, ficam só os endereços
    if (box.scrollHeight > box.clientHeight + 1 && nodes.length > 2) box.removeChild(box.firstChild);
    if (box.scrollHeight > box.clientHeight + 1 && box.children.length > 1) box.removeChild(box.firstChild);
  }

  function apps(data) {
    const items = data.apps || [], docker = data.docker, containers = docker ? docker.containers : [], jobs = data.jobs || [], monitors = data.sites || [];
    const live = new Map(monitors.map(s => [String(s.name).toLowerCase(), s.up]));
    const upOf = a => live.has(String(a.domain || a.name).toLowerCase()) ? live.get(String(a.domain || a.name).toLowerCase()) : null;
    const known = items.filter(a => upOf(a) !== null);
    const running = containers.filter(c => c.state === 'running').length, busy = jobs.filter(j => j.status === 'running' || j.status === 'queued').length, failed = jobs.filter(j => j.status === 'failed' && Date.now() / 1000 - state.skew - j.time < 86400).length;
    stat('s-apps', items.length, `${items.filter(a => a.kind === 'site').length} sites · ${items.filter(a => a.kind === 'api').length} API`);
    stat('s-up', known.length ? `${known.filter(a => upOf(a) === true).length}/${known.length}` : '—', known.length ? '' : t('nothing'), known.some(a => upOf(a) === false) ? 'bad' : '');
    stat('s-ct', docker ? `${running}/${containers.length}` : '—', docker ? '' : t('no_docker'), containers.some(c => c.state !== 'running') ? 'warn' : '');
    stat('s-jobs', busy, failed ? `${failed} ${t('failed24')}` : '', failed ? 'bad' : '');

    $('apps-count').textContent = items.length ? String(items.length) : '';
    fill($('apps'), [...items].sort((a, b) => (upOf(a) === true) - (upOf(b) === true) || String(a.name).localeCompare(String(b.name))).map(a => row(upOf(a) ?? (a.status === 'failed' ? false : null), String(a.name), String(a.domain || a.kind))), t('no_apps'));
    $('ct-count').textContent = docker ? `${running}/${containers.length}` : '';
    fill($('ct'), containers.map(c => {
      const li = row(c.state === 'running' ? true : c.state === 'restarting' || c.state === 'paused' ? 'warn' : false, String(c.name), c.state === 'running' ? [c.cpu != null ? `${c.cpu.toFixed(1)}%` : '', c.mem].filter(Boolean).join('  ·  ') : String(c.status || c.state));
      return li;
    }), docker ? t('nothing') : t('no_docker'));
    const jobTag = j => j.status === 'failed' ? badge(false) : j.status === 'running' || j.status === 'queued' ? tag('warn', t('run')) : badge(true);
    fill($('jobs'), jobs.map(j => row(jobTag(j), String(j.kind), when(j.time))), t('no_ops'));
    fill($('audit'), (data.audit || []).map(a => { const li = row(el('span', 'dotl'), String(a.action), when(a.time)); return li; }), t('no_audit'));
  }

  function security(data) {
    const s = data.security || {}, certs = data.certs || [];
    stat('s-banned', s.f2b ? s.banned : '—', s.f2b ? `${(s.jails || []).length} ${t('jails').toLowerCase()}` : t('no_f2b'), s.banned > 0 ? 'warn' : '');
    stat('s-failed', s.f2b ? s.failed : '—', s.f2b ? '' : t('no_f2b'), s.failed > 10 ? 'warn' : '');
    stat('s-ssh', (s.logins || []).length, '', '');
    stat('s-ext', s.external ?? 0, `${s.connections ?? 0} ${t('total')}`, '');
    fill($('jails'), (s.jails || []).map(j => { const li = row(j.banned ? 'warn' : true, String(j.jail), `${j.banned} ${t('banned')} · ${j.failed} ${t('failing')} · ${j.total} ${t('total')}`); return li; }), s.f2b ? t('nothing') : t('no_f2b'));
    fill($('logins'), (s.logins || []).map(u => row(el('span', 'dotl'), `${u.user}`, `${mask(u.host)} · ${when(u.since)}`)), t('no_logins'));
    fill($('remotes'), (s.remotes || []).map(r => row(el('span', 'dotl'), mask(r.ip), String(r.count))), t('no_remotes'));
    fill($('certs'), certs.map(c => row(c.days < 7 ? false : c.days < 21 ? 'warn' : true, String(c.name), c.days < 0 ? t('expired') : `${c.days} ${t('days')}`)), t('no_certs'));
    fill($('exposed'), (s.exposed || []).map(p => row('warn', `${p.name}`, `:${p.port}`)), t('no_exposed'));
    // portas sem risco aparecem como OK quando a lista está vazia
    if (!(s.exposed || []).length) $('exposed').replaceChildren(row(true, t('no_exposed')));
  }

  function system(data, hist, m) {
    const h = data.health || {}, clock = data.clock || {}, net = data.network || {}, cores = m.per_cpu || [];
    stat('s-uptime', span(m.uptime || 0), '', '');
    const one = (m.load || [])[0], loadPct = one != null && m.cores ? (one / m.cores) * 100 : 0;
    stat('s-load', one != null ? one.toFixed(2) : '—', m.cores ? `${t('cores')}: ${m.cores}` : '', loadPct >= 100 ? 'bad' : loadPct >= 75 ? 'warn' : '');
    stat('s-inodes', clock.inodes != null ? `${Math.round(clock.inodes)}%` : '—', '', clock.inodes >= 90 ? 'bad' : clock.inodes >= 75 ? 'warn' : '');
    stat('s-inet', net.internet === false ? t('offline') : net.latency != null ? `${net.latency} ms` : '—', net.internet === false ? '' : '1.1.1.1', net.internet === false ? 'bad' : '');

    fill($('cores'), cores.map((v, i) => { const c = el('div', 'core'); c.append(el('span', 'n', `${i}`), meter(v, tone(v)), el('span', 'p', `${Math.round(v)}%`)); return c; }), '—');
    fill($('ifaces'), (net.ifaces || []).map(i => row(i.up ? true : null, String(i.name), i.speed ? `${i.speed >= 1000 ? i.speed / 1000 + ' Gb/s' : i.speed + ' Mb/s'}` : '')), '—');
    const io = m.io || {};
    fill($('io'), [row(el('span', 'dotl'), t('read'), `${size(io.read)}/s`), row(el('span', 'dotl'), t('write'), `${size(io.write)}/s`)], '—');

    const rows = [];
    rows.push(row(clock.ntp === true ? true : clock.ntp === false ? 'warn' : null, clock.ntp === false ? t('clock_bad') : t('clock_ok'), clock.tz || ''));
    if (h.updates != null) rows.push(row(h.updates ? 'warn' : true, h.updates ? `${h.updates} ${t('updates')}` : t('uptodate'), h.security ? `${h.security} ${t('sec')}` : ''));
    if (h.reboot != null) rows.push(row(h.reboot ? 'warn' : true, t('reboot')));
    if (h.firewall != null) rows.push(row(h.firewall ? true : false, h.firewall ? t('fw_on') : t('fw_off')));
    if (h.temp != null) rows.push(row(tone(h.temp, 70, 85) === 'ok' ? true : tone(h.temp, 70, 85) === 'warn' ? 'warn' : false, t('temp'), `${Math.round(h.temp)}°C`));
    if (h.fan) rows.push(row(true, t('fan'), `${Math.round(h.fan)} rpm`));
    if (data.panel_update) rows.push(row('warn', data.panel_update.title));
    for (const d of clock.display || []) rows.push(row(true, t('display'), `${d.connector} · ${d.mode}`));
    fill($('maint'), rows, '—');
  }
  const VIEWS = { overview, apps, security, system };

  // ---------------------------------------------------------------- desenho completo
  function render() {
    const payload = state.data;
    if (!payload) return;
    const data = payload.data, hist = payload.history || {}, m = data.metric, cfg = state.config;
    state.lang = data.lang in LANG_INDEX ? data.lang : 'en';
    document.documentElement.lang = locale();
    document.querySelectorAll('[data-t]').forEach(n => { n.textContent = t(n.dataset.t); });
    renderBrand(data.brand);
    $('host-name').textContent = data.hostname || '';
    $('host-info').textContent = [data.ip, data.os].filter(Boolean).join('  ·  ') || t('no_ip');
    $('f-version').textContent = data.version || '';
    const panel = $('panel-state');
    panel.lastElementChild.textContent = data.panel === false ? t('panel_off') : data.panel ? t('panel_on') : '';
    panel.firstElementChild.className = `dot ${data.panel === false ? 'bad' : data.panel ? '' : 'mute'}`;
    panel.hidden = data.panel === undefined;
    $('waiting').hidden = !!m;
    $('waiting-text').textContent = t('waiting');
    if (!m) return;

    const list = incidents(data);
    renderIncidents(list);
    renderStrip(data, m);
    const views = cfg.views, current = views[state.view % views.length];
    for (const v of Object.keys(VIEWS)) $('v-' + v).hidden = v !== current;
    state.active = current;
    VIEWS[current](data, hist, m);
    // blocos cujo dado envelheceu (a verificação falha ou demora): ficam apagados em vez de mentirem
    const ages = data.ages || {}, nowS = Date.now() / 1000 - state.skew;
    document.querySelectorAll(`#v-${current} [data-part]`).forEach(n => { const at = ages[n.dataset.part]; n.classList.toggle('stale', at !== undefined && nowS - at > 300); });
    renderDots(views, current);
  }
  function renderDots(views, current) {
    const box = $('dots');
    if (views.length < 2) { box.replaceChildren(); return; }
    box.replaceChildren(...views.map(v => el('span', v === current ? 'on' : '', t('v_' + v))));
  }

  // ---------------------------------------------------------------- configuração aplicada ao ecrã
  function applyConfig(cfg, payload) {
    // ?view=security fixa uma vista (útil para pré-visualizar e para verificar o desenho)
    state.config = VIEWS[query.get('view')] ? { ...cfg, views: [query.get('view')] } : cfg;
    cfg = state.config;
    const theme = THEMES.includes(payload.theme) ? payload.theme : 'azul';
    document.documentElement.className = `t-${theme}`;
    document.documentElement.style.setProperty('--mx', `${cfg.margin}vw`);
    document.documentElement.style.setProperty('--my', `${cfg.margin}vh`);
  }
  function applyNight() {
    const cfg = state.config, dim = $('dim');
    if (!cfg || !cfg.dim_enabled) { dim.style.opacity = '0'; return; }
    const now = new Date(), cur = now.getHours() * 60 + now.getMinutes(), mins = s => +s.slice(0, 2) * 60 + +s.slice(3);
    const from = mins(cfg.dim_from), to = mins(cfg.dim_to), night = from === to ? false : from < to ? cur >= from && cur < to : cur >= from || cur < to;
    dim.style.opacity = night ? String((100 - cfg.dim_level) / 100) : '0';
  }
  const SHIFTS = [[0, 0], [.5, .3], [-.5, .4], [.3, -.5], [-.4, -.3]];
  function applyShift() {
    const screen = $('screen'), [x, y] = state.config && state.config.shift ? SHIFTS[state.shift % SHIFTS.length] : [0, 0];
    screen.style.transform = x || y ? `translate(${x}rem, ${y}rem)` : '';
  }

  // ---------------------------------------------------------------- relógio, rotação e ligação
  function tick() {
    const now = new Date();
    $('clock').textContent = now.toLocaleTimeString(locale(), { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false });
    $('date').textContent = now.toLocaleDateString(locale(), { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
    const ago = state.lastOk ? Math.round((Date.now() - state.lastOk) / 1000) : null;
    $('live-dot').className = `dot ${ago === null ? 'mute' : ago > 10 ? 'bad' : ago > 5 ? 'warn' : ''}`;
    $('live-text').textContent = ago === null ? '…' : ago > 5 ? t('lost') : `${t('live')} · ${t('updated')} ${now.toLocaleTimeString(locale(), { hour12: false })}`;
    const cfg = state.config;
    if (!cfg) return;
    const nowMs = Date.now();
    let redraw = false;
    if (cfg.views.length > 1 && nowMs - state.viewSince >= cfg.rotate * 1000) { state.view = (state.view + 1) % cfg.views.length; state.viewSince = nowMs; state.tick = 0; state.pageSince = nowMs; redraw = true; }
    if (nowMs - (state.pageSince || 0) >= cfg.page * 1000) { state.tick++; state.pageSince = nowMs; redraw = true; }
    if (nowMs - (state.shiftSince || 0) >= 180000) { state.shift++; state.shiftSince = nowMs; applyShift(); }
    if (redraw) render();
    if (now.getSeconds() % 20 === 0) applyNight();
  }

  async function poll() {
    try {
      const response = await fetch(SOURCE, { cache: 'no-store', headers: PREVIEW ? { 'X-XDC-Preview': '1' } : {} });
      if (!response.ok) throw new Error(response.status);
      const payload = await response.json();
      state.lastOk = Date.now(); state.data = payload;
      state.skew = Date.now() / 1000 - (payload.now || Date.now() / 1000);
      // depois de uma atualização do painel a página recarrega-se sozinha para correr o código novo
      if (state.build && payload.build && payload.build !== state.build) { location.reload(); return; }
      state.build = payload.build || state.build;
      if (!state.config || JSON.stringify(payload.config) !== state.raw) { const first = !state.config; state.raw = JSON.stringify(payload.config); applyConfig(payload.config, payload); if (first) { state.viewSince = Date.now(); state.pageSince = Date.now(); applyNight(); applyShift(); } state.view = 0; }
      render();
    } catch (error) {
      if (state.data) renderStrip(state.data.data, state.data.data.metric);
    }
  }

  tick(); poll();
  setInterval(tick, 1000);
  setInterval(poll, 2000);
  window.addEventListener('resize', () => render());
  // O ecrã fica ligado meses: um erro inesperado ou a memória a crescer resolvem-se recarregando a página.
  let errors = 0;
  window.addEventListener('error', () => { if (++errors >= 5) location.reload(); });
  setTimeout(() => location.reload(), 6 * 3600 * 1000);
})();
