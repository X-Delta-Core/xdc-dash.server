/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:62c34b86397bfe8f - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* Guias passo a passo para tudo o que depende de serviços externos: Cloudflare, DNS, GitHub, Telegram, email, backups e 2FA.
   Cada guia abre numa gaveta, a partir do botão «Como fazer» junto da funcionalidade. */

const cmd = text => `<div class="guide-cmd"><code>${esc(text)}</code><button type="button" class="icon-button" data-copy="${esc(text)}" aria-label="Copiar comando">${icon('copy')}</button></div>`;
const ext = (href, label) => `<a href="${esc(href)}" target="_blank" rel="noopener">${esc(label)} ${icon('external')}</a>`;

const GUIDES = {
  cloudflare: {
    title: 'Ligar o domínio à Cloudflare', icon: 'cloud', time: '15 minutos (mais a propagação dos nameservers)',
    intro: 'A Cloudflare gere o DNS do teu domínio de graça. Com ela, o painel cria sozinho os registos de cada subdomínio, emite certificados wildcard e, se quiseres, esconde o IP do servidor atrás do proxy.',
    steps: [
      { t: 'Cria uma conta na Cloudflare', d: `Em ${ext('https://dash.cloudflare.com/sign-up', 'dash.cloudflare.com/sign-up')}. O plano <strong>Free</strong> chega.` },
      { t: 'Adiciona o domínio', d: `No painel da Cloudflare escolhe <strong>Add a domain</strong> (ou «Onboard a domain»), escreve o domínio (ex.: <code>xdeltacore.com</code>) e seleciona o plano <strong>Free</strong>. A Cloudflare importa os registos DNS existentes: <strong>confirma que estão todos</strong>, sobretudo os de email (<code>MX</code>, <code>TXT</code>), e continua.` },
      { t: 'Muda os nameservers no registo do domínio', d: 'A Cloudflare mostra dois nameservers (algo como <code>ada.ns.cloudflare.com</code> e <code>bob.ns.cloudflare.com</code>). Vai ao sítio onde compraste o domínio (GoDaddy, Namecheap, OVH, Hostinger, PTisp, Squarespace…), abre as definições de DNS/nameservers, escolhe <strong>nameservers personalizados</strong> e cola os dois. Guarda.', tip: 'Pode demorar de minutos a 24 horas. Quando o estado do domínio na Cloudflare passar a <strong>Active</strong>, avança.' },
      { t: 'Cria o API Token (só para esta zona)', d: `Cloudflare → ícone do perfil → <strong>My Profile → API Tokens → Create Token</strong> (${ext('https://dash.cloudflare.com/profile/api-tokens', 'abrir a página')}).<ol class="sub"><li>Em «Edit zone DNS» escolhe <strong>Use template</strong>.</li><li>Permissões: <code>Zone · DNS · Edit</code> e acrescenta <code>Zone · Zone · Read</code>.</li><li>Zone Resources: <strong>Include → Specific zone →</strong> o teu domínio.</li><li>(Opcional, mais seguro) Client IP Address Filtering: o IP público deste servidor.</li><li><strong>Continue to summary → Create Token</strong>.</li></ol>`, tip: 'A Cloudflare só mostra o token <strong>uma vez</strong>. Copia-o já.' },
      { t: 'Testa o token (opcional)', d: 'Num terminal, troca TOKEN pelo teu token:', cmd: 'curl -s https://api.cloudflare.com/client/v4/user/tokens/verify -H "Authorization: Bearer TOKEN"', after: 'Deve responder <code>"status":"active"</code>.' },
      { t: 'Cola o token no painel', d: 'Em <strong>Domínios e SSL → Ligar domínio principal</strong> escolhe <strong>Cloudflare</strong>, escreve o domínio e cola o token. O painel valida-o e guarda-o cifrado no servidor; nunca volta ao navegador.' },
      { t: 'Abre as portas 80 e 443', d: 'Em <strong>Rede e firewall → Recomendado</strong> aplica as regras HTTP e HTTPS para os sites e os certificados funcionarem.' },
      { t: 'Escolhe o modo SSL (só se usares o proxy)', d: 'Se ativares a nuvem laranja (proxy) num subdomínio, na Cloudflare vai a <strong>SSL/TLS → Overview</strong> e escolhe <strong>Full (strict)</strong>. Em «Flexible» o site entra em ciclo de redirecionamentos.' },
    ],
    tips: [
      ['Proxy (nuvem laranja) ou só DNS?', 'O proxy esconde o IP do servidor e dá CDN e proteção, mas só passa as portas web da Cloudflare (80, 443, 8080, 8443…). Sites em modo «IP + porta», SSH e bases de dados não passam pelo proxy.'],
      ['Certificado wildcard', 'O mesmo token serve para emitir <code>*.dominio</code> por DNS-01 (botão «Certificado wildcard» no domínio). Todos os subdomínios passam a partilhar um único certificado.'],
      ['Erros habituais', '<strong>«O token não vê esta zona»</strong>: falta incluir o domínio em Zone Resources. <strong>Zona «Pending»</strong>: os nameservers ainda não mudaram. <strong>Erro 521/522</strong>: o servidor não responde; confirma as portas 80/443. <strong>Erro 525/526</strong>: modo SSL errado ou certificado em falta.'],
    ],
  },
  'dns-wildcard': {
    title: 'DNS noutro fornecedor (registo wildcard)', icon: 'globe', time: '5 minutos',
    intro: 'Se o domínio não está na Cloudflare, crias um único registo wildcard no teu fornecedor e o painel trata do resto (Nginx e HTTPS) para cada subdomínio.',
    steps: [
      { t: 'Abre as definições de DNS do domínio', d: 'No fornecedor onde compraste o domínio, procura «DNS», «Zona DNS» ou «Gerir registos».' },
      { t: 'Cria o registo wildcard', d: 'Adiciona um registo com estes valores (o painel mostra o teu IP no assistente):<div class="guide-table"><span>Tipo</span><span>Nome / host</span><span>Valor</span><span>TTL</span><code>A</code><code>*</code><code>IP público do servidor</code><code>300</code></div>' },
      { t: 'Cria também o registo da raiz (se ainda não existir)', d: 'Tipo <code>A</code>, nome <code>@</code> (ou vazio), valor o mesmo IP, se quiseres que o próprio domínio aponte para o servidor.' },
      { t: 'Mantém o email intacto', d: 'Não apagues os registos <code>MX</code> e <code>TXT</code>. O wildcard só se aplica a nomes sem registo próprio.' },
      { t: 'Verifica a propagação', d: 'Num terminal (troca o domínio):', cmd: 'nslookup teste.xdeltacore.com 1.1.1.1', after: 'Deve devolver o IP do servidor. No painel, o botão <strong>Verificar</strong> faz o mesmo com resolvers públicos.' },
    ],
    tips: [['Certificado HTTPS', 'Neste modo cada subdomínio recebe o seu certificado Let’s Encrypt (validação HTTP). O wildcard num só certificado exige a Cloudflare.']],
  },
  'github-oauth': {
    title: 'Criar a OAuth App do GitHub', icon: 'github', time: '3 minutos (só uma vez)',
    intro: 'O painel usa uma OAuth App do GitHub para «Entrar com o GitHub» e listar os teus repositórios. O Client ID é público e pode ser o mesmo em todos os servidores.',
    steps: [
      { t: 'Abre as OAuth Apps', d: `${ext('https://github.com/settings/developers', 'GitHub → Settings → Developer settings → OAuth Apps')} → <strong>New OAuth App</strong>. Para uma organização, usa as definições da organização.` },
      { t: 'Preenche os campos', d: '<strong>Application name</strong>: XDC Control. <strong>Homepage URL</strong>: qualquer endereço (ex.: o repositório do painel). <strong>Authorization callback URL</strong>: <code>http://localhost</code> (não é usado).' },
      { t: 'Ativa o Device Flow', d: 'Marca <strong>Enable Device Flow</strong> e <strong>desmarca</strong> «Expire user access tokens».' },
      { t: 'Regista e copia o Client ID', d: 'Clica em <strong>Register application</strong> e copia o <strong>Client ID</strong>. O Client Secret <strong>não é necessário</strong>: se o gerares, não o partilhes.' },
      { t: 'Cola no painel', d: 'Em <strong>Definições → GitHub → Alterar Client ID</strong>.' },
    ],
    tips: [['Token pessoal em alternativa', `${ext('https://github.com/settings/personal-access-tokens/new', 'Fine-grained token')} com acesso aos repositórios desejados e permissão <code>Contents: Read-only</code> (e <code>Metadata: Read-only</code>).`]],
  },
  telegram: {
    title: 'Alertas por Telegram', icon: 'bell', time: '3 minutos',
    intro: 'Cria um bot só teu e o painel envia-lhe os alertas do servidor.',
    steps: [
      { t: 'Cria o bot', d: 'No Telegram abre <strong>@BotFather</strong>, envia <code>/newbot</code>, escolhe um nome e um utilizador que termine em <code>bot</code>. O BotFather responde com o <strong>token</strong> (<code>123456:ABC…</code>). Copia-o.' },
      { t: 'Fala com o bot', d: 'Abre o teu bot e envia <code>/start</code>. Para receber num <strong>grupo</strong>, adiciona o bot ao grupo e escreve uma mensagem lá.' },
      { t: 'Descobre o ID do chat', d: 'No navegador abre o endereço abaixo (com o teu token) e procura <code>"chat":{"id":</code>:', cmd: 'https://api.telegram.org/botTOKEN/getUpdates', after: 'O número a seguir é o ID. Em grupos é negativo (ex.: <code>-1001234567890</code>).' },
      { t: 'Cola no painel', d: 'Em <strong>Definições → Alertas → Telegram</strong> indica o token e o ID, ativa e usa <strong>Enviar teste</strong>.' },
    ],
    tips: [['Privacidade', 'O token fica cifrado no servidor. Se o perderes, gera outro com <code>/revoke</code> no BotFather.']],
  },
  smtp: {
    title: 'Alertas por email (SMTP)', icon: 'bell', time: '5 minutos',
    intro: 'Usa o servidor de email de um fornecedor. Cada um tem o seu endereço, porta e forma de autenticar.',
    steps: [
      { t: 'Escolhe o fornecedor', d: '<div class="guide-table cols3"><span>Fornecedor</span><span>Servidor · porta</span><span>Segurança</span><code>Gmail</code><code>smtp.gmail.com · 587</code><span>STARTTLS</span><code>Microsoft 365</code><code>smtp.office365.com · 587</code><span>STARTTLS</span><code>Brevo</code><code>smtp-relay.brevo.com · 587</code><span>STARTTLS</span><code>Zoho</code><code>smtp.zoho.eu · 465</code><span>SSL/TLS</span></div>' },
      { t: 'Cria uma palavra-passe de aplicação', d: `Gmail: ativa a verificação em dois passos e cria uma em ${ext('https://myaccount.google.com/apppasswords', 'myaccount.google.com/apppasswords')}. Microsoft 365: o administrador tem de permitir <strong>SMTP AUTH</strong> na caixa. Brevo e similares: usa o utilizador SMTP e a chave que o serviço mostra.`, tip: 'Nunca uses a palavra-passe normal da conta.' },
      { t: 'Preenche no painel', d: 'Em <strong>Definições → Alertas → Email</strong>: servidor, porta, segurança, utilizador, palavra-passe, remetente (o mesmo endereço da conta) e destinatários. Ativa e usa <strong>Enviar teste</strong>.' },
    ],
    tips: [['Não chega?', 'Vê a pasta de spam, confirma que o remetente é o da conta e que a porta 587 ou 465 não está bloqueada pelo fornecedor da VPS (alguns bloqueiam; usa um serviço como o Brevo).']],
  },
  'backup-sftp': {
    title: 'Cópia de backups para outro servidor (SFTP)', icon: 'database', time: '5 minutos',
    intro: 'Um backup no mesmo disco não protege de uma falha do servidor. O painel copia cada backup para uma máquina tua por SSH, com chave e verificação do servidor.',
    steps: [
      { t: 'Prepara a máquina de destino', d: 'Precisas de um servidor com SSH, um utilizador (ex.: <code>backup</code>) e uma pasta (ex.: <code>/srv/backups</code>) onde esse utilizador possa escrever.' },
      { t: 'Gera uma chave no servidor do painel', d: 'Neste servidor, como root:', cmd: 'sudo ssh-keygen -t ed25519 -f /root/.ssh/xdc-backup -N "" -C xdc-backup' },
      { t: 'Autoriza a chave no destino', d: 'Troca <code>backup@destino</code> pelos teus dados:', cmd: 'sudo ssh-copy-id -i /root/.ssh/xdc-backup.pub backup@destino' },
      { t: 'Confia no servidor de destino', d: 'Regista a impressão digital (evita ataques «man in the middle»):', cmd: 'sudo sh -c "ssh-keyscan -H destino >> /root/.ssh/known_hosts"' },
      { t: 'Testa', d: '', cmd: 'sudo ssh -i /root/.ssh/xdc-backup backup@destino ls /srv/backups', after: 'Não deve pedir palavra-passe.' },
      { t: 'Configura no painel', d: 'Em <strong>Definições → Backups → Cópia para fora do servidor</strong>: tipo <strong>SFTP</strong>, caminho <code>backup@destino:/srv/backups</code> e chave <code>/root/.ssh/xdc-backup</code>.' },
    ],
    tips: [['Alternativa na nuvem', 'Para S3, Backblaze B2, Google Drive ou OneDrive usa o tipo <strong>rclone</strong> (ver o guia «rclone»).']],
  },
  rclone: {
    title: 'Cópia de backups para a nuvem (rclone)', icon: 'database', time: '10 minutos',
    intro: 'O rclone fala com dezenas de serviços (Backblaze B2, S3, Google Drive, OneDrive, Wasabi…). O painel só precisa do nome do «remoto» e da pasta.',
    steps: [
      { t: 'Instala o rclone', d: `Usa o instalador oficial (podes ler o script antes em ${ext('https://rclone.org/install/', 'rclone.org/install')}):`, cmd: 'curl -fsSL https://rclone.org/install.sh | sudo bash' },
      { t: 'Configura o remoto', d: 'Como root, corre o assistente: <strong>n</strong> (novo remoto), um nome (ex.: <code>nuvem</code>), o tipo de serviço e as credenciais que o assistente pedir.', cmd: 'sudo rclone config' },
      { t: 'Testa', d: '', cmd: 'sudo rclone lsd nuvem:', after: 'Deve listar as pastas ou buckets.' },
      { t: 'Configura no painel', d: 'Em <strong>Definições → Backups → Cópia para fora do servidor</strong>: tipo <strong>rclone</strong> e caminho <code>nuvem:backups/xdc</code>.' },
    ],
    tips: [['Cifra', 'Para cifrar os backups antes de saírem do servidor cria um remoto do tipo <code>crypt</code> por cima do remoto real e usa esse.']],
  },
  totp: {
    title: 'Autenticação em dois passos (2FA)', icon: 'shield-check', time: '2 minutos',
    intro: 'Além da palavra-passe, o painel pede um código de 6 dígitos que muda a cada 30 segundos.',
    steps: [
      { t: 'Instala uma aplicação de autenticação', d: 'Qualquer uma serve: Google Authenticator, Microsoft Authenticator, Authy, 1Password ou Bitwarden.' },
      { t: 'Gera a chave no painel', d: 'Em <strong>Definições → Utilizadores e 2FA → Ativar 2FA</strong> aparece uma chave secreta.' },
      { t: 'Adiciona a conta na aplicação', d: 'Escolhe «Adicionar conta» → «Introduzir chave de configuração», cola a chave e seleciona o tipo <strong>baseado no tempo</strong>.' },
      { t: 'Confirma e guarda os códigos de recuperação', d: 'Escreve o código que a aplicação mostra. Guarda os <strong>8 códigos de recuperação</strong> num sítio seguro: cada um funciona uma só vez se perderes o telemóvel.' },
    ],
    tips: [['Perdeste o acesso?', 'Outro administrador pode repor o teu 2FA em Utilizadores. Se for o único, no servidor: <code>sudo XDC_DATA=/var/lib/xdc-panel /opt/xdc-panel/.venv/bin/python -m server.reset --yes</code>.']],
  },
  'ssh-tunnel': {
    title: 'Aceder ao painel por túnel SSH', icon: 'terminal', time: '1 minuto',
    intro: 'Por omissão o painel só escuta em 127.0.0.1 do servidor. O túnel SSH leva essa porta até ao teu computador, sem expor nada à Internet.',
    steps: [
      { t: 'Abre o túnel', d: 'No teu computador (Linux, macOS ou Windows 10+):', cmd: 'ssh -L 8095:127.0.0.1:8095 utilizador@IP-DO-SERVIDOR' },
      { t: 'Abre o painel', d: 'Com o túnel aberto, vai a <code>http://127.0.0.1:8095</code> no navegador.' },
      { t: 'Para uso permanente', d: 'Configura um domínio com HTTPS: copia <code>scripts/nginx-panel.conf.example</code>, define <code>XDC_ORIGIN</code> e <code>XDC_SECURE_COOKIE=1</code> em <code>/etc/xdc-panel/panel.env</code> e ativa o 2FA.' },
    ],
    tips: [],
  },
};

const Guide = {
  html(id) {
    const g = GUIDES[id]; if (!g) return H.empty('Guia não encontrado', '', 'info');
    return `<div class="guide"><p class="guide-intro">${g.intro}</p><p class="guide-time">${icon('clock')}Tempo estimado: ${esc(g.time)}</p><ol class="guide-steps">${g.steps.map(s => `<li><div><strong>${s.t}</strong>${s.d ? `<p>${s.d}</p>` : ''}${s.cmd ? cmd(s.cmd) : ''}${s.after ? `<p>${s.after}</p>` : ''}${s.tip ? `<div class="guide-tip">${icon('sparkles')}<span>${s.tip}</span></div>` : ''}</div></li>`).join('')}</ol>${g.tips.length ? `<div class="guide-notes">${g.tips.map(([t, d]) => `<div><strong>${t}</strong><p>${d}</p></div>`).join('')}</div>` : ''}</div>`;
  },
  open(id) { const g = GUIDES[id]; if (!g) return; UI.dialog({ drawer: true, size: 'lg', title: g.title, eyebrow: 'Guia', icon: g.icon, body: Guide.html(id) }); },
  index() {
    UI.dialog({ drawer: true, size: 'lg', title: 'Guias e tutoriais', icon: 'info', body: `<p class="muted">Passo a passo para tudo o que depende de serviços externos.</p><div class="guide-index">${Object.entries(GUIDES).map(([id, g]) => `<button type="button" class="guide-card" data-action="guide" data-guide="${id}">${H.tile(g.icon, 'info', 'sm')}<span><strong>${esc(g.title)}</strong><small>${esc(g.time)}</small></span>${icon('chevron')}</button>`).join('')}</div>` });
  },
  /** Botão «Como fazer» para colocar junto de uma funcionalidade. */
  button(id, label = 'Como fazer') { return `<button type="button" class="button sm" data-action="guide" data-guide="${id}">${icon('info')}${label}</button>`; },
  /** Aviso com ligação ao guia, para dentro de assistentes. */
  hint(id, text) { const g = GUIDES[id]; return `<div class="notice guide-hint">${icon('sparkles')}<div>${text || `Primeira vez? Segue o guia <strong>${esc(g.title)}</strong>.`} ${Guide.button(id, 'Abrir guia')}</div></div>`; },
};
Object.assign(ACTIONS, { guide: el => Guide.open(el.dataset.guide), 'guide-index': () => Guide.index() });
