<p align="center"><a href="../../CONTRIBUTING.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/CONTRIBUTING.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/CONTRIBUTING.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<img src="../assets/v1/lang-es-on.svg" height="34" alt="Español (current)"/>&nbsp;<a href="../fr/CONTRIBUTING.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/CONTRIBUTING.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-contributing2-es.svg" width="100%" alt="XDC Keel · Contribuir — propón una mejora. Pull requests, el CLA, pruebas automáticas y la revisión del autor."/>

XDC Keel (antes XDC Control) es público para que cualquiera lo lea y lo use, y las mejoras son bienvenidas. **Nada se integra sin la aprobación del autor.** Gracias por querer ayudar.

<a name="como-funciona"></a>
<img src="../assets/v1/contrib-es-01.svg" width="100%" alt="01 — Cómo funciona"/>

<img src="../assets/v1/contrib-step1-es.svg" width="100%" alt="1. Fork y rama. Haz un fork del repositorio en GitHub y crea una rama para tu cambio."/>
<img src="../assets/v1/contrib-step2-es.svg" width="100%" alt="2. Abre un pull request a main. Describe qué cambia y por qué; un tema por pull request."/>
<img src="../assets/v1/contrib-step3-es.svg" width="100%" alt="3. Firma el CLA una vez. Un bot comenta en el pull request; responde con la frase que muestra."/>
<img src="../assets/v1/contrib-step4-es.svg" width="100%" alt="4. Deja que pasen las pruebas. Se ejecutan solas en GitHub. En local: python -m unittest discover -s tests"/>
<img src="../assets/v1/contrib-step5-es.svg" width="100%" alt="5. Espera la revisión. El autor revisa, puede pedir cambios y es el único que integra. Nadie hace push directo a main."/>

El texto del CLA está en [CLA.md](CLA.md). El repositorio es [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server). El bot del CLA es la GitHub Action Contributor Assistant: comenta en tu primer pull request, respondes con «I have read the CLA and I accept its terms.» (un comentario con `recheck` vuelve a ejecutar la comprobación) y las firmas se guardan en la rama `cla-signatures`.

<a name="condiciones"></a>
<img src="../assets/v1/contrib-es-02.svg" width="100%" alt="02 — Condiciones"/>

<p>
<img src="../assets/v1/contrib-term1-es.svg" width="49%" alt="CLA y licencia: Aceptas el CLA y la sección 4 de la licencia; la autoría de tu trabajo sigue siendo tuya."/>
<img src="../assets/v1/contrib-term2-es.svg" width="49%" alt="Líneas XDC-SIG: Nunca las quites ni cambies. Los archivos nuevos reciben la línea con python scripts/sign.py."/>
</p>
<p>
<img src="../assets/v1/contrib-term3-es.svg" width="49%" alt="Fallos de seguridad: Nada de issues públicas para vulnerabilidades: envía un mensaje privado al autor."/>
<img src="../assets/v1/contrib-term4-es.svg" width="49%" alt="Sin dependencias nuevas: No sin hablarlo antes: el panel es ligero a propósito."/>
</p>
<p>
<img src="../assets/v1/contrib-term5-es.svg" width="49%" alt="Idiomas: Añade una columna en web/i18n.js; lo que falte se muestra en portugués."/>
<img src="../assets/v1/contrib-term6-es.svg" width="49%" alt="Documentación: El inglés en la raíz del repositorio es la referencia; las traducciones van en docs/<idioma>/."/>
</p>

| Regla | En detalle |
|---|---|
| **CLA y licencia** | Confirmas que el código es tuyo y aceptas el [CLA](CLA.md) y la **sección 4 de la [licencia](../../LICENSE)**: X Delta Core puede usar, modificar y relicenciar tu contribución como parte de XDC Keel. La autoría sigue siendo tuya. |
| **XDC-SIG** | Cada archivo de código en `server/`, `web/` y `scripts/` lleva una línea `XDC-SIG` en sus primeras líneas, y el panel las comprueba al arrancar. `python scripts/sign.py` la añade a los archivos nuevos; `--check` solo verifica. |
| **Seguridad** | Las vulnerabilidades se envían al autor por mensaje privado en GitHub ([@Leonwardo](https://github.com/Leonwardo)), nunca en una issue pública. |
| **Dependencias** | El panel depende de cinco paquetes (`fastapi`, `uvicorn`, `psutil`, `httpx`, `cryptography`). Uno nuevo requiere hablarlo antes. |
| **Idiomas** | El texto de origen del panel es portugués. `web/i18n.js` contiene la tabla de traducciones (una columna para portugués, inglés, español, francés y alemán); `web/lang-en.js` es el diccionario completo de inglés, y el portugués de Brasil se deriva por reglas (`web/i18n-br.js`) más las frases de `web/lang-br.js`. Español, francés y alemán recurren al inglés en lo que falta en su columna, y todo recurre al portugués cuando no hay traducción. |
| **Documentación** | Los archivos de la raíz están en inglés; las traducciones viven en `docs/pt-PT/`, `docs/pt-BR/`, `docs/es/`, `docs/fr/` y `docs/de/`. |

<a name="desarrollo"></a>
<img src="../assets/v1/contrib-es-03.svg" width="100%" alt="03 — Desarrollo"/>

```bash
git clone https://github.com/X-Delta-Core/xdc-keel.server.git && cd xdc-keel.server
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn server.app:app --port 8095
python -m unittest discover -s tests
```

Se requiere Python 3.11 o superior (GitHub ejecuta las pruebas en la 3.12). En Windows el panel muestra datos reales del equipo; las operaciones de Linux (consola, cortafuegos, cron…) no están disponibles. Cómo encajan las piezas está en [Arquitectura](architecture.md); el aspecto de la interfaz, en el [Design system](design-system.md).

| Carpeta | Qué contiene |
|---|---|
| `server/` | La aplicación FastAPI, un módulo por área |
| `web/` | HTML, CSS y JavaScript sin paso de compilación; `xdc.css`, `glass.css` y `apple.css` son el diseño, `i18n.js` los idiomas |
| `scripts/` | Instalador, unidad systemd, ejemplo de Nginx, el script de la pantalla de monitor (`xdc-screen`), VM de pruebas y `sign.py` |
| `tests/` | Pruebas `unittest`, ejecutadas en cada pull request y en cada push a `main`, junto con `python scripts/sign.py --check` y una comprobación de sintaxis del instalador y de la pantalla de monitor |
| `docs/` | Traducciones, guía, arquitectura, design system, requisitos de producto, hoja de ruta, el contrato de emparejamiento de Vigil, imágenes y grabaciones, y los generadores en `docs/brand/tools/` |
| `.github/` | `CODEOWNERS` y los flujos automáticos de pruebas y CLA |

<a name="visuales"></a>
<img src="../assets/v1/contrib-es-04.svg" width="100%" alt="04 — Visuales de la documentación"/>

Las imágenes de la documentación se generan, no se dibujan a mano. Las herramientas necesitan `playwright` e `imageio-ffmpeg` (fuera de `requirements.txt`) y Microsoft Edge o Chrome.

| Herramienta | Qué hace |
|---|---|
| `python docs/brand/tools/build_docs_assets.py` | Tarjetas del README: cabecera, botones, títulos de sección, funciones, leyendas, Vigil y pie, en inglés y portugués |
| `python docs/brand/tools/build_docs_pages.py` | Botones de idioma, línea de tiempo y tarjetas de versión del CHANGELOG, CONTRIBUTING en seis idiomas, design system, diagramas de arquitectura y el roadmap de los requisitos de producto |
| `python docs/brand/tools/record_flows.py [flow …]` | Arranca el panel en local con una carpeta de datos temporal y una cuenta de prueba, graba cada flujo con Playwright y lo convierte en GIF. El nombre de la máquina, el usuario, las direcciones y los correos se sustituyen por valores de demostración |
| `python docs/brand/tools/record_installer.py` | Reproduce una primera instalación en un terminal dibujado con los mensajes que escribe `scripts/install.sh`; se detiene con un error si el script deja de escribir alguno |

Cada SVG se valida como XML antes de escribirse, y todo va a `docs/assets/v1/`. Cuando cambie el aspecto, sube `VERSION` en los generadores (`v1` → `v2`) y actualiza las rutas de los `.md`, para que ningún navegador ni la caché de imágenes de GitHub muestre la versión antigua.

El autor no está obligado a aceptar ninguna contribución.

<br/>

<img src="../assets/v1/footer-es.svg" width="100%" alt="XDC Keel, de X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
