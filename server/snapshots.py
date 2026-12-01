# XDC Control - (c) 2026 X Delta Core - XDC-SIG:ae3890b6db9cb672 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Cópias do painel: base de dados (contas, definições, projetos, domínios), chave de cifra, marca e, se quiseres, os ficheiros partilhados dos sites.

- Cria-se à mão, antes de cada atualização do painel e (opcional) com palavra-passe: o ficheiro fica cifrado (scrypt + Fernet).
- A base de dados é copiada com a API de backup do SQLite, por isso a cópia é consistente mesmo com o painel a trabalhar.
- Restaurar guarda primeiro uma cópia do estado atual, valida a base de dados e só depois substitui; o painel reinicia sozinho."""
import base64
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import tarfile
import tempfile
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import store, system

router = APIRouter(prefix='/api/panel/snapshots')
MAGIC = b'XDCB1'
KEEP = 8
MAX_ENCRYPT = 400 * 1024 * 1024
SITE_FILE_LIMIT = 200 * 1024 * 1024


def folder():
    path = store.DATA / 'panel-snapshots'
    path.mkdir(parents=True, exist_ok=True)
    path.chmod(0o700)
    return path


def _core():
    from . import app
    return app


def _key(passphrase, salt):
    from cryptography.fernet import Fernet
    return Fernet(base64.urlsafe_b64encode(hashlib.scrypt(passphrase.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)))


def _sites_root():
    from . import deploy
    return deploy.ROOT


def _www_root():
    from . import zones
    return zones.WWW_ROOT


def create(reason='manual', include_sites=False, passphrase='', log=print):
    """Cria a cópia e devolve o nome do ficheiro."""
    stamp = time.strftime('%Y%m%d-%H%M%S')
    slug = re.sub(r'[^a-z0-9]+', '-', reason.lower()).strip('-')[:24] or 'manual'
    name = f'{stamp}-{slug}.tar.gz' + ('.enc' if passphrase else '')
    target = folder() / name
    with tempfile.TemporaryDirectory(prefix='xdc-snap-') as tmp:
        tmp = Path(tmp)
        src = sqlite3.connect(store.DATA / 'panel.sqlite', timeout=30)
        dst = sqlite3.connect(tmp / 'panel.sqlite')
        with dst:
            src.backup(dst)
        src.close(); dst.close()
        manifest = {'created': time.time(), 'reason': reason, 'include_sites': include_sites, 'format': 1}
        archive = tmp / 'snapshot.tar.gz'
        skipped = 0
        with tarfile.open(archive, 'w:gz') as tar:
            tar.add(tmp / 'panel.sqlite', arcname='data/panel.sqlite')
            for item in ('secret.key', 'branding'):
                if (store.DATA / item).exists():
                    tar.add(store.DATA / item, arcname=f'data/{item}')
            if include_sites:
                for site in sorted(p for p in _sites_root().glob('*/shared') if p.is_dir()):
                    for f in site.rglob('*'):
                        if f.is_symlink() or not f.is_file():
                            continue
                        if f.stat().st_size > SITE_FILE_LIMIT:
                            skipped += 1
                            continue
                        tar.add(f, arcname=f'sites/{site.parent.name}/shared/{f.relative_to(site).as_posix()}')
                www = _www_root()
                if www.exists():
                    for f in www.rglob('*'):
                        if not f.is_symlink() and f.is_file() and f.stat().st_size <= SITE_FILE_LIMIT:
                            tar.add(f, arcname=f'www/{f.relative_to(www).as_posix()}')
            manifest['skipped_large_files'] = skipped
            raw = json.dumps(manifest).encode()
            info = tarfile.TarInfo('manifest.json'); info.size = len(raw); info.mtime = time.time()
            tar.addfile(info, io.BytesIO(raw))
        if passphrase:
            if archive.stat().st_size > MAX_ENCRYPT:
                raise ValueError('A cópia é grande demais para cifrar (máximo 400 MB). Cria-a sem palavra-passe ou sem os ficheiros dos sites.')
            salt = os.urandom(16)
            target.write_bytes(MAGIC + salt + _key(passphrase, salt).encrypt(archive.read_bytes()))
        else:
            shutil.copyfile(archive, target)
    target.chmod(0o600)
    for old in sorted(folder().iterdir(), key=lambda p: p.stat().st_mtime)[:-KEEP]:
        old.unlink(missing_ok=True)
    log(f'Cópia criada: {name} ({target.stat().st_size // 1024} KB)')
    return name


def listing():
    rows = []
    for p in sorted(folder().iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if p.is_file() and p.name.endswith(('.tar.gz', '.tar.gz.enc')):
            reason = p.name.split('-', 2)[-1].split('.tar')[0]
            rows.append({'name': p.name, 'size': p.stat().st_size, 'created': p.stat().st_mtime, 'encrypted': p.name.endswith('.enc'), 'reason': reason})
    return rows


def _open(path: Path, passphrase=''):
    data = path.read_bytes()
    if data.startswith(MAGIC):
        if not passphrase:
            raise HTTPException(400, 'Esta cópia está cifrada: indica a palavra-passe com que foi criada.')
        try:
            data = _key(passphrase, data[len(MAGIC):len(MAGIC) + 16]).decrypt(data[len(MAGIC) + 16:])
        except Exception:
            raise HTTPException(400, 'Palavra-passe da cópia incorreta.')
    return tarfile.open(fileobj=io.BytesIO(data), mode='r:gz')


def _safe(member: tarfile.TarInfo):
    n = member.name
    return (member.isfile() or member.isdir()) and not n.startswith('/') and '..' not in Path(n).parts and (n == 'manifest.json' or n.split('/')[0] in {'data', 'sites', 'www'})


def restore(name, passphrase='', log=print):
    path = folder() / name
    if not re.fullmatch(r'[A-Za-z0-9._-]+', name) or not path.is_file():
        raise HTTPException(404, 'Cópia não encontrada.')
    with _open(path, passphrase) as tar:
        members = [m for m in tar.getmembers() if _safe(m)]
        names = {m.name for m in members}
        if 'data/panel.sqlite' not in names:
            raise HTTPException(400, 'Este ficheiro não é uma cópia válida do painel.')
        with tempfile.TemporaryDirectory(prefix='xdc-restore-') as tmp:
            tmp = Path(tmp)
            candidate = tmp / 'panel.sqlite'
            candidate.write_bytes(tar.extractfile('data/panel.sqlite').read())
            check = sqlite3.connect(candidate)
            ok = check.execute('PRAGMA integrity_check').fetchone()[0] == 'ok' and check.execute("SELECT count(*) FROM sqlite_master WHERE name='settings'").fetchone()[0] == 1
            check.close()
            if not ok:
                raise HTTPException(400, 'A base de dados da cópia está danificada; nada foi alterado.')
            before = create('antes-de-restaurar', include_sites=False, log=log)
            log(f'Estado atual guardado em {before}')
            shutil.copyfile(candidate, store.DATA / 'panel.sqlite.new')
            os.replace(store.DATA / 'panel.sqlite.new', store.DATA / 'panel.sqlite')
            for ext in ('-wal', '-shm'):
                (store.DATA / f'panel.sqlite{ext}').unlink(missing_ok=True)
        for m in members:
            if m.name == 'data/secret.key' and m.isfile():
                (store.DATA / 'secret.key').write_bytes(tar.extractfile(m).read()); (store.DATA / 'secret.key').chmod(0o600)
            elif m.name.startswith('data/branding/') and m.isfile():
                dest = store.DATA / m.name[5:]; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(tar.extractfile(m).read())
            elif m.name.startswith('sites/') and m.isfile():
                parts = Path(m.name).parts
                if len(parts) > 3 and parts[2] == 'shared' and re.fullmatch(r'[a-z0-9][a-z0-9_.-]*', parts[1]):
                    dest = _sites_root() / parts[1] / 'shared' / Path(*parts[3:]); dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(tar.extractfile(m).read())
            elif m.name.startswith('www/') and m.isfile():
                dest = _www_root() / Path(*Path(m.name).parts[1:]); dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(tar.extractfile(m).read())
    log('Cópia restaurada. O painel vai reiniciar para carregar os dados.')


class CreateIn(BaseModel):
    include_sites: bool = False
    passphrase: str = Field('', max_length=200)


@router.get('')
def snapshots_list():
    return {'snapshots': listing(), 'keep': KEEP, 'folder': str(folder())}


@router.post('')
def snapshots_create(data: CreateIn):
    if data.passphrase and len(data.passphrase) < 8:
        raise HTTPException(400, 'A palavra-passe da cópia deve ter pelo menos 8 caracteres.')
    store.audit('snapshot.create', 'com ficheiros dos sites' if data.include_sites else 'dados do painel')
    return _core().enqueue('snapshot.create', lambda log: create('manual', data.include_sites, data.passphrase, log))


class RestoreIn(BaseModel):
    passphrase: str = Field('', max_length=200)


@router.post('/{name}/restore')
def snapshots_restore(name: str, data: RestoreIn):
    store.audit('snapshot.restore', name)

    def perform(log):
        restore(name, data.passphrase, log)
        if system.LINUX and system.capabilities()['privileged'] and shutil.which('systemd-run'):
            system.run(['systemd-run', '--on-active=3s', 'systemctl', 'restart', 'xdc-panel'])
    return _core().enqueue('snapshot.restore', perform)


@router.get('/{name}/download')
def snapshots_download(name: str):
    path = folder() / name
    if not re.fullmatch(r'[A-Za-z0-9._-]+', name) or not path.is_file():
        raise HTTPException(404, 'Cópia não encontrada.')
    store.audit('snapshot.download', name)
    return FileResponse(path, filename=name)


@router.delete('/{name}')
def snapshots_delete(name: str):
    path = folder() / name
    if not re.fullmatch(r'[A-Za-z0-9._-]+', name) or not path.is_file():
        raise HTTPException(404, 'Cópia não encontrada.')
    path.unlink()
    store.audit('snapshot.delete', name)
    return {'ok': True}
