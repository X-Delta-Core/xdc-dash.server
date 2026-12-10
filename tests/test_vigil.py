"""Vigil: emparelhamento por código QR e pedidos assinados (docs/vigil-pairing.md).

Os vetores fixos no fim (VectorTests) são os mesmos que a aplicação Vigil usa nos testes do núcleo em Rust:
se um lado mudar o formato, os dois deixam de passar."""
import base64
import hashlib
import json
import secrets
import time
import unittest
import urllib.parse
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

try:
    from test_panel import shared_session  # unittest discover -s tests
except ImportError:  # python -m unittest tests.test_vigil
    from tests.test_panel import shared_session
from server import store, vigil

PASSWORD = 'a-test-password-1234'
OTP = '123456'
URL = 'https://srv.tail1234.ts.net'
TUNNEL_HOST = 'abc-def.trycloudflare.com'
TUNNEL = 'https://' + TUNNEL_HOST


def open_tunnel(minutes=15):
    """O túnel Vigil aberto (como o deixa POST /v1/tunnel quando o cloudflared responde)."""
    store.set_setting('vigil:tunnel', {'url': TUNNEL, 'host': TUNNEL_HOST, 'expires': time.time() + minutes * 60})
    vigil._tunnel_cache['at'] = 0


def raw_public(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def parse(uri):
    assert uri.startswith('vigil://pair?')
    q = dict(urllib.parse.parse_qsl(uri.split('?', 1)[1]))
    return q


class Device:
    """O que a aplicação faz, escrito à mão a partir do contrato (não usa o código do servidor)."""

    def __init__(self, client, platform='android', name='Pixel de teste'):
        self.client, self.platform, self.name = client, platform, name
        self.key = Ed25519PrivateKey.generate()
        self.public = vigil.b64e(raw_public(self.key))
        self.id = None

    def claim(self, uri):
        q = parse(uri)
        nonce = secrets.token_bytes(16)
        r = self.client.post('/api/vigil/pair/claim', json={'v': 1, 'token': q['t'], 'device_key': self.public, 'name': self.name,
                                                             'platform': self.platform, 'nonce': vigil.b64e(nonce)})
        if r.status_code != 200:
            return r, None
        body = r.json()
        token, keel = vigil.b64d(q['t']), vigil.b64d(q['k'])
        digest = hashlib.sha256(b'XDC-VIGIL-PAIR-v1' + token + keel + raw_public(self.key) + nonce).digest()
        Ed25519PublicKey.from_public_bytes(keel).verify(vigil.b64d(body['keel_sig']), digest)   # falha = proxy a meio
        self.assertion = f"{int.from_bytes(digest[:4], 'big') % 1_000_000:06d}"
        return r, body

    def signed(self, method, path, body=None, who=None, stamp=None, nonce=None, key=None, extra=None):
        data = json.dumps(body).encode() if body is not None else b''
        stamp = str(int(stamp if stamp is not None else time.time()))
        nonce = nonce or vigil.b64e(secrets.token_bytes(16))
        message = f'XDC-VIGIL-REQ-v1\n{method}\n{path}\n{stamp}\n{nonce}\n{hashlib.sha256(data).hexdigest()}'.encode()
        headers = {'x-vigil-device': who or self.id or self.public, 'x-vigil-time': stamp, 'x-vigil-nonce': nonce,
                   'x-vigil-signature': vigil.b64e((key or self.key).sign(message)), 'content-type': 'application/json', **(extra or {})}
        return self.client.request(method, path, content=data, headers=headers)


class AppDownloadsTests(unittest.TestCase):
    def test_partial_release_uses_previous_android_asset_and_matching_qr(self):
        from types import SimpleNamespace

        from server import gitops

        latest = {'tag_name': 'v0.1.5-proto.5',
                  'assets': [{'name': 'Vigil-Setup-x64.exe'}, {'name': 'Vigil-macOS.dmg'}]}
        previous = {'tag_name': 'v0.1.4-proto.4', 'assets': [{'name': 'vigil-android.apk', 'size': 100}]}
        draft = {**previous, 'tag_name': 'v0.1.6', 'draft': True}
        responses = [SimpleNamespace(status_code=200, json=lambda: latest),
                     SimpleNamespace(status_code=200, json=lambda: [draft, latest, previous])]
        with patch.object(gitops, 'gh', side_effect=responses), patch.object(vigil, '_admin'), \
                patch.object(vigil.qr, 'data_uri', return_value='qr') as qr:
            data = vigil.app_downloads(None, refresh=True)
        android = 'https://github.com/X-Delta-Core/xdc-vigil.server/releases/download/v0.1.4-proto.4/vigil-android.apk'
        self.addCleanup(vigil._app_cache.update, at=0, value=None)
        self.assertEqual(data['links']['android'], android)
        self.assertEqual(data['assets']['android']['version'], '0.1.4-proto.4')
        self.assertIn('/v0.1.5-proto.5/', data['links']['windows'])
        self.assertEqual(data['android_qr'], 'qr')
        qr.assert_called_once_with(android, scale=5)

    def test_missing_android_asset_does_not_offer_a_link_or_qr(self):
        from types import SimpleNamespace

        from server import gitops

        missing = SimpleNamespace(status_code=404)
        with patch.object(gitops, 'gh', return_value=missing), patch.object(vigil, '_admin'), \
                patch.object(vigil.qr, 'data_uri') as qr:
            data = vigil.app_downloads(None, refresh=True)
        self.addCleanup(vigil._app_cache.update, at=0, value=None)
        self.assertFalse(data['available'])
        self.assertNotIn('android', data['links'])
        self.assertIsNone(data['android_qr'])
        qr.assert_not_called()


class VigilTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = shared_session()
        cls.client, cls.headers = s['client'], {'x-csrf-token': s['csrf']}

    def setUp(self):
        vigil.ready()
        for table in ('vigil_offers', 'vigil_requests', 'vigil_devices', 'vigil_nonces', 'vigil_links'):
            store.execute(f'DELETE FROM {table}')
        vigil._attempts.clear()
        vigil._private_leases.clear()
        vigil._tunnel_cache['at'] = 0
        store.execute("DELETE FROM settings WHERE key LIKE 'vigil:tunnel%' OR key IN ('vigil:sessions', 'vigil:hardware', 'privatenet')")
        # A conta de teste passa a ter segundo passo: o emparelhamento exige-o (código de teste: OTP).
        real_admin = vigil._admin
        # O cliente de teste não tem IP («testclient»): conta como estando na rede privada (há um teste próprio que a recusa).
        from server import privatenet
        for p in (patch.object(vigil, '_admin', lambda request: {**real_admin(request), 'totp_enabled': 1}),
                  patch.object(vigil.accounts, 'verify_second_factor', lambda user, code: code == OTP),
                  patch.object(privatenet, 'peer_allowed', lambda ip: True),
                  patch.object(privatenet, 'device_peer_allowed', lambda ip: privatenet.peer_allowed(ip))):
            p.start()
            self.addCleanup(p.stop)

    def offer(self, role='operator', url=URL):
        r = self.client.post('/api/vigil/pair/offer', headers=self.headers, json={'password': PASSWORD, 'otp': OTP, 'role': role, 'url': url})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def pair(self, role='operator', platform='android'):
        o = self.offer(role)
        d = Device(self.client, platform)
        r, body = d.claim(o['uri'])
        self.assertEqual(r.status_code, 200, r.text)
        ok = self.client.post(f"/api/vigil/pair/pending/{body['request']}", headers=self.headers, json={'approve': True})
        self.assertEqual(ok.status_code, 200, ok.text)
        status = d.signed('POST', '/api/vigil/pair/status', {'request': body['request']})
        self.assertEqual(status.json()['state'], 'approved')
        d.id = status.json()['device']
        return d

    # ---------------------------------------------------------------- oferta
    def test_offer_needs_the_password_and_a_reachable_address(self):
        r = self.client.post('/api/vigil/pair/offer', headers=self.headers, json={'password': 'wrong-password-123', 'otp': OTP, 'url': URL})
        self.assertEqual(r.status_code, 403)
        r = self.client.post('/api/vigil/pair/offer', headers=self.headers, json={'password': PASSWORD, 'otp': OTP, 'url': 'http://127.0.0.1:8095'})
        self.assertEqual(r.status_code, 409)
        with patch.dict('os.environ', {'XDC_ORIGIN': 'http://127.0.0.1:8095'}):
            # sem endereço indicado, o do próprio pedido (http://testserver) não serve: sem HTTPS só se for pedido de propósito
            self.assertEqual(self.client.post('/api/vigil/pair/offer', headers=self.headers, json={'password': PASSWORD, 'otp': OTP}).status_code, 409)

    def test_offer_needs_two_step_verification_on_and_the_code(self):
        offer = lambda body: self.client.post('/api/vigil/pair/offer', headers=self.headers, json={'password': PASSWORD, 'url': URL, **body})
        self.assertEqual(offer({}).status_code, 400)                                              # sem código
        self.assertEqual(offer({'otp': '000000'}).status_code, 403)                               # código errado
        with patch.object(vigil, '_admin', lambda request: {**vigil.accounts.current_user(request), 'totp_enabled': 0}):
            r = offer({'otp': OTP})
        self.assertEqual(r.status_code, 409)                                                      # conta sem segundo passo
        self.assertIn('dois passos', r.json()['detail'])
        self.assertFalse(store.query('SELECT id FROM vigil_offers'))

    def test_a_session_opened_by_vigil_cannot_pair_more_devices(self):
        from server import app as module
        from fastapi.testclient import TestClient
        d = self.pair()
        open_tunnel()
        link = d.signed('POST', '/api/vigil/v1/dashboard').json()
        browser = TestClient(module.app, base_url=TUNNEL, client=('127.0.0.1', 50000))
        self.addCleanup(browser.close)
        browser.get(link['path'], headers={'host': TUNNEL_HOST})
        csrf = browser.get('/api/auth/status').json()['csrf']
        r = browser.post('/api/vigil/pair/offer', headers={'x-csrf-token': csrf}, json={'password': PASSWORD, 'otp': OTP, 'url': URL})
        self.assertEqual(r.status_code, 403, r.text)

    def test_a_computer_pairs_with_a_pasted_code_and_no_phone(self):
        r = self.client.post('/api/vigil/pair/offer', headers=self.headers, json={'password': PASSWORD, 'otp': OTP, 'role': 'operator', 'url': URL, 'target': 'desktop'})
        self.assertEqual(r.status_code, 200, r.text)
        o = r.json()
        self.assertIsNone(o['qr'])                                                             # texto para colar, não QR
        self.assertEqual(o['target'], 'desktop')
        self.assertGreater(o['expires'] - time.time(), vigil.OFFER_TTL)                         # mais tempo para copiar e colar
        phone, _ = Device(self.client, 'android').claim(o['uri'])
        self.assertEqual(phone.status_code, 403)                                               # um código de computador não serve a telemóveis
        o = self.client.post('/api/vigil/pair/offer', headers=self.headers, json={'password': PASSWORD, 'otp': OTP, 'url': URL, 'target': 'desktop'}).json()
        mac = Device(self.client, 'macos', 'MacBook')
        r, body = mac.claim(o['uri'])                                                          # mesma transcrição e assinatura do painel que o QR
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(body['sas'], mac.assertion)
        self.client.post(f"/api/vigil/pair/pending/{body['request']}", headers=self.headers, json={'approve': True})
        done = mac.signed('POST', '/api/vigil/pair/status', {'request': body['request']}).json()
        self.assertEqual(done['state'], 'approved')
        mac.id = done['device']
        self.assertEqual(mac.signed('GET', '/api/vigil/v1/summary').status_code, 200)
        other = Device(self.client, 'windows')                                                 # e não autoriza outros computadores
        self.assertEqual(mac.signed('POST', '/api/vigil/v1/devices', {'device_key': other.public, 'name': 'PC', 'platform': 'windows'}).status_code, 403)

    def test_vigil_only_answers_from_the_private_network(self):
        from server import app as module, privatenet
        d = self.pair()
        with patch.object(privatenet, 'peer_allowed', lambda ip: ip.startswith('100.')), patch.object(module, 'tunnel_only', lambda: True), \
                patch.object(module, 'forwarded_peer', lambda request: request.headers.get('x-test-peer')):
            # pelo Tailscale (100.x) a API assinada entra…
            self.assertEqual(d.signed('GET', '/api/vigil/v1/summary', extra={'x-test-peer': '100.101.102.103'}).status_code, 200)
            # …da internet não, nem assinada, nem o código de emparelhamento
            r = d.signed('GET', '/api/vigil/v1/summary', extra={'x-test-peer': '203.0.113.9'})
            self.assertEqual(r.status_code, 403)
            self.assertTrue(r.json()['private_network_required'])
            with patch.object(vigil, 'request_uses_tunnel', return_value=True):
                r = d.signed('GET', '/api/vigil/v1/summary', extra={'x-test-peer': '203.0.113.9'})
                self.assertEqual(r.status_code, 403)
                self.assertTrue(r.json()['private_network_required'])
            self.assertEqual(self.client.post('/api/vigil/pair/claim', headers={'x-test-peer': '203.0.113.9'}, json={}).status_code, 403)
            # o resto do painel continua só pelo túnel SSH para quem vem de fora
            self.assertEqual(self.client.get('/api/overview', headers={'x-test-peer': '203.0.113.9'}).status_code, 403)
            with patch.object(privatenet, 'config', return_value={'provider': 'tailscale'}):
                self.assertEqual(self.client.get('/', headers={'x-test-peer': '100.101.102.103'}).status_code, 403)

    def test_pairing_url_is_always_on_the_private_network(self):
        from server import privatenet
        for bad in ('https://panel.example.com', 'http://127.0.0.1:8095', 'http://203.0.113.9:8095'):
            r = self.client.post('/api/vigil/pair/offer', headers=self.headers, json={'password': PASSWORD, 'otp': OTP, 'url': bad})
            self.assertEqual(r.status_code, 409, bad)
        for good in ('https://srv.tail1234.ts.net', 'http://100.101.102.103:8095', 'http://10.147.17.5:8095', 'http://192.168.1.20:8095'):
            self.assertEqual(vigil.panel_url(None, good), good)
        with patch.object(privatenet, 'vigil_url', lambda: None):
            r = self.client.post('/api/vigil/pair/offer', headers=self.headers, json={'password': PASSWORD, 'otp': OTP})
        self.assertEqual(r.status_code, 409)
        self.assertIn('rede privada', r.json()['detail'])
        with patch.object(privatenet, 'vigil_url', lambda: 'https://srv.tail1234.ts.net'):
            o = self.client.post('/api/vigil/pair/offer', headers=self.headers, json={'password': PASSWORD, 'otp': OTP}).json()
        self.assertEqual(o['url'], 'https://srv.tail1234.ts.net')

    def test_private_network_settings_are_validated(self):
        from server import privatenet
        ok = self.client.post('/api/privatenet', headers=self.headers, json={'provider': 'zerotier', 'cidrs': ['10.147.17.0/24'], 'address': 'http://10.147.17.5:8095'})
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertTrue(privatenet.in_ranges('10.147.17.9'))
        self.assertFalse(privatenet.in_ranges('8.8.8.8'))
        self.assertFalse(privatenet.in_ranges('203.0.113.9'))                                  # intervalo de documentação: não é rede privada
        self.assertEqual(vigil.panel_url(None), 'http://10.147.17.5:8095')
        for body in ({'provider': 'other', 'cidrs': ['0.0.0.0/0']}, {'provider': 'other', 'cidrs': ['8.8.8.0/24']},
                     {'provider': 'lan', 'address': 'https://panel.example.com'}):
            self.assertEqual(self.client.post('/api/privatenet', headers=self.headers, json=body).status_code, 400, body)
        self.assertEqual(self.client.post('/api/privatenet/tailscale/key', headers=self.headers, json={'authkey': 'not-a-key-1234'}).status_code, 400)
        self.assertEqual(self.client.post('/api/privatenet/tailscale/login', headers=self.headers, json={'hostname': 'Mau Nome'}).status_code, 400)
        # a rede é do servidor: o painel também abre por ela, a menos que o administrador o desligue
        self.assertTrue(privatenet.panel_allowed())
        self.client.post('/api/privatenet', headers=self.headers, json={'provider': 'zerotier', 'cidrs': ['10.147.17.0/24'], 'panel': False})
        self.assertFalse(privatenet.panel_allowed())
        store.execute("DELETE FROM settings WHERE key='privatenet'")

    def test_tailscale_login_link_is_shown_with_a_qr_code(self):
        from server import privatenet
        status = {'installed': True, 'running': False, 'ip': None, 'dns': None, 'tailnet': None, 'serve': False,
                  'login_url': 'https://login.tailscale.com/a/abc123'}
        with patch.object(privatenet, 'tailscale_status', lambda: dict(status)):
            n = self.client.get('/api/privatenet').json()
        self.assertEqual(n['tailscale']['login_url'], 'https://login.tailscale.com/a/abc123')
        self.assertTrue(n['login_qr'].startswith('data:image/svg+xml'))
    def test_app_downloads_come_from_the_latest_release(self):
        class Reply:
            def __init__(self, status, body=None):
                self.status_code, self._body = status, body

            def json(self):
                return self._body
        release = {'tag_name': 'v0.1.0', 'published_at': '2026-12-08T10:00:00Z', 'html_url': 'https://github.com/X-Delta-Core/xdc-vigil.server/releases/tag/v0.1.0',
                   'assets': [{'name': 'vigil-android.apk', 'size': 42_000_000}, {'name': 'Vigil-Setup-x64.exe', 'size': 30_000_000}, {'name': 'notes.txt', 'size': 1}]}
        from server import gitops
        with patch.object(gitops, 'gh', lambda path, **kw: Reply(200, release)):
            a = self.client.get('/api/vigil/app?refresh=true').json()
        self.assertTrue(a['available'])
        self.assertEqual(a['version'], '0.1.0')
        self.assertEqual(set(a['assets']), {'android', 'windows'})                                   # sem .dmg nesta versão: não aparece
        self.assertEqual(a['assets']['android']['url'], 'https://github.com/X-Delta-Core/xdc-vigil.server/releases/download/v0.1.0/vigil-android.apk')
        self.assertTrue(a['android_qr'].startswith('data:image/svg+xml'))
        with patch.object(gitops, 'gh', lambda path, **kw: Reply(404)):
            none = self.client.get('/api/vigil/app?refresh=true').json()
        self.assertFalse(none['available'])
        self.assertIsNone(none['android_qr'])
        self.assertEqual(none['links'], {})
        with patch.object(gitops, 'gh', lambda path, **kw: (_ for _ in ()).throw(gitops.GitError('Sem ligação ao GitHub'))):
            offline = self.client.get('/api/vigil/app?refresh=true').json()
        self.assertIn('Sem ligação', offline['error'])
        vigil._app_cache.update(at=0.0, value=None)

    def test_only_the_admin_who_made_the_code_approves_it(self):
        o = self.offer()
        _, body = Device(self.client).claim(o['uri'])
        store.execute('UPDATE vigil_requests SET user_id=? WHERE id=?', (987654, body['request']))
        r = self.client.post(f"/api/vigil/pair/pending/{body['request']}", headers=self.headers, json={'approve': True})
        self.assertEqual(r.status_code, 403)
        self.assertFalse(store.query('SELECT id FROM vigil_devices'))

    def test_offer_qr_is_short_and_pins_the_panel_key(self):
        o = self.offer()
        q = parse(o['uri'])
        self.assertEqual(q['v'], '1')
        self.assertEqual(q['u'], URL)
        self.assertEqual(len(vigil.b64d(q['t'])), 16)
        self.assertEqual(vigil.b64d(q['k']), vigil.identity_public())
        self.assertNotIn('n', q)
        self.assertLessEqual(len(o['uri'].encode()), 213)
        self.assertTrue(o['qr'].startswith('data:image/svg+xml'))
        self.assertEqual(len(store.query('SELECT token_hash FROM vigil_offers')[0]['token_hash']), 64)   # só o hash
        self.assertNotIn(q['t'], json.dumps(store.query('SELECT * FROM vigil_offers')))

    def test_open_offers_are_limited(self):
        for _ in range(vigil.MAX_OPEN_OFFERS):
            self.offer()
        r = self.client.post('/api/vigil/pair/offer', headers=self.headers, json={'password': PASSWORD, 'otp': OTP, 'url': URL})
        self.assertEqual(r.status_code, 429)

    def test_offer_routes_need_a_panel_session(self):
        from server import app as module
        from fastapi.testclient import TestClient
        with TestClient(module.app) as anonymous:
            self.assertEqual(anonymous.post('/api/vigil/pair/offer', json={'password': PASSWORD}).status_code, 401)
            self.assertEqual(anonymous.get('/api/vigil/devices').status_code, 401)
            self.assertEqual(anonymous.get('/api/vigil/pair/pending').status_code, 401)

    # ---------------------------------------------------------------- reclamação e confirmação
    def test_full_pairing_and_the_token_is_single_use(self):
        o = self.offer('admin')
        d = Device(self.client)
        r, body = d.claim(o['uri'])
        self.assertEqual(body['sas'], d.assertion)
        again, _ = Device(self.client).claim(o['uri'])
        self.assertEqual(again.status_code, 410)
        state = self.client.get(f"/api/vigil/pair/offer/{o['id']}").json()
        self.assertEqual(state['request']['sas'], body['sas'])
        self.assertEqual(d.signed('POST', '/api/vigil/pair/status', {'request': body['request']}).json(), {'state': 'pending'})
        self.client.post(f"/api/vigil/pair/pending/{body['request']}", headers=self.headers, json={'approve': True})
        done = d.signed('POST', '/api/vigil/pair/status', {'request': body['request']}).json()
        self.assertEqual(done['state'], 'approved')
        self.assertEqual(done['role'], 'admin')
        self.assertEqual(done['server']['url'], URL)
        self.assertTrue(done['server']['id'].startswith('ks_'))
        self.assertIn(done['server']['hardware']['kind'], vigil.machine.KINDS)
        self.assertEqual(store.query('SELECT public_key FROM vigil_devices')[0]['public_key'], d.public)

    def test_expired_offer_and_rejected_request(self):
        o = self.offer()
        store.execute('UPDATE vigil_offers SET expires=?', (time.time() - 1,))
        r, _ = Device(self.client).claim(o['uri'])
        self.assertEqual(r.status_code, 410)
        o = self.offer()
        d = Device(self.client)
        _, body = d.claim(o['uri'])
        self.client.post(f"/api/vigil/pair/pending/{body['request']}", headers=self.headers, json={'approve': False})
        self.assertEqual(d.signed('POST', '/api/vigil/pair/status', {'request': body['request']}).json(), {'state': 'rejected'})
        self.assertFalse(store.query('SELECT id FROM vigil_devices'))

    def test_only_phones_claim_and_bad_input_is_refused(self):
        o = self.offer()
        r, _ = Device(self.client, platform='windows').claim(o['uri'])
        self.assertEqual(r.status_code, 403)                                                   # um QR de telemóvel não serve a um computador
        again, _ = Device(self.client).claim(o['uri'])
        self.assertEqual(again.status_code, 410)                                               # e ficou gasto na mesma
        r = self.client.post('/api/vigil/pair/claim', json={'v': 1, 'token': 'x', 'device_key': 'y', 'name': 'a', 'platform': 'ios', 'nonce': 'z'})
        self.assertEqual(r.status_code, 400)

    def test_another_device_cannot_read_the_pairing_result(self):
        o = self.offer()
        d = Device(self.client)
        _, body = d.claim(o['uri'])
        intruder = Device(self.client)
        self.assertEqual(intruder.signed('POST', '/api/vigil/pair/status', {'request': body['request']}).status_code, 404)

    # ---------------------------------------------------------------- pedidos assinados
    def test_signed_requests_reject_tampering_replay_and_old_clocks(self):
        d = self.pair()
        self.assertEqual(d.signed('GET', '/api/vigil/v1/summary').status_code, 200)
        nonce = vigil.b64e(secrets.token_bytes(16))
        self.assertEqual(d.signed('GET', '/api/vigil/v1/alerts', nonce=nonce).status_code, 200)
        self.assertEqual(d.signed('GET', '/api/vigil/v1/alerts', nonce=nonce).status_code, 401)            # repetido
        self.assertEqual(d.signed('GET', '/api/vigil/v1/alerts', stamp=time.time() - 300).status_code, 401)  # relógio
        self.assertEqual(d.signed('GET', '/api/vigil/v1/alerts', key=Ed25519PrivateKey.generate()).status_code, 401)
        self.assertEqual(self.client.get('/api/vigil/v1/summary').status_code, 401)
        self.assertEqual(d.signed('GET', '/api/vigil/v1/summary', who='vd_' + '0' * 20).status_code, 401)
        self.assertTrue(store.query("SELECT id FROM audit WHERE action='vigil.request.refused'"))

    def test_summary_has_the_server_and_role(self):
        d = self.pair()
        s = d.signed('GET', '/api/vigil/v1/summary').json()
        self.assertEqual(s['device']['role'], 'operator')
        self.assertIn('cpu', s['metrics'])
        self.assertIn('total', s['sites'])

    def test_operator_cannot_open_tunnels_or_delegate(self):
        d = self.pair('operator')
        self.assertEqual(d.signed('POST', '/api/vigil/v1/tunnel', {'minutes': 15}).status_code, 403)
        self.assertEqual(d.signed('POST', '/api/vigil/v1/sites/restart', {'id': 'demo'}).status_code, 403)
        desktop = Device(self.client, 'windows')
        self.assertEqual(d.signed('POST', '/api/vigil/v1/devices', {'device_key': desktop.public, 'name': 'PC', 'platform': 'windows'}).status_code, 403)

    def test_mobile_restart_queues_only_supported_published_projects(self):
        from server import app as module, deploy
        d = self.pair('admin')
        project = {'id': 'demo', 'runtime': 'docker', 'deployed_at': 1}
        with patch.object(store, 'site', return_value=project), \
                patch.object(module, 'enqueue', return_value={'job_id': 'job'}) as enqueue, \
                patch.object(deploy, 'restart') as restart:
            path = '/api/vigil/v1/sites/restart'
            self.assertEqual(d.signed('POST', path, {'id': '../demo'}).status_code, 400)
            self.assertEqual(d.signed('POST', path, {'id': 'demo'}).json(), {'job_id': 'job'})
            args = enqueue.call_args.args
            self.assertEqual(args[0], 'site.demo.restart')
            self.assertTrue(enqueue.call_args.kwargs['unique'])
            args[1](lambda _: None)
            restart.assert_called_once()
            project['runtime'] = 'static'
            self.assertEqual(d.signed('POST', path, {'id': 'demo'}).status_code, 409)

    def test_tunnel_reuses_open_address_and_only_reads_the_current_start(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace

        from server import app as module, tunnel

        d = self.pair('admin')
        invocation = 'a' * 32
        jobs, calls = [], []

        def enqueue(kind, callback, unique):
            jobs.append(callback)
            return {'job_id': 'job-1'}

        def run(args, **kwargs):
            calls.append(args)
            if args[:2] == ['systemctl', 'show']:
                return invocation
            if args[0] == 'journalctl':
                self.assertIn(f'_SYSTEMD_INVOCATION_ID={invocation}', args)
                return 'INF Registered tunnel connection'
            return ''

        with TemporaryDirectory() as folder, patch.object(tunnel, 'UNIT_DIR', Path(folder)), \
                patch.object(vigil, 'TUNNEL_ENV', Path(folder) / 'vigil-tunnel.env'), \
                patch.object(tunnel, 'install_binary', return_value='/usr/bin/cloudflared'), \
                patch.object(tunnel, '_token', return_value='api-token'), \
                patch.object(vigil, 'tunnel_configuration', return_value={'zone': 'example.com', 'zones': ['example.com'], 'host': 'vigil.example.com', 'port': 8195}), \
                patch.object(vigil, 'provision_tunnel', return_value='a' * 80) as provision, \
                patch.object(module, 'enqueue', side_effect=enqueue), \
                patch.object(module, 'running_job', side_effect=lambda _: 'job-1' if jobs else None), \
                patch.object(vigil.system, 'require_linux'), patch.object(vigil.system, 'run', side_effect=run), \
                patch.object(vigil, 'time', SimpleNamespace(time=time.time, monotonic=time.monotonic, sleep=lambda _: None)), \
                patch.dict(vigil.os.environ, {'XDC_PORT': '8195'}):
            self.assertEqual(d.signed('POST', '/api/vigil/v1/tunnel', {}).json()['state'], 'starting')
            self.assertEqual(d.signed('POST', '/api/vigil/v1/tunnel', {}).json()['job'], 'job-1')
            self.assertEqual(len(jobs), 1)
            jobs[0](lambda _: None)
            unit = (Path(folder) / f'{vigil.TUNNEL_UNIT}.service').read_text(encoding='utf-8')
            self.assertEqual(provision.call_args.args[0]['port'], 8195)
            self.assertIn('tunnel --no-autoupdate run', unit)
            self.assertNotIn('a' * 80, unit)
            self.assertIn('Restart=always', unit)
            self.assertNotIn('RuntimeMaxSec', unit)
            self.assertEqual(d.signed('POST', '/api/vigil/v1/tunnel', {}).json()['url'], 'https://vigil.example.com')
            self.assertEqual(sum(call[:2] == ['systemctl', 'restart'] for call in calls), 1)

    def test_dashboard_link_is_single_use_and_starts_a_session(self):
        from server import app as module
        from fastapi.testclient import TestClient
        d = self.pair()
        host = 'vigil.example.com'
        url = f'https://{host}'
        store.set_setting('vigil:tunnel', {'url': url, 'host': host, 'expires': time.time() + 60})
        vigil._tunnel_cache['at'] = 0
        link = d.signed('POST', '/api/vigil/v1/dashboard').json()
        self.assertTrue(link['url'].startswith(url + '/api/vigil/open/'))
        direct = TestClient(module.app, client=('100.101.102.103', 50000))
        headers = {'cf-connecting-ip': '203.0.113.25', 'x-forwarded-proto': 'https'}
        browser = TestClient(module.app, base_url=url, client=('127.0.0.1', 50000), headers=headers)
        self.addCleanup(direct.close)
        self.addCleanup(browser.close)
        self.assertEqual(direct.get(link['path'], headers={'host': host}).status_code, 403)
        self.assertEqual(browser.get('/api/vigil/v1/tunnel').json()['private_network_required'], True)
        r = browser.get(link['path'])
        self.assertEqual(r.status_code, 200)
        self.assertIn('http-equiv="refresh"', r.text)
        self.assertIn('Secure', r.headers['set-cookie'])
        self.assertEqual(r.headers['referrer-policy'], 'no-referrer')
        self.assertTrue(browser.get('/api/auth/status').json()['authenticated'])
        self.assertEqual(browser.get('/api/auth/me').json()['role'], 'operator')
        self.assertEqual(browser.get(link['path']).status_code, 410)
        unused_link = d.signed('POST', '/api/vigil/v1/dashboard').json()
        epoch, _ = vigil._private_leases[d.id]
        vigil._private_leases[d.id] = (epoch, time.monotonic() - 1)
        self.assertIn('Acesso negado', browser.get('/').text)
        self.assertEqual(d.signed('GET', '/api/vigil/v1/tunnel').status_code, 200)
        self.assertEqual(browser.get('/api/auth/status').status_code, 403)
        self.assertEqual(browser.get(unused_link['path']).status_code, 403)
        new_link = d.signed('POST', '/api/vigil/v1/dashboard').json()
        self.assertEqual(browser.get(new_link['path']).status_code, 200)
        from server import privatenet
        with patch.object(privatenet, 'device_peer_allowed', return_value=False):
            self.assertEqual(browser.get('/').status_code, 403)
        self.assertEqual(d.signed('GET', '/api/vigil/v1/tunnel').status_code, 200)
        self.assertEqual(browser.get('/').status_code, 403)
        final_link = d.signed('POST', '/api/vigil/v1/dashboard').json()
        self.assertEqual(browser.get(final_link['path']).status_code, 200)
        store.set_setting('vigil:tunnel:bound', host)
        vigil.close_tunnel()
        self.assertEqual(browser.get('/').status_code, 403)

    def test_named_tunnel_routes_only_its_host_to_the_keel_port(self):
        from server import tunnel, zones

        zone = {'name': 'example.com', 'mode': 'cloudflare', 'zone_id': 'zone'}
        config = {'zone': 'example.com', 'host': 'vigil2.example.com', 'port': 8195}
        records = '/zones/zone/dns_records'
        endpoint = '/accounts/account/cfd_tunnel/tunnel-id'
        with patch.object(zones, 'zones_all', return_value=[zone]), \
                patch.object(tunnel, '_token', return_value='api-token'), \
                patch.object(tunnel, 'account_of', return_value='account'), \
                patch.object(tunnel, 'call', side_effect=[[], [], {'id': 'tunnel-id'}, {}, {}, 'connector-token']) as cf:
            self.assertEqual(vigil.provision_tunnel(config, lambda _: None), 'connector-token')
            self.assertEqual(cf.call_args_list[3].args[:2], ('PUT', endpoint + '/configurations'))
            self.assertEqual(cf.call_args_list[3].kwargs['json']['config']['ingress'], [
                {'hostname': 'vigil2.example.com', 'service': 'http://127.0.0.1:8195'},
                {'service': 'http_status:404'}])
            self.assertEqual(cf.call_args_list[4].args[:2], ('POST', records))
            self.assertEqual(cf.call_args_list[4].kwargs['json'], {'type': 'CNAME',
                'name': 'vigil2.example.com', 'content': 'tunnel-id.cfargotunnel.com', 'proxied': True})
            cf.reset_mock(side_effect=True)
            cf.side_effect = [[{'type': 'A'}], []]
            with self.assertRaisesRegex(ValueError, 'já tem um registo DNS'):
                vigil.provision_tunnel(config, lambda _: None)
            self.assertEqual([call.args[0] for call in cf.call_args_list], ['GET', 'GET'])

    def test_tunnel_settings_accept_available_zones_and_default_to_vigil(self):
        from server import zones

        zone = {'name': 'example.com', 'mode': 'cloudflare', 'zone_id': 'zone'}
        path = '/api/vigil/tunnel/config'
        with patch.object(zones, 'zones_all', return_value=[zone]):
            self.assertEqual(vigil.tunnel_configuration()['host'], 'vigil.example.com')
            invalid = self.client.put(path, headers=self.headers,
                                      json={'zone': 'example.com', 'host': 'vigil.other.example'})
            self.assertEqual(invalid.status_code, 400)
            valid = self.client.put(path, headers=self.headers,
                                    json={'zone': 'example.com', 'host': 'Vigil2.Example.com.'})
            self.assertEqual(valid.status_code, 200, valid.text)
            self.assertEqual(valid.json()['host'], 'vigil2.example.com')

    def test_dashboard_opens_only_through_the_tunnel(self):
        from server import app as module
        from fastapi.testclient import TestClient
        d = self.pair()
        # Túnel fechado: não há link (o Vigil abre o túnel primeiro).
        r = d.signed('POST', '/api/vigil/v1/dashboard')
        self.assertEqual(r.status_code, 409)
        self.assertIn('túnel', r.json()['detail'])
        open_tunnel()
        link = d.signed('POST', '/api/vigil/v1/dashboard').json()
        browser = TestClient(module.app, client=('127.0.0.1', 50000))
        self.addCleanup(browser.close)
        # Pelo endereço privado (IP do Tailscale): recusado, e o link não é gasto.
        r = browser.get(link['path'], headers={'host': '100.101.102.103:8095'})
        self.assertEqual(r.status_code, 403)
        self.assertFalse(browser.get('/api/auth/status').json()['authenticated'])
        # Pelo túnel: abre.
        self.assertEqual(browser.get(link['path'], headers={'host': TUNNEL_HOST}).status_code, 200)
        self.assertTrue(browser.get('/api/auth/status', headers={'host': TUNNEL_HOST}).json()['authenticated'])

    # ---------------------------------------------------------------- delegação e revogação
    def test_phone_delegates_a_desktop_and_revoking_the_phone_revokes_it(self):
        phone = self.pair('admin')
        desktop = Device(self.client, 'macos', 'MacBook')
        r = phone.signed('POST', '/api/vigil/v1/devices', {'device_key': desktop.public, 'name': 'MacBook', 'platform': 'macos'})
        self.assertEqual(r.status_code, 200, r.text)
        grant = r.json()
        desktop.id = grant['device']
        # o computador confirma que foi o Keel que aceitou a sua chave, neste endereço (passagem pelo telemóvel, secção 6.1)
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        keel = Ed25519PublicKey.from_public_bytes(vigil.b64d(grant['keel_key'], 32))
        digest = vigil.delegation_digest(vigil.b64d(desktop.public, 32), grant['device'], grant['server']['id'], grant['server']['url'])
        keel.verify(vigil.b64d(grant['keel_sig']), digest)
        with self.assertRaises(Exception):
            keel.verify(vigil.b64d(grant['keel_sig']), vigil.delegation_digest(vigil.b64d(desktop.public, 32), grant['device'], grant['server']['id'], 'https://evil.example'))
        self.assertEqual(desktop.signed('GET', '/api/vigil/v1/summary').status_code, 200)
        # um computador não autoriza outro
        other = Device(self.client, 'windows')
        self.assertEqual(desktop.signed('POST', '/api/vigil/v1/devices', {'device_key': other.public, 'name': 'PC', 'platform': 'windows'}).status_code, 403)
        listed = self.client.get('/api/vigil/devices').json()['devices']
        self.assertEqual({x['platform'] for x in listed}, {'android', 'macos'})
        self.assertEqual(self.client.delete(f'/api/vigil/devices/{phone.id}', headers=self.headers).status_code, 200)
        self.assertEqual(phone.signed('GET', '/api/vigil/v1/summary').status_code, 401)
        self.assertEqual(desktop.signed('GET', '/api/vigil/v1/summary').status_code, 401)

    def test_device_can_unpair_itself(self):
        d = self.pair()
        self.assertEqual(d.signed('DELETE', '/api/vigil/v1/devices/self').status_code, 200)
        self.assertEqual(d.signed('GET', '/api/vigil/v1/summary').status_code, 401)

    def test_tunnel_host_is_only_allowed_while_open(self):
        vigil._tunnel_cache['at'] = 0
        self.assertFalse(vigil.tunnel_host_allowed('abc-def.trycloudflare.com'))
        store.set_setting('vigil:tunnel', {'url': 'https://abc-def.trycloudflare.com', 'host': 'abc-def.trycloudflare.com', 'expires': time.time() + 60})
        vigil._tunnel_cache['at'] = 0
        self.assertTrue(vigil.tunnel_host_allowed('abc-def.trycloudflare.com'))
        self.assertFalse(vigil.tunnel_host_allowed('other.trycloudflare.com'))
        self.assertFalse(vigil.tunnel_host_allowed('panel.example.com'))
        store.set_setting('vigil:tunnel', {'url': 'https://abc-def.trycloudflare.com', 'host': 'abc-def.trycloudflare.com', 'expires': time.time() - 1})
        vigil._tunnel_cache['at'] = 0
        self.assertFalse(vigil.tunnel_host_allowed('abc-def.trycloudflare.com'))

    def test_identity_key_is_stored_sealed(self):
        vigil.identity()
        sealed = store.setting('vigil:identity')
        from server import vault
        self.assertTrue(vault.sealed(sealed))


class TailnetTests(unittest.TestCase):
    def test_device_access_uses_the_running_tailnet_membership(self):
        from server import privatenet
        member = '100.101.102.103'
        snapshot = {'BackendState': 'Running', 'Peer': {'node': {'TailscaleIPs': [member, 'fd7a:115c:a1e0::3']}}}
        with patch.object(privatenet, 'provider', return_value='tailscale'), \
                patch.object(privatenet.system, 'LINUX', True), \
                patch.object(privatenet, '_tailnet_peers', (0, frozenset())), \
                patch.object(privatenet.time, 'monotonic', side_effect=[10, 10, 10, 10, 15]), \
                patch.object(privatenet.system, 'run', side_effect=[json.dumps(snapshot), '{"BackendState":"Stopped"}']):
            self.assertTrue(privatenet.device_peer_allowed(member))
            self.assertTrue(privatenet.device_peer_allowed('::ffff:100.101.102.103'))
            self.assertTrue(privatenet.device_peer_allowed('fd7a:115c:a1e0:0:0:0:0:3'))
            self.assertFalse(privatenet.device_peer_allowed('100.101.102.104'))
            self.assertFalse(privatenet.device_peer_allowed(member))


class VectorTests(unittest.TestCase):
    """Vetores fixos partilhados com xdc-vigil.server/core (Rust)."""
    TOKEN = bytes(range(16))
    KEEL = bytes(range(32, 64))
    DEVICE = bytes(range(64, 96))
    NONCE = bytes(range(96, 112))

    def test_transcript_and_sas(self):
        digest = vigil.transcript(self.TOKEN, self.KEEL, self.DEVICE, self.NONCE)
        self.assertEqual(digest, hashlib.sha256(b'XDC-VIGIL-PAIR-v1' + self.TOKEN + self.KEEL + self.DEVICE + self.NONCE).digest())
        self.assertEqual(vigil.sas_code(digest), f"{int.from_bytes(digest[:4], 'big') % 1_000_000:06d}")
        self.assertEqual(digest.hex(), VECTOR_TRANSCRIPT)
        self.assertEqual(vigil.sas_code(digest), VECTOR_SAS)

    def test_request_message(self):
        message = vigil.request_message('post', '/api/vigil/v1/tunnel', '1765139000', 'AAECAwQFBgcICQoLDA0ODw', b'{"minutes":15}')
        self.assertEqual(message, b'XDC-VIGIL-REQ-v1\nPOST\n/api/vigil/v1/tunnel\n1765139000\nAAECAwQFBgcICQoLDA0ODw\n'
                         + hashlib.sha256(b'{"minutes":15}').hexdigest().encode())

    def test_delegation_digest(self):
        digest = vigil.delegation_digest(self.DEVICE, 'vd_00112233445566778899', 's-1', 'https://panel.example.com')
        self.assertEqual(digest.hex(), '45aa9605356ae1c6286fb46df202d749351b5739528b4a928c43f3387709764b')

    def test_handoff_seal(self):
        # o Keel não cifra a passagem (é entre o telemóvel e o computador), mas o vetor da secção 6.1 fica confirmado aqui
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
        from cryptography.hazmat.primitives.kdf.hkdf import HKDF
        key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b'XDC-VIGIL-HANDOFF-v1' + self.DEVICE).derive(bytes(range(0x80, 0xa0)))
        self.assertEqual(key.hex(), 'b6f7ea48820b52b187da60d077cf477fd1065540f3d73255879c4b06091b1acb')
        nonce = bytes(range(0xa0, 0xac))
        sealed = nonce + ChaCha20Poly1305(key).encrypt(nonce, b'{"v":1}', self.DEVICE)
        self.assertEqual(sealed.hex(), 'a0a1a2a3a4a5a6a7a8a9aaabb65c79c5f0002f86f83483fd496334e75290d737f9fcb6')

    def test_pair_uri(self):
        uri = vigil.pair_uri('https://panel.example.com', self.TOKEN, self.KEEL)
        self.assertEqual(uri, 'vigil://pair?v=1&u=https%3A%2F%2Fpanel.example.com&t=AAECAwQFBgcICQoLDA0ODw&k=ICEiIyQlJicoKSorLC0uLzAxMjM0NTY3ODk6Ozw9Pj8')


# token = bytes 0..15, keel = 32..63, device = 64..95, nonce = 96..111 (também em docs/vigil-pairing.md)
VECTOR_TRANSCRIPT = 'e79ec3962fe89cce8f8dbd17ff6835aa201ffce5beb1134e68315182255504c8'
VECTOR_SAS = '941654'


if __name__ == '__main__':
    unittest.main()
