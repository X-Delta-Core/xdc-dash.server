<p align="right"><a href="../../CONTRIBUTING.md">🇬🇧 English</a> · <b>🇵🇹 Português</b> · <a href="../pt-BR/CONTRIBUTING.md">🇧🇷 Português (BR)</a> · <a href="../es/CONTRIBUTING.md">🇪🇸 Español</a> · <a href="../fr/CONTRIBUTING.md">🇫🇷 Français</a> · <a href="../de/CONTRIBUTING.md">🇩🇪 Deutsch</a></p>

# Contribuir para o XDC Control

O código é público para qualquer pessoa o ler e usar, mas **nada entra sem a aprovação do autor**. Obrigado por quereres ajudar.

## Como funciona

1. Faz *fork* do repositório e cria o teu ramo.
2. Abre um *pull request* para `main` com uma descrição clara do que muda e porquê.
3. **Assina o CLA** (uma só vez): o bot comenta no PR e basta responder com a frase que ele indica. O texto está em [CLA.md](CLA.md).
4. Os testes correm sozinhos no GitHub e têm de passar. Localmente: `python -m unittest discover -s tests`.
5. O PR fica **pendente**: o autor (`@Leonwardo`) revê, pode pedir alterações e só ele o aceita ou recusa. Ninguém consegue fazer *push* direto para `main`.

## Condições

- Confirmas que o código é teu e aceitas o [CLA](CLA.md) e a **secção 4 da [licença](../../LICENSE)**: o X Delta Core pode usar, modificar e relicenciar a tua contribuição como parte do XDC Control. A autoria continua a ser tua.
- Não removas nem alteres as linhas `XDC-SIG` do cabeçalho dos ficheiros nem a verificação de integridade. Os ficheiros novos recebem o cabeçalho com `python scripts/sign.py`.
- Segurança: não abras issues públicas com vulnerabilidades. Escreve ao autor por mensagem privada no GitHub.
- Sem dependências novas sem discussão prévia; o painel é leve de propósito.
- Queres acrescentar um idioma? Acrescenta uma coluna à tabela em `web/i18n.js`; o que faltar fica em português.

O autor não é obrigado a aceitar nenhuma contribuição.

- Documentação: os ficheiros em inglês na raiz são a referência; as traduções vivem em `docs/<idioma>/`.
