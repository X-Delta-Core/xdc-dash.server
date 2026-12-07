<p align="right"><a href="../../CONTRIBUTING.md">English</a> · <b>Português</b> · <a href="../pt-BR/CONTRIBUTING.md">Português (Brasil)</a> · <a href="../es/CONTRIBUTING.md">Español</a> · <a href="../fr/CONTRIBUTING.md">Français</a> · <a href="../de/CONTRIBUTING.md">Deutsch</a></p>

<img src="../assets/v1/page-contributing-pt.svg" width="100%" alt="XDC Keel · Contribuir — propor uma melhoria. Pull requests, o CLA, testes automáticos e a revisão do autor."/>

# Contribuir para o XDC Keel

O código é público para qualquer pessoa o ler e usar, mas **nada entra sem a aprovação do autor**. Obrigado por quereres ajudar.

## Como funciona

1. Faz *fork* do repositório e cria o teu ramo.
2. Abre um *pull request* para `main` com uma descrição clara do que muda e porquê.
3. **Assina o CLA** (uma só vez): o bot comenta no PR e basta responder com a frase que ele indica. O texto está em [CLA.md](CLA.md).
4. Os testes correm sozinhos no GitHub e têm de passar. Localmente: `python -m unittest discover -s tests`.
5. O PR fica **pendente**: o autor (`@Leonwardo`) revê, pode pedir alterações e só ele o aceita ou recusa. Ninguém consegue fazer *push* direto para `main`.

## Condições

- Confirmas que o código é teu e aceitas o [CLA](CLA.md) e a **secção 4 da [licença](../../LICENSE)**: o X Delta Core pode usar, modificar e relicenciar a tua contribuição como parte do XDC Keel (antes XDC Control). A autoria continua a ser tua.
- Não removas nem alteres as linhas `XDC-SIG` do cabeçalho dos ficheiros nem a verificação de integridade. Os ficheiros novos recebem o cabeçalho com `python scripts/sign.py`.
- Segurança: não abras issues públicas com vulnerabilidades. Escreve ao autor por mensagem privada no GitHub.
- Sem dependências novas sem discussão prévia; o painel é leve de propósito.
- Queres acrescentar um idioma? Acrescenta uma coluna à tabela em `web/i18n.js`; o que faltar fica em português.
- Documentação: os ficheiros em inglês na raiz são a referência; as traduções vivem em `docs/<idioma>/`.

## Desenvolvimento

```bash
git clone https://github.com/X-Delta-Core/xdc-dash.server.git && cd xdc-dash.server
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn server.app:app --port 8095
python -m unittest discover -s tests
```

Se acrescentares ficheiros de código numa contribuição, corre `python scripts/sign.py` para lhes dar a assinatura (`--check` só verifica). No Windows o painel mostra dados reais do computador; as operações de Linux (consola, firewall, cron…) ficam indisponíveis. Estrutura: `server/` (FastAPI), `web/` (HTML, CSS e JS sem build; `xdc.css` + `glass.css` são o design), `scripts/` (instalador, serviço systemd, exemplo Nginx, VM de testes, `sign.py`), `tests/`, `docs/` (traduções, o guia, imagens e gravações do README), `.github/` (CODEOWNERS e testes/CLA automáticos).

### Visuais da documentação

As imagens do README são geradas, não desenhadas à mão:

| Ferramenta | O que faz |
|---|---|
| `python docs/brand/tools/build_docs_assets.py` | Escreve os cartões SVG animados (cabeçalho, botões, títulos de secção, funcionalidades, legendas, rodapé) em `docs/assets/v1/`, em inglês e português, e valida cada um como XML |
| `python docs/brand/tools/record_flows.py [fluxo …]` | Arranca o painel localmente com uma pasta de dados temporária e uma conta de teste, grava cada fluxo com o Playwright e converte-o em GIF e MP4 em `docs/assets/v1/flows/`. O nome da máquina, o utilizador, os endereços e os emails são trocados por valores de demonstração. Precisa de `playwright` e `imageio-ffmpeg` (fora do `requirements.txt`) e do Microsoft Edge ou do Chrome |

Quando o visual mudar, sobe a `VERSION` no gerador (`v1` → `v2`) e atualiza os caminhos nos `.md`, para que nenhum browser nem a cache de imagens do GitHub mostre a versão antiga.

O autor não é obrigado a aceitar nenhuma contribuição.

<img src="../assets/v1/footer-pt.svg" width="100%" alt="XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
