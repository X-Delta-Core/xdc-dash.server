<p align="center"><a href="../../CONTRIBUTING.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/CONTRIBUTING.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<img src="../assets/v1/lang-br-on.svg" height="34" alt="Português (Brasil) (current)"/>&nbsp;<a href="../es/CONTRIBUTING.md"><img src="../assets/v1/lang-es-off.svg" height="34" alt="Español"/></a>&nbsp;<a href="../fr/CONTRIBUTING.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/CONTRIBUTING.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../../docs/assets/v1/page-contributing2-br.svg" width="100%" alt="XDC Keel · Contribuir — proponha uma melhoria. Pull requests, o CLA, testes automáticos e a revisão do autor."/>

O XDC Keel (antes XDC Control) é público para qualquer pessoa ler e usar, e melhorias são bem-vindas. **Nada entra sem a aprovação do autor.** Obrigado por querer ajudar.

<a name="como-funciona"></a>
<img src="../../docs/assets/v1/contrib-br-01.svg" width="100%" alt="01 — Como funciona"/>

<img src="../../docs/assets/v1/contrib-step1-br.svg" width="100%" alt="1. Fork e branch. Faça um fork do repositório no GitHub e crie uma branch para a sua mudança."/>
<img src="../../docs/assets/v1/contrib-step2-br.svg" width="100%" alt="2. Abra um pull request para a main. Descreva o que muda e por quê; um assunto por pull request."/>
<img src="../../docs/assets/v1/contrib-step3-br.svg" width="100%" alt="3. Assine o CLA uma vez. Um bot comenta no pull request; responda com a frase que ele mostra."/>
<img src="../../docs/assets/v1/contrib-step4-br.svg" width="100%" alt="4. Deixe os testes passarem. Eles rodam sozinhos no GitHub. Localmente: python -m unittest discover -s tests"/>
<img src="../../docs/assets/v1/contrib-step5-br.svg" width="100%" alt="5. Aguarde a revisão. O autor revisa, pode pedir mudanças e é o único que aceita. Ninguém faz push direto para a main."/>

O texto do CLA está em [CLA.md](../../CLA.md) (em inglês). O repositório é [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server).

<a name="condicoes"></a>
<img src="../../docs/assets/v1/contrib-br-02.svg" width="100%" alt="02 — Condições"/>

<p>
<img src="../../docs/assets/v1/contrib-term1-br.svg" width="49%" alt="CLA e licença: Você aceita o CLA e a seção 4 da licença; a autoria do seu trabalho continua sua."/>
<img src="../../docs/assets/v1/contrib-term2-br.svg" width="49%" alt="Linhas XDC-SIG: Nunca as remova nem altere. Arquivos novos recebem a linha com python scripts/sign.py."/>
</p>
<p>
<img src="../../docs/assets/v1/contrib-term3-br.svg" width="49%" alt="Falhas de segurança: Nada de issues públicas para vulnerabilidades: envie uma mensagem privada ao autor."/>
<img src="../../docs/assets/v1/contrib-term4-br.svg" width="49%" alt="Sem dependências novas: Não sem conversar antes: o painel é leve de propósito."/>
</p>
<p>
<img src="../../docs/assets/v1/contrib-term5-br.svg" width="49%" alt="Idiomas: Adicione uma coluna em web/i18n.js; o que faltar aparece em português."/>
<img src="../../docs/assets/v1/contrib-term6-br.svg" width="49%" alt="Documentação: O inglês na raiz do repositório é a referência; as traduções ficam em docs/<idioma>/."/>
</p>

| Regra | Em detalhe |
|---|---|
| **CLA e licença** | Você confirma que o código é seu e aceita o [CLA](../../CLA.md) e a **seção 4 da [licença](../../LICENSE)**: a X Delta Core pode usar, modificar e relicenciar sua contribuição como parte do XDC Keel. A autoria continua sendo sua. |
| **XDC-SIG** | Todo arquivo de código em `server/`, `web/` e `scripts/` tem uma linha `XDC-SIG` nas primeiras linhas, e o painel as verifica ao iniciar. `python scripts/sign.py` adiciona a linha aos arquivos novos; `--check` só verifica. |
| **Segurança** | Vulnerabilidades vão para o autor em mensagem privada no GitHub ([@Leonwardo](https://github.com/Leonwardo)), nunca em uma issue pública. |
| **Dependências** | O painel depende de cinco pacotes (`fastapi`, `uvicorn`, `psutil`, `httpx`, `cryptography`). Um novo precisa ser discutido antes. |
| **Idiomas** | `web/i18n.js` guarda a tabela de traduções; inglês e português do Brasil também têm `web/lang-en.js` e `web/lang-br.js`. |
| **Documentação** | Os arquivos da raiz estão em inglês; as traduções ficam em `docs/pt-PT/`, `docs/pt-BR/`, `docs/es/`, `docs/fr/` e `docs/de/`. |

<a name="desenvolvimento"></a>
<img src="../../docs/assets/v1/contrib-br-03.svg" width="100%" alt="03 — Desenvolvimento"/>

```bash
git clone https://github.com/X-Delta-Core/xdc-keel.server.git && cd xdc-keel.server
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn server.app:app --port 8095
python -m unittest discover -s tests
```

No Windows o painel mostra dados reais do computador; as operações de Linux (terminal, firewall, cron…) ficam indisponíveis. Como as peças se encaixam está em [Architecture](../../docs/architecture.md) (em inglês); o visual da interface está no [Design system](../../docs/design-system.md).

| Pasta | O que contém |
|---|---|
| `server/` | A aplicação FastAPI, um módulo por área |
| `web/` | HTML, CSS e JavaScript sem etapa de build; `xdc.css`, `glass.css` e `apple.css` são o design, `i18n.js` os idiomas |
| `scripts/` | Instalador, unidade systemd, exemplo de Nginx, VM de teste e `sign.py` |
| `tests/` | Testes `unittest`, executados em cada pull request |
| `docs/` | Traduções, guia, arquitetura, design system, requisitos de produto, imagens e gravações |
| `.github/` | `CODEOWNERS` e os fluxos automáticos de testes e CLA |

<a name="visuais-da-documentacao"></a>
<img src="../../docs/assets/v1/contrib-br-04.svg" width="100%" alt="04 — Visuais da documentação"/>

As imagens da documentação são geradas, não desenhadas à mão. As ferramentas precisam de `playwright` e `imageio-ffmpeg` (fora do `requirements.txt`) e do Microsoft Edge ou do Chrome.

| Ferramenta | O que faz |
|---|---|
| `python docs/brand/tools/build_docs_assets.py` | Cartões do README: cabeçalho, botões, títulos de seção, funcionalidades, legendas, Vigil e rodapé, em inglês e português |
| `python docs/brand/tools/build_docs_pages.py` | Botões de idioma, linha do tempo e cartões de versão do CHANGELOG, CONTRIBUTING em seis idiomas, design system, diagramas de arquitetura e roadmap dos requisitos de produto |
| `python docs/brand/tools/record_flows.py [flow …]` | Inicia o painel localmente com uma pasta de dados temporária e uma conta de teste, grava cada fluxo com o Playwright e converte em GIF. Nome da máquina, usuário, endereços e e-mails são trocados por valores de demonstração |
| `python docs/brand/tools/record_installer.py` | Reproduz uma primeira instalação em um terminal desenhado, com as mensagens que o `scripts/install.sh` imprime; para com erro se o script deixar de imprimir alguma delas |

Cada SVG é validado como XML antes de ser gravado, e tudo vai para `docs/assets/v1/`. Quando o visual mudar, aumente `VERSION` nos geradores (`v1` → `v2`) e atualize os caminhos nos `.md`, para que nenhum navegador nem o cache de imagens do GitHub mostre a versão antiga.

O autor não é obrigado a aceitar nenhuma contribuição.

<br/>

<img src="../../docs/assets/v1/footer-pt.svg" width="100%" alt="XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
