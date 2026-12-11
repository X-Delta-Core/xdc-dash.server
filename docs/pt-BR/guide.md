<p align="center"><a href="../guide.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/GUIA.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<img src="../assets/v1/lang-br-on.svg" height="34" alt="Português (Brasil) (current)"/>&nbsp;<a href="../es/guide.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/guide.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/guide.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-guide-br.svg" width="100%" alt="XDC Keel · Guia — o guia completo: cada área do painel, sua configuração e seus comandos."/>

O [README](README.md) é a introdução curta: o que é o XDC Keel, as gravações, os requisitos, a instalação, os primeiros passos e o modelo de segurança. Este guia é a referência de cada área do painel. Os comandos, o serviço e as pastas mantêm os nomes atuais (`xdc-panel`, `/opt/xdc-panel`, `/etc/xdc-panel`).

## Token de leitura (só para repositórios privados)

Se você usa um espelho ou fork privado, crie um token somente leitura:

1. GitHub → Settings → Developer settings → **Fine-grained tokens** → *Generate new token*.
2. **Resource owner:** a conta ou organização dona do repositório. **Repository access:** *Only select repositories* → o seu repositório.
3. **Permissions:** `Contents: Read-only`. Escolha a validade que quiser.

Entregue-o ao instalador com `XDC_GITHUB_TOKEN=github_pat_…` (veja [Comandos úteis](#comandos-úteis)) ou conecte-o depois em **Configurações → GitHub**. O token é guardado **criptografado** no servidor, é usado para repositórios privados e para as atualizações do painel e nunca aparece na interface. Revogue-o no GitHub se algum dia você colá-lo em um lugar onde não devia.

## Comandos úteis

| Situação | Comando |
|---|---|
| **Instalar ou atualizar** (dados, sites e configurações ficam intactos) | `curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh \| sudo bash` |
| Fixar um commit | `curl -fsSL …/install.sh \| sudo env XDC_COMMIT=<sha> bash` |
| Repositório privado (espelho ou fork) | `curl -fsSL …/install.sh \| sudo env XDC_GITHUB_TOKEN=github_pat_… bash` (o token fica guardado criptografado para as próximas atualizações; veja [Token de leitura](#token-de-leitura-só-para-repositórios-privados)) |
| Escolher o idioma | `curl -fsSL …/install.sh \| sudo env XDC_LANG=pt-br bash` (`en`, `pt`, `pt-br`, `es`, `fr` ou `de`; numa primeira instalação sem isso o instalador pergunta no terminal, com inglês como padrão) |
| Pular as otimizações do sistema | `curl -fsSL …/install.sh \| sudo env XDC_TUNE=0 bash` |
| Outra porta | `curl -fsSL …/install.sh \| sudo env XDC_PORT=9000 bash` (só na primeira instalação; depois, edite `/etc/xdc-panel/panel.env`) |
| Conectar o servidor ao Tailscale durante a instalação | `curl -fsSL …/install.sh \| sudo env XDC_TAILSCALE_AUTHKEY=tskey-auth-… bash` |
| Instalar sem o Tailscale | `curl -fsSL …/install.sh \| sudo env XDC_TAILSCALE=0 bash` |
| Ver a chave de instalação (antes de criar o administrador) | `sudo cat /var/lib/xdc-panel/setup-token` |
| Status do painel | `systemctl status xdc-panel` · logs: `journalctl -u xdc-panel -n 100` |
| Remover o painel (mantém dados e sites) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall` |
| **Remover tudo** (o servidor volta ao estado anterior, sem o painel) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall --purge` |

`…/install.sh` é o endereço completo do primeiro comando. Com o painel já instalado, você também pode usar o arquivo local: `sudo bash /opt/xdc-panel/scripts/install.sh --uninstall --purge`.

O `--purge` apaga o painel, seus dados, os sites e APIs que ele publicou (serviços, vhosts do Nginx, containers `xdc-*`), as contas `xdc-*` e `xdcadmin`, e as configurações de cron, sudo, SSH, Fail2ban e kernel que ele escreveu. Os pacotes (Nginx, Docker, PHP, Node…) e o firewall permanecem; para redefinir o firewall: `sudo ufw reset`.

## Acessar o servidor de qualquer lugar

Um servidor em casa ou no escritório normalmente **não tem IP público** (fica atrás de um roteador ou de CGNAT), ou você só chega a ele pelo Tailscale. Um link como `http://192.168.1.20:8100` então só funciona nessa rede. O XDC Keel mostra todos os endereços de cada projeto e quem consegue abri-los, e oferece três saídas:

| Forma | Do que você precisa | Endereço | Bom para |
|---|---|---|---|
| **Tailscale** | Tailscale no servidor e no seu dispositivo | `http://100.x.y.z:8100` | Acesso privado para você e a sua equipe |
| **Link público temporário** | Nada: sem conta, sem domínio, sem portas abertas | `https://palavras-aleatorias.trycloudflare.com` | Mostrar um projeto agora mesmo; o endereço muda depois de reiniciar |
| **Cloudflare Tunnel** | Um domínio na Cloudflare | `https://loja.seudominio.com` | Produção: endereços fixos, HTTPS, qualquer subdomínio novo online na hora |

![Como acessar um projeto](../screenshots/13-how-to-access.jpg)

### Cloudflare Tunnel em quatro passos

1. Na Cloudflare, crie um token de API para a sua zona com **Zona · DNS · Editar**, **Zona · Zona · Ler** e **Conta · Cloudflare Tunnel · Editar**.
2. No painel: **Domínios e SSL → Conectar domínio principal → Cloudflare** e cole o token (guardado criptografado no servidor). Já está conectado? Use **Atualizar token**.
3. No cartão do domínio, clique em **Ativar túnel**. O painel instala o `cloudflared`, cria o túnel, adiciona um CNAME `*.seudominio.com` com proxy e reescreve os hosts do Nginx. Os subdomínios existentes passam a funcionar.
4. Para servir também o **domínio principal e o `www`**, publique primeiro esse site aqui e depois clique em **Incluir domínio principal**. O painel lista os registros que vai substituir antes de fazer qualquer coisa.

Os registros de e-mail (MX, SPF) nunca são alterados. Desativar o túnel coloca de volta os registros substituídos. O HTTPS fica a cargo da Cloudflare, por isso nenhum certificado é emitido no servidor. Prefere criar o túnel você mesmo no Cloudflare Zero Trust? Use **Colar token do túnel** e aponte `*.seudominio.com` para `http://localhost:80`.

> Um endereço privado (`192.168.x.x`, `10.x.x.x` ou um endereço `100.64.0.0/10` do Tailscale) nunca pode ser usado em DNS público: a Cloudflare o recusa atrás do proxy, e sem o proxy ninguém fora da sua rede consegue abri-lo.

![Domínios e Cloudflare Tunnel](../screenshots/14-domains-tunnel.jpg)

### Gerenciar a Cloudflare pelo painel

No cartão do domínio, **Gerenciar na Cloudflare** abre:

| Aba | O que você faz lá |
|---|---|
| **Visão geral** | Uma nota de proteção, cada ponto fraco com um botão **Corrigir**, e perfis de um clique (recomendado, dia a dia, sob ataque, em desenvolvimento) |
| **Segurança** | Configurações de HTTPS, TLS e desempenho, cada uma explicada e marcada quando difere do valor recomendado |
| **Proteção** | Regras de firewall (bloquear sondagens, proteger uma área, permitir só alguns países), um limite de requisições, bloqueios de IP e de país, e os últimos eventos de segurança com um botão **Bloquear** |
| **Cache** | Limpar, limpeza automática depois de cada deploy, e regras de cache |
| **DNS** | Criar, editar e apagar registros |
| **Certificados** | Certificados de borda, DNSSEC e HSTS |
| **Estatísticas** | 24 horas, 7 ou 30 dias: requisições, visitantes, tráfego, ameaças, países e códigos de resposta |
| **Domínio** | Status da zona, servidores de nomes, saúde do túnel, vencimento do registro e uma análise de conteúdo malicioso |
| **Login por e-mail** | Cloudflare Access em endereços privados |
| **Token** | O que o token guardado consegue fazer e o que falta |

**Domínios e SSL → Criar token** abre a Cloudflare com o nome e a maioria das permissões já selecionados, e lista o que adicionar à mão. As permissões de conta ficam em uma política separada (**Adicionar nova política → Conta**).

| Escopo | Permissão | Usada para | Necessária |
|---|---|---|---|
| Zona | Zona · Ler | Encontrar o domínio | Sim |
| Zona | DNS · Editar | Subdomínios, registros, DNSSEC | Sim |
| Conta | Cloudflare Tunnel · Editar | Ficar online sem IP público | Sim |
| Zona | Configurações da zona · Editar | HTTPS, TLS, desempenho, HSTS | Opcional |
| Zona | Limpeza do cache · Limpar | Limpar o cache depois de um deploy | Opcional |
| Zona | Cache Rules · Editar | Regras de cache | Opcional |
| Zona | Serviços de firewall · Editar | Bloquear IPs e países | Opcional |
| Zona | WAF da zona · Editar | Regras de firewall e limite de requisições | Opcional |
| Zona | Análise · Ler | Estatísticas e eventos de segurança | Opcional |
| Zona | SSL e certificados · Editar | Certificados | Opcional |
| Conta | Access: Apps and Policies · Editar | Login por e-mail em áreas privadas | Opcional |
| Conta | Registrar: Domains · Ler | Vencimento do domínio | Opcional |
| Conta | URL Scanner · Editar | Analisar um endereço | Opcional |

Não dê mais nada ao token: evite Registrar **Administrador** e Zona **Editar**, que podem transferir ou apagar o seu domínio. Limite-o à sua conta e à sua zona, dê a ele uma data de vencimento (o painel avisa 15 dias antes) e cole-o só no painel. Valem os limites do plano gratuito da Cloudflare (por exemplo, 5 regras de firewall e 1 limite de requisições).

## O que faz

| Área | Recursos |
|---|---|
| **Visão geral** | CPU, memória, disco, rede e carga em gráficos suaves e animados, alertas e atividade recente. |
| **Monitoramento** | **Visitas** a todos os sites (a partir dos logs do Nginx, sem scripts nos sites), monitores de **Disponibilidade**, **Alertas e canais** (e-mail e Telegram, janela de manutenção), **Logs do sistema** e **Operações e tarefas** (o que o painel fez). |
| **Servidor pronto** | Um assistente passo a passo, que pode ser retomado, e verifica o que ainda falta para o servidor ficar pronto. |
| **Servidor** | Resumo, CPU, memória, armazenamento, rede, temperatura, hardware, processos, sistema e **Ajustes** de desempenho. Além de **Manutenção** (incluindo reiniciar ou desligar o servidor), **Tarefas agendadas** e **Acesso SSH**. |
| **Sites e aplicações** | Estáticos, Node.js, PHP, Python, ASP.NET, Docker Compose e **aplicações completas** (frontend + ASP.NET, Node ou Python) a partir do GitHub (ou de arquivos enviados). Mostra o que já roda no servidor e pode conectar uma aplicação Docker Compose existente ao Git. Detecta a stack (incluindo repositórios só com Dockerfile, subpastas de monorepo, roteamento de SPA e a versão do Node que o projeto pede), abre a porta no firewall quando você pede, instala o que estiver faltando (Node.js, Nginx, PHP, Docker), releases com rollback, deploys automáticos, variáveis de ambiente, logs. Acesse por domínio, subdomínio ou IP + porta. |
| **APIs protegidas** | Gateway com chaves, escopos, limites de requisições e isolamento por usuário. |
| **Bancos de dados** | PostgreSQL e MariaDB (no host ou no Docker): uma página por banco com tabelas, dados editáveis, estrutura, editor de tabelas, console SQL e usuários, mais dumps manuais (as cópias automáticas ficam em **Backups**). |
| **Containers e serviços** | Docker, stacks Compose, um **catálogo de 16 containers prontos para instalar**, exclusão e limpeza; serviços systemd, catálogo e atualizações do sistema. |
| **Domínios e SSL** | Domínio principal (Cloudflare ou wildcard), **Cloudflare Tunnel** para servidores sem IP público, links públicos temporários, subdomínios em um passo, Let's Encrypt e wildcard. Mostra e encaminha os domínios dos proxies já instalados (Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy, Cloudflare Tunnel). |
| **Rede e firewall** | UFW e firewalld, portas expostas, Fail2ban e uma **configuração recomendada** que analisa o servidor. |
| **Terminal** | Um terminal real e um navegador de arquivos no estilo SFTP. |
| **Backups** | Cópias criptografadas e incrementais para a nuvem, outro disco ou outro servidor, com chave de recuperação, restauração e teste de restauração (veja [Backups](#backups)). |
| **Configurações** | Geral (incluindo o **idioma da interface**: Português de Portugal e do Brasil, English, Español, Français, Deutsch), aparência e marca, tela do servidor, **Atualizações do painel**, **Backups do painel**, **Rede privada**, **App Vigil** (instalação e pareamento), Usuários e 2FA, Segurança e sessões, GitHub, log de auditoria e instalação. |

### Interface

Design inspirado nas diretrizes da Apple (vidro líquido na navegação, conteúdo fácil de ler). A barra lateral se recolhe aos ícones, se expande ao passar o mouse ou com o foco do teclado e pode ficar fixa.

### Idiomas

A interface está disponível em **inglês (padrão), português (Portugal e Brasil), espanhol, francês e alemão**. O instalador pergunta o idioma e cada pessoa pode trocá-lo na tela de login ou em **Configurações → Geral**; a escolha fica no navegador, onde a tradução acontece. Inglês e português cobrem o painel inteiro; nos outros idiomas, o que estiver faltando aparece em inglês.

### Gráficos ao vivo

As curvas são suaves, com gradiente, grade e eixos. Quando chega uma nova amostra, a curva **desliza** para a esquerda e a ponta cresce, como um monitor em tempo real, sem recarregar nem piscar.

### Ajustes de desempenho e segurança

Perfis prontos (Equilibrado, Sites e APIs, Bancos de dados, Segurança máxima), busca, filtros e **valores editáveis com um controle deslizante**. Cada ajuste mostra o valor atual e o recomendado, é aplicado sem reiniciar e pode ser revertido individualmente.

![Versão anterior: a aba Ajustes do servidor com a pontuação de otimização, os quatro perfis e os ajustes com controles deslizantes](../screenshots/02-ajustes.jpg)

### Firewall com configuração recomendada

Uma nota de A a D, o estado de cada camada (firewall, política, SSH, painel, Fail2ban, portas e kernel) e recomendações por categoria. O SSH é sempre garantido antes de o bloqueio ser ativado, e o painel recusa regras que deixariam você sem acesso.

![Versão anterior: a janela da configuração recomendada do firewall com a nota, o estado de cada camada e as regras recomendadas](../screenshots/04-firewall-recomendada.jpg)

### Terminal e SFTP

Um terminal completo no navegador (cores, `vim`, `htop`, histórico) com **copiar e colar pelo botão direito**. Ele pede a sua senha, abre como root ou como outro usuário, é auditado e fecha sozinho após 20 minutos sem digitação. A aba **Arquivos** navega por todas as pastas, cria pastas, envia, baixa, renomeia e apaga.

![Versão anterior: o terminal do servidor aberto em uma máquina virtual de teste](../screenshots/10-consola.jpg)

![Versão anterior: o navegador de arquivos do servidor listando as pastas da raiz](../screenshots/11-ficheiros.jpg)

### Manutenção, tarefas agendadas, acesso SSH e disponibilidade

| | |
|---|---|
| ![Versão anterior: a aba Manutenção](../screenshots/05-manutencao.jpg) **Manutenção:** espaço por pasta e limpeza segura de caches, logs e imagens Docker. | ![Versão anterior: a aba Tarefas agendadas](../screenshots/06-tarefas.jpg) **Tarefas agendadas:** cron com horários em linguagem simples e um log de cada execução. |
| ![Versão anterior: a aba Acesso SSH](../screenshots/07-acessos.jpg) **Acesso SSH:** usuários só com chave e desativação do login por senha com proteções contra ficar trancado do lado de fora. | ![Versão anterior: a aba Disponibilidade](../screenshots/08-disponibilidade.jpg) **Disponibilidade:** monitor de sites e portas com alertas por e-mail ou Telegram (agora fica em **Monitoramento → Disponibilidade**; os outros três são abas do **Servidor**). |

### Segurança do acesso ao painel

Em **Configurações → Segurança e sessões** (cartão *Acesso ao painel*) você escolhe como o painel é acessado: **Só túnel SSH** (segurança máxima, a porta do painel, 8095 por padrão, não responde na rede) ou **Acesso direto permitido**. Uma rede privada configurada em **Configurações → Rede privada** também abre o painel por essa rede, a menos que você desative isso lá. O login é sempre exigido, as sessões aparecem em uma lista e podem ser encerradas, e a verificação em duas etapas está disponível para todos os usuários.

![Versão anterior: Configurações, Segurança e sessões, com as opções só túnel SSH e acesso direto](../screenshots/09-acesso-painel.jpg)

### Tour guiado

O botão da bússola no topo abre um **tour completo**: o painel inteiro, cada página e subpágina, e cada janela (assistentes, formulários, firewall, terminal, log de operações), com um destaque animado e a explicação de cada botão, ícone e cor. Dentro de qualquer janela, um botão **?** explica o que você está vendo.

![Versão anterior: uma etapa do tour guiado destacando o indicador de CPU ao vivo na visão geral](../screenshots/12-tour.jpg)

## Configuração dos projetos, bancos de dados e ASP.NET

**Visão geral do projeto.** A aba *Resumo* de um projeto começa com um cartão *Operação do projeto*: o último deploy, o resultado do certificado na última auditoria da aba *Segurança* do projeto (sem fazer uma verificação nova) e há quanto tempo terminou o último backup geral que inclui sites (com link para **Backups**).

**Variáveis (.env).** Todo projeto tem uma aba **Ambiente**: adicione uma variável, cole ou envie um `.env`, gere um segredo no servidor, apague ou substitua. Você também pode preenchê-la no assistente de criação, antes do primeiro deploy. O arquivo fica no servidor (`shared/.env`, modo 600, do usuário isolado do projeto) e os valores nunca são enviados de volta ao navegador. Os builds só recebem os prefixos públicos de frontend (`VITE_`, `REACT_APP_`, `NEXT_PUBLIC_`, `NUXT_PUBLIC_`, `PUBLIC_`); tudo o que tiver esses prefixos fica visível para os visitantes. `PORT`, `HOST`, `NODE_ENV`, `ASPNETCORE_URLS`, `PATH`, `HOME`, `LD_PRELOAD` e `LD_LIBRARY_PATH` são gerenciadas pelo painel.

**Banco de dados.** Na mesma aba, **Criar banco de dados** configura MariaDB ou PostgreSQL com uma conta dedicada e escreve `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DATABASE_URL` e `ConnectionStrings__Default`. Use um prefixo (`TIM_`) para um segundo banco: as variáveis levam o prefixo (`TIM_DB_HOST`, …), a connection string passa a ser `ConnectionStrings__Tim` e o `DATABASE_URL` só é escrito para o banco sem prefixo. **Importar .sql** aceita uma exportação `.sql` ou `.sql.gz`, ou um arquivo SQL do repositório.

**ASP.NET.** Um repositório com um `.csproj` é publicado com `dotnet publish` e roda como serviço atrás do Nginx, sozinho ou ao lado de um frontend (`frontend/` + `backend/`). A aplicação escuta em `ASPNETCORE_URLS`, lê os segredos do ambiente (`ConnectionStrings__Default`) e a versão do SDK que o projeto pede é instalada se estiver faltando.

**Projetos no mesmo servidor.** **Conectar a outro projeto** escreve no `.env` o endereço de outro projeto: use o endereço público para tudo o que o navegador executa, e o interno `http://127.0.0.1:porta` só para requisições feitas pelo servidor. **Testar conexões** verifica cada endereço e banco de dados a partir do servidor. **Servidor → Manutenção → Verificar ASP.NET** compila e executa uma aplicação de teste para provar que o servidor está pronto.

**Trazer para cá um domínio que já está no ar.** 1. Crie o projeto e preencha o `.env`. 2. Crie o banco de dados e importe os dados. 3. Faça o deploy e confira. 4. Ative o Cloudflare Tunnel e depois **Domínios e SSL → Registros fora do túnel → Mover para este servidor** para esse nome (**Incluir domínio principal** para o site principal). O registro anterior fica guardado e pode ser restaurado. Não é preciso IP público nem portas abertas: os visitantes só chegam ao servidor pela Cloudflare.

## Backups

Na página **Backups** (menu principal, em *Sistema*) você conecta um ou mais destinos, tudo pelo painel:

- **Nuvem:** no **Google Drive, Dropbox, OneDrive e Box** você faz login na página oficial do provedor e escolhe a pasta. **MEGA, Amazon S3 e compatíveis, Backblaze B2, Nextcloud/WebDAV** e qualquer serviço do rclone também estão disponíveis.
- **Outro disco:** o painel lista os discos do servidor, monta o que você escolher (de novo a cada inicialização) e deixa você escolher a pasta. Ele nunca formata discos.
- **Outro servidor:** por **SFTP**.

Escolha o que entra (bancos de dados, volumes, sites, configuração do Nginx, dados do painel e pastas), o horário e a retenção, ou faça um backup na hora. Só as mudanças são enviadas, compactadas e criptografadas (restic). **Exporte a chave dos backups e guarde-a fora do servidor:** sem ela, nada pode ser restaurado. O painel não tem acesso a `/home` nem a `/root`.

Cada cartão de destino mostra o seu espaço: o tamanho das cópias deste servidor, quanto da conta está usado no total e quanto está livre. Ele é lido com `rclone about` e `rclone size`, guardado por uma hora e medido de novo depois de cada cópia bem-sucedida, e o cartão avisa quando a conta passa de 90% de uso. Uma nuvem lenta não faz uma cópia falhar: a primeira verificação do destino tenta de novo, e o restic espera até 5 minutos pelo rclone (o Google Drive pode levar esse tempo para listar uma pasta grande).

## Rede privada

Em **Configurações → Rede privada** (grupo *Acesso e segurança*) você conecta o servidor a uma rede privada entre os seus dispositivos: Tailscale (recomendado), NetBird, ZeroTier, a rede local ou outra VPN (WireGuard, Headscale e assim por diante) com as faixas de endereços dela. Nada é aberto para a internet.

**Tailscale em quatro passos.**

1. Se quiser, digite um nome para este servidor na tailnet e depois clique em **Entrar no Tailscale**. Isso faz o que `tailscale up` faz em um terminal: o painel instala o Tailscale com o script oficial, se estiver faltando, e mostra o link de login `login.tailscale.com/a/…` com um QR code.
2. Abra o link em qualquer dispositivo e entre com a sua conta do Tailscale (Google, Microsoft, GitHub ou e-mail). A página se atualiza sozinha assim que o servidor estiver na tailnet.
3. Para o HTTPS, ative **MagicDNS** e **HTTPS Certificates** na página **DNS** do console de administração do Tailscale e depois ative **HTTPS na tailnet** (Tailscale Serve). **Abrir o painel** passa então a mostrar `https://<host>.<tailnet>.ts.net`, acessível apenas dentro da tailnet.
4. Instale o Tailscale no celular e no computador e entre na mesma tailnet.

Sem navegador, use uma auth key: crie-a em `login.tailscale.com` → **Settings → Keys** e cole-a em *Usar uma chave de autenticação*; a chave passa por um arquivo que só o painel consegue ler, nunca pela linha de comando. O instalador oferece o mesmo (`XDC_TAILSCALE_AUTHKEY`; `XDC_TAILSCALE=0` pula esse passo), e um servidor instalado sem isso pode entrar depois por esta página.

**O que passa pela rede privada.** O painel: depois de configurada uma rede, ele abre por ela, com login e verificação em duas etapas; desative isso para manter só o túnel SSH. O app Vigil: ele só funciona por esta rede (veja [App Vigil](#app-vigil)).

## App Vigil

Em **Configurações → App Vigil** você pareia este servidor com o [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server), o app companheiro para o desktop e o celular (um protótipo, em desenvolvimento). Só administradores podem parear dispositivos, e só com a verificação em duas etapas ativada na própria conta.

1. **Instale o app.** O pareamento começa perguntando se o celular já tem o Vigil. Se não tiver, a janela de instalação mostra um QR code que baixa o APK de Android direto da versão mais recente do Vigil no GitHub (o arquivo nunca passa pelo painel), e botões de download para Windows (`Vigil-Setup-x64.exe`) e macOS (`Vigil-macOS.dmg`). São protótipos sem assinatura: no Windows, escolha *Mais informações → Executar assim mesmo*; no macOS, arraste o Vigil para Aplicativos e abra-o na primeira vez com o botão direito → *Abrir*. O iPhone vem em uma fase posterior. Se ainda não houver nenhuma versão publicada, o painel avisa em vez de mostrar links quebrados.
2. **Pareie um celular.** Digite a sua senha e o código de 6 dígitos da verificação em duas etapas, escolha o acesso do dispositivo (operador, ou administrador, que também pode abrir túneis temporários e autorizar computadores) e depois leia o QR code com o Vigil. Você não digita nenhum endereço: o código leva o endereço deste servidor na rede privada (veja abaixo). O código é de uso único e vale por 120 segundos. As duas telas mostram então o mesmo código de 6 dígitos, e você o aprova no painel. Só o administrador que gerou o código pode aprová-lo, e uma sessão aberta a partir do Vigil não pode parear mais dispositivos.
3. **Pareie um computador sem celular.** Escolha a opção de computador: depois das mesmas verificações, o painel mostra o código de pareamento como texto para copiar e colar no app Vigil para desktop, válido por 5 minutos, seguido da mesma aprovação de 6 dígitos.

**Rede privada.** O Vigil só chega a este painel pela [rede privada](#rede-privada) do servidor, e o celular e o computador também precisam estar nela. O endereço no código é o endereço deste servidor nessa rede (com o Tailscale, `https://<host>.<tailnet>.ts.net` quando o HTTPS está ativado, senão `http://<100.x>:8095`), e o pareamento é recusado até a rede estar pronta. Requisições do Vigil vindas de qualquer outro lugar, incluindo a internet pública, são recusadas mesmo quando assinadas. A página do app Vigil mostra o estado da rede e tem um link para a aba *Rede privada*.

Os dispositivos pareados aparecem na mesma página e podem ser revogados na hora; revogar um celular também revoga os computadores que ele autorizou. **Tipo de máquina** define a imagem que o Vigil mostra para este servidor (Mac mini, iMac, notebook, mini PC, Raspberry Pi, NAS, VPS, nuvem e outros): o painel o detecta a partir do que o sistema já expõe, nada sai da máquina, e você pode corrigi-lo. Toda ação do Vigil fica no log de auditoria. O protocolo completo está em [vigil-pairing.md](../vigil-pairing.md) (em inglês).

**Diagnóstico de acesso.** O cartão *Diagnóstico de acesso* mostra o endereço privado deste servidor, o domínio publicado, se o conector da Cloudflare está rodando, se a janela de acesso está aberta, o último contato autenticado e o último acesso recusado. *Endereço do túnel Vigil* define o domínio Cloudflare e o endereço (por padrão `vigil.<seu domínio>`) do túnel temporário que um dispositivo de administrador pode abrir pelo app (de 5 a 120 minutos; **Fechar agora** o fecha antes), e se o app pede um código de 4 ou 6 dígitos ou o deixa opcional. O resumo que o app mostra inclui, por projeto, o último deploy e o status do último reinício, e a aba *Resumo* de cada projeto tem um atalho *Diagnóstico Vigil* para esta página.

## Domínios, proxies e firewall

**Domínios e SSL → Neste servidor** lista os domínios que o servidor já serve pelo Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy ou um túnel da Cloudflare, com o destino, a pasta no servidor, o certificado e o estado do DNS. **Encaminhar um domínio** conecta um domínio a um container, uma porta, uma pasta ou outro endereço, pelo Nginx do sistema ou pelo Nginx Proxy Manager (com a conta dele conectada; a senha é guardada criptografada). Apache, Caddy e túneis criados fora do painel são somente leitura.

Em **Rede e firewall → Firewall**, «Quem pode acessar cada serviço» mostra cada porta em uso e permite abri-la para todos, para a rede local, só para o seu endereço, ou fechá-la. O SSH e o seu próprio acesso ao painel nunca são cortados. As portas publicadas pelo Docker passam por cima do firewall e são sinalizadas.

## Adaptação ao seu servidor

**Servidor → Hardware** mostra o que o painel reconheceu (distribuição, máquina virtual ou física, Docker, proxy, firewall, sensores, monitor) e o que está faltando. Em Macs Intel com o chip T2 (como o Mac mini de 2018), você precisa permitir a inicialização externa e reduzir o Secure Boot pela Recuperação do macOS; Wi-Fi, Bluetooth, som e ventoinhas podem precisar do projeto [t2linux](https://t2linux.org). O instalador bloqueia a suspensão em computadores sem bateria.

Se o servidor não tiver um IPv4 público em uma placa de rede (atrás de um roteador), o painel pergunta a `https://1.1.1.1/cdn-cgi/trace` qual é o seu endereço público. Defina `XDC_NO_PUBLIC_LOOKUP=1` ou `XDC_PUBLIC_IPS` para evitar isso.

## Tela de status no monitor do servidor

Com um monitor ligado direto ao servidor, uma página gráfica em tela cheia aparece a cada inicialização, sem login, com o mesmo visual do painel: **o logotipo e o nome que você definiu no painel**, relógio, CPU, memória, disco e rede com gráficos, saúde do sistema, discos, processos, sites e monitores, serviços, avisos, backups e como acessar o painel. É uma página somente leitura que acompanha os dados ao vivo a cada 2 segundos e se adapta a qualquer resolução (de 1366×768 a 4K). Por padrão ela alterna entre três páginas (visão geral, gráficos e detalhe, e visitas com sensores e armazenamento); em **Configurações → Tela do servidor** você escolhe as páginas, o tema, o idioma e a rotação. Ela roda em um Chromium em modo quiosque (o compositor `cage`), ambos instalados pelo instalador; se a distribuição não tiver Chromium, ela volta para o console de texto. A página é servida só em `127.0.0.1:8096`, nunca na rede. Sem ambiente gráfico, ela ocupa o tty1 (`Alt+F2` abre um prompt de login); com ambiente gráfico, usa o tty11 (`Ctrl+Alt+F1` ou `F2` volta ao ambiente gráfico). `sudo xdc-screen enable [auto|browser|text|window]`, `disable` ou `status`; `enable window` abre uma janela depois do login; `enable text` força o console de texto; para instalar sem ela, use `XDC_SCREEN=0`. `sudo xdc-screen fit` ajusta ao monitor conectado (roda sozinho quando você conecta ou troca um monitor). Opções em `/etc/xdc-panel/panel.env`: `XDC_SCREEN_THEME` (azul, indigo, esmeralda, ambar, rubi, claro), `XDC_KIOSK_SCALE` e `XDC_KIOSK_FLAGS`.

## Backups do painel

Em **Configurações → Backups do painel** você cria, baixa e restaura cópias do banco de dados do painel (contas, configurações, projetos, domínios), da chave de criptografia, da marca e, se quiser, dos arquivos compartilhados dos sites (arquivos com mais de 200 MB ficam de fora). Elas podem ser protegidas por senha (criptografadas, mínimo de 8 caracteres). Uma cópia é feita automaticamente antes de cada atualização do painel, e as 8 mais recentes são mantidas. Não são as cópias do código do painel descritas abaixo.

## Atualizações do painel

O painel verifica o repositório público em segundo plano: a cada 5 minutos sem conta, a cada 30 segundos com uma conta do GitHub conectada (ele usa ETag para poupar o limite de requisições do GitHub). Se você desativar *Verificar automaticamente e notificar*, vale o intervalo escolhido em *Verificar a cada*. Quando há novidades, **Atualização do painel disponível** aparece com a lista de mudanças, e nada é instalado sem a sua aprovação, a menos que você ative a instalação automática (abaixo). Ao aceitar:

1. ele confirma que há pelo menos 128 MiB livres na pasta de dados e na pasta do painel;
2. ele baixa o commit exato e **o recusa se faltarem as assinaturas do autor**, sem tocar em nada do que está rodando;
3. ele faz uma cópia dos dados do painel (os **Backups do painel** acima); **se não conseguir fazê-la, a atualização é cancelada**;
4. ele faz backup do código, mantendo as 3 cópias de código mais recentes, e substitui apenas `server/`, `web/`, `scripts/`, `requirements.txt` e os arquivos de licença e documentação;
5. ele instala as novas dependências, testa a inicialização, reinicia e, **se algo falhar, restaura o backup do código sozinho**.

**Dados, sites, domínios, bancos de dados e configurações nunca são tocados.** Em *Configurações → Atualizações do painel* você pode voltar a uma versão anterior com um clique ou, no servidor, executar de novo o comando de instalação, que faz o mesmo. A mesma página define a origem das atualizações:

- **Commits da branch** (padrão): acompanha a branch que você indicar, `main` por padrão; cada commit aceito é uma nova versão.
- **Versões estáveis do GitHub**: acompanha a versão publicada mais recente do GitHub (nem rascunho nem pré-lançamento) cuja tag tem a forma `vX.Y.Z` e instala o commit dessa tag.

*Instalar automaticamente* é opcional e vem desativado: quando ativado, uma atualização à frente da versão instalada é instalada pelo próprio painel (só em um servidor Linux com o painel como serviço systemd), uma vez por versão e sem as versões que você recusou. O número da versão aparece no rodapé e em *Configurações → Atualizações do painel*. Atualizar pelo painel não altera a unidade systemd nem o `panel.env`; se uma versão mudar isso, o [CHANGELOG](../../CHANGELOG.md) (em inglês) avisa e basta executar de novo o comando de instalação.

## Configuração

Arquivo `/etc/xdc-panel/panel.env` (depois: `sudo systemctl restart xdc-panel`):

| Variável | Padrão | Descrição |
|---|---|---|
| `XDC_PORT` | `8095` | Porta do painel. |
| `XDC_BIND` | `0.0.0.0` | Endereço de escuta. O acesso real é controlado em Configurações → Segurança e sessões (só túnel SSH por padrão). |
| `XDC_LANG` | `en` | Idioma padrão do painel e da tela do servidor (`en`, `pt`, `pt-br`, `es`, `fr`, `de`); definido pelo instalador. |
| `XDC_CONSOLE_USER` | `xdcadmin` | Conta Linux usada pelo terminal do painel (sem senha nem chave SSH). |
| `XDC_BROWSE_ROOTS` | — | Pastas oferecidas pelo navegador de pastas do painel, separadas por `:`. |
| `XDC_ORIGIN` / `XDC_SECURE_COOKIE` | — / `0` | Para publicar atrás de HTTPS (`scripts/nginx-panel.conf.example`). |
| `XDC_DATA` | `/var/lib/xdc-panel` | Dados do painel (0700). |
| `XDC_SITES`, `XDC_APIS`, `XDC_WWW`, `XDC_STACKS` | `/srv/xdc/…` | Pastas gerenciadas. |
| `XDC_PUBLIC_IPS` | detectado | IP público (lista separada por vírgulas), se estiver atrás de NAT. |
| `XDC_TRUSTED_PROXY` | — | `cloudflare` quando o painel está atrás de um Cloudflare Tunnel nesta máquina: usa o `CF-Connecting-IP` como endereço do visitante (só para requisições que vêm desta máquina). |
| `XDC_CF_ACCESS_TEAM` / `XDC_CF_ACCESS_AUD` / `XDC_CF_ACCESS_USERS` | — | Login pelo **Cloudflare Access**: o painel verifica o token assinado pela Cloudflare (assinatura, emissor, aplicação e validade) e abre a sessão do usuário do painel associado ao e-mail (`email=usuario,*=usuario`). Desativado a menos que as três estejam definidas. |
| `XDC_ORIGIN` | — | Pode listar várias origens separadas por vírgulas (por exemplo, o endereço público e `http://127.0.0.1:8095`). |
| `XDC_SCREEN_SERVICES` | lista padrão | Serviços na tela do monitor, agrupados: `E-mail=postfix+dovecot,Tunnel=cloudflared`. As unidades com falha aparecem sempre. |
| `XDC_SCREEN_DISK_LABELS` / `XDC_SCREEN_MAX_SITES` | — / 30 | Nomes de exibição para os pontos de montagem (`/srv/nas=NAS`) e quantos domínios a tela verifica. |
| `XDC_SCREEN_BACKUPS` / `XDC_SCREEN_TRAFFIC` | — | Arquivos JSON escritos pelos seus próprios scripts: backups feitos fora do painel, e visitas, eventos de segurança, fila de e-mail e saúde dos discos. A terceira página do monitor (visitas, sensores, armazenamento) lê os logs do Nginx, a menos que `XDC_SCREEN_TRAFFIC` esteja definido. |

## Segurança

- Por padrão, só responde por um **túnel SSH**; o acesso direto é opcional e exige a sua senha, e uma rede privada (Tailscale e outras) também pode abri-lo.
- Cookie HttpOnly, CSRF, tentativas limitadas, 2FA e funções (admin, operador, somente leitura). Terminal, arquivos do servidor e reinicialização são só para administradores.
- Os comandos são sempre listas de argumentos (nunca um shell) e as operações passam por uma fila auditada. Em *Configurações → Log de auditoria* você pode exportar o registro completo (CSV) para guardar fora do servidor.
- Lista de mudanças por versão no [CHANGELOG.md](../../CHANGELOG.md) (em inglês).
- Sites e APIs rodam com usuários de sistema isolados; os builds nunca rodam como root.
- Tokens, senhas SMTP e segredos 2FA são criptografados em repouso; a chave fica fora do banco de dados.
- Os erros das operações são explicados com a causa real e o que fazer.

<br/>

<img src="../assets/v1/footer-br.svg" width="100%" alt="XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>

<p align="center"><sub><a href="README.md">Voltar ao README</a> · © 2026 X Delta Core</sub></p>
