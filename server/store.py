# XDC Control - (c) 2026 X Delta Core - XDC-SIG:cdec4bafe50b49ad - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Local state. Secrets and sessions stay on the server, never in browser storage."""
import hashlib
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

DATA = Path(os.environ.get('XDC_DATA', str(Path(__file__).resolve().parents[1] / 'data')))
DATA.mkdir(parents=True, exist_ok=True)
if os.name != 'nt':
    DATA.chmod(0o700)


@contextmanager
def connect():
    db = sqlite3.connect(DATA / 'panel.sqlite', timeout=30)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA journal_mode=WAL')
    try:
        with db:
            yield db
    finally:
        db.close()


def init():
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, salt TEXT, password TEXT);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, csrf TEXT, expires REAL);
        CREATE TABLE IF NOT EXISTS sites(id TEXT PRIMARY KEY, config TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS metrics(time REAL PRIMARY KEY, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS metric_points(time REAL PRIMARY KEY, cpu REAL, memory REAL, disk REAL, rx REAL, tx REAL, read REAL, write REAL);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, kind TEXT, status TEXT, created REAL, finished REAL, log TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, time REAL, actor TEXT, action TEXT, detail TEXT);
        CREATE TABLE IF NOT EXISTS apis(id TEXT PRIMARY KEY, config TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS api_keys(id TEXT PRIMARY KEY, api_id TEXT, client TEXT, prefix TEXT, hash TEXT, scopes TEXT,
            rate INTEGER, quota INTEGER, ips TEXT, expires REAL, created REAL, revoked REAL, last_used REAL, used INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS domains(name TEXT PRIMARY KEY, config TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS zones(name TEXT PRIMARY KEY, config TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS api_usage(api_id TEXT, day TEXT, count INTEGER DEFAULT 0, denied INTEGER DEFAULT 0, PRIMARY KEY(api_id, day));
        CREATE INDEX IF NOT EXISTS api_keys_hash ON api_keys(hash);
        CREATE INDEX IF NOT EXISTS jobs_created ON jobs(created);
        CREATE INDEX IF NOT EXISTS audit_time ON audit(time);
        ''')
        columns = {row[1] for row in db.execute('PRAGMA table_info(sessions)')}
        for name, kind in [('created', 'REAL'), ('ip', 'TEXT'), ('agent', 'TEXT')]:
            if name not in columns:
                db.execute(f'ALTER TABLE sessions ADD COLUMN {name} {kind}')
        if not db.execute("SELECT key FROM settings WHERE key='schema.metric_points'").fetchone():
            db.execute('''INSERT OR IGNORE INTO metric_points
                SELECT time,json_extract(payload,'$.cpu'),json_extract(payload,'$.memory.percent'),json_extract(payload,'$.disk.percent'),
                json_extract(payload,'$.network.rx'),json_extract(payload,'$.network.tx'),json_extract(payload,'$.io.read'),json_extract(payload,'$.io.write')
                FROM metrics''')
            db.execute("INSERT INTO settings VALUES ('schema.metric_points', '1')")
        from . import accounts
        accounts.migrate(db)
    seal_existing_secrets()
    if not (DATA / 'setup-token').exists() and not query('SELECT id FROM users'):
        (DATA / 'setup-token').write_text(secrets.token_urlsafe(32), encoding='utf8')
        if os.name != 'nt':
            (DATA / 'setup-token').chmod(0o600)


def query(sql, args=()):
    with connect() as db:
        return [dict(r) for r in db.execute(sql, args).fetchall()]


def execute(sql, args=()):
    with connect() as db:
        db.execute(sql, args)


def setting(key, default=None):
    from . import vault
    rows = query('SELECT value FROM settings WHERE key=?', (key,))
    if not rows:
        return default
    value = json.loads(rows[0]['value'])
    return vault.unseal(value) if vault.is_secret(key) else value


def set_setting(key, value):
    """Os segredos (tokens, palavras-passe) são cifrados em repouso; ver vault.py."""
    from . import vault
    if vault.is_secret(key) and isinstance(value, str) and value:
        value = vault.seal(value)
    execute('INSERT OR REPLACE INTO settings VALUES (?,?)', (key, json.dumps(value)))


def seal_existing_secrets():
    """Migra segredos antigos guardados em claro para a forma cifrada. Devolve quantos foram migrados."""
    from . import vault
    count = 0
    for row in query('SELECT key, value FROM settings'):
        if not vault.is_secret(row['key']):
            continue
        value = json.loads(row['value'])
        if isinstance(value, str) and value and not vault.sealed(value):
            execute('UPDATE settings SET value=? WHERE key=?', (json.dumps(vault.seal(value)), row['key']))
            count += 1
    return count


def audit(action, detail='', actor='admin'):
    execute('INSERT INTO audit(time,actor,action,detail) VALUES (?,?,?,?)', (time.time(), actor, action, detail))


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()


def sites():
    return [json.loads(row['config']) for row in query('SELECT config FROM sites ORDER BY id')]


def site(site_id):
    return next((s for s in sites() if s['id'] == site_id), None)


def save_site(config):
    execute('INSERT OR REPLACE INTO sites VALUES (?,?)', (config['id'], json.dumps(config)))
