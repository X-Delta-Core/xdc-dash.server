<p align="center"><a href="../architecture.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/arquitetura.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<img src="../assets/v1/lang-br-on.svg" height="34" alt="Português (Brasil) (current)"/>&nbsp;<a href="../es/architecture.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/architecture.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/architecture.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-arch-br.svg" width="100%" alt="XDC Keel · Arquitetura — como ele é construído. Componentes, fluxo de requisições, dados, segurança, atualizações e pareamento."/>

Como o XDC Keel é montado, tal como o código em `server/` e `web/` faz hoje. Caminhos e números de linha apontam para o código, para que cada afirmação possa ser conferida. Para saber para que serve o produto, veja os [requisitos de produto](prd.md); para a aparência, o [design system](design-system.md); para o protocolo do app Vigil, o [vigil-pairing.md](../vigil-pairing.md) (em inglês).

<a name="visao-geral"></a>
<img src="../assets/v1/arch-br-01.svg" width="100%" alt="01 — Visão geral"/>

<img src="../assets/v1/arch-overview-br.svg" width="100%" alt="Visão geral do sistema: o navegador no seu computador chega ao serviço xdc-panel no servidor Linux por um túnel SSH por padrão, por acesso direto quando ativado, ou pelo Cloudflare Access. Lá dentro, middleware, routers, uma fila de operações auditada e o system.run controlam o Nginx, o Docker, o systemd, o firewall, os bancos de dados, os backups e o cloudflared. Os dados ficam em /var/lib/xdc-panel e /etc/xdc-panel; o GitHub fornece código, deploys e atualizações; o xdc-screen mostra o status no monitor do servidor."/>

O XDC Keel é **um único processo Python no servidor que ele gerencia**: o serviço systemd `xdc-panel` executa `uvicorn server.app:app` (FastAPI) a partir de `/opt/xdc-panel`, com `--no-proxy-headers` e `--limit-concurrency 128`. Não há serviço externo, nem agente em outras máquinas, nem conta para criar.

| Peça | Onde | O que é |
|---|---|---|
| Serviço | `/etc/systemd/system/xdc-panel.service` (a partir de `scripts/xdc-panel.service`) | Roda como root, com `CPUQuota=60%`, `MemoryMax=768M`, `PrivateTmp` e `ProtectHome` |
| Código | `/opt/xdc-panel` | `server/`, `web/`, `scripts/`, um ambiente virtual em `.venv` e `.xdc-commit` com o commit instalado |
| Dados | `/var/lib/xdc-panel` (modo 0700) | Bancos de dados, chave de criptografia, backups do próprio painel |
| Configurações | `/etc/xdc-panel/panel.env` | Porta, endereço de bind, origem, idioma, conta do terminal |
| Interface | `web/`, servida pelo mesmo processo | HTML, CSS e JavaScript sem etapa de build |
| Tela do monitor | `scripts/xdc-screen`, `server/screen.py` | Um navegador em modo quiosque no monitor do próprio servidor, alimentado a partir de `127.0.0.1:8096` |

Python 3.11 ou superior; cinco dependências (`requirements.txt`): `fastapi`, `uvicorn`, `psutil`, `httpx` e `cryptography`. Versão `0.9.2` (`server/app.py:29`), exposta por `/api/health`.

<a name="componentes"></a>
<img src="../assets/v1/arch-br-02.svg" width="100%" alt="02 — Componentes"/>

**`server/`**, um módulo por área:

| Área | Módulos |
|---|---|
| Aplicação e roteamento | `app.py` (aplicação, middleware, login, fila de operações, stream, auditoria, registro dos routers), `features.py`, `panel.py` (configurações do painel, marca, modo de acesso, atualizações), `explain.py` (erros em linguagem simples), `readiness.py` (lista de servidor pronto), `statusstrip.py`, `compat.py`, `discovery.py` (detecção somente leitura do que já roda), `bootstrap.py`, `reset.py` |
| Contas | `accounts.py` (funções `admin`, `operator`, `viewer`; TOTP conforme a RFC 6238; códigos de recuperação com hash), `cfaccess.py` (login via Cloudflare Access), `githublink.py` (device flow do GitHub) |
| Armazenamento | `store.py` (SQLite em modo WAL), `vault.py` (criptografia de segredos), `snapshots.py` (snapshots dos dados do painel) |
| Operações | `ops.py` (manutenção e limpeza), `schedules.py` (tarefas agendadas por projeto) |
| Monitoramento | `system.py` (leituras do host e `run()`), `appmetrics.py`, `hardware.py` (hardware, temperaturas, ajustes), `netquality.py`, `healthmonitor.py`, `visitstats.py`, `siteanalytics.py`, `alerts.py` (e-mail, Telegram, webhooks assinados), `heartbeat.py` |
| Sites e aplicações | `deploy.py` (deploys baseados em releases com rollback), `gitops.py` (GitHub, detecção de atualizações, autoatualização do painel), `stack.py`, `staging.py`, `deployhistory.py`, `envfile.py`, `adopt.py`, `runtimes.py`, `links.py`, `favicons.py`, `previews.py`, `offline.py`, `siteaudit.py`, `htaccess.py`, `apis.py` (gateway de APIs protegido por chaves) |
| Domínios e rede | `zones.py`, `nginx.py`, `routing.py`, `proxyscan.py`, `cfmanage.py`, `cfsecurity.py`, `tunnel.py`, `privateaccess.py`, `localdns.py`, `fwaccess.py` (UFW), `firewalld.py`, `netsec.py` (conexões, Fail2ban), `turn.py` (servidor TURN para chamadas de vídeo) |
| Containers | `containers.py`, `catalog.py` |
| Bancos de dados | `dbexplorer.py`, `dbhub.py`, `dbusers.py`, `projectdb.py`, `dbproject.py`, `pgserver.py`, `pgmigrate.py` (MariaDB → PostgreSQL) |
| Backups | `backups.py` (dumps de bancos de dados), `backupsets.py` (restic), `backupconnect.py` (remotos do rclone), `restoretest.py` (teste de restauração mensal) |
| Terminal | `terminal.py` (um PTY real; entrada e redimensionamento por HTTP), `files.py` |
| Vigil | `vigil.py` (pareamento por QR, a API assinada dos dispositivos e os downloads do app, abaixo), `machine.py` (tipo de máquina mostrado no Vigil) |
| Rede privada | `privatenet.py` (Tailscale, NetBird, ZeroTier, a rede local ou outra VPN; `/api/privatenet`) |
| Tela e outros | `screen.py`, `qr.py` (codificador de QR sem dependências), `provenance.py` (verificação das assinaturas) |

**`web/`**: `index.html`, `app.js` e `core.js` (router, ícones, utilitários), um `pages*.js` por área, `adopt.js`, `detected.js`, `github.js`, `staging.js`, `console.js`, `files.js`, `site-wizard.js`, `tour.js`, `guides.js`, `select.js`, `theme.js`, `oauth-done.js`, `vigil.js` (*Configurações → App Vigil*) e `privatenet.js` (*Configurações → Rede privada*); idiomas em `i18n.js`, `i18n-br.js`, `lang-en.js`, `lang-br.js` (`pt`, `pt-br`, `en`, `es`, `fr`, `de`); estilos em `style.css`, `xdc.css`, `glass.css`, `apple.css`, `metrics.css`, `sitesec.css`; `brand/` (logotipos), `offline/` (páginas offline públicas) e `screen/` (a página do monitor).

<a name="fluxo-de-requisicoes"></a>
<img src="../assets/v1/arch-br-03.svg" width="100%" alt="03 — Fluxo de requisições"/>

<img src="../assets/v1/arch-request-br.svg" width="100%" alt="Fluxo de requisições: TrustedProxy, Compress, detecção de proxy local, verificação de só túnel, caminhos públicos, cookie de sessão, verificação de função, 2FA obrigatório, token CSRF, verificação de Origin e depois o router; as operações longas vão para a fila de operações auditada."/>

Toda requisição passa por três middlewares, do mais externo para o mais interno (`server/app.py`):

1. **TrustedProxy** (`app.py:1486-1507`). Só com `XDC_TRUSTED_PROXY=cloudflare` e um par de loopback (e não para o endereço de acesso do Vigil): o endereço do cliente passa a ser o `CF-Connecting-IP`.
2. **Compress**. Gzip no nível 5 para corpos de 800 bytes ou mais, nunca para `/api/stream`.
3. **security** (`app.py:360`), nesta ordem:
   - uma requisição de loopback que traz `CF-Connecting-IP`, `X-Real-IP` ou `X-Forwarded-For` passou por um proxy local e é tratada como vinda da rede, não do túnel SSH (`app.py:270-290`), a menos que `XDC_ORIGIN` esteja definido, o que indica que o proxy foi montado de propósito;
   - **só túnel**: enquanto estiver ativado, qualquer requisição de fora do loopback recebe 403 (uma página de ajuda para o navegador, `tunnel_required` para a API), exceto webhooks, um login válido do Cloudflare Access, um túnel temporário aberto pelo Vigil enquanto ele durar e requisições da rede privada do servidor (as rotas dos dispositivos do Vigil e o próprio painel só quando *Configurações → Rede privada* permite; por padrão não permite com o Tailscale);
   - os caminhos públicos (login, instalação, health, marca, webhooks, o callback OAuth do GitHub e os caminhos do Vigil que têm as próprias verificações de assinatura) passam;
   - todo o resto em `/api/` precisa do cookie `xdc_session` (procurado pelo seu SHA-256), de uma função permitida para aquele caminho (`accounts.forbidden_for`), da verificação em duas etapas configurada quando a regra exige e, para toda alteração, de um `x-csrf-token` que coincida (comparação em tempo constante) e de um `Origin` que coincida com `XDC_ORIGIN` ou com o próprio endereço do painel;
   - toda resposta recebe `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, uma Content Security Policy estrita e `no-store` na API.

**Sessões.** HttpOnly, `SameSite=Strict`, `Secure` sobre HTTPS; 8 horas por padrão, extensíveis até 3× e nunca além de 72 horas após o login. As tentativas de login são limitadas a 10 a cada 15 minutos por endereço.

**Operações longas** passam por `enqueue(kind, callback)` (`app.py:609-650`): uma linha em `jobs`, uma entrada no log de auditoria, no máximo 8 na fila ou em execução (429 além disso), duas threads de trabalho serializadas por uma única trava de operação, o log limitado a 120 000 caracteres, e `kind.success` ou `kind.failed` auditado no final. As operações que ainda estiverem rodando quando o serviço parar são marcadas como *interrompidas* na próxima inicialização.

**Comandos.** `system.run` e `run_stream` (`system.py:51-101`) sempre passam listas de argumentos ao `subprocess`, nunca uma string de shell.

**Dados ao vivo.** `/api/stream` é Server-Sent Events: `retry: 1000`, um evento `metrics` a cada 5 segundos, um evento `expired` quando a sessão termina, e ele fecha na hora quando o serviço para. Loops em segundo plano coletam métricas a cada 5 s (guardadas por 7 dias), processos a cada 15 s, o observador do Git a cada 30 s e a manutenção a cada 60 s.

<a name="dados"></a>
<img src="../assets/v1/arch-br-04.svg" width="100%" alt="04 — Dados"/>

| Item | Onde | Notas |
|---|---|---|
| Banco de dados principal | `/var/lib/xdc-panel/panel.sqlite` | SQLite em modo WAL: configurações, usuários, sessões, sites, métricas, pontos de métricas, operações, auditoria, APIs e chaves, domínios, zonas, uso das APIs (`store.py:18-50`); as tabelas do Vigil (`vigil_offers`, `vigil_requests`, `vigil_devices`, `vigil_nonces`, `vigil_links`) são criadas no primeiro uso (`vigil.py:83-102`) |
| Visitas | `/var/lib/xdc-panel/visits.sqlite` | Contagens lidas dos logs do Nginx (`visitstats.py:52`) |
| Chave de criptografia | `/var/lib/xdc-panel/secret.key` (0600) ou `XDC_SECRET_KEY` | Usada pelo `vault.py` |
| Chave de instalação | `/var/lib/xdc-panel/setup-token` (0600) | 32 bytes aleatórios, só enquanto não houver usuário; apagada assim que o administrador existir |
| Backups do código do painel | `/var/lib/xdc-panel/panel-backups/` | Um antes de cada atualização; os 3 mais recentes são mantidos |
| Snapshots dos dados do painel | `/var/lib/xdc-panel/panel-snapshots/` | Banco de dados, chave de criptografia e marca, mais os arquivos compartilhados dos sites se for pedido; um antes de cada atualização; os 8 mais recentes são mantidos (`snapshots.py`) |
| Token do túnel | `/var/lib/xdc-panel/tunnel.env` | Lido pela unidade `xdc-tunnel` |
| Token do túnel do Vigil | `/var/lib/xdc-panel/vigil-tunnel.env` | Lido pela unidade `xdc-vigil-tunnel` |
| Configurações | `/etc/xdc-panel/panel.env` | `XDC_DATA`, `XDC_BIND`, `XDC_PORT` (8095), `XDC_ORIGIN`, `XDC_SECURE_COOKIE`, `XDC_ALLOW_REMOTE`, `XDC_TRUSTED_PROXY`, `XDC_LANG` |
| Sites e stacks | `/srv/xdc/sites`, `/srv/xdc/apis`, `/srv/xdc/www`, `/srv/xdc/stacks` | Criados pelo instalador |

**Senhas** recebem hash com scrypt (`n=16384, r=8, p=1`, `store.py:116`). **Segredos** (tokens da Cloudflare e do GitHub, segredos de webhooks, senhas SMTP, segredos 2FA) são criptografados com Fernet e guardados como `enc:v1:…`; valores em texto puro de versões antigas são migrados na inicialização (`vault.py`, `store.py:97`). Os valores dos arquivos `.env` nunca são enviados de volta ao navegador.

<a name="seguranca"></a>
<img src="../assets/v1/arch-br-05.svg" width="100%" alt="05 — Segurança"/>

| Camada | Como |
|---|---|
| Alcance | Só por um túnel SSH por padrão; o *Acesso direto* exige a senha do administrador e é auditado (`panel.py:437-452`) |
| Login | Cookie de sessão, token CSRF, verificação de Origin, limite de tentativas, verificação em duas etapas TOTP com códigos de recuperação, funções, sessões que podem ser listadas e encerradas |
| Operações | Fila auditada, listas de argumentos em vez de shells, confirmações para ações destrutivas |
| Segredos | Fernet em repouso, chave fora do banco de dados |
| Auditoria | A tabela `audit`; as últimas 200 entradas no painel, exportação de até 100 000 em CSV (protegido contra fórmulas de planilha) ou JSON (`app.py:1397-1429`) |
| Autoria do código | Linhas `XDC-SIG`, verificadas na inicialização e antes de cada atualização (abaixo) |

**XDC-SIG.** Todo arquivo em `server/`, `web/` e `scripts/` com uma extensão de código (`.py .js .css .html .sh .ps1 .service .example`) leva, nas quatro primeiras linhas, um comentário com `sha256("XDC|X Delta Core|<relative path>")[:16]` (`provenance.py:21-27`, `provenance.py:50-59`). O `server/app.py:26` chama `provenance.enforce()` na importação: se alguma marca estiver faltando ou errada, o painel imprime o aviso de licença e sai com o código 78. `python scripts/sign.py` escreve ou corrige a linha, mantendo em primeiro lugar uma linha de shebang, doctype ou codificação; `--check` só verifica. A marca é um indicador de autoria e de licença, não criptografia: ela depende apenas do caminho, então mostra de onde um arquivo vem, não que ele não foi alterado.

<a name="atualizacoes-do-painel"></a>
<img src="../assets/v1/arch-br-06.svg" width="100%" alt="06 — Atualizações do painel"/>

<img src="../assets/v1/arch-update-br.svg" width="100%" alt="Atualização do painel: verificar o GitHub, confirmar, reler o head, baixar o commit exato, extrair com segurança, verificar as assinaturas, fazer snapshot dos dados, fazer backup do código, substituir os arquivos, instalar dependências se necessário, testar a inicialização (restaurar em caso de falha), reiniciar."/>

`server/gitops.py:448-695` e `server/panel.py:398-503`:

1. **Verificar.** Há dois canais de atualização (a configuração `channel`, `branch` ou `stable`). No canal `branch`, o padrão, o painel pede ao GitHub o head da sua branch (`main` por padrão) com o ETag guardado, para que «nada de novo» não gaste cota. No canal `stable` ele usa a última release do GitHub, ignorando rascunhos e pré-releases e exigindo uma tag como `v0.9.2`, e atualiza para o commit dessa tag (`panel_target`). Com a verificação automática ativada (o padrão) ele pergunta a cada 30 segundos com uma conta do GitHub conectada, a cada 5 minutos sem conta; desativada, a cada `interval` minutos (5 por padrão). O repositório é `X-Delta-Core/xdc-keel.server` (`gitops.py:28`); instalações que ainda apontam para o nome antigo `xdc-dash.server` são passadas para o novo (`gitops.py:32`).
2. **Confirmar.** *Atualização do painel disponível* lista os commits; nada acontece até um administrador aceitar um commit específico.
3. **Aplicar** (`panel_apply`): reler o alvo e parar se ele tiver mudado; opcionalmente recusar commits sem uma assinatura verificada pelo GitHub; parar se não houver pelo menos 128 MiB livres, tanto na pasta de dados quanto em `/opt/xdc-panel`; baixar exatamente esse commit (no máximo 80 MB); extraí-lo em `panel-staging`, ignorando caminhos absolutos, `..`, links e dispositivos; exigir `server/app.py` e `web/index.html`; verificar cada marca `XDC-SIG`; fazer um snapshot dos dados do painel (se não for possível, a atualização é cancelada); fazer backup do código; substituir `server/`, `web/`, `scripts/`, `requirements.txt` e os arquivos de licença e documentação por meio de renomeações `.next`/`.old`; executar `pip install` se o `requirements.txt` mudou; e testar se `server.app` é importado. Se o teste falhar, o backup é restaurado e a versão em execução continua.
4. **Reiniciar** um segundo depois por meio do `systemd-run` (primeiro o serviço de dados da tela do monitor, depois o `xdc-panel`). Voltar para qualquer cópia guardada é um clique (`POST /panel/rollback`).

Dados, sites, domínios, bancos de dados e configurações nunca são tocados por uma atualização. Executar o instalador de novo (`scripts/install.sh`) também substitui o código a partir do servidor (mantém as 3 cópias de código mais recentes, executa `pip install` e verifica se `server.app` é importado) e restaura sozinho a versão anterior se a nova falhar na verificação; ele não faz snapshot dos dados nem verificação de espaço em disco.

<a name="acesso-remoto-e-tuneis"></a>
<img src="../assets/v1/arch-br-07.svg" width="100%" alt="07 — Acesso remoto e túneis"/>

| Forma de acesso | Como funciona |
|---|---|
| **Túnel SSH** (padrão) | `ssh -L 8095:127.0.0.1:8095 user@server`. A configuração `panel:access.tunnel_only` vem ativada por padrão (`app.py:301-311`); `XDC_ALLOW_REMOTE=1` força sua desativação |
| **Acesso direto** | Ativado em *Configurações → Segurança → Acesso ao painel* com a senha do administrador; o login continua sendo exigido |
| **Cloudflare Access** | Com `XDC_CF_ACCESS_*`, um token válido do Cloudflare Access de um usuário mapeado abre uma sessão (`cfaccess.py`) |
| **Cloudflare Tunnel** para sites | O `tunnel.py` instala o `cloudflared` em `/usr/local/bin`, o executa como a unidade `xdc-tunnel` com `tunnel.env` e cria o túnel pela API da Cloudflare (com CNAMEs, `*.domain`, apex e `www` opcionais) ou a partir de um token colado. O Nginx só confia no `CF-Connecting-IP` vindo de 127.0.0.1 e ::1 |
| **Link público temporário** | Unidades `xdc-quick-<site>` executam um túnel `trycloudflare.com` para um projeto, sem precisar de conta nem de domínio (`tunnel.py:595-668`) |

<a name="pareamento-com-o-vigil"></a>
<img src="../assets/v1/arch-br-08.svg" width="100%" alt="08 — Pareamento com o Vigil"/>

<img src="../assets/v1/arch-pairing-br.svg" width="100%" alt="Pareamento do Vigil, protocolo v1, lado do Keel em server/vigil.py e o app em desenvolvimento: oferta com senha e 2FA, QR com o endereço, um token de uso único e a chave pública do Keel, solicitação com a chave do dispositivo e um nonce, resposta com um id de solicitação, um SAS de 6 dígitos e uma assinatura Ed25519, aprovação pelo administrador, consulta assinada do status e depois requisições assinadas, limitadas no tempo e de uso único."/>

> **Status.** O lado do Keel está em `server/vigil.py` (API, com o router registrado em `app.py`) e em `web/vigil.js` (*Configurações → App Vigil*); o próprio app Vigil está em desenvolvimento em `X-Delta-Core/xdc-vigil.server`. O contrato que os dois seguem é o [docs/vigil-pairing.md](../vigil-pairing.md) (protocolo v1, em inglês); os vetores de teste dele são verificados em `tests/test_vigil.py`.

| Etapa | Requisição | O que acontece |
|---|---|---|
| Oferta | `POST /api/vigil/pair/offer` `{password, otp, role, target}` | Só um administrador com a verificação em duas etapas ativada, que digita de novo a senha e o código 2FA; uma sessão aberta a partir do Vigil é recusada. O Keel coloca o seu endereço na rede privada em `u` (seção 1.2 do contrato) e retorna `vigil://pair?v=1&u=…&t=…&k=…`, como QR para um celular (`target: phone`) ou como texto para colar no app de desktop (`target: desktop`, seção 1.1 do contrato): o seu endereço, um token de 16 bytes válido por 120 s (300 s para o código de desktop) e usado uma única vez (guardado como SHA-256) e a chave de identidade Ed25519 do Keel, mantida criptografada no cofre. A URI fica abaixo de 213 bytes para que o código caiba em um QR versão 10; o nome do servidor chega depois, na resposta aprovada. No máximo 3 ofertas abertas. A tela do QR acompanha a oferta por meio de `GET /api/vigil/pair/offer/{id}` |
| Solicitação | `POST /api/vigil/pair/claim` (sem sessão) | O celular envia a sua própria chave pública Ed25519, um nome, a plataforma e um nonce de 16 bytes. O Keel inutiliza o token, calcula `SHA-256("XDC-VIGIL-PAIR-v1" ‖ t ‖ keel_key ‖ device_key ‖ nonce)` e retorna um id de solicitação, um SAS de 6 dígitos derivado dessa transcrição e uma assinatura Ed25519 sobre ela. O celular verifica a assinatura com a chave do QR e para se ela falhar |
| Confirmação | `GET /api/vigil/pair/pending`, `POST /api/vigil/pair/pending/{request}` | O administrador vê os mesmos 6 dígitos que o celular e aprova; só o administrador que fez a oferta pode aprová-la, e as solicitações pendentes expiram após 5 minutos |
| Status | `POST /api/vigil/pair/status` assinado | O celular pergunta a cada 2 s, por até 5 minutos: pendente, rejeitado, expirado ou aprovado |
| Depois | cabeçalhos `X-Vigil-Device`, `X-Vigil-Time`, `X-Vigil-Nonce`, `X-Vigil-Signature` | Cada requisição é assinada sobre o método, o caminho, a hora, o nonce e o SHA-256 do corpo; é recusada se o relógio estiver mais de 60 s fora, se o nonce tiver sido visto nos últimos 10 minutos, se o dispositivo tiver sido revogado ou se a assinatura falhar. Sem bearer tokens |

A API v1 dos dispositivos é pequena: resumo e alertas (operador; para cada projeto o resumo traz `deployed_at`, a sua última publicação, e `restart_status`, o estado da sua última operação de reinício), um link de login no dashboard de uso único, válido por 60 s, que abre por meio de `GET /api/vigil/open/{token}` (operador), consultar o estado do túnel de acesso (operador), reiniciar um projeto publicado com runtime gerenciado (administrador), abrir o túnel de acesso por 5 a 120 minutos e fechá-lo (administrador), delegar uma chave de desktop a partir de um celular pareado (administrador; no máximo 5 desktops por celular) e desfazer o próprio pareamento.

O túnel de acesso é um túnel Cloudflare nomeado e dedicado, em um hostname que o administrador escolhe em uma zona Cloudflare conectada (`vigil.<zona>` por padrão; `PUT /api/vigil/tunnel/config`). O Keel cria o túnel e um CNAME com proxy na primeira abertura e o executa como a unidade `xdc-vigil-tunnel`, apontada para a porta local do painel. O painel aceita esse hostname mesmo no modo só túnel, e apenas até a janela expirar (`vigil.tunnel_host_allowed`, verificado no middleware de segurança). Depois da primeira abertura o conector continua ativo e responde com uma página 403 quando a janela está fechada. A sessão de navegador aberta por um link do dashboard depende também de uma prova de rede privada que o app renova e que expira após 25 s (`PRIVATE_LEASE_TTL`); quando ela expira, ou a janela fecha, a sessão é recusada. O tamanho do PIN do app móvel (4 ou 6 dígitos, ou opcional) é definido com `PUT /api/vigil/tunnel/pin-policy`.

Os dispositivos são listados em *Configurações → App Vigil* (`GET /api/vigil/devices`) e podem ser revogados (`DELETE /api/vigil/devices/{id}`); revogar um celular também revoga os desktops que ele delegou, e toda ação do Vigil é registrada no log de auditoria. A mesma página mostra o diagnóstico de acesso (`diagnostics` nessa resposta): o hostname publicado, se a janela de acesso está aberta e o conector em execução, o último contato autenticado e o último acesso recusado. Uma visita recusada ao hostname do túnel é auditada como `vigil.tunnel.denied` (endereço, país ou cidade quando a Cloudflare os envia, e navegador; no máximo uma entrada por endereço a cada 5 minutos) e gera uma notificação no painel. Um relay e notificações push estão planejados para a v2.

**Rede privada.** O Vigil só se comunica com o Keel pela rede privada do servidor (`server/privatenet.py`, *Configurações → Rede privada*, rotas em `/api/privatenet`): Tailscale (recomendado), NetBird, ZeroTier, a rede local ou outra VPN com as suas próprias faixas. `u` é sempre o endereço deste servidor nessa rede: com o Tailscale, `https://<host>.<tailnet>.ts.net` quando o Tailscale Serve está ativado, senão `http://<100.x>:8095`; para as outras, o IP privado ou o endereço definido pelo administrador. O Keel recusa uma oferta com 409 enquanto a rede não estiver pronta, e qualquer `u` fora das faixas privadas (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `100.64.0.0/10`, `fc00::/7`). No middleware de segurança, toda rota de dispositivo do Vigil (`/api/vigil/pair/claim`, `/pair/status`, `/v1/*`, `/open/*`) responde 403 com `private_network_required`, a menos que o endereço real do cliente, depois de um proxy local como o Tailscale Serve, esteja dentro das faixas da rede, por isso requisições assinadas vindas da internet pública também são recusadas. Com o Tailscale, o endereço de origem também precisa ser um nó da tailnet em execução (verificado com `tailscale status`). O próprio painel só abre pela rede privada se *Configurações → Rede privada* permitir (por padrão não com o Tailscale; com login e 2FA como de costume). Para o Tailscale, `POST /api/privatenet/tailscale/login` faz o que `tailscale up` faz (instalando o Tailscale com o script oficial, se estiver faltando) e retorna o link de login, mostrado com um QR code; `POST /api/privatenet/tailscale/key` entra com uma auth key passada por um arquivo 0600, nunca pela linha de comando; e `POST /api/privatenet/tailscale/serve` ativa o HTTPS dentro da tailnet. O instalador faz o mesmo com `XDC_TAILSCALE_AUTHKEY`.

Antes do pareamento, `GET /api/vigil/app` (administrador) lê a versão mais recente do Vigil no GitHub (guardada por 30 minutos) e devolve os links de `vigil-android.apk`, `Vigil-Setup-x64.exe` e `Vigil-macOS.dmg`, além de um código QR para o APK; os arquivos são baixados direto do GitHub, nunca passam pelo painel. A resposta de aprovação do pareamento e o resumo trazem `hardware`, o tipo de máquina detectado por `server/machine.py` a partir do que o sistema já expõe (DMI, device tree, `systemd-detect-virt`, `hostnamectl`), que o administrador pode corrigir com `POST /api/vigil/hardware`.

<br/>

<img src="../assets/v1/footer-br.svg" width="100%" alt="XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
