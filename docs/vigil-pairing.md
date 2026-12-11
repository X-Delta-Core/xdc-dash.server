# Vigil pairing protocol (v1)

This is the contract between **XDC Keel** (the server panel, this repository) and **Vigil** (the desktop and mobile app, `X-Delta-Core/xdc-vigil.server`). Both sides implement exactly this document. A change to it bumps `v` and is made in both repositories together.

## Principles

- Vigil and Keel only talk over a **private network** (Tailscale recommended; section 1.2).
- A server is added from a **phone**, by scanning the QR code that Keel shows, or, for someone without a phone, on a **computer**, by pasting the same code as text (section 1.1). There is no manual URL entry and no shared password. Either way the code carries Keel's key, is single-use and short-lived, and ends with the administrator approving a 6-digit code in Keel.
- Keel shows the QR code only to a signed-in administrator whose account has **two-step verification turned on**, who has just re-entered their password **and** their 6-digit code, in a session that was not opened by a Vigil dashboard link.
- Each device holds its own **Ed25519** key pair, generated on the device and kept in the platform keystore (Secure Enclave, StrongBox/Android Keystore, TPM/DPAPI). The private key never leaves the device. Keel stores only public keys.
- Keel holds its own Ed25519 **identity key**. Its public key travels inside the QR code, so the phone pins it before any network traffic: a TLS-intercepting proxy cannot impersonate Keel.
- Every pairing ends with a **human confirmation in Keel**: the administrator compares a 6-digit code shown on both screens and approves the device.
- After pairing, every request is signed by the device key, time-bound and single-use (nonce). There are no bearer tokens to steal.

## 1. Offer (Keel)

`POST /api/vigil/pair/offer` — administrator session, body `{"password", "otp", "role", "url"?}` where `role` is `operator` or `admin` and `otp` is the 6-digit code (or a recovery code).

Keel refuses with `409` if the account has no two-step verification, `400` without `otp`, `403` for a wrong password or code (after 8 failures within 15 minutes, further tries answer `429` until the window passes), and `403` when the session was opened by a Vigil dashboard link (a paired device cannot use its own session to pair more devices).

Keel returns:

```json
{"id": "<offer id>", "expires": 1765139000, "qr": "data:image/svg+xml;base64,…", "uri": "vigil://pair?…", "url": "<panel base URL>", "fingerprint": "<Keel key fingerprint>", "target": "phone"}
```

`url` is the address placed in the code, `fingerprint` is a short readable form of Keel's identity key (20 hexadecimal digits in groups of four), and `target` is `phone` or `desktop`.

The QR encodes the URI:

```
vigil://pair?v=1&u=<panel base URL, percent-encoded>&t=<token, base64url>&k=<Keel identity public key, base64url, 32 bytes>
```

- `u`: the panel's private-network address (section 1.2; never `127.0.0.1` and never a public address), percent-encoded with no safe characters (`https%3A%2F%2Fpanel.example.com`). It is `https://…` when Tailscale Serve is on and `http://…` for a private IP.
- `t`: **16** random bytes, base64url without padding. Valid for **120 seconds**, **single use**, stored by Keel only as SHA-256.
- `k`: 32 bytes, base64url without padding.
- The URI is kept under 213 bytes so the code fits QR version 10 (error correction M). The server name is not in the QR code; it arrives in the `approved` answer.
- At most 3 open offers per panel; creating offers is rate-limited.
- base64url is always **without padding** everywhere in this protocol.

### 1.1 Computer without a phone

The offer body takes `"target": "phone"` (default) or `"target": "desktop"`.

- **Desktop offers:** valid for **300 seconds** instead of 120. They answer `"qr": null` and `"target": "desktop"`. The administrator copies `uri` (the same `vigil://pair?v=1&u&t&k` text) and pastes it into the desktop app ("Adicionar com código").
- **Claim:** exactly as in section 2, with `platform` `windows`, `macos` or `linux`.
  - A phone offer only accepts `android` or `ios`, and a desktop offer only `windows`, `macos` or `linux`.
  - A mismatch answers `403`, and the token is spent anyway.
- **What does not change:** everything after the claim (transcript, `keel_sig`, the 6-digit code, approval, signed requests) is the same. Because `k` travels inside the pasted text, the computer pins Keel's key the same way the phone does from the QR code.
- **Limits:** a computer paired this way is a top-level device. It cannot authorise other devices (`POST /api/vigil/v1/devices` stays phone-only). Revoking it in Keel works as for any device.
- **The pasted code is a secret** for its 5 minutes. The panel warns not to send it by message or email; even if it leaks, nobody gets in without the administrator approving the 6-digit code in Keel.

### 1.2 Private network only

Vigil talks to Keel **only over a private network** between devices, and the phone and the desktop must be on it too. Supported networks:
- **Tailscale** (recommended);
- **NetBird**;
- **ZeroTier**;
- **the local network**;
- **another VPN** (WireGuard, Headscale and so on) with its address ranges.

- **`u` in the QR code** is always this server's private-network address:
  - with Tailscale, `https://<host>.<tailnet>.ts.net` when Tailscale Serve is on, otherwise `http://<100.x>:8095`;
  - for the others, `http://<private IP>:8095` or the address the administrator set.
  - Keel refuses to create an offer (`409`) while the private network is not ready, and refuses any `u` outside private ranges.
- **Private ranges:** `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `100.64.0.0/10` and `fc00::/7`.
- **Enforced by the panel:** every Vigil device route (`/api/vigil/pair/claim`, `/pair/status`, `/v1/*`, `/open/*`) answers `403` with `"private_network_required": true` unless the real client address (after a local proxy such as Tailscale Serve) is inside the ranges of the chosen network. Requests from the public internet are refused even when correctly signed.
- **Panel in the browser:** the panel opens over the private network only when **Settings → Private network** allows it (the `panel` option of `/api/privatenet`; login and two-step verification still apply). By default it is not allowed over Tailscale, and is allowed over the other networks once one is saved. The app opens the dashboard through the access tunnel (section 6).
- **Setup:** Settings → Vigil app shows the state of the private network and links to the page where it is chosen.
  - The private network belongs to the server and is set up in **Settings → Private network** (`/api/privatenet`). With Tailscale, the panel installs it (official script) and joins the tailnet either through the browser sign-in link, as `tailscale up` does (`POST /api/privatenet/tailscale/login`), or with an auth key passed through a 0600 file, never on the command line (`POST /api/privatenet/tailscale/key`). It then turns on HTTPS inside the tailnet (`POST /api/privatenet/tailscale/serve`).
  - The server installer does the same when `XDC_TAILSCALE_AUTHKEY` is set or a key is pasted.
## Errors

Errors are JSON `{"detail": "<message in Portuguese>"}` with these statuses: `400` malformed, `401` signature/time/nonce/device check failed (deliberately vague), `403` role too low, `404` unknown request, `409` already paired, `410` offer expired or used, `413` body over 64 KiB, `429` rate-limited.

## 2. Claim (phone)

`POST {u}/api/vigil/pair/claim` (no session, no cookie)

```json
{"v": 1, "token": "<t>", "device_key": "<Ed25519 public key, base64url>", "name": "Pixel 9 do Leon", "platform": "android", "nonce": "<16 random bytes, base64url>"}
```

Keel checks the token (exists, not expired, not used) and marks it used immediately, whatever happens next. It then computes:

```
transcript = SHA-256("XDC-VIGIL-PAIR-v1" || t || keel_key || device_key || nonce)
sas        = (first 4 bytes of transcript as big-endian uint32) mod 1_000_000, zero-padded to 6 digits
```

and answers:

```json
{"request": "<request id>", "sas": "042917", "keel_sig": "<Ed25519 signature by the Keel identity key over transcript, base64url>"}
```

The phone recomputes `transcript`, verifies `keel_sig` against `k` from the QR code, and aborts if it fails. It shows `sas` to the user.

## 3. Confirmation (Keel)

Keel shows the pending device (name, platform, `sas`) to the administrator who created the offer. The administrator checks that the code on the phone matches and clicks **Approve** (or **Reject**). Only that same administrator can decide (`403` for anyone else). Pending requests expire after **5 minutes**.

- `GET /api/vigil/pair/pending` — administrator session.
- `POST /api/vigil/pair/pending/{request}` — body `{"approve": true|false}`.

## 4. Completion (phone)

The phone polls `POST {u}/api/vigil/pair/status` with a **signed request** (section 5) whose body is `{"request": "<request id>"}`.

- `{"state": "pending"}` — keep polling (every 2 s, up to 5 min).
- `{"state": "rejected"}` or `{"state": "expired"}` — stop.
- `{"state": "approved", "device": "<device id>", "server": {"id": "<server id>", "name": "…", "url": "…", "hardware": {…}}, "role": "operator"}` — paired.

`server.hardware` (also in `GET /api/vigil/v1/summary`) tells the app what kind of machine this is, so it can show the right photo:

```json
{"kind": "mac-mini", "vendor": "Apple", "model": "Macmini8,1", "provider": null}
```

- `kind` is one of `mac-mini`, `mac-studio`, `mac-pro`, `imac`, `macbook`, `laptop`, `desktop`, `mini-pc`, `raspberry-pi`, `nas`, `vps`, `cloud`, `container`, `phone`, `unknown`.
- `vendor`, `model` and `provider` are strings or `null`. `provider` names a known host: `aws`, `google`, `azure`, `oracle`, `hetzner`, `digitalocean`, `linode`, `vultr`, `ovh`, `scaleway`, `contabo`, `hostinger`, `ionos`, `upcloud`, `alibaba` or `tencent`.
- Keel detects it from DMI, the device tree, `systemd-detect-virt` and `hostnamectl`. A virtual machine at a large cloud (`aws`, `google`, `azure`, `oracle`, `alibaba`, `tencent`) is `cloud`; any other virtual machine is `vps`; a container is `container`. The administrator can override `kind` in **Settings → Vigil app** (`POST /api/vigil/hardware`).
- An app must accept a missing `hardware` (older Keel) and unknown `kind` values as `unknown`.

## 5. Signed requests

Every call under `/api/vigil/v1/` (and `pair/status`) carries:

| Header | Value |
|---|---|
| `X-Vigil-Device` | device id (for `pair/status`: the device public key) |
| `X-Vigil-Time` | Unix seconds |
| `X-Vigil-Nonce` | 16 random bytes, base64url, never reused |
| `X-Vigil-Signature` | Ed25519 signature, base64url |

The signed message is:

```
"XDC-VIGIL-REQ-v1\n" + METHOD + "\n" + PATH (with query) + "\n" + time + "\n" + nonce + "\n" + hex(SHA-256(body))
```

Keel rejects the request if the clock differs by more than **60 seconds**, if the nonce was seen in the last 10 minutes, if the device is revoked, or if the signature fails. Failures are logged in the audit log and rate-limited per IP.

## 6. Device API (v1)

| Method and path | Role | What it does |
|---|---|---|
| `GET /api/vigil/v1/summary` | operator | Server (id, name, Keel version, host data, `hardware`), the latest metrics sample, the top 10 processes, the number of projects and how many are published, open alerts by level, this device, the tunnel state and the PIN policy. |
| `GET /api/vigil/v1/alerts` | operator | Recent alerts. |
| `POST /api/vigil/v1/sites/restart` | admin | Queues a restart of a published project with a managed runtime, given its ID. Reuses Keel's restart queue. |
| `POST /api/vigil/v1/dashboard` | operator | One-time link that signs the user into the Keel dashboard in a browser: `{"path", "url", "expires"}`. Requires the server's open HTTPS tunnel. Valid 60 s, single use; the app opens it in the system browser. |
| `GET /api/vigil/v1/tunnel` | operator | Tunnel state: `{"state": "open", "url", "expires"}`, `{"state": "starting"}` or `{"state": "closed"}`. |
| `POST /api/vigil/v1/tunnel` | admin | Starts temporary Keel access (body `{"minutes": 5..120}`, default 15). The response is `starting` while the tunnel is being started and `open` with its existing URL once available. Poll `GET` every 2 s. A repeated request reuses the running service and preserves its expiry. |
| `DELETE /api/vigil/v1/tunnel` | admin | Closes it early. |
| `POST /api/vigil/v1/devices` | admin | Delegation: an already paired **phone** registers a **desktop** device key (body `{"device_key", "name", "platform"}`). Answers `{"device", "role", "server": {"id", "name", "url"}, "keel_key", "keel_sig"}`. This is how the desktop app gets servers without its own camera; see 6.1. |
| `DELETE /api/vigil/v1/devices/self` | any | The device unpairs itself. |

In Keel, open **Definições → Aplicação Vigil → Endereço do túnel Vigil** and select a connected Cloudflare zone. The default is `vigil.<zone>`. Choose an available hostname in the selected zone for each Keel, for example `vigil.example.com` and `vigil2.example.com`. The zone token needs DNS Edit and Cloudflare Tunnel Edit for the zone and account. On first open, Keel provisions a dedicated named tunnel and a proxied CNAME. If the hostname is already in use, choose a different one. When changing the address, the old CNAME stays in Cloudflare and can be removed there after confirming it is no longer needed.

The connector forwards the configured hostname to the instance's loopback port, set by `XDC_PORT` (8095 by default). Different machines can reuse port 8095. The connector stays online to serve the 403 page when the access window closes. The signed API and pairing still run over the server's private network. The browser redeems the one-time link only on the active tunnel hostname.

The browser session belongs to the paired device that requested its link. The app renews proof of private connectivity every eight seconds while it is able to run. The server blocks an expired proof at 25 seconds and closes its live streams. Closing the access window blocks subsequent requests immediately. Rejoining the network after expiry requires a new link. If the OS suspends the app while the browser is in use, the same time limit applies. A stopped connector or offline VPS cannot serve the Keel's 403 page.

On Linux with Tailscale selected, Keel checks the source IP against the running daemon's tailnet view. This applies to the signed Vigil API and to the private proof behind browser sessions. Vigil hides server identities and telemetry when the signed refresh fails, and clears previously displayed data when a mobile session goes into the background. Other explicitly configured private network providers keep their existing rules.

Blocked browser visits are recorded in Keel's Audit with the connecting IP, country or city when supplied by Cloudflare, and the reported browser user agent. The panel surfaces a notification and limits duplicate events from the same IP. In **Definições → Aplicação Vigil**, the administrator can require four or six PIN digits for the mobile UI. Each device sets its own PIN in its system vault and uses local biometrics when enabled.

To verify a deployment, open Keel from a paired Android device and a paired Windows device while on the configured private network. Repeat with a second server using a different hostname. Check that the signed API fails after disconnecting the private network, each browser opens the correct server, and closing the access window replaces the panel with the deny page.

On an upgrade from a temporary connector, open the Vigil tunnel once to install the new service configuration. Then close the access window and check that the hostname serves the 403 page while `xdc-vigil-tunnel.service` remains healthy. If the panel reports an older `xdc-visual-tunnel.service` failure, inspect that unit's journal and confirm whether it owns any active hostname before changing its state.

The summary also includes one hour of telemetry as `history` points `[unix time, CPU %, memory %, disk %]` and, in `sites.items` (at most 50 projects), each project's `id`, `name`, `published`, `restartable` (true only for an administrator device and a project that can be restarted), `deployed_at` (time of its last deployment) and `restart_status` (status of its latest restart job, or absent). Older Keel builds can omit these fields.

**Access diagnostics.** `GET /api/vigil/devices` (administrator session, used by **Settings → Vigil app**) returns, besides the devices and the private-network state, a `diagnostics` object: `published_host` (the hostname of the access tunnel, once provisioned), `window_open`, `connector_running`, `last_contact` (the latest authenticated request from any device) and `last_denied` (time and details of the latest refused visit to the tunnel hostname). Each such refusal is audited as `vigil.tunnel.denied`.

### 6.1 Desktop hand-off

The desktop has no camera to scan Keel's QR code, so the phone authorises it and then hands it what it needs: the server address, Keel's key and its own device id.

1. **The desktop shows a QR code:** `vigil://delegate?v=1&k=<desktop key, 32 B>&n=<name, b64url UTF-8>&p=<windows|macos|linux>&h=<host:port, b64url>&s=<secret, 32 B>`. `h` is where the desktop listens for the hand-off. It must be a private, link-local or loopback address, never a public one. `s` is new for every QR code and is only ever shown on that screen.
2. **The phone delegates:** for each server the user picks, the phone calls `POST /api/vigil/v1/devices`. Keel answers with `keel_key` and with `keel_sig`, an Ed25519 signature by Keel's identity key over

   `SHA256("XDC-VIGIL-DELEGATE-v1" || desktop key || "\n" || device || "\n" || server.id || "\n" || server.url)`

3. **The phone seals the bundle:** `{"v":1,"servers":[{"url","keel_key","keel_sig","server","device_id","role"}]}`, encrypted with ChaCha20-Poly1305 as follows:
   - key: `HKDF-SHA256(ikm = s, salt = none, info = "XDC-VIGIL-HANDOFF-v1" || desktop key)`, 32 bytes;
   - associated data: the desktop key;
   - sent as a 12-byte random nonce followed by the ciphertext, in a `POST http://<h>/vigil/handoff`, at most 64 KiB.
4. **The desktop checks the bundle.** It drops the whole bundle if decryption fails or if any `keel_sig` does not verify with the `keel_key` sent with it.

   The desktop then pins `keel_key` for that server and makes a first signed request (`GET /api/vigil/v1/summary`). A `200` proves Keel accepted its key.

**Who can attack what:**
- Someone on the local network can't read or forge the bundle, because only someone who saw the desktop screen knows `s`.
- A tampered phone app can't point the desktop to another address under a real Keel's key, because `keel_sig` binds the desktop key, device id and URL to that Keel.
- The desktop stops listening after one valid hand-off, or after 5 minutes.

In v1 the phone and the desktop must be on the same local network. Delegation without a shared network uses the v2 relay.

In Keel, **Settings → Vigil** lists every device (name, platform, role, paired on, last seen, delegated by) with **Revoke**. Revoking a phone also revokes the desktops it delegated.

## Test vectors

Both implementations must reproduce these (Keel: `tests/test_vigil.py`, Vigil: the Rust core tests).

| Input | Value |
|---|---|
| token `t` | bytes `00..0f` (16) → `AAECAwQFBgcICQoLDA0ODw` |
| Keel key `k` | bytes `20..3f` (32) → `ICEiIyQlJicoKSorLC0uLzAxMjM0NTY3ODk6Ozw9Pj8` |
| device key | bytes `40..5f` (32) |
| claim nonce | bytes `60..6f` (16) |
| transcript | `e79ec3962fe89cce8f8dbd17ff6835aa201ffce5beb1134e68315182255504c8` |
| SAS | `941654` |
| QR URI for `https://panel.example.com` | `vigil://pair?v=1&u=https%3A%2F%2Fpanel.example.com&t=AAECAwQFBgcICQoLDA0ODw&k=ICEiIyQlJicoKSorLC0uLzAxMjM0NTY3ODk6Ozw9Pj8` |
| delegation digest for device key `40..5f`, device `vd_00112233445566778899`, server `s-1`, URL `https://panel.example.com` | `45aa9605356ae1c6286fb46df202d749351b5739528b4a928c43f3387709764b` |
| hand-off key for secret `80..9f` and device key `40..5f` | `b6f7ea48820b52b187da60d077cf477fd1065540f3d73255879c4b06091b1acb` |
| hand-off sealed `{"v":1}` with that key, nonce `a0..ab` | `a0a1a2a3a4a5a6a7a8a9aaabb65c79c5f0002f86f83483fd496334e75290d737f9fcb6` |
| request message for `POST /api/vigil/v1/tunnel`, time `1765139000`, nonce `AAECAwQFBgcICQoLDA0ODw`, body `{"minutes":15}` | `XDC-VIGIL-REQ-v1\nPOST\n/api/vigil/v1/tunnel\n1765139000\nAAECAwQFBgcICQoLDA0ODw\n298f7e90007b21b180d5e07bf114076edca73b176505bfb4d5432c27a78e4431` |

## 7. What is not in v1

The zero-knowledge relay (for servers with no public address) and push notifications are planned for v2. In v1 the device talks to the panel URL directly over the server's private network (section 1.2); the tunnel endpoint above covers servers that are only reachable through Keel's own tunnel.
