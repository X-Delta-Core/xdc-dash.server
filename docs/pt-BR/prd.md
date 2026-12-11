<p align="center"><a href="../prd.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/prd.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<img src="../assets/v1/lang-br-on.svg" height="34" alt="Português (Brasil) (current)"/>&nbsp;<a href="../es/prd.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/prd.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/prd.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-prd-br.svg" width="100%" alt="XDC Keel · Requisitos de produto — para que serve, e o que precisa fazer. Problema, usuários, objetivos, requisitos, métricas e roadmap."/>

Requisitos de produto do XDC Keel 0.9.2 (antes XDC Control). Esta página diz para que o produto serve e o que ele precisa continuar fazendo. Os recursos listados são os que existem hoje no código; o que está planejado aparece marcado como tal. Como ele é construído está em [Arquitetura](architecture.md); como ele se parece, no [Design system](design-system.md).

<a name="problema"></a>
<img src="../assets/v1/prd-br-01.svg" width="100%" alt="01 — Problema"/>

Administrar o próprio servidor Linux significa lidar com muitas ferramentas e comandos separados: sessões SSH, arquivos do Nginx, certificados, Docker, unidades systemd, regras de firewall, dumps de bancos de dados, backups, logs. Cada mudança é digitada à mão, nada mostra a máquina inteira de uma vez, e um erro (uma regra de firewall, um `rm` errado, um deploy que falhou) é fácil de cometer e difícil de desfazer.

As alternativas de sempre abrem mão de alguma coisa. Os painéis de controle hospedados precisam de um serviço externo ou de uma conta. Os painéis grandes tomam conta do servidor e substituem o que já estava lá. O SSH puro dá controle total, mas não dá visão geral nem rede de proteção.

**O XDC Keel coloca o servidor inteiro em uma só tela, instalado no próprio servidor, e nunca altera nada sem a confirmação da pessoa.**

<a name="usuarios"></a>
<img src="../assets/v1/prd-br-02.svg" width="100%" alt="02 — Usuários"/>

| Quem | Situação | Do que precisa |
|---|---|---|
| **Desenvolvedor individual ou freelancer** | Um VPS alugado para os seus sites e APIs | Publicar a partir do GitHub, domínios e HTTPS, backups, sem aprender cada ferramenta |
| **Equipe ou empresa pequena** | Um servidor no escritório ou em casa, muitas vezes atrás de um roteador ou de CGNAT | Várias contas com funções, 2FA, um log de auditoria, acesso de qualquer lugar sem abrir portas |
| **Administrador experiente** | Servidores que já rodam Docker, Nginx ou outros proxies | Uma visão geral e atalhos seguros que respeitam o que já existe, e detecção somente leitura do resto |
| **Responsável de plantão** (com o Vigil, em desenvolvimento) | Longe do computador | Status, alertas e algumas ações rápidas no celular ou no desktop |

Funções no painel: **administrador** (tudo, incluindo o terminal e as configurações de acesso), **operador** (operações do dia a dia) e **somente leitura** (`server/accounts.py:24`).

<a name="objetivos-e-nao-objetivos"></a>
<img src="../assets/v1/prd-br-03.svg" width="100%" alt="03 — Objetivos e não objetivos"/>

| Objetivos | Não objetivos |
|---|---|
| Ver o estado do servidor em cinco segundos, e agir no mesmo lugar | Gerenciar muitos servidores a partir de um só painel (cada servidor tem o seu próprio Keel; o Vigil reúne todos) |
| Publicar sites e APIs a partir do GitHub com rollback | Substituir o Nginx, o Docker ou um proxy já existente |
| Manter o servidor seguro por padrão: acesso só por túnel, confirmações, auditoria, segredos criptografados | Um serviço hospedado ou uma conta na X Delta Core |
| Manter os dados seguros: backups criptografados, incrementais e testados | Ser um servidor de sincronização de arquivos de uso geral ou de e-mail |
| Continuar leve: um processo, cinco dependências Python, sem etapa de build | Open source: o código é público e de uso gratuito, mas não pode ser modificado nem revendido |
| Atualizar-se sem risco, e desfazer qualquer atualização | Servidores Windows ou macOS (só para desenvolvimento) |

<a name="recursos-atuais"></a>
<img src="../assets/v1/prd-br-04.svg" width="100%" alt="04 — Recursos atuais"/>

<p>
<img src="../assets/v1/feat-overview-br.svg" width="49%" alt="Visão geral e monitoramento: CPU, memória, disco, rede e carga em gráficos ao vivo, alertas e visitas aos sites."/>
<img src="../assets/v1/feat-server-br.svg" width="49%" alt="Servidor: processos, hardware, perfis de ajuste, manutenção, tarefas agendadas, acesso SSH e disponibilidade."/>
</p>
<p>
<img src="../assets/v1/feat-sites-br.svg" width="49%" alt="Sites e aplicações: estáticos, Node.js, PHP, Python, Docker e ASP.NET a partir do GitHub, com rollback."/>
<img src="../assets/v1/feat-apis-br.svg" width="49%" alt="APIs protegidas: gateway com chaves, escopos, limites de requisições e isolamento por usuário."/>
</p>
<p>
<img src="../assets/v1/feat-db-br.svg" width="49%" alt="Bancos de dados: PostgreSQL e MariaDB com tabelas, console SQL, usuários e backups agendados."/>
<img src="../assets/v1/feat-containers-br.svg" width="49%" alt="Containers e serviços: Docker, stacks Compose, um catálogo de containers prontos e serviços systemd."/>
</p>
<p>
<img src="../assets/v1/feat-domains-br.svg" width="49%" alt="Domínios e SSL: Cloudflare ou wildcard, Cloudflare Tunnel, subdomínios em um passo e Let's Encrypt."/>
<img src="../assets/v1/feat-network-br.svg" width="49%" alt="Rede e firewall: UFW e firewalld, portas expostas, Fail2ban e uma configuração recomendada."/>
</p>
<p>
<img src="../assets/v1/feat-console-br.svg" width="49%" alt="Terminal: um terminal real e um navegador de arquivos no estilo SFTP, auditado, só para administradores."/>
<img src="../assets/v1/feat-backups-br.svg" width="49%" alt="Backups: cópias criptografadas e incrementais com restic para a nuvem, outro disco ou outro servidor."/>
</p>

| Área | O que faz hoje |
|---|---|
| **Visão geral e monitoramento** | CPU, memória, disco, rede e carga ao vivo (Server-Sent Events a cada 5 s); monitores de disponibilidade; alertas por e-mail, Telegram, Discord, Slack, Microsoft Teams, ntfy, Gotify ou webhook assinado; janelas de manutenção; visitas a todos os sites a partir dos logs do Nginx, sem cookies nem scripts; qualidade da internet |
| **Servidor** | Processos, hardware e temperaturas, perfis de ajuste (reversíveis), manutenção e limpeza, tarefas agendadas, acesso SSH com proteções contra ficar trancado do lado de fora, lista de servidor pronto, tela de status no monitor do próprio servidor |
| **Sites e aplicações** | Estáticos, Node.js, PHP, Python, Docker Compose e ASP.NET a partir do GitHub; aplicações full-stack; releases atômicas com rollback; histórico de deploys; editor de `.env`; métricas, verificações de saúde, tarefas agendadas e auditoria de segurança por projeto; links de pré-visualização; estados offline, em desenvolvimento e desligado |
| **APIs protegidas** | Gateway com chaves, escopos, limites de requisições e isolamento por usuário |
| **Bancos de dados** | PostgreSQL e MariaDB, no host ou em Docker: tabelas, dados, estrutura, console SQL, usuários, importação e exportação, um banco por projeto, migração MariaDB → PostgreSQL, dumps agendados |
| **Containers e serviços** | Docker e stacks Compose, um catálogo de aplicações prontas, conexão de uma aplicação Compose existente ao Git, serviços systemd |
| **Domínios e SSL** | Domínios principais e subdomínios, Let's Encrypt, gerenciamento da Cloudflare (DNS, cache, proteção, certificados, estatísticas), Cloudflare Tunnel, links públicos temporários, acesso privado por projeto, domínios já servidos por outros proxies |
| **Rede e firewall** | UFW e firewalld, portas expostas com nota de proteção e ações recomendadas, Fail2ban e endereços bloqueados, um servidor TURN para chamadas de vídeo |
| **Terminal** | Um terminal real e um navegador de arquivos no estilo SFTP no navegador; só administradores, exige senha, auditado, fecha após 20 minutos sem digitação |
| **Backups** | restic e rclone para um disco local, outro servidor ou a nuvem; várias tarefas e destinos; criptografados e incrementais; chave de recuperação; teste de restauração agendado (mensal por padrão); espaço usado e livre em cada destino |
| **Contas e painel** | Funções, 2FA TOTP (que pode ser obrigatório), sessões, uma rede privada para o servidor (Tailscale e outras), exportação da auditoria, seis idiomas na interface, marca própria, atualizações automáticas com rollback (releases estáveis ou cada commit, instalação automática opcional), tour guiado |

<a name="requisitos-nao-funcionais"></a>
<img src="../assets/v1/prd-br-05.svg" width="100%" alt="05 — Requisitos não funcionais"/>

| Requisito | Regra que o produto mantém | Como é cumprida hoje |
|---|---|---|
| **Segurança das mudanças** | Nada muda no servidor sem uma confirmação explícita; ações destrutivas pedem confirmação com o foco em «Cancelar» | Confirmações, fila de operações auditada, listas de argumentos em vez de shells |
| **Alcance** | Inacessível pela rede até o dono decidir o contrário | Só por túnel por padrão; o acesso direto exige a senha do administrador |
| **Segurança em repouso** | Segredos nunca guardados em texto puro e nunca enviados de volta ao navegador | Fernet com a chave fora do banco de dados; scrypt para senhas |
| **Responsabilização** | Toda operação e todo login são registrados e podem ser exportados | Tabela `audit`, exportação CSV/JSON de até 100 000 linhas |
| **Reversibilidade** | Toda atualização do painel e todo deploy podem ser desfeitos | Cópias antes de cada atualização, restauração quando o teste de inicialização falha, deploys baseados em releases |
| **Respeito pelo servidor** | Nunca substitui software instalado de outra forma; dados, sites e configurações sobrevivem às atualizações e à desinstalação, a menos que `--purge` seja pedido | A detecção é somente leitura; as atualizações substituem apenas código e documentação |
| **Footprint** | Um processo, pequeno e com limites | Cinco dependências Python, `MemoryMax=768M`, `CPUQuota=60%`, modo de efeitos leve em máquinas modestas |
| **Acessibilidade** | Utilizável com teclado, leitores de tela e preferências do sistema | Anéis de foco, `aria-invalid`, movimento e transparência reduzidos, cores de destaque com contraste verificado, alvos de toque de 44 px |
| **Idiomas** | Cada tela no idioma da pessoa | Inglês, português (Portugal e Brasil), espanhol, francês e alemão; o texto de origem é português, o inglês tem um dicionário completo, o português do Brasil é derivado do português por regras, e espanhol, francês e alemão recorrem ao inglês nos textos que faltam; algumas páginas mais novas (por exemplo *Configurações → App Vigil*) ainda mostram texto em português nos outros idiomas |
| **Integridade** | O painel só roda com o código do seu autor | `XDC-SIG` verificado na inicialização e antes de cada atualização |
| **Compatibilidade** | Linux com systemd e Python 3.11+ | Validado no Ubuntu Server 24.04; Debian, Fedora, RHEL, Rocky, Alma, Arch e Alpine preparados |

<a name="metricas"></a>
<img src="../assets/v1/prd-br-06.svg" width="100%" alt="06 — Métricas"/>

O painel não envia telemetria, por isso não há números de uso para mostrar aqui. Estas são as medidas que o produto se compromete a cumprir, verificadas em testes e em servidores de teste; as metas são objetivos, não resultados medidos.

| Medida | Meta | Como é verificada |
|---|---|---|
| Da instalação ao primeiro login | Um comando, com a chave de instalação impressa no final | Instalador em uma máquina virtual nova com Ubuntu Server 24.04 |
| Atualização do painel que falhou | A versão anterior volta a rodar sem nenhum passo manual | O teste de inicialização e a restauração em `panel_apply`; o `install.sh` restaura quando a importação falha |
| Tempo até ver o estado | Visão geral desenhada primeiro com as métricas, o resto chegando depois | A visão geral carrega as métricas antes das leituras mais lentas |
| Confiança na restauração | Um backup que é testado, não apenas feito | Teste de restauração agendado (mensal por padrão) |
| Testes automáticos | Todo pull request passa na suíte | `python -m unittest discover -s tests` no GitHub |
| Patamar de acessibilidade | Nenhum texto abaixo de 11 px, alvos de toque de 44 px, foco visível | Itens 12.1, 12.11 e 12.17 da auditoria de interface do roadmap |

<a name="roadmap"></a>
<img src="../assets/v1/prd-br-07.svg" width="100%" alt="07 — Roadmap"/>

<img src="../assets/v1/prd-roadmap-br.svg" width="100%" alt="Roadmap 0.9 a partir de docs/roadmap-0.9.md: doze áreas com o número de itens e de itens P1 em cada uma."/>

O plano detalhado está em [roadmap-0.9.md](../roadmap-0.9.md) (em português de Portugal): doze áreas, cada item com tamanho S, M ou L e prioridade de P1 a P3. O tema da 0.9 é **«ver o estado e agir sem procurar»**. A 0.9.0 a 0.9.2 trouxeram o novo menu com Monitoramento e Backups, estados dos sites consistentes, mais canais de alerta e janelas de manutenção, o aviso antes de a sessão terminar, as visitas de todos os sites, um servidor TURN gerenciado, um canal estável de releases com instalação automática opcional, verificações de espaço em disco e de cópia dos dados antes de atualizar o painel, e diagnóstico de acesso da Vigil ([CHANGELOG](../../CHANGELOG.md), em inglês).

Fica para a 1.0, nesta ordem: restaurar um banco de dados a partir do backup automático, um histórico de backups visível, regras de alerta por métrica, passkeys, uma paleta de comandos com ações, atalhos por projeto, tornar estável o canal padrão (desde a 0.9.2 ele existe como opção), reparar o que uma atualização do painel não altera, e documentação e interface com os mesmos números. **A 1.0 chega quando o instalador e as atualizações estiverem validados em várias distribuições.**

<a name="pareamento-com-o-vigil"></a>
<img src="../assets/v1/prd-br-08.svg" width="100%" alt="08 — Pareamento com o Vigil"/>

<img src="../assets/v1/vigil-br.svg" width="100%" alt="Vigil — app para desktop e celular, em desenvolvimento. O app companheiro do XDC Keel: servidores sempre à vista no macOS, Windows e Android, com iOS depois, por um canal criptografado."/>

O **Vigil** é o app companheiro (em desenvolvimento): uma pequena visão de todos os servidores no desktop e um app de celular com status, alertas e ações rápidas. O lado do Keel segue o [vigil-pairing.md](../vigil-pairing.md) (em inglês) e fica em `server/vigil.py` e em *Configurações → App Vigil*; o app em si é um protótipo, em desenvolvimento. Requisitos que o pareamento cumpre:

| # | Requisito |
|---|---|
| V1 | Um servidor só é adicionado por meio de um código mostrado no próprio Keel dele: um QR para um celular (120 s), ou um texto para colar no app de desktop quando não há celular (5 minutos). O administrador precisa ter a verificação em duas etapas ativada e digita de novo a senha e o código 2FA; uma sessão aberta a partir do Vigil não pode parear, e só o administrador que gerou o código pode aprová-lo |
| V2 | Cada dispositivo tem a sua própria chave Ed25519 no armazenamento seguro da plataforma; o Keel guarda só chaves públicas |
| V3 | O celular fixa a chave pública do Keel a partir do QR e aborta se a resposta não estiver assinada por ela |
| V4 | Todo pareamento termina com o mesmo código de 6 dígitos nas duas telas, confirmado no Keel |
| V5 | Depois do pareamento, cada requisição é assinada, presa a uma janela de tempo de 60 s e usada uma única vez; sem bearer tokens |
| V6 | Os dispositivos recebem uma função (operador ou administrador); ações exclusivas de administrador continuam exclusivas de administrador |
| V7 | Cada dispositivo aparece em *Configurações → App Vigil* e pode ser revogado na hora; revogar um celular revoga os desktops que ele delegou |
| V8 | As falhas são auditadas e têm limite de tentativas por endereço |
| V9 | Antes do pareamento, o painel oferece o próprio app: um QR code para o APK de Android e os downloads para Windows e macOS, direto da versão mais recente do Vigil no GitHub; o iPhone vem em uma fase posterior |
| V10 | O Keel informa ao Vigil que tipo de máquina o servidor é, detectado localmente e corrigível pelo administrador |
| V11 | O Vigil só se comunica com o Keel pela rede privada do servidor (*Configurações → Rede privada*: Tailscale recomendado, NetBird, ZeroTier, a rede local ou outra VPN) na qual os dispositivos também entram: o código sempre leva um endereço privado, e as rotas dos dispositivos recusam requisições de fora dessa rede, mesmo quando assinadas |

Como o protocolo funciona está desenhado em [Arquitetura → Pareamento com o Vigil](architecture.md#pareamento-com-o-vigil).

<br/>

<img src="../assets/v1/footer-br.svg" width="100%" alt="XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
