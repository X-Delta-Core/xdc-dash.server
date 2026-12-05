# XDC Control - (c) 2026 X Delta Core - XDC-SIG:9d46e0fc21d9eb4e - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Códigos QR sem dependências (ISO/IEC 18004): modo byte, correção de erros M, versões 1 a 10.

Chega para ligações otpauth:// (até 213 bytes) e devolve SVG: o painel mostra-o como imagem `data:` (a política de
segurança só deixa carregar imagens do próprio painel ou `data:`), sem pedidos a serviços externos que veriam o segredo."""
import base64

VERSIONS = range(1, 11)
# Por versão (índice = versão), nível M: códigos de correção por bloco e número de blocos (tabela 9 da norma).
ECC_PER_BLOCK = (None, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26)
BLOCKS = (None, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5)
FORMAT_M = 0b00          # bits do nível de correção M no formato
QUIET = 4                # margem branca obrigatória, em módulos


# ---------------------------------------------------------------- Reed-Solomon sobre GF(256), polinómio 0x11D
def _gf_mul(x, y):
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z & 0xFF


def rs_divisor(degree):
    """Coeficientes (sem o termo de maior grau) do gerador ∏ (x − α^i), i = 0…degree−1."""
    result = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            result[j] = _gf_mul(result[j], root)
            if j + 1 < degree:
                result[j] ^= result[j + 1]
        root = _gf_mul(root, 0x02)
    return result


def rs_remainder(data, divisor):
    result = [0] * len(divisor)
    for b in data:
        factor = b ^ result.pop(0)
        result.append(0)
        for i, coef in enumerate(divisor):
            result[i] ^= _gf_mul(coef, factor)
    return result


# ---------------------------------------------------------------- tamanhos
def raw_modules(version):
    """Módulos disponíveis para dados e correção (sem padrões de função nem formato/versão)."""
    result = (16 * version + 128) * version + 64
    if version >= 2:
        n = version // 7 + 2
        result -= (25 * n - 10) * n - 55
        if version >= 7:
            result -= 36
    return result


def data_codewords(version):
    return raw_modules(version) // 8 - ECC_PER_BLOCK[version] * BLOCKS[version]


def capacity(version):
    """Bytes de texto que cabem (modo byte: 4 bits de modo + 8 ou 16 de contagem)."""
    return (data_codewords(version) * 8 - 4 - (8 if version < 10 else 16)) // 8


def alignment_positions(version):
    if version == 1:
        return []
    n = version // 7 + 2
    step = (version * 4 + n * 2 + 1) // (n * 2 - 2) * 2
    size = version * 4 + 17
    return [6] + [size - 7 - i * step for i in range(n - 1)][::-1]


def format_bits(mask):
    data = FORMAT_M << 3 | mask
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    return (data << 10 | rem) ^ 0x5412


def version_bits(version):
    rem = version
    for _ in range(12):
        rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
    return version << 12 | rem


# ---------------------------------------------------------------- codificação
def encode_data(payload, version):
    """Bits do modo byte + terminador + enchimento, divididos em blocos com a correção, intercalados."""
    bits = []

    def put(value, length):
        bits.extend((value >> i) & 1 for i in range(length - 1, -1, -1))
    put(0b0100, 4)
    put(len(payload), 8 if version < 10 else 16)
    for b in payload:
        put(b, 8)
    capacity_bits = data_codewords(version) * 8
    put(0, min(4, capacity_bits - len(bits)))
    put(0, -len(bits) % 8)
    pad = 0xEC
    while len(bits) < capacity_bits:
        put(pad, 8)
        pad ^= 0xEC ^ 0x11
    data = [int(''.join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    count, ecc_len = BLOCKS[version], ECC_PER_BLOCK[version]
    raw = raw_modules(version) // 8
    short_count = count - raw % count
    short_len = raw // count
    divisor = rs_divisor(ecc_len)
    blocks, k = [], 0
    for i in range(count):
        size = short_len - ecc_len + (0 if i < short_count else 1)
        chunk = data[k:k + size]
        k += size
        blocks.append((chunk, rs_remainder(chunk, divisor)))
    out = []
    for i in range(max(len(b[0]) for b in blocks)):
        out.extend(b[0][i] for b in blocks if i < len(b[0]))
    for i in range(ecc_len):
        out.extend(b[1][i] for b in blocks)
    return out


class _Grid:
    def __init__(self, version):
        self.version, self.size = version, version * 4 + 17
        self.dark = [[False] * self.size for _ in range(self.size)]
        self.fixed = [[False] * self.size for _ in range(self.size)]

    def set(self, x, y, dark):
        self.dark[y][x] = bool(dark)
        self.fixed[y][x] = True

    def finder(self, cx, cy):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < self.size and 0 <= y < self.size:
                    d = max(abs(dx), abs(dy))
                    self.set(x, y, d not in (2, 4))

    def alignment(self, cx, cy):
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                self.set(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)

    def functions(self):
        n = self.size
        for i in range(n):
            self.set(6, i, i % 2 == 0)
            self.set(i, 6, i % 2 == 0)
        self.finder(3, 3)
        self.finder(n - 4, 3)
        self.finder(3, n - 4)
        pos = alignment_positions(self.version)
        last = len(pos) - 1
        for i, a in enumerate(pos):
            for j, b in enumerate(pos):
                if not (i == 0 and j == 0 or i == 0 and j == last or i == last and j == 0):
                    self.alignment(a, b)
        self.draw_format(0)       # reserva as zonas; o valor certo entra depois de escolher a máscara
        self.draw_version()

    def draw_format(self, mask):
        bits, n = format_bits(mask), self.size
        bit = lambda i: (bits >> i) & 1
        for i in range(6):
            self.set(8, i, bit(i))
        self.set(8, 7, bit(6))
        self.set(8, 8, bit(7))
        self.set(7, 8, bit(8))
        for i in range(9, 15):
            self.set(14 - i, 8, bit(i))
        for i in range(8):
            self.set(n - 1 - i, 8, bit(i))
        for i in range(8, 15):
            self.set(8, n - 15 + i, bit(i))
        self.set(8, n - 8, True)  # módulo escuro fixo

    def draw_version(self):
        if self.version < 7:
            return
        bits = version_bits(self.version)
        for i in range(18):
            b = (bits >> i) & 1
            a, c = self.size - 11 + i % 3, i // 3
            self.set(a, c, b)
            self.set(c, a, b)

    def draw_codewords(self, data):
        i, n, total = 0, self.size, len(data) * 8
        right = n - 1
        while right >= 1:
            if right == 6:
                right = 5
            for vert in range(n):
                for j in range(2):
                    x = right - j
                    upward = ((right + 1) & 2) == 0
                    y = n - 1 - vert if upward else vert
                    if not self.fixed[y][x] and i < total:
                        self.dark[y][x] = bool((data[i >> 3] >> (7 - (i & 7))) & 1)
                        i += 1
            right -= 2

    def apply_mask(self, mask):
        test = MASKS[mask]
        for y in range(self.size):
            for x in range(self.size):
                if not self.fixed[y][x] and test(x, y):
                    self.dark[y][x] = not self.dark[y][x]


MASKS = (
    lambda x, y: (x + y) % 2 == 0,
    lambda x, y: y % 2 == 0,
    lambda x, y: x % 3 == 0,
    lambda x, y: (x + y) % 3 == 0,
    lambda x, y: (x // 3 + y // 2) % 2 == 0,
    lambda x, y: x * y % 2 + x * y % 3 == 0,
    lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0,
)


def penalty(m):
    """Pontuação da norma (regras N1 a N4): a máscara com menos pontos é a que se lê melhor."""
    n, score = len(m), 0
    lines = [row for row in m] + [[m[y][x] for y in range(n)] for x in range(n)]
    finder_a = [True, False, True, True, True, False, True, False, False, False, False]
    finder_b = finder_a[::-1]
    for line in lines:
        run, color = 0, None
        for v in line:
            if v == color:
                run += 1
            else:
                if run >= 5:
                    score += 3 + run - 5
                run, color = 1, v
        if run >= 5:
            score += 3 + run - 5
        for i in range(n - 10):
            window = line[i:i + 11]
            if window == finder_a or window == finder_b:
                score += 40
    for y in range(n - 1):
        for x in range(n - 1):
            if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                score += 3
    dark = sum(map(sum, m))
    total = n * n
    score += abs(dark * 20 - total * 10) // total * 10
    return score


def matrix(text, mask=None):
    """Matriz de módulos (True = escuro), sem margem. `mask` força uma máscara (testes); senão escolhe a melhor."""
    payload = text.encode('utf-8') if isinstance(text, str) else bytes(text)
    version = next((v for v in VERSIONS if len(payload) <= capacity(v)), None)
    if version is None:
        raise ValueError(f'Texto demasiado longo para um código QR (máximo {capacity(VERSIONS[-1])} bytes).')
    grid = _Grid(version)
    grid.functions()
    grid.draw_codewords(encode_data(payload, version))
    best = None
    for candidate in (range(8) if mask is None else [mask]):
        grid.apply_mask(candidate)
        grid.draw_format(candidate)
        score = penalty(grid.dark)
        if best is None or score < best[0]:
            best = (score, candidate)
        grid.apply_mask(candidate)  # desfaz (XOR)
    grid.apply_mask(best[1])
    grid.draw_format(best[1])
    return grid.dark


def svg(text, scale=8, label='Código QR'):
    """SVG escuro sobre branco (também no tema escuro: os leitores precisam de contraste) com a margem de 4 módulos."""
    m = matrix(text)
    n = len(m) + 2 * QUIET
    path = ''.join(f'M{x + QUIET} {y + QUIET}h1v1h-1z' for y, row in enumerate(m) for x, v in enumerate(row) if v)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" width="{n * scale}" height="{n * scale}" '
            f'shape-rendering="crispEdges" role="img" aria-label="{label}"><rect width="{n}" height="{n}" fill="#fff"/>'
            f'<path fill="#000" d="{path}"/></svg>')


def data_uri(text, scale=8):
    return 'data:image/svg+xml;base64,' + base64.b64encode(svg(text, scale).encode()).decode()
