<p align="center"><a href="../prd.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<img src="../assets/v1/lang-pt-on.svg" height="34" alt="Português (current)"/>&nbsp;<a href="../pt-BR/prd.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/prd.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/prd.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/prd.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-prd-pt.svg" width="100%" alt="XDC Keel · Requisitos de produto — para que serve, e o que tem de fazer. Problema, utilizadores, objetivos, requisitos, métricas e roadmap."/>

Requisitos de produto do XDC Keel 0.9.2 (antes XDC Control). Esta página diz para que serve o produto e o que tem de continuar a fazer. As funcionalidades indicadas são as que existem hoje no código; o que está planeado aparece marcado como tal. Como está construído está em [Arquitetura](arquitetura.md); o aspeto, no [Design system](design-system.md).

<a name="problema"></a>
<img src="../assets/v1/prd-pt-01.svg" width="100%" alt="01 — Problema"/>

Ter um servidor Linux próprio obriga a lidar com muitas ferramentas e comandos separados: sessões SSH, ficheiros do Nginx, certificados, Docker, unidades systemd, regras de firewall, dumps de bases de dados, backups, logs. Cada mudança é escrita à mão, nada mostra a máquina inteira de uma vez, e um erro (uma regra da firewall, um `rm` errado, uma publicação falhada) é fácil de cometer e difícil de desfazer.

As alternativas habituais deixam sempre algo de fora. Os painéis alojados precisam de um serviço externo ou de uma conta. Os painéis grandes tomam conta do servidor e substituem o que já lá estava. O SSH puro dá controlo total, mas não dá visão de conjunto nem rede de segurança.

**O XDC Keel põe o servidor inteiro num só ecrã, instalado no próprio servidor, e nunca altera nada sem a confirmação da pessoa.**

<a name="utilizadores"></a>
<img src="../assets/v1/prd-pt-02.svg" width="100%" alt="02 — Utilizadores"/>

| Quem | Situação | O que precisa |
|---|---|---|
| **Programador individual ou freelancer** | Um VPS alugado para os seus sites e APIs | Publicar a partir do GitHub, domínios e HTTPS, backups, sem aprender cada ferramenta |
| **Equipa ou empresa pequena** | Um servidor no escritório ou em casa, muitas vezes atrás de um router ou de CGNAT | Várias contas com funções, 2FA, registo de auditoria, acesso de qualquer lado sem abrir portas |
| **Administrador experiente** | Servidores que já correm Docker, Nginx ou outros proxies | Visão de conjunto e atalhos seguros que respeitam o que já existe, e deteção só de leitura do resto |
| **Responsável de piquete** (com o Vigil, em desenvolvimento) | Longe do computador | Estado, alertas e algumas ações rápidas no telemóvel ou no computador |

Funções no painel: **administrador** (tudo, incluindo a consola e as definições de acesso), **operador** (operações do dia a dia) e **só leitura** (`server/accounts.py:24`).

<a name="objetivos-e-nao-objetivos"></a>
<img src="../assets/v1/prd-pt-03.svg" width="100%" alt="03 — Objetivos e não-objetivos"/>

| Objetivos | Não-objetivos |
|---|---|
| Ver o estado do servidor em cinco segundos, e agir no mesmo sítio | Gerir muitos servidores a partir de um só painel (cada servidor tem o seu Keel; o Vigil junta-os) |
| Publicar sites e APIs a partir do GitHub com rollback | Substituir o Nginx, o Docker ou um proxy que já exista |
| Manter o servidor seguro por omissão: acesso só por túnel, confirmações, auditoria, segredos cifrados | Um serviço alojado ou uma conta na X Delta Core |
| Manter os dados seguros: backups cifrados, incrementais e testados | Ser um servidor de sincronização de ficheiros ou de email |
| Continuar leve: um processo, cinco dependências Python, sem passo de build | Código aberto: o código é público e de uso livre, mas não se pode modificar nem revender |
| Atualizar-se sem risco, e desfazer qualquer atualização | Servidores Windows ou macOS (só para desenvolvimento) |

<a name="funcionalidades-atuais"></a>
<img src="../assets/v1/prd-pt-04.svg" width="100%" alt="04 — Funcionalidades atuais"/>

<p>
<img src="../assets/v1/feat-overview-pt.svg" width="49%" alt="Visão geral e monitorização: CPU, memória, disco, rede e carga em gráficos ao vivo, alertas e visitas."/>
<img src="../assets/v1/feat-server-pt.svg" width="49%" alt="Servidor: processos, hardware, perfis de ajuste, manutenção, tarefas agendadas, acesso SSH e disponibilidade."/>
</p>
<p>
<img src="../assets/v1/feat-sites-pt.svg" width="49%" alt="Sites e aplicações: estáticos, Node.js, PHP, Python, Docker e ASP.NET a partir do GitHub, com rollback."/>
<img src="../assets/v1/feat-apis-pt.svg" width="49%" alt="APIs protegidas: gateway com chaves, âmbitos, limites de pedidos e isolamento por utilizador."/>
</p>
<p>
<img src="../assets/v1/feat-db-pt.svg" width="49%" alt="Bases de dados: PostgreSQL e MariaDB com tabelas, consola SQL, utilizadores e backups agendados."/>
<img src="../assets/v1/feat-containers-pt.svg" width="49%" alt="Containers e serviços: Docker, stacks Compose, um catálogo de containers prontos e serviços systemd."/>
</p>
<p>
<img src="../assets/v1/feat-domains-pt.svg" width="49%" alt="Domínios e SSL: Cloudflare ou wildcard, Cloudflare Tunnel, subdomínios num passo e Let's Encrypt."/>
<img src="../assets/v1/feat-network-pt.svg" width="49%" alt="Rede e firewall: UFW e firewalld, portas expostas, Fail2ban e uma configuração recomendada."/>
</p>
<p>
<img src="../assets/v1/feat-console-pt.svg" width="49%" alt="Consola: um terminal real e um navegador de ficheiros tipo SFTP, auditado, só para administradores."/>
<img src="../assets/v1/feat-backups-pt.svg" width="49%" alt="Backups: cópias cifradas e incrementais com restic para a nuvem, outro disco ou outro servidor."/>
</p>

| Área | O que faz hoje |
|---|---|
| **Visão geral e monitorização** | CPU, memória, disco, rede e carga ao vivo (Server-Sent Events a cada 5 s); monitores de disponibilidade; alertas por email, Telegram, Discord, Slack, Microsoft Teams, ntfy, Gotify ou webhook assinado; janelas de manutenção; visitas a todos os sites a partir dos logs do Nginx, sem cookies nem scripts; qualidade da internet |
| **Servidor** | Processos, hardware e temperaturas, perfis de ajuste (reversíveis), manutenção e limpeza, tarefas agendadas, acesso SSH com proteção contra ficar trancado de fora, lista «Servidor pronto», ecrã de estado no monitor do próprio servidor |
| **Sites e aplicações** | Estáticos, Node.js, PHP, Python, Docker Compose e ASP.NET a partir do GitHub; aplicações completas; releases atómicas com rollback; histórico de publicações; editor de `.env`; métricas, testes de saúde, tarefas agendadas e auditoria de segurança por projeto; links de pré-visualização; estados offline, em desenvolvimento e desligado |
| **APIs protegidas** | Gateway com chaves, âmbitos, limites de pedidos e isolamento por utilizador |
| **Bases de dados** | PostgreSQL e MariaDB, na máquina ou em Docker: tabelas, dados, estrutura, consola SQL, utilizadores, importação e exportação, uma base por projeto, migração MariaDB → PostgreSQL, dumps agendados |
| **Containers e serviços** | Docker e stacks Compose, um catálogo de aplicações prontas, ligar uma aplicação Compose existente ao Git, serviços systemd |
| **Domínios e SSL** | Domínios principais e subdomínios, Let's Encrypt, gestão na Cloudflare (DNS, cache, proteção, certificados, estatísticas), Cloudflare Tunnel, links públicos temporários, acesso privado por projeto, domínios já servidos por outros proxies |
| **Rede e firewall** | UFW e firewalld, portas expostas com nota de proteção e ações recomendadas, Fail2ban e endereços bloqueados, servidor TURN para videochamadas |
| **Consola** | Um terminal real e um navegador de ficheiros tipo SFTP no browser; só administradores, pede a palavra-passe, auditado, fecha ao fim de 20 minutos sem teclas |
| **Backups** | restic e rclone para um disco local, outro servidor ou a nuvem; várias tarefas e destinos; cifrados e incrementais; chave de recuperação; teste de restauro agendado (mensal por omissão); espaço usado e livre em cada destino |
| **Contas e painel** | Funções, 2FA TOTP (que pode ser obrigatório), sessões, uma rede privada para o servidor (Tailscale e outras), exportação da auditoria, seis idiomas na interface, marca própria, atualizações com rollback (versões estáveis ou cada commit, instalação automática opcional), visita guiada |

<a name="requisitos-nao-funcionais"></a>
<img src="../assets/v1/prd-pt-05.svg" width="100%" alt="05 — Requisitos não funcionais"/>

| Requisito | Regra que o produto cumpre | Como se cumpre hoje |
|---|---|---|
| **Segurança das mudanças** | Nada muda no servidor sem confirmação explícita; as ações destrutivas pedem confirmação com o foco em «Cancelar» | Confirmações, fila de operações auditada, listas de argumentos em vez de shells |
| **Alcance** | Não se chega ao painel pela rede até o dono o escolher | Só por túnel por omissão; o acesso direto pede a palavra-passe do administrador |
| **Segurança em repouso** | Os segredos nunca ficam em claro nem voltam ao browser | Fernet com a chave fora da base de dados; scrypt nas palavras-passe |
| **Responsabilização** | Cada operação e cada entrada fica registada e pode ser exportada | Tabela `audit`, exportação CSV/JSON até 100 000 linhas |
| **Reversibilidade** | Cada atualização do painel e cada publicação pode ser desfeita | Cópias antes de cada atualização, reposição quando o teste de arranque falha, publicações por release |
| **Respeito pelo servidor** | Nunca substitui software instalado de outra forma; dados, sites e definições sobrevivem às atualizações e à desinstalação, salvo com `--purge` | A deteção é só de leitura; as atualizações só trocam código e documentação |
| **Pegada** | Um processo, pequeno e limitado | Cinco dependências Python, `MemoryMax=768M`, `CPUQuota=60%`, modo de efeitos leve em máquinas pequenas |
| **Acessibilidade** | Utilizável com teclado, leitores de ecrã e preferências do sistema | Anéis de foco, `aria-invalid`, movimento e transparência reduzidos, cores de destaque com contraste verificado, alvos de toque de 44 px |
| **Idiomas** | Cada ecrã no idioma da pessoa | Inglês, português (Portugal e Brasil), espanhol, francês e alemão; o texto de origem é português, o inglês tem um dicionário completo, o português do Brasil deriva do português por regras, e o espanhol, o francês e o alemão recorrem ao inglês no que falta; algumas páginas mais novas (por exemplo *Definições → Aplicação Vigil*) ainda mostram texto em português nos outros idiomas |
| **Integridade** | O painel só corre com o código do autor | `XDC-SIG` verificado no arranque e antes de cada atualização |
| **Compatibilidade** | Linux com systemd e Python 3.11+ | Validado no Ubuntu Server 24.04; Debian, Fedora, RHEL, Rocky, Alma, Arch e Alpine preparados |

<a name="metricas"></a>
<img src="../assets/v1/prd-pt-06.svg" width="100%" alt="06 — Métricas"/>

O painel não envia telemetria, por isso não há números de utilização para mostrar aqui. Estas são as medidas a que o produto se obriga, verificadas em testes e em servidores de teste; os alvos são objetivos, não resultados medidos.

| Medida | Alvo | Como se verifica |
|---|---|---|
| Da instalação à primeira entrada | Um comando, com a chave de instalação escrita no fim | Instalador numa máquina virtual nova com Ubuntu Server 24.04 |
| Atualização do painel falhada | A versão anterior volta a correr sem nenhum passo manual | Teste de arranque e reposição no `panel_apply`; o `install.sh` repõe quando a importação falha |
| Tempo até ver o estado | A visão geral desenha primeiro as métricas e o resto vem depois | A visão geral carrega as métricas antes das leituras lentas |
| Confiança no restauro | Um backup testado, não só feito | Teste de restauro agendado (mensal por omissão) |
| Testes automáticos | Cada pull request passa os testes | `python -m unittest discover -s tests` no GitHub |
| Mínimos de acessibilidade | Nenhum texto abaixo de 11 px, alvos de toque de 44 px, foco visível | Itens 12.1, 12.11 e 12.17 da auditoria de interface do roadmap |

<a name="roadmap"></a>
<img src="../assets/v1/prd-pt-07.svg" width="100%" alt="07 — Roadmap"/>

<img src="../assets/v1/prd-roadmap-pt.svg" width="100%" alt="Roadmap 0.9 a partir de docs/roadmap-0.9.md: doze áreas com o número de itens e de itens P1 em cada uma."/>

O plano detalhado está no [roadmap-0.9.md](../roadmap-0.9.md): doze áreas, cada item com tamanho S, M ou L e prioridade de P1 a P3. O tema da 0.9 é **«ver o estado e agir sem procurar»**. A 0.9.0 a 0.9.2 trouxeram o menu novo com Monitorização e Backups, estados dos sites coerentes, mais canais de alerta e janelas de manutenção, o aviso antes de a sessão expirar, as visitas de todos os sites, um servidor TURN gerido, um canal estável de versões com instalação automática opcional, verificações de espaço em disco e de cópia dos dados antes de atualizar o painel, e diagnóstico do acesso da Vigil ([CHANGELOG](CHANGELOG.md)).

Fica para a 1.0, por esta ordem: restaurar uma base de dados a partir do backup automático, histórico de backups visível, regras de alerta por métrica, passkeys, paleta de comandos com ações, atalhos por projeto, tornar estável o canal por omissão (desde a 0.9.2 existe como opção), reparar o que a atualização do painel não muda, e documentação e interface com os mesmos números. **A 1.0 chega quando o instalador e as atualizações estiverem validados em várias distribuições.**

<a name="emparelhamento-com-o-vigil"></a>
<img src="../assets/v1/prd-pt-08.svg" width="100%" alt="08 — Emparelhamento com o Vigil"/>

<img src="../assets/v1/vigil-pt.svg" width="100%" alt="Vigil — app desktop e mobile, em desenvolvimento. A app companheira do XDC Keel: os servidores sempre à vista no macOS, Windows e Android, com iOS mais tarde, por um canal cifrado."/>

O **Vigil** é a app companheira (em desenvolvimento): uma vista pequena de cada servidor no computador e uma app no telemóvel com estado, alertas e ações rápidas. O lado do Keel segue o [vigil-pairing.md](../vigil-pairing.md) (em inglês) e vive no `server/vigil.py` e em *Definições → Aplicação Vigil*; a app em si é um protótipo, em desenvolvimento. Requisitos que o emparelhamento cumpre:

| # | Requisito |
|---|---|
| V1 | Um servidor só se acrescenta por um código mostrado no seu próprio Keel: um QR para um telemóvel (120 s), ou texto para colar na app do computador quando não há telemóvel (5 minutos). O administrador tem de ter a verificação em dois passos ligada e volta a introduzir a palavra-passe e o código 2FA; uma sessão aberta pela Vigil não pode emparelhar, e só o administrador que gerou o código pode aprovar |
| V2 | Cada dispositivo tem a sua chave Ed25519 no armazenamento seguro da plataforma; o Keel guarda só chaves públicas |
| V3 | O telemóvel fixa a chave pública do Keel a partir do QR e desiste se a resposta não estiver assinada por ela |
| V4 | Cada emparelhamento acaba com o mesmo código de 6 dígitos nos dois ecrãs, confirmado no Keel |
| V5 | Depois de emparelhado, cada pedido é assinado, limitado a uma janela de 60 s e usado uma só vez; sem tokens de portador |
| V6 | Os dispositivos têm uma função (operador ou administrador); o que é só de administrador continua só de administrador |
| V7 | Cada dispositivo aparece em *Definições → Aplicação Vigil* e pode ser revogado de imediato; revogar um telemóvel revoga os computadores que ele delegou |
| V8 | As falhas ficam auditadas e com limite de pedidos por endereço |
| V9 | Antes de emparelhar, o painel propõe a própria app: um código QR para o APK de Android e as transferências para Windows e macOS, diretamente da versão mais recente da Vigil no GitHub; o iPhone chega numa fase posterior |
| V10 | O Keel diz à Vigil que tipo de máquina é o servidor, detetado localmente e corrigível pelo administrador |
| V11 | O Vigil só fala com o Keel pela rede privada do servidor (*Definições → Rede privada*: Tailscale recomendado, NetBird, ZeroTier, a rede local ou outra VPN) à qual os dispositivos também se juntam: o código leva sempre um endereço privado, e as rotas dos dispositivos recusam pedidos de fora dessa rede, mesmo assinados |

Como o protocolo decorre está desenhado em [Arquitetura → Emparelhamento com o Vigil](arquitetura.md#emparelhamento-com-o-vigil).

<br/>

<img src="../assets/v1/footer-pt.svg" width="100%" alt="XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
