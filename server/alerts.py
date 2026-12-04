# XDC Control - (c) 2026 X Delta Core - XDC-SIG:6f418a2ab561ce09 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Alertas por email (SMTP) e Telegram.

Um ciclo em segundo plano avalia a lista de notificações do servidor (CPU, disco, certificados, serviços falhados,
operações falhadas, reinício pendente…) e envia só o que é novo: cada alerta tem um intervalo mínimo entre repetições
(por omissão 6 h). As palavras-passe SMTP e o token do bot ficam cifrados em repouso e nunca voltam ao navegador."""
import smtplib
import ssl
import time
from email.message import EmailMessage

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import store

router = APIRouter(prefix='/api')
DEFAULT = {'enabled': False, 'levels': ['warning', 'danger'], 'cooldown_hours': 6,
           'email': {'enabled': False, 'host': '', 'port': 587, 'security': 'starttls', 'username': '', 'sender': '', 'to': ''},
           'telegram': {'enabled': False, 'chat_id': ''}}


def config():
    saved = store.setting('alerts:config', {}) or {}
    return {**DEFAULT, **saved, 'email': {**DEFAULT['email'], **saved.get('email', {})}, 'telegram': {**DEFAULT['telegram'], **saved.get('telegram', {})}}


def public_config():
    return {**config(), 'smtp_password_set': bool(store.setting('alerts:smtp_password')), 'telegram_token_set': bool(store.setting('alerts:telegram_token'))}


class EmailIn(BaseModel):
    enabled: bool = False
    host: str = Field('', max_length=200)
    port: int = Field(587, ge=1, le=65535)
    security: str = 'starttls'
    username: str = Field('', max_length=200)
    sender: str = Field('', max_length=200)
    to: str = Field('', max_length=500)
    password: str | None = Field(None, max_length=500)


class TelegramIn(BaseModel):
    enabled: bool = False
    chat_id: str = Field('', max_length=40)
    token: str | None = Field(None, max_length=200)


class AlertsIn(BaseModel):
    enabled: bool = False
    levels: list[str] = ['warning', 'danger']
    cooldown_hours: int = Field(6, ge=1, le=168)
    email: EmailIn = EmailIn()
    telegram: TelegramIn = TelegramIn()


def _brand():
    from . import panel
    return panel.brand_name()


def send_email(subject, body, cfg=None):
    cfg = cfg or config()
    e = cfg['email']
    recipients = [x.strip() for x in e['to'].split(',') if x.strip()]
    if not (e['host'] and e['sender'] and recipients):
        raise ValueError('Preenche servidor SMTP, remetente e destinatários.')
    msg = EmailMessage()
    msg['Subject'], msg['From'], msg['To'] = subject, e['sender'], ', '.join(recipients)
    msg.set_content(body)
    password = store.setting('alerts:smtp_password', '')
    context = ssl.create_default_context()
    try:
        if e['security'] == 'ssl':
            server = smtplib.SMTP_SSL(e['host'], e['port'], timeout=20, context=context)
        else:
            server = smtplib.SMTP(e['host'], e['port'], timeout=20)
            if e['security'] == 'starttls':
                server.starttls(context=context)
        with server:
            if e['username']:
                server.login(e['username'], password)
            server.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        raise ValueError(f'Falha no envio de email: {exc.__class__.__name__}: {exc}') from exc


def send_telegram(text, cfg=None):
    cfg = cfg or config()
    token, chat = store.setting('alerts:telegram_token', ''), cfg['telegram']['chat_id']
    if not token or not chat:
        raise ValueError('Indica o token do bot e o ID do chat.')
    try:
        r = httpx.post(f'https://api.telegram.org/bot{token}/sendMessage', json={'chat_id': chat, 'text': text[:3900], 'disable_web_page_preview': True}, timeout=15)
    except httpx.HTTPError as exc:
        raise ValueError('Sem ligação ao Telegram: ' + exc.__class__.__name__) from exc
    if not r.is_success or not r.json().get('ok'):
        raise ValueError('O Telegram recusou a mensagem: ' + (r.json().get('description', f'HTTP {r.status_code}') if r.headers.get('content-type', '').startswith('application/json') else f'HTTP {r.status_code}'))


def dispatch(subject, body, cfg=None):
    """Envia por todos os canais ativos. Devolve {canal: None|erro}."""
    cfg = cfg or config()
    results = {}
    if cfg['email']['enabled']:
        try:
            send_email(subject, body, cfg)
            results['email'] = None
        except ValueError as exc:
            results['email'] = str(exc)
    if cfg['telegram']['enabled']:
        try:
            send_telegram(f'{subject}\n\n{body}', cfg)
            results['telegram'] = None
        except ValueError as exc:
            results['telegram'] = str(exc)
    return results


def pending_alerts(items, cfg, sent, now=None):
    """Seleciona as notificações que devem ser enviadas agora (nível escolhido e fora do intervalo de repetição)."""
    now = now or time.time()
    gap = cfg['cooldown_hours'] * 3600
    return [i for i in items if i.get('level') in cfg['levels'] and now - sent.get(i['id'], 0) >= gap]


def evaluate_once():
    cfg = config()
    if not cfg['enabled'] or not (cfg['email']['enabled'] or cfg['telegram']['enabled']):
        return 0
    from . import features
    sent = store.setting('alerts:sent', {}) or {}
    due = pending_alerts(features.notifications(), cfg, sent)
    if not due:
        return 0
    host = __import__('socket').gethostname()
    body = '\n\n'.join(f"[{i['level'].upper()}] {i['title']}\n{i['detail']}" for i in due)
    results = dispatch(f'{_brand()} · {host}: {len(due)} alerta(s)', body, cfg)
    now = time.time()
    if any(err is None for err in results.values()):
        sent.update({i['id']: now for i in due})
        store.set_setting('alerts:sent', {k: v for k, v in sent.items() if now - v < 7 * 86400})
    history = store.setting('alerts:history', []) or []
    history.insert(0, {'time': now, 'count': len(due), 'titles': [i['title'] for i in due][:5], 'results': results})
    store.set_setting('alerts:history', history[:30])
    return len(due)


@router.get('/alerts')
def alerts_get():
    return {**public_config(), 'history': store.setting('alerts:history', []) or []}


@router.post('/alerts')
def alerts_set(data: AlertsIn):
    if any(level not in {'info', 'update', 'warning', 'danger'} for level in data.levels):
        raise HTTPException(400, 'Nível inválido.')
    if data.email.security not in {'starttls', 'ssl', 'none'}:
        raise HTTPException(400, 'Segurança SMTP inválida.')
    old = config()
    email = data.email.model_dump(exclude={'password'})
    telegram = data.telegram.model_dump(exclude={'token'})
    store.set_setting('alerts:config', {'enabled': data.enabled, 'levels': data.levels, 'cooldown_hours': data.cooldown_hours, 'email': email, 'telegram': telegram})
    if data.email.password:
        store.set_setting('alerts:smtp_password', data.email.password)
    if data.telegram.token:
        store.set_setting('alerts:telegram_token', data.telegram.token)
    store.audit('alerts.updated', f"email={'on' if email['enabled'] else 'off'} telegram={'on' if telegram['enabled'] else 'off'}")
    return alerts_get()


class TestIn(BaseModel):
    channel: str


@router.post('/alerts/test')
def alerts_test(data: TestIn):
    cfg = config()
    try:
        if data.channel == 'email':
            send_email(f'{_brand()} · teste de alerta', 'Este é um email de teste. Os alertas do servidor chegam a este endereço.', cfg)
        elif data.channel == 'telegram':
            send_telegram(f'{_brand()} · teste de alerta\n\nOs alertas do servidor chegam a este chat.', cfg)
        else:
            raise HTTPException(400, 'Canal inválido.')
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    store.set_setting('alerts:tested', {**(store.setting('alerts:tested') or {}), data.channel: time.time()})   # o assistente «Servidor pronto» confirma o canal
    store.audit('alerts.test', data.channel)
    return {'ok': True}
