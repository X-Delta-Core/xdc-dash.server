# XDC Control - (c) 2026 X Delta Core - XDC-SIG:6f418a2ab561ce09 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Alertas por email (SMTP), Telegram e webhook (genérico com assinatura HMAC, Discord, Slack, Microsoft Teams, ntfy, Gotify).

Um ciclo em segundo plano avalia a lista de notificações do servidor (CPU, disco, certificados, serviços falhados,
operações falhadas, reinício pendente…) e envia só o que é novo: cada alerta tem um intervalo mínimo entre repetições
(por omissão 6 h). As palavras-passe SMTP, o token do bot, o endereço do webhook (os do Discord/Slack levam o token no
próprio URL) e o segredo da assinatura ficam cifrados em repouso e nunca voltam ao navegador."""
import hashlib
import hmac
import json
import smtplib
import ssl
import time
from urllib.parse import urlsplit
from email.message import EmailMessage

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from . import store

router = APIRouter(prefix='/api')
DEFAULT = {'enabled': False, 'levels': ['warning', 'danger'], 'cooldown_hours': 6,
           'email': {'enabled': False, 'host': '', 'port': 587, 'security': 'starttls', 'username': '', 'sender': '', 'to': ''},
           'telegram': {'enabled': False, 'chat_id': ''},
           'webhook': {'enabled': False, 'kind': 'generic', 'host': ''}}
WEBHOOK_KINDS = ('generic', 'discord', 'slack', 'teams', 'ntfy', 'gotify')
CHANNELS = ('email', 'telegram', 'webhook')


def config():
    saved = store.setting('alerts:config', {}) or {}
    return {**DEFAULT, **saved, **{c: {**DEFAULT[c], **saved.get(c, {})} for c in CHANNELS}}


def any_channel(cfg):
    return any(cfg[c]['enabled'] for c in CHANNELS)


def public_config():
    return {**config(), 'smtp_password_set': bool(store.setting('alerts:smtp_password')), 'telegram_token_set': bool(store.setting('alerts:telegram_token')),
            'webhook_url_set': bool(store.setting('alerts:webhook_url')), 'webhook_secret_set': bool(store.setting('alerts:webhook_secret'))}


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


class WebhookIn(BaseModel):
    enabled: bool = False
    kind: str = Field('generic', pattern='^(generic|discord|slack|teams|ntfy|gotify)$')
    url: str | None = Field(None, max_length=1000)          # vazio: mantém o guardado
    secret: str | None = Field(None, max_length=300)       # genérico: chave HMAC; Gotify: token da aplicação; ntfy: token de acesso


class AlertsIn(BaseModel):
    enabled: bool = False
    levels: list[str] = ['warning', 'danger']
    cooldown_hours: int = Field(6, ge=1, le=168)
    email: EmailIn = EmailIn()
    telegram: TelegramIn = TelegramIn()
    webhook: WebhookIn = WebhookIn()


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


def check_webhook_url(url):
    """Só HTTPS (ntfy e Gotify próprios podem estar na rede local em HTTP). Nada de credenciais no URL do utilizador."""
    parts = urlsplit(url or '')
    if parts.scheme not in ('https', 'http') or not parts.hostname or parts.username or parts.password:
        raise ValueError('Indica um endereço https:// válido para o webhook.')
    return url


def webhook_request(kind, url, subject, body, level='warning', secret=''):
    """(url, cabeçalhos, corpo em bytes) para cada serviço. Puro: testável sem rede."""
    text = f'{subject}\n\n{body}'
    if kind == 'discord':
        payload = {'content': text[:1990], 'allowed_mentions': {'parse': []}}
    elif kind == 'slack':
        payload = {'text': text[:3900]}
    elif kind == 'teams':
        payload = {'text': text[:20000].replace('\n', '\n\n')}
    elif kind == 'ntfy':
        headers = {'Title': subject.encode('utf-8', 'ignore').decode('latin-1', 'ignore')[:200], 'Priority': '5' if level == 'danger' else '4', 'Tags': 'warning'}
        if secret:
            headers['Authorization'] = f'Bearer {secret}'
        return url, headers, body[:4000].encode()
    elif kind == 'gotify':
        payload = {'title': subject[:200], 'message': body[:8000], 'priority': 8 if level == 'danger' else 5}
        return url.rstrip('/') + ('' if url.rstrip('/').endswith('/message') else '/message'), {'Content-Type': 'application/json', 'X-Gotify-Key': secret}, json.dumps(payload).encode()
    else:
        payload = {'event': 'alert', 'subject': subject, 'body': body, 'level': level, 'time': int(time.time()), 'source': _brand()}
    data = json.dumps(payload, ensure_ascii=False).encode()
    headers = {'Content-Type': 'application/json'}
    if kind == 'generic' and secret:
        # quem recebe confirma que veio deste painel: HMAC-SHA256 do corpo com o segredo partilhado
        headers['X-XDC-Signature'] = 'sha256=' + hmac.new(secret.encode(), data, hashlib.sha256).hexdigest()
    return url, headers, data


def send_webhook(subject, body, cfg=None, level='warning'):
    cfg = cfg or config()
    url = store.setting('alerts:webhook_url', '')
    if not url:
        raise ValueError('Indica o endereço do webhook.')
    kind = cfg['webhook'].get('kind') if cfg['webhook'].get('kind') in WEBHOOK_KINDS else 'generic'
    target, headers, data = webhook_request(kind, check_webhook_url(url), subject, body, level, store.setting('alerts:webhook_secret', '') or '')
    try:
        r = httpx.post(target, content=data, headers=headers, timeout=15, follow_redirects=False)
    except httpx.HTTPError as exc:
        raise ValueError('Sem ligação ao webhook: ' + exc.__class__.__name__) from exc
    if not r.is_success:
        raise ValueError(f'O webhook respondeu HTTP {r.status_code}.')


def maintenance(now=None):
    """0.9.1 · Janela de manutenção ativa ({until, reason, by, started}) ou None. Durante ela não sai nenhum alerta."""
    m = store.setting('alerts:maintenance') or None
    return m if m and m.get('until', 0) > (now or time.time()) else None


def dispatch(subject, body, cfg=None, level='warning'):
    """Envia por todos os canais ativos. Devolve {canal: None|erro}. Numa janela de manutenção não envia nada."""
    cfg = cfg or config()
    results = {}
    if maintenance():
        return {'maintenance': 'Em manutenção: alerta não enviado.'}
    if cfg['webhook']['enabled']:
        try:
            send_webhook(subject, body, cfg, level)
            results['webhook'] = None
        except ValueError as exc:
            results['webhook'] = str(exc)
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
    if not cfg['enabled'] or not any_channel(cfg) or maintenance():
        return 0                          # em manutenção: o que continuar por resolver sai quando a janela acabar
    from . import features
    sent = store.setting('alerts:sent', {}) or {}
    due = pending_alerts(features.notifications(), cfg, sent)
    if not due:
        return 0
    host = __import__('socket').gethostname()
    body = '\n\n'.join(f"[{i['level'].upper()}] {i['title']}\n{i['detail']}" for i in due)
    results = dispatch(f"{_brand()} · {host}: {len(due)} {'alerta' if len(due) == 1 else 'alertas'}", body, cfg,
                       'danger' if any(i['level'] == 'danger' for i in due) else 'warning')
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
    return {**public_config(), 'history': store.setting('alerts:history', []) or [], 'maintenance': maintenance()}


class MaintenanceIn(BaseModel):
    minutes: int = Field(..., ge=5, le=7 * 24 * 60)
    reason: str = Field('', max_length=140)


@router.post('/alerts/maintenance')
def maintenance_start(data: MaintenanceIn, request: Request):
    """Silencia os alertas durante um trabalho planeado (atualizações, migrações). Acaba sozinha."""
    from . import accounts
    user = (accounts.current_user(request) or {}).get('username') or 'admin'
    now = time.time()
    m = {'started': now, 'until': now + data.minutes * 60, 'reason': data.reason.strip(), 'by': user}
    store.set_setting('alerts:maintenance', m)
    store.audit('alerts.maintenance.start', f"{data.minutes} min · {m['reason']}"[:300], actor=user)
    return {'ok': True, 'maintenance': m}


@router.delete('/alerts/maintenance')
def maintenance_end(request: Request):
    from . import accounts
    store.set_setting('alerts:maintenance', None)
    store.audit('alerts.maintenance.end', '', actor=(accounts.current_user(request) or {}).get('username') or 'admin')
    return {'ok': True, 'maintenance': None}


@router.post('/alerts')
def alerts_set(data: AlertsIn):
    if any(level not in {'info', 'update', 'warning', 'danger'} for level in data.levels):
        raise HTTPException(400, 'Nível inválido.')
    if data.email.security not in {'starttls', 'ssl', 'none'}:
        raise HTTPException(400, 'Segurança SMTP inválida.')
    email = data.email.model_dump(exclude={'password'})
    telegram = data.telegram.model_dump(exclude={'token'})
    url = (data.webhook.url or '').strip()
    if url:
        try:
            check_webhook_url(url)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
    if data.webhook.enabled and not (url or store.setting('alerts:webhook_url')):
        raise HTTPException(400, 'Indica o endereço do webhook.')
    webhook = {'enabled': data.webhook.enabled, 'kind': data.webhook.kind, 'host': urlsplit(url).hostname if url else config()['webhook'].get('host', '')}
    store.set_setting('alerts:config', {'enabled': data.enabled, 'levels': data.levels, 'cooldown_hours': data.cooldown_hours, 'email': email, 'telegram': telegram, 'webhook': webhook})
    if data.email.password:
        store.set_setting('alerts:smtp_password', data.email.password)
    if data.telegram.token:
        store.set_setting('alerts:telegram_token', data.telegram.token)
    if url:
        store.set_setting('alerts:webhook_url', url)
    if data.webhook.secret is not None and data.webhook.secret.strip():
        store.set_setting('alerts:webhook_secret', data.webhook.secret.strip())
    store.audit('alerts.updated', ' '.join(f"{c}={'on' if v['enabled'] else 'off'}" for c, v in (('email', email), ('telegram', telegram), ('webhook', webhook))))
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
        elif data.channel == 'webhook':
            send_webhook(f'{_brand()} · teste de alerta', 'Os alertas do servidor chegam a este canal.', cfg)
        else:
            raise HTTPException(400, 'Canal inválido.')
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    store.set_setting('alerts:tested', {**(store.setting('alerts:tested') or {}), data.channel: time.time()})   # o assistente «Servidor pronto» confirma o canal
    store.audit('alerts.test', data.channel)
    return {'ok': True}
