<p align="center"><a href="../../SECURITY.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<img src="../assets/v1/lang-pt-on.svg" height="34" alt="Português (current)"/>&nbsp;<a href="../pt-BR/SECURITY.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/SECURITY.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/SECURITY.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/SECURITY.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-security-pt.svg" width="100%" alt="XDC Keel · Segurança — reporta em privado. Como comunicar uma vulnerabilidade, e o que acontece a seguir."/>

# Política de segurança

O XDC Keel corre no servidor que gere, com os direitos de que precisa para o alterar: serviços, sites, firewall, bases de dados e cópias de segurança. Uma falha nele pode pesar mais do que na maioria das aplicações web, por isso os relatos são bem-vindos e levados a sério.

## Comunicar uma vulnerabilidade

**Não abras uma issue, discussão ou pull request público para uma vulnerabilidade.**

Envia um e-mail para **operations@xdeltacore.com**, ou uma mensagem privada ao autor no GitHub ([@Leonwardo](https://github.com/Leonwardo)), com:

- o que é afetado (o painel em `server/` ou `web/`, o instalador em `scripts/install.sh`, as atualizações do painel, o emparelhamento do Vigil do lado do painel) e a versão ou o commit;
- os passos para o reproduzir, ou uma prova de conceito;
- o que um atacante ganha, e do que precisa antes (posição na rede, uma conta com sessão iniciada e a sua função, acesso ao servidor…);
- se queres ser creditado, e com que nome.

Usa só servidores de teste. Não acedas a dados que não são teus, não degrades servidores de outras pessoas e dá-nos um prazo razoável para corrigir o problema antes de falares dele publicamente.

## O que acontece a seguir

1. Recebes uma confirmação de receção.
2. O relato é reproduzido e a gravidade avaliada.
3. A correção é preparada em privado. Quando o problema está no protocolo de emparelhamento, é corrigido no XDC Keel e no [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server) ao mesmo tempo, porque os dois implementam o mesmo [contrato](../vigil-pairing.md) (em inglês).
4. É publicada uma versão e o [CHANGELOG](CHANGELOG.md) diz o que foi corrigido. Os painéis instalados veem-na em **Atualização do painel disponível**. És creditado se quiseres.

## Âmbito

Dentro do âmbito: o painel e a interface (`server/`, `web/`), o instalador e desinstalador (`scripts/install.sh`), a atualização do painel e a reposição de versões, o ecrã de estado (`xdc-screen`), o emparelhamento do Vigil e os pedidos assinados dos dispositivos tal como implementados em `server/vigil.py`, a rede privada do servidor em `server/privatenet.py`, e tudo o que permita a alguém:

- entrar, manter uma sessão ou agir sem as verificações que o painel aplica: o cookie `xdc_session` (HttpOnly, SameSite=Strict, guardado só como hash SHA-256), o cabeçalho `x-csrf-token` e a verificação da origem em cada alteração, o limite de 10 tentativas por endereço em 15 minutos, as funções (admin, operador, só leitura) e a verificação em dois passos (TOTP, com códigos de recuperação de uso único guardados só como hash);
- chegar ao painel pela rede quando está configurado só para túnel SSH, ou pela rede privada depois de essa opção ter sido desligada;
- chegar a uma rota de dispositivo do Vigil de fora da rede privada do servidor, ou levar o painel a pôr um endereço público num código de emparelhamento;
- correr um comando através de uma shell, ou sair do utilizador de sistema isolado de um site ou API;
- ler segredos que o painel guarda cifrados em repouso (tokens, palavras-passe SMTP, segredos 2FA, selados com uma chave em `secret.key` fora da base de dados) ou valores do `.env`, que nunca voltam ao navegador;
- levar o painel a instalar código que não seja o commit exato que foi confirmado, ou saltar as verificações feitas antes de uma atualização substituir alguma coisa;
- adicionar um dispositivo Vigil, agir como um ou mantê-lo emparelhado sem a palavra-passe do administrador, o 2FA e o código de 6 dígitos coincidente descritos na [arquitetura](arquitetura.md#emparelhamento-com-o-vigil).

**O Vigil e a rede privada.** As rotas do Vigil nunca ficam expostas à internet pública. A app só fala com o painel pela rede privada do servidor (Tailscale recomendado, NetBird, ZeroTier, a rede local ou outra VPN), o endereço num código de emparelhamento é sempre privado, e as rotas dos dispositivos respondem 403 a qualquer endereço fora das gamas dessa rede, mesmo com uma assinatura válida. Por isso, uma chave de dispositivo roubada não chega sozinha: o atacante também tem de estar na rede privada.

Fora do âmbito: problemas que já exigem root no servidor, ataques ao GitHub, à Cloudflare ou a outros serviços com que o painel fala, e relatos de scanners automáticos sem um caso que funcione.

Sobre as linhas `XDC-SIG`: são uma marca de autoria que a licença proíbe remover, conferida no arranque pelo `server/provenance.py`. São um SHA-256 do autor e do caminho do ficheiro, não uma assinatura criptográfica, por isso sozinhas não dizem nada sobre se o código é seguro. Uma atualização do painel confia no commit exato que confirmaste no GitHub e, se o ligares em **Definições → Atualizações do painel**, numa assinatura de commit verificada pelo GitHub.

Problemas no próprio Vigil vão para o mesmo endereço; a política dele está no `SECURITY.md` do [repositório do Vigil](https://github.com/X-Delta-Core/xdc-vigil.server).

## Versões suportadas

O XDC Keel está na fase 0.x (hoje a 0.9.2). As correções de segurança vão para a versão mais recente no ramo `main`, para a qual qualquer painel instalado se pode atualizar em **Definições → Atualizações do painel** ou correndo outra vez o comando de instalação. As versões anteriores não recebem correções à parte.

<br/>

<img src="../assets/v1/footer-pt.svg" width="100%" alt="XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
