"""Códigos QR do 2FA: vetores conhecidos da norma (Reed-Solomon, formato, versão, capacidades) e um descodificador escrito
aqui de forma independente (tabelas da norma, não as do codificador) que lê cada código gerado e confirma o texto e a correção."""
import base64
import random
import re
import string
import unittest

from server import qr

# Tabela 9 da ISO/IEC 18004, nível M: (blocos curtos, dados por bloco curto, blocos longos, correção por bloco)
SPEC_M = {1: (1, 16, 0, 10), 2: (1, 28, 0, 16), 3: (1, 44, 0, 26), 4: (2, 32, 0, 18), 5: (2, 43, 0, 24), 6: (4, 27, 0, 16),
          7: (4, 31, 0, 18), 8: (2, 38, 2, 22), 9: (3, 36, 2, 22), 10: (4, 43, 1, 26)}
SPEC_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50]}
# Formato para o nível M, máscaras 0 a 7 (tabela C.1 da norma, já com a máscara 101010000010010)
SPEC_FORMAT_M = ['101010000010010', '101000100100101', '101111001111100', '101101101001011',
                 '100010111111001', '100000011001110', '100111110010111', '100101010100000']
SPEC_VERSION = {7: '000111110010010100', 8: '001000010110111100', 9: '001001101010011001', 10: '001010010011010011'}

# GF(256) por tabelas de logaritmos (o codificador usa multiplicação bit a bit)
EXP, LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    EXP[_i], LOG[_x] = _x, _i
    _x = (_x << 1) ^ (0x11D if _x & 0x80 else 0)
for _i in range(255, 512):
    EXP[_i] = EXP[_i - 255]


def gmul(a, b):
    return 0 if a == 0 or b == 0 else EXP[LOG[a] + LOG[b]]


def syndromes(codeword, n_ecc):
    """Avalia o polinómio do bloco em α^0…α^(n−1): tudo zero = bloco correto."""
    out = []
    for i in range(n_ecc):
        acc = 0
        for c in codeword:
            acc = gmul(acc, EXP[i]) ^ c
        out.append(acc)
    return out


def function_map(version):
    n = 17 + 4 * version
    f = [[False] * n for _ in range(n)]

    def box(x0, y0, w, h):
        for y in range(max(0, y0), min(n, y0 + h)):
            for x in range(max(0, x0), min(n, x0 + w)):
                f[y][x] = True
    box(0, 0, 9, 9)                  # deteção + separador + formato (canto superior esquerdo)
    box(n - 8, 0, 8, 9)              # superior direito + formato
    box(0, n - 8, 9, 8)              # inferior esquerdo + formato + módulo escuro
    box(6, 0, 1, n)                  # temporização
    box(0, 6, n, 1)
    centers = SPEC_ALIGN[version]
    for cy in centers:
        for cx in centers:
            if (cx, cy) in ((6, 6), (6, n - 7), (n - 7, 6)):
                continue
            box(cx - 2, cy - 2, 5, 5)
    if version >= 7:
        box(n - 11, 0, 3, 6)
        box(0, n - 11, 6, 3)
    return f


def decode(m):
    n = len(m)
    version = (n - 17) // 4
    # formato, cópia 1: (8,0..5), (8,7), (8,8), (7,8), (5..0,8) — bit 14 primeiro
    seq = [(8, i) for i in range(6)] + [(8, 7), (8, 8), (7, 8)] + [(x, 8) for x in range(5, -1, -1)]
    raw1 = sum(int(m[y][x]) << i for i, (x, y) in enumerate(seq))
    seq2 = [(n - 1 - i, 8) for i in range(8)] + [(8, n - 7 + i) for i in range(7)]
    raw2 = sum(int(m[y][x]) << i for i, (x, y) in enumerate(seq2))
    assert raw1 == raw2, 'as duas cópias do formato diferem'
    assert m[n - 8][8], 'falta o módulo escuro'
    fmt = format(raw1, '015b')
    assert fmt in SPEC_FORMAT_M, f'formato desconhecido {fmt}'
    mask = SPEC_FORMAT_M.index(fmt)
    if version >= 7:
        vbits = ''.join('1' if m[i // 3][n - 11 + i % 3] else '0' for i in range(17, -1, -1))
        assert vbits == SPEC_VERSION[version]
        vbits2 = ''.join('1' if m[n - 11 + i % 3][i // 3] else '0' for i in range(17, -1, -1))
        assert vbits2 == SPEC_VERSION[version]
    cond = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0, lambda x, y: (x + y) % 3 == 0,
            lambda x, y: (y // 2 + x // 3) % 2 == 0, lambda x, y: (x * y) % 2 + (x * y) % 3 == 0,
            lambda x, y: ((x * y) % 2 + (x * y) % 3) % 2 == 0, lambda x, y: ((x + y) % 2 + (x * y) % 3) % 2 == 0][mask]
    fm = function_map(version)
    bits = []
    col, upward = n - 1, True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(n - 1, -1, -1) if upward else range(n)
        for y in rows:
            for x in (col, col - 1):
                if not fm[y][x]:
                    bits.append(int(m[y][x]) ^ int(cond(x, y)))
        upward = not upward
        col -= 2
    short, short_len, long_, ecc = SPEC_M[version]
    blocks = short + long_
    lengths = [short_len] * short + [short_len + 1] * long_
    total = sum(lengths) + ecc * blocks
    codewords = [int(''.join(map(str, bits[i * 8:i * 8 + 8])), 2) for i in range(total)]
    data = [[] for _ in range(blocks)]
    k = 0
    for i in range(max(lengths)):
        for b in range(blocks):
            if i < lengths[b]:
                data[b].append(codewords[k])
                k += 1
    eccs = [[] for _ in range(blocks)]
    for i in range(ecc):
        for b in range(blocks):
            eccs[b].append(codewords[k])
            k += 1
    for b in range(blocks):
        assert not any(syndromes(data[b] + eccs[b], ecc)), f'bloco {b} com erros de Reed-Solomon'
    stream = ''.join(format(c, '08b') for block in data for c in block)
    assert stream[:4] == '0100', 'não está em modo byte'
    count_len = 8 if version < 10 else 16
    length = int(stream[4:4 + count_len], 2)
    start = 4 + count_len
    return bytes(int(stream[start + 8 * i:start + 8 * i + 8], 2) for i in range(length)).decode('utf-8')


class VectorTests(unittest.TestCase):
    def test_reed_solomon_matches_the_published_example(self):
        # «HELLO WORLD» 1-M (exemplo clássico): 16 códigos de dados → 10 de correção conhecidos
        data = [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17]
        self.assertEqual(qr.rs_remainder(data, qr.rs_divisor(10)), [196, 35, 39, 119, 235, 215, 231, 226, 93, 23])

    def test_format_and_version_bits_match_the_standard_tables(self):
        self.assertEqual([format(qr.format_bits(k), '015b') for k in range(8)], SPEC_FORMAT_M)
        for version, bits in SPEC_VERSION.items():
            self.assertEqual(format(qr.version_bits(version), '018b'), bits)

    def test_sizes_alignment_and_capacity(self):
        self.assertEqual([qr.raw_modules(v) // 8 for v in range(1, 11)], [26, 44, 70, 100, 134, 172, 196, 242, 292, 346])
        self.assertEqual([qr.capacity(v) for v in range(1, 11)], [14, 26, 42, 62, 84, 106, 122, 152, 180, 213])
        for v in range(1, 11):
            self.assertEqual(qr.alignment_positions(v), SPEC_ALIGN[v])
            s, sl, lg, e = SPEC_M[v]
            self.assertEqual(qr.data_codewords(v), s * sl + lg * (sl + 1))


class RoundTripTests(unittest.TestCase):
    def test_otpauth_uri_decodes_back(self):
        uri = 'otpauth://totp/XDC%20Control%3Aadmin?secret=JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP&issuer=XDC%20Control&algorithm=SHA1&digits=6&period=30'
        self.assertEqual(decode(qr.matrix(uri)), uri)

    def test_every_version_and_every_mask(self):
        rng = random.Random(7)
        for version in range(1, 11):
            text = ''.join(rng.choice(string.ascii_letters + string.digits + ':/?&=%') for _ in range(qr.capacity(version)))
            m = qr.matrix(text)
            self.assertEqual(len(m), 17 + 4 * version)
            self.assertEqual(decode(m), text)
        for mask in range(8):
            self.assertEqual(decode(qr.matrix('mask test ' + str(mask), mask=mask)), 'mask test ' + str(mask))

    def test_utf8_and_too_long(self):
        self.assertEqual(decode(qr.matrix('Conta: joão@xdc')), 'Conta: joão@xdc')
        with self.assertRaises(ValueError):
            qr.matrix('x' * 214)

    def test_chosen_mask_has_the_lowest_penalty(self):
        text = 'otpauth://totp/a?secret=ABC'
        chosen = qr.matrix(text)
        scores = [qr.penalty(qr.matrix(text, mask=k)) for k in range(8)]
        self.assertEqual(qr.penalty(chosen), min(scores))

    def test_svg_is_dark_on_white_with_quiet_zone(self):
        text = 'otpauth://totp/a?secret=ABC'
        svg = qr.svg(text)
        n = len(qr.matrix(text)) + 8
        self.assertIn(f'viewBox="0 0 {n} {n}"', svg)
        self.assertIn('fill="#fff"', svg)
        self.assertIn('fill="#000"', svg)
        self.assertNotIn('M0 ', svg)                       # nenhum módulo escuro na margem
        uri = qr.data_uri(text)
        self.assertTrue(uri.startswith('data:image/svg+xml;base64,'))
        self.assertEqual(base64.b64decode(uri.split(',', 1)[1]).decode(), svg)


class EnrollmentTests(unittest.TestCase):
    def test_2fa_setup_returns_a_qr_of_the_uri(self):
        try:
            from test_panel import shared_session
        except ImportError:
            from tests.test_panel import shared_session
        s = shared_session()
        r = s['client'].post('/api/auth/2fa/setup', headers={'x-csrf-token': s['csrf']})
        if r.status_code == 409:
            self.skipTest('2FA já ativo nesta sessão de testes')
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertIn(body['secret'], body['uri'])
        svg = base64.b64decode(body['qr'].split(',', 1)[1]).decode()
        size = int(re.search(r'viewBox="0 0 (\d+)', svg)[1]) - 8
        grid = [[False] * size for _ in range(size)]
        for x, y in re.findall(r'M(\d+) (\d+)h1', svg):
            grid[int(y) - 4][int(x) - 4] = True
        self.assertEqual(decode(grid), body['uri'])


if __name__ == '__main__':
    unittest.main()
