# XDC Control - (c) 2026 X Delta Core - XDC-SIG:c5f78e176408f8bc - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Tarefas agendadas de cada projeto (o «cron» do projeto): limpezas, `php artisan schedule:run`, envio de emails, cópias…

Cada tarefa é um temporizador systemd e um serviço oneshot (`xdc-task-<projeto>-<id>.timer/.service`), escritos de forma
atómica em /etc/systemd/system e apagados com a tarefa ou com o projeto. O comando corre na pasta `current` do projeto, como
o utilizador isolado do projeto e com o `shared/.env` carregado, com limite de tempo e sem sobreposição: se a execução anterior
ainda estiver a correr, o temporizador não arranca outra (o systemd junta o pedido à execução em curso). A saída fica no journal
da unidade; o painel regista cada execução (início, duração, código de saída) a partir do estado da unidade.

Agenda: predefinições (de N em N minutos, de hora a hora, diária, semanal, mensal) ou uma expressão cron validada, convertida
para o `OnCalendar` do systemd. O comando segue as regras do comando de arranque dos projetos (sem metacaracteres da shell); quem
precisa de pipes ou de vários comandos liga explicitamente «executar com /bin/sh -c», com a mesma proteção de aspas do painel.

Fora de um Linux com systemd (desenvolvimento) a API guarda e mostra as tarefas, mas não cria unidades nem as executa."""
import datetime
import json
import os
import re
import secrets
import shutil
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import store, system

router = APIRouter(prefix='/api')
UNITS = Path(os.environ.get('XDC_UNIT_DIR', '/etc/systemd/system'))
TASK_ID = re.compile(r'[0-9a-f]{8}')
NAME = re.compile(r'[^\x00-\x1f\x7f]{1,60}')
SHELL_COMMAND = re.compile(r'[^\x00-\x08\x0a-\x1f\x7f]{1,2000}')
KINDS = ('interval', 'hourly', 'daily', 'weekly', 'monthly', 'cron')
MAX_TASKS = 50
KEEP_RUNS = 30
WEEKDAYS = ('Domingo', 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado')
SYSTEMD_DAYS = ('Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat')
ALIASES = {'@hourly': '0 * * * *', '@daily': '0 0 * * *', '@midnight': '0 0 * * *', '@weekly': '0 0 * * 0', '@monthly': '0 0 1 * *',
           '@yearly': '0 0 1 1 *', '@annually': '0 0 1 1 *'}
MONTHS = ('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec')
DAYS = ('sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat')
FIELDS = (('minuto', 0, 59, None), ('hora', 0, 23, None), ('dia do mês', 1, 31, None), ('mês', 1, 12, MONTHS), ('dia da semana', 0, 7, DAYS))
_schema = set()


# ---------------------------------------------------------------- agenda: cron → conjuntos → OnCalendar
def _value(text, low, names, label):
    text = text.lower()
    if names and text in names:
        return names.index(text) + (1 if names is MONTHS else 0)
    if not text.isdigit():
        raise ValueError(f'Valor inválido no campo {label}: «{text}».')
    return int(text)


def parse_field(text, label, low, high, names=None):
    out = set()
    for part in text.split(','):
        if not part:
            raise ValueError(f'Campo {label} com uma vírgula a mais.')
        base, _, step = part.partition('/')
        if step and (not step.isdigit() or int(step) < 1):
            raise ValueError(f'Intervalo inválido no campo {label}: «{part}».')
        if base == '*':
            a, b = low, high
        elif '-' in base:
            first, _, last = base.partition('-')
            a, b = _value(first, low, names, label), _value(last, low, names, label)
        else:
            a = _value(base, low, names, label)
            b = high if step else a
        if not (low <= a <= high and low <= b <= high) or a > b:
            raise ValueError(f'Fora dos limites no campo {label} ({low}–{high}): «{part}».')
        out.update(range(a, b + 1, int(step) if step else 1))
    return out


def parse_cron(expression):
    """Expressão cron de 5 campos (ou @hourly, @daily…) → dicionário de conjuntos. Levanta ValueError com a explicação."""
    text = ' '.join((expression or '').split())
    text = ALIASES.get(text.lower(), text)
    if text.startswith('@'):
        raise ValueError('Só @hourly, @daily, @weekly, @monthly e @yearly (o @reboot não é uma agenda).')
    parts = text.split(' ')
    if len(parts) != 5:
        raise ValueError('A expressão cron tem 5 campos: minuto hora dia-do-mês mês dia-da-semana (ex.: «*/15 * * * *»).')
    sets = {}
    for (label, low, high, names), part, key in zip(FIELDS, parts, ('minute', 'hour', 'dom', 'month', 'dow')):
        sets[key] = parse_field(part, label, low, high, names)
    if 7 in sets['dow']:
        sets['dow'] = (sets['dow'] - {7}) | {0}
    if parts[2] != '*' and parts[4] != '*':
        raise ValueError('Usa o dia do mês ou o dia da semana, não os dois: o cron junta-os com «ou» e o systemd com «e».')
    sets['expression'] = text
    if next_run(sets, time.time(), horizon_days=366 * 5) is None:
        raise ValueError('Esta agenda nunca acontece (por exemplo, 31 de fevereiro).')
    return sets


def _component(values, low, high, width=2):
    values = sorted(values)
    if values == list(range(low, high + 1)):
        return '*'
    if len(values) > 2:
        step = values[1] - values[0]
        if step > 1 and all(b - a == step for a, b in zip(values, values[1:])) and values[-1] + step > high:
            return f'{values[0]:0{width}d}/{step}'
    return ','.join(f'{v:0{width}d}' for v in values)


def on_calendar(sets):
    """Conjuntos → expressão OnCalendar do systemd (dias da semana em inglês, como o systemd quer)."""
    runs, days = [], ''
    for d in sorted(sets['dow']):
        if runs and d == runs[-1][1] + 1:
            runs[-1][1] = d
        else:
            runs.append([d, d])
    if sets['dow'] != set(range(7)):      # dias seguidos como intervalo (Mon..Fri), que o systemd aceita desde sempre
        days = ','.join(SYSTEMD_DAYS[a] if a == b else f'{SYSTEMD_DAYS[a]},{SYSTEMD_DAYS[b]}' if b == a + 1 else f'{SYSTEMD_DAYS[a]}..{SYSTEMD_DAYS[b]}' for a, b in runs) + ' '
    month = _component(sets['month'], 1, 12)
    dom = _component(sets['dom'], 1, 31)
    return f"{days}*-{month}-{dom} {_component(sets['hour'], 0, 23)}:{_component(sets['minute'], 0, 59)}:00"


def next_run(sets, after, horizon_days=400):
    """A próxima hora (local) em que a agenda dispara depois de `after`, ou None. Salta dias e horas inteiros que não servem."""
    moment = datetime.datetime.fromtimestamp(after).replace(second=0, microsecond=0) + datetime.timedelta(minutes=1)
    limit = moment + datetime.timedelta(days=horizon_days)
    while moment < limit:
        if moment.month not in sets['month']:
            moment = (moment.replace(day=1) + datetime.timedelta(days=32)).replace(day=1, hour=0, minute=0)
            continue
        if moment.day not in sets['dom'] or (moment.isoweekday() % 7) not in sets['dow']:
            moment = (moment + datetime.timedelta(days=1)).replace(hour=0, minute=0)
            continue
        if moment.hour not in sets['hour']:
            moment = (moment + datetime.timedelta(hours=1)).replace(minute=0)
            continue
        if moment.minute not in sets['minute']:
            moment += datetime.timedelta(minutes=1)
            continue
        return moment.timestamp()
    return None


def _hhmm(text):
    m = re.fullmatch(r'([01]?\d|2[0-3]):([0-5]\d)', (text or '').strip())
    if not m:
        raise ValueError('Hora inválida: usa HH:MM (ex.: 03:30).')
    return int(m[1]), int(m[2])


def to_cron(task):
    """A agenda de uma tarefa (predefinição ou cron) como expressão cron de 5 campos."""
    kind = task.get('kind')
    if kind == 'interval':
        every = int(task.get('every') or 0)
        if not 1 <= every <= 59:
            raise ValueError('O intervalo é de 1 a 59 minutos (para mais, usa «de hora a hora» ou cron).')
        return '* * * * *' if every == 1 else f'*/{every} * * * *'
    if kind == 'hourly':
        minute = int(task.get('minute') or 0)
        if not 0 <= minute <= 59:
            raise ValueError('O minuto é de 0 a 59.')
        return f'{minute} * * * *'
    if kind in ('daily', 'weekly', 'monthly'):
        hour, minute = _hhmm(task.get('time'))
        if kind == 'daily':
            return f'{minute} {hour} * * *'
        if kind == 'weekly':
            day = int(task.get('weekday') if task.get('weekday') is not None else 1)
            if not 0 <= day <= 6:
                raise ValueError('Dia da semana inválido.')
            return f'{minute} {hour} * * {day}'
        day = int(task.get('day') or 1)
        if not 1 <= day <= 28:
            raise ValueError('O dia do mês é de 1 a 28 (todos os meses o têm).')
        return f'{minute} {hour} {day} * *'
    if kind == 'cron':
        return ' '.join((task.get('cron') or '').split())
    raise ValueError('Tipo de agenda inválido.')


def describe(task):
    kind = task.get('kind')
    if kind == 'interval':
        n = int(task.get('every') or 1)
        return 'A cada minuto' if n == 1 else f'A cada {n} minutos'
    if kind == 'hourly':
        return f"De hora a hora, ao minuto {int(task.get('minute') or 0):02d}"
    if kind == 'daily':
        return f"Todos os dias às {task.get('time')}"
    if kind == 'weekly':
        return f"{WEEKDAYS[int(task.get('weekday') or 0)]} às {task.get('time')}, todas as semanas"
    if kind == 'monthly':
        return f"Dia {int(task.get('day') or 1)} de cada mês às {task.get('time')}"
    return f"Cron «{task.get('cron')}»"


def schedule(task):
    """{cron, on_calendar, next_runs} de uma tarefa; ValueError se a agenda for inválida."""
    expression = to_cron(task)
    sets = parse_cron(expression)
    calendar = on_calendar(sets)
    if system.LINUX and shutil.which('systemd-analyze'):
        try:
            system.run(['systemd-analyze', 'calendar', calendar], timeout=10)
        except RuntimeError as exc:
            raise ValueError(f'O systemd não aceita a agenda {calendar}: {str(exc)[-200:]}') from exc
    upcoming, moment = [], time.time()
    for _ in range(3):
        moment = next_run(sets, moment)
        if moment is None:
            break
        upcoming.append(moment)
    return {'cron': sets['expression'], 'on_calendar': calendar, 'next_runs': upcoming, 'text': describe(task)}


# ---------------------------------------------------------------- comando
def check_command(command, shell):
    from . import deploy
    command = (command or '').strip()
    if shell:
        if not SHELL_COMMAND.fullmatch(command):
            raise ValueError('Comando inválido: uma só linha, até 2000 caracteres, sem caracteres de controlo.')
    elif not deploy.START_COMMAND.fullmatch(command):
        raise ValueError('Comando inválido: só programa e argumentos simples (letras, números e . / _ - : = $ @ ,), até 12 argumentos. '
                         'Para pipes, redireções, aspas ou vários comandos liga «Executar com /bin/sh -c».')
    return command


def exec_start(task):
    """Como o comando de arranque dos projetos Python: /bin/sh -c com as aspas do painel (que também protegem % e $ do systemd)."""
    from .apis import _systemd_quote
    return '/bin/sh -c ' + _systemd_quote(task['command'] if task.get('shell') else 'exec ' + task['command'])


# ---------------------------------------------------------------- unidades systemd
def unit_name(site_id, task_id):
    return f'xdc-task-{site_id}-{task_id}'


def _safe_text(text):
    return re.sub(r'[\x00-\x1f\x7f]', ' ', text).replace('\\', '/').replace('%', '%%')


def _path_for(site, base):
    extra = [f'{base}/current/.venv/bin', f'{base}/current/node_modules/.bin', f'{base}/current/vendor/bin']
    if site.get('runtime') == 'node':
        try:
            from . import stack
            folder = stack.node_launch(base / 'current')[1]
            if folder:
                extra.append(folder.split(':', 1)[0])
        except Exception:
            pass
    return ':'.join([*extra, '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin'])


def service_text(site, task):
    from . import deploy
    base, user = deploy.site_path(site), deploy.user_for(site)
    home = deploy.user_home(user) or str(base)
    name = unit_name(site['id'], task['id'])
    return f'''# Managed by XDC Control: tarefa agendada do projeto «{site['id']}». Edita-a em Sites → {site['id']} → Tarefas.
[Unit]
Description=XDC tarefa {_safe_text(task['name'])} ({site['id']})
After=network.target
[Service]
Type=oneshot
User={user}
Group={user}
WorkingDirectory={base}/current
Environment=HOME={home}
Environment=PATH={_path_for(site, base)}
Environment=XDC_TASK={task['id']}
EnvironmentFile=-{base}/shared/.env
ExecStart={exec_start(task)}
TimeoutStartSec={int(task.get('timeout') or 3600)}
SyslogIdentifier={name}
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths={base} {home}
CPUAccounting=true
MemoryAccounting=true
Nice=5
IOSchedulingClass=best-effort
IOSchedulingPriority=6
'''


def timer_text(site, task, calendar):
    name = unit_name(site['id'], task['id'])
    return f'''# Managed by XDC Control: agenda da tarefa «{_safe_text(task['name'])}» do projeto «{site['id']}».
[Unit]
Description=XDC agenda {_safe_text(task['name'])} ({site['id']})
[Timer]
OnCalendar={calendar}
AccuracySec=1s
Persistent=false
Unit={name}.service
[Install]
WantedBy=timers.target
'''


def can_apply():
    return system.LINUX and system.capabilities()['systemd'] and system.capabilities()['privileged']


def _write_atomic(path, text):
    temporary = path.with_name(f'.{path.name}.tmp')
    temporary.write_text(text, encoding='utf-8')
    temporary.chmod(0o644)
    os.replace(temporary, path)


def _systemctl(*args):
    return system.run(['systemctl', *args], check=False, timeout=60)


def apply(site, task, reload=True):
    """Escreve (ou reescreve) as duas unidades e liga ou desliga o temporizador. Devolve False fora de um Linux com systemd."""
    if not can_apply():
        return False
    name = unit_name(site['id'], task['id'])
    calendar = schedule(task)['on_calendar']
    _write_atomic(UNITS / f'{name}.service', service_text(site, task))
    _write_atomic(UNITS / f'{name}.timer', timer_text(site, task, calendar))
    if reload:
        _systemctl('daemon-reload')
    if task.get('enabled', True):
        _systemctl('enable', '--now', f'{name}.timer')
        _systemctl('restart', f'{name}.timer')            # agenda nova: recalcula a próxima execução
    else:
        _systemctl('disable', '--now', f'{name}.timer')
    return True


def unapply(site_id, task_id, reload=True):
    if not can_apply():
        return False
    name = unit_name(site_id, task_id)
    _systemctl('disable', '--now', f'{name}.timer')
    _systemctl('stop', f'{name}.service')
    for suffix in ('timer', 'service'):
        (UNITS / f'{name}.{suffix}').unlink(missing_ok=True)
    if reload:
        _systemctl('daemon-reload')
        _systemctl('reset-failed', f'{name}.service')
    return True


# ---------------------------------------------------------------- armazenamento
def ensure_schema():
    key = str(store.DATA)
    if key in _schema:
        return
    with store.connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS site_tasks(site TEXT NOT NULL, id TEXT NOT NULL, config TEXT NOT NULL, PRIMARY KEY(site, id));
        CREATE TABLE IF NOT EXISTS site_task_runs(site TEXT NOT NULL, task TEXT NOT NULL, run TEXT NOT NULL, started REAL, finished REAL,
            code INTEGER, result TEXT, PRIMARY KEY(site, task, run));
        CREATE INDEX IF NOT EXISTS site_task_runs_started ON site_task_runs(site, task, started);
        ''')
    _schema.add(key)


def tasks(site_id):
    ensure_schema()
    rows = store.query('SELECT config FROM site_tasks WHERE site=?', (site_id,))
    return sorted((json.loads(r['config']) for r in rows), key=lambda t: (t.get('created') or 0, t['id']))


def task(site_id, task_id):
    return next((t for t in tasks(site_id) if t['id'] == task_id), None)


def _save(site_id, config):
    ensure_schema()
    store.execute('INSERT OR REPLACE INTO site_tasks VALUES (?,?,?)', (site_id, config['id'], json.dumps(config)))


def runs(site_id, task_id, limit=10):
    ensure_schema()
    return store.query('SELECT run, started, finished, code, result FROM site_task_runs WHERE site=? AND task=? ORDER BY started DESC LIMIT ?', (site_id, task_id, limit))


def record_run(site_id, task_id, run, started, finished, code, result):
    ensure_schema()
    store.execute('INSERT OR REPLACE INTO site_task_runs VALUES (?,?,?,?,?,?,?)', (site_id, task_id, run, started, finished, code, result))
    store.execute('''DELETE FROM site_task_runs WHERE site=? AND task=? AND run NOT IN
        (SELECT run FROM site_task_runs WHERE site=? AND task=? ORDER BY started DESC LIMIT ?)''', (site_id, task_id, site_id, task_id, KEEP_RUNS))


def purge(site_id, log=print):
    """O projeto foi eliminado: tira os temporizadores e serviços das tarefas e esquece-as."""
    ensure_schema()
    found = tasks(site_id)
    for t in found:
        unapply(site_id, t['id'], reload=False)
    if found and can_apply():
        _systemctl('daemon-reload')
    if found:
        log(f'{len(found)} tarefa(s) agendada(s) removida(s).')
    store.execute('DELETE FROM site_tasks WHERE site=?', (site_id,))
    store.execute('DELETE FROM site_task_runs WHERE site=?', (site_id,))


def refresh_site(site):
    """Depois de publicar: reescreve as unidades (o PATH do Node pode ter mudado com a versão nova)."""
    found = tasks(site['id'])
    if not found or not can_apply():
        return 0
    for t in found:
        apply(site, t, reload=False)
    _systemctl('daemon-reload')
    return len(found)


# ---------------------------------------------------------------- estado das unidades e execuções
def _stamp(value):
    """Instante de `systemctl show --timestamp=unix` (@1733400000) ou em microssegundos; None se vazio."""
    value = (value or '').strip()
    if value.startswith('@'):
        value = value[1:]
    try:
        number = float(value)
    except ValueError:
        return None
    if number <= 0:
        return None
    return number / 1e6 if number > 1e12 else number


def unit_states(site_id, task_ids):
    """{id: {active, result, started, finished, code, invocation, next, last_trigger, timer}} num só `systemctl show`."""
    if not task_ids or not system.LINUX or not system.capabilities()['systemd']:
        return {}
    names = [f'{unit_name(site_id, t)}.{s}' for t in task_ids for s in ('service', 'timer')]
    raw = system.run(['systemctl', 'show', '--timestamp=unix', *names, '-p', 'Id', '-p', 'ActiveState', '-p', 'Result', '-p', 'ExecMainStartTimestamp',
                      '-p', 'ExecMainExitTimestamp', '-p', 'ExecMainStatus', '-p', 'InvocationID', '-p', 'NextElapseUSecRealtime', '-p', 'LastTriggerUSec',
                      '-p', 'UnitFileState', '-p', 'LoadState'], check=False, timeout=20)
    out = {}
    prefix = f'xdc-task-{site_id}-'
    for block in raw.split('\n\n'):
        values = dict(line.split('=', 1) for line in block.splitlines() if '=' in line)
        unit = values.get('Id', '')
        if not unit.startswith(prefix):
            continue
        tid, _, suffix = unit[len(prefix):].partition('.')
        state = out.setdefault(tid, {})
        if values.get('LoadState') == 'not-found':
            continue
        if suffix == 'service':
            state.update(active=values.get('ActiveState'), result=values.get('Result'), started=_stamp(values.get('ExecMainStartTimestamp')),
                         finished=_stamp(values.get('ExecMainExitTimestamp')), invocation=values.get('InvocationID') or None,
                         code=int(values['ExecMainStatus']) if values.get('ExecMainStatus', '').lstrip('-').isdigit() else None)
        else:
            state.update(timer=values.get('ActiveState'), next=_stamp(values.get('NextElapseUSecRealtime')), last_trigger=_stamp(values.get('LastTriggerUSec')),
                         installed=True)
    return out


MATCH_SECONDS = 30            # uma execução pedida em «Executar agora» e a que o systemd arrancou são a mesma se distam menos que isto
JOURNAL_FAILED = re.compile(r"Failed with result '([a-z-]+)'")
JOURNAL_STATUS = re.compile(r'Main process exited, code=\w+, status=(\d+)')


def journal_outcome(text, started):
    """(terminou, código, resultado) da primeira execução depois de `started` num `journalctl -o short-unix`, ou None se ainda não acabou.

    Uma tarefa sem temporizador ativo (em pausa e executada à mão) não tem quem a referencie: quando termina, o systemd descarrega a
    unidade e o `systemctl show` deixa de saber quando começou e como acabou. O registo do sistema guarda-o."""
    code = None
    for line in text.splitlines():
        stamp, _, message = line.partition(' ')
        try:
            when = float(stamp)
        except ValueError:
            continue
        if when < started - 2:
            continue
        found = JOURNAL_STATUS.search(message)
        if found:
            code = int(found.group(1))
        failed = JOURNAL_FAILED.search(message)
        if failed:
            return when, code if code is not None else 1, failed.group(1)
        if 'Deactivated successfully' in message or message.rstrip().endswith(': Succeeded.'):
            return when, code or 0, 'success'
    return None


def _finish_from_journal(site_id, task_id, row):
    try:
        text = system.run(['journalctl', '-u', f'{unit_name(site_id, task_id)}.service', '--no-pager', '-o', 'short-unix',
                           '--since', f"@{int(row['started']) - 2}"], check=False, timeout=20)
    except RuntimeError:
        return False
    outcome = journal_outcome(text, row['started'])
    if outcome:
        finished, code, result = outcome
        record_run(site_id, task_id, row['run'], row['started'], finished, code, result)
        return True
    if time.time() - row['started'] > 86400 * 2:      # sem registo (journal rodado): não fica «a correr» para sempre
        record_run(site_id, task_id, row['run'], row['started'], None, None, 'unknown')
        return True
    return False


def poll(site_ids=None):
    """Regista a última execução de cada tarefa (corre de minuto a minuto e quando alguém abre o separador)."""
    if not system.LINUX or not system.capabilities()['systemd']:
        return 0
    ensure_schema()
    wanted = site_ids or [r['site'] for r in store.query('SELECT DISTINCT site FROM site_tasks')]
    count = 0
    for site_id in wanted:
        ids = [t['id'] for t in tasks(site_id)]
        states = unit_states(site_id, ids)
        for tid in ids:
            state = states.get(tid, {})
            running = state.get('active') in ('activating', 'deactivating')
            if state.get('started'):
                run = f"{state['started']:.6f}"
                # a linha provisória de «Executar agora» é substituída pela que o systemd conhece
                store.execute("DELETE FROM site_task_runs WHERE site=? AND task=? AND run<>? AND result='running' AND ABS(started-?)<?",
                              (site_id, tid, run, state['started'], MATCH_SECONDS))
                record_run(site_id, tid, run, state['started'], None if running else state.get('finished'),
                           None if running else state.get('code'), 'running' if running else state.get('result'))
                count += 1
            if running:
                continue
            for row in store.query("SELECT run, started FROM site_task_runs WHERE site=? AND task=? AND result='running'", (site_id, tid)):
                count += _finish_from_journal(site_id, tid, row)
    return count


def journal(site_id, task_id, run=None, lines=300):
    if not system.LINUX or not system.capabilities()['systemd']:
        return 'O registo das execuções fica disponível num servidor Linux com systemd.'
    args = ['journalctl', '-u', f'{unit_name(site_id, task_id)}.service', '--no-pager', '-o', 'short-iso', '-n', str(lines)]
    if run:
        row = store.query('SELECT started, finished FROM site_task_runs WHERE site=? AND task=? AND run=?', (site_id, task_id, run))
        if not row:
            raise HTTPException(404, 'Execução não encontrada.')
        args += ['--since', f"@{int(row[0]['started']) - 1}"]
        if row[0]['finished']:
            args += ['--until', f"@{int(row[0]['finished']) + 2}"]
    return system.run(args, check=False, timeout=20)


# ---------------------------------------------------------------- API
class TaskIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    kind: str = 'daily'
    every: int | None = Field(None, ge=1, le=59)
    minute: int | None = Field(None, ge=0, le=59)
    time: str | None = Field(None, max_length=5)
    weekday: int | None = Field(None, ge=0, le=6)
    day: int | None = Field(None, ge=1, le=28)
    cron: str | None = Field(None, max_length=120)
    command: str = Field(..., min_length=1, max_length=2000)
    shell: bool = False
    timeout: int = Field(3600, ge=10, le=86400)
    enabled: bool = True


class ToggleIn(BaseModel):
    enabled: bool


def _site(site_id):
    site = store.site(site_id)
    if not site:
        raise HTTPException(404, 'Site não encontrado.')
    return site


def _clean(data: TaskIn, previous=None):
    if data.kind not in KINDS:
        raise HTTPException(400, 'Tipo de agenda inválido.')
    name = ' '.join(data.name.split())
    if not NAME.fullmatch(name):
        raise HTTPException(400, 'Nome inválido.')
    config = {'name': name, 'kind': data.kind, 'command': data.command.strip(), 'shell': data.shell, 'timeout': data.timeout, 'enabled': data.enabled}
    for key in {'interval': ('every',), 'hourly': ('minute',), 'daily': ('time',), 'weekly': ('time', 'weekday'), 'monthly': ('time', 'day'), 'cron': ('cron',)}[data.kind]:
        config[key] = getattr(data, key)
    for key, default in (('weekday', 1), ('day', 1), ('minute', 0)):
        if key in config and config[key] is None:
            config[key] = default
    if config.get('time'):
        try:
            config['time'] = '%02d:%02d' % _hhmm(config['time'])
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
    try:
        config['command'] = check_command(config['command'], data.shell)
        info = schedule(config)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    config['cron_expression'] = info['cron']
    base = {'id': secrets.token_hex(4), 'created': time.time()} if previous is None else {k: previous[k] for k in ('id', 'created') if k in previous}
    return {**base, **config, 'updated': time.time()}


def _view(site, t, state, fallback_next=True):
    try:
        info = schedule(t)
    except ValueError as exc:
        info = {'cron': t.get('cron_expression'), 'on_calendar': None, 'next_runs': [], 'text': describe(t), 'error': str(exc)}
    history = runs(site['id'], t['id'])
    last = history[0] if history else None
    running = bool(state.get('active') in ('activating', 'deactivating')) or bool(last and last['result'] == 'running')
    nxt = state.get('next') if state.get('next') else (info['next_runs'][0] if fallback_next and info['next_runs'] and t.get('enabled', True) else None)
    for r in history:
        r['duration'] = round(r['finished'] - r['started'], 2) if r['started'] and r['finished'] else None
    return {**t, 'unit': unit_name(site['id'], t['id']), 'schedule_text': info['text'], 'cron_expression': info['cron'], 'on_calendar': info['on_calendar'],
            'schedule_error': info.get('error'), 'next_run': nxt if t.get('enabled', True) else None, 'running': running, 'last_run': last, 'runs': history,
            'installed': bool(state.get('installed'))}


@router.get('/sites/{site_id}/tasks')
def list_tasks(site_id: str):
    site = _site(site_id)
    found = tasks(site_id)
    try:
        poll([site_id])
    except Exception:
        pass
    states = unit_states(site_id, [t['id'] for t in found])
    from . import deploy
    current = None
    try:
        current = (deploy.site_path(site) / 'current').exists() if system.LINUX else None
    except Exception:
        current = None
    return {'supported': can_apply(), 'linux': system.LINUX, 'deployed': bool(site.get('deployed_at')), 'current': current,
            'user': deploy.user_for(site), 'directory': f"{(deploy.ROOT / site_id).as_posix()}/current", 'env_file': f"{(deploy.ROOT / site_id).as_posix()}/shared/.env",
            'tasks': [_view(site, t, states.get(t['id'], {})) for t in found], 'limit': MAX_TASKS}


@router.post('/schedules/check')
def check_schedule(data: dict):
    try:
        info = schedule({k: data.get(k) for k in ('kind', 'every', 'minute', 'time', 'weekday', 'day', 'cron')})
    except (ValueError, TypeError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return info


@router.post('/sites/{site_id}/tasks')
def create_task(site_id: str, data: TaskIn):
    site = _site(site_id)
    if len(tasks(site_id)) >= MAX_TASKS:
        raise HTTPException(409, f'Limite de {MAX_TASKS} tarefas por projeto.')
    config = _clean(data)
    _save(site_id, config)
    applied = _apply_or_rollback(site, config, None)
    store.audit('site.task.create', f"{site_id} · {config['name']} · {config['cron_expression']}")
    return {'ok': True, 'task': config, 'applied': applied}


def _apply_or_rollback(site, config, previous):
    try:
        return apply(site, config)
    except Exception as exc:
        if previous:
            _save(site['id'], previous)
            try:
                apply(site, previous)
            except Exception:
                pass
        else:
            store.execute('DELETE FROM site_tasks WHERE site=? AND id=?', (site['id'], config['id']))
            unapply(site['id'], config['id'])
        raise HTTPException(500, f'Não consegui criar o temporizador systemd: {str(exc)[-300:]}') from exc


@router.post('/sites/{site_id}/tasks/{task_id}')
def update_task(site_id: str, task_id: str, data: TaskIn):
    site = _site(site_id)
    previous = task(site_id, task_id)
    if not previous:
        raise HTTPException(404, 'Tarefa não encontrada.')
    config = _clean(data, previous)
    _save(site_id, config)
    applied = _apply_or_rollback(site, config, previous)
    store.audit('site.task.update', f"{site_id} · {config['name']} · {config['cron_expression']}")
    return {'ok': True, 'task': config, 'applied': applied}


@router.post('/sites/{site_id}/tasks/{task_id}/toggle')
def toggle_task(site_id: str, task_id: str, data: ToggleIn):
    site = _site(site_id)
    config = task(site_id, task_id)
    if not config:
        raise HTTPException(404, 'Tarefa não encontrada.')
    previous = dict(config)
    config['enabled'] = data.enabled
    _save(site_id, config)
    applied = _apply_or_rollback(site, config, previous)
    store.audit('site.task.resume' if data.enabled else 'site.task.pause', f"{site_id} · {config['name']}")
    return {'ok': True, 'task': config, 'applied': applied}


@router.delete('/sites/{site_id}/tasks/{task_id}')
def delete_task(site_id: str, task_id: str):
    _site(site_id)
    config = task(site_id, task_id)
    if not config:
        raise HTTPException(404, 'Tarefa não encontrada.')
    unapply(site_id, task_id)
    store.execute('DELETE FROM site_tasks WHERE site=? AND id=?', (site_id, task_id))
    store.execute('DELETE FROM site_task_runs WHERE site=? AND task=?', (site_id, task_id))
    store.audit('site.task.delete', f"{site_id} · {config['name']}")
    return {'ok': True}


@router.post('/sites/{site_id}/tasks/{task_id}/run')
def run_task(site_id: str, task_id: str):
    site = _site(site_id)
    config = task(site_id, task_id)
    if not config:
        raise HTTPException(404, 'Tarefa não encontrada.')
    if not can_apply():
        raise HTTPException(409, 'As tarefas só correm num servidor Linux com systemd (o painel está em modo de desenvolvimento).')
    name = unit_name(site_id, task_id)
    if not (UNITS / f'{name}.service').exists():
        apply(site, config)
    state = unit_states(site_id, [task_id]).get(task_id, {})
    if state.get('active') in ('activating', 'deactivating'):
        raise HTTPException(409, 'A tarefa já está a correr: espera que termine (as execuções nunca se sobrepõem).')
    started = time.time()
    system.run(['systemctl', 'start', '--no-block', f'{name}.service'], timeout=30)
    # fica no histórico mesmo que termine antes da próxima consulta (sem temporizador ativo o systemd esquece-a ao terminar)
    record_run(site_id, task_id, f'{started:.6f}', started, None, None, 'running')
    store.audit('site.task.run', f"{site_id} · {config['name']}")
    return {'ok': True, 'started': True}


@router.get('/sites/{site_id}/tasks/{task_id}/log')
def task_log(site_id: str, task_id: str, run: str | None = None):
    _site(site_id)
    if not TASK_ID.fullmatch(task_id) or not task(site_id, task_id):
        raise HTTPException(404, 'Tarefa não encontrada.')
    if run is not None and not re.fullmatch(r'\d{1,12}\.\d{1,6}', run):
        raise HTTPException(400, 'Execução inválida.')
    return {'log': journal(site_id, task_id, run)}
