# XDC Control - (c) 2026 X Delta Core - XDC-SIG:024ff5af867f340c - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Entrada pelo Cloudflare Access (Zero Trust): o painel confia no login que a Cloudflare já fez.

Com o painel atrás de um Cloudflare Tunnel protegido por uma aplicação Access, cada pedido traz o cabeçalho
Cf-Access-Jwt-Assertion: um JWT assinado pela Cloudflare com o email de quem passou o login (código por email, Google…).
O painel verifica a assinatura com as chaves públicas da equipa, o emissor, a aplicação (aud) e a validade, e abre a
sessão do utilizador associado a esse email, sem pedir a palavra-passe do painel. Sem JWT válido nada muda: continua o
login normal (e o «acesso só por túnel SSH», se estiver ligado).

    XDC_CF_ACCESS_TEAM=equipa                 a equipa Zero Trust (https://equipa.cloudflareaccess.com)
    XDC_CF_ACCESS_AUD=etiqueta                a «Application Audience (AUD) Tag» da aplicação Access (várias separadas por vírgula)
    XDC_CF_ACCESS_USERS=email=utilizador,…    que conta do painel abre cada email; «*=utilizador» para qualquer email aceite pela Access
"""
import base64
import json
import os
import re
import threading
import time

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

HEADER = 'cf-access-jwt-assertion'
LEEWAY = 60
_keys = {'at': 0.0, 'team': '', 'keys': {}}
_lock = threading.Lock()


def config():
    team = os.environ.get('XDC_CF_ACCESS_TEAM', '').strip().lower()
    auds = [a.strip() for a in os.environ.get('XDC_CF_ACCESS_AUD', '').split(',') if a.strip()]
    users = {}
    for part in os.environ.get('XDC_CF_ACCESS_USERS', '').split(','):
        email, _, user = part.strip().rpartition('=')
        if email and user:
            users[email.strip().lower()] = user.strip()
    if not re.fullmatch(r'[a-z0-9-]{1,63}', team) or not auds or not users:
        return None
    return {'team': team, 'issuer': f'https://{team}.cloudflareaccess.com', 'auds': auds, 'users': users}


def _b64(text):
    return base64.urlsafe_b64decode(text + '=' * (-len(text) % 4))


def _fetch_keys(cfg, force=False):
    """Chaves públicas da equipa, guardadas uma hora; pedidas outra vez se aparecer uma chave nova (rotação)."""
    with _lock:
        fresh = _keys['team'] == cfg['team'] and time.time() - _keys['at'] < 3600
        if fresh and not force:
            return _keys['keys']
        if force and time.time() - _keys['at'] < 30:      # nunca mais de um pedido a cada 30 s
            return _keys['keys']
        found = {}
        try:
            r = httpx.get(cfg['issuer'] + '/cdn-cgi/access/certs', timeout=8)
            r.raise_for_status()
            for k in r.json().get('keys', []):
                if k.get('kty') == 'RSA' and k.get('kid'):
                    n, e = int.from_bytes(_b64(k['n']), 'big'), int.from_bytes(_b64(k['e']), 'big')
                    found[k['kid']] = rsa.RSAPublicNumbers(e, n).public_key()
        except (httpx.HTTPError, ValueError, KeyError):
            return _keys['keys'] if _keys['team'] == cfg['team'] else {}
        _keys.update(at=time.time(), team=cfg['team'], keys=found)
        return found


def verify(token, cfg=None, now=None):
    """Devolve as claims do JWT se for da Cloudflare Access desta equipa e aplicação, válido agora; senão None."""
    cfg = cfg or config()
    if not cfg or not token or token.count('.') != 2:
        return None
    try:
        head_raw, body_raw, sig_raw = token.split('.')
        head, claims, sig = json.loads(_b64(head_raw)), json.loads(_b64(body_raw)), _b64(sig_raw)
    except (ValueError, TypeError):
        return None
    if head.get('alg') != 'RS256' or not head.get('kid'):
        return None
    keys = _fetch_keys(cfg)
    key = keys.get(head['kid']) or _fetch_keys(cfg, force=True).get(head['kid'])
    if not key:
        return None
    try:
        key.verify(sig, f'{head_raw}.{body_raw}'.encode(), padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature:
        return None
    now = now or time.time()
    aud = claims.get('aud')
    auds = aud if isinstance(aud, list) else [aud]
    if claims.get('iss') != cfg['issuer'] or not any(a in cfg['auds'] for a in auds):
        return None
    if not isinstance(claims.get('exp'), (int, float)) or claims['exp'] < now - LEEWAY:
        return None
    if isinstance(claims.get('nbf'), (int, float)) and claims['nbf'] > now + LEEWAY:
        return None
    return claims


def username_for(headers, cookies=None):
    """(utilizador do painel, email) para um pedido com login Access válido, ou (None, None)."""
    cfg = config()
    if not cfg:
        return None, None
    token = headers.get(HEADER) or (cookies or {}).get('CF_Authorization', '')
    claims = verify(token, cfg)
    email = str((claims or {}).get('email') or '').strip().lower()
    if not email:
        return None, None
    user = cfg['users'].get(email) or cfg['users'].get('*')
    return (user, email) if user else (None, None)
