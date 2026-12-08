<p align="center"><a href="../../README.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/README.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<img src="../assets/v1/lang-br-on.svg" height="34" alt="Português (Brasil) (current)"/>&nbsp;<a href="../es/README.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/README.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/README.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-translation-en.svg" width="100%" alt="XDC Keel — painel de gerenciamento para servidores Linux, instalado no próprio servidor."/>

# XDC Keel

**Painel de gerenciamento para servidores Linux, instalado na própria máquina.** Monitore o servidor em tempo real, publique sites e aplicativos a partir do GitHub, gerencie domínios e HTTPS, bancos de dados, containers e firewall, com terminal e arquivos no navegador.

<img src="../assets/v1/flows/overview-monitoring.gif" width="100%" alt="Visão geral do XDC Keel com gráficos ao vivo (dados de demonstração)"/>

> **Novo nome:** XDC Keel é o novo nome do XDC Control. O repositório agora se chama [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server) (o endereço antigo `xdc-dash.server` redireciona para cá). O serviço (`xdc-panel`), as pastas e os comandos continuam com os mesmos nomes; as instalações existentes passam sozinhas para o novo endereço na próxima atualização.

> Este é um guia resumido. A documentação completa e de referência está em [inglês](../../README.md) e em [português de Portugal](../pt-PT/README.md).

## Instalar (um comando)

Requisitos: Linux com systemd, Python 3.11 ou superior e um usuário com `sudo`. Testado no Ubuntu Server 24.04.

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh | sudo bash
```

## Abrir o painel

Por segurança, o painel só abre por túnel SSH. No seu computador:

```bash
ssh -L 8095:127.0.0.1:8095 USER@SERVER-IP
```

Depois acesse **http://127.0.0.1:8095** e cole a chave de instalação mostrada pelo instalador.

## O que faz

- Visão geral ao vivo: CPU, memória, disco, rede e alertas.
- Sites e aplicativos (estáticos, Node.js, PHP, Python, Docker) com releases e rollback.
- Domínios, subdomínios, HTTPS e bancos de dados PostgreSQL e MariaDB.
- Firewall, Fail2ban, backups cifrados, usuários e 2FA.

## Acessar de qualquer lugar

Sem IP público? Use o Tailscale, o **link público temporário** de cada projeto, ou o **Cloudflare Tunnel** em *Domínios e SSL* (token com Zone · DNS · Edit e Account · Cloudflare Tunnel · Edit). O registro de e-mail nunca é alterado.

![Como acessar um projeto](../screenshots/13-how-to-access.jpg)

## Atualizar e remover

Atualize pelo painel ou repetindo o comando de instalação. Para remover o painel mantendo os dados:

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh | sudo bash -s -- --uninstall
```

## Variáveis .env, bancos de dados e ASP.NET

Cada projeto tem a aba **Ambiente** para o `.env` (fica só no servidor, permissões 600; os valores nunca voltam ao navegador), criação de um banco MariaDB ou PostgreSQL com conta própria e importação de `.sql`/`.sql.gz`. Projetos ASP.NET são publicados com `dotnet publish`. Detalhes no [README em inglês](../guide.md#project-configuration-databases-and-aspnet).

No cartão do domínio, **Gerenciar na Cloudflare** reúne token, segurança, cache, DNS, bloqueios, estatísticas e login por e-mail. As permissões do token estão no [README em inglês](../guide.md#managing-cloudflare-from-the-panel).

## Licença

Código público e de uso gratuito sob a [XDC Source-Available License 1.0](../../LICENSE): não pode ser modificado, revendido ou redistribuído.

© 2026 X Delta Core

<img src="../assets/v1/footer-en.svg" width="100%" alt="XDC Keel by X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
