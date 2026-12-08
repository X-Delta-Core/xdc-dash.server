<p align="center"><a href="../../README.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/README.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<img src="../assets/v1/lang-br-on.svg" height="34" alt="Português (Brasil) (current)"/>&nbsp;<a href="../es/README.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/README.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/README.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<div align="center">

<img src="../assets/v1/header-br.svg" width="100%" alt="XDC Keel — painel de gestão para servidores Linux, instalado na própria máquina. Nunca altera nada sem a sua confirmação."/>

<br/><br/>

<a href="#instalar"><img src="../assets/v1/btn-install-br.svg" height="46" alt="Instalar"/></a>&nbsp;
<a href="#recursos-em-acao"><img src="../assets/v1/btn-features-br.svg" height="46" alt="Recursos"/></a>&nbsp;
<a href="#modelo-de-seguranca"><img src="../assets/v1/btn-security-br.svg" height="46" alt="Segurança"/></a>

</div>

> **Status: versão 0.9.1 (fase 0.x).** Já funciona e está em uso, mas ainda evolui rápido e pode mudar entre versões. A versão 1.0 chega quando o instalador e as atualizações estiverem validados em várias distribuições. O que mudou em cada versão está no [CHANGELOG](../../CHANGELOG.md).
>
> **Novo nome.** XDC Keel é o novo nome do XDC Control, e o repositório agora é [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server); o endereço antigo `xdc-dash.server` redireciona para cá. O serviço (`xdc-panel`), as pastas (`/opt/xdc-panel`, `/var/lib/xdc-panel`, `/etc/xdc-panel`) e todos os comandos abaixo mantêm os nomes. As instalações existentes não precisam de nada: passam sozinhas para o novo endereço na próxima atualização.

<a name="o-que-e"></a>
<img src="../assets/v1/sec-01-br.svg" width="100%" alt="01 — O que é"/>

**O XDC Keel é um painel de gerenciamento para um servidor Linux, instalado nesse mesmo servidor.** Ele mostra a máquina em tempo real, publica sites e aplicações direto do GitHub, gerencia domínios e HTTPS, bancos de dados, containers e o firewall, faz backup de tudo e abre um terminal e um navegador de arquivos no seu navegador. Roda como um único serviço leve na máquina que gerencia, por padrão só abre por túnel SSH e nunca altera nada sem a sua confirmação.

É para quem administra o próprio servidor Linux, seja um VPS alugado ou uma máquina em casa ou no escritório atrás de um roteador, e quer um só lugar para acompanhá-lo, publicar nele e mantê-lo seguro, sem entregá-lo a um serviço externo.

<a name="recursos-em-acao"></a>
<img src="../assets/v1/sec-02-br.svg" width="100%" alt="02 — Recursos em ação"/>

<sub>Gravado em uma instância local de desenvolvimento, só com dados de demonstração: o nome da máquina, os endereços e as contas foram trocados por valores de demonstração, e o nome da marca está definido como XDC Keel nas Configurações. Essa instância roda no Windows, por isso os recursos que precisam de Linux (o mecanismo de firewall, o Docker, o terminal) mostram o estado vazio. A interface gravada está em inglês.</sub>

<img src="../assets/v1/flow-install-br.svg" width="100%" alt="01 — Instalação e primeiro acesso. O instalador roda no servidor; a primeira visita cria o administrador com a chave de instalação. Instalador reproduzido, acesso gravado."/>

<img src="../assets/v1/flows/installer.gif" width="100%" alt="Reprodução do instalador: o comando curl executa o install.sh, o idioma é escolhido e aparecem as etapas: preparar o sistema, obter o repositório, instalar as dependências Python, criar a conta do terminal, aplicar as otimizações seguras, iniciar o serviço e configurar a tela de status, terminando com ALL SET — DASHBOARD RUNNING, o comando do túnel SSH, o endereço a abrir e a chave de instalação."/>
<sub>O instalador roda em um servidor Linux, por isso esta parte é uma reprodução e não uma gravação de tela: o <code>docs/brand/tools/record_installer.py</code> desenha um terminal com as mensagens que o <code>scripts/install.sh</code> imprime em uma primeira instalação e se recusa a gerar o resultado se o script deixar de imprimi-las. A saída dos gerenciadores de pacotes entre as etapas fica de fora; usuário, endereço e chave de instalação são valores de demonstração.</sub>

<img src="../assets/v1/flows/first-login.gif" width="100%" alt="Primeiro acesso: a tela de instalação pede um nome de usuário, a senha duas vezes e a chave de instalação, cria o administrador e abre a visão geral."/>

<img src="../assets/v1/flow-overview-br.svg" width="100%" alt="02 — Visão geral e monitoramento. Gráficos de CPU, memória, disco e rede ao vivo, que deslizam a cada nova amostra."/>

<img src="../assets/v1/flows/overview-monitoring.gif" width="100%" alt="Visão geral: cartões de CPU, memória, disco, rede, swap e sites com gráficos ao vivo, o intervalo trocado para uma hora e, mais abaixo, os painéis de processador, memória, tráfego de rede, disco e servidor pronto."/>

<img src="../assets/v1/flow-deploy-br.svg" width="100%" alt="03 — Deploy a partir do GitHub. Cole um repositório, verifique o acesso, deixe o painel detectar a stack e escolha o acesso."/>

<img src="../assets/v1/flows/deploy-github.gif" width="100%" alt="Assistente de novo projeto: um repositório público do GitHub é colado e verificado, o painel detecta um site HTML estático, o projeto recebe um nome, o acesso por IP e porta do servidor é escolhido e as etapas de execução e revisão são mostradas. A gravação para antes de o projeto ser criado."/>

<img src="../assets/v1/flow-domains-br.svg" width="100%" alt="04 — Domínios e HTTPS. Domínios principais, certificados, os domínios já servidos no servidor e o guia do token da Cloudflare."/>

<img src="../assets/v1/flows/domains-https.gif" width="100%" alt="Domínios e SSL: as abas Neste servidor, Certificados e Domínios principais, a janela Conectar domínio principal com a Cloudflare ou outro provedor de DNS, e o guia que explica como criar o token da Cloudflare."/>

<img src="../assets/v1/flow-firewall-br.svg" width="100%" alt="05 — Firewall e Docker. Nota de proteção, superfície exposta e ações recomendadas; o Docker é instalado pelo painel."/>

<img src="../assets/v1/flows/firewall-docker.gif" width="100%" alt="Rede e firewall: nota de proteção, estado do firewall, portas públicas e conexões, depois as ações recomendadas, a superfície exposta, as origens mais ativas e os bloqueios; em seguida a página Containers oferece a instalação do Docker."/>

<img src="../assets/v1/flow-console-br.svg" width="100%" alt="06 — Terminal web e arquivos. Um terminal real e um navegador de arquivos no navegador, para administradores, registrados no log de auditoria. Capturas de tela da 0.9."/>

<table><tr>
<td width="50%"><img src="../screenshots/10-consola.jpg" width="100%" alt="Versão anterior: o terminal do servidor aberto em uma máquina virtual de teste"/></td>
<td width="50%"><img src="../screenshots/11-ficheiros.jpg" width="100%" alt="Versão anterior: o navegador de arquivos do servidor listando as pastas da raiz"/></td>
</tr></table>
<sub>O terminal e o navegador de arquivos precisam de Linux, por isso aparecem em capturas de tela feitas em uma máquina virtual de teste.</sub>

<img src="../assets/v1/flow-backups-br.svg" width="100%" alt="07 — Backups. Mecanismo de backup, tarefas automáticas e destinos: disco local, outro servidor ou a nuvem."/>

<img src="../assets/v1/flows/backups.gif" width="100%" alt="Backups: status da proteção, o mecanismo restic e rclone, tarefas automáticas, destinos, recuperação com uma chave existente, dumps de bancos de dados e o teste automático de restauração, e por fim a janela para escolher um destino local, um servidor remoto ou a nuvem."/>

<a name="tudo-o-que-gerencia"></a>
<img src="../assets/v1/sec-03-br.svg" width="100%" alt="03 — Tudo o que gerencia"/>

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

Cada área, com suas opções, limites e capturas de tela, está descrita no **[guia completo](guide.md)**: acessar um servidor sem IP público, o Cloudflare Tunnel e as permissões do token, variáveis e bancos de dados dos projetos, ASP.NET, a tela de status no monitor do servidor, os backups do painel e as configurações do `panel.env`.

| Documento | O que contém |
|---|---|
| **[Guia](guide.md)** | Cada área do painel, sua configuração e seus comandos |
| **[Arquitetura](architecture.md)** | Componentes, fluxo de requisições, dados, segurança e assinaturas, atualizações do painel, túneis e o protocolo de pareamento do [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server), com diagramas |
| **[Design system](design-system.md)** | Cor, tipografia, forma, componentes, ícones, estados e movimento, extraídos do código da interface |
| **[Requisitos de produto](prd.md)** | Problema, usuários, objetivos, recursos por área, requisitos não funcionais, métricas e roadmap |
| **[Protocolo de pareamento do Vigil](../vigil-pairing.md)** (em inglês) | O contrato entre o painel e o app [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server): oferta por QR, solicitação, confirmação de 6 dígitos, requisições assinadas e a API dos dispositivos |
| **[Changelog](../../CHANGELOG.md)** (em inglês) · **[Contribuir](CONTRIBUTING.md)** | Todas as versões desde a 0.1.0 · como propor uma melhoria |
| **[Política de segurança](SECURITY.md)** | Como relatar uma vulnerabilidade em privado, o que acontece depois e o que está no escopo |

<a name="requisitos"></a>
<img src="../assets/v1/sec-04-br.svg" width="100%" alt="04 — Requisitos"/>

| Requisito | Detalhe |
|---|---|
| **Sistema** | Um servidor Linux com **systemd** |
| **Python** | **3.11 ou superior** |
| **Acesso** | Um usuário com `sudo`, e SSH do seu computador para o servidor |
| **Validado em** | **Ubuntu Server 24.04**, em uma máquina virtual e nos testes automáticos do GitHub |
| **Preparado, ainda não validado** | Debian, Fedora, RHEL, Rocky, Alma, Arch e Alpine. Se você testar algum, conte para nós como foi |
| **Contas** | Nenhuma. O repositório é público; um token de leitura só é necessário para um espelho ou fork privado ([guia](guide.md#token-de-leitura-só-para-repositórios-privados)) |

<a name="instalar"></a>
<img src="../assets/v1/sec-05-br.svg" width="100%" alt="05 — Instalar"/>

Execute no servidor:

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh | sudo bash
```

O instalador instala as dependências, cria o ambiente Python, registra o serviço `xdc-panel`, cria a **conta Linux do terminal** (`xdcadmin`, com sudo, sem senha e sem login por SSH), aplica otimizações seguras no sistema e confirma que o painel responde. Também oferece conectar o servidor ao Tailscale, a rede privada dele: pede uma auth key, ou lê `XDC_TAILSCALE_AUTHKEY`, e `XDC_TAILSCALE=0` pula esse passo. O servidor também pode entrar depois pelo painel, fazendo login no Tailscale no navegador. Se uma atualização falhar, ele **restaura sozinho a versão anterior**. No final, ele imprime **ALL SET — DASHBOARD RUNNING** (em português, «TUDO PRONTO — DASHBOARD ATIVO») com a versão instalada, o comando de encaminhamento de porta já preenchido (usuário e IP do servidor), o endereço a abrir e a **chave de instalação**.

Opções como fixar um commit, pular as otimizações do sistema ou escolher outra porta estão nos [comandos úteis](guide.md#comandos-úteis).

<a name="primeiros-passos"></a>
<img src="../assets/v1/sec-06-br.svg" width="100%" alt="06 — Primeiros passos"/>

1. **Abra o túnel.** No seu computador, em um terminal que você deixa aberto:

   ```bash
   ssh -L 8095:127.0.0.1:8095 USUARIO@IP-DO-SERVIDOR
   ```

2. **Crie o administrador.** Abra **http://127.0.0.1:8095**, cole a chave de instalação e escolha um nome de usuário e uma senha. A chave é então apagada e a tela de instalação não aparece mais. Para ver a chave antes de criar o administrador: `sudo cat /var/lib/xdc-panel/setup-token`.
3. **Faça o tour.** O botão da bússola no topo explica cada página e janela; dentro de qualquer janela, o botão **?** explica o que você está vendo.
4. **Complete a lista.** **Servidor pronto** mostra o que ainda falta, como a verificação em duas etapas no painel, um canal de alertas testado e a chave de recuperação dos backups guardada.
5. **Publique um primeiro projeto.** **Sites e aplicações → Novo projeto**, cole um repositório do GitHub e siga o assistente (veja a gravação acima).
6. **Acesse de qualquer lugar.** Sem IP público, use o Tailscale, um link público temporário ou o Cloudflare Tunnel ([guia](guide.md#acessar-o-servidor-de-qualquer-lugar)).

Prefere abrir o painel sem o túnel? Em **Configurações → Segurança → Acesso ao painel** escolha *Acesso direto* (ele pede a sua senha). O login é sempre exigido; HTTPS e restringir o seu IP no firewall são recomendados. Ou configure uma rede privada em **Configurações → Rede privada** (Tailscale recomendado): o painel então também abre por ela, com login e verificação em duas etapas.

<a name="modelo-de-seguranca"></a>
<img src="../assets/v1/sec-07-br.svg" width="100%" alt="07 — Modelo de segurança"/>

**Ele vive no seu servidor.** O XDC Keel roda como um serviço na máquina que gerencia. Não há serviço externo nem conta para criar: o painel, seus dados (`/var/lib/xdc-panel`, modo 0700) e suas configurações (`/etc/xdc-panel/panel.env`) ficam no servidor.

**Por padrão, só abre por túnel SSH.** A porta 8095 não responde na rede até você escolher *Acesso direto* em **Configurações → Segurança**, que pede a sua senha. Com uma rede privada configurada em **Configurações → Rede privada**, o painel também abre por essa rede, com login e verificação em duas etapas, a menos que você desative isso.

**Nunca altera nada sem a sua confirmação.** Cada operação passa por uma fila auditada, qualquer ação perigosa pede confirmação e os comandos são sempre executados como listas de argumentos, nunca por meio de um shell. O log de auditoria pode ser exportado (CSV) para ser guardado fora do servidor.

| Camada | O que a protege |
|---|---|
| Login | Cookie HttpOnly, proteção CSRF, tentativas limitadas, verificação em duas etapas e funções (admin, operador, somente leitura); as sessões aparecem em uma lista e podem ser encerradas |
| Terminal | Só administradores; pede a sua senha, é auditado e fecha sozinho após 20 minutos sem digitação |
| Sites e APIs | Cada um roda com um usuário de sistema isolado; os builds nunca rodam como root |
| Segredos | Tokens, senhas SMTP e segredos 2FA são criptografados em repouso, com a chave fora do banco de dados; os valores do `.env` nunca voltam ao navegador |
| Firewall | O SSH é garantido antes de o bloqueio ser ativado, e o painel recusa regras que deixariam você sem acesso |
| Atualizações | O commit exato é recusado se faltarem as assinaturas do autor; se algo falhar depois da instalação, a versão anterior é restaurada sozinha |

Encontrou uma vulnerabilidade? Não abra uma issue pública: envie uma mensagem privada ao autor no GitHub ([@Leonwardo](https://github.com/Leonwardo)) ou siga a [política de segurança](SECURITY.md).

<a name="atualizar-e-desinstalar"></a>
<img src="../assets/v1/sec-08-br.svg" width="100%" alt="08 — Atualizar e desinstalar"/>

**Pelo painel.** O painel verifica o repositório público em segundo plano, a cada 5 minutos sem conta ou a cada 30 segundos com uma conta do GitHub conectada. Quando há commits novos, **Atualização do painel disponível** mostra a lista de mudanças. Ao aceitar, ele baixa o commit exato e confere as assinaturas, faz backup dos dados e do código do painel, substitui apenas `server/`, `web/`, `scripts/` e os arquivos de licença e documentação, testa a inicialização e reinicia. **Dados, sites, domínios, bancos de dados e configurações nunca são tocados.** Em **Configurações → Atualizações do painel** você pode escolher o canal, exigir assinaturas verificadas pelo GitHub e voltar a uma versão anterior com um clique. Uma cópia do painel é feita antes de cada atualização, e as 8 mais recentes são mantidas.

**Pelo servidor.** Executar de novo o comando de instalação faz o mesmo e mantém tudo intacto.

| Situação | Comando |
|---|---|
| Instalar ou atualizar | `curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh \| sudo bash` |
| Remover o painel, manter dados e sites | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall` |
| **Remover tudo** (o servidor volta ao estado anterior) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall --purge` |

`…/install.sh` é o endereço completo do primeiro comando. Com o painel instalado, você também pode usar o arquivo local: `sudo bash /opt/xdc-panel/scripts/install.sh --uninstall --purge`.

O `--purge` apaga o painel, seus dados, os sites e APIs que ele publicou (serviços, vhosts do Nginx, containers `xdc-*`), as contas `xdc-*` e `xdcadmin`, e as configurações de cron, sudo, SSH, Fail2ban e kernel que ele escreveu. Os pacotes (Nginx, Docker, PHP, Node…) e o firewall permanecem; para redefinir o firewall: `sudo ufw reset`.

<a name="perguntas-frequentes"></a>
<img src="../assets/v1/sec-09-br.svg" width="100%" alt="09 — Perguntas frequentes"/>

<details>
<summary><b>Meu servidor precisa de IP público?</b></summary>

Não. Um servidor atrás de um roteador ou de CGNAT pode ser acessado pelo Tailscale, por um link público temporário (sem conta, domínio nem portas abertas) ou pelo Cloudflare Tunnel com o seu próprio domínio. O painel mostra todos os endereços de cada projeto e quem consegue abri-los. Veja [Acessar o servidor de qualquer lugar](guide.md#acessar-o-servidor-de-qualquer-lugar).
</details>

<details>
<summary><b>Ele mexe nos sites e containers que já estão no meu servidor?</b></summary>

Ele lista o que já roda: aplicações Docker e os domínios servidos por Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy ou um túnel da Cloudflare. Pode conectar uma aplicação Docker Compose existente ao Git e encaminhar domínios pelo Nginx do sistema ou pelo Nginx Proxy Manager; Apache, Caddy e túneis criados fora do painel são somente leitura. As atualizações do painel nunca tocam em dados, sites, domínios, bancos de dados nem configurações.
</details>

<details>
<summary><b>E se uma atualização der errado?</b></summary>

A atualização testa a inicialização depois de instalar; se algo falhar, a versão anterior é restaurada sozinha. Você também pode voltar atrás com um clique em **Configurações → Atualizações do painel**, ou restaurar uma das cópias do painel feitas antes de cada atualização.
</details>

<details>
<summary><b>Quais distribuições são suportadas?</b></summary>

Ele é validado no Ubuntu Server 24.04. O instalador também prepara Debian, Fedora, RHEL, Rocky, Alma, Arch e Alpine, que ainda não foram validadas.
</details>

<details>
<summary><b>Em quais idiomas está a interface?</b></summary>

Inglês (padrão), português de Portugal e do Brasil, espanhol, francês e alemão. Inglês e português cobrem o painel inteiro; nos outros idiomas, o que estiver faltando aparece em inglês. Cada pessoa escolhe na tela de login ou em **Configurações → Geral**.
</details>

<details>
<summary><b>Posso rodá-lo no Windows ou no macOS?</b></summary>

Só para desenvolvimento. No Windows o painel mostra dados reais do computador, e as operações de Linux (terminal, firewall, cron…) ficam indisponíveis. Veja [Contribuir](CONTRIBUTING.md#desenvolvimento).
</details>

<details>
<summary><b>Por que os comandos ainda dizem <code>xdc-panel</code>?</b></summary>

XDC Keel é o novo nome do XDC Control. O repositório agora é `xdc-keel.server` (o endereço antigo redireciona), mas o serviço, as pastas e os comandos mantêm os nomes para que as instalações e os scripts existentes continuem funcionando.
</details>

<details>
<summary><b>É open source?</b></summary>

Não. O código é público para ler e gratuito para usar, inclusive dentro de uma empresa, sob a XDC Source-Available License 1.0; ele não pode ser modificado, revendido, redistribuído nem oferecido como serviço. Veja [Licença](#licenca).
</details>

<a name="vigil"></a>
<img src="../assets/v1/sec-10-br.svg" width="100%" alt="10 — Vigil, em desenvolvimento"/>

<a href="https://github.com/X-Delta-Core/xdc-vigil.server"><img src="../assets/v1/vigil-br.svg" width="100%" alt="Vigil — app para desktop e celular, em desenvolvimento. O app companheiro do XDC Keel: servidores sempre à vista no macOS, Windows e Android, com iOS depois, por um canal criptografado."/></a>

**[Vigil](https://github.com/X-Delta-Core/xdc-vigil.server) (em desenvolvimento)** é o app companheiro do XDC Keel: uma pequena visão de todos os servidores no desktop e um app de celular com status, alertas e ações rápidas. Em *Configurações → App Vigil* o painel primeiro oferece a instalação: um QR code baixa o app de Android da versão mais recente do Vigil no GitHub, com os downloads para Windows e macOS ao lado; o iPhone vem em uma fase posterior. Depois, um servidor só é adicionado lendo o QR code mostrado no próprio XDC Keel dele ou, para um computador sem celular, colando um código válido por 5 minutos. Os dois exigem um administrador com verificação em duas etapas, que digita a senha e o código de 6 dígitos e depois aprova o dispositivo, e cada requisição a partir daí é assinada pelo dispositivo. O Vigil só funciona pela rede privada do servidor (*Configurações → Rede privada*), na qual o celular e o computador também entram: Tailscale (recomendado), NetBird, ZeroTier, a rede local ou outra VPN. Requisições do Vigil vindas da internet pública são recusadas, mesmo quando assinadas. O painel também informa ao Vigil que tipo de máquina o servidor é, para que o app possa mostrá-lo. O lado do painel já está pronto; o app é um protótipo, ainda em desenvolvimento, e o código dele é público em [X-Delta-Core/xdc-vigil.server](https://github.com/X-Delta-Core/xdc-vigil.server). Passo a passo: [Guia → App Vigil](guide.md#app-vigil); como funciona o pareamento: [Arquitetura → Pareamento com o Vigil](architecture.md#pareamento-com-o-vigil); o protocolo completo, compartilhado pelo painel e pelo app: [docs/vigil-pairing.md](../vigil-pairing.md) (em inglês).

<a name="licenca"></a>
<img src="../assets/v1/sec-11-br.svg" width="100%" alt="11 — Licença"/>

O código é **público para qualquer pessoa ler e usar de graça**, inclusive dentro de uma empresa, sob a [XDC Source-Available License 1.0](../../LICENSE). Não é open source: ele **não pode ser modificado, revendido, redistribuído nem oferecido como serviço**, e as assinaturas do autor não podem ser removidas.

- Cada arquivo de código leva uma assinatura `XDC-SIG` e o painel as confere ao iniciar; sem elas, ele **não inicia**.
- Quer propor uma melhoria? Abra um pull request: assine o [CLA](CLA.md) uma vez (um bot pede isso no próprio PR), os testes rodam automaticamente e o PR fica pendente até o autor revisá-lo e aceitá-lo. Veja [Contribuir](CONTRIBUTING.md).
- «X Delta Core», «XDC», «XDC Keel» (antes «XDC Control») e o logotipo identificam este produto e não podem ser usados em outro.

<br/>

<img src="../assets/v1/footer-br.svg" width="100%" alt="XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>

<p align="center"><sub>© 2026 X Delta Core · autor <a href="https://github.com/Leonwardo">@Leonwardo</a> · visuais gerados por <code>build_docs_assets.py</code> e <code>build_docs_pages.py</code>, gravações por <code>record_flows.py</code> e <code>record_installer.py</code> em <code>docs/brand/tools/</code></sub></p>
