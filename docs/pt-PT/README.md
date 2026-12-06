<p align="right"><a href="../../README.md">🇬🇧 English</a> · <b>🇵🇹 Português</b> · <a href="../pt-BR/README.md">🇧🇷 Português (BR)</a> · <a href="../es/README.md">🇪🇸 Español</a> · <a href="../fr/README.md">🇫🇷 Français</a> · <a href="../de/README.md">🇩🇪 Deutsch</a></p>

# XDC Control

**Painel de gestão para servidores Linux, instalado na própria máquina.** Vê o servidor em tempo real, publica sites e aplicações a partir do GitHub, gere domínios e HTTPS, bases de dados, containers e firewall, e até abre um terminal e um navegador de ficheiros no navegador — tudo numa interface leve, em português, que nunca muda nada sem a tua confirmação.

![Visão geral do painel](../screenshots/01-overview.jpg)

> **Estado: versão 0.8.17 (fase 0.x).** Já funciona e é usado, mas ainda evolui depressa e pode mudar entre versões. A 1.0 chega quando o instalador e as atualizações estiverem validados em várias distribuições. O que mudou em cada versão está no [CHANGELOG](CHANGELOG.md).

## Instalar (um comando)

**Requisitos:** um servidor Linux com **systemd**, **Python 3.11 ou superior** e um utilizador com `sudo`. Testado em **Ubuntu Server 24.04** (numa VM e nos testes automáticos do GitHub). O instalador também prepara Debian, Fedora/RHEL/Rocky/Alma, Arch e Alpine, mas essas ainda não foram validadas: se tentares, diz-nos como correu.

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-dash.server/main/scripts/install.sh | sudo bash
```

> Sem tokens nem contas: o repositório é público. (Só num espelho ou fork privado é preciso um token de leitura: ver [Criar o token](#criar-o-token-de-leitura-só-para-repositórios-privados).)

O instalador instala as dependências, cria o ambiente Python, regista o serviço `xdc-panel`, cria a **conta Linux da consola** (`xdcadmin`, com sudo, sem palavra-passe e sem login por SSH), aplica as otimizações seguras do sistema e confirma que o painel responde. Se algo falhar numa atualização, **repõe sozinho a versão anterior**. No fim aparece **«TUDO PRONTO — DASHBOARD ATIVO»** com a versão instalada, o comando de Port Forwarding já preenchido (utilizador e IP do servidor), o endereço a abrir e a **chave de instalação**.

### Abrir o painel (Port Forwarding)

Por segurança o painel **só abre por túnel SSH**. Sem o túnel aberto não é acessível pela rede.

1. No **teu computador** abre um terminal e corre (deixa-o aberto):

   ```bash
   ssh -L 8095:127.0.0.1:8095 UTILIZADOR@IP-DO-SERVIDOR
   ```

2. Abre **http://127.0.0.1:8095** no navegador.
3. No ecrã **«Vamos preparar o servidor»** cola a chave de instalação e cria o administrador. A chave deixa de existir e esse ecrã não volta a aparecer. Para a ver outra vez antes de criares o administrador: `sudo cat /var/lib/xdc-panel/setup-token`.

![Primeira instalação](../screenshots/00-instalacao.jpg)

Preferes abrir o painel diretamente, sem túnel? Em **Definições → Segurança → Acesso ao painel** escolhe *Acesso direto* (pede a tua palavra-passe). O login é sempre pedido, e recomenda-se HTTPS e restringir o teu IP na firewall.

### Criar o token de leitura (só para repositórios privados)

Se usas um espelho ou fork privado:

1. GitHub → Settings → Developer settings → **Fine-grained tokens** → *Generate new token*.
2. **Resource owner:** a conta ou organização dona do repositório. **Repository access:** *Only select repositories* → o teu repositório.
3. **Permissions:** `Contents: Read-only`. Validade à tua escolha.

O token é guardado **cifrado** no servidor, só serve para as atualizações do painel e não aparece em lado nenhum da interface. Revoga-o no GitHub se o colares num sítio onde não devias.

### Comandos úteis

| Situação | Comando |
|---|---|
| **Instalar ou atualizar** (dados, sites e definições ficam intactos) | `curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-dash.server/main/scripts/install.sh \| sudo bash` |
| Fixar um commit | `curl -fsSL …/install.sh \| sudo env XDC_COMMIT=<sha> bash` |
| Sem otimizações do sistema | `curl -fsSL …/install.sh \| sudo env XDC_TUNE=0 bash` |
| Outra porta | `curl -fsSL …/install.sh \| sudo env XDC_PORT=9000 bash` (só na primeira instalação; depois edita `/etc/xdc-panel/panel.env`) |
| Ver a chave de instalação (antes de criares o administrador) | `sudo cat /var/lib/xdc-panel/setup-token` |
| Ver o estado do painel | `systemctl status xdc-panel` · logs: `journalctl -u xdc-panel -n 100` |
| Remover o painel (mantém dados e sites) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall` |
| **Remover tudo** (o servidor volta ao estado anterior, sem painel) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall --purge` |

`…/install.sh` é o endereço completo do primeiro comando. Com o painel já instalado também podes usar o ficheiro local: `sudo bash /opt/xdc-panel/scripts/install.sh --uninstall --purge`.

O `--purge` apaga o painel, os dados, os sites e APIs que ele publicou (serviços, vhosts do Nginx, containers `xdc-*`), as contas `xdc-*` e `xdcadmin`, as regras de cron, sudo, SSH, Fail2ban e os ajustes de kernel que escreveu. Ficam os pacotes (Nginx, Docker, PHP, Node…) e a firewall; para repor a firewall: `sudo ufw reset`.

## Aceder ao servidor de qualquer lugar

Um servidor em casa ou no escritório normalmente **não tem IP público** (está atrás de um router ou de CGNAT), ou só lhe chegas por Tailscale. Um endereço como `http://192.168.1.20:8100` só funciona nessa rede. O XDC Control mostra todos os endereços de cada projeto e quem os consegue abrir, e dá-te três saídas:

| Forma | O que precisas | Endereço | Para quê |
|---|---|---|---|
| **Tailscale** | Tailscale no servidor e no teu aparelho | `http://100.x.y.z:8100` | Acesso privado, teu e da tua equipa |
| **Link público temporário** | Nada: sem conta, domínio nem portas abertas | `https://palavras-ao-acaso.trycloudflare.com` | Mostrar um projeto já; o endereço muda depois de reiniciar |
| **Cloudflare Tunnel** | Um domínio na Cloudflare | `https://loja.oteudominio.pt` | Produção: endereços fixos, HTTPS, subdomínios novos online na hora |

![Como aceder a um projeto](../screenshots/13-how-to-access.jpg)

### Cloudflare Tunnel em quatro passos

1. Na Cloudflare cria um API Token para a zona com **Zona · DNS · Editar**, **Zona · Zona · Ler** e **Conta · Cloudflare Tunnel · Editar**.
2. No painel: **Domínios e SSL → Ligar domínio principal → Cloudflare** e cola o token (fica cifrado no servidor). Já estava ligado? Usa **Atualizar token**.
3. No cartão do domínio carrega em **Ativar túnel**. O painel instala o `cloudflared`, cria o túnel, acrescenta o CNAME `*.oteudominio.pt` com proxy e reescreve os virtual hosts. Os subdomínios que já existiam passam a funcionar.
4. Para servir também o **domínio principal e o `www`**, publica primeiro esse site aqui e depois usa **Incluir domínio principal**. O painel mostra os registos que vai substituir antes de mexer.

Os registos de email (MX, SPF) nunca são alterados. Desativar o túnel repõe os registos substituídos. O HTTPS é feito pela Cloudflare, por isso não é emitido certificado no servidor. Preferes criar o túnel no Zero Trust? Usa **Colar token de túnel** e aponta `*.oteudominio.pt` para `http://localhost:80`.

> Um endereço privado (`192.168.x.x`, `10.x.x.x` ou o `100.64.0.0/10` do Tailscale) nunca serve em DNS público: com proxy a Cloudflare recusa-o, sem proxy ninguém fora da tua rede o abre.

![Domínios e Cloudflare Tunnel](../screenshots/14-domains-tunnel.jpg)

### Gerir a Cloudflare pelo painel

No cartão do domínio, **Gerir na Cloudflare** abre:

| Separador | O que fazes lá |
|---|---|
| **Resumo** | Pontuação da proteção, cada ponto fraco com um botão **Corrigir**, e perfis de um clique (recomendado, dia a dia, sob ataque, a programar) |
| **Segurança** | Definições de HTTPS, TLS e desempenho, explicadas e assinaladas quando fogem do recomendado |
| **Proteção** | Regras de firewall (bloquear sondagens, proteger uma área, só alguns países), limite de pedidos, bloqueios de IP e país, e os últimos eventos de segurança com botão **Bloquear** |
| **Cache** | Limpar, limpeza automática depois de publicar e regras de cache |
| **DNS** | Criar, editar e apagar registos |
| **Certificados** | Certificados na Cloudflare, DNSSEC e HSTS |
| **Estatísticas** | 24 horas, 7 ou 30 dias: pedidos, visitantes, tráfego, ameaças, países e códigos de resposta |
| **Domínio** | Estado da zona, nameservers, saúde do túnel, validade do registo e análise de conteúdo malicioso |
| **Login por email** | Cloudflare Access em endereços privados |
| **Token** | O que o token guardado consegue fazer e o que falta |

**Domínios e SSL → Criar token** abre a Cloudflare com o nome e a maior parte das permissões já marcadas e lista o que juntar à mão. As permissões de conta ficam numa política à parte (**Adicionar nova política → Conta**).

| Âmbito | Permissão | Para quê | Necessária |
|---|---|---|---|
| Zona | Zona · Ler | Encontrar o domínio | Sim |
| Zona | DNS · Editar | Subdomínios, registos, DNSSEC | Sim |
| Conta | Cloudflare Tunnel · Editar | Ficar online sem IP público | Sim |
| Zona | Configurações da zona · Editar | HTTPS, TLS, desempenho, HSTS | Opcional |
| Zona | Limpeza do cache · Limpar | Limpar o cache depois de publicar | Opcional |
| Zona | Cache Rules · Editar | Regras de cache | Opcional |
| Zona | Serviços de firewall · Editar | Bloquear IPs e países | Opcional |
| Zona | WAF da zona · Editar | Regras de firewall e limite de pedidos | Opcional |
| Zona | Análise · Ler | Estatísticas e eventos de segurança | Opcional |
| Zona | SSL e certificados · Editar | Certificados | Opcional |
| Conta | Access: Apps and Policies · Editar | Login por email em áreas privadas | Opcional |
| Conta | Registrar: Domains · Ler | Validade do domínio | Opcional |
| Conta | URL Scanner · Editar | Analisar um endereço | Opcional |

Não dês mais nada ao token: evita Registrar **Administrador** e Zona **Editar**, que permitem transferir ou apagar o domínio. Limita-o à tua conta e ao domínio, dá-lhe data de fim (o painel avisa 15 dias antes) e cola-o apenas no painel. Aplicam-se os limites do plano gratuito da Cloudflare (por exemplo 5 regras de firewall e 1 limite de pedidos).

## O que faz

| Área | Funcionalidades |
|---|---|
| **Visão geral** | CPU, memória, disco, rede e carga em gráficos suaves e animados, alertas e atividade recente. |
| **Servidor** | Resumo, CPU, memória, armazenamento, rede, processos, temperatura, hardware e **Ajustes** de desempenho. Mais **Manutenção**, **Tarefas agendadas**, **Acessos SSH** e **Disponibilidade**. Reiniciar ou desligar o servidor. |
| **Sites e aplicações** | Estáticos, Node.js, PHP, Python, Docker Compose e **aplicações completas** (frontend + ASP.NET, Node ou Python) a partir do GitHub (ou ficheiros enviados). Mostra o que já corre no servidor e permite ligar uma aplicação Docker Compose existente ao Git. Deteta o tipo, instala sozinho o que falta (Node.js, Nginx, PHP, Docker), releases com rollback, deploy automático, variáveis de ambiente, logs. Acesso por domínio, subdomínio ou IP + porta (pergunta se abre a porta na firewall). |
| **APIs protegidas** | Gateway com chaves, âmbitos, limites e isolamento por utilizador. |
| **Bases de dados** | PostgreSQL e MariaDB (no sistema ou no Docker): uma página por base com tabelas, dados editáveis, estrutura, desenho de tabelas, consola SQL, utilizadores, e backups agendados com retenção, cópia externa e restauro. |
| **Containers e serviços** | Docker, stacks Compose, **catálogo de 16 containers** prontos a instalar, eliminação e limpeza; serviços systemd, catálogo e atualizações do sistema. |
| **Domínios e SSL** | Domínio principal (Cloudflare ou wildcard), subdomínios num passo, Let's Encrypt e wildcard. Mostra e encaminha os domínios dos proxies já instalados (Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy, Cloudflare Tunnel). |
| **Rede e firewall** | UFW e firewalld, portas expostas, Fail2ban e uma **configuração recomendada** que analisa o servidor. |
| **Consola** | Terminal real e navegador de ficheiros estilo SFTP. |
| **Definições** | Utilizadores e 2FA, alertas por email e Telegram, GitHub, atualizações do painel, auditoria e **idioma da interface** (Português de Portugal e do Brasil, English, Español, Français, Deutsch). |

### Interface

Desenho inspirado nas orientações da Apple (vidro líquido na navegação, conteúdo claro de ler). A barra lateral recolhe-se aos ícones, abre ao passar o rato ou com o teclado e pode ficar fixa.

### Idiomas

A interface existe em **inglês (por omissão), português (Portugal e Brasil), espanhol, francês e alemão**. O instalador pergunta o idioma e cada pessoa pode mudar no ecrã de entrada ou em **Definições → Geral**; a escolha fica guardada no navegador. A tradução é feita no navegador. Inglês e português cobrem o painel todo; nos outros idiomas, o que ainda faltar aparece em inglês.

### Gráficos ao vivo

As curvas são suaves, com gradiente, grelha e eixos. Quando chega uma amostra nova a curva **desliza** para a esquerda e a ponta cresce, como num monitor em tempo real, sem recarregar nem piscar.

### Ajustes de desempenho e segurança

Perfis prontos (Equilibrado, Sites e APIs, Bases de dados, Segurança máxima), pesquisa, filtros e **valores editáveis com slider**. Cada ajuste mostra o valor atual e o recomendado, aplica-se sem reiniciar e reverte-se individualmente.

![Ajustes do servidor](../screenshots/02-ajustes.jpg)

### Firewall com configuração recomendada

Uma nota de A a D, o estado de cada camada (firewall, política, SSH, painel, Fail2ban, portas e kernel) e recomendações por categoria. O SSH é sempre garantido antes de ativar o bloqueio, e o painel recusa regras que te deixariam sem acesso.

![Configuração recomendada da firewall](../screenshots/04-firewall-recomendada.jpg)

### Consola: terminal e SFTP

Um terminal completo no navegador (cores, `vim`, `htop`, histórico), com **copiar e colar pelo botão direito**. Pede a tua palavra-passe, abre como root ou outro utilizador, fica na auditoria e fecha sozinho após 20 minutos sem teclas. O separador **Ficheiros** navega por todas as pastas, cria pastas, envia, descarrega, renomeia e apaga.

![Consola do servidor](../screenshots/10-consola.jpg)

![Ficheiros do servidor](../screenshots/11-ficheiros.jpg)

### Manutenção, tarefas agendadas, acessos SSH e disponibilidade

| | |
|---|---|
| ![Manutenção](../screenshots/05-manutencao.jpg) **Manutenção:** espaço por pasta e limpeza segura de caches, logs e imagens Docker. | ![Tarefas agendadas](../screenshots/06-tarefas.jpg) **Tarefas agendadas:** cron com horários em linguagem simples e log de cada execução. |
| ![Acessos SSH](../screenshots/07-acessos.jpg) **Acessos SSH:** utilizadores só com chave e desligar a palavra-passe com travões anti-bloqueio. | ![Disponibilidade](../screenshots/08-disponibilidade.jpg) **Disponibilidade:** monitor de sites e portas, com aviso por email ou Telegram. |

### Segurança do acesso ao painel

![Acesso ao painel](../screenshots/09-acesso-painel.jpg)

### Tour guiado

O botão da bússola no topo abre um **tour completo**: o painel inteiro, cada página e subpágina e cada janela (assistentes, formulários, firewall, consola, log de operações), com destaque animado e explicação de cada botão, ícone e cor. Dentro de qualquer janela há um botão **?** que explica o que estás a ver.

![Tour guiado](../screenshots/12-tour.jpg)

## Configuração do projeto, bases de dados e ASP.NET

**Variáveis (.env).** Cada projeto tem o separador **Ambiente**: adicionar uma variável, colar ou carregar um `.env`, gerar um segredo no servidor, apagar ou substituir. Também podes preenchê-lo no assistente de criação, antes da primeira publicação. O ficheiro fica no servidor (`shared/.env`, permissões 600, do utilizador isolado do projeto) e os valores nunca voltam ao navegador. Os builds só recebem os prefixos públicos de frontend (`VITE_`, `REACT_APP_`, `NEXT_PUBLIC_`, `NUXT_PUBLIC_`, `PUBLIC_`); tudo o que tenha esses prefixos é visível aos visitantes. `PORT`, `HOST`, `NODE_ENV` e `ASPNETCORE_URLS` são definidas pelo painel.

**Base de dados.** No mesmo separador, **Criar base de dados** prepara MariaDB ou PostgreSQL com uma conta própria e escreve `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DATABASE_URL` e `ConnectionStrings__Default`. Usa um prefixo (`TIM_`) para uma segunda base. **Importar .sql** aceita uma exportação `.sql` ou `.sql.gz`, ou um ficheiro SQL do repositório.

**ASP.NET.** Um repositório com um `.csproj` é publicado com `dotnet publish` e corre como serviço atrás do Nginx, sozinho ou ao lado de um frontend (`frontend/` + `backend/`). A aplicação escuta em `ASPNETCORE_URLS`, lê os segredos do ambiente (`ConnectionStrings__Default`) e a versão do SDK que o projeto pede é instalada se faltar.

**Passar um domínio que já está online para aqui.** 1. Cria o projeto e preenche o `.env`. 2. Cria a base de dados e importa os dados. 3. Publica e confirma. 4. Ativa o Cloudflare Tunnel e depois **Domínios e SSL → Registos fora do túnel → Passar para este servidor** nesse nome (**Incluir domínio principal** para o site principal). O registo anterior fica guardado e pode ser reposto. Não é preciso IP público nem portas abertas: os visitantes só chegam ao servidor através da Cloudflare.

**Projetos no mesmo servidor.** **Ligar a outro projeto** escreve no `.env` o endereço de outro projeto: usa o público para tudo o que corre no navegador e o interno `http://127.0.0.1:porta` só para pedidos feitos no servidor. **Testar ligações** verifica cada endereço e base a partir do servidor. **Servidor → Manutenção → Verificar ASP.NET** compila e arranca uma aplicação de ensaio para provar que o servidor está pronto.

## Cópias de segurança

Em **Definições → Backups** ligas um ou vários destinos, tudo a partir do painel:

- **Nuvem:** em **Google Drive, Dropbox, OneDrive e Box** entras na página oficial do fornecedor e escolhes a pasta. Também há **MEGA, Amazon S3 e compatíveis, Backblaze B2, Nextcloud/WebDAV** e qualquer serviço do rclone.
- **Outro disco:** o painel mostra os discos do servidor, monta o que escolheres (volta a montar em cada arranque) e deixa escolher a pasta. Nunca formata discos.
- **Outro servidor:** por **SFTP**.

Escolhes o que entra (bases de dados, volumes, sites, dados do painel e pastas), o horário e a retenção, ou fazes uma cópia na hora. Só vai o que mudou, comprimido e cifrado (restic). **Exporta a chave das cópias e guarda-a fora do servidor:** sem ela não há reposição. O painel não tem acesso a `/home` nem a `/root`.

## Domínios, proxies e firewall

Em **Domínios e SSL → Neste servidor** aparecem os domínios que o servidor já serve através de Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy ou túnel Cloudflare, com o destino, a pasta no servidor, o certificado e o estado do DNS. **Encaminhar domínio** liga um domínio a um container, a uma porta, a uma pasta ou a outro endereço, pelo Nginx do sistema ou pelo Nginx Proxy Manager (com a conta dele ligada; a palavra-passe fica cifrada). Apache, Caddy e Cloudflare Tunnel são só lidos.

Em **Rede e firewall → Firewall**, «Quem pode aceder a cada serviço» mostra cada porta em uso e deixa abri-la a todos, só à rede local, só ao teu endereço ou fechá-la. O SSH e o teu acesso ao painel nunca são cortados. Portas publicadas pelo Docker passam por cima da firewall e são assinaladas.

## Adaptação ao servidor

Em **Servidor → Hardware** o painel mostra o que reconheceu (distribuição, máquina virtual ou física, Docker, proxy, firewall, sensores, monitor) e o que falta. Em Mac Intel com chip T2 (por exemplo o Mac mini 2018) é preciso, no macOS Recuperação, permitir o arranque externo e reduzir o Arranque seguro; o Wi-Fi, o Bluetooth, o som e as ventoinhas podem precisar do projeto [t2linux](https://t2linux.org). O instalador bloqueia a suspensão em computadores sem bateria.

Se o servidor não tiver o IP público numa placa de rede (atrás de um router), o painel descobre-o com um pedido a `https://1.1.1.1/cdn-cgi/trace` para verificar o DNS. Define `XDC_NO_PUBLIC_LOOKUP=1` ou `XDC_PUBLIC_IPS` para o evitar.

## Ecrã de estado no monitor do servidor

Com um monitor ligado diretamente ao servidor aparece, em cada arranque e sem iniciar sessão, uma página gráfica em ecrã inteiro com o mesmo visual do painel: **o logótipo e o nome que definiste no painel**, relógio, CPU, memória, disco e rede com gráficos, saúde do sistema, discos, processos, sites e monitores, serviços, avisos, cópias e como aceder ao painel. É uma página estática, só de leitura, que se atualiza de 2 em 2 segundos e se ajusta a qualquer resolução (de 1366×768 a 4K). Corre num Chromium em modo quiosque (compositor `cage`), instalados pelo instalador; se não houver Chromium para a distribuição, usa a consola de texto. A página é servida só em `127.0.0.1:8096`, nunca na rede. Sem ambiente gráfico ocupa o tty1 (`Alt+F2` abre o início de sessão); com ambiente gráfico usa o tty11 (`Ctrl+Alt+F1` ou `F2` volta ao ambiente gráfico). `sudo xdc-screen enable [auto|browser|text|window]`, `disable` ou `status`; `enable window` abre antes uma janela depois de iniciar sessão; `enable text` força a consola de texto; para instalar sem ele, `XDC_SCREEN=0`. `sudo xdc-screen fit` enquadra o monitor ligado (corre sozinho quando ligas ou trocas um monitor). Opções em `/etc/xdc-panel/panel.env`: `XDC_SCREEN_THEME` (azul, indigo, esmeralda, ambar, rubi, claro), `XDC_KIOSK_SCALE` e `XDC_KIOSK_FLAGS`.

## Cópias do painel

Em **Definições → Cópias do painel** crias, descarregas e restauras cópias da base de dados do painel (contas, definições, projetos, domínios), da chave de cifra e, se quiseres, dos ficheiros partilhados dos sites. Podes protegê-las com palavra-passe (cifradas). É criada uma cópia automática antes de cada atualização do painel e ficam as 8 mais recentes.

## Atualizações do painel

O painel verifica o repositório público a cada poucos minutos, sem token nem conta (usa ETag para poupar o limite do GitHub). Quando há commits novos aparece **Atualização do painel disponível**, com a lista do que mudou. Ao aceitares:

1. descarrega o commit exato e **recusa-o se faltarem as assinaturas do autor**, sem tocar em nada do que está a correr;
2. copia os dados do painel e faz uma cópia de segurança do código;
3. substitui só `server/`, `web/`, `scripts/` e os ficheiros de licença e documentação;
4. instala dependências novas, testa o arranque, reinicia, e **se algo falhar repõe a cópia sozinho**.

**Dados, sites, domínios, bases de dados e definições não são tocados.** Em *Definições → Atualizações do painel* podes escolher o canal (ramo), exigir commits com assinatura verificada pelo GitHub, repor uma versão anterior com um clique ou, no servidor, correr outra vez o comando de instalação, que faz o mesmo.

Durante a fase 0.x o painel acompanha o ramo `main`: cada commit aceite é uma versão nova (o número aparece no rodapé e em *Definições → Atualizações do painel*). A atualização pelo painel não altera o serviço systemd nem o `panel.env`; se uma versão mudar isso, o [CHANGELOG](CHANGELOG.md) avisa e basta correr o comando de instalação outra vez.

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
| `XDC_TRUSTED_PROXY` | — | `cloudflare` quando o painel está atrás de um Cloudflare Tunnel nesta máquina: usa o `CF-Connecting-IP` como endereço do visitante (só nos pedidos que vêm desta máquina). |
| `XDC_CF_ACCESS_TEAM` / `XDC_CF_ACCESS_AUD` / `XDC_CF_ACCESS_USERS` | — | Entrar pelo **Cloudflare Access**: o painel verifica o token assinado pela Cloudflare (assinatura, emissor, aplicação e validade) e abre a sessão do utilizador do painel associado ao email (`email=utilizador,*=utilizador`). Desligado se faltar alguma das três. |
| `XDC_ORIGIN` | — | Pode ter várias origens separadas por vírgula (por exemplo o endereço público e `http://127.0.0.1:8095`). |
| `XDC_SCREEN_SERVICES` | lista por omissão | Serviços do ecrã do monitor, agrupados: `E-mail=postfix+dovecot,Túnel=cloudflared`. As unidades com falha aparecem sempre. |
| `XDC_SCREEN_DISK_LABELS` / `XDC_SCREEN_MAX_SITES` | — / 30 | Nomes dos pontos de montagem (`/srv/nas=NAS`) e quantos domínios o ecrã verifica. |
| `XDC_SCREEN_BACKUPS` / `XDC_SCREEN_TRAFFIC` | — | Ficheiros JSON escritos pelos teus scripts: cópias feitas fora do painel, e visitas, eventos de segurança, fila de e-mail e saúde dos discos. Com `XDC_SCREEN_TRAFFIC` o monitor ganha uma terceira página (visitas, sensores, armazenamento). |

## Segurança

- Por omissão só responde por **túnel SSH**; acesso direto é opcional e exige a palavra-passe.
- Cookie HttpOnly, CSRF, tentativas limitadas, 2FA e funções (admin, operador, só leitura). Consola, ficheiros do servidor e reinício só para administradores.
- Comandos sempre com lista de argumentos (nunca shell) e fila de operações auditada. Em *Definições → Auditoria* exportas o registo completo (CSV) para guardar fora do servidor.
- Lista de alterações por versão em [CHANGELOG.md](CHANGELOG.md).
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

Se acrescentares ficheiros de código numa contribuição, corre `python scripts/sign.py` para lhes dar a assinatura (`--check` só verifica). No Windows o painel mostra dados reais do computador; as operações de Linux (consola, firewall, cron…) ficam indisponíveis. Estrutura: `server/` (FastAPI), `web/` (HTML, CSS e JS sem build; `xdc.css` + `glass.css` são o design), `scripts/` (instalador, serviço systemd, exemplo Nginx, VM de testes, `sign.py`), `tests/`, `docs/` (imagens deste README), `.github/` (CODEOWNERS e testes/CLA automáticos).

## Licença e autoria

O código é **público para qualquer pessoa o ler e usar de graça**, incluindo dentro de uma empresa, sob a [XDC Source-Available License 1.0](../../LICENSE). Não é open source: **não se pode modificar, revender, redistribuir nem oferecer como serviço**, e as assinaturas do autor não podem ser removidas.

- Cada ficheiro de código leva uma assinatura `XDC-SIG` e o painel confere-as ao arrancar; sem elas **não arranca**.
- Quem quiser propor melhorias abre um *pull request*: assina o [CLA](CLA.md) uma só vez (um bot pede-o no próprio PR), os testes correm sozinhos e o PR fica pendente até o autor o rever e aceitar (ver [CONTRIBUTING.md](CONTRIBUTING.md)).
- «X Delta Core», «XDC» e «XDC Control» e o logótipo identificam este produto e não podem ser usados noutro.

© 2026 X Delta Core · autor: [@Leonwardo](https://github.com/Leonwardo).
