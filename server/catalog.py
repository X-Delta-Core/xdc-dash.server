# XDC Control - (c) 2026 X Delta Core - XDC-SIG:32907c49b53bff68 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Catálogo de containers prontos a instalar: cada entrada gera uma stack Compose com palavras-passe aleatórias,
publicada por omissão só em 127.0.0.1. Os dados ficam em volumes nomeados."""
import re
import secrets
import shutil

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import containers, discovery, store, system

router = APIRouter(prefix='/api/catalog')


def _entry(name, description, category, icon, image, port, inside, volumes=(), env=None, secrets_=(), command='', note=''):
    return {'name': name, 'description': description, 'category': category, 'icon': icon, 'image': image, 'port': port, 'inside': inside,
            'volumes': list(volumes), 'env': env or {}, 'secrets': list(secrets_), 'command': command, 'note': note}


CATALOG = {
    'postgres': _entry('PostgreSQL', 'Base de dados relacional.', 'Bases de dados', 'database', 'postgres:17', 5432, 5432, ['data:/var/lib/postgresql/data'],
                       {'POSTGRES_USER': 'postgres', 'POSTGRES_PASSWORD': '${DB_PASSWORD}'}, ['DB_PASSWORD']),
    'mariadb': _entry('MariaDB', 'Base de dados compatível com MySQL.', 'Bases de dados', 'database', 'mariadb:11', 3306, 3306, ['data:/var/lib/mysql'],
                      {'MARIADB_ROOT_PASSWORD': '${DB_PASSWORD}'}, ['DB_PASSWORD']),
    'sqlserver': _entry('SQL Server', 'Microsoft SQL Server (edição Express), habitual em ASP.NET.', 'Bases de dados', 'database', 'mcr.microsoft.com/mssql/server:2022-latest', 1433, 1433,
                        ['data:/var/opt/mssql'], {'ACCEPT_EULA': 'Y', 'MSSQL_PID': 'Express', 'MSSQL_SA_PASSWORD': '${SA_PASSWORD}'}, ['SA_PASSWORD'],
                        note='Precisa de pelo menos 2 GB de RAM livres. Ao instalar aceitas a licença da Microsoft.'),
    'mongo': _entry('MongoDB', 'Base de dados de documentos.', 'Bases de dados', 'database', 'mongo:8', 27017, 27017, ['data:/data/db'],
                    {'MONGO_INITDB_ROOT_USERNAME': 'admin', 'MONGO_INITDB_ROOT_PASSWORD': '${DB_PASSWORD}'}, ['DB_PASSWORD']),
    'redis': _entry('Redis', 'Cache e filas em memória.', 'Bases de dados', 'memory', 'redis:7-alpine', 6379, 6379, ['data:/data'], {}, ['REDIS_PASSWORD'],
                    command='redis-server --appendonly yes --requirepass ${REDIS_PASSWORD}'),
    'adminer': _entry('Adminer', 'Gestor de bases de dados no navegador.', 'Ferramentas', 'database', 'adminer:latest', 8081, 8080),
    'pgadmin': _entry('pgAdmin', 'Administração gráfica de PostgreSQL.', 'Ferramentas', 'database', 'dpage/pgadmin4:latest', 5050, 80, ['data:/var/lib/pgadmin'],
                      {'PGADMIN_DEFAULT_EMAIL': 'admin@example.com', 'PGADMIN_DEFAULT_PASSWORD': '${ADMIN_PASSWORD}'}, ['ADMIN_PASSWORD']),
    'nginx': _entry('Nginx', 'Servidor web para ficheiros estáticos.', 'Web e proxy', 'globe', 'nginx:1.28-alpine', 8088, 80, ['html:/usr/share/nginx/html']),
    'nginx-proxy-manager': _entry('Nginx Proxy Manager', 'Proxy com interface gráfica e certificados Let’s Encrypt.', 'Web e proxy', 'route', 'jc21/nginx-proxy-manager:latest', 8181, 81,
                                  ['data:/data', 'letsencrypt:/etc/letsencrypt'], note='Instala só a interface (porta 81). Para receber tráfego nas portas 80 e 443 edita o Compose da stack.'),
    'portainer': _entry('Portainer', 'Gestão gráfica do Docker.', 'Ferramentas', 'box', 'portainer/portainer-ce:lts', 9000, 9000, ['data:/data'],
                        note='Instalado sem acesso ao socket do Docker (o painel não o permite).'),
    'uptime-kuma': _entry('Uptime Kuma', 'Monitorização de disponibilidade com alertas.', 'Monitorização', 'shield-check', 'louislam/uptime-kuma:1', 3001, 3001, ['data:/app/data']),
    'grafana': _entry('Grafana', 'Painéis e gráficos de métricas.', 'Monitorização', 'cpu', 'grafana/grafana:latest', 3002, 3000, ['data:/var/lib/grafana'],
                      {'GF_SECURITY_ADMIN_PASSWORD': '${ADMIN_PASSWORD}'}, ['ADMIN_PASSWORD']),
    'n8n': _entry('n8n', 'Automação de fluxos de trabalho.', 'Aplicações', 'sparkles', 'docker.n8n.io/n8nio/n8n:latest', 5678, 5678, ['data:/home/node/.n8n'],
                  {'N8N_SECURE_COOKIE': 'false'}),
    'minio': _entry('MinIO', 'Armazenamento de objetos compatível com S3.', 'Aplicações', 'folder', 'minio/minio:latest', 9001, 9001, ['data:/data'],
                    {'MINIO_ROOT_USER': 'admin', 'MINIO_ROOT_PASSWORD': '${ADMIN_PASSWORD}'}, ['ADMIN_PASSWORD'], command='server /data --console-address :9001'),
    'rabbitmq': _entry('RabbitMQ', 'Filas de mensagens com consola de gestão.', 'Aplicações', 'transfer', 'rabbitmq:4-management', 15672, 15672, ['data:/var/lib/rabbitmq'],
                       {'RABBITMQ_DEFAULT_USER': 'admin', 'RABBITMQ_DEFAULT_PASS': '${ADMIN_PASSWORD}'}, ['ADMIN_PASSWORD']),
    'vaultwarden': _entry('Vaultwarden', 'Cofre de palavras-passe compatível com Bitwarden.', 'Aplicações', 'lock', 'vaultwarden/server:latest', 8222, 80, ['data:/data']),
}


def compose_text(key, port, public=False):
    item = CATALOG[key]
    lines = ['services:', f'  {key}:', f"    image: {item['image']}", '    restart: unless-stopped', '    ports:',
             f"      - \"{'0.0.0.0' if public else '127.0.0.1'}:{port}:{item['inside']}\""]
    if item['env']:
        lines.append('    environment:')
        lines += [f'      {k}: "{v}"' for k, v in item['env'].items()]
    if item['command']:
        lines.append(f"    command: {item['command']}")
    if item['volumes']:
        lines.append('    volumes:')
        lines += [f'      - {v}' for v in item['volumes']]
        lines.append('volumes:')
        lines += [f"  {v.split(':')[0]}:" for v in item['volumes']]
    return '\n'.join(lines) + '\n'


def _repository(image):
    return re.sub(r'(:[^/]*)?(@.*)?$', '', image).removeprefix('docker.io/').removeprefix('library/')


def used_ports(apps):
    ports = {p['port'] for a in apps for c in a['containers'] for p in c['published']}
    try:
        import psutil
        ports |= {c.laddr.port for c in psutil.net_connections(kind='inet') if c.status == psutil.CONN_LISTEN and c.laddr}
    except Exception:
        pass
    return ports


def free_port(preferred, taken):
    port = preferred
    while port in taken and port < 65535:
        port += 1
    return port


@router.get('/containers')
def catalog_list():
    installed = bool(system.LINUX and shutil.which('docker'))
    apps = discovery.snapshot()['apps']
    jobs = {r['kind']: r['id'] for r in store.query("SELECT id, kind FROM jobs WHERE status IN ('queued','running') AND kind LIKE 'catalog.%'")}
    taken = used_ports(apps)
    items = []
    for key, item in CATALOG.items():
        running = [{'id': c['id'], 'name': c['name'], 'state': c['state'], 'app': a['id']}
                   for a in apps for c in a['containers'] if _repository(c['image']) == _repository(item['image'])]
        items.append({'id': key, **{k: item[k] for k in ('name', 'description', 'category', 'icon', 'image', 'note')},
                      'port': free_port(item['port'], taken), 'containers': running, 'job_id': jobs.get(f'catalog.{key}'),
                      'stack': (containers.STACKS / key / 'docker-compose.yml').exists() if installed else False})
    return {'docker': installed, 'items': items}


class CatalogInstall(BaseModel):
    name: str = Field(max_length=63)
    port: int = Field(ge=1024, le=65535)
    public: bool = False


@router.post('/containers/{key}')
def catalog_install(key: str, data: CatalogInstall):
    if key not in CATALOG:
        raise HTTPException(404, 'Aplicação fora do catálogo.')
    containers._docker()
    running = containers._core().running_job(f'catalog.{key}')
    if running:
        return {'job_id': running, 'existing': True}
    path = containers.stack_path(data.name)
    if (path / 'docker-compose.yml').exists():
        raise HTTPException(409, 'Já existe uma stack com esse nome. Escolhe outro ou gere a existente em Containers → Stacks.')
    if data.port in used_ports(discovery.snapshot(True)['apps']):
        raise HTTPException(409, f'A porta {data.port} já está ocupada neste servidor.')
    values = {k: secrets.token_urlsafe(18) + 'Aa1' for k in CATALOG[key]['secrets']}
    path.mkdir(parents=True, exist_ok=True)
    (path / 'docker-compose.yml').write_text(compose_text(key, data.port, data.public))
    if values:
        (path / '.env').write_text(''.join(f'{k}={v}\n' for k, v in values.items()))
        (path / '.env').chmod(0o600)
    store.audit('catalog.install', f'{key} → {data.name} · porta {data.port}')

    def perform(log):
        try:
            log(f"A descarregar a imagem {CATALOG[key]['image']}…")
            containers.compose_stream(path, log, 'pull')
            log('A criar e arrancar o container…')
            containers.compose_stream(path, log, 'up', '-d')
        except Exception:
            # primeira instalação falhada: não deixa uma stack meio criada (ainda não há dados do utilizador)
            system.run(['docker', 'compose', '-p', path.name, '-f', str(path / 'docker-compose.yml'), 'down'], check=False, cwd=str(path))
            shutil.rmtree(path, ignore_errors=True)
            raise
        finally:
            discovery.invalidate()
        log(f"Pronto: {CATALOG[key]['name']} em {'0.0.0.0' if data.public else '127.0.0.1'}:{data.port}.")
    return {**containers._core().enqueue(f'catalog.{key}', perform), 'credentials': values, 'env_file': str(path / '.env') if values else None}
