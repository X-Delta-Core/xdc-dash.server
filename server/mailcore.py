# XDC Keel - (c) 2026 X Delta Core - XDC-SIG:5a59a72f8a673b38 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server
"""E-mail automático (1/4): validação, construção MIME, assinatura DKIM e entrega SMTP. Não toca na base de dados do painel.

Tudo o que chega de fora (endereços, assunto, cabeçalhos) é validado aqui antes de chegar a um cabeçalho: um CR, LF ou NUL em
qualquer campo é recusado (injeção de cabeçalhos), os endereços seguem uma gramática restrita (sem nomes, sem aspas, sem
comentários) e só uma lista curta de cabeçalhos dos chamadores é aceite. A mensagem é sempre multipart/alternative (texto + HTML,
UTF-8, quoted-printable), com Date, Message-ID do próprio domínio, Auto-Submitted e, nas notificações, List-Unsubscribe.

Dois transportes SMTP: reencaminhamento (relay/submission, 587 STARTTLS ou 465 TLS, com utilizador e palavra-passe) e entrega
direta ao MX do destinatário (porta 25, TLS oportunista ou obrigatório se o domínio publica MTA-STS). A assinatura DKIM
(rsa-sha256, relaxed/relaxed) usa a biblioteca `cryptography`, que o painel já traz."""
import base64
import email.utils
import fnmatch
import hashlib
import html as htmllib
import ipaddress
import re
import secrets
import smtplib
import socket
import ssl
import time
import uuid
from email.headerregistry import Address
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import SMTP as SMTP_POLICY
from html.parser import HTMLParser
from urllib.parse import urlparse

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

MAX_RECIPIENTS = 5
MAX_SUBJECT = 255
CATEGORIES = ('transactional', 'notification')
ALLOWED_HEADERS = ('list-unsubscribe', 'list-unsubscribe-post', 'in-reply-to', 'references')
SHORTENERS = {'bit.ly', 'tinyurl.com', 't.co', 'goo.gl', 'ow.ly', 'is.gd', 'buff.ly', 'rebrand.ly', 'cutt.ly', 'shorturl.at', 'tiny.cc',
              'rb.gy', 'lnkd.in', 'bl.ink', 'short.io', 'v.gd', 'soo.gd', 'adf.ly', 'bitly.com', 'l.ead.me'}
SIGN_HEADERS = ('from', 'to', 'subject', 'date', 'message-id', 'mime-version', 'content-type', 'reply-to', 'list-unsubscribe',
                'list-unsubscribe-post', 'auto-submitted', 'in-reply-to', 'references')

LOCAL_PART = re.compile(r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*")
DOMAIN_LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')
CONTROL = re.compile(r'[\x00-\x08\x0a-\x1f\x7f]')
URL = re.compile(r'https?://[^\s<>"\')]+', re.I)
HEADER_URI = re.compile(r'<(?:https://[^\s<>,]{1,900}|mailto:[^\s<>,]{1,200})>(?:\s*,\s*<(?:https://[^\s<>,]{1,900}|mailto:[^\s<>,]{1,200})>)*')
MESSAGE_ID = re.compile(r'<[A-Za-z0-9._%+-]{1,120}@[a-z0-9.-]{1,253}>')


class MailError(Exception):
    """Erro com código estável (o que a API devolve em `error.code`)."""

    def __init__(self, code, message, field=None, status=400):
        super().__init__(message)
        self.code, self.message, self.field, self.status = code, message, field, status


def invalid(message, field=None):
    return MailError('invalid_message', message, field, 422)


# ---------------------------------------------------------------- endereços e texto
def clean_text(value, field, maximum, required=True):
    if value is None or value == '':
        if required:
            raise invalid('Campo obrigatório.', field)
        return ''
    if not isinstance(value, str):
        raise invalid('Tem de ser texto.', field)
    if CONTROL.search(value) or '\r' in value or '\n' in value:
        raise invalid('Contém caracteres de controlo (quebras de linha não são permitidas).', field)
    value = value.strip()
    if len(value) > maximum:
        raise invalid(f'Demasiado longo (máximo {maximum} caracteres).', field)
    if required and not value:
        raise invalid('Campo obrigatório.', field)
    return value


def normalize_address(value, field='to'):
    """Endereço simples `local@domínio` (sem nome, sem aspas, sem comentários). Domínio em minúsculas e em ASCII (IDNA)."""
    if not isinstance(value, str) or not value or CONTROL.search(value) or any(c in value for c in ' <>,;:"()[]\\'):
        raise invalid('Endereço de e-mail inválido.', field)
    local, _, domain = value.strip().rpartition('@')
    if not local or len(local) > 64 or not LOCAL_PART.fullmatch(local):
        raise invalid('Endereço de e-mail inválido.', field)
    try:
        domain = domain.lower().rstrip('.').encode('idna').decode('ascii')
    except UnicodeError:
        raise invalid('Domínio do endereço inválido.', field)
    labels = domain.split('.')
    if len(domain) > 253 or len(labels) < 2 or not all(DOMAIN_LABEL.fullmatch(x) for x in labels) or labels[-1].isdigit():
        raise invalid('Domínio do endereço inválido.', field)
    return f'{local}@{domain}'


def mask(address):
    """`jo***@exemplo.pt`: o painel e os registos nunca guardam o endereço completo do destinatário."""
    local, _, domain = (address or '').partition('@')
    return f"{local[:2]}***@{domain}" if domain else '***'


def domain_of(address):
    return address.rpartition('@')[2].lower()


def short_error(text, limit=160):
    """Erro curto para a API e para o painel, sem endereços de e-mail nem endereços IP internos."""
    text = re.sub(r'[\w.+-]+@[\w.-]+', lambda m: mask(m.group(0)), str(text or ''))
    text = re.sub(r'\s+', ' ', CONTROL.sub(' ', text)).strip()
    return text[:limit]


# ---------------------------------------------------------------- HTML <-> texto
class _Text(HTMLParser):
    BREAK = {'br', 'p', 'div', 'li', 'tr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'table', 'ul', 'ol', 'blockquote', 'hr'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip, self.href, self.link_text = [], 0, None, []

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'head', 'title'):
            self.skip += 1
        elif tag == 'a':
            self.href, self.link_text = dict(attrs).get('href'), []
        elif tag in self.BREAK:
            self.out.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'head', 'title'):
            self.skip = max(0, self.skip - 1)
        elif tag == 'a' and self.href is not None:
            label = ''.join(self.link_text).strip()
            if self.href.startswith(('http://', 'https://')) and label and label != self.href:
                self.out.append(f' ({self.href})')
            self.href = None
        elif tag in self.BREAK:
            self.out.append('\n')

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)
            if self.href is not None:
                self.link_text.append(data)


def html_to_text(markup):
    parser = _Text()
    parser.feed(markup)
    parser.close()
    text = ''.join(parser.out).replace('\xa0', ' ')
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r' *\n *', '\n', text)
    return re.sub(r'\n{3,}', '\n\n', text).strip() + '\n'


def text_to_html(text):
    paragraphs = [p for p in re.split(r'\n{2,}', text.strip()) if p.strip()]
    body = ''.join('<p>' + URL.sub(lambda m: f'<a href="{m.group(0)}">{m.group(0)}</a>', htmllib.escape(p, quote=False)).replace('\n', '<br>\n') + '</p>\n' for p in paragraphs)
    return f'<!doctype html>\n<html><body>\n{body}</body></html>\n'


def find_shorteners(*parts):
    found = set()
    for part in parts:
        for url in URL.findall(part or ''):
            host = (urlparse(url).hostname or '').lower()
            if any(host == s or host.endswith('.' + s) for s in SHORTENERS):
                found.add(host)
    return sorted(found)


# ---------------------------------------------------------------- mensagem
def validate_headers(headers, category):
    """Só os cabeçalhos da lista permitida; valores sem quebras de linha. Devolve um dicionário com os nomes canónicos."""
    if headers in (None, {}):
        headers = {}
    if not isinstance(headers, dict):
        raise invalid('`headers` tem de ser um objeto.', 'headers')
    out = {}
    for name, value in headers.items():
        key = str(name).strip().lower()
        if key not in ALLOWED_HEADERS:
            raise invalid(f'Cabeçalho não permitido: {str(name)[:40]}. Permitidos: List-Unsubscribe, List-Unsubscribe-Post, In-Reply-To, References.', 'headers')
        out[key] = clean_text(value, f'headers.{name}', 1000)
    if 'list-unsubscribe' in out and not HEADER_URI.fullmatch(out['list-unsubscribe']):
        raise invalid('List-Unsubscribe tem de ser `<https://…>` e/ou `<mailto:…>`.', 'headers.List-Unsubscribe')
    for key in ('in-reply-to', 'references'):
        if key in out and not all(MESSAGE_ID.fullmatch(x) for x in out[key].split()):
            raise invalid('Os Message-ID têm de ter a forma <id@domínio>.', f'headers.{key}')
    if 'list-unsubscribe-post' in out and out['list-unsubscribe-post'] != 'List-Unsubscribe=One-Click':
        raise invalid('List-Unsubscribe-Post só aceita `List-Unsubscribe=One-Click`.', 'headers.List-Unsubscribe-Post')
    if category == 'notification':
        if 'list-unsubscribe' not in out:
            raise invalid('As notificações precisam de List-Unsubscribe (o endereço onde a pessoa deixa de as receber).', 'headers.List-Unsubscribe')
        if '<https://' in out['list-unsubscribe']:
            out.setdefault('list-unsubscribe-post', 'List-Unsubscribe=One-Click')
    elif 'list-unsubscribe-post' in out and 'list-unsubscribe' not in out:
        raise invalid('List-Unsubscribe-Post sem List-Unsubscribe.', 'headers')
    return out


def normalize_request(body, max_bytes):
    """O pedido de envio da API → dicionário limpo (sem remetente: esse resolve-se com a chave). Levanta MailError."""
    if not isinstance(body, dict):
        raise invalid('O corpo tem de ser um objeto JSON.')
    to = body.get('to')
    if isinstance(to, str):
        to = [to]
    if not isinstance(to, list) or not to:
        raise invalid('`to` tem de ser uma lista com pelo menos um endereço.', 'to')
    if len(to) > MAX_RECIPIENTS:
        raise invalid(f'No máximo {MAX_RECIPIENTS} destinatários por mensagem.', 'to')
    recipients = list(dict.fromkeys(normalize_address(a, 'to') for a in to))
    category = body.get('category', 'transactional')
    if category not in CATEGORIES:
        raise invalid('`category` tem de ser "transactional" ou "notification".', 'category')
    subject = clean_text(body.get('subject'), 'subject', MAX_SUBJECT)
    html, text = body.get('html'), body.get('text')
    for field, value in (('html', html), ('text', text)):
        if value is not None and not isinstance(value, str):
            raise invalid('Tem de ser texto.', field)
    if not (html or '').strip() and not (text or '').strip():
        raise invalid('Indica `html` e `text` (pelo menos um; o outro é gerado).', 'html')
    if '\x00' in (html or '') + (text or ''):
        raise invalid('Contém o carácter NUL.', 'html')
    generated = ''
    if not (text or '').strip():
        text, generated = html_to_text(html), 'text'
    elif not (html or '').strip():
        html, generated = text_to_html(text), 'html'
    short = find_shorteners(html, text)
    if short:
        raise invalid(f'Encurtadores de endereços ({", ".join(short)}) levam a spam: usa o endereço completo.', 'html')
    reply_to = body.get('reply_to')
    reply_to = normalize_address(reply_to, 'reply_to') if reply_to else None
    tags = body.get('tags') or []
    if not isinstance(tags, list) or len(tags) > 5 or not all(isinstance(t, str) and re.fullmatch(r'[a-z0-9_-]{1,32}', t) for t in tags):
        raise invalid('`tags`: até 5 etiquetas com a-z, 0-9, _ ou -.', 'tags')
    idem = body.get('idempotency_key')
    if idem is not None and (not isinstance(idem, str) or not re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', idem)):
        raise invalid('`idempotency_key`: 1 a 128 caracteres (letras, números, . _ : -).', 'idempotency_key')
    sender = body.get('from')
    sender = normalize_address(sender, 'from') if sender else None
    headers = validate_headers(body.get('headers'), category)
    size = len(subject.encode()) + len(html.encode()) + len(text.encode()) + sum(len(v) for v in headers.values())
    if size > max_bytes:
        raise MailError('message_too_large', f'A mensagem tem {size // 1024} KB; o máximo é {max_bytes // 1024} KB.', None, 413)
    return {'from': sender, 'to': recipients, 'subject': subject, 'html': html, 'text': text, 'reply_to': reply_to, 'category': category,
            'headers': headers, 'tags': tags, 'idempotency_key': idem, 'generated': generated, 'size': size}


def make_message_id(domain):
    return f'<{int(time.time()):x}.{uuid.uuid4().hex[:20]}@{domain}>'


def build_message(payload, from_addr, from_name=''):
    """MIME multipart/alternative com os cabeçalhos de uma mensagem automática. `payload` já foi validado por normalize_request."""
    msg = EmailMessage(policy=SMTP_POLICY)
    msg['From'] = str(Address(display_name=clean_text(from_name, 'from_name', 80, False), addr_spec=from_addr)) if from_name else from_addr
    msg['To'] = ', '.join(payload['to'])
    msg['Subject'] = payload['subject']
    msg['Date'] = payload.get('date') or email.utils.formatdate(localtime=False)
    msg['Message-ID'] = payload.get('message_id') or make_message_id(domain_of(from_addr))
    if payload.get('reply_to'):
        msg['Reply-To'] = payload['reply_to']
    msg['Auto-Submitted'] = 'auto-generated'
    msg['X-Auto-Response-Suppress'] = 'All'
    names = {'list-unsubscribe': 'List-Unsubscribe', 'list-unsubscribe-post': 'List-Unsubscribe-Post', 'in-reply-to': 'In-Reply-To', 'references': 'References'}
    for key, value in (payload.get('headers') or {}).items():
        msg[names[key]] = value
    msg.set_content(payload['text'], subtype='plain', charset='utf-8', cte='quoted-printable')
    msg.add_alternative(payload['html'], subtype='html', charset='utf-8', cte='quoted-printable')
    return msg


# ---------------------------------------------------------------- DKIM (rsa-sha256, relaxed/relaxed)
def generate_dkim_key(bits=2048):
    """(chave privada PEM, parte pública em base64 para o registo TXT)."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=bits)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    return pem, public_from_private(pem)


def public_from_private(pem):
    key = serialization.load_pem_private_key(pem.encode(), password=None)
    der = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return base64.b64encode(der).decode()


def dkim_txt(public_b64):
    return f'v=DKIM1; k=rsa; p={public_b64}'


def _canon_body(body):
    lines = [re.sub(rb'[ \t]+', b' ', line).rstrip(b' ') for line in body.split(b'\r\n')]
    while lines and not lines[-1]:
        lines.pop()
    return b'\r\n'.join(lines) + b'\r\n' if lines else b''


def _canon_header(name, value):
    value = re.sub(r'\r\n(?=[ \t])', '', value)
    return name.lower() + ':' + re.sub(r'[ \t]+', ' ', value).strip()


def dkim_sign(raw, domain, selector, private_pem, now=None):
    """Devolve `raw` com o cabeçalho DKIM-Signature à frente. `raw` usa CRLF."""
    head, sep, body = raw.partition(b'\r\n\r\n')
    fields, current = [], None
    for line in head.decode('utf-8', 'surrogateescape').split('\r\n'):
        if line[:1] in ' \t' and current is not None:
            current[1] += '\r\n' + line
        else:
            name, _, value = line.partition(':')
            current = [name, value]
            fields.append(current)
    chosen, canon = [], []
    for wanted in SIGN_HEADERS:
        for name, value in reversed(fields):
            if name.lower() == wanted:
                chosen.append(wanted)
                canon.append(_canon_header(name, value) + '\r\n')
                break
    bh = base64.b64encode(hashlib.sha256(_canon_body(body)).digest()).decode()
    tags = f"v=1; a=rsa-sha256; c=relaxed/relaxed; d={domain}; s={selector}; t={int(now or time.time())}; h={':'.join(chosen)}; bh={bh}; b="
    to_sign = ''.join(canon) + _canon_header('DKIM-Signature', ' ' + tags)
    key = serialization.load_pem_private_key(private_pem.encode(), password=None)
    signature = base64.b64encode(key.sign(to_sign.encode('utf-8', 'surrogateescape'), padding.PKCS1v15(), hashes.SHA256())).decode()
    folded = ';\r\n\t'.join(tags.split('; ')) + '\r\n\t' + '\r\n\t'.join(signature[i:i + 72] for i in range(0, len(signature), 72))
    return b'DKIM-Signature: ' + folded.encode('ascii') + b'\r\n' + raw


# ---------------------------------------------------------------- entrega SMTP
class Transcript:
    """Resumo da conversa SMTP para o botão «Enviar teste»: sem corpo da mensagem e sem credenciais."""

    def __init__(self):
        self.lines, self.quiet = [], False

    def add(self, mark, text):
        if not self.quiet and len(self.lines) < 80:
            self.lines.append(f'{mark} {short_error(text, 200)}')


class _Recording:
    transcript = None

    def putcmd(self, cmd, args=''):
        if self.transcript:
            self.transcript.add('>', f'{cmd} {args}'.strip())
        return super().putcmd(cmd, args)

    def getreply(self):
        code, message = super().getreply()
        if self.transcript:
            self.transcript.add('<', f"{code} {message.decode('utf-8', 'replace') if isinstance(message, bytes) else message}")
        return code, message

    def login(self, user, password, **kw):
        if self.transcript:
            self.transcript.add('>', 'AUTH (credenciais omitidas)')
            self.transcript.quiet = True
        try:
            return super().login(user, password, **kw)
        finally:
            if self.transcript:
                self.transcript.quiet = False
                self.transcript.add('<', 'autenticado')

    def data(self, msg):
        if self.transcript:
            self.transcript.add('*', f'DATA ({len(msg)} bytes, corpo omitido)')
        return super().data(msg)


class _SMTP(_Recording, smtplib.SMTP):
    pass


class _SMTPSSL(_Recording, smtplib.SMTP_SSL):
    pass


def is_loopback(host):
    try:
        return ipaddress.ip_address(host).is_loopback or host == 'localhost'
    except ValueError:
        return host == 'localhost'


class Transient(Exception):
    """Falha de ligação ou do servidor que pode passar sozinha (tenta-se mais tarde)."""
    tls = False


BAD_MAILBOX = re.compile(r'user unknown|no such user|does not exist|unknown user|mailbox (?:unavailable|not found|does not exist)|invalid (?:recipient|mailbox)|'
                         r'recipient (?:address )?rejected|no mailbox|account (?:disabled|does not exist)|address (?:rejected|not found)', re.I)


def bad_mailbox(code, text):
    """Rejeição permanente porque o endereço não existe (5.1.x), a única que justifica suprimir o destinatário."""
    text = str(text)
    if re.search(r'\b5\.1\.[1236]\b', text):
        return True
    if re.search(r'\b5\.[2-7]\.\d+\b', text):
        return False
    return code in (550, 551, 553, 554) and bool(BAD_MAILBOX.search(text))


def _reply(message):
    return message.decode('utf-8', 'replace') if isinstance(message, bytes) else str(message)


def smtp_session(host, port, security, user, password, helo, recipients, env_from, raw, transcript=None, timeout=30, verify=True, tls_required=True):
    """Uma sessão SMTP. Devolve {destinatário: (estado, código, texto)} com estado sent|transient|permanent.
    Levanta Transient para falhas de ligação, de TLS ou de autenticação (o que não depende do destinatário)."""
    helo = helo or socket.getfqdn() or 'localhost'
    context = ssl.create_default_context()
    if not verify:
        context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
    client = None
    try:
        if security == 'tls':
            client = _SMTPSSL(host, port, local_hostname=helo, timeout=timeout, context=context)
        else:
            client = _SMTP(host, port, local_hostname=helo, timeout=timeout)
        client.transcript = transcript
        if transcript is not None:
            transcript.add('*', f'ligado a {host}:{port} ({ {"tls": "TLS", "starttls": "STARTTLS", "none": "sem TLS"}.get(security, security)})')
        client.ehlo()
        if security == 'starttls':
            if client.has_extn('starttls'):
                client.starttls(context=context)
                client.ehlo()
            elif tls_required:
                raise Transient('O servidor não oferece STARTTLS.')
            elif transcript is not None:
                transcript.add('*', 'sem STARTTLS (TLS oportunista)')
        if transcript is not None and client.sock is not None and hasattr(client.sock, 'version'):
            transcript.add('*', f'TLS: {client.sock.version()}')
        if user:
            if security == 'none' and not is_loopback(host):
                raise Transient('Recusado: não se enviam credenciais sem TLS para fora desta máquina.')
            client.login(user, password)
        code, message = client.mail(env_from)
        if code >= 400:
            state = 'transient' if code < 500 else 'permanent'
            return {r: (state, code, _reply(message)) for r in recipients}
        result, accepted = {}, []
        for rcpt in recipients:
            code, message = client.rcpt(rcpt)
            if code in (250, 251):
                accepted.append(rcpt)
            else:
                result[rcpt] = ('transient' if code < 500 else 'permanent', code, _reply(message))
        if accepted:
            code, message = client.data(raw)
            state = 'sent' if code == 250 else 'transient' if code < 500 else 'permanent'
            for rcpt in accepted:
                result[rcpt] = (state, code, _reply(message))
        return result
    except smtplib.SMTPAuthenticationError as exc:
        raise Transient(f'Autenticação SMTP recusada ({exc.smtp_code}). Confirma o utilizador e a palavra-passe.') from None
    except smtplib.SMTPResponseException as exc:
        state = 'transient' if exc.smtp_code < 500 else 'permanent'
        return {r: (state, exc.smtp_code, _reply(exc.smtp_error)) for r in recipients}
    except (smtplib.SMTPException, OSError, ssl.SSLError, UnicodeError) as exc:
        error = Transient(f'{exc.__class__.__name__}: {exc}')
        error.tls = isinstance(exc, ssl.SSLError) or 'CERTIFICATE' in str(exc).upper()
        raise error from None
    finally:
        if client is not None:
            try:
                client.quit()
            except Exception:
                client.close()


def send_relay(cfg, password, env_from, recipients, raw, transcript=None):
    relay = cfg['relay']
    if not relay.get('host'):
        raise Transient('O reencaminhamento SMTP não está configurado.')
    security = relay.get('security', 'starttls')
    if security == 'none' and not is_loopback(relay['host']):
        raise Transient('O SMTP sem TLS só é permitido para esta máquina (testes).')
    return smtp_session(relay['host'], int(relay.get('port') or 587), security, relay.get('user', ''), password, relay.get('helo') or helo_name(cfg),
                        recipients, env_from, raw, transcript)


def helo_name(cfg):
    return (cfg.get('direct') or {}).get('helo') or (cfg.get('relay') or {}).get('helo') or domain_of(cfg.get('default_from') or 'localhost@localhost')


_sts = {}


def mta_sts_policy(domain, resolver, fetch=None):
    """Política MTA-STS do domínio de destino ({'mode','mx','max_age'}) ou None. Guardada 1 hora."""
    cached = _sts.get(domain)
    if cached and time.time() - cached[0] < 3600:
        return cached[1]
    policy = None
    try:
        record = ' '.join(resolver('_mta-sts.' + domain, 'TXT') or [])
        if 'v=STSv1' in record:
            text = fetch(domain) if fetch else httpx.get(f'https://mta-sts.{domain}/.well-known/mta-sts.txt', timeout=5, follow_redirects=False).text
            fields = {}
            for line in text.splitlines():
                key, _, value = line.partition(':')
                fields.setdefault(key.strip().lower(), []).append(value.strip())
            policy = {'mode': (fields.get('mode') or ['none'])[0], 'mx': fields.get('mx', []), 'max_age': int((fields.get('max_age') or ['0'])[0] or 0)}
    except Exception:
        policy = None
    _sts[domain] = (time.time(), policy)
    return policy


def mx_hosts(domain, resolver):
    answers = resolver(domain, 'MX')
    hosts = []
    for entry in answers or []:
        prio, _, host = entry.partition(' ')
        if prio.isdigit() and host:
            hosts.append((int(prio), host.rstrip('.').lower()))
    if not hosts:
        if answers is None:
            raise Transient(f'Não foi possível consultar o MX de {domain}.')
        if resolver(domain, 'A'):
            return [domain]                      # RFC 5321 5.1: sem MX, usa-se o próprio domínio
        raise MailError('no_mx', f'O domínio {domain} não recebe e-mail (sem MX).', None, 422)
    return [h for _, h in sorted(hosts)]


def send_direct(cfg, env_from, recipients, raw, resolver, transcript=None, port=25):
    """Entrega direta ao MX do destinatário, um domínio de cada vez. Só para servidores com IP fixo limpo, PTR e porta 25 aberta."""
    helo = helo_name(cfg)
    out = {}
    by_domain = {}
    for rcpt in recipients:
        by_domain.setdefault(domain_of(rcpt), []).append(rcpt)
    for domain, group in by_domain.items():
        try:
            hosts = mx_hosts(domain, resolver)
        except MailError as exc:
            out.update({r: ('permanent', 550, exc.message) for r in group})
            continue
        except Transient as exc:
            out.update({r: ('transient', 451, str(exc)) for r in group})
            continue
        policy = mta_sts_policy(domain, resolver)
        enforce = bool(policy and policy['mode'] == 'enforce') or bool((cfg.get('direct') or {}).get('require_tls'))
        last = 'sem MX utilizável'
        for host in hosts:
            if policy and policy['mode'] == 'enforce' and not any(fnmatch.fnmatch(host, p.lower()) for p in policy['mx']):
                last = f'{host} não consta da política MTA-STS'
                continue
            for verify in ((True,) if enforce else (True, False)):
                try:
                    result = smtp_session(host, port, 'starttls', '', '', helo, group, env_from, raw, transcript, timeout=30, verify=verify, tls_required=enforce)
                except Transient as exc:
                    last = f'{host}: {exc}'
                    if exc.tls:
                        continue            # certificado inválido: no modo oportunista tenta-se de novo sem verificar (continua cifrado)
                    break
                out.update(result)
                break
            if all(r in out for r in group):
                break
        for r in group:
            out.setdefault(r, ('transient', 451, short_error(last)))
    return out


def parse_raw(raw):
    return BytesParser(policy=SMTP_POLICY).parsebytes(raw)


def new_key_secret():
    return 'xdcm_' + secrets.token_urlsafe(32)
