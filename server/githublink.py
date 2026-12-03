# XDC Control - (c) 2026 X Delta Core - XDC-SIG:33b11ea892089179 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Ligar a conta GitHub com «Entrar com o GitHub» (OAuth Device Flow) e listar todos os repositórios dessa conta.

O Device Flow não precisa de URL de retorno nem de segredo: o painel mostra um código, a pessoa autoriza em
github.com/login/device e o painel recebe o token. Só é preciso o Client ID público de uma OAuth App com «Device Flow»
ativo (Settings → Developer settings → OAuth Apps). O token resultante é guardado cifrado, como qualquer credencial.

O `device_code` nunca sai do servidor: o navegador só conhece um `flow` aleatório e o código curto de utilizador."""
import html
import json
import os
import re
import secrets
import threading
import time

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field

from . import gitops, store

router = APIRouter(prefix='/api/git')
DEVICE_URL = 'https://github.com/login/device/code'
TOKEN_URL = 'https://github.com/login/oauth/access_token'
CLIENT_ID = re.compile(r'[A-Za-z0-9._-]{12,40}')
SCOPES = {'repo': 'repo read:org', 'public': 'public_repo read:org'}
# Client ID público da OAuth App «XDC Control» (X-Delta-Core). Não é um segredo e vale para todas as instalações;
# pode ser substituído em Definições → GitHub. O Device Flow não usa Client Secret.
DEFAULT_CLIENT_ID = 'Ov23liap7KdgkJ1TQ9Zg'
AUTHORIZE_URL = 'https://github.com/login/oauth/authorize'
_web_states = {}
_flows = {}
_flows_lock = threading.Lock()
_repo_cache = {}


def client_id():
    return store.setting('github:oauth_client_id', '') or DEFAULT_CLIENT_ID


def _post(url, data):
    try:
        r = httpx.post(url, data=data, headers={'Accept': 'application/json', 'User-Agent': 'xdc-control'}, timeout=15)
    except httpx.HTTPError as exc:
        raise ValueError('Sem ligação ao GitHub: ' + exc.__class__.__name__) from exc
    try:
        return r.json()
    except ValueError:
        raise ValueError(f'Resposta inesperada do GitHub (HTTP {r.status_code}).')


def client_secret():
    return store.setting('github:oauth_client_secret', '') or ''


def origin_of(request: Request):
    return ((os.environ.get('XDC_ORIGIN') or '').split(',')[0].strip() or str(request.base_url)).rstrip('/')


@router.get('/oauth')
def oauth_state(request: Request):
    cid = client_id()
    # O login direto (sem código) precisa da OAuth App do próprio administrador: Client ID + Client Secret.
    return {'configured': bool(cid), 'client_id': cid, 'default': cid == DEFAULT_CLIENT_ID, 'scopes': list(SCOPES),
            'web_ready': bool(cid and client_secret() and cid != DEFAULT_CLIENT_ID), 'callback_url': origin_of(request) + '/api/git/oauth/callback'}


class ConfigIn(BaseModel):
    client_id: str = Field(max_length=60)
    client_secret: str | None = Field(None, max_length=120)


@router.post('/oauth/config')
def oauth_config(data: ConfigIn, request: Request):
    value = data.client_id.strip()
    if value and not CLIENT_ID.fullmatch(value):
        raise HTTPException(400, 'Client ID inválido. Copia-o da página da OAuth App (parece Iv1.… ou Ov23…).')
    secret = (data.client_secret or '').strip()
    if secret and not re.fullmatch(r'[A-Za-z0-9]{30,80}', secret):
        raise HTTPException(400, 'Client Secret inválido. Copia-o da página da OAuth App (40 caracteres).')
    store.set_setting('github:oauth_client_id', value)
    if secret:
        store.set_setting('github:oauth_client_secret', secret)
    elif not value or data.client_secret == '':
        store.execute('DELETE FROM settings WHERE key=?', ('github:oauth_client_secret',))
    store.audit('github.oauth.configured', ('removido' if not value else value[:6] + '…') + (' + secret' if secret else ''))
    return oauth_state(request)


class StartIn(BaseModel):
    scope: str = 'repo'


@router.post('/oauth/start')
def oauth_start(data: StartIn):
    cid = client_id()
    if not cid:
        raise HTTPException(409, 'Define primeiro o Client ID da OAuth App do GitHub.')
    if data.scope not in SCOPES:
        raise HTTPException(400, 'Âmbito inválido.')
    try:
        r = _post(DEVICE_URL, {'client_id': cid, 'scope': SCOPES[data.scope]})
    except ValueError as exc:
        raise HTTPException(502, str(exc))
    if 'device_code' not in r:
        msg = r.get('error_description') or r.get('error') or 'O GitHub recusou o pedido.'
        if r.get('error') == 'device_flow_disabled':
            msg = 'O Device Flow está desligado nesta OAuth App. Ativa «Enable Device Flow» nas definições da app no GitHub.'
        raise HTTPException(400, msg)
    flow = secrets.token_urlsafe(16)
    now = time.time()
    with _flows_lock:
        for k in [k for k, v in _flows.items() if v['expires'] < now]:
            _flows.pop(k)
        _flows[flow] = {'device_code': r['device_code'], 'interval': int(r.get('interval', 5)), 'expires': now + int(r.get('expires_in', 900)), 'next': now, 'scope': data.scope}
    return {'flow': flow, 'user_code': r['user_code'], 'verification_uri': r.get('verification_uri', 'https://github.com/login/device'),
            'interval': int(r.get('interval', 5)), 'expires_in': int(r.get('expires_in', 900))}


class PollIn(BaseModel):
    flow: str = Field(max_length=64)
    label: str = Field('', max_length=60)


@router.post('/oauth/poll')
def oauth_poll(data: PollIn):
    with _flows_lock:
        f = _flows.get(data.flow)
    if not f or f['expires'] < time.time():
        with _flows_lock:
            _flows.pop(data.flow, None)
        return {'status': 'expired', 'message': 'O código expirou. Começa de novo.'}
    if time.time() < f['next']:
        return {'status': 'pending', 'interval': f['interval']}
    try:
        r = _post(TOKEN_URL, {'client_id': client_id(), 'device_code': f['device_code'], 'grant_type': 'urn:ietf:params:oauth:grant-type:device_code'})
    except ValueError as exc:
        raise HTTPException(502, str(exc))
    err = r.get('error')
    if err == 'authorization_pending':
        f['next'] = time.time() + f['interval']
        return {'status': 'pending', 'interval': f['interval']}
    if err == 'slow_down':
        f['interval'] = int(r.get('interval', f['interval'] + 5))
        f['next'] = time.time() + f['interval']
        return {'status': 'pending', 'interval': f['interval']}
    if err in {'expired_token', 'token_expired'}:
        with _flows_lock:
            _flows.pop(data.flow, None)
        return {'status': 'expired', 'message': 'O código expirou. Começa de novo.'}
    if err == 'access_denied':
        with _flows_lock:
            _flows.pop(data.flow, None)
        return {'status': 'denied', 'message': 'A autorização foi recusada no GitHub.'}
    if not r.get('access_token'):
        raise HTTPException(400, r.get('error_description') or 'O GitHub não devolveu um token.')
    with _flows_lock:
        _flows.pop(data.flow, None)
    try:
        cred = gitops.add_credential(data.label, r['access_token'])
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    store.audit('github.oauth.linked', cred.get('login') or '')
    return {'status': 'ok', 'credential': cred}


# ---------------------------------------------------------------- repositories of a linked account
def _repo(r):
    return {'name': r.get('name'), 'full_name': r.get('full_name'), 'owner': (r.get('owner') or {}).get('login'), 'private': bool(r.get('private')),
            'fork': bool(r.get('fork')), 'archived': bool(r.get('archived')), 'description': (r.get('description') or '')[:200], 'language': r.get('language'),
            'default_branch': r.get('default_branch'), 'pushed_at': r.get('pushed_at'), 'url': r.get('html_url'), 'stars': r.get('stargazers_count', 0)}


def list_repositories(credential, max_pages=10):
    token = gitops.token_for(credential)
    if not token:
        raise ValueError('Credencial sem token.')
    hit = _repo_cache.get(credential)
    if hit and time.time() - hit[0] < 90:
        return hit[1]
    rows = []
    for page in range(1, max_pages + 1):
        r = gitops.gh('/user/repos', token, {'per_page': 100, 'page': page, 'sort': 'pushed', 'affiliation': 'owner,collaborator,organization_member'}, timeout=20)
        if r.status_code != 200:
            raise gitops.GitError(f'GitHub respondeu {r.status_code} ao listar repositórios.')
        batch = r.json()
        rows += [_repo(x) for x in batch if isinstance(x, dict)]
        if len(batch) < 100:
            break
    _repo_cache[credential] = (time.time(), rows)
    return rows


def account_info(credential, rows):
    """O que esta conta consegue ver: âmbitos, organizações e se os repositórios privados estão incluídos."""
    cred = next((c for c in gitops.credentials() if c['id'] == credential), {})
    scopes = [s.strip() for s in (cred.get('scopes') or '').split(',') if s.strip()]
    private = sum(1 for r in rows if r['private'])
    orgs = []
    try:
        r = gitops.gh('/user/orgs', gitops.token_for(credential))
        orgs = [o['login'] for o in r.json()] if r.status_code == 200 and isinstance(r.json(), list) else []
    except (gitops.GitError, ValueError):
        pass
    owners = {}
    for r in rows:
        owners[r['owner']] = owners.get(r['owner'], 0) + 1
    # Um token clássico só vê código privado com o âmbito «repo»; um fine-grained vê o que foi escolhido na criação.
    limited = (cred.get('kind') == 'classic' and 'repo' not in scopes) or (cred.get('kind') == 'fine-grained' and private == 0)
    return {'login': cred.get('login'), 'kind': cred.get('kind'), 'scopes': scopes, 'private': private, 'public': len(rows) - private, 'orgs': orgs, 'owners': owners,
            'private_access': not limited, 'purpose': cred.get('purpose'), 'client_id': client_id()}


@router.get('/repos')
def repos(credential: str, q: str = '', owner: str = '', refresh: bool = False):
    if refresh:
        _repo_cache.pop(credential, None)
    if any(c['id'] == credential and c.get('purpose') == 'panel' for c in gitops.credentials()):
        raise HTTPException(400, 'Esta credencial é interna e não serve para escolher repositórios.')
    try:
        rows = list_repositories(credential)
    except (ValueError, gitops.GitError) as exc:
        raise HTTPException(400, str(exc))
    info = account_info(credential, rows)
    needle = q.strip().lower()
    if owner:
        rows = [r for r in rows if r['owner'] == owner]
    if needle:
        rows = [r for r in rows if needle in (r['full_name'] or '').lower() or needle in (r['description'] or '').lower() or needle in (r['language'] or '').lower()]
    return {'total': len(rows), 'repos': rows[:500], 'account': info}


# ---------------------------------------------------------------- login direto (OAuth web flow, sem código)
class WebStartIn(BaseModel):
    scope: str = 'repo'
    label: str = Field('', max_length=60)
    popup: bool = True


@router.post('/oauth/web/start')
def oauth_web_start(data: WebStartIn, request: Request):
    """Devolve o endereço de autorização do GitHub. O `state` é de uso único e expira em 10 minutos."""
    cid = client_id()
    if not (cid and client_secret()):
        raise HTTPException(409, 'Define o Client ID e o Client Secret da tua OAuth App para entrar sem código.')
    if data.scope not in SCOPES:
        raise HTTPException(400, 'Âmbito inválido.')
    state = secrets.token_urlsafe(32)
    redirect = origin_of(request) + '/api/git/oauth/callback'
    now = time.time()
    with _flows_lock:
        for k in [k for k, v in _web_states.items() if v['expires'] < now]:
            _web_states.pop(k)
        _web_states[state] = {'redirect': redirect, 'label': data.label, 'popup': data.popup, 'expires': now + 600}
    from urllib.parse import urlencode
    query = urlencode({'client_id': cid, 'redirect_uri': redirect, 'scope': SCOPES[data.scope], 'state': state, 'allow_signup': 'false'})
    return {'url': f'{AUTHORIZE_URL}?{query}', 'callback_url': redirect}


def _finish(popup, ok, message='', login='', cid=''):
    """Página mínima que avisa a janela do painel (postMessage) e fecha. O CSP só permite scripts do próprio painel."""
    payload = html.escape(json.dumps({'xdc': 'github', 'ok': ok, 'message': message, 'login': login, 'credential': cid}), quote=True)
    if not popup:
        target = '/#settings/github?' + ('linked=' + login if ok else 'github_error=' + message.replace(' ', '+')[:120])
        return RedirectResponse(target, status_code=302)
    body = f'<!doctype html><html lang="pt"><meta charset="utf-8"><title>GitHub</title><body data-result="{payload}" style="font-family:system-ui;background:#0b0c0f;color:#f2f4f0;display:grid;place-items:center;min-height:100vh"><p>{html.escape("Conta ligada. Podes fechar esta janela." if ok else message)}</p><script src="/assets/oauth-done.js"></script></body></html>'
    return HTMLResponse(body)


@router.get('/oauth/callback')
def oauth_callback(request: Request, code: str = '', state: str = '', error: str = ''):
    with _flows_lock:
        s = _web_states.pop(state, None)
    if not s or s['expires'] < time.time():
        return _finish(True, False, 'Pedido expirado ou inválido. Volta ao painel e tenta de novo.')
    if error or not code:
        return _finish(s['popup'], False, 'A autorização foi recusada no GitHub.' if error == 'access_denied' else 'O GitHub não autorizou o acesso.')
    try:
        r = _post(TOKEN_URL, {'client_id': client_id(), 'client_secret': client_secret(), 'code': code, 'redirect_uri': s['redirect']})
    except ValueError as exc:
        return _finish(s['popup'], False, str(exc))
    if not r.get('access_token'):
        return _finish(s['popup'], False, r.get('error_description') or 'O GitHub recusou o código. Confirma o Client Secret.')
    try:
        cred = gitops.add_credential(s['label'], r['access_token'])
    except ValueError as exc:
        return _finish(s['popup'], False, str(exc))
    store.audit('github.oauth.linked', (cred.get('login') or '') + ' (web)')
    return _finish(s['popup'], True, login=cred.get('login') or '', cid=cred['id'])
