# XDC Server Control

Painel de administração de um servidor Linux, instalado na própria máquina. Interface em português, API FastAPI, métricas psutil e SQLite. Sem cloud de controlo, sem framework de frontend e sem build: é leve por desenho (um processo Uvicorn, recolha de métricas a cada 5 s, processos a cada 15 s, verificação Git a cada minuto em segundo plano).

## Instalar num Linux

Requer Python 3.11+, systemd e sudo. Adaptadores para Debian/Ubuntu, Fedora/RHEL e Arch (validar na distribuição concreta antes de uso operacional).

```bash
# Instalação direta a partir do GitHub
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-dash.server/main/scripts/install.sh | sudo bash
# Repositório privado: passar um token só de leitura
curl -fsSL … | sudo XDC_GITHUB_TOKEN=github_pat_… bash
# ou a partir de um clone
sudo bash scripts/install.sh

ssh -L 8095:127.0.0.1:8095 utilizador@servidor
sudo cat /var/lib/xdc-panel/setup-token
```

O instalador cria `/opt/xdc-panel` (fontes + `.xdc-commit` com o commit instalado), `/var/lib/xdc-panel` (dados, 0700), `/etc/xdc-panel/panel.env`, `/srv/xdc/{sites,apis,www}` e `/var/www/xdc-acme` (desafios Let’s Encrypt). Antes de substituir uma versão guarda uma cópia em `panel-backups`. Não instala Nginx nem ocupa 80/443. O serviço escuta só em loopback; para expor, usa `scripts/nginx-panel.conf.example` com HTTPS e define `XDC_ORIGIN` e `XDC_SECURE_COOKIE=1`.

### Desenvolvimento no Windows

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1
```

Abre http://127.0.0.1:8095 e usa `data/setup-token`. A monitorização mostra dados reais do Windows; operações Linux são recusadas. O explorador de pastas usa uma pasta `sandbox` dentro dos dados.

## Atualizações do painel (Git)

Em **Definições → Atualizações do painel** configuras o repositório (por omissão `https://github.com/X-Delta-Core/xdc-dash.server.git`), a branch, a conta GitHub (para repositórios privados) e o intervalo de verificação.

1. O painel consulta o GitHub em segundo plano e compara o último commit da branch com o commit instalado.
2. Havendo commits novos, aparece um **banner**, uma notificação no sino e um indicador em Definições, com a lista de commits.
3. **Atualizar** (precisa da tua confirmação): descarrega o tarball desse commit exato, verifica a estrutura, faz cópia de segurança, substitui `server/ web/ scripts/ docs/`, reinstala dependências se `requirements.txt` mudou, testa a importação e reinicia o serviço. Se a verificação falhar, a cópia anterior é reposta automaticamente. A página volta a ligar sozinha.
4. **Agora não** recusa essa versão; o aviso volta só quando houver um commit mais recente.
5. As 5 cópias mais recentes ficam disponíveis para **Repor**.

## GitHub, sites e aplicações

- **Contas GitHub** (Definições → GitHub): fine-grained token com `Contents: Read-only` e `Metadata: Read-only`. É validado no GitHub, guardado só no servidor e nunca devolvido ao navegador. O git recebe-o por `GIT_CONFIG_*` (nunca em argv, remotes ou logs).
- **Novo projeto** é um assistente em modal: tipo → código (verifica a ligação ao GitHub, lista branches, mostra o último commit, deteta Next.js/Vite/Laravel/…) → nome e domínio (subdomínio de um domínio principal ou domínio próprio) → execução → revisão. Pode publicar logo a seguir.
- Cada projeto tem o separador **Git e deploys**: commit publicado vs. último commit da branch, lista de commits por publicar, “Publicar última versão”, rollback, webhook e **deploy automático** (verificação a cada 10 min).
- Releases em `/srv/xdc/sites/<id>/releases`, link `current`, `shared/.env`, utilizador Linux por site, health check em Node e limpeza automática (mantém 5 releases).

## APIs protegidas e isoladas

Cada API tem utilizador de sistema, pasta (`/srv/xdc/apis/<id>`, 0750 root:utilizador) e processo próprios — unidade systemd com `ProtectSystem=strict`, `PrivateTmp`, `NoNewPrivileges`, `MemoryMax` — ou uma **pool PHP-FPM própria** com `open_basedir`. O processo escuta só em `127.0.0.1`.

- Origem: **GitHub** (releases + rollback + deploy automático), **pasta do servidor** escolhida no explorador (com deteção do runtime) ou **serviço existente** numa porta local.
- Exposição: um ficheiro Nginx por domínio de APIs; tudo fora dos prefixos responde 404. Opcionalmente um **caminho oculto** aleatório (rotativo).
- Cada pedido passa por `auth_request` → `/api/gateway/auth` (só loopback): chave (hash SHA-256), âmbitos por método, IPs por chave e por API, origem CORS, limite por minuto, quota e validade. O Nginx limita também por IP antes do gateway. A chave é removida antes de chegar à aplicação, que recebe `X-XDC-Client`.
- Contadores de uso agregados em memória e gravados a cada 5 s (o gateway não escreve na base de dados por pedido).

## Domínios, subdomínios e SSL

Modelo de alojamento gerido: ligas o **domínio principal** uma vez e crias subdomínios num passo.

- **Cloudflare (recomendado):** API Token limitado à zona (`Zone:DNS:Edit`). O painel cria e remove os registos; opcionalmente um wildcard.
- **Outro fornecedor:** crias uma única vez `*.dominio A <IP do servidor>`; o painel verifica com resolvers públicos e não precisa de acesso ao DNS.
- **Criar subdomínio:** nome → destino (pasta nova ou existente, projeto, aplicação local ou redirecionamento) → HTTPS. Uma tarefa trata DNS, pasta com página inicial, vhost Nginx validado, espera de propagação e certificado Let’s Encrypt (webroot), terminando com redirecionamento HTTPS.
- Domínios externos continuam a poder ser ligados a um projeto, com guia do fornecedor e verificação de propagação.

## Firewall

Gestão completa do UFW: ativar/desativar, política padrão, regras (permitir, limitar, negar, rejeitar) com atalhos, remoção e bloqueio direto a partir da lista de portas. O separador **Recomendado** analisa o servidor (porta SSH real, portas públicas, serviços de dados expostos, painel exposto, portas do Docker, fail2ban, política e estado) e propõe regras com pontuação de proteção; aplica-as numa ordem segura (SSH garantido antes de qualquer bloqueio). Regras que cortem o SSH são recusadas.

## Interface

- Gráficos SVG com entrada animada, **atualização ao vivo suave** (o DOM é “morphado”: os elementos mantêm-se e linhas, barras, anéis e números interpolam) e tooltip ao passar o rato.
- Página Servidor: resumo, CPU (por núcleo, distribuição, temperaturas), memória, armazenamento (I/O por dispositivo, inodes), rede, processos e sistema (virtualização, NTP, DNS, reinício pendente, hardware).
- Temas Azul, Índigo, Esmeralda, Âmbar, Rubi e Claro, mais cor personalizada (paleta do protótipo, espectro e recentes).
- **Marca:** nome, subtítulo e logótipo (PNG/SVG/WebP/JPEG até 256 KB; SVG com scripts ou referências externas é recusado) em Definições → Aparência.
- Centro de notificações (alertas, atualizações do painel e dos projetos, falhas) e atividade.

## Dados e segurança

Estado em `/var/lib/xdc-panel` (SQLite, tokens de integrações, sessões, métricas, tarefas, cópias). Incluir numa política de backups cifrados fora da VM. Administrador único com scrypt, sessão configurável (8 h por omissão) com cookie HttpOnly, CSRF, validação de origem, limite de tentativas, alteração de palavra-passe (termina as outras sessões) e CSP restritiva. Operações privilegiadas passam por uma fila única, auditada. Usar **um único worker** Uvicorn.

## Verificação

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_panel
foreach ($f in 'core','pages','pages-apps','pages-data','pages-system','app') { node --check web/$f.js }
```

Os testes usam um diretório temporário, comandos Linux simulados e GitHub simulado. Operações reais (Nginx, systemd, certbot, UFW, PHP-FPM, Cloudflare) exigem uma VM de teste.

### Estrutura

Backend: `app.py` (auth, métricas, sites, SSE), `features.py` (serviços, firewall e recomendações, bases de dados, analytics, domínios externos, notificações), `apis.py` (APIs isoladas, gateway, explorador de pastas), `zones.py` (domínios principais e subdomínios), `gitops.py` (GitHub, estado dos projetos, atualização do painel), `nginx.py` (vhosts próprios com TLS), `panel.py` (definições, marca, palavra-passe, contas GitHub), `deploy.py` (releases), `system.py` (host), `store.py` (SQLite).

Frontend: `core.js` (UI kit, gráficos animados, morph do DOM, assistente em modal, explorador, verificação GitHub) → `pages.js` (visão geral, servidor, rede e firewall) → `pages-apps.js` (sites e APIs) → `pages-data.js` (bases de dados, containers, serviços, domínios) → `pages-system.js` (temas, marca, definições, proposta de atualização) → `app.js` (router, SSE, notificações, paleta de comandos). Nenhum estilo inline (CSP `style-src 'self'`).

## Reiniciar a primeira instalação

```bash
sudo XDC_DATA=/var/lib/xdc-panel /opt/xdc-panel/.venv/bin/python -m server.reset --yes
```

Mantém sites, APIs, domínios e definições; remove administradores e sessões e gera um token novo. Windows: `$env:XDC_DATA='caminho\dos\dados'; .venv\Scripts\python.exe -m server.reset --yes`.
