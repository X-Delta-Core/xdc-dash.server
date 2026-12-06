# XDC Control - (c) 2026 X Delta Core - XDC-SIG:de7b8f9997551a63 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Histórico de publicações de cada projeto: cada deploy, atualização automática, webhook do GitHub, rollback, promoção de uma
pré-visualização e cada vez que o site é desligado ou ligado fica registado, com o commit antes e depois, quem o pediu, quanto
tempo demorou e se correu bem. Ao contrário da lista de operações (que guarda o log), este registo é permanente e pequeno:
até 1000 entradas por projeto, apagadas só quando o projeto é eliminado."""
import re
import threading
import time

from fastapi import APIRouter, HTTPException

from . import store

router = APIRouter(prefix='/api')
KEEP = 1000
KINDS = {'deploy': 'Publicação', 'auto': 'Atualização automática', 'webhook': 'Push no GitHub', 'rollback': 'Rollback',
         'promote': 'Pré-visualização promovida', 'offline': 'Site offline', 'soon': 'Site em desenvolvimento', 'off': 'Site desligado por completo',
         'online': 'Site ligado'}
_ready = threading.Event()
_lock = threading.Lock()


def ensure():
    if _ready.is_set():
        return
    with _lock:
        if _ready.is_set():
            return
        with store.connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS site_deploys(id INTEGER PRIMARY KEY AUTOINCREMENT, site TEXT NOT NULL, kind TEXT NOT NULL,
                actor TEXT, status TEXT NOT NULL, created REAL NOT NULL, started REAL, finished REAL, branch TEXT, commit_before TEXT,
                commit_after TEXT, message TEXT, author TEXT, commit_date REAL, job_id TEXT, error TEXT)''')
            db.execute('CREATE INDEX IF NOT EXISTS site_deploys_site ON site_deploys(site, id)')
            if not db.execute("SELECT key FROM settings WHERE key='schema.site_deploys'").fetchone():
                backfill(db)
                db.execute("INSERT OR REPLACE INTO settings VALUES ('schema.site_deploys', '1')")
        _ready.set()


JOB_KIND = re.compile(r'site\.([a-z0-9][a-z0-9-]{0,62})\.(deploy|rollback|offline|promote)$')
RELEASE = re.compile(r'Release publicada: ([0-9a-f]{7,40}) · ([^\n]*)')


def backfill(db):
    """Primeira vez: as publicações que já estão na lista de operações passam para o histórico (com o commit lido do log)."""
    rows = db.execute("SELECT id, kind, status, created, finished, log FROM jobs WHERE kind LIKE 'site.%' ORDER BY created").fetchall()
    for job_id, kind, status, created, finished, log in rows:
        m = JOB_KIND.match(kind or '')
        if not m:
            continue
        site, what = m[1], m[2]
        log = log or ''
        if what == 'offline':
            what = 'online' if 'Site ligado' in log else 'offline'
        release = RELEASE.search(log)
        state = status if status in ('success', 'failed', 'interrupted') else 'interrupted'
        error = None
        if state == 'failed':
            error = next((line for line in reversed(log.strip().splitlines()) if line.strip() and not line.startswith(('✗', '─'))), '')[:500]
        db.execute('''INSERT INTO site_deploys(site, kind, actor, status, created, started, finished, commit_after, message, job_id, error)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)''', (site, what, '', state, created, created, finished, release[1] if release else None,
                                                (release[2] if release else '')[:300], job_id, error))


def begin(site_id, kind, actor=''):
    """Cria a entrada (em fila) antes de a operação entrar na fila; devolve o id."""
    ensure()
    site = store.site(site_id) or {}
    with store.connect() as db:
        cur = db.execute('INSERT INTO site_deploys(site, kind, actor, status, created, branch, commit_before) VALUES (?,?,?,?,?,?,?)',
                         (site_id, kind if kind in KINDS else 'deploy', (actor or '')[:80], 'queued', time.time(), site.get('branch'), site.get('commit')))
        return cur.lastrowid


def _commit_fields(site):
    info = site.get('commit_info') or {}
    date = info.get('date')
    if isinstance(date, str):
        try:
            from datetime import datetime
            date = datetime.fromisoformat(date.replace('Z', '+00:00')).timestamp()
        except ValueError:
            date = None
    return site.get('commit'), (info.get('message') or '')[:300], (info.get('author') or '')[:120], date


def wrap(entry, site_id, fn):
    """A função que a fila corre: marca o início, corre a operação e regista o resultado (o erro também, e volta a lançá-lo)."""
    def run(log):
        store.execute("UPDATE site_deploys SET status='running', started=? WHERE id=?", (time.time(), entry))
        try:
            out = fn(log)
        except Exception as exc:
            store.execute("UPDATE site_deploys SET status='failed', finished=?, error=? WHERE id=?", (time.time(), str(exc)[:500], entry))
            raise
        commit, message, author, date = _commit_fields(store.site(site_id) or {})
        store.execute("UPDATE site_deploys SET status='success', finished=?, commit_after=?, message=?, author=?, commit_date=? WHERE id=?",
                      (time.time(), commit, message, author, date, entry))
        prune(site_id)
        return out
    return run


def attach(entry, result):
    """Liga a entrada à operação; se a mesma operação já estava a correr, a entrada nova não conta (é a mesma publicação)."""
    if not isinstance(result, dict):
        return result
    if result.get('existing'):
        store.execute('DELETE FROM site_deploys WHERE id=?', (entry,))
    elif result.get('job_id'):
        store.execute('UPDATE site_deploys SET job_id=? WHERE id=?', (result['job_id'], entry))
    return result


def queue(enqueue, job_kind, site_id, kind, fn, actor='', unique=False):
    """Atalho: regista e põe na fila. Se a fila recusar, a entrada é retirada."""
    entry = begin(site_id, kind, actor)
    try:
        result = enqueue(job_kind, wrap(entry, site_id, fn), unique=unique) if unique else enqueue(job_kind, wrap(entry, site_id, fn))
    except Exception:
        store.execute('DELETE FROM site_deploys WHERE id=?', (entry,))
        raise
    return attach(entry, result)


def event(site_id, kind, actor='', status='success'):
    """Um acontecimento instantâneo (sem operação na fila)."""
    entry = begin(site_id, kind, actor)
    now = time.time()
    commit, message, author, date = _commit_fields(store.site(site_id) or {})
    store.execute('UPDATE site_deploys SET status=?, started=?, finished=?, commit_after=?, message=?, author=?, commit_date=? WHERE id=?',
                  (status, now, now, commit, message, author, date, entry))


def prune(site_id):
    store.execute('DELETE FROM site_deploys WHERE site=? AND id NOT IN (SELECT id FROM site_deploys WHERE site=? ORDER BY id DESC LIMIT ?)',
                  (site_id, site_id, KEEP))


def forget(site_id):
    ensure()
    store.execute('DELETE FROM site_deploys WHERE site=?', (site_id,))


def recover():
    """No arranque do painel: entradas que ficaram «em curso» (o painel reiniciou a meio) passam a interrompidas."""
    ensure()
    store.execute("UPDATE site_deploys SET status='interrupted', finished=COALESCE(finished, ?) WHERE status IN ('queued','running') AND created < ?",
                  (time.time(), time.time() - 5))


def history(site_id, limit=50, before=None):
    ensure()
    limit = max(1, min(200, int(limit)))
    args = [site_id]
    where = 'site=?'
    if before:
        where += ' AND id<?'
        args.append(int(before))
    rows = store.query(f'SELECT * FROM site_deploys WHERE {where} ORDER BY id DESC LIMIT ?', (*args, limit + 1))
    # o estado de uma operação que ainda está na fila vem da própria fila (pode ter acabado sem o painel ter registado)
    for r in rows:
        r['label'] = KINDS.get(r['kind'], r['kind'])
        r['duration'] = round(r['finished'] - r['started'], 1) if r.get('finished') and r.get('started') else None
    stats = store.query('''SELECT COUNT(*) AS total, SUM(status='success') AS success, SUM(status='failed') AS failed,
        MAX(CASE WHEN status='success' AND kind NOT IN ('offline','online') THEN finished END) AS last_success,
        AVG(CASE WHEN status='success' AND kind IN ('deploy','auto','webhook','promote') THEN finished-started END) AS avg_duration
        FROM site_deploys WHERE site=?''', (site_id,))[0]
    return {'items': rows[:limit], 'more': len(rows) > limit, 'stats': stats}


@router.get('/sites/{site_id}/deploys')
def site_deploys(site_id: str, limit: int = 50, before: int | None = None):
    if not store.site(site_id):
        raise HTTPException(404, 'Projeto não encontrado.')
    return history(site_id, limit, before)
