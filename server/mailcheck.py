# XDC Keel - (c) 2026 X Delta Core - XDC-SIG:da0b662d9ee30025 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server
"""E-mail automático (2/4): verificação do DNS do domínio remetente (SPF, DKIM, DMARC, MX, PTR, MTA-STS, TLS-RPT), registos a publicar
e lista de verificação de entregabilidade. Não toca na base de dados nem em ficheiros: recebe os dados e devolve resultados.

As consultas vão por DNS sobre HTTPS (Cloudflare e Google, como o resto do painel) e podem ser trocadas por `resolver=` nos testes.
Estado de cada verificação: pass (ok), warn (melhorar), fail (corrigir já), info (opcional, não conta) e skip (não se aplica)."""
import hashlib
import ipaddress
import re

import httpx

RESOLVERS = (('Cloudflare', 'https://cloudflare-dns.com/dns-query'), ('Google', 'https://dns.google/resolve'))
TYPES = {'A': 1, 'NS': 2, 'CNAME': 5, 'PTR': 12, 'MX': 15, 'TXT': 16, 'AAAA': 28}
SPF_HINTS = {'brevo': 'spf.brevo.com', 'ses': 'amazonses.com', 'mailgun': 'mailgun.org', 'google': '_spf.google.com', 'microsoft': 'spf.protection.outlook.com'}
SPF_LOOKUP_LIMIT = 10
WEIGHTS = {'spf': 20, 'dkim': 25, 'dmarc': 20, 'mx': 5, 'ptr': 15, 'transport': 10, 'from': 5}


def _txt(value):
    """O texto de um registo TXT que o DoH devolve (`"parte1" "parte2"`) numa só cadeia."""
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', value)
    return ''.join(parts) if parts else value.strip('"')


def resolve(name, rtype):
    """Respostas como texto (TXT já junto, nomes sem o ponto final). [] = sem registo; None = não foi possível consultar."""
    name = name.strip().rstrip('.').lower()
    for _, url in RESOLVERS:
        try:
            r = httpx.get(url, params={'name': name, 'type': rtype}, headers={'accept': 'application/dns-json'}, timeout=6)
            payload = r.json()
        except Exception:
            continue
        if payload.get('Status') not in (0, 3):
            continue
        out = []
        for a in payload.get('Answer', []) or []:
            if a.get('type') != TYPES[rtype]:
                continue
            data = a.get('data', '')
            out.append(_txt(data) if rtype == 'TXT' else data.rstrip('.').lower() if rtype in ('PTR', 'CNAME', 'NS') else
                       re.sub(r'\.$', '', data.lower()) if rtype == 'MX' else data)
        return out
    return None


def _check(id, title, status, summary, found=None, expected=None, fix=''):
    return {'id': id, 'title': title, 'status': status, 'summary': summary, 'found': found or [], 'expected': expected, 'fix': fix}


# ---------------------------------------------------------------- SPF
def parse_spf(text):
    terms = text.split()
    return {'terms': terms[1:], 'all': next((t for t in terms[1:] if re.fullmatch(r'[+\-~?]?all', t)), None)}


def spf_lookups(domain, resolver, depth=0, seen=None):
    """Quantas consultas DNS o SPF gasta (limite de 10 da RFC 7208) e os IPv4/IPv6 que autoriza, seguindo os `include`."""
    seen = seen if seen is not None else set()
    if domain in seen or depth > 6:
        return 0, set(), []
    seen.add(domain)
    records = [r for r in (resolver(domain, 'TXT') or []) if r.lower().startswith('v=spf1')]
    if not records:
        return 0, set(), [f'sem SPF em {domain}'] if depth else []
    count, nets, notes = 0, set(), []
    for term in parse_spf(records[0])['terms']:
        bare = term.lstrip('+-~?')
        low = bare.lower()
        if low.startswith('ip4:') or low.startswith('ip6:'):
            try:
                nets.add(ipaddress.ip_network(bare[4:], strict=False))
            except ValueError:
                notes.append(f'rede inválida {bare}')
        elif low.startswith('include:') or low.startswith('redirect='):
            count += 1
            n, sub, more = spf_lookups(bare.split(':', 1)[-1].split('=', 1)[-1], resolver, depth + 1, seen)
            count, nets, notes = count + n, nets | sub, notes + more
        elif low in ('a', 'mx', 'ptr') or low.startswith(('a:', 'mx:', 'ptr:', 'exists:', 'a/', 'mx/')):
            count += 1
    return count, nets, notes


def spf_includes(text, include):
    return any(t.lower().lstrip('+') == f'include:{include.lower()}' for t in parse_spf(text)['terms'])


def merge_spf(existing, add_terms):
    """Acrescenta mecanismos a um SPF existente sem tirar nada nem afrouxar o `all` final; sem SPF cria um com `~all`."""
    if not existing:
        return 'v=spf1 ' + ' '.join(add_terms) + ' ~all'
    parsed = parse_spf(existing)
    terms = [t for t in parsed['terms'] if t != parsed['all']]
    for term in add_terms:
        if term.lower() not in (t.lower().lstrip('+') for t in terms):
            terms.append(term)
    return ' '.join(['v=spf1', *terms, parsed['all'] or '~all'])


def check_spf(domain, resolver, transport, include, ip, optional=False):
    found = [r for r in (resolver(domain, 'TXT') or []) if r.lower().startswith('v=spf1')]
    want = f'include:{include}' if transport == 'relay' and include else f'ip4:{ip}' if transport == 'direct' and ip and ':' not in ip else None
    expected = {'type': 'TXT', 'name': domain, 'value': merge_spf(found[0] if len(found) == 1 else None, [want] if want else [])}
    if not found:
        return _check('spf', 'SPF', 'fail', 'Não há registo SPF: os servidores que recebem não sabem quem pode enviar em nome do domínio.', [], expected,
                      'Publica este registo TXT no domínio (um só registo SPF por domínio).')
    if len(found) > 1:
        return _check('spf', 'SPF', 'fail', 'Há mais de um registo SPF: o resultado é «permerror» e o SPF falha sempre.', found, expected, 'Junta tudo num único registo TXT que comece por v=spf1.')
    parsed = parse_spf(found[0])
    lookups, nets, notes = spf_lookups(domain, resolver)
    problems, warns = [], []
    if parsed['all'] in (None, '+all', '?all', 'all'):
        problems.append('termina sem «~all» ou «-all» (qualquer servidor passa a poder enviar)')
    if lookups > SPF_LOOKUP_LIMIT:
        problems.append(f'gasta {lookups} consultas DNS (o limite é {SPF_LOOKUP_LIMIT})')
    if want:
        if transport == 'relay' and not spf_includes(found[0], include):
            warns.append(f'não inclui «{include}» (o serviço de reencaminhamento)')
        if transport == 'direct':
            try:
                address = ipaddress.ip_address(ip)
                if not any(address in net for net in nets if net.version == address.version):
                    warns.append(f'não autoriza o IP {ip}')
            except ValueError:
                pass
    elif transport == 'relay' and not optional:
        warns.append('indica nas definições o «include» SPF do serviço de reencaminhamento para o confirmar')
    if problems:
        return _check('spf', 'SPF', 'fail', 'O SPF tem um problema: ' + '; '.join(problems) + '.', found, expected, 'Corrige o registo TXT existente com o valor sugerido.')
    if warns:
        return _check('spf', 'SPF', 'warn', 'O SPF existe, mas ' + '; '.join(warns) + '.', found, expected, 'Acrescenta o mecanismo em falta ao registo SPF atual (não crees um segundo).')
    return _check('spf', 'SPF', 'pass', 'SPF publicado e válido.' + (f' Gasta {lookups} de {SPF_LOOKUP_LIMIT} consultas.' if lookups else ''), found)


# ---------------------------------------------------------------- DKIM
def parse_tags(text):
    tags = {}
    for part in text.split(';'):
        key, _, value = part.strip().partition('=')
        if key:
            tags[key.strip().lower()] = re.sub(r'\s+', '', value) if key.strip().lower() == 'p' else value.strip()
    return tags


def check_dkim(domain, selector, public_b64, resolver):
    name = f'{selector}._domainkey.{domain}'
    found = resolver(name, 'TXT')
    expected = {'type': 'TXT', 'name': name, 'value': f'v=DKIM1; k=rsa; p={public_b64}'} if public_b64 else None
    if not public_b64:
        return _check('dkim', 'DKIM', 'fail', 'Ainda não há chave DKIM no painel: gera uma no separador «Definições».', found or [], None, 'Gera a chave e publica o registo.')
    if not found:
        return _check('dkim', 'DKIM', 'fail', f'Não há registo DKIM em {name}: o correio sai sem assinatura verificável.', [], expected, 'Publica este registo TXT.')
    tags = parse_tags(found[0])
    if not tags.get('p'):
        return _check('dkim', 'DKIM', 'fail', 'A chave DKIM foi revogada (p= vazio).', found, expected, 'Publica o registo com a chave atual.')
    if tags['p'] != public_b64:
        return _check('dkim', 'DKIM', 'fail', 'O registo existe, mas a chave publicada é diferente da do painel: as assinaturas vão falhar.', found, expected,
                      'Substitui o valor do registo pelo sugerido (ou gera uma chave com outro seletor).')
    return _check('dkim', 'DKIM', 'pass', f'Chave DKIM publicada e igual à do painel (seletor «{selector}», RSA 2048).', found)


# ---------------------------------------------------------------- DMARC, MX, PTR, MTA-STS, TLS-RPT
def dmarc_record(domain, rua):
    return {'type': 'TXT', 'name': f'_dmarc.{domain}', 'value': f'v=DMARC1; p=none; adkim=r; aspf=r; fo=1; rua=mailto:{rua}'}


def check_dmarc(domain, resolver, rua):
    found = [r for r in (resolver(f'_dmarc.{domain}', 'TXT') or []) if r.lower().startswith('v=dmarc1')]
    expected = dmarc_record(domain, rua)
    if not found:
        return _check('dmarc', 'DMARC', 'fail', 'Não há DMARC: Gmail e Yahoo exigem-no a quem envia a sério e o domínio fica sem proteção contra falsificação.', [], expected,
                      'Publica este registo; começa em p=none para observar os relatórios.')
    tags = parse_tags(found[0])
    policy = tags.get('p', '').lower()
    if policy not in ('none', 'quarantine', 'reject'):
        return _check('dmarc', 'DMARC', 'fail', 'O DMARC não tem uma política p= válida.', found, expected, 'Corrige o registo.')
    if policy == 'none':
        return _check('dmarc', 'DMARC', 'warn', 'DMARC em modo de observação (p=none). Está certo no início; depois de 2 a 4 semanas de relatórios limpos passa a p=quarantine.', found, None,
                      'Quando os relatórios mostrarem só o teu correio legítimo, muda para p=quarantine e depois p=reject.')
    if tags.get('pct', '100') != '100':
        return _check('dmarc', 'DMARC', 'warn', f"O DMARC só se aplica a {tags['pct']}% do correio (pct).", found)
    return _check('dmarc', 'DMARC', 'pass', f'DMARC ativo com p={policy}.', found)


def check_mx(domain, resolver):
    found = resolver(domain, 'MX')
    if found is None:
        return _check('mx', 'MX', 'warn', 'Não foi possível consultar o MX agora.', [], None, 'Tenta de novo daqui a pouco.')
    if not found:
        return _check('mx', 'MX', 'fail', 'O domínio não tem MX: as respostas ao teu correio não chegam a lado nenhum e alguns filtros desconfiam de domínios que não recebem e-mail.', [], None,
                      'Aponta o MX do domínio para a caixa de correio que lê as respostas (por exemplo, a do operations@).')
    return _check('mx', 'MX', 'pass', 'O domínio recebe correio (MX publicado).', found)


def check_ptr(ip, helo, resolver, transport):
    if transport != 'direct':
        return _check('ptr', 'PTR (DNS inverso)', 'skip', 'Não se aplica ao reencaminhamento: quem envia é o IP do serviço de reencaminhamento.')
    if not ip:
        return _check('ptr', 'PTR (DNS inverso)', 'warn', 'Indica o IP público do servidor nas definições (entrega direta) para verificar o PTR.')
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return _check('ptr', 'PTR (DNS inverso)', 'fail', 'O IP indicado não é válido.')
    if not address.is_global:
        return _check('ptr', 'PTR (DNS inverso)', 'fail', 'Este IP é privado: não serve para entrega direta (nem sequer chega à porta 25 de ninguém).', [str(address)])
    ptrs = resolver(address.reverse_pointer, 'PTR')
    expected = {'type': 'PTR', 'name': str(address), 'value': helo or 'mail.exemplo.pt'}
    if not ptrs:
        return _check('ptr', 'PTR (DNS inverso)', 'fail', 'O IP não tem PTR. Quase todos os servidores recusam ou mandam para spam correio de IPs sem DNS inverso.', [], expected,
                      'O PTR define-se no fornecedor do IP (hosting/ISP), não no DNS do domínio. Peça-lhe que aponte para o nome do servidor.')
    forward = [a for p in ptrs for a in (resolver(p, 'A') or [])]
    if str(address) not in forward:
        return _check('ptr', 'PTR (DNS inverso)', 'fail', 'O PTR não é confirmado pelo DNS direto (o nome do PTR não aponta de volta para este IP).', ptrs, expected,
                      'Cria um registo A para o nome do PTR a apontar para este IP.')
    if helo and helo.lower() not in ptrs:
        return _check('ptr', 'PTR (DNS inverso)', 'warn', 'O PTR existe, mas é diferente do nome usado no HELO.', ptrs, expected, 'Usa o mesmo nome no HELO e no PTR.')
    return _check('ptr', 'PTR (DNS inverso)', 'pass', 'PTR existe e é confirmado pelo DNS direto.', ptrs)


def check_mta_sts(domain, resolver):
    found = [r for r in (resolver(f'_mta-sts.{domain}', 'TXT') or []) if 'v=STSv1' in r]
    if found:
        return _check('mta_sts', 'MTA-STS', 'pass', 'MTA-STS publicado (proteção do correio que entra no domínio).', found)
    return _check('mta_sts', 'MTA-STS', 'info', 'Opcional: MTA-STS obriga os outros servidores a falar TLS com o teu domínio. Não afeta o spam do correio que envias.', [], None,
                  'Só vale a pena se serves a caixa de correio do domínio.')


def check_tls_rpt(domain, resolver, rua):
    found = [r for r in (resolver(f'_smtp._tls.{domain}', 'TXT') or []) if 'v=TLSRPTv1' in r]
    expected = {'type': 'TXT', 'name': f'_smtp._tls.{domain}', 'value': f'v=TLSRPTv1; rua=mailto:{rua}'}
    if found:
        return _check('tls_rpt', 'TLS-RPT', 'pass', 'TLS-RPT publicado (relatórios de falhas de TLS).', found)
    return _check('tls_rpt', 'TLS-RPT', 'info', 'Opcional: TLS-RPT envia-te relatórios quando um servidor não consegue falar TLS contigo.', [], expected, 'Registo opcional.')


def same_value(kind, a, b):
    if kind == 'CNAME':
        return a.rstrip('.').lower() == b.rstrip('.').lower()
    return a.replace(' ', '') == b.replace(' ', '')


def check_provider_records(records, resolver):
    """Os registos que o serviço de envio pediu (CNAME de DKIM, verificação): estão no DNS com o valor certo?"""
    if not records:
        return None
    missing, wrong = [], []
    for r in records:
        found = resolver(r['name'], r['type']) or []
        if not found:
            missing.append(r['name'])
        elif not any(same_value(r['type'], f, r['value']) for f in found):
            wrong.append(r['name'])
    expected = {'type': records[0]['type'], 'name': records[0]['name'], 'value': records[0]['value']}
    if not missing and not wrong:
        return _check('provider', 'Registos do serviço de envio', 'pass', 'Os registos pedidos pelo serviço de envio estão publicados.')
    return _check('provider', 'Registos do serviço de envio', 'fail', 'Faltam registos do serviço de envio (DKIM ou verificação) ou têm um valor diferente. Sem eles o serviço pode recusar ou não assinar o correio.',
                  missing + wrong, expected, 'Publica-os (a Cloudflare faz isso por ti, em «Registos a publicar») e volta a verificar.')


# ---------------------------------------------------------------- tudo junto
def desired_records(domain, selector, public_b64, transport, include, ip, rua, existing_spf=None, tls_rpt=False, provider_records=()):
    """Os registos que o painel sabe publicar (nunca o MX, nunca o PTR)."""
    add = [f'include:{include}'] if transport == 'relay' and include else [f'ip4:{ip}'] if transport == 'direct' and ip and ':' not in ip else []
    records = []
    if add or not existing_spf:
        records.append({'id': 'spf', 'type': 'TXT', 'name': domain, 'value': merge_spf(existing_spf, add), 'merge': True})
    if public_b64:
        records.append({'id': 'dkim', 'type': 'TXT', 'name': f'{selector}._domainkey.{domain}', 'value': dkim_txt_value(public_b64)})
    records.append({'id': 'dmarc', 'type': 'TXT', 'name': f'_dmarc.{domain}', 'value': dmarc_record(domain, rua)['value'], 'only_if_missing': True})
    if tls_rpt:
        records.append({'id': 'tls_rpt', 'type': 'TXT', 'name': f'_smtp._tls.{domain}', 'value': f'v=TLSRPTv1; rua=mailto:{rua}', 'only_if_missing': True})
    for n, r in enumerate(provider_records or []):
        records.append({'id': f'provider{n + 1}', 'type': r['type'], 'name': r['name'], 'value': r['value']})
    return records


def dkim_txt_value(public_b64):
    return f'v=DKIM1; k=rsa; p={public_b64}'


def plan_id(entries):
    return hashlib.sha256(repr([(e['type'], e['name'], e['action'], e['value']) for e in entries]).encode()).hexdigest()[:16]


def checklist(cfg, domain_ok, counts):
    """O que ajuda a não cair em spam, e o que o painel já garante sozinho."""
    from_domain = (cfg.get('default_from') or '').rpartition('@')[2].lower()
    items = [
        ('from_domain', 'pass' if domain_ok and from_domain else 'warn', 'O remetente (From) é do domínio autenticado por SPF, DKIM e DMARC.',
         'Usa sempre endereços do mesmo domínio que assinas; um remetente de outro domínio quebra o alinhamento DMARC.'),
        ('return_path', 'pass', 'O Return-Path (remetente do envelope) coincide com o From, para o SPF alinhar com o DMARC.', 'O painel usa o mesmo endereço no envelope e no cabeçalho.'),
        ('text_part', 'pass', 'Todas as mensagens levam versão em texto e em HTML (multipart/alternative); se falta uma, o painel gera-a.', 'Mensagens só com imagens ou só com HTML pontuam mal.'),
        ('unsubscribe', 'pass', 'As notificações exigem List-Unsubscribe (e o clique único quando o endereço é https). O correio de segurança não leva.', 'A pessoa deve poder deixar de receber notificações.'),
        ('no_shorteners', 'pass', 'Encurtadores de endereços (bit.ly, t.co…) são recusados.', 'Usa o endereço completo do teu site.'),
        ('identity', 'pass', 'Message-ID, Date e «Auto-Submitted: auto-generated» vão sempre, e o Message-ID usa o teu domínio.', ''),
        ('suppression', 'pass', 'Endereços que rejeitaram por não existirem são suprimidos e nunca mais recebem correio.', 'Enviar de novo para moradas inexistentes é o caminho mais rápido para a lista negra.'),
        ('content', 'info', 'Escreve como uma pessoa: assunto claro, sem MAIÚSCULAS nem pontos de exclamação a mais, um só propósito por mensagem e uma ligação principal.', ''),
    ]
    sent14 = counts.get('sent_14d', 0)
    warm = 'pass' if sent14 >= 300 or counts.get('days_active', 0) >= 14 else 'warn' if sent14 else 'info'
    items.append(('warmup', warm, 'Aquecimento: começa com dezenas de mensagens por dia e duplica de dois em dois dias; um IP ou domínio novo que envia centenas de uma vez é suspeito.',
                  f'Nos últimos 14 dias saíram {sent14} mensagens.'))
    return [{'id': a, 'status': b, 'title': c, 'tip': d} for a, b, c, d in items]


def run_checks(domain, selector, public_b64, transport, include, ip, helo, rua, cfg, counts, resolver=None):
    resolver = resolver or resolve
    spf = check_spf(domain, resolver, transport, include, ip, optional=bool((cfg.get('relay') or {}).get('spf_optional')))
    dkim = check_dkim(domain, selector, public_b64, resolver)
    provider = check_provider_records(cfg.get('provider_records') or [], resolver)
    dmarc = check_dmarc(domain, resolver, rua)
    mx = check_mx(domain, resolver)
    ptr = check_ptr(ip, helo, resolver, transport)
    sts, rpt = check_mta_sts(domain, resolver), check_tls_rpt(domain, resolver, rua)
    transport_ok = (transport == 'relay' and bool((cfg.get('relay') or {}).get('host')) and (cfg['relay'].get('security') in ('starttls', 'tls') or False)) or transport == 'direct'
    relay_check = _check('transport', 'Transporte', 'pass' if transport_ok else 'fail',
                         ('Reencaminhamento SMTP com TLS configurado.' if transport == 'relay' else 'Entrega direta: depende do IP, do PTR e da porta 25 (ver PTR).') if transport_ok else
                         'O transporte não está configurado (ou não usa TLS): configura o reencaminhamento nas definições.', [],
                         None, 'Recomendado: um reencaminhamento (relay) na porta 587 com STARTTLS ou 465 com TLS.')
    from_domain = (cfg.get('default_from') or '').rpartition('@')[2].lower()
    from_ok = _check('from', 'Remetente', 'pass' if from_domain == domain else 'fail', 'O remetente pertence ao domínio verificado.' if from_domain == domain else
                     f'O remetente por omissão ({cfg.get("default_from")}) não é do domínio {domain}.')
    checks = [spf, dkim, *([provider] if provider else []), dmarc, mx, ptr, relay_check, from_ok, sts, rpt]
    weights = {'spf': WEIGHTS['spf'], 'dkim': WEIGHTS['dkim'], 'dmarc': WEIGHTS['dmarc'], 'mx': WEIGHTS['mx'], 'ptr': WEIGHTS['ptr'], 'transport': WEIGHTS['transport'], 'from': WEIGHTS['from'], 'provider': 10}
    value = {'pass': 1.0, 'warn': 0.5, 'fail': 0.0}
    counted = [c for c in checks if c['id'] in weights and c['status'] in value]
    total = sum(weights[c['id']] for c in counted)
    score = round(100 * sum(weights[c['id']] * value[c['status']] for c in counted) / total) if total else 0
    domain_ok = all(c['status'] == 'pass' for c in (spf, dkim)) and dmarc['status'] in ('pass', 'warn')
    return {'domain': domain, 'checks': checks, 'score': score, 'grade': 'A' if score >= 90 else 'B' if score >= 75 else 'C' if score >= 55 else 'D',
            'checklist': checklist(cfg, domain_ok, counts)}
