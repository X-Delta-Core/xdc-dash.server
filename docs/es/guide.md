<p align="center"><a href="../guide.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/GUIA.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/guide.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<img src="../assets/v1/lang-es-on.svg" height="34" alt="Español (current)"/>&nbsp;<a href="../fr/guide.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/guide.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-guide-es.svg" width="100%" alt="XDC Keel · Guía — la guía completa: cada área del panel, su configuración y sus comandos."/>

El [README](README.md) es la introducción breve: qué es XDC Keel, las grabaciones, los requisitos, la instalación, los primeros pasos y el modelo de seguridad. Esta guía es la referencia de cada área del panel. Los comandos, el servicio y las carpetas mantienen sus nombres actuales (`xdc-panel`, `/opt/xdc-panel`, `/etc/xdc-panel`).

## Token de lectura (solo repositorios privados)

Si usas un espejo o un fork privado, crea un token de solo lectura:

1. GitHub → Settings → Developer settings → **Fine-grained tokens** → *Generate new token*.
2. **Resource owner:** la cuenta u organización propietaria del repositorio. **Repository access:** *Only select repositories* → tu repositorio.
3. **Permissions:** `Contents: Read-only`. Elige la caducidad que quieras.

Pásaselo al instalador con `XDC_GITHUB_TOKEN=github_pat_…` (consulta [Comandos útiles](#comandos-útiles)) o conéctalo después en **Ajustes → GitHub**. El token se guarda **cifrado** en el servidor, se usa para repositorios privados y para las actualizaciones del panel y nunca aparece en la interfaz. Revócalo en GitHub si alguna vez lo pegas donde no debías.

## Comandos útiles

| Situación | Comando |
|---|---|
| **Instalar o actualizar** (los datos, sitios y ajustes quedan intactos) | `curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh \| sudo bash` |
| Fijar un commit | `curl -fsSL …/install.sh \| sudo env XDC_COMMIT=<sha> bash` |
| Repositorio privado (espejo o fork) | `curl -fsSL …/install.sh \| sudo env XDC_GITHUB_TOKEN=github_pat_… bash` (el token se guarda cifrado para las próximas actualizaciones; consulta [Token de lectura](#token-de-lectura-solo-repositorios-privados)) |
| Elegir el idioma | `curl -fsSL …/install.sh \| sudo env XDC_LANG=es bash` (`en`, `pt`, `pt-br`, `es`, `fr` o `de`; en una primera instalación sin esto el instalador lo pregunta en el terminal, con el inglés por defecto) |
| Omitir las optimizaciones del sistema | `curl -fsSL …/install.sh \| sudo env XDC_TUNE=0 bash` |
| Otro puerto | `curl -fsSL …/install.sh \| sudo env XDC_PORT=9000 bash` (solo en la primera instalación; después edita `/etc/xdc-panel/panel.env`) |
| Conectar el servidor a Tailscale durante la instalación | `curl -fsSL …/install.sh \| sudo env XDC_TAILSCALE_AUTHKEY=tskey-auth-… bash` |
| Instalar sin Tailscale | `curl -fsSL …/install.sh \| sudo env XDC_TAILSCALE=0 bash` |
| Ver la clave de instalación (antes de crear el administrador) | `sudo cat /var/lib/xdc-panel/setup-token` |
| Estado del panel | `systemctl status xdc-panel` · registros: `journalctl -u xdc-panel -n 100` |
| Quitar el panel (conserva datos y sitios) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall` |
| **Quitarlo todo** (el servidor vuelve a su estado anterior, sin el panel) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall --purge` |

`…/install.sh` es la dirección completa del primer comando. Con el panel ya instalado también puedes usar el archivo local: `sudo bash /opt/xdc-panel/scripts/install.sh --uninstall --purge`.

`--purge` borra el panel, sus datos, los sitios y APIs que publicó (servicios, vhosts de Nginx, contenedores `xdc-*`), las cuentas `xdc-*` y `xdcadmin`, y los ajustes de cron, sudo, SSH, Fail2ban y del kernel que escribió. Los paquetes (Nginx, Docker, PHP, Node…) y el cortafuegos se quedan; para restablecer el cortafuegos: `sudo ufw reset`.

## Llega a tu servidor desde cualquier lugar

Un servidor en casa o en una oficina normalmente **no tiene IP pública** (está detrás de un router o de CGNAT), o solo llegas a él a través de Tailscale. Un enlace como `http://192.168.1.20:8100` solo funciona entonces en esa red. XDC Keel muestra todas las direcciones de cada proyecto y quién puede abrirlas, y te da tres salidas:

| Vía | Qué necesitas | Dirección | Sirve para |
|---|---|---|---|
| **Tailscale** | Tailscale en el servidor y en tu dispositivo | `http://100.x.y.z:8100` | Acceso privado para ti y tu equipo |
| **Enlace público temporal** | Nada: sin cuenta, sin dominio, sin puertos abiertos | `https://random-words.trycloudflare.com` | Enseñar un proyecto ahora mismo; la dirección cambia tras un reinicio |
| **Cloudflare Tunnel** | Un dominio en Cloudflare | `https://shop.yourdomain.com` | Producción: direcciones fijas, HTTPS, cualquier subdominio nuevo en línea al momento |

![Cómo acceder a un proyecto](../screenshots/13-how-to-access.jpg)

### Cloudflare Tunnel en cuatro pasos

1. En Cloudflare crea un token de API para tu zona con **Zone · DNS · Edit**, **Zone · Zone · Read** y **Account · Cloudflare Tunnel · Edit**.
2. En el panel: **Dominios y SSL → Conectar dominio principal → Cloudflare** y pega el token (se guarda cifrado en el servidor). ¿Ya estaba conectado? Usa **Actualizar token**.
3. En la tarjeta del dominio pulsa **Activar túnel**. El panel instala `cloudflared`, crea el túnel, añade un CNAME `*.yourdomain.com` con proxy y reescribe los hosts de Nginx. Los subdominios existentes empiezan a funcionar.
4. Para servir también el **dominio principal y `www`**, despliega primero ese sitio aquí y después pulsa **Incluir dominio principal**. El panel enumera los registros que va a sustituir antes de hacer nada.

Los registros de correo (MX, SPF) nunca se tocan. Al desactivar el túnel se restauran los registros sustituidos. Cloudflare se encarga del HTTPS, así que no se emite ningún certificado en el servidor. ¿Prefieres crear tú el túnel en Cloudflare Zero Trust? Usa **Pegar token del túnel** y apunta `*.yourdomain.com` a `http://localhost:80`.

> Una dirección privada (`192.168.x.x`, `10.x.x.x` o una dirección de Tailscale `100.64.0.0/10`) nunca se puede usar en el DNS público: Cloudflare la rechaza detrás del proxy, y sin el proxy nadie fuera de tu red puede abrirla.

![Dominios y Cloudflare Tunnel](../screenshots/14-domains-tunnel.jpg)

### Gestionar Cloudflare desde el panel

En la tarjeta del dominio, **Gestionar en Cloudflare** abre:

| Pestaña | Qué haces ahí |
|---|---|
| **Resumen** | Una nota de protección, cada punto débil con un botón **Corregir**, y perfiles de un clic (recomendado, día a día, bajo ataque, en desarrollo) |
| **Seguridad** | Ajustes de HTTPS, TLS y rendimiento, cada uno explicado y marcado cuando difiere del valor recomendado |
| **Protección** | Reglas de cortafuegos (bloquear sondeos, proteger un área, permitir solo algunos países), un límite de peticiones, bloqueos de IP y de país, y los últimos eventos de seguridad con un botón **Bloquear** |
| **Caché** | Purgar, purga automática tras cada despliegue, y reglas de caché |
| **DNS** | Crear, editar y borrar registros |
| **Certificados** | Certificados de borde, DNSSEC y HSTS |
| **Estadísticas** | 24 horas, 7 o 30 días: peticiones, visitantes, tráfico, amenazas, países y códigos de respuesta |
| **Dominio** | Estado de la zona, servidores de nombres, salud del túnel, caducidad del registro y un análisis de contenido malicioso |
| **Acceso por correo** | Cloudflare Access en direcciones privadas |
| **Token** | Lo que puede hacer el token guardado y lo que le falta |

**Dominios y SSL → Crear token** abre Cloudflare con el nombre y la mayoría de los permisos ya seleccionados, y enumera lo que hay que añadir a mano. Los permisos de cuenta van en una política aparte (**Add new policy → Account**).

| Ámbito | Permiso | Se usa para | Necesario |
|---|---|---|---|
| Zone | Zone · Read | Encontrar el dominio | Sí |
| Zone | DNS · Edit | Subdominios, registros, DNSSEC | Sí |
| Account | Cloudflare Tunnel · Edit | Estar en línea sin IP pública | Sí |
| Zone | Zone Settings · Edit | HTTPS, TLS, rendimiento, HSTS | Opcional |
| Zone | Cache Purge · Purge | Purgar la caché tras un despliegue | Opcional |
| Zone | Cache Rules · Edit | Reglas de caché | Opcional |
| Zone | Firewall Services · Edit | Bloquear IPs y países | Opcional |
| Zone | Zone WAF · Edit | Reglas de cortafuegos y límite de peticiones | Opcional |
| Zone | Analytics · Read | Estadísticas y eventos de seguridad | Opcional |
| Zone | SSL and Certificates · Edit | Certificados | Opcional |
| Account | Access: Apps and Policies · Edit | Acceso por correo en áreas privadas | Opcional |
| Account | Registrar: Domains · Read | Caducidad del dominio | Opcional |
| Account | URL Scanner · Edit | Analizar una dirección | Opcional |

No le des nada más al token: evita Registrar **Admin** y Zone **Edit**, que pueden transferir o borrar tu dominio. Limítalo a tu cuenta y tu zona, ponle una fecha de caducidad (el panel avisa 15 días antes) y pégalo solo en el panel. Se aplican los límites del plan gratuito de Cloudflare (por ejemplo, 5 reglas de cortafuegos y 1 límite de peticiones).

## Qué hace

| Área | Funciones |
|---|---|
| **Resumen** | CPU, memoria, disco, red y carga en gráficos animados y suaves, alertas y actividad reciente. |
| **Monitorización** | **Visitas** a todos los sitios (a partir de los registros de Nginx, sin scripts en los sitios), monitores de **Disponibilidad**, **Alertas y canales** (correo y Telegram, ventana de mantenimiento), **Registros del sistema** y **Operaciones y tareas** (lo que ha hecho el panel). |
| **Servidor listo** | Un asistente paso a paso, que se puede retomar, y comprueba qué falta todavía para que el servidor esté listo. |
| **Servidor** | Resumen, CPU, memoria, almacenamiento, red, temperatura, hardware, procesos, sistema y **Optimización** del rendimiento. Además, **Mantenimiento** (incluido reiniciar o apagar el servidor), **Tareas programadas** y **Accesos SSH**. |
| **Sitios y apps** | Estáticos, Node.js, PHP, Python, ASP.NET, Docker Compose y **aplicaciones completas** (frontend + ASP.NET, Node o Python) desde GitHub (o archivos subidos). Muestra lo que ya se ejecuta en el servidor y puede vincular una aplicación Docker Compose existente a Git. Detecta el stack (incluidos repositorios solo con Dockerfile, subcarpetas de monorepos, enrutamiento de SPA y la versión de Node que pide el proyecto), abre el puerto del cortafuegos cuando se lo pides, instala lo que falta (Node.js, Nginx, PHP, Docker), versiones con reversión, despliegues automáticos, variables de entorno, registros. Se accede a ellos por dominio, subdominio o IP + puerto. |
| **APIs protegidas** | Gateway con claves, ámbitos, límites de peticiones y aislamiento por usuario. |
| **Bases de datos** | PostgreSQL y MariaDB (en el host o en Docker): una página por base de datos con tablas, datos editables, estructura, diseñador de tablas, consola SQL y usuarios, más volcados manuales (las copias automáticas están en **Copias de seguridad**). |
| **Contenedores y servicios** | Docker, stacks de Compose, un **catálogo de 16 contenedores listos para instalar**, borrado y limpieza; servicios systemd, catálogo y actualizaciones del sistema. |
| **Dominios y SSL** | Dominio principal (Cloudflare o wildcard), **Cloudflare Tunnel** para servidores sin IP pública, enlaces públicos temporales, subdominios en un paso, Let's Encrypt y wildcard. Muestra y enruta los dominios de los proxies ya instalados (Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy, Cloudflare Tunnel). |
| **Red y cortafuegos** | UFW y firewalld, puertos expuestos, Fail2ban y una **configuración recomendada** que analiza el servidor. |
| **Consola** | Un terminal real y un explorador de archivos tipo SFTP. |
| **Copias de seguridad** | Copias cifradas e incrementales a la nube, a otro disco o a otro servidor, con clave de recuperación, restauración y prueba de restauración (consulta [Copias de seguridad](#copias-de-seguridad)). |
| **Ajustes** | General (incluido el **idioma de la interfaz**: Português de Portugal y de Brasil, English, Español, Français, Deutsch), apariencia y marca, pantalla del servidor, **Actualizaciones del panel**, **Copias del panel**, **Red privada**, **App Vigil** (instalación y emparejamiento), Usuarios y 2FA, Seguridad y sesiones, GitHub, registro de auditoría e instalación. |

### Interfaz

Diseño inspirado en las guías de Apple (cristal líquido en la navegación, contenido fácil de leer). La barra lateral se contrae a iconos, se expande al pasar el ratón o con el foco del teclado y se puede fijar.

### Idiomas

La interfaz está en **inglés (por defecto), portugués (Portugal y Brasil), español, francés y alemán**. El instalador pregunta el idioma y cada persona puede cambiarlo en la pantalla de inicio de sesión o en **Ajustes → General**; la elección se queda en el navegador, que es donde se hace la traducción. El inglés y el portugués cubren todo el panel; en los demás idiomas, lo que falte se muestra en inglés.

### Gráficos en vivo

Las curvas son suaves, con degradado, cuadrícula y ejes. Cuando llega una nueva muestra, la curva se **desplaza** a la izquierda y la punta crece, como un monitor en tiempo real, sin recargar ni parpadear.

### Optimización de rendimiento y seguridad

Perfiles predefinidos (Equilibrado, Sitios y APIs, Bases de datos, Seguridad máxima), búsqueda, filtros y **valores editables con un control deslizante**. Cada ajuste muestra el valor actual y el recomendado, se aplica sin reiniciar y se puede revertir por separado.

![Versión anterior: la pestaña Optimización del servidor con la nota de optimización, los cuatro perfiles y los ajustes con controles deslizantes](../screenshots/02-ajustes.jpg)

### Cortafuegos con configuración recomendada

Una nota de la A a la D, el estado de cada capa (cortafuegos, política, SSH, panel, Fail2ban, puertos y kernel) y recomendaciones por categoría. El SSH siempre queda garantizado antes de activar el bloqueo, y el panel rechaza reglas que te dejarían sin acceso.

![Versión anterior: el diálogo de configuración recomendada del cortafuegos con su nota, el estado de cada capa y las reglas recomendadas](../screenshots/04-firewall-recomendada.jpg)

### Consola: terminal y SFTP

Un terminal completo en el navegador (colores, `vim`, `htop`, historial) con **copiar y pegar con el clic derecho**. Pide tu contraseña, se abre como root o como otro usuario, queda auditado y se cierra solo tras 20 minutos sin pulsaciones. La pestaña **Archivos** recorre cualquier carpeta, crea carpetas, sube, descarga, renombra y borra.

![Versión anterior: la consola del servidor con un terminal abierto en una máquina virtual de prueba](../screenshots/10-consola.jpg)

![Versión anterior: el explorador de archivos del servidor con las carpetas de la raíz](../screenshots/11-ficheiros.jpg)

### Mantenimiento, tareas programadas, accesos SSH y disponibilidad

| | |
|---|---|
| ![Versión anterior: la pestaña Mantenimiento](../screenshots/05-manutencao.jpg) **Mantenimiento:** espacio por carpeta y limpieza segura de cachés, registros e imágenes de Docker. | ![Versión anterior: la pestaña Tareas programadas](../screenshots/06-tarefas.jpg) **Tareas programadas:** cron con horarios en lenguaje claro y un registro de cada ejecución. |
| ![Versión anterior: la pestaña Accesos SSH](../screenshots/07-acessos.jpg) **Accesos SSH:** usuarios solo con clave y desactivación del inicio de sesión con contraseña, con salvaguardas contra el bloqueo. | ![Versión anterior: la pestaña Disponibilidad](../screenshots/08-disponibilidade.jpg) **Disponibilidad:** monitor de sitios y puertos con alertas por correo o Telegram (ahora está en **Monitorización → Disponibilidad**; los otros tres son pestañas de **Servidor**). |

### Seguridad del acceso al panel

En **Ajustes → Seguridad y sesiones** (tarjeta *Acceso al panel*) eliges cómo se llega al panel: **solo por túnel SSH** (seguridad máxima, el puerto del panel, 8095 por defecto, no responde a la red) o **Acceso directo permitido**. Una red privada configurada en **Ajustes → Red privada** también abre el panel a través de esa red, salvo que lo desactives allí. El inicio de sesión siempre es obligatorio, las sesiones se listan y se pueden cerrar, y la verificación en dos pasos está disponible para todos los usuarios.

![Versión anterior: Ajustes, Seguridad y sesiones, con las opciones solo por túnel SSH y acceso directo](../screenshots/09-acesso-painel.jpg)

### Recorrido guiado

El botón de la brújula de arriba abre un **recorrido completo**: todo el panel, cada página y subpágina, y cada diálogo (asistentes, formularios, cortafuegos, consola, registro de operaciones), con un resaltado animado y una explicación de cada botón, icono y color. Dentro de cualquier diálogo, un botón **?** explica lo que estás viendo.

![Versión anterior: un paso del recorrido guiado que resalta el indicador de CPU en vivo del resumen](../screenshots/12-tour.jpg)

## Configuración de proyectos, bases de datos y ASP.NET

**Resumen del proyecto.** La pestaña *Resumen* de un proyecto empieza con una tarjeta *Operación del proyecto*: el último despliegue, el resultado del certificado en la última auditoría de la pestaña *Seguridad* del proyecto (sin hacer una comprobación nueva) y hace cuánto terminó la última copia general que incluye sitios (con enlace a **Copias de seguridad**).

**Variables (.env).** Cada proyecto tiene una pestaña **Entorno**: añade una variable, pega o sube un `.env`, genera un secreto en el servidor, borra o sustituye. También puedes rellenarla en el asistente de creación, antes del primer despliegue. El archivo se queda en el servidor (`shared/.env`, modo 600, propiedad del usuario aislado del proyecto) y los valores nunca se devuelven al navegador. Las compilaciones solo reciben los prefijos públicos de frontend (`VITE_`, `REACT_APP_`, `NEXT_PUBLIC_`, `NUXT_PUBLIC_`, `PUBLIC_`); todo lo que lleve esos prefijos es visible para los visitantes. `PORT`, `HOST`, `NODE_ENV`, `ASPNETCORE_URLS`, `PATH`, `HOME`, `LD_PRELOAD` y `LD_LIBRARY_PATH` los gestiona el panel.

**Base de datos.** En la misma pestaña, **Crear base de datos** prepara MariaDB o PostgreSQL con una cuenta dedicada y escribe `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DATABASE_URL` y `ConnectionStrings__Default`. Usa un prefijo (`TIM_`) para una segunda base de datos: sus variables llevan el prefijo (`TIM_DB_HOST`, …), la cadena de conexión pasa a ser `ConnectionStrings__Tim` y `DATABASE_URL` solo se escribe para la base de datos sin prefijo. **Importar .sql** acepta una exportación `.sql` o `.sql.gz`, o un archivo SQL del repositorio.

**ASP.NET.** Un repositorio con un `.csproj` se publica con `dotnet publish` y se ejecuta como un servicio detrás de Nginx, solo o junto a un frontend (`frontend/` + `backend/`). La aplicación escucha en `ASPNETCORE_URLS`, lee los secretos del entorno (`ConnectionStrings__Default`) y la versión del SDK que pide el proyecto se instala si falta.

**Proyectos en el mismo servidor.** **Vincular a otro proyecto** escribe la dirección de otro proyecto en el `.env`: usa la dirección pública para todo lo que ejecuta el navegador, y la interna `http://127.0.0.1:puerto` solo para las peticiones hechas desde el servidor. **Probar enlaces** comprueba cada dirección y base de datos desde el servidor. **Servidor → Mantenimiento → Comprobar ASP.NET** compila y ejecuta una app de prueba para demostrar que el servidor está listo.

**Traer aquí un dominio en producción.** 1. Crea el proyecto y rellena su `.env`. 2. Crea la base de datos e importa los datos. 3. Despliega y compruébalo. 4. Activa el Cloudflare Tunnel y después **Dominios y SSL → Registros fuera del túnel → Mover a este servidor** para ese nombre (**Incluir dominio principal** para el sitio principal). El registro anterior se guarda y se puede restaurar. No hacen falta IP pública ni puertos abiertos: los visitantes solo llegan al servidor a través de Cloudflare.

## Copias de seguridad

En la página **Copias de seguridad** (menú principal, en *Sistema*) conectas uno o varios destinos, todo desde el panel:

- **Nube:** para **Google Drive, Dropbox, OneDrive y Box** inicias sesión en la página oficial del proveedor y eliges la carpeta. También están **MEGA, Amazon S3 y compatibles, Backblaze B2, Nextcloud/WebDAV** y cualquier servicio de rclone.
- **Otro disco:** el panel enumera los discos del servidor, monta el que elijas (de nuevo en cada arranque) y te deja elegir la carpeta. Nunca formatea discos.
- **Otro servidor:** por **SFTP**.

Elige qué entra (bases de datos, volúmenes, sitios, configuración de Nginx, datos del panel y carpetas), el horario y la retención, o haz una copia en el momento. Solo se envían los cambios, comprimidos y cifrados (restic). **Exporta la clave de las copias y guárdala fuera del servidor:** sin ella no se puede restaurar nada. El panel no tiene acceso a `/home` ni a `/root`.

Cada tarjeta de destino muestra su espacio: el tamaño de las copias de este servidor, cuánto de la cuenta está usado en total y cuánto queda libre. Se lee con `rclone about` y `rclone size`, se guarda durante una hora y se vuelve a medir tras cada copia correcta, y la tarjeta avisa cuando la cuenta supera el 90% de ocupación. Una nube lenta no hace fallar una copia: la primera comprobación del destino se reintenta, y restic espera hasta 5 minutos a rclone (Google Drive puede tardar eso en listar una carpeta grande).

## Red privada

En **Ajustes → Red privada** (grupo *Acceso y seguridad*) conectas el servidor a una red privada entre tus dispositivos: Tailscale (recomendada), NetBird, ZeroTier, la red local u otra VPN (WireGuard, Headscale, etc.) con sus rangos de direcciones. No se abre nada a internet.

**Tailscale en cuatro pasos.**

1. Si quieres, escribe un nombre para este servidor en el tailnet y después pulsa **Iniciar sesión en Tailscale**. Hace lo mismo que `tailscale up` en un terminal: el panel instala Tailscale con el script oficial si falta y muestra el enlace de inicio de sesión `login.tailscale.com/a/…` con un código QR.
2. Abre el enlace en cualquier dispositivo e inicia sesión con tu cuenta de Tailscale (Google, Microsoft, GitHub o correo). La página se actualiza sola cuando el servidor ya está en el tailnet.
3. Para HTTPS, activa **MagicDNS** y **HTTPS Certificates** en la página **DNS** de la consola de administración de Tailscale y después activa **HTTPS en el tailnet** (Tailscale Serve). **Abrir el panel** muestra entonces `https://<host>.<tailnet>.ts.net`, accesible solo dentro del tailnet.
4. Instala Tailscale en el teléfono y en el ordenador e inicia sesión en el mismo tailnet.

Sin navegador, usa en su lugar una clave de autenticación: créala en `login.tailscale.com` → **Settings → Keys** y pégala en *Usar una clave de autenticación*; la clave pasa por un archivo que solo el panel puede leer, nunca por la línea de comandos. El instalador ofrece lo mismo (`XDC_TAILSCALE_AUTHKEY`; `XDC_TAILSCALE=0` lo omite), y un servidor instalado sin ella puede unirse más tarde desde esta página.

**Qué pasa por la red privada.** El panel: una vez configurada una red, se abre a través de ella, con inicio de sesión y verificación en dos pasos; desactívalo para mantener solo el túnel SSH. La app Vigil: solo funciona a través de esta red (ver [App Vigil](#app-vigil)).

## App Vigil

En **Ajustes → App Vigil** emparejas este servidor con [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server), la app compañera para el escritorio y el teléfono (un prototipo, en desarrollo). Solo los administradores pueden emparejar dispositivos, y solo con la verificación en dos pasos activada en su cuenta.

1. **Instala la app.** El emparejamiento empieza preguntando si el teléfono ya tiene Vigil. Si no, el diálogo de instalación muestra un código QR que descarga el APK de Android directamente desde la última versión de Vigil en GitHub (el archivo nunca pasa por el panel), y botones de descarga para Windows (`Vigil-Setup-x64.exe`) y macOS (`Vigil-macOS.dmg`). Son prototipos sin firmar: en Windows elige *Más información → Ejecutar de todas formas*; en macOS arrastra Vigil a Aplicaciones y ábrelo la primera vez con clic derecho → *Abrir*. El iPhone llega en una fase posterior. Si todavía no hay ninguna versión publicada, el panel lo dice en lugar de mostrar enlaces rotos.
2. **Empareja un teléfono.** Escribe tu contraseña y el código de verificación en dos pasos de 6 dígitos, elige el acceso del dispositivo (operador, o administrador, que además puede abrir túneles temporales y autorizar ordenadores) y después escanea el código QR con Vigil. No escribes ninguna dirección: el código lleva la dirección de este servidor en la red privada (ver más abajo). El código es de un solo uso y válido durante 120 segundos. Después, ambas pantallas muestran el mismo código de 6 dígitos y tú lo apruebas en el panel. Solo el administrador que generó el código puede aprobarlo, y una sesión abierta desde Vigil no puede emparejar más dispositivos.
3. **Empareja un ordenador sin teléfono.** Elige la opción de ordenador: tras las mismas comprobaciones, el panel muestra el código de emparejamiento como texto para copiar y pegar en la app de escritorio de Vigil, válido durante 5 minutos, seguido de la misma aprobación de 6 dígitos.

**Red privada.** Vigil solo llega a este panel a través de la [red privada](#red-privada) del servidor, y el teléfono y el ordenador también tienen que estar en ella. La dirección que va en el código es la dirección de este servidor en esa red (con Tailscale, `https://<host>.<tailnet>.ts.net` cuando HTTPS está activado y, si no, `http://<100.x>:8095`), y el emparejamiento se rechaza hasta que la red esté lista. Las peticiones de Vigil desde cualquier otro lugar, internet pública incluida, se rechazan aunque vayan firmadas. La página de la app Vigil muestra el estado de la red y enlaza a la pestaña *Red privada*.

Los dispositivos emparejados aparecen en la misma página y se pueden revocar al instante; revocar un teléfono revoca también los ordenadores que autorizó. **Tipo de máquina** define la imagen que Vigil muestra para este servidor (Mac mini, iMac, portátil, mini PC, Raspberry Pi, NAS, VPS, nube y más): el panel lo detecta a partir de lo que el sistema ya expone, nada sale de la máquina, y puedes corregirlo. Cada acción de Vigil queda en el registro de auditoría. El protocolo completo está en [vigil-pairing.md](../vigil-pairing.md) (en inglés).

**Diagnóstico de acceso.** La tarjeta *Diagnóstico de acceso* muestra la dirección privada de este servidor, el dominio publicado, si el conector de Cloudflare está en ejecución, si la ventana de acceso está abierta, el último contacto autenticado y el último acceso rechazado. *Dirección del túnel Vigil* define el dominio de Cloudflare y la dirección (por defecto `vigil.<tu dominio>`) del túnel temporal que un dispositivo de administrador puede abrir desde la app (de 5 a 120 minutos; **Cerrar ahora** lo cierra antes), y si la app pide un código de 4 o 6 dígitos o lo deja opcional. El resumen que muestra la app incluye, por proyecto, el último despliegue y el estado del último reinicio, y la pestaña *Resumen* de cada proyecto tiene un acceso directo *Diagnóstico Vigil* a esta página.

## Dominios, proxies y cortafuegos

**Dominios y SSL → En este servidor** enumera los dominios que el servidor ya sirve mediante Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy o un túnel de Cloudflare, con el destino, la carpeta en el servidor, el certificado y el estado del DNS. **Enrutar un dominio** conecta un dominio a un contenedor, un puerto, una carpeta u otra dirección, mediante el Nginx del sistema o Nginx Proxy Manager (con su cuenta conectada; la contraseña se guarda cifrada). Apache, Caddy y los túneles creados fuera del panel son de solo lectura.

En **Red y cortafuegos → Cortafuegos**, «Quién puede llegar a cada servicio» muestra cada puerto en uso y te deja abrirlo a cualquiera, a la red local, solo a tu dirección, o cerrarlo. El SSH y tu propia vía de entrada al panel nunca se cortan. Los puertos publicados por Docker se saltan el cortafuegos y se señalan.

## Adaptarse a tu servidor

**Servidor → Hardware** muestra lo que el panel ha reconocido (distribución, máquina virtual o física, Docker, proxy, cortafuegos, sensores, monitor) y lo que falta. En los Mac Intel con el chip T2 (como el Mac mini de 2018) tienes que permitir el arranque externo y relajar el Secure Boot desde la recuperación de macOS; el Wi-Fi, el Bluetooth, el sonido y los ventiladores pueden necesitar el proyecto [t2linux](https://t2linux.org). El instalador impide la suspensión en los ordenadores sin batería.

Si el servidor no tiene IPv4 pública en una tarjeta de red (está detrás de un router), el panel le pregunta a `https://1.1.1.1/cdn-cgi/trace` cuál es su dirección pública. Define `XDC_NO_PUBLIC_LOOKUP=1` o `XDC_PUBLIC_IPS` para evitarlo.

## Pantalla de estado en el monitor del servidor

Con un monitor conectado directamente al servidor, en cada arranque aparece una página gráfica a pantalla completa, sin inicio de sesión, con el mismo aspecto que el panel: **el logotipo y el nombre que configuraste en el panel**, reloj, CPU, memoria, disco y red con gráficos, salud del sistema, discos, procesos, sitios y monitores, servicios, avisos, copias de seguridad y cómo llegar al panel. Es una página de solo lectura que sigue los datos en vivo cada 2 segundos y se adapta a cualquier resolución (de 1366×768 a 4K). Por defecto alterna entre tres páginas (resumen, gráficos y detalle, y visitas con sensores y almacenamiento); en **Ajustes → Pantalla del servidor** eliges las páginas, el tema, el idioma y la rotación. Se ejecuta en un Chromium en modo quiosco (el compositor `cage`), ambos instalados por el instalador; si la distribución no tiene Chromium, recurre a la consola de texto. La página solo se sirve en `127.0.0.1:8096`, nunca en la red. Sin escritorio ocupa tty1 (`Alt+F2` abre un inicio de sesión); con escritorio usa tty11 (`Ctrl+Alt+F1` o `F2` vuelve al escritorio). `sudo xdc-screen enable [auto|browser|text|window]`, `disable` o `status`; `enable window` abre en cambio una ventana tras iniciar sesión; `enable text` fuerza la consola de texto; instala sin ella con `XDC_SCREEN=0`. `sudo xdc-screen fit` ajusta el monitor conectado (se ejecuta solo cuando conectas o cambias un monitor). Opciones en `/etc/xdc-panel/panel.env`: `XDC_SCREEN_THEME` (azul, indigo, esmeralda, ambar, rubi, claro), `XDC_KIOSK_SCALE` y `XDC_KIOSK_FLAGS`.

## Copias del panel

En **Ajustes → Copias del panel** creas, descargas y restauras copias de la base de datos del panel (cuentas, ajustes, proyectos, dominios), la clave de cifrado, la marca y, opcionalmente, los archivos compartidos de los sitios (los archivos de más de 200 MB se dejan fuera). Se pueden proteger con contraseña (cifradas, mínimo 8 caracteres). Antes de cada actualización del panel se hace una copia automática y se guardan las 8 más recientes. No son las copias del código del panel que se describen más abajo.

## Actualizaciones del panel

El panel consulta el repositorio público en segundo plano: cada 5 minutos sin cuenta, cada 30 segundos con una cuenta de GitHub vinculada (usa ETag para ahorrar el límite de peticiones de GitHub). Si desactivas *Comprobar automáticamente y avisar*, se aplica el intervalo elegido en *Comprobar cada*. Cuando hay novedades, aparece **Actualización del panel disponible** con la lista de cambios, y no se instala nada sin tu aprobación, salvo que actives la instalación automática (más abajo). Cuando aceptas:

1. comprueba que haya al menos 128 MiB libres en la carpeta de datos y en la carpeta del panel;
2. descarga el commit exacto y **lo rechaza si faltan las firmas del autor**, sin tocar nada de lo que está en ejecución;
3. hace una copia de los datos del panel (las **Copias del panel** de arriba); **si no puede hacerla, la actualización se cancela**;
4. hace una copia del código, conservando las 3 copias de código más recientes, y sustituye solo `server/`, `web/`, `scripts/`, `requirements.txt` y los archivos de licencia y documentación;
5. instala las dependencias nuevas, prueba el arranque, reinicia y, **si algo falla, restaura la copia del código solo**.

**Los datos, sitios, dominios, bases de datos y ajustes nunca se tocan.** En *Ajustes → Actualizaciones del panel* puedes volver a una versión anterior con un clic o, en el servidor, volver a ejecutar el comando de instalación, que hace lo mismo. La misma página define el origen de las actualizaciones:

- **Commits de la rama** (por defecto): sigue la rama que indiques, `main` por defecto; cada commit aceptado es una versión nueva.
- **Versiones estables de GitHub**: sigue la última versión publicada en GitHub (ni borrador ni versión preliminar) cuya etiqueta tiene la forma `vX.Y.Z` e instala el commit de esa etiqueta.

*Instalar automáticamente* es opcional y viene desactivado: si lo activas, una actualización por delante de la versión instalada la instala el propio panel (solo en un servidor Linux con el panel como servicio systemd), una vez por versión y sin las versiones que rechazaste.

El número de versión aparece en el pie de página y en *Ajustes → Actualizaciones del panel*. Actualizar desde el panel no cambia la unidad systemd ni `panel.env`; si una versión los cambia, el [CHANGELOG](../../CHANGELOG.md) (en inglés) lo indica y solo tienes que volver a ejecutar el comando de instalación.

## Configuración

Archivo `/etc/xdc-panel/panel.env` (después: `sudo systemctl restart xdc-panel`):

| Variable | Por defecto | Descripción |
|---|---|---|
| `XDC_PORT` | `8095` | Puerto del panel. |
| `XDC_BIND` | `0.0.0.0` | Dirección de escucha. El acceso real se controla en Ajustes → Seguridad y sesiones (solo por túnel SSH por defecto). |
| `XDC_LANG` | `en` | Idioma por defecto del panel y de la pantalla del servidor (`en`, `pt`, `pt-br`, `es`, `fr`, `de`); lo define el instalador. |
| `XDC_CONSOLE_USER` | `xdcadmin` | Cuenta de Linux que usa el terminal del panel (sin contraseña ni clave SSH). |
| `XDC_BROWSE_ROOTS` | — | Carpetas que ofrece el explorador de carpetas del panel, separadas por `:`. |
| `XDC_ORIGIN` / `XDC_SECURE_COOKIE` | — / `0` | Para publicar detrás de HTTPS (`scripts/nginx-panel.conf.example`). |
| `XDC_DATA` | `/var/lib/xdc-panel` | Datos del panel (0700). |
| `XDC_SITES`, `XDC_APIS`, `XDC_WWW`, `XDC_STACKS` | `/srv/xdc/…` | Carpetas gestionadas. |
| `XDC_PUBLIC_IPS` | detectada | IP pública (lista separada por comas), si está detrás de NAT. |
| `XDC_TRUSTED_PROXY` | — | `cloudflare` cuando el panel está detrás de un Cloudflare Tunnel en esta máquina: usa `CF-Connecting-IP` como dirección del visitante (solo para las peticiones que vienen de esta máquina). |
| `XDC_CF_ACCESS_TEAM` / `XDC_CF_ACCESS_AUD` / `XDC_CF_ACCESS_USERS` | — | Inicio de sesión mediante **Cloudflare Access**: el panel verifica el token firmado de Cloudflare (firma, emisor, aplicación y caducidad) y abre la sesión del usuario del panel asociado al correo (`email=user,*=user`). Desactivado salvo que se definan las tres. |
| `XDC_ORIGIN` | — | Puede enumerar varios orígenes separados por comas (por ejemplo, la dirección pública y `http://127.0.0.1:8095`). |
| `XDC_SCREEN_SERVICES` | lista por defecto | Servicios en la pantalla del monitor, agrupados: `E-mail=postfix+dovecot,Tunnel=cloudflared`. Las unidades con fallos siempre se muestran. |
| `XDC_SCREEN_DISK_LABELS` / `XDC_SCREEN_MAX_SITES` | — / 30 | Nombres visibles para los puntos de montaje (`/srv/nas=NAS`) y cuántos dominios comprueba la pantalla. |
| `XDC_SCREEN_BACKUPS` / `XDC_SCREEN_TRAFFIC` | — | Archivos JSON escritos por tus propios scripts: copias hechas fuera del panel, y visitas, eventos de seguridad, cola de correo y salud de los discos. La tercera página del monitor (visitas, sensores, almacenamiento) lee los registros de Nginx salvo que `XDC_SCREEN_TRAFFIC` esté definido. |

## Seguridad

- Por defecto solo responde a través de un **túnel SSH**; el acceso directo es opcional y requiere tu contraseña, y una red privada (Tailscale y otras) también puede abrirlo.
- Cookie HttpOnly, CSRF, intentos limitados, 2FA y roles (administrador, operador, solo lectura). La consola, los archivos del servidor y el reinicio son solo para administradores.
- Los comandos son siempre listas de argumentos (nunca una shell) y las operaciones pasan por una cola auditada. En *Ajustes → Registro de auditoría* puedes exportar el registro completo (CSV) para guardarlo fuera del servidor.
- Lista de cambios por versión en [CHANGELOG.md](../../CHANGELOG.md) (en inglés).
- Los sitios y las APIs se ejecutan como usuarios de sistema aislados; las compilaciones nunca se ejecutan como root.
- Tokens, contraseñas SMTP y secretos 2FA se cifran en reposo; la clave vive fuera de la base de datos.
- Los errores de las operaciones se explican con la causa real y qué hacer.

<br/>

<img src="../assets/v1/footer-es.svg" width="100%" alt="XDC Keel, de X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>

<p align="center"><sub><a href="README.md">Volver al README</a> · © 2026 X Delta Core</sub></p>
