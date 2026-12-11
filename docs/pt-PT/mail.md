# E-mail automático

Resumo em português de [docs/mail.md](../mail.md) (a referência, em inglês, tem o contrato da API, os registos DNS e a resolução de problemas).

O Keel envia o e-mail transacional dos teus sites (verificação de conta, recuperação de palavra-passe, notificações) a partir de um endereço como `operations@xdeltacore.com`, com fila, repetições, assinatura DKIM, lista de supressão e verificador de entregabilidade. Os sites chamam uma API HTTPS com uma chave por site; a página **Rede → E-mail** configura e acompanha tudo.

## A parte franca

Um IP de casa ou de escritório **não se torna «limpo» por software**: o fornecedor de acesso bloqueia a porta 25, não deixa definir o PTR (DNS inverso) e os intervalos dinâmicos estão em listas de spam. Por isso, por ordem de preferência:

1. **Reencaminhamento gratuito com DKIM no teu domínio (recomendado).** O correio sai dos IPs com boa reputação do serviço, assinado com `d=xdeltacore.com`. Planos gratuitos (confirma sempre no site do serviço): Brevo 300/dia, Mailjet 200/dia, Resend 100/dia, SMTP do Gmail/Workspace cerca de 500/2000 por dia.
2. **Saída fixa por um VPS pequeno e gratuito** (por exemplo Oracle Cloud Always Free) ligado ao Keel por Tailscale ou WireGuard e usado como SMTP: o IP de envio passa a ser fixo e teu. Postfix só na rede privada, a aceitar só a máquina do Keel, PTR e HELO certos, `ip4:` no SPF. Cuidado: muitas nuvens bloqueiam a porta 25 e um IP novo pode já estar numa lista negra.
3. **Entrega direta ao MX** só num servidor com IP fixo limpo, PTR teu e porta 25 aberta.

## Assistente «Envio gratuito»

*E-mail → Envio gratuito*, em cinco passos: escolher o serviço (o servidor, a porta, o TLS, o «include» SPF e o limite diário do plano ficam preenchidos), colar as credenciais (a palavra-passe fica cifrada e nunca volta a ser mostrada), publicar o DNS (chave DKIM do Keel e, se o serviço os pedir, os CNAME/TXT próprios, que o Keel verifica e cria na Cloudflare), enviar um teste com a conversa SMTP e ler a nota de entregabilidade antes de ligar o envio. Qualquer SMTP pode ser trocado mais tarde, sem código e sem mudar as chaves dos sites.

## Passos para o xdeltacore.com

1. Cria a conta no serviço escolhido (por exemplo Brevo), uma chave SMTP e autentica o domínio.
2. No Keel, assistente: escolhe o serviço, cola o utilizador e a chave, gera a chave DKIM, cola os registos que o serviço mostrar e cria tudo na Cloudflare (pré-visualização e confirmação).
3. Envia um teste para o teu Gmail; em «Mostrar original» SPF, DKIM e DMARC devem dizer PASS.
4. Cria uma chave por site (*Sites e chaves*), com remetentes permitidos e, se tiver IP fixo, os IPs permitidos. A chave só é mostrada uma vez.
5. Liga o envio e aquece devagar: dezenas de mensagens por dia, a duplicar de dois em dois dias durante 2 a 3 semanas. Depois de 2 a 4 semanas de relatórios DMARC limpos passa `p=none` a `p=quarantine`.

Segurança: ver o modelo de ameaças em [SECURITY.md](SECURITY.md).
