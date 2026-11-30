# XDC Control — Especificação da interface e dos sistemas

Documento de referência do protótipo no canvas "XDC Server Control — Protótipo".
Cada secção descreve **o que o utilizador vê**, **o que o sistema faz**, **que dados/endpoints precisa** e **regras de segurança**.
Serve de lista de verificação: um ecrã só está pronto quando todos os pontos da sua secção estão implementados.

> Estado do protótipo: dados de exemplo (`prod-web-01`, `exemplo.pt`). Endpoints marcados com ★ ainda não existem no backend atual (`server/app.py`).

---

## 0. Princípios

1. **Uma ação = um fluxo claro**: pedido → confirmação (com o comando exato) → tarefa em fila → log em direto → notificação → registo na auditoria.
2. **Nada muda o servidor sem aprovação humana.** O Axon só lê e propõe; executar exige aprovação explícita (exceções configuráveis: fail2ban, renovação de certificados).
3. **Operações serializadas** (um único worker, `operation_lock`). A interface mostra "Na fila" quando há outra operação em curso.
4. **Isolamento**: cada site/app/API corre com utilizador Linux próprio, diretório próprio, unidade systemd própria e limites de cgroup.
5. **Dados reais ou nada**: nenhum gráfico inventa valores; lacunas na recolha aparecem como falhas na linha.
6. **Acessível**: botões reais, `aria-*`, contraste ≥ 4,5:1, navegação por teclado, `prefers-reduced-motion` respeitado.

---

## 1. Estrutura e navegação

### 1.1 Barra lateral (fixa)
- `position: sticky; top: 0; height: 100vh` — **nunca precisa de scroll** para chegar ao Axon e à conta em ecrãs ≥ 720 px de altura. A lista de navegação é a única zona que pode fazer scroll (em ecrãs muito baixos).
- Topo: logo X da X-Delta Core (SVG vetorial, cor do tema) + "XDC Control".
- Linha compacta do servidor: nome, ponto de estado, e um seletor para trocar de servidor (multi-servidor ★).
- Grupos:
  - **Monitorização**: Visão geral · Servidor
  - **Aplicações**: Sites e aplicações · APIs · Bases de dados · Containers · Serviços
  - **Rede**: Domínios e SSL · Rede e firewall
  - **Sistema**: Definições (aparência, logs, auditoria, tarefas, utilizadores, atualizações do painel)
- Rodapé fixo: **cartão do Axon** (núcleo animado, estado, nº de alertas) → abre o Centro Axon; linha da conta (iniciais, tempo de sessão, terminar sessão).
- Não existe item "Agente Axon" na navegação nem caixa de pesquisa (a pesquisa vive no cabeçalho).
- Telemóvel (< 860 px): a barra lateral passa a gaveta; o cabeçalho mostra o botão de menu.

### 1.2 Cabeçalho
- Breadcrumb (`servidor / secção / subsecção`).
- **Barra de comando do Axon** (Ctrl K): pesquisa páginas, sites, bases, containers e aceita pedidos em linguagem natural.
- Estado da ligação (Em direto / A restabelecer / Em pausa).
- Notificações (contador).
- **Seletor de tema**: uma fila de círculos com as cores predefinidas (Azul, Vermelho, Roxo, Verde, Limão, Claro), sempre visível; clicar aplica de imediato. O último círculo (arco-íris, ou a cor personalizada ativa) abre o painel de cor personalizada (favo de mel + campo `#RRGGBB`).

### 1.3 Temas (modelo da Stephanie)
- Os temas escuros partilham o mesmo fundo grafite (`#0B0C0F`, superfícies `#121419`); **só muda a cor de destaque**. O tema claro tem paleta própria.
- Predefinidos: **Azul** `#2F6BFF` (padrão), **Vermelho** `#FF2E3A`, **Roxo** `#7C5CFF`, **Verde** `#22C55E`, **Limão** `#C5FF3D` (texto escuro sobre destaque), **Claro**.
- **Personalizado**: paleta em favo de mel (19 hexágonos) + campo `#RRGGBB`. A cor do texto sobre o destaque é calculada pela luminância.
- Derivados calculados a partir de `--acc`: `--acc2` (mais claro), `--accSoft` (14%), `--accGlow` (45%). Gráficos, Axon, foco e seleção seguem o destaque.
- Persistência: `localStorage` (`xdc-theme`, `xdc-accent`) e, com sessão, nas preferências do utilizador ★.

---

## 2. Visão geral
- KPIs com mini-gráficos: CPU, memória, disco, rede, pedidos HTTP/s, ligações TCP.
- Gráficos dedicados: CPU, memória (uso + cache), tráfego de rede, disco I/O, carga média. Intervalos 1 h / 6 h / 24 h / 7 d (`GET /api/metrics?hours=`).
- Recomendações do Axon (cada uma com ação), serviços essenciais, projeção de capacidade, sites com tempo de resposta, atividade, top processos, containers.
- Dados: `GET /api/live`, SSE `GET /api/stream`, `GET /api/metrics`, `GET /api/system`.

## 3. Servidor
- Separadores: Resumo, CPU (por núcleo, distribuição do tempo), Memória, Armazenamento (volumes, SMART ★), Processos (pesquisa, painel de inspeção só leitura).
- Reiniciar servidor: confirmação com "escreve o hostname".

---

## 4. Sites e aplicações

### 4.1 Lista
- Vista em cartões/lista, filtros por tipo (Estático, Node.js, PHP, Python ★, Docker ★, API), pesquisa.
- Cada cartão: estado, mini-gráfico de tráfego, pedidos/min, resposta, HTTPS, último deploy.

### 4.2 Criar (assistente dinâmico)
Passo 1 — **Escolher o tipo**: Site estático · Aplicação Node.js · PHP / WordPress · Python (ASGI/WSGI) ★ · Container Docker ★ · API isolada (→ secção 5).
Os passos seguintes mudam conforme o tipo:
| Tipo | Origem | Build | Runtime | Extras |
|---|---|---|---|---|
| Estático | GitHub / upload ZIP ★ / modelo | nenhum ou `npm run build` | Nginx | diretório público, SPA fallback |
| Node.js | GitHub | `npm ci` + build | systemd `npm start`, porta | variáveis, health check |
| PHP | GitHub / WordPress ★ | composer ★ | PHP-FPM pool próprio | versão PHP, base de dados |
| Docker | imagem ou compose ★ | — | container | portas, volumes |
Passo — **Domínio**: escolher domínio já ligado, ligar um domínio externo (abre o fluxo 7.2) ou usar subdomínio temporário ★.
Passo — **Recursos**: limites de CPU/RAM (cgroup), instâncias ★.
Passo — **Base de dados**: nenhuma / criar nova / ligar existente (gera credenciais e injeta `DATABASE_URL`).
Passo — **Revisão** com tudo o que vai acontecer (utilizador Linux, pastas, unidade systemd, vhost Nginx).
Validação em tempo real: identificador único, domínio válido e livre, porta livre, repositório acessível (`git ls-remote` ★).

### 4.3 Página de detalhes (por site/app)
Separadores:
1. **Visão geral** — estado, requisitos de desempenho com metas (SLO): disponibilidade ≥ 99,9%, p95 < 300 ms, erros 5xx < 0,5%, CPU e memória vs limite; Apdex; última release.
2. **Analytics** — visitantes únicos, visualizações, sessões, taxa de rejeição, duração média; gráfico de tráfego; páginas mais vistas; origens; países; dispositivos/navegadores; códigos HTTP; Core Web Vitals (LCP, INP, CLS).
   - Fonte: **logs de acesso do Nginx** (formato JSON por vhost, sem cookies, IP anonimizado /24) agregados por minuto num SQLite próprio ★. Opcional: script leve de RUM para Web Vitals ★. Cumpre RGPD por omissão (sem identificadores persistentes).
3. **Deploys** — histórico de releases, log em direto, rollback, deploy automático (webhook GitHub).
4. **Domínios e SSL** — domínios ligados a este site, estado DNS/HTTP/SSL, redirecionamentos (www ↔ raiz, HTTP → HTTPS).
5. **Ambiente** — variáveis (nunca devolvidas ao navegador), segredos.
6. **Base de dados** — base ligada, utilizador, permissões.
7. **Logs** — acesso e erro do Nginx + journal da unidade.
8. **Definições** — repositório, branch, build, limites, eliminar (escrever o nome).

Endpoints: `GET /api/sites/{id}`, `POST /api/sites/{id}/deploy|rollback|tls|webhook`, `GET /api/sites/{id}/analytics?range=` ★, `GET /api/sites/{id}/logs?type=access|error` ★.

---

## 5. APIs (subpágina de Aplicações)
Cada API é um serviço **isolado** atrás do gateway do XDC (Nginx + módulo de autenticação ★):
- **Isolamento**: utilizador Linux próprio, unidade systemd com `ProtectSystem=strict`, `PrivateTmp`, `NoNewPrivileges`, rede só em `127.0.0.1`, limites de memória/CPU.
- **Clientes (consumidores)**: cada cliente a quem o serviço é entregue tem as suas chaves.
- **Chaves de API**: prefixo visível (`xdc_live_ab12…`), segredo mostrado uma vez, guardado só em hash (scrypt/argon2 ★), âmbitos (`orders:read`, `orders:write`), expiração, rotação com período de sobreposição, revogação imediata.
- **Proteções**: limite de pedidos por chave (token bucket), quotas mensais, lista de IPs permitidos, CORS por origem, tamanho máximo do corpo, mTLS opcional, JWT opcional, cabeçalhos de segurança.
- **Observabilidade**: pedidos/s, latência p50/p95/p99, taxa de erro, por endpoint e por cliente; logs de pedidos com ID de correlação; alertas.
- **Documentação**: OpenAPI importado do repositório; página de documentação por cliente ★.
- **Versões e ambientes**: `v1`, `v2`, produção/staging.
Endpoints ★: `GET/POST /api/apis`, `POST /api/apis/{id}/keys`, `DELETE /api/apis/{id}/keys/{key}`, `GET /api/apis/{id}/analytics`.

---

## 6. Bases de dados
- **Deteção automática**: processos, portas, sockets Unix, imagens de container, ficheiros SQLite.
- **Explorador** por base:
  - **Tabelas**: nome, linhas estimadas, tamanho, índices.
  - **Estrutura**: colunas (tipo, nulo, padrão, chave), índices, chaves estrangeiras; adicionar/alterar/remover coluna com pré-visualização do SQL.
  - **Dados**: grelha paginada, filtro, editar célula, inserir linha, eliminar linha(s) com confirmação.
  - **Consola SQL**: editor, execução com limite de linhas e tempo, histórico; modo só leitura por omissão (`SET TRANSACTION READ ONLY`) — escrita exige ativar e confirmar.
  - **Utilizadores e acessos**: utilizadores da base, privilégios, palavra-passe rotativa.
  - **Ligações**: que sites/APIs usam a base (por variável `DATABASE_URL` ou utilizador), ligações ativas.
  - **Backups**: agendamento, manual, restauro para base nova (nunca sobre a de produção sem confirmação dupla).
- **Criar tabela**: construtor de colunas (nome, tipo, nulo, padrão, PK), pré-visualização do `CREATE TABLE`.
- **Eliminar tabela/base**: escrever o nome + backup automático antes.
- Segurança: todas as consultas registadas na auditoria; tempo limite 30 s; nunca expõe palavras-passe.
Endpoints ★: `GET /api/databases/{engine}/{db}/tables`, `GET .../tables/{t}/rows?page=`, `POST .../query`, `POST .../tables`, `DELETE .../tables/{t}`.

---

## 7. Domínios e SSL

### 7.1 Lista de domínios
Cada domínio mostra um **pipeline de estado**: Registo → DNS → Servidor (HTTP) → SSL → Online, com o destino (site/app/API e pasta).

### 7.2 Ligar um domínio externo (ex.: Squarespace → site neste servidor)
1. **Domínio**: escrever `meudominio.pt`. O sistema consulta RDAP/WHOIS ★ e os nameservers atuais (`dig NS`) e identifica o fornecedor (Squarespace, GoDaddy, Cloudflare, PTisp…).
2. **Destino**: escolher o site/app/API **ou** uma pasta (`/srv/xdc/sites/<id>/current/<public>`). Opções: `www` → raiz, redirecionar HTTP → HTTPS.
3. **Método**:
   - **A. Manter DNS no fornecedor (recomendado para Squarespace)**: o painel mostra os registos exatos a criar (`A @ → 185.12.44.31`, `AAAA @ → IPv6`, `CNAME www → @`), com botões de copiar e o guia específico do fornecedor (Squarespace: *Domains → DNS → Custom records*); avisa para remover os registos antigos do Squarespace.
   - **B. Delegar nameservers** para Cloudflare (o painel cria a zona) ★.
   - **C. Registo TXT de verificação** quando o domínio já está a servir tráfego noutro lado (para emitir SSL por DNS-01 antes de mudar).
4. **Verificação em direto**: consulta resolvedores públicos (1.1.1.1, 8.8.8.8, 9.9.9.9) a cada 15 s e mostra a propagação; testa `http://dominio/.well-known/xdc-check`.
5. **Ligação**: cria o vhost Nginx com `server_name` e `root` para a pasta indicada (ou `proxy_pass` para a porta da app), `nginx -t`, reload.
6. **SSL**: emite Let's Encrypt (HTTP-01; DNS-01 com Cloudflare para wildcard ★), ativa renovação e redirecionamento HTTPS.
7. **Concluído**: o domínio aparece com pipeline verde; o Axon vigia a expiração.

### 7.3 Certificados
- Lista com emissor, SANs, expiração (barra), método de desafio, renovação automática, último erro.
- Ações: renovar agora, adicionar SAN, transferir certificado (PEM, só administrador) ★, importar certificado próprio ★.
- Diagnóstico do Axon quando a renovação falha (ex.: DNS aponta para outro IP).

---

## 8. Rede e firewall
- Tráfego por interface, regras UFW (validadas; regras que cortem o SSH atual são recusadas), fail2ban, portas à escuta com exposição (pública / local / exposta pelo Docker).

## 9. Serviços
- Instalados: estado, arranque automático, memória, tempo ativo, reinícios, ações com confirmação, painel com journal, configuração e dependências.
- **Editor de configuração** com validação antes de aplicar (`nginx -t`, `php-fpm -t`, `postgres -C`) e cópia de segurança ★.
- **Atualizações**: pacotes com atualização disponível, segurança destacada, atualizar um/todos com confirmação.
- Catálogo por categoria com instalação guiada (passos em direto).

## 10. Containers
- Containers, stacks Compose, imagens, volumes, redes; painel com métricas, logs, ações; limpeza de recursos não usados com pré-visualização do espaço libertado.

## 11. Definições
Separadores: **Aparência** (temas, densidade, animações) · **Logs do sistema** (journal por unidade, nível, em direto) · **Auditoria** (filtro por ator: administrador/Axon/sistema; exportar CSV) · **Tarefas agendadas** · **Utilizadores e segurança** (2FA ★, sessões ativas, chaves SSH) · **Axon** (voz, ações automáticas permitidas) · **Atualizações do painel** (canal, versão, histórico).

---

## 12. Axon — agente de operações
- **Presença**: cartão na barra lateral, barra de comando no cabeçalho, recomendações na visão geral.
- **Identidade visual — núcleo líquido**: forma orgânica que muda de contorno continuamente (três camadas de cor do tema misturadas, núcleo luminoso e reflexo de vidro). Não usa anéis, HUD nem partículas, para não se confundir com outras assistentes. O mesmo componente aparece em todos os tamanhos (26 px no cabeçalho, 42 px na barra lateral, 260 px no Centro Axon).
- **Centro Axon** (estúdio de conversa): coluna de presença (núcleo, estado, fita de voz com ondas, microfone, equipa de agentes com anéis de atividade, o que está a observar com mini-gráficos) + conversa com **evidências dentro das mensagens** (gráficos e excertos de log que justificam o diagnóstico, fontes e nível de confiança) e **planos como cartões** (passos com comando exato e nível de risco, aprovar / rejeitar / editar, progresso em direto). Compositor com contexto mencionável (`@site`, `@serviço`), ditado por voz e sugestões.
- **Estados do núcleo**: espera, ouvir, pensar, falar, executar — muda a velocidade da transformação, o pulsar, o brilho e a amplitude da fita de voz.
- **Planos**: lista de passos com o comando exato, impacto, reversibilidade; "Aprovar e executar" / "Rejeitar"; cada passo é uma tarefa auditada.
- **Limites**: sem terminal arbitrário, sem acesso a segredos, só comandos da lista permitida do backend.

---

## 13. Instalação do painel no servidor
Script `install.sh` (idempotente), executado como root:
1. Verificações: distribuição suportada, systemd, arquitetura, portas 80/443 livres ou Nginx existente, espaço em disco, hora sincronizada.
2. Pacotes base: git, python3-venv, nginx, certbot, ufw, fail2ban, sqlite3 (opcional: docker, postgresql).
3. Utilizadores: `xdc-panel` (sistema), grupo `xdc-sites`; diretórios `/opt/xdc-panel` (código, root:root 755), `/var/lib/xdc-panel` (estado, 700), `/etc/xdc-panel/panel.env` (600), `/srv/xdc/sites` (751).
4. Código: `git clone --branch stable` do repositório; verificação da assinatura da tag ★; venv + dependências.
5. Atualizações automáticas: `xdc-panel-update.timer` (diário) — `git fetch --tags`, só avança para tags assinadas do canal escolhido, corre testes, reinicia com rollback automático se o health check falhar.
6. Serviço `xdc-panel.service` (um worker, `127.0.0.1:8095`), sudoers restrito à lista de comandos permitidos ★.
7. Nginx reverse proxy para o domínio do painel + certificado; UFW (22, 80, 443); fail2ban (sshd, painel).
8. Token de instalação em `/var/lib/xdc-panel/setup-token` → primeiro acesso cria o administrador (login).
9. Resumo final com URL, comandos úteis e localização dos logs.

---

## 14. Componentes de interface comuns
- Modais: cabeçalho com ícone, corpo, rodapé; Esc fecha; foco preso; confirmação com o comando exato.
- Painéis laterais (drawers) para detalhes; notificações empilhadas com ação "Ver log".
- Tabelas com pesquisa, filtros, ordenação, paginação.
- Formulários com validação por campo e assistentes por passos com revisão.

## 15. Lista de verificação de lançamento
- [ ] Todos os endpoints ★ implementados e cobertos por testes.
- [ ] Auditoria de todas as ações de escrita.
- [ ] Testes de acessibilidade (teclado, leitores de ecrã, contraste) nos 6 temas.
- [ ] Testes em ecrãs 1280×720, 1440×900, 1920×1080 e telemóvel 390×844.
- [ ] Barra lateral sem scroll a 720 px de altura.
- [ ] `prefers-reduced-motion` desativa animações do Axon.
