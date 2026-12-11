# Automatic e-mail (Mail)

Keel can send the transactional e-mail of your sites and servers (account verification, password reset, ticket, project and meeting notifications) from an address such as `operations@xdeltacore.com`, with a queue, retries, DKIM signing, a suppression list and a deliverability checker. Sites call a small HTTPS API with a per-site key; the panel page **Rede → E-mail** configures and monitors everything.

Code: `server/mailcore.py` (validation, MIME, DKIM, SMTP), `server/mailcheck.py` (DNS checks), `server/mailqueue.py` (queue, keys, suppressions, worker), `server/mail.py` (routes); UI `web/pages-mail.js`, `web/mail.css`, `web/i18n-mail.js`; tests `tests/test_mail.py` (+ `tests/mailsink.py`, a local SMTP server).

## Architecture

```
site / xdc-api ──HTTPS, Bearer key──▶ POST /api/mail/v1/send ──▶ validate ─▶ mail_messages (SQLite, content sealed with the vault)
                                                                                    │ worker (asyncio, 4 in parallel)
                                                                                    ▼
                                          build MIME ─▶ DKIM sign ─▶ transport:  (a) SMTP relay 587/465   (b) direct MX delivery :25
```

* **Persistent queue** in the panel's SQLite (`mail_messages`, `mail_keys`, `mail_suppressions`). A worker started with the panel delivers; `XDC_DISABLE_MAIL_WORKER=1` turns it off (tests).
* **Retries**: transient failures (4xx, greylisting, connection, TLS, even wrong SMTP credentials, which are a configuration problem and never lose the message) wait 1 min, 5 min, 15 min, 1 h, 3 h, 6 h, 12 h (±10 %) up to *max attempts* (default 8). A 5xx answer is final. Only a 5.1.x / «user unknown» answer puts the recipient on the suppression list; a 5.7.x policy rejection does not.
* **Statuses**: `queued`, `sending`, `sent`, `failed`, `bounced`, `suppressed`.
* **Limits**: per key per minute (default 30), global per minute (120), daily (2000), at most 5 recipients, maximum size (512 KB), idempotency key per API key.
* **Message**: always `multipart/alternative` (text + HTML, UTF-8, quoted-printable). Missing text is generated from the HTML, missing HTML from the text. Own-domain `Message-ID`, `Date`, `Auto-Submitted: auto-generated`, `Reply-To` if given, `List-Unsubscribe` (+ `List-Unsubscribe-Post: List-Unsubscribe=One-Click` for https URLs) for `notification` (the caller supplies the URL; it is required). The envelope sender equals the From address, so SPF aligns with DMARC. URL shorteners are refused. CR/LF/NUL in any field is refused; only `List-Unsubscribe`, `List-Unsubscribe-Post`, `In-Reply-To` and `References` can be passed as headers.
* **Privacy**: the content (recipients, HTML, text) is stored encrypted and deleted after *retention* days (default 7); the log keeps subject, masked recipient (`an***@example.org`), status and a short error for *log* days (default 90). Bodies and full addresses are never logged.

## Transports

**SMTP relay (recommended).** Host, port 587 (STARTTLS) or 465 (TLS), user and password (sealed with the panel's secret key, never returned by the API). Certificates are verified. «No TLS» is accepted only for this machine (tests). Use it because a home or office IP, like the one of xdc-server01, is on the spam lists of the big providers.

**Direct MX delivery.** *Only for servers with a clean static IP, a PTR record and port 25 open.* It resolves the MX, tries STARTTLS (verified, then unverified-but-encrypted unless you require TLS) and honours the destination's MTA-STS `enforce` policy. Set the public IP and the HELO name (equal to the PTR) in the transport settings.

**DKIM.** *Settings → DKIM signature → Generate key* creates an RSA 2048 key (private part sealed in the vault, public part shown as the TXT record). Mail is signed `rsa-sha256`, `relaxed/relaxed`, with `d=` the From domain, for both transports. If the relay also signs, both signatures are fine.

## The honest part: which route, and why

A residential or office IP **cannot be made "clean" by software**. Internet providers block outbound port 25, give you no control over the PTR (reverse DNS) record, and dynamic address ranges are on the spam lists (Spamhaus PBL and others) that Gmail and Outlook consult. DKIM and SPF do not fix that. So, in order of preference:

| Route | When | Cost |
|---|---|---|
| **(a) Free relay + DKIM on your own domain (recommended)** | Always, to start. Mail leaves from the relay's reputable IPs, signed with `d=xdeltacore.com`. | Free tiers: Brevo 300/day, Mailjet 200/day, Resend 100/day (3000/month), Gmail/Workspace SMTP about 500/2000 per day |
| **(b) Static exit through a small VPS** | You want a fixed sending IP you control, or your own Postfix, without a business-grade line. See below. | A free VPS (for example Oracle Cloud Always Free) |
| **(c) Direct MX delivery** | Only on a machine with a clean static IP, a PTR you control and port 25 open. | A proper server host |

**Free setup wizard.** *E-mail → Envio gratuito* walks through five steps: choose the service (Brevo, Resend, Mailjet, Gmail/Workspace or your own SMTP; the host, port, TLS mode, SPF include and the plan's daily ceiling are filled in), paste the credentials (the password is sealed with the panel's key and never shown again), publish the DNS (Keel's own DKIM key plus any CNAME/TXT records the service asks for, which you paste once so Keel verifies and creates them), send a test with the SMTP transcript, and read the deliverability score before turning sending on. Any SMTP can be swapped in later from *Definições → Transporte* with no code changes, and the sites' API keys keep working. Limits and prices of the free plans change: check the provider before relying on them.

| Preset | Host:port | User / password |
|---|---|---|
| Brevo | `smtp-relay.brevo.com:587` STARTTLS | the "SMTP login" shown under SMTP & API / an SMTP key |
| Resend | `smtp.resend.com:465` TLS | `resend` / an API key |
| Mailjet | `in-v3.mailjet.com:587` STARTTLS | API key / secret key |
| Gmail / Workspace | `smtp.gmail.com:587` STARTTLS | full address / an app password (2-step verification required) |
| Your own SMTP | whatever you run | whatever you set |

(Amazon SES, Mailgun and Microsoft 365 are listed too, not as free options.) The relay normally rewrites the envelope sender to its own bounce domain; DMARC then passes through Keel's DKIM signature (`d=` equal to the From domain), which is why DKIM on your own domain matters most.

### Static exit through a small VPS (optional)

Goal: a fixed sending IP you control, reached from the Keel machine over a private tunnel, with no home IP involved.

1. Create a small always-on VPS (for example Oracle Cloud Always Free, any region) and give it a stable public IP. Install Tailscale or WireGuard on it and on the Keel machine so they share a private network.
2. On the VPS install an SMTP server (Postfix) that listens **only on the private-network address**, accepts mail only from the Keel machine (`mynetworks`) and delivers to the internet. Do not run an open relay.
3. In Keel choose *My own SMTP*, host = the VPS's private address, port 587 (STARTTLS with a certificate whose name matches the host, or the Tailscale name), user/password if you set them. Keel refuses unencrypted SMTP to anything but this machine, so keep TLS on.
4. Set the VPS's reverse DNS (PTR) to a name that resolves back to its IP, use that name as the HELO, and publish `ip4:<VPS IP>` in the SPF record of `xdeltacore.com`. Keel's checker (PTR, SPF) tells you what is wrong.
5. **Caveats.** Many clouds (including free tiers) block outbound port 25 by default and some never lift it; ask the provider, or relay onward through a service on 587 from the VPS instead. A new cloud IP may already be listed: check it on a blocklist lookup before relying on it, and warm it up slowly. The result is only as good as that IP's reputation; if the VPS is blocked, route (a) is the fix.

## Setting it up for xdeltacore.com (Cloudflare)

1. **Choose a relay.** The quickest is the wizard above. Options: a free service (Brevo, Mailjet, Resend), the domain's own mailbox provider (SMTP of `operations@xdeltacore.com`: host, port 587, the mailbox user and password; check the provider's sending limit), Amazon SES or Mailgun. Typical SPF includes (confirm in the provider's documentation): Brevo `spf.brevo.com`, Mailjet `spf.mailjet.com`, Amazon SES `amazonses.com`, Mailgun `mailgun.org`, Google Workspace `_spf.google.com`, Microsoft 365 `spf.protection.outlook.com`. Resend needs none (it publishes SPF on its own `send` subdomain).
2. **Panel → E-mail → Definições → Transporte → Configurar** (or the wizard): service, server, port, security, user, password and the SPF include. **Remetentes**: `operations@xdeltacore.com` (add others if needed). If the service asks for DKIM CNAMEs or a verification TXT, paste them in the wizard (*Registos pedidos pelo serviço*): Keel checks them and creates them on Cloudflare together with SPF/DKIM/DMARC (CNAMEs are created DNS-only, never proxied).
3. **Generate the DKIM key** (selector `keel`).
4. **Entregabilidade → Verificar**. If the zone is linked to Cloudflare with a token (*Domínios → Zonas DNS*) press **Criar os registos na Cloudflare**: you see a preview (create / update / unchanged) and confirm; the existing SPF is *extended*, never replaced, and an existing DMARC is left alone. Without a token copy the records:

   | Type | Name | Value |
   |---|---|---|
   | TXT | `xdeltacore.com` | `v=spf1 include:<relay include> ~all` (merge with any existing SPF; only one SPF record is allowed) |
   | TXT | `keel._domainkey.xdeltacore.com` | `v=DKIM1; k=rsa; p=<public key shown in the panel>` |
   | TXT | `_dmarc.xdeltacore.com` | `v=DMARC1; p=none; adkim=r; aspf=r; fo=1; rua=mailto:operations@xdeltacore.com` |
   | MX | `xdeltacore.com` | your mailbox provider (needed so replies arrive; not created by Keel) |
   | PTR | (IP) | only for direct delivery: set at the IP provider, equal to the HELO name |
   | TXT | `_smtp._tls.xdeltacore.com` | `v=TLSRPTv1; rua=mailto:operations@xdeltacore.com` (optional) |

   The relay provider usually also asks for its own DKIM/CNAME records; publish those too.
5. **Sites e chaves → Nova chave**: one key per site (e.g. `xdc-api`), allowed From addresses, per-minute limit and, if it has a fixed IP, the allowed IPs. The key is shown once.
6. **Teste**: send to your own Gmail/Outlook, open *Show original* and confirm SPF, DKIM and DMARC say PASS.
7. **Definições → Ligar o envio.**
8. If xdc-api is on another machine, enable *Aceitar pedidos de outros servidores* and expose the panel's API path (see *Security*); limit the key to that machine's IP.

**Warm-up.** Start with a few dozen messages per day and double every two days for 2 to 3 weeks; sudden volume from a new domain or IP is suspicious. After 2 to 4 weeks of clean DMARC reports change `p=none` to `p=quarantine`, later `p=reject`.

## API contract (v1)

Base `…/api/mail/v1`, `Authorization: Bearer xdcm_…`, JSON. Errors: `{"error": {"code", "message", "field"?}}`.

`POST /send` → **202** `{"id": "msg_…", "status": "queued"}`

```json
{"from": "operations@xdeltacore.com", "to": ["a@b.c"], "subject": "…", "html": "…", "text": "…",
 "reply_to": "suporte@xdeltacore.com", "category": "transactional",
 "headers": {"List-Unsubscribe": "<https://xdeltacore.com/u/abc>"},
 "idempotency_key": "verify-123", "tags": ["verify"]}
```

`from`, `html` or `text` (one of them), `reply_to`, `category` (default `transactional`), `headers`, `idempotency_key`, `tags` are optional. A repeated `idempotency_key` with the same content returns the same `id` (header `Idempotent-Replay: true`); with different content, `409 idempotency_conflict`. Suppressed recipients are dropped (`"suppressed": ["an***@…"]` in the answer); if all are suppressed: `422 recipient_suppressed` with the `id` of the logged message.

`GET /messages/{id}` → `{"id", "status", "attempts", "last_error", "created_at", "sent_at"}` (ISO-8601 UTC; only for messages created by the same key). `GET /health` → `{"ok", "transport", "queue_depth"}`.
With the *manage suppressions* scope: `GET /suppressions`, `POST /suppressions {"address","reason"}`, `DELETE /suppressions/{address}`.

| HTTP | `error.code` |
|---|---|
| 401 | `invalid_key` (missing, wrong or revoked key) |
| 403 | `ip_not_allowed`, `from_not_allowed`, `remote_disabled`, `forbidden` |
| 404 | `message_not_found`, `not_found` |
| 409 | `idempotency_conflict` |
| 413 | `message_too_large` |
| 422 | `invalid_message` (with `field`), `recipient_suppressed` |
| 429 | `rate_limited` (header `Retry-After`; also after 10 bad keys in a minute from one address) |
| 503 | `mail_disabled`, `transport_not_configured` |

## Suppression policy

Addresses enter the list automatically after a permanent «mailbox does not exist» answer (`hard_bounce`), or manually / via the API (`complaint`, `manual`). Nothing is ever sent to them, with one explicit exception: if *Definições → Deixar o correio de segurança chegar…* is on, a message of category `transactional` tagged `security` may reach `complaint` and `manual` entries (not `hard_bounce`: the mailbox does not exist). Notifications never do. Keel receives no inbound mail, so asynchronous bounces and spam complaints reach it only if your relay's webhook calls `POST /suppressions`.

## Security

See *SECURITY.md*. Keys are hashed (SHA-256), shown once, revocable, optionally IP-limited; the SMTP password and DKIM private key are sealed in the vault. By default the API only answers requests from the machine itself. *Aceitar pedidos de outros servidores* lets it answer elsewhere even while the panel is «tunnel only»; the rest of the panel stays closed. The API paths `/api/mail/v1/` skip the panel session, CSRF and Origin checks because they use the bearer key only, so publish them through a reverse proxy/tunnel path rule that exposes `/api/mail/v1/*` and nothing else, and set the key's IP allowlist.

## Troubleshooting

| Symptom | Check |
|---|---|
| Lands in spam | *Entregabilidade* score; SPF/DKIM/DMARC PASS in *Show original*; relay reputation; warm-up; link shorteners; content |
| `Autenticação SMTP recusada` | user/password; many providers need an app password or SMTP key; message stays queued and retries |
| Stuck in `queued` | sending turned off, relay unreachable (see *Último erro*), or waiting for the backoff (*Próxima tentativa* in the message detail) |
| `bounced` with 5.7.x | the receiver rejected the content or sender reputation; not suppressed; fix SPF/DKIM/DMARC |
| `remote_disabled` / `tunnel_required` | enable *Aceitar pedidos de outros servidores* and expose `/api/mail/v1/*` |
| Direct mode times out | outbound port 25 is blocked by most ISPs and clouds; use a relay |
| Panel shows DKIM mismatch | a record under that selector already exists with another key; publish the new one or generate a new selector |

What cannot be verified without real DNS or relay credentials: actual inbox placement, the relay's own sender checks, real MTA-STS hosts and direct delivery from a public IP. The deliverability checker uses DNS over HTTPS (Cloudflare, Google).
