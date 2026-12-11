<p align="center"><a href="../../CONTRIBUTING.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<img src="../assets/v1/lang-pt-on.svg" height="34" alt="Português (current)"/>&nbsp;<a href="../pt-BR/CONTRIBUTING.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<a href="../es/CONTRIBUTING.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/CONTRIBUTING.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/CONTRIBUTING.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../../docs/assets/v1/page-contributing2-pt.svg" width="100%" alt="XDC Keel · Contribuir — propor uma melhoria. Pull requests, o CLA, testes automáticos e a revisão do autor."/>

O XDC Keel (antes XDC Control) é público para qualquer pessoa ler e usar, e as melhorias são bem-vindas. **Nada entra sem a aprovação do autor.** Obrigado por quereres ajudar.

<a name="como-funciona"></a>
<img src="../../docs/assets/v1/contrib-pt-01.svg" width="100%" alt="01 — Como funciona"/>

<img src="../../docs/assets/v1/contrib-step1-pt.svg" width="100%" alt="1. Fork e branch. Faz fork do repositório no GitHub e cria uma branch para a tua alteração."/>
<img src="../../docs/assets/v1/contrib-step2-pt.svg" width="100%" alt="2. Abre um pull request para a main. Descreve o que muda e porquê; um assunto por pull request."/>
<img src="../../docs/assets/v1/contrib-step3-pt.svg" width="100%" alt="3. Assina o CLA uma vez. Um bot comenta no pull request; respondes com a frase que ele mostra."/>
<img src="../../docs/assets/v1/contrib-step4-pt.svg" width="100%" alt="4. Deixa os testes passar. Correm sozinhos no GitHub. Localmente: python -m unittest discover -s tests"/>
<img src="../../docs/assets/v1/contrib-step5-pt.svg" width="100%" alt="5. Espera pela revisão. O autor revê, pode pedir alterações e é o único que aceita. Ninguém faz push direto para a main."/>

O texto do CLA está em [CLA.md](CLA.md). O repositório é [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server). O bot do CLA é a GitHub Action Contributor Assistant: comenta no teu primeiro pull request, respondes com «I have read the CLA and I accept its terms.» (um comentário com `recheck` volta a correr a verificação) e as assinaturas ficam no ramo `cla-signatures`.

<a name="condicoes"></a>
<img src="../../docs/assets/v1/contrib-pt-02.svg" width="100%" alt="02 — Condições"/>

<p>
<img src="../../docs/assets/v1/contrib-term1-pt.svg" width="49%" alt="CLA e licença: Aceitas o CLA e a secção 4 da licença; a autoria do teu trabalho continua tua."/>
<img src="../../docs/assets/v1/contrib-term2-pt.svg" width="49%" alt="Linhas XDC-SIG: Nunca as removas nem alteres. Ficheiros novos recebem a linha com python scripts/sign.py."/>
</p>
<p>
<img src="../../docs/assets/v1/contrib-term3-pt.svg" width="49%" alt="Falhas de segurança: Nada de issues públicas para vulnerabilidades: envia uma mensagem privada ao autor."/>
<img src="../../docs/assets/v1/contrib-term4-pt.svg" width="49%" alt="Sem dependências novas: Não sem falar primeiro: o painel é leve de propósito."/>
</p>
<p>
<img src="../../docs/assets/v1/contrib-term5-pt.svg" width="49%" alt="Idiomas: Acrescenta uma coluna em web/i18n.js; o que faltar fica em português."/>
<img src="../../docs/assets/v1/contrib-term6-pt.svg" width="49%" alt="Documentação: O inglês na raiz do repositório é a referência; as traduções vão em docs/<idioma>/."/>
</p>

| Regra | Em detalhe |
|---|---|
| **CLA e licença** | Confirmas que o código é teu e aceitas o [CLA](CLA.md) e a **secção 4 da [licença](../../LICENSE)**: o X Delta Core pode usar, modificar e relicenciar a tua contribuição como parte do XDC Keel. A autoria continua a ser tua. |
| **XDC-SIG** | Cada ficheiro de código em `server/`, `web/` e `scripts/` tem uma linha `XDC-SIG` nas primeiras linhas, e o painel verifica-as ao arrancar. `python scripts/sign.py` acrescenta-a aos ficheiros novos; `--check` só verifica. |
| **Segurança** | As vulnerabilidades vão para o autor numa mensagem privada no GitHub ([@Leonwardo](https://github.com/Leonwardo)), nunca numa issue pública. |
| **Dependências** | O painel depende de cinco pacotes (`fastapi`, `uvicorn`, `psutil`, `httpx`, `cryptography`). Um novo precisa de ser discutido antes. |
| **Idiomas** | O texto de origem do painel é português. `web/i18n.js` tem a tabela de traduções (uma coluna para português, inglês, espanhol, francês e alemão); `web/lang-en.js` é o dicionário completo de inglês, e o português do Brasil deriva-se por regras (`web/i18n-br.js`) mais as frases de `web/lang-br.js`. O espanhol, o francês e o alemão recorrem ao inglês no que falta na sua coluna, e tudo recorre ao português quando não há tradução. |
| **Documentação** | Os ficheiros da raiz estão em inglês; as traduções vivem em `docs/pt-PT/`, `docs/pt-BR/`, `docs/es/`, `docs/fr/` e `docs/de/`. |

<a name="desenvolvimento"></a>
<img src="../../docs/assets/v1/contrib-pt-03.svg" width="100%" alt="03 — Desenvolvimento"/>

```bash
git clone https://github.com/X-Delta-Core/xdc-keel.server.git && cd xdc-keel.server
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn server.app:app --port 8095
python -m unittest discover -s tests
```

É preciso Python 3.11 ou mais recente (o GitHub corre os testes na 3.12). Em Windows o painel mostra dados reais do computador; as operações de Linux (consola, firewall, cron…) ficam indisponíveis. Como as peças encaixam está em [Arquitetura](arquitetura.md); o aspeto da interface está no [Design system](design-system.md).

| Pasta | O que tem |
|---|---|
| `server/` | A aplicação FastAPI, um módulo por área |
| `web/` | HTML, CSS e JavaScript sem passo de build; `xdc.css`, `glass.css` e `apple.css` são o design, `i18n.js` os idiomas |
| `scripts/` | Instalador, unidade systemd, exemplo Nginx, o script do ecrã de monitor (`xdc-screen`), VM de teste e `sign.py` |
| `tests/` | Testes `unittest`, corridos em cada pull request e em cada push para `main`, juntamente com `python scripts/sign.py --check` e uma verificação de sintaxe do instalador e do ecrã de monitor |
| `docs/` | Traduções, guia, arquitetura, design system, requisitos de produto, roadmap, o contrato de emparelhamento da Vigil, imagens e gravações, e os geradores em `docs/brand/tools/` |
| `.github/` | `CODEOWNERS` e os fluxos automáticos de testes e CLA |

<a name="visuais-da-documentacao"></a>
<img src="../../docs/assets/v1/contrib-pt-04.svg" width="100%" alt="04 — Visuais da documentação"/>

As imagens da documentação são geradas, não desenhadas à mão. As ferramentas precisam de `playwright` e `imageio-ffmpeg` (fora do `requirements.txt`) e do Microsoft Edge ou do Chrome.

| Ferramenta | O que faz |
|---|---|
| `python docs/brand/tools/build_docs_assets.py` | Cartões do README: cabeçalho, botões, títulos de secção, funcionalidades, legendas, Vigil e rodapé, em inglês e português |
| `python docs/brand/tools/build_docs_pages.py` | Botões de idioma, linha do tempo e cartões de versão do CHANGELOG, CONTRIBUTING em seis idiomas, design system, diagramas de arquitetura e roadmap dos requisitos de produto |
| `python docs/brand/tools/record_flows.py [flow …]` | Arranca o painel localmente com uma pasta de dados temporária e uma conta de teste, grava cada fluxo com o Playwright e converte-o em GIF. O nome da máquina, o utilizador, os endereços e os emails são trocados por valores de demonstração |
| `python docs/brand/tools/record_installer.py` | Reproduz uma primeira instalação num terminal desenhado, com as mensagens que o `scripts/install.sh` escreve; para com um erro se o script deixar de escrever alguma delas |

Cada SVG é validado como XML antes de ser escrito, e tudo vai para `docs/assets/v1/`. Quando o visual mudar, sobe `VERSION` nos geradores (`v1` → `v2`) e atualiza os caminhos nos `.md`, para que nenhum browser nem a cache de imagens do GitHub mostre a versão antiga.

O autor não é obrigado a aceitar nenhuma contribuição.

<br/>

<img src="../../docs/assets/v1/footer-pt.svg" width="100%" alt="XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
