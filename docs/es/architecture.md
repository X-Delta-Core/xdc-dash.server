<p align="center"><a href="../architecture.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/arquitetura.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/architecture.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<img src="../assets/v1/lang-es-on.svg" height="34" alt="Español (current)"/>&nbsp;<a href="../fr/architecture.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/architecture.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-arch-es.svg" width="100%" alt="XDC Keel · Arquitectura — cómo está construido. Componentes, peticiones, datos, seguridad, actualizaciones, Vigil."/>

Cómo está montado XDC Keel, tal como lo hace hoy el código de `server/` y `web/`. Las rutas y los números de línea apuntan al código para que cada afirmación se pueda comprobar. Para saber para qué sirve el producto, consulta los [requisitos de producto](prd.md); para su aspecto, el [design system](design-system.md); para el protocolo de la app Vigil, [vigil-pairing.md](../vigil-pairing.md) (en inglés).

<a name="vision-general"></a>
<img src="../assets/v1/arch-es-01.svg" width="100%" alt="01 — Visión general"/>

<img src="../assets/v1/arch-overview-es.svg" width="100%" alt="Visión general del sistema: el navegador de tu ordenador llega al servicio xdc-panel del servidor Linux por un túnel SSH por defecto, por acceso directo cuando está activado, o por Cloudflare Access. Dentro, el middleware, los routers, una cola de trabajos auditada y system.run controlan Nginx, Docker, systemd, el cortafuegos, las bases de datos, las copias de seguridad y cloudflared. Los datos viven en /var/lib/xdc-panel y /etc/xdc-panel; GitHub aporta el código, los despliegues y las actualizaciones; xdc-screen muestra el estado en el monitor del servidor."/>

XDC Keel es **un único proceso Python en el servidor que gestiona**: el servicio systemd `xdc-panel` ejecuta `uvicorn server.app:app` (FastAPI) desde `/opt/xdc-panel`, con `--no-proxy-headers` y `--limit-concurrency 128`. No hay servicio externo, ni agente en otras máquinas, ni cuenta que crear.

| Pieza | Dónde | Qué es |
|---|---|---|
| Servicio | `/etc/systemd/system/xdc-panel.service` (a partir de `scripts/xdc-panel.service`) | Se ejecuta como root, con `CPUQuota=60%`, `MemoryMax=768M`, `PrivateTmp` y `ProtectHome` |
| Código | `/opt/xdc-panel` | `server/`, `web/`, `scripts/`, un entorno virtual en `.venv` y `.xdc-commit` con el commit instalado |
| Datos | `/var/lib/xdc-panel` (modo 0700) | Bases de datos, clave de cifrado, copias de seguridad del propio panel |
| Ajustes | `/etc/xdc-panel/panel.env` | Puerto, dirección de escucha, origen, idioma, cuenta de la consola |
| Interfaz | `web/`, servida por el mismo proceso | HTML, CSS y JavaScript sin paso de compilación |
| Pantalla del monitor | `scripts/xdc-screen`, `server/screen.py` | Un navegador en modo quiosco en el propio monitor del servidor, alimentado desde `127.0.0.1:8096` |

Python 3.11 o superior; cinco dependencias (`requirements.txt`): `fastapi`, `uvicorn`, `psutil`, `httpx` y `cryptography`. Versión `0.9.2` (`server/app.py:29`), expuesta en `/api/health`.

<a name="componentes"></a>
<img src="../assets/v1/arch-es-02.svg" width="100%" alt="02 — Componentes"/>

**`server/`**, un módulo por área:

| Área | Módulos |
|---|---|
| Aplicación y enrutamiento | `app.py` (aplicación, middleware, inicio de sesión, cola de trabajos, stream, auditoría, registro de routers), `features.py`, `panel.py` (ajustes del panel, marca, modo de acceso, actualizaciones), `explain.py` (errores en lenguaje claro), `readiness.py` (lista de comprobación de servidor listo), `statusstrip.py`, `compat.py`, `discovery.py` (descubrimiento de solo lectura de lo que ya se ejecuta), `bootstrap.py`, `reset.py` |
| Cuentas | `accounts.py` (roles `admin`, `operator`, `viewer`; TOTP según el RFC 6238; códigos de recuperación con hash), `cfaccess.py` (inicio de sesión con Cloudflare Access), `githublink.py` (device flow de GitHub) |
| Almacenamiento | `store.py` (SQLite en modo WAL), `vault.py` (cifrado de secretos), `snapshots.py` (instantáneas de los datos del panel) |
| Operaciones | `ops.py` (mantenimiento y limpieza), `schedules.py` (tareas programadas por proyecto) |
| Monitorización | `system.py` (lecturas del host y `run()`), `appmetrics.py`, `hardware.py` (hardware, temperaturas, optimización), `netquality.py`, `healthmonitor.py`, `visitstats.py`, `siteanalytics.py`, `alerts.py` (correo, Telegram, webhooks firmados), `heartbeat.py` |
| Sitios y apps | `deploy.py` (despliegues por versiones con reversión), `gitops.py` (GitHub, detección de actualizaciones, autoactualización del panel), `stack.py`, `staging.py`, `deployhistory.py`, `envfile.py`, `adopt.py`, `runtimes.py`, `links.py`, `favicons.py`, `previews.py`, `offline.py`, `siteaudit.py`, `htaccess.py`, `apis.py` (gateway de APIs protegido por claves) |
| Dominios y red | `zones.py`, `nginx.py`, `routing.py`, `proxyscan.py`, `cfmanage.py`, `cfsecurity.py`, `tunnel.py`, `privateaccess.py`, `localdns.py`, `fwaccess.py` (UFW), `firewalld.py`, `netsec.py` (conexiones, Fail2ban), `turn.py` (servidor TURN para videollamadas) |
| Contenedores | `containers.py`, `catalog.py` |
| Bases de datos | `dbexplorer.py`, `dbhub.py`, `dbusers.py`, `projectdb.py`, `dbproject.py`, `pgserver.py`, `pgmigrate.py` (MariaDB → PostgreSQL) |
| Copias de seguridad | `backups.py` (volcados de bases de datos), `backupsets.py` (restic), `backupconnect.py` (remotos de rclone), `restoretest.py` (prueba de restauración mensual) |
| Consola | `terminal.py` (un PTY real; entrada y cambio de tamaño por HTTP), `files.py` |
| Vigil | `vigil.py` (emparejamiento por QR, la API de dispositivos firmada y las descargas de la app, ver abajo), `machine.py` (tipo de máquina que se muestra en Vigil) |
| Red privada | `privatenet.py` (Tailscale, NetBird, ZeroTier, la red local u otra VPN; `/api/privatenet`) |
| Pantalla y otros | `screen.py`, `qr.py` (codificador QR sin dependencias), `provenance.py` (comprobación de firmas) |

**`web/`**: `index.html`, `app.js` y `core.js` (router, iconos, utilidades), un `pages*.js` por área, `adopt.js`, `detected.js`, `github.js`, `staging.js`, `console.js`, `files.js`, `site-wizard.js`, `tour.js`, `guides.js`, `select.js`, `theme.js`, `oauth-done.js`, `vigil.js` (*Ajustes → App Vigil*) y `privatenet.js` (*Ajustes → Red privada*); idiomas en `i18n.js`, `i18n-br.js`, `lang-en.js`, `lang-br.js` (`pt`, `pt-br`, `en`, `es`, `fr`, `de`); estilos en `style.css`, `xdc.css`, `glass.css`, `apple.css`, `metrics.css`, `sitesec.css`; `brand/` (logotipos), `offline/` (páginas públicas sin conexión) y `screen/` (la página del monitor).

<a name="flujo-de-peticiones"></a>
<img src="../assets/v1/arch-es-03.svg" width="100%" alt="03 — Flujo de peticiones"/>

<img src="../assets/v1/arch-request-es.svg" width="100%" alt="Flujo de peticiones: TrustedProxy, Compress, detección de proxy local, comprobación de solo túnel, rutas públicas, cookie de sesión, comprobación de rol, 2FA obligatoria, token CSRF, comprobación de Origin y después el router; las operaciones largas van a la cola de trabajos auditada."/>

Cada petición pasa por tres middlewares, del más externo al más interno (`server/app.py`):

1. **TrustedProxy** (`app.py:1486-1507`). Solo con `XDC_TRUSTED_PROXY=cloudflare` y un par de loopback (y no para la dirección de acceso de Vigil): la dirección del cliente pasa a ser `CF-Connecting-IP`.
2. **Compress**. Gzip de nivel 5 para cuerpos de 800 bytes o más, nunca para `/api/stream`.
3. **security** (`app.py:360`), en este orden:
   - una petición de loopback que lleva `CF-Connecting-IP`, `X-Real-IP` o `X-Forwarded-For` ha pasado por un proxy local y se trata como si viniera de la red, no del túnel SSH (`app.py:270-290`), salvo que `XDC_ORIGIN` esté definido, lo que indica que el proxy se montó a propósito;
   - **solo túnel**: mientras está activado, cualquier petición desde fuera de loopback recibe un 403 (una página de ayuda para el navegador, `tunnel_required` para la API), salvo los webhooks, un inicio de sesión válido de Cloudflare Access, un túnel temporal abierto por Vigil mientras dura y las peticiones desde la red privada del servidor (las rutas de dispositivos de Vigil, y el propio panel solo cuando *Ajustes → Red privada* lo permite; por defecto no lo permite con Tailscale);
   - las rutas públicas (inicio de sesión, configuración inicial, salud, marca, webhooks, el callback OAuth de GitHub y las rutas de Vigil, que llevan sus propias comprobaciones de firma) pasan;
   - todo lo demás bajo `/api/` necesita la cookie `xdc_session` (buscada por su SHA-256), un rol permitido para esa ruta (`accounts.forbidden_for`), la verificación en dos pasos configurada cuando la regla lo exige y, para cada cambio, un `x-csrf-token` que coincida (comparación en tiempo constante) y un `Origin` que coincida con `XDC_ORIGIN` o con la dirección del propio panel;
   - cada respuesta recibe `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, una Content Security Policy estricta y `no-store` en la API.

**Sesiones.** HttpOnly, `SameSite=Strict`, `Secure` sobre HTTPS; 8 horas por defecto, ampliables hasta 3× y nunca más allá de 72 horas después del inicio de sesión. Los intentos de inicio de sesión se limitan a 10 cada 15 minutos por dirección.

**Las operaciones largas** pasan por `enqueue(kind, callback)` (`app.py:609-650`): una fila en `jobs`, una entrada en el registro de auditoría, como máximo 8 en cola o en ejecución (429 a partir de ahí), dos hilos de trabajo serializados por un único bloqueo de operación, el registro limitado a 120 000 caracteres, y `kind.success` o `kind.failed` auditado al final. Las operaciones que siguen en curso cuando el servicio se detiene se marcan como *interrumpidas* en el siguiente arranque.

**Comandos.** `system.run` y `run_stream` (`system.py:51-101`) pasan siempre listas de argumentos a `subprocess`, nunca una cadena de shell.

**Datos en vivo.** `/api/stream` es Server-Sent Events: `retry: 1000`, un evento `metrics` cada 5 segundos, un evento `expired` cuando termina la sesión, y se cierra al instante cuando el servicio se detiene. Los bucles en segundo plano muestrean las métricas cada 5 s (se guardan 7 días), los procesos cada 15 s, el vigilante de Git cada 30 s y el mantenimiento cada 60 s.

<a name="datos"></a>
<img src="../assets/v1/arch-es-04.svg" width="100%" alt="04 — Datos"/>

| Elemento | Dónde | Notas |
|---|---|---|
| Base de datos principal | `/var/lib/xdc-panel/panel.sqlite` | SQLite en modo WAL: ajustes, usuarios, sesiones, sitios, métricas, puntos de métricas, trabajos, auditoría, APIs y claves, dominios, zonas, uso de las APIs (`store.py:18-50`); las tablas de Vigil (`vigil_offers`, `vigil_requests`, `vigil_devices`, `vigil_nonces`, `vigil_links`) se crean en el primer uso (`vigil.py:83-102`) |
| Visitas | `/var/lib/xdc-panel/visits.sqlite` | Recuentos leídos de los registros de Nginx (`visitstats.py:52`) |
| Clave de cifrado | `/var/lib/xdc-panel/secret.key` (0600) o `XDC_SECRET_KEY` | La usa `vault.py` |
| Clave de instalación | `/var/lib/xdc-panel/setup-token` (0600) | 32 bytes aleatorios, solo mientras no hay ningún usuario; se borra en cuanto existe el administrador |
| Copias del código del panel | `/var/lib/xdc-panel/panel-backups/` | Una antes de cada actualización; se guardan las 3 más recientes |
| Instantáneas de los datos del panel | `/var/lib/xdc-panel/panel-snapshots/` | Base de datos, clave de cifrado y marca, más los archivos compartidos de los sitios si se pide; una antes de cada actualización; se conservan las 8 más recientes (`snapshots.py`) |
| Token del túnel | `/var/lib/xdc-panel/tunnel.env` | Lo lee la unidad `xdc-tunnel` |
| Token del túnel de Vigil | `/var/lib/xdc-panel/vigil-tunnel.env` | Lo lee la unidad `xdc-vigil-tunnel` |
| Ajustes | `/etc/xdc-panel/panel.env` | `XDC_DATA`, `XDC_BIND`, `XDC_PORT` (8095), `XDC_ORIGIN`, `XDC_SECURE_COOKIE`, `XDC_ALLOW_REMOTE`, `XDC_TRUSTED_PROXY`, `XDC_LANG` |
| Sitios y stacks | `/srv/xdc/sites`, `/srv/xdc/apis`, `/srv/xdc/www`, `/srv/xdc/stacks` | Creados por el instalador |

**Las contraseñas** se guardan con hash scrypt (`n=16384, r=8, p=1`, `store.py:116`). **Los secretos** (tokens de Cloudflare y GitHub, secretos de webhooks, contraseñas SMTP, secretos 2FA) se cifran con Fernet y se guardan como `enc:v1:…`; los valores en claro de versiones anteriores se migran al arrancar (`vault.py`, `store.py:97`). Los valores de los archivos `.env` nunca se devuelven al navegador.

<a name="seguridad"></a>
<img src="../assets/v1/arch-es-05.svg" width="100%" alt="05 — Seguridad"/>

| Capa | Cómo |
|---|---|
| Alcance | Solo por túnel SSH por defecto; el *Acceso directo* pide la contraseña del administrador y queda auditado (`panel.py:437-452`) |
| Inicio de sesión | Cookie de sesión, token CSRF, comprobación de Origin, límite de intentos, verificación en dos pasos TOTP con códigos de recuperación, roles, sesiones que se pueden listar y cerrar |
| Operaciones | Cola auditada, listas de argumentos en lugar de shells, confirmaciones para las acciones destructivas |
| Secretos | Fernet en reposo, clave fuera de la base de datos |
| Auditoría | La tabla `audit`; las últimas 200 entradas en el panel, exportación de hasta 100 000 en CSV (protegido contra fórmulas de hojas de cálculo) o JSON (`app.py:1397-1429`) |
| Autoría del código | Líneas `XDC-SIG`, comprobadas al arrancar y antes de cada actualización (ver abajo) |

**XDC-SIG.** Cada archivo de `server/`, `web/` y `scripts/` con una extensión de código (`.py .js .css .html .sh .ps1 .service .example`) lleva, en sus cuatro primeras líneas, un comentario con `sha256("XDC|X Delta Core|<relative path>")[:16]` (`provenance.py:21-27`, `provenance.py:50-59`). `server/app.py:26` llama a `provenance.enforce()` al importarse: si falta alguna marca o es incorrecta, el panel muestra el aviso de licencia y termina con el código 78. `python scripts/sign.py` escribe o corrige la línea, dejando primero un shebang, un doctype o una línea de codificación; `--check` solo verifica. La marca es un indicador de autoría y de licencia, no criptografía: solo depende de la ruta, así que muestra de dónde viene un archivo, no que no se haya modificado.

<a name="actualizaciones-del-panel"></a>
<img src="../assets/v1/arch-es-06.svg" width="100%" alt="06 — Actualizaciones del panel"/>

<img src="../assets/v1/arch-update-es.svg" width="100%" alt="Actualización del panel: consultar GitHub, confirmar, volver a leer el head, descargar el commit exacto, extraer de forma segura, comprobar las firmas, hacer una instantánea de los datos, copiar el código, sustituir los archivos, instalar las dependencias si hace falta, prueba de arranque (restauración si falla), reiniciar."/>

`server/gitops.py:448-695` y `server/panel.py:398-503`:

1. **Consultar.** Hay dos canales de actualización (el ajuste `channel`, `branch` o `stable`). En el canal `branch`, el predeterminado, el panel pide a GitHub el head de su rama (`main` por defecto) con el ETag guardado, así que «nada nuevo» no gasta cuota. En el canal `stable` toma la última release de GitHub, ignorando borradores y pre-releases y exigiendo una etiqueta como `v0.9.2`, y actualiza al commit de esa etiqueta (`panel_target`). Con la comprobación automática activada (lo predeterminado) pregunta cada 30 segundos con una cuenta de GitHub vinculada, cada 5 minutos sin ella; desactivada, cada `interval` minutos (5 por defecto). El repositorio es `X-Delta-Core/xdc-keel.server` (`gitops.py:28`); las instalaciones que aún apuntan al antiguo nombre `xdc-dash.server` pasan al nuevo (`gitops.py:32`).
2. **Confirmar.** *Actualización del panel disponible* enumera los commits; por defecto no pasa nada hasta que un administrador acepta un commit concreto. Con la *instalación automática* activada (desactivada por defecto), el observador de Git aplica, en Linux, un commit por delante del instalado, una vez por commit, salvo que se haya rechazado o que la regla de commits firmados lo rechace (`watch_once`); el intento queda auditado como `panel.update.automatic`.
3. **Aplicar** (`panel_apply`): vuelve a leer el destino y se detiene si ha cambiado; opcionalmente rechaza los commits sin una firma verificada por GitHub; se detiene si no hay al menos 128 MiB libres, tanto en la carpeta de datos como en `/opt/xdc-panel`; descarga ese commit exacto (como máximo 80 MB); lo extrae en `panel-staging`, saltándose rutas absolutas, `..`, enlaces y dispositivos; exige `server/app.py` y `web/index.html`; comprueba cada marca `XDC-SIG`; hace una instantánea de los datos del panel (si no puede hacerla, la actualización se cancela); copia el código; sustituye `server/`, `web/`, `scripts/`, `requirements.txt` y los archivos de licencia y documentación mediante renombrados `.next`/`.old`; ejecuta `pip install` si `requirements.txt` ha cambiado; y prueba que `server.app` se importa. Si la prueba falla, se restaura la copia y la versión en ejecución se mantiene.
4. **Reiniciar** un segundo después mediante `systemd-run` (primero el servicio de datos de la pantalla del monitor, luego `xdc-panel`). Volver a cualquier copia guardada es un clic (`POST /panel/rollback`).

Una actualización nunca toca datos, sitios, dominios, bases de datos ni ajustes. Volver a ejecutar el instalador (`scripts/install.sh`) también sustituye el código desde el servidor (conserva las 3 copias de código más recientes, ejecuta `pip install` y comprueba que `server.app` se importa) y restaura solo la versión anterior si la nueva no supera su comprobación; no hace instantánea de los datos ni comprobación de espacio en disco.

<a name="acceso-remoto-y-tuneles"></a>
<img src="../assets/v1/arch-es-07.svg" width="100%" alt="07 — Acceso remoto y túneles"/>

| Vía de entrada | Cómo funciona |
|---|---|
| **Túnel SSH** (por defecto) | `ssh -L 8095:127.0.0.1:8095 user@server`. El ajuste `panel:access.tunnel_only` está activado por defecto (`app.py:301-311`); `XDC_ALLOW_REMOTE=1` lo desactiva a la fuerza |
| **Acceso directo** | Se activa en *Ajustes → Seguridad → Acceso al panel* con la contraseña del administrador; el inicio de sesión se sigue pidiendo |
| **Cloudflare Access** | Con `XDC_CF_ACCESS_*`, un token válido de Cloudflare Access de un usuario asociado abre una sesión (`cfaccess.py`) |
| **Cloudflare Tunnel** para sitios | `tunnel.py` instala `cloudflared` en `/usr/local/bin`, lo ejecuta como la unidad `xdc-tunnel` con `tunnel.env`, y crea el túnel mediante la API de Cloudflare (con CNAMEs, `*.domain`, el dominio raíz y `www` opcionales) o a partir de un token pegado. Nginx solo confía en `CF-Connecting-IP` si viene de 127.0.0.1 y ::1 |
| **Enlace público temporal** | Las unidades `xdc-quick-<site>` ejecutan un túnel `trycloudflare.com` para un proyecto, sin necesidad de cuenta ni dominio (`tunnel.py:595-668`) |

<a name="emparejamiento-con-vigil"></a>
<img src="../assets/v1/arch-es-08.svg" width="100%" alt="08 — Emparejamiento con Vigil"/>

<img src="../assets/v1/arch-pairing-es.svg" width="100%" alt="Emparejamiento de Vigil, protocolo v1, parte de Keel en server/vigil.py y la app en desarrollo: oferta con contraseña y 2FA, QR con la dirección, un token de un solo uso y la clave pública de Keel, reclamación con la clave del dispositivo y un nonce, respuesta con un id de solicitud, un SAS de 6 dígitos y una firma Ed25519, aprobación del administrador, consulta firmada del estado y, después, peticiones firmadas, limitadas en el tiempo y de un solo uso."/>

> **Estado.** La parte de Keel está en `server/vigil.py` (API, con el router registrado en `app.py`) y `web/vigil.js` (*Ajustes → App Vigil*); la propia app Vigil está en desarrollo en `X-Delta-Core/xdc-vigil.server`. El contrato que siguen ambos es [docs/vigil-pairing.md](../vigil-pairing.md) (protocolo v1, en inglés); sus vectores de prueba se comprueban en `tests/test_vigil.py`.

| Paso | Petición | Qué ocurre |
|---|---|---|
| Oferta | `POST /api/vigil/pair/offer` `{password, otp, role, target}` | Solo un administrador con la verificación en dos pasos activada, que vuelve a introducir la contraseña y el código 2FA; una sesión abierta desde Vigil se rechaza. Keel pone su dirección de la red privada en `u` (sección 1.2 del contrato) y devuelve `vigil://pair?v=1&u=…&t=…&k=…`, como QR para un teléfono (`target: phone`) o como texto para pegar en la app de escritorio (`target: desktop`, sección 1.1 del contrato): su dirección, un token de 16 bytes válido 120 s (300 s para el código de escritorio) y de un solo uso (guardado como SHA-256) y la clave de identidad Ed25519 de Keel, guardada cifrada en el almacén. La URI no pasa de 213 bytes para que el código quepa en un QR de versión 10; el nombre del servidor llega después, en la respuesta de aprobación. Como máximo 3 ofertas abiertas. La pantalla del QR sigue la oferta mediante `GET /api/vigil/pair/offer/{id}` |
| Reclamación | `POST /api/vigil/pair/claim` (sin sesión) | El teléfono envía su propia clave pública Ed25519, un nombre, la plataforma y un nonce de 16 bytes. Keel invalida el token, calcula `SHA-256("XDC-VIGIL-PAIR-v1" ‖ t ‖ keel_key ‖ device_key ‖ nonce)` y devuelve un id de solicitud, un SAS de 6 dígitos derivado de esa transcripción y una firma Ed25519 sobre ella. El teléfono comprueba la firma con la clave del QR y se detiene si falla |
| Confirmación | `GET /api/vigil/pair/pending`, `POST /api/vigil/pair/pending/{request}` | El administrador ve los mismos 6 dígitos que el teléfono y aprueba; solo el administrador que hizo la oferta puede aprobarla, y las solicitudes pendientes caducan a los 5 minutos |
| Estado | `POST /api/vigil/pair/status` firmado | El teléfono pregunta cada 2 s durante hasta 5 minutos: pendiente, rechazada, caducada o aprobada |
| Después | cabeceras `X-Vigil-Device`, `X-Vigil-Time`, `X-Vigil-Nonce`, `X-Vigil-Signature` | Cada petición se firma sobre el método, la ruta, la hora, el nonce y el SHA-256 del cuerpo; se rechaza si el reloj se desvía más de 60 s, si el nonce se vio en los últimos 10 minutos, si el dispositivo fue revocado o si la firma falla. Sin tokens bearer |

La API de dispositivos v1 es pequeña: resumen y alertas (operador; para cada proyecto el resumen incluye `deployed_at`, su última publicación, y `restart_status`, el estado de su última operación de reinicio), un enlace de inicio de sesión de un solo uso al panel válido 60 s que se abre mediante `GET /api/vigil/open/{token}` (operador), consultar el estado del túnel de acceso (operador), reiniciar un proyecto publicado con runtime gestionado (administrador), abrir el túnel de acceso de 5 a 120 minutos y cerrarlo (administrador), delegar una clave de escritorio desde un teléfono emparejado (administrador; como máximo 5 escritorios por teléfono) y desemparejarse a sí mismo.

El túnel de acceso es un túnel Cloudflare con nombre y dedicado, en un nombre de host que el administrador elige en una zona de Cloudflare conectada (`vigil.<zona>` por defecto; `PUT /api/vigil/tunnel/config`). Keel crea el túnel y un CNAME con proxy en la primera apertura y lo ejecuta como la unidad `xdc-vigil-tunnel`, apuntada al puerto local del panel. El panel acepta ese nombre de host incluso en modo solo túnel, y solo hasta que la ventana caduca (`vigil.tunnel_host_allowed`, comprobado en el middleware de seguridad). Tras la primera apertura el conector sigue activo y responde con una página 403 cuando la ventana está cerrada. La sesión de navegador abierta por un enlace del panel depende además de una prueba de red privada que la app renueva y que caduca a los 25 s (`PRIVATE_LEASE_TTL`); cuando caduca, o la ventana se cierra, la sesión se rechaza. La longitud del PIN de la app móvil (4 o 6 dígitos, u opcional) se define con `PUT /api/vigil/tunnel/pin-policy`.

Los dispositivos aparecen en *Ajustes → App Vigil* (`GET /api/vigil/devices`) y se pueden revocar (`DELETE /api/vigil/devices/{id}`); revocar un teléfono revoca también los escritorios que delegó, y cada acción de Vigil queda registrada en el registro de auditoría. La misma página muestra el diagnóstico de acceso (`diagnostics` en esa respuesta): el nombre de host publicado, si la ventana de acceso está abierta y el conector en ejecución, el último contacto autenticado y el último acceso rechazado. Una visita rechazada al nombre de host del túnel queda auditada como `vigil.tunnel.denied` (dirección, país o ciudad cuando Cloudflare los envía, y navegador; como máximo una entrada por dirección cada 5 minutos) y genera una notificación en el panel. Para la v2 están previstos un relay y notificaciones push.

**Red privada.** Vigil solo habla con Keel a través de la red privada del servidor (`server/privatenet.py`, *Ajustes → Red privada*, rutas bajo `/api/privatenet`): Tailscale (recomendada), NetBird, ZeroTier, la red local u otra VPN con sus propios rangos. `u` es siempre la dirección de este servidor en esa red: con Tailscale, `https://<host>.<tailnet>.ts.net` cuando Tailscale Serve está activado y, si no, `http://<100.x>:8095`; para las demás, la IP privada o la dirección que configuró el administrador. Keel rechaza una oferta con 409 mientras la red no está lista, y cualquier `u` fuera de los rangos privados (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `100.64.0.0/10`, `fc00::/7`). En el middleware de seguridad, cada ruta de dispositivos de Vigil (`/api/vigil/pair/claim`, `/pair/status`, `/v1/*`, `/open/*`) responde 403 con `private_network_required` salvo que la dirección real del cliente, tras un proxy local como Tailscale Serve, esté dentro de los rangos de la red, así que las peticiones firmadas desde internet pública también se rechazan. Con Tailscale, la dirección de origen también tiene que ser un nodo del tailnet en ejecución (se comprueba con `tailscale status`). El propio panel solo se abre a través de la red privada si *Ajustes → Red privada* lo permite (por defecto no con Tailscale; con el inicio de sesión y el 2FA de siempre). Para Tailscale, `POST /api/privatenet/tailscale/login` hace lo mismo que `tailscale up` (instala Tailscale con el script oficial si falta) y devuelve el enlace de inicio de sesión, que se muestra con un código QR; `POST /api/privatenet/tailscale/key` se une con una clave de autenticación que pasa por un archivo 0600, nunca por la línea de comandos; y `POST /api/privatenet/tailscale/serve` activa HTTPS dentro del tailnet. El instalador hace lo mismo con `XDC_TAILSCALE_AUTHKEY`.

Antes del emparejamiento, `GET /api/vigil/app` (administrador) lee la última versión de Vigil en GitHub (guardada 30 minutos) y devuelve los enlaces de `vigil-android.apk`, `Vigil-Setup-x64.exe` y `Vigil-macOS.dmg`, además de un código QR para el APK; los archivos se descargan directamente de GitHub, nunca pasan por el panel. La respuesta de emparejamiento aprobado y el resumen llevan `hardware`, el tipo de máquina que detecta `server/machine.py` a partir de lo que el sistema ya expone (DMI, device tree, `systemd-detect-virt`, `hostnamectl`), y que el administrador puede corregir con `POST /api/vigil/hardware`.

<br/>

<img src="../assets/v1/footer-es.svg" width="100%" alt="XDC Keel, de X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
