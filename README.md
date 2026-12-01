# XDC Control

**Painel de gestão para servidores Linux, instalado na própria máquina.** Vê o servidor em tempo real, publica sites e aplicações a partir do GitHub, gere domínios e HTTPS, bases de dados, containers e firewall, e até abre um terminal e um navegador de ficheiros no navegador — tudo numa interface leve, em português, que nunca muda nada sem a tua confirmação.

![Visão geral do painel](docs/screenshots/01-visao-geral.jpg)

## Instalar (um comando)

Num servidor Linux com systemd (Debian, Ubuntu, Fedora, RHEL, Rocky, Alma, Arch ou Alpine), como utilizador com `sudo`:

```bash
export XDC_GITHUB_TOKEN=github_pat_COLA_AQUI_O_TEU_TOKEN
curl -fsSL -H "Authorization: token $XDC_GITHUB_TOKEN" https://raw.githubusercontent.com/X-Delta-Core/xdc-dash.server/main/scripts/install.sh | sudo -E bash
```

> O repositório é **privado**, por isso o instalador precisa de um token só de leitura (ver [Criar o token](#criar-o-token-de-leitura)). Se o repositório for público basta: `curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-dash.server/main/scripts/install.sh | sudo bash`

O instalador instala as dependências, cria o ambiente Python, regista o serviço `xdc-panel`, aplica as otimizações seguras do sistema, confirma que o painel responde e **imprime a chave de instalação**.

### Abrir o painel (Port Forwarding)

Por segurança o painel **só abre por túnel SSH**. Sem o túnel aberto não é acessível pela rede.

1. No **teu computador** abre um terminal e corre (deixa-o aberto):

   ```bash
   ssh -L 8095:127.0.0.1:8095 UTILIZADOR@IP-DO-SERVIDOR
   ```

2. Abre **http://127.0.0.1:8095** no navegador.
3. No ecrã **«Vamos preparar o servidor»** cola a chave de instalação e cria o administrador. A chave deixa de existir e esse ecrã não volta a aparecer. Para a ver outra vez antes de criares o administrador: `sudo cat /var/lib/xdc-panel/setup-token`.

![Primeira instalação](docs/screenshots/00-instalacao.jpg)

Preferes abrir o painel diretamente, sem túnel? Em **Definições → Segurança → Acesso ao painel** escolhe *Acesso direto* (pede a tua palavra-passe). O login é sempre pedido, e recomenda-se HTTPS e restringir o teu IP na firewall.

### Criar o token de leitura

1. GitHub → Settings → Developer settings → **Fine-grained tokens** → *Generate new token*.
2. **Resource owner:** a conta ou organização dona do repositório. **Repository access:** *Only select repositories* → `xdc-dash.server`.
3. **Permissions:** `Contents: Read-only`. Validade à tua escolha.

O token é guardado **cifrado** no servidor, só serve para as atualizações do painel e não aparece em lado nenhum da interface. Revoga-o no GitHub se o colares num sítio onde não devias.

| Situação | Como |
|---|---|
| Atualizar | corre o mesmo comando; dados, sites e definições ficam intactos |
| Fixar uma versão | `XDC_COMMIT=<sha>` antes do `bash` |
| Sem otimizações do sistema | `XDC_TUNE=0` |
| Remover (mantém os dados) | `sudo bash /opt/xdc-panel/scripts/install.sh --uninstall` |
| Remover tudo | `… --uninstall --purge` |

## O que faz

| Área | Funcionalidades |
|---|---|
| **Visão geral** | CPU, memória, disco, rede e carga em gráficos suaves e animados, alertas e atividade recente. |
| **Servidor** | Resumo, CPU, memória, armazenamento, rede, processos, temperatura, hardware e **Ajustes** de desempenho. Mais **Manutenção**, **Tarefas agendadas**, **Acessos SSH** e **Disponibilidade**. Reiniciar ou desligar o servidor. |
| **Sites e aplicações** | Estáticos, Node.js, PHP, Python e Docker Compose a partir do GitHub (ou ficheiros enviados). Deteta o tipo, instala sozinho o que falta (Node.js, Nginx, PHP, Docker), releases com rollback, deploy automático, variáveis de ambiente, logs. Acesso por domínio, subdomínio ou IP + porta (pergunta se abre a porta na firewall). |
| **APIs protegidas** | Gateway com chaves, âmbitos, limites e isolamento por utilizador. |
| **Bases de dados** | PostgreSQL e MariaDB: explorador, SQL, backups agendados com retenção e cópia externa, restauro e utilizadores. |
| **Containers e serviços** | Docker, stacks Compose com modelos prontos (PostgreSQL, MariaDB, Redis, Uptime Kuma); serviços systemd, catálogo e atualizações do sistema. |
| **Domínios e SSL** | Domínio principal (Cloudflare ou wildcard), subdomínios num passo, Let's Encrypt e wildcard. |
| **Rede e firewall** | UFW e firewalld, portas expostas, Fail2ban e uma **configuração recomendada** que analisa o servidor. |
| **Consola** | Terminal real e navegador de ficheiros estilo SFTP. |
| **Definições** | Utilizadores e 2FA, alertas por email e Telegram, GitHub, atualizações do painel, auditoria. |

### Gráficos ao vivo

As curvas são suaves, com gradiente, grelha e eixos. Quando chega uma amostra nova a curva **desliza** para a esquerda e a ponta cresce, como num monitor em tempo real, sem recarregar nem piscar.

### Ajustes de desempenho e segurança

Perfis prontos (Equilibrado, Sites e APIs, Bases de dados, Segurança máxima), pesquisa, filtros e **valores editáveis com slider**. Cada ajuste mostra o valor atual e o recomendado, aplica-se sem reiniciar e reverte-se individualmente.

![Ajustes do servidor](docs/screenshots/02-ajustes.jpg)

### Firewall com configuração recomendada

Uma nota de A a D, o estado de cada camada (firewall, política, SSH, painel, Fail2ban, portas e kernel) e recomendações por categoria. O SSH é sempre garantido antes de ativar o bloqueio, e o painel recusa regras que te deixariam sem acesso.

![Configuração recomendada da firewall](docs/screenshots/04-firewall-recomendada.jpg)

### Consola: terminal e SFTP

Um terminal completo no navegador (cores, `vim`, `htop`, histórico), com **copiar e colar pelo botão direito**. Pede a tua palavra-passe, abre como root ou outro utilizador, fica na auditoria e fecha sozinho após 20 minutos sem teclas. O separador **Ficheiros** navega por todas as pastas, cria pastas, envia, descarrega, renomeia e apaga.

![Consola do servidor](docs/screenshots/10-consola.jpg)

![Ficheiros do servidor](docs/screenshots/11-ficheiros.jpg)

### Manutenção, tarefas agendadas, acessos SSH e disponibilidade

| | |
|---|---|
| ![Manutenção](docs/screenshots/05-manutencao.jpg) **Manutenção:** espaço por pasta e limpeza segura de caches, logs e imagens Docker. | ![Tarefas agendadas](docs/screenshots/06-tarefas.jpg) **Tarefas agendadas:** cron com horários em linguagem simples e log de cada execução. |
| ![Acessos SSH](docs/screenshots/07-acessos.jpg) **Acessos SSH:** utilizadores só com chave e desligar a palavra-passe com travões anti-bloqueio. | ![Disponibilidade](docs/screenshots/08-disponibilidade.jpg) **Disponibilidade:** monitor de sites e portas, com aviso por email ou Telegram. |

### Segurança do acesso ao painel

![Acesso ao painel](docs/screenshots/09-acesso-painel.jpg)

### Tour guiado

O botão da bússola no topo abre um **tour completo**: o painel inteiro, cada página e cada janela (assistentes, formulários, firewall, consola, log de operações), com destaque animado e explicação de cada botão, ícone e cor. Dentro de qualquer janela há um botão **?** que explica o que estás a ver.

![Tour guiado](docs/screenshots/12-tour.jpg)

## Atualizações do painel

O painel verifica o repositório a cada poucos minutos. Quando há commits novos aparece **Atualização do painel disponível**. Ao aceitares: descarrega o commit exato, faz uma cópia de segurança, substitui só `server/`, `web/` e `scripts/`, testa, reinicia e, se falhar, repõe a cópia sozinho. **Dados, sites, domínios, bases de dados e definições não são tocados.** Podes exigir commits assinados em Definições → Atualizações.

## Configuração

Ficheiro `/etc/xdc-panel/panel.env` (depois: `sudo systemctl restart xdc-panel`):

| Variável | Predefinição | Descrição |
|---|---|---|
| `XDC_PORT` | `8095` | Porta do painel. |
| `XDC_BIND` | `0.0.0.0` | Endereço de escuta. O acesso real é controlado em Definições → Segurança (por omissão, só túnel SSH). |
| `XDC_ORIGIN` / `XDC_SECURE_COOKIE` | — / `0` | Para publicar atrás de HTTPS (`scripts/nginx-panel.conf.example`). |
| `XDC_DATA` | `/var/lib/xdc-panel` | Dados do painel (0700). |
| `XDC_SITES`, `XDC_APIS`, `XDC_WWW`, `XDC_STACKS` | `/srv/xdc/…` | Pastas geridas. |
| `XDC_PUBLIC_IPS` | detetado | IP público, se estiver atrás de NAT. |

## Segurança

- Por omissão só responde por **túnel SSH**; acesso direto é opcional e exige a palavra-passe.
- Cookie HttpOnly, CSRF, tentativas limitadas, 2FA e funções (admin, operador, só leitura). Consola, ficheiros do servidor e reinício só para administradores.
- Comandos sempre com lista de argumentos (nunca shell) e fila de operações auditada.
- Sites e APIs correm com utilizadores de sistema isolados; builds nunca correm como root.
- Tokens, palavras-passe SMTP e segredos 2FA cifrados em repouso; a chave fica fora da base de dados.
- Erros de operações explicados em português com a causa real e o que fazer.

## Desenvolvimento

```bash
git clone https://github.com/X-Delta-Core/xdc-dash.server.git && cd xdc-dash.server
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn server.app:app --port 8095
python -m unittest discover -s tests
```

No Windows o painel mostra dados reais do computador; as operações de Linux (consola, firewall, cron…) ficam indisponíveis. Estrutura: `server/` (FastAPI), `web/` (HTML, CSS e JS sem build), `scripts/` (instalador, serviço systemd, exemplo Nginx, VM de testes), `tests/`, `docs/` (imagens deste README).

## Licença

Todos os direitos reservados © X-Delta-Core, salvo indicação em contrário.
