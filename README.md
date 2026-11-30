# XDC Control

Painel de gestão para servidores Linux, instalado na própria máquina. Monitoriza o servidor em tempo real, publica sites e aplicações a partir do GitHub, gere domínios e HTTPS, bases de dados, containers, firewall e backups — tudo numa interface leve, em português, que nunca muda nada sem a tua confirmação.

- **Leve por desenho:** um processo Python (cerca de 90 MB de RAM), sem Node, sem base de dados externa, sem build do frontend. O serviço corre com limites (`MemoryMax`, `CPUQuota`) para nunca pesar no servidor.
- **Seguro por omissão:** escuta só em `127.0.0.1`, cookie HttpOnly, CSRF, tentativas limitadas, 2FA, funções (admin, operador, só leitura) e segredos cifrados em repouso.
- **Genérico:** não depende de nenhum domínio, nuvem ou serviço central. Cada servidor tem o seu painel.

## Instalar (Linux)

Requer Linux com systemd e acesso `sudo`. Funciona em Debian, Ubuntu, Fedora, RHEL, Rocky, Alma, Arch e Alpine (com systemd).

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-dash.server/main/scripts/install.sh | sudo bash
```

O instalador instala as dependências, cria o ambiente Python, regista o serviço `xdc-panel`, aplica as otimizações seguras do sistema e confirma que o painel responde. No fim mostra o token da primeira instalação.

Aceder (o painel não fica exposto à Internet):

```bash
ssh -L 8095:127.0.0.1:8095 utilizador@servidor     # depois abre http://127.0.0.1:8095
```

Na primeira página escolhe **Primeira instalação**, cola o token e cria o administrador.

| Situação | Comando |
|---|---|
| Repositório privado | ver «Repositório privado» abaixo (token com `Contents: Read-only`) |
| Fixar uma versão | `sudo XDC_COMMIT=<sha> bash install.sh` |
| Sem otimizações do sistema | `sudo XDC_TUNE=0 bash install.sh` |
| Remover (mantém os dados) | `sudo bash /opt/xdc-panel/scripts/install.sh --uninstall` |
| Remover tudo | `sudo bash /opt/xdc-panel/scripts/install.sh --uninstall --purge` |

### Repositório privado

O instalador e as atualizações funcionam com repositórios privados. Cria **um token só de leitura** no GitHub:

1. GitHub → Settings → Developer settings → **Fine-grained tokens** → *Generate new token*.
2. **Resource owner:** a conta ou organização dona do repositório. **Repository access:** *Only select repositories* → este repositório.
3. **Permissions:** `Contents: Read-only` (o `Metadata: Read-only` é automático). Validade à tua escolha (ex.: 1 ano).
4. Instala com o token (o `curl` também precisa dele num repositório privado):

   ```bash
   export XDC_GITHUB_TOKEN=github_pat_…
   curl -fsSL -H "Authorization: token $XDC_GITHUB_TOKEN" https://raw.githubusercontent.com/X-Delta-Core/xdc-dash.server/main/scripts/install.sh | sudo -E bash
   ```

O instalador guarda o token **cifrado** no servidor e liga-o às atualizações do painel; não é escrito em nenhum ficheiro de configuração. Se o repositório passar a público, deixa de ser necessário.

Para publicar alterações (quem desenvolve) precisa de um token com `Contents: Read and write`, ou de iniciar sessão com o Git Credential Manager (`git push` abre o navegador uma vez).
Para expor com HTTPS usa `scripts/nginx-panel.conf.example` e define `XDC_ORIGIN=https://painel.exemplo.pt` e `XDC_SECURE_COOKIE=1` em `/etc/xdc-panel/panel.env`.

## O que faz

| Área | Funcionalidades |
|---|---|
| **Visão geral** | CPU, memória, disco, rede e carga em gráficos em direto; alertas; atividade recente. |
| **Servidor** | Resumo, CPU, memória, armazenamento, rede, **temperatura** (sensores, GPU, ventoinhas), **hardware** (lido com `lscpu`, `lsblk`, `dmidecode`, `lspci`), processos e **ajustes** (sysctl, swap, NTP, journald, TRIM) com valor atual vs. recomendado e reversão. |
| **Sites e aplicações** | Estáticos, Node.js, PHP, Python e Docker Compose a partir do GitHub (ou ficheiros enviados à mão). Deteta o tipo de projeto, releases com rollback, deploy automático e webhook, variáveis de ambiente, logs e analytics. Acesso por domínio, subdomínio ou **IP + porta**. |
| **APIs protegidas** | Gateway com chaves, âmbitos, limites e isolamento por utilizador de sistema. |
| **Bases de dados** | PostgreSQL e MariaDB: explorador, SQL, backups agendados com retenção e cópia externa (SFTP/rclone), restauro, utilizadores e permissões. |
| **Containers** | Docker: criar, parar, logs, stacks Compose validadas. |
| **Rede e firewall** | UFW e firewalld, portas expostas, Fail2ban, ligações ativas e recomendações automáticas. |
| **Domínios e SSL** | Domínio principal (Cloudflare ou wildcard), subdomínios num passo, Let's Encrypt e certificado wildcard por DNS-01. |
| **Definições** | Utilizadores e 2FA, alertas (email e Telegram), GitHub, atualizações do painel, auditoria. |

## GitHub

Em **Definições → GitHub** liga a tua conta com «Entrar com o GitHub». O painel passa a listar todos os teus repositórios (públicos, privados e de organizações) ao criar projetos. O token fica cifrado no servidor e nunca volta ao navegador. Também podes usar um token pessoal (fine-grained, `Contents: Read-only`).

## Atualizações do painel

O painel verifica o repositório a cada poucos minutos. Quando alguém faz commit, aparece **Atualização do painel disponível** (aviso no topo, sino e Definições), com a lista de commits. Ao aceitares:

1. descarrega o tarball do commit exato (nunca a branch móvel);
2. faz uma cópia de segurança do código atual;
3. substitui só `server/`, `web/` e `scripts/`;
4. reinstala dependências se `requirements.txt` mudou e testa a importação;
5. reinicia o serviço; se a verificação falhar, repõe a cópia anterior sozinho.

**Dados, sites, domínios, bases de dados, certificados e definições não são tocados**: vivem em `/var/lib/xdc-panel` e `/srv/xdc`. Em Definições → Atualizações podes exigir **commits assinados** (verificados pelo GitHub) e escolher o repositório e a branch. As 5 cópias mais recentes ficam disponíveis para repor.

## Configuração

Ficheiro `/etc/xdc-panel/panel.env` (reinicia com `sudo systemctl restart xdc-panel`):

| Variável | Predefinição | Descrição |
|---|---|---|
| `XDC_BIND` / `XDC_PORT` | `127.0.0.1` / `8095` | Endereço e porta do painel. |
| `XDC_ORIGIN` | — | Origem pública quando está atrás de HTTPS. |
| `XDC_SECURE_COOKIE` | `0` | `1` atrás de HTTPS. |
| `XDC_DATA` | `/var/lib/xdc-panel` | Dados do painel (0700). |
| `XDC_SITES`, `XDC_APIS`, `XDC_WWW`, `XDC_STACKS` | `/srv/xdc/…` | Pastas geridas. |
| `XDC_PUBLIC_IPS` | detetado | IP público, se estiver atrás de NAT. |
| `XDC_BROWSE_ROOTS` | `/srv:/var/www:/opt` | Pastas visíveis no explorador. |
| `XDC_SECRET_KEY` | ficheiro `secret.key` | Chave de cifra dos segredos (opcional). |

## Segurança

- Escuta em loopback; o acesso remoto é por túnel SSH ou Nginx com HTTPS.
- Comandos sempre com lista de argumentos (nunca shell), validação de entradas, fila de operações auditada.
- Sites e APIs correm com utilizadores de sistema isolados; builds nunca correm como root.
- Tokens GitHub e Cloudflare, palavras-passe SMTP e segredos 2FA cifrados em repouso (Fernet); a chave fica fora da base de dados.
- Funções: **admin** (tudo), **operador** (operações do dia a dia), **só leitura**.

## Desenvolvimento

```bash
git clone https://github.com/X-Delta-Core/xdc-dash.server.git && cd xdc-dash.server
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn server.app:app --port 8095         # Windows: scripts\dev.ps1
python -m unittest discover -s tests
```

No Windows o painel mostra dados reais do computador; operações específicas de Linux são recusadas. Estrutura: `server/` (FastAPI), `web/` (HTML, CSS e JS sem build), `scripts/` (instalador, serviço systemd, exemplo Nginx), `tests/`.

## Licença

Todos os direitos reservados © X-Delta-Core, salvo indicação em contrário.
