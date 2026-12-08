<p align="center"><a href="../../README.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/README.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/README.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<img src="../assets/v1/lang-es-on.svg" height="34" alt="Español (current)"/>&nbsp;<a href="../fr/README.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/README.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<div align="center">

<img src="../assets/v1/header-es.svg" width="100%" alt="XDC Keel — panel de gestión para servidores Linux, instalado en la propia máquina. Nunca cambia nada sin tu confirmación."/>

<br/><br/>

<a href="#instalar"><img src="../assets/v1/btn-install-es.svg" height="46" alt="Instalar"/></a>&nbsp;
<a href="#funciones-en-movimiento"><img src="../assets/v1/btn-features-es.svg" height="46" alt="Funciones"/></a>&nbsp;
<a href="#modelo-de-seguridad"><img src="../assets/v1/btn-security-es.svg" height="46" alt="Seguridad"/></a>

</div>

> **Estado: versión 0.9.1 (fase 0.x).** Funciona y está en uso, pero todavía evoluciona deprisa y puede cambiar entre versiones. La versión 1.0 llegará cuando el instalador y las actualizaciones estén validados en varias distribuciones. Lo que cambió en cada versión está en el [CHANGELOG](../../CHANGELOG.md) (en inglés).
>
> **Nuevo nombre.** XDC Keel es el nuevo nombre de XDC Control, y el repositorio es ahora [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server); la antigua dirección `xdc-dash.server` redirige aquí. El servicio (`xdc-panel`), las carpetas (`/opt/xdc-panel`, `/var/lib/xdc-panel`, `/etc/xdc-panel`) y todos los comandos de abajo mantienen sus nombres. Las instalaciones existentes no necesitan nada: pasan solas a la nueva dirección en su próxima actualización.

<a name="que-es"></a>
<img src="../assets/v1/sec-01-es.svg" width="100%" alt="01 — Qué es"/>

**XDC Keel es un panel de administración para un servidor Linux, instalado en ese mismo servidor.** Muestra la máquina en tiempo real, despliega sitios y aplicaciones directamente desde GitHub, gestiona dominios y HTTPS, bases de datos, contenedores y el cortafuegos, hace copias de seguridad de todo y abre un terminal y un explorador de archivos en tu navegador. Se ejecuta como un único servicio ligero en la máquina que gestiona, por defecto solo se abre por un túnel SSH y nunca cambia nada sin tu confirmación.

Está pensado para quien gestiona su propio servidor Linux, ya sea un VPS alquilado o una máquina en casa o en una oficina detrás de un router, y quiere un solo lugar para vigilarlo, publicar en él y mantenerlo seguro, sin entregárselo a un servicio externo.

<a name="funciones-en-movimiento"></a>
<img src="../assets/v1/sec-02-es.svg" width="100%" alt="02 — Funciones en movimiento"/>

<sub>Grabado en una instancia local de desarrollo solo con datos de demostración: el nombre de la máquina, las direcciones y las cuentas se sustituyen por valores de demostración, y el nombre de la marca está configurado como XDC Keel en Ajustes. Esa instancia se ejecuta en Windows, así que las funciones que necesitan Linux (el motor del cortafuegos, Docker, el terminal) muestran su estado vacío. La interfaz grabada está en inglés.</sub>

<img src="../assets/v1/flow-install-es.svg" width="100%" alt="01 — Instalación y primer acceso. El instalador se ejecuta en el servidor; la primera visita crea el administrador con la clave de instalación. Instalador reproducido, acceso grabado."/>

<img src="../assets/v1/flows/installer.gif" width="100%" alt="Reproducción del instalador: el comando curl ejecuta install.sh, se elige el idioma y aparecen los pasos: preparar el sistema, obtener el repositorio, instalar las dependencias de Python, crear la cuenta de la consola, aplicar las optimizaciones seguras, iniciar el servicio y configurar la pantalla de estado, terminando con ALL SET — DASHBOARD RUNNING, el comando del túnel SSH, la dirección que hay que abrir y la clave de instalación."/>
<sub>El instalador se ejecuta en un servidor Linux, así que esta parte es una reproducción y no una grabación de pantalla: <code>docs/brand/tools/record_installer.py</code> dibuja un terminal con los mensajes que <code>scripts/install.sh</code> escribe en una primera instalación, y se niega a generarlo si el script deja de escribirlos. La salida de los gestores de paquetes entre pasos se omite; usuario, dirección y clave de instalación son valores de demostración.</sub>

<img src="../assets/v1/flows/first-login.gif" width="100%" alt="Primer acceso: la pantalla de configuración pide un nombre de usuario, la contraseña dos veces y la clave de instalación, después crea el administrador y abre el resumen."/>

<img src="../assets/v1/flow-overview-es.svg" width="100%" alt="02 — Resumen y monitorización. Gráficos de CPU, memoria, disco y red en vivo que se desplazan con cada nueva muestra."/>

<img src="../assets/v1/flows/overview-monitoring.gif" width="100%" alt="Resumen: tarjetas de CPU, memoria, disco, red, swap y sitios con gráficos en vivo, el intervalo cambiado a una hora y, más abajo, los paneles de procesador, memoria, tráfico de red, disco y servidor listo."/>

<img src="../assets/v1/flow-deploy-es.svg" width="100%" alt="03 — Despliegue desde GitHub. Pega un repositorio, comprueba el acceso, deja que el panel detecte el stack y elige cómo se accede."/>

<img src="../assets/v1/flows/deploy-github.gif" width="100%" alt="Asistente de nuevo proyecto: se pega y comprueba un repositorio público de GitHub, el panel detecta un sitio HTML estático, se le da nombre al proyecto, se elige el acceso por IP y puerto del servidor y se muestran los pasos de ejecución y revisión. La grabación se detiene antes de crear el proyecto."/>

<img src="../assets/v1/flow-domains-es.svg" width="100%" alt="04 — Dominios y HTTPS. Dominios principales, certificados, los dominios que ya se sirven en el servidor y la guía del token de Cloudflare."/>

<img src="../assets/v1/flows/domains-https.gif" width="100%" alt="Dominios y SSL: las pestañas En este servidor, Certificados y Dominios principales, el diálogo Conectar dominio principal con Cloudflare u otro proveedor de DNS, y la guía que explica cómo crear el token de Cloudflare."/>

<img src="../assets/v1/flow-firewall-es.svg" width="100%" alt="05 — Cortafuegos y Docker. Nota de protección, superficie expuesta y acciones recomendadas; Docker se instala desde el panel."/>

<img src="../assets/v1/flows/firewall-docker.gif" width="100%" alt="Red y cortafuegos: nota de protección, estado del cortafuegos, puertos públicos y conexiones, después las acciones recomendadas, la superficie expuesta, los orígenes más activos y los bloqueos; luego la página Contenedores ofrece instalar Docker."/>

<img src="../assets/v1/flow-console-es.svg" width="100%" alt="06 — Terminal web y archivos. Un terminal real y un explorador de archivos en el navegador, para administradores, registrados en la auditoría. Capturas de la 0.9."/>

<table><tr>
<td width="50%"><img src="../screenshots/10-consola.jpg" width="100%" alt="Versión anterior: la consola del servidor con un terminal abierto en una máquina virtual de prueba"/></td>
<td width="50%"><img src="../screenshots/11-ficheiros.jpg" width="100%" alt="Versión anterior: el explorador de archivos del servidor con las carpetas de la raíz"/></td>
</tr></table>
<sub>El terminal y el explorador de archivos necesitan Linux, así que se muestran con capturas tomadas en una máquina virtual de prueba.</sub>

<img src="../assets/v1/flow-backups-es.svg" width="100%" alt="07 — Copias de seguridad. Motor de copias, tareas automáticas y destinos: un disco local, otro servidor o la nube."/>

<img src="../assets/v1/flows/backups.gif" width="100%" alt="Copias de seguridad: estado de la protección, el motor restic y rclone, tareas automáticas, destinos, recuperación con una clave existente, volcados de bases de datos y la prueba de restauración automática, y después el diálogo para elegir un destino local, otro servidor o la nube."/>

<a name="todo-lo-que-gestiona"></a>
<img src="../assets/v1/sec-03-es.svg" width="100%" alt="03 — Todo lo que gestiona"/>

<p>
<img src="../assets/v1/feat-overview-es.svg" width="49%" alt="Resumen y monitorización: CPU, memoria, disco, red y carga en gráficos en vivo, alertas y visitas a los sitios."/>
<img src="../assets/v1/feat-server-es.svg" width="49%" alt="Servidor: procesos, hardware, perfiles de optimización, mantenimiento, tareas programadas, accesos SSH y disponibilidad."/>
</p>
<p>
<img src="../assets/v1/feat-sites-es.svg" width="49%" alt="Sitios y apps: estáticos, Node.js, PHP, Python, Docker y ASP.NET desde GitHub, con reversión."/>
<img src="../assets/v1/feat-apis-es.svg" width="49%" alt="APIs protegidas: gateway con claves, ámbitos, límites de peticiones y aislamiento por usuario."/>
</p>
<p>
<img src="../assets/v1/feat-db-es.svg" width="49%" alt="Bases de datos: PostgreSQL y MariaDB con tablas, consola SQL, usuarios y copias programadas."/>
<img src="../assets/v1/feat-containers-es.svg" width="49%" alt="Contenedores y servicios: Docker, stacks de Compose, un catálogo de contenedores listos y servicios systemd."/>
</p>
<p>
<img src="../assets/v1/feat-domains-es.svg" width="49%" alt="Dominios y SSL: Cloudflare o wildcard, Cloudflare Tunnel, subdominios en un paso y Let's Encrypt."/>
<img src="../assets/v1/feat-network-es.svg" width="49%" alt="Red y cortafuegos: UFW y firewalld, puertos expuestos, Fail2ban y una configuración recomendada."/>
</p>
<p>
<img src="../assets/v1/feat-console-es.svg" width="49%" alt="Consola: un terminal real y un explorador de archivos tipo SFTP, auditado, solo para administradores."/>
<img src="../assets/v1/feat-backups-es.svg" width="49%" alt="Copias de seguridad: copias cifradas e incrementales con restic a la nube, otro disco u otro servidor."/>
</p>

Cada área, con sus opciones, límites y capturas, se describe en la **[guía completa](guide.md)**: llegar a un servidor sin IP pública, Cloudflare Tunnel y los permisos del token, variables y bases de datos de los proyectos, ASP.NET, la pantalla de estado en el monitor del servidor, las copias del panel y los ajustes de `panel.env`.

| Documento | Qué contiene |
|---|---|
| **[Guía](guide.md)** | Cada área del panel, su configuración y sus comandos |
| **[Arquitectura](architecture.md)** | Componentes, flujo de peticiones, datos, seguridad y firmas, actualizaciones del panel, túneles y el protocolo de emparejamiento de [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server), con diagramas |
| **[Design system](design-system.md)** | Color, tipografía, forma, componentes, iconos, estados y movimiento, tomados del código de la interfaz |
| **[Requisitos de producto](prd.md)** | Problema, usuarios, objetivos, funciones por área, requisitos no funcionales, métricas y roadmap |
| **[Protocolo de emparejamiento de Vigil](../vigil-pairing.md)** (en inglés) | El contrato entre el panel y la app [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server): oferta por QR, reclamación, confirmación de 6 dígitos, peticiones firmadas y la API de dispositivos |
| **[Changelog](../../CHANGELOG.md)** (en inglés) · **[Contribuir](CONTRIBUTING.md)** | Todas las versiones desde la 0.1.0 · cómo proponer una mejora |
| **[Política de seguridad](SECURITY.md)** | Cómo informar de una vulnerabilidad en privado, qué pasa después y qué entra en el alcance |

<a name="requisitos"></a>
<img src="../assets/v1/sec-04-es.svg" width="100%" alt="04 — Requisitos"/>

| Requisito | Detalle |
|---|---|
| **Sistema** | Un servidor Linux con **systemd** |
| **Python** | **3.11 o superior** |
| **Acceso** | Un usuario con `sudo`, y SSH desde tu ordenador al servidor |
| **Validado en** | **Ubuntu Server 24.04**, en una máquina virtual y en las pruebas automáticas de GitHub |
| **Preparado, aún sin validar** | Debian, Fedora, RHEL, Rocky, Alma, Arch y Alpine. Si pruebas alguno, cuéntanos cómo te ha ido |
| **Cuentas** | Ninguna. El repositorio es público; solo hace falta un token de lectura para un espejo o fork privado ([guía](guide.md#token-de-lectura-solo-repositorios-privados)) |

<a name="instalar"></a>
<img src="../assets/v1/sec-05-es.svg" width="100%" alt="05 — Instalar"/>

Ejecuta en el servidor:

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh | sudo bash
```

El instalador instala las dependencias, crea el entorno de Python, registra el servicio `xdc-panel`, crea la **cuenta Linux de la consola** (`xdcadmin`, con sudo, sin contraseña y sin inicio de sesión por SSH), aplica optimizaciones seguras del sistema y comprueba que el panel responde. También ofrece conectar el servidor a Tailscale, su red privada: pide una clave de autenticación, o lee `XDC_TAILSCALE_AUTHKEY`, y `XDC_TAILSCALE=0` lo omite. El servidor también puede unirse más tarde desde el panel, iniciando sesión en Tailscale en el navegador. Si una actualización falla, **restaura sola la versión anterior**. Al final muestra **ALL SET — DASHBOARD RUNNING** (en portugués, «TUDO PRONTO — DASHBOARD ATIVO») con la versión instalada, el comando de reenvío de puertos ya rellenado (usuario e IP del servidor), la dirección que hay que abrir y la **clave de instalación**.

Las opciones como fijar un commit, omitir las optimizaciones del sistema o elegir otro puerto están en los [comandos útiles](guide.md#comandos-útiles).

<a name="primeros-pasos"></a>
<img src="../assets/v1/sec-06-es.svg" width="100%" alt="06 — Primeros pasos"/>

1. **Abre el túnel.** En tu ordenador, en un terminal que dejes abierto:

   ```bash
   ssh -L 8095:127.0.0.1:8095 USER@SERVER-IP
   ```

2. **Crea el administrador.** Abre **http://127.0.0.1:8095**, pega la clave de instalación y elige un nombre de usuario y una contraseña. Después la clave se borra y la pantalla de configuración no vuelve a aparecer. Para ver la clave antes de crear el administrador: `sudo cat /var/lib/xdc-panel/setup-token`.
3. **Haz el recorrido.** El botón de la brújula de arriba explica cada página y cada diálogo; dentro de cualquier diálogo, el botón **?** explica lo que estás viendo.
4. **Completa la lista.** **Servidor listo** enumera lo que aún falta, como la verificación en dos pasos en el panel, un canal de alertas probado y una clave de recuperación de las copias guardada.
5. **Publica un primer proyecto.** **Sitios y apps → Nuevo proyecto**, pega un repositorio de GitHub y sigue el asistente (mira la grabación de arriba).
6. **Llega desde cualquier lugar.** Sin IP pública, usa Tailscale, un enlace público temporal o Cloudflare Tunnel ([guía](guide.md#llega-a-tu-servidor-desde-cualquier-lugar)).

¿Prefieres abrir el panel sin el túnel? En **Ajustes → Seguridad → Acceso al panel** elige *Acceso directo* (te pide la contraseña). El inicio de sesión siempre es obligatorio; se recomiendan HTTPS y restringir tu IP en el cortafuegos. O configura una red privada en **Ajustes → Red privada** (se recomienda Tailscale): entonces el panel también se abre a través de ella, con inicio de sesión y verificación en dos pasos.

<a name="modelo-de-seguridad"></a>
<img src="../assets/v1/sec-07-es.svg" width="100%" alt="07 — Modelo de seguridad"/>

**Vive en tu servidor.** XDC Keel se ejecuta como un servicio en la máquina que gestiona. No hay servicio externo ni cuenta que crear: el panel, sus datos (`/var/lib/xdc-panel`, modo 0700) y sus ajustes (`/etc/xdc-panel/panel.env`) se quedan en el servidor.

**Por defecto solo se abre por un túnel SSH.** El puerto 8095 no responde a la red hasta que eliges *Acceso directo* en **Ajustes → Seguridad**, que te pide la contraseña. Con una red privada configurada en **Ajustes → Red privada**, el panel también se abre a través de esa red, con inicio de sesión y verificación en dos pasos, salvo que lo desactives.

**Nunca cambia nada sin tu confirmación.** Cada operación pasa por una cola auditada, cualquier acción peligrosa pide confirmación y los comandos se ejecutan siempre como listas de argumentos, nunca a través de una shell. El registro de auditoría se puede exportar (CSV) para guardarlo fuera del servidor.

| Capa | Qué la protege |
|---|---|
| Inicio de sesión | Cookie HttpOnly, protección CSRF, intentos limitados, verificación en dos pasos y roles (administrador, operador, solo lectura); las sesiones se listan y se pueden cerrar |
| Consola | Solo administradores; pide tu contraseña, queda auditada y se cierra sola tras 20 minutos sin pulsaciones |
| Sitios y APIs | Cada uno se ejecuta como un usuario de sistema aislado; las compilaciones nunca se ejecutan como root |
| Secretos | Tokens, contraseñas SMTP y secretos 2FA se cifran en reposo, con la clave fuera de la base de datos; los valores de `.env` nunca vuelven al navegador |
| Cortafuegos | El SSH queda garantizado antes de activar el bloqueo, y el panel rechaza reglas que te dejarían sin acceso |
| Actualizaciones | El commit exacto se rechaza si faltan las firmas del autor; si algo falla después de instalar, la versión anterior se restaura sola |

¿Has encontrado una vulnerabilidad? No abras una issue pública: envía un mensaje privado al autor en GitHub ([@Leonwardo](https://github.com/Leonwardo)) o sigue la [política de seguridad](SECURITY.md).

<a name="actualizar-y-desinstalar"></a>
<img src="../assets/v1/sec-08-es.svg" width="100%" alt="08 — Actualizar y desinstalar"/>

**Desde el panel.** El panel consulta el repositorio público en segundo plano, cada 5 minutos sin cuenta o cada 30 segundos con una cuenta de GitHub vinculada. Cuando hay commits nuevos, **Actualización del panel disponible** muestra la lista de cambios. Al aceptarla, descarga el commit exacto y comprueba sus firmas, hace una copia de los datos y del código del panel, sustituye solo `server/`, `web/`, `scripts/` y los archivos de licencia y documentación, prueba el arranque y reinicia. **Los datos, sitios, dominios, bases de datos y ajustes nunca se tocan.** En **Ajustes → Actualizaciones del panel** puedes elegir el canal, exigir firmas verificadas por GitHub y volver a una versión anterior con un clic. Antes de cada actualización se hace una copia del panel, y se guardan las 8 más recientes.

**Desde el servidor.** Volver a ejecutar el comando de instalación hace lo mismo y lo mantiene todo intacto.

| Situación | Comando |
|---|---|
| Instalar o actualizar | `curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh \| sudo bash` |
| Quitar el panel, conservar datos y sitios | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall` |
| **Quitarlo todo** (el servidor vuelve a su estado anterior) | `curl -fsSL …/install.sh \| sudo bash -s -- --uninstall --purge` |

`…/install.sh` es la dirección completa del primer comando. Con el panel instalado también puedes usar el archivo local: `sudo bash /opt/xdc-panel/scripts/install.sh --uninstall --purge`.

`--purge` borra el panel, sus datos, los sitios y APIs que publicó (servicios, vhosts de Nginx, contenedores `xdc-*`), las cuentas `xdc-*` y `xdcadmin`, y los ajustes de cron, sudo, SSH, Fail2ban y del kernel que escribió. Los paquetes (Nginx, Docker, PHP, Node…) y el cortafuegos se quedan; para restablecer el cortafuegos: `sudo ufw reset`.

<a name="preguntas-frecuentes"></a>
<img src="../assets/v1/sec-09-es.svg" width="100%" alt="09 — Preguntas frecuentes"/>

<details>
<summary><b>¿Mi servidor necesita una IP pública?</b></summary>

No. A un servidor detrás de un router o de CGNAT se puede llegar mediante Tailscale, un enlace público temporal (sin cuenta, dominio ni puertos abiertos) o Cloudflare Tunnel con tu propio dominio. El panel muestra todas las direcciones de cada proyecto y quién puede abrirlas. Consulta [Llega a tu servidor desde cualquier lugar](guide.md#llega-a-tu-servidor-desde-cualquier-lugar).
</details>

<details>
<summary><b>¿Tocará los sitios y contenedores que ya tengo en el servidor?</b></summary>

Muestra lo que ya se ejecuta: aplicaciones Docker y los dominios servidos por Nginx, Nginx Proxy Manager, Traefik, Apache, Caddy o un túnel de Cloudflare. Puede vincular una aplicación Docker Compose existente a Git y enrutar dominios mediante el Nginx del sistema o Nginx Proxy Manager; Apache, Caddy y los túneles creados fuera del panel son de solo lectura. Las actualizaciones del panel nunca tocan datos, sitios, dominios, bases de datos ni ajustes.
</details>

<details>
<summary><b>¿Qué pasa si una actualización sale mal?</b></summary>

La actualización prueba el arranque después de instalar; si algo falla, la versión anterior se restaura sola. También puedes volver atrás con un clic en **Ajustes → Actualizaciones del panel**, o restaurar una de las copias del panel hechas antes de cada actualización.
</details>

<details>
<summary><b>¿Qué distribuciones son compatibles?</b></summary>

Está validado en Ubuntu Server 24.04. El instalador también prepara Debian, Fedora, RHEL, Rocky, Alma, Arch y Alpine, que todavía no están validadas.
</details>

<details>
<summary><b>¿En qué idiomas está la interfaz?</b></summary>

Inglés (por defecto), portugués de Portugal y de Brasil, español, francés y alemán. El inglés y el portugués cubren todo el panel; en los demás idiomas, lo que falte se muestra en inglés. Cada persona elige en la pantalla de inicio de sesión o en **Ajustes → General**.
</details>

<details>
<summary><b>¿Puedo ejecutarlo en Windows o macOS?</b></summary>

Solo para desarrollo. En Windows el panel muestra datos reales del equipo, y las operaciones de Linux (consola, cortafuegos, cron…) no están disponibles. Consulta [Contribuir](CONTRIBUTING.md#desarrollo).
</details>

<details>
<summary><b>¿Por qué los comandos siguen diciendo <code>xdc-panel</code>?</b></summary>

XDC Keel es el nuevo nombre de XDC Control. El repositorio es ahora `xdc-keel.server` (la dirección antigua redirige), pero el servicio, las carpetas y los comandos mantienen sus nombres para que las instalaciones y los scripts existentes sigan funcionando.
</details>

<details>
<summary><b>¿Es código abierto?</b></summary>

No. El código es público para leerlo y gratuito para usarlo, también dentro de una empresa, bajo la XDC Source-Available License 1.0; no se puede modificar, revender, redistribuir ni ofrecer como servicio. Consulta [Licencia](#licencia).
</details>

<a name="vigil"></a>
<img src="../assets/v1/sec-10-es.svg" width="100%" alt="10 — Vigil, en desarrollo"/>

<a href="https://github.com/X-Delta-Core/xdc-vigil.server"><img src="../assets/v1/vigil-es.svg" width="100%" alt="Vigil — app de escritorio y móvil, en desarrollo. La app compañera de XDC Keel: los servidores siempre a la vista en macOS, Windows y Android, con iOS más adelante, por un canal cifrado."/></a>

**[Vigil](https://github.com/X-Delta-Core/xdc-vigil.server) (en desarrollo)** es la app compañera de XDC Keel: una vista pequeña de todos los servidores en el escritorio y una app para el teléfono con estado, alertas y acciones rápidas. En *Ajustes → App Vigil* el panel primero ofrece instalarla: un código QR descarga la app de Android desde la última versión de Vigil en GitHub, con las descargas para Windows y macOS al lado; el iPhone llega en una fase posterior. Después, un servidor solo se añade escaneando el código QR que muestra su propio XDC Keel o, para un ordenador sin teléfono, pegando un código válido durante 5 minutos. Ambos necesitan un administrador con la verificación en dos pasos, que escribe la contraseña y el código de 6 dígitos y después aprueba el dispositivo, y a partir de ahí cada petición va firmada por el dispositivo. Vigil solo funciona a través de la red privada del servidor (*Ajustes → Red privada*), a la que también se unen el teléfono y el ordenador: Tailscale (recomendada), NetBird, ZeroTier, la red local u otra VPN. Las peticiones de Vigil desde internet pública se rechazan, aunque vayan firmadas. El panel también le dice a Vigil qué tipo de máquina es el servidor, para que la app pueda mostrarlo. La parte del panel ya está lista; la app es un prototipo, todavía en desarrollo, y su código es público en [X-Delta-Core/xdc-vigil.server](https://github.com/X-Delta-Core/xdc-vigil.server). Paso a paso: [Guía → App Vigil](guide.md#app-vigil); cómo funciona el emparejamiento: [Arquitectura → Emparejamiento con Vigil](architecture.md#emparejamiento-con-vigil); el protocolo completo que comparten el panel y la app: [docs/vigil-pairing.md](../vigil-pairing.md) (en inglés).

<a name="licencia"></a>
<img src="../assets/v1/sec-11-es.svg" width="100%" alt="11 — Licencia"/>

El código es **público para que cualquiera lo lea y lo use gratis**, también dentro de una empresa, bajo la [XDC Source-Available License 1.0](../../LICENSE). No es código abierto: **no se puede modificar, revender, redistribuir ni ofrecer como servicio**, y no se pueden quitar las firmas del autor.

- Cada archivo de código lleva una firma `XDC-SIG` y el panel las comprueba al arrancar; sin ellas **no arranca**.
- ¿Quieres proponer una mejora? Abre un pull request: firma el [CLA](CLA.md) una vez (un bot te lo pide en el propio PR), las pruebas se ejecutan solas y el PR queda pendiente hasta que el autor lo revisa y lo acepta. Consulta [Contribuir](CONTRIBUTING.md).
- «X Delta Core», «XDC», «XDC Keel» (antes «XDC Control») y el logotipo identifican este producto y no pueden usarse para otro.

<br/>

<img src="../assets/v1/footer-es.svg" width="100%" alt="XDC Keel, de X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>

<p align="center"><sub>© 2026 X Delta Core · autor <a href="https://github.com/Leonwardo">@Leonwardo</a> · imágenes generadas por <code>build_docs_assets.py</code> y <code>build_docs_pages.py</code>, grabaciones por <code>record_flows.py</code> y <code>record_installer.py</code> en <code>docs/brand/tools/</code></sub></p>
