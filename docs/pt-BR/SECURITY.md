<p align="center"><a href="../../SECURITY.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/SECURITY.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<img src="../assets/v1/lang-br-on.svg" height="34" alt="Português (Brasil) (current)"/>&nbsp;<a href="../es/SECURITY.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/SECURITY.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/SECURITY.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-security-br.svg" width="100%" alt="XDC Keel · Segurança — relate em privado. Como comunicar uma vulnerabilidade, e o que acontece depois."/>

# Política de segurança

O XDC Keel roda no servidor que gerencia, com as permissões de que precisa para alterar esse servidor: serviços, sites, firewall, bancos de dados e backups. Uma falha nele pode pesar mais do que uma falha na maioria das aplicações web, por isso os relatos são bem-vindos e levados a sério.

## Como relatar uma vulnerabilidade

**Não abra uma issue, discussion ou pull request público para uma vulnerabilidade.**

Envie um e-mail para **operations@xdeltacore.com**, ou uma mensagem privada ao autor no GitHub ([@Leonwardo](https://github.com/Leonwardo)), com:

- o que é afetado (o painel em `server/` ou `web/`, o instalador em `scripts/install.sh`, as atualizações do painel, o pareamento do Vigil do lado do painel) e a versão ou o commit;
- os passos para reproduzir, ou uma prova de conceito;
- o que um atacante ganha, e do que ele precisa antes (posição na rede, uma conta com login e a função dela, acesso ao servidor…);
- se você quer receber crédito, e com qual nome.

Use apenas servidores de teste. Não acesse dados que não são seus, não prejudique servidores de outras pessoas e nos dê um prazo razoável para corrigir o problema antes de falar dele publicamente.

## O que acontece depois

1. Você recebe uma confirmação de recebimento.
2. O relato é reproduzido e a gravidade é avaliada.
3. A correção é preparada em privado. Quando o problema está no protocolo de pareamento, ele é corrigido no XDC Keel e no [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server) ao mesmo tempo, porque os dois implementam o mesmo [contrato](../vigil-pairing.md) (em inglês).
4. Uma versão é publicada e o [CHANGELOG](../../CHANGELOG.md) (em inglês) diz o que foi corrigido. Os painéis instalados a veem em **Atualização do painel disponível**. Você recebe crédito, se quiser.

## Escopo

No escopo: o painel e a sua interface (`server/`, `web/`), o instalador e o desinstalador (`scripts/install.sh`), a atualização e o rollback do painel, a tela de status (`xdc-screen`), o pareamento do Vigil e as requisições assinadas dos dispositivos tal como implementados em `server/vigil.py`, a rede privada do servidor em `server/privatenet.py`, e tudo o que permitiria a alguém:

- fazer login, manter uma sessão ou agir sem as verificações que o painel aplica: o cookie `xdc_session` (HttpOnly, SameSite=Strict, guardado só como hash SHA-256), o cabeçalho `x-csrf-token` e a verificação de Origin em cada alteração, o limite de 10 tentativas por endereço em 15 minutos, as funções (admin, operador, somente leitura) e a verificação em duas etapas (TOTP, com códigos de recuperação de uso único guardados só como hashes);
- acessar o painel pela rede enquanto ele está configurado para só túnel SSH, ou pela rede privada depois de isso ter sido desativado;
- acessar uma rota de dispositivo do Vigil de fora da rede privada do servidor, ou fazer o painel colocar um endereço público em um código de pareamento;
- executar um comando por meio de um shell, ou escapar do usuário de sistema isolado de um site ou API;
- ler segredos que o painel guarda criptografados em repouso (tokens, senhas SMTP, segredos 2FA, selados com uma chave em `secret.key` fora do banco de dados) ou valores do `.env` que nunca voltam ao navegador;
- fazer o painel instalar outro código que não o commit exato que foi confirmado, ou pular as verificações feitas antes de uma atualização substituir qualquer coisa;
- adicionar um dispositivo Vigil, se passar por um ou mantê-lo pareado sem a senha do administrador, o 2FA e o código de 6 dígitos correspondente descritos na [arquitetura](architecture.md#pareamento-com-o-vigil).

**O Vigil e a rede privada.** As rotas do Vigil nunca ficam expostas à internet pública. O app se comunica com o painel só pela rede privada do servidor (Tailscale recomendado, NetBird, ZeroTier, a rede local ou outra VPN), o endereço em um código de pareamento é sempre privado, e as rotas dos dispositivos respondem 403 a qualquer endereço fora das faixas dessa rede, mesmo com uma assinatura válida. Por isso, uma chave de dispositivo roubada não basta por si só: o atacante também precisa estar na rede privada.

Fora do escopo: problemas que já exigem root no servidor, ataques ao GitHub, à Cloudflare ou a outros serviços com os quais o painel se comunica, e relatos de scanners automáticos sem um caso que funcione.

Sobre as linhas `XDC-SIG`: elas são uma marca de autoria que a licença proíbe remover, verificada na inicialização por `server/provenance.py`. São um SHA-256 do autor e do caminho do arquivo, não uma assinatura criptográfica, por isso sozinhas não dizem nada sobre se o código é seguro. Uma atualização do painel confia no commit exato que você confirmou no GitHub e, se você ativar isso em **Configurações → Atualizações do painel**, em uma assinatura de commit verificada pelo GitHub.

Problemas no próprio Vigil vão para o mesmo endereço; a política dele está no `SECURITY.md` do [repositório do Vigil](https://github.com/X-Delta-Core/xdc-vigil.server).

## Versões suportadas

O XDC Keel está na fase 0.x (0.9.1 hoje). As correções de segurança vão para a versão mais recente na branch `main`, para a qual todo painel instalado pode se atualizar em **Configurações → Atualizações do painel** ou executando de novo o comando de instalação. Versões mais antigas não recebem correções separadas.

<br/>

<img src="../assets/v1/footer-br.svg" width="100%" alt="XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
