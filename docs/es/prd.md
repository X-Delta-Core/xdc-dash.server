<p align="center"><a href="../prd.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/prd.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/prd.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<img src="../assets/v1/lang-es-on.svg" height="34" alt="Español (current)"/>&nbsp;<a href="../fr/prd.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/prd.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-prd-es.svg" width="100%" alt="XDC Keel · Requisitos de producto — para qué sirve y qué debe hacer. Problema, usuarios, objetivos, requisitos, métricas y roadmap."/>

Requisitos de producto de XDC Keel 0.9.2 (antes XDC Control). Esta página dice para qué sirve el producto y qué debe seguir haciendo. Las funciones enumeradas son las que hay hoy en el código; lo planificado se marca como tal. Cómo está construido está en [Arquitectura](architecture.md); cómo se ve, en el [Design system](design-system.md).

<a name="problema"></a>
<img src="../assets/v1/prd-es-01.svg" width="100%" alt="01 — Problema"/>

Gestionar tu propio servidor Linux significa hacer malabares con muchas herramientas y comandos distintos: sesiones SSH, archivos de Nginx, certificados, Docker, unidades systemd, reglas de cortafuegos, volcados de bases de datos, copias de seguridad, registros. Cada cambio se escribe a mano, nada muestra la máquina entera de una vez, y un error (una regla de cortafuegos, un `rm` equivocado, un despliegue fallido) es fácil de cometer y difícil de deshacer.

Las alternativas habituales renuncian cada una a algo. Los paneles de control alojados necesitan un servicio externo o una cuenta. Los paneles grandes se adueñan del servidor y sustituyen lo que ya había. SSH a pelo da control total, pero ni visión de conjunto ni red de seguridad.

**XDC Keel pone el servidor entero en una sola pantalla, instalado en el propio servidor, y nunca cambia nada sin la confirmación de la persona.**

<a name="usuarios"></a>
<img src="../assets/v1/prd-es-02.svg" width="100%" alt="02 — Usuarios"/>

| Quién | Situación | Qué necesita |
|---|---|---|
| **Desarrollador independiente o freelance** | Un VPS alquilado para sus sitios y APIs | Publicar desde GitHub, dominios y HTTPS, copias de seguridad, sin aprender cada herramienta |
| **Equipo pequeño o empresa** | Un servidor en la oficina o en casa, a menudo detrás de un router o de CGNAT | Varias cuentas con roles, 2FA, un registro de auditoría, acceso desde cualquier lugar sin abrir puertos |
| **Administrador con experiencia** | Servidores que ya ejecutan Docker, Nginx u otros proxies | Una visión de conjunto y atajos seguros que respeten lo que ya hay, y descubrimiento de solo lectura del resto |
| **Responsable de guardia** (con Vigil, en desarrollo) | Lejos del ordenador | Estado, alertas y algunas acciones rápidas en el teléfono o el escritorio |

Roles en el panel: **administrador** (todo, incluidos la consola y los ajustes de acceso), **operador** (operaciones del día a día) y **solo lectura** (`server/accounts.py:24`).

<a name="objetivos-y-no-objetivos"></a>
<img src="../assets/v1/prd-es-03.svg" width="100%" alt="03 — Objetivos y no objetivos"/>

| Objetivos | No objetivos |
|---|---|
| Ver el estado del servidor en cinco segundos y actuar desde el mismo sitio | Gestionar muchos servidores desde un solo panel (cada servidor tiene su propio Keel; Vigil los reúne) |
| Publicar sitios y APIs desde GitHub con reversión | Sustituir Nginx, Docker o un proxy existente |
| Mantener el servidor seguro por defecto: acceso solo por túnel, confirmaciones, auditoría, secretos cifrados | Un servicio alojado o una cuenta con X Delta Core |
| Mantener los datos seguros: copias cifradas, incrementales y probadas | Ser un servidor genérico de sincronización de archivos o de correo |
| Seguir siendo ligero: un proceso, cinco dependencias de Python, sin paso de compilación | Código abierto: el código es público y de uso gratuito, pero no se puede modificar ni revender |
| Actualizarse sin riesgo y poder deshacer cualquier actualización | Servidores Windows o macOS (solo para desarrollo) |

<a name="funciones-actuales"></a>
<img src="../assets/v1/prd-es-04.svg" width="100%" alt="04 — Funciones actuales"/>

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

| Área | Qué hace hoy |
|---|---|
| **Resumen y monitorización** | CPU, memoria, disco, red y carga en vivo (Server-Sent Events cada 5 s); monitores de disponibilidad; alertas por correo, Telegram, Discord, Slack, Microsoft Teams, ntfy, Gotify o un webhook firmado; ventanas de mantenimiento; visitas a cada sitio a partir de los registros de Nginx, sin cookies ni scripts; calidad de internet |
| **Servidor** | Procesos, hardware y temperaturas, perfiles de optimización (reversibles), mantenimiento y limpieza, tareas programadas, acceso SSH con salvaguardas contra el bloqueo, lista de comprobación de servidor listo, pantalla de estado en el propio monitor del servidor |
| **Sitios y apps** | Estáticos, Node.js, PHP, Python, Docker Compose y ASP.NET desde GitHub; apps full-stack; versiones atómicas con reversión; historial de despliegues; editor de `.env`; métricas, comprobaciones de salud, tareas programadas y auditoría de seguridad por proyecto; enlaces de vista previa; estados sin conexión, en desarrollo y apagado |
| **APIs protegidas** | Gateway con claves, ámbitos, límites de peticiones y aislamiento por usuario |
| **Bases de datos** | PostgreSQL y MariaDB, en el host o en Docker: tablas, datos, estructura, consola SQL, usuarios, importación y exportación, una base de datos por proyecto, migración de MariaDB → PostgreSQL, volcados programados |
| **Contenedores y servicios** | Docker y stacks de Compose, un catálogo de aplicaciones listas, vinculación de una app Compose existente a Git, servicios systemd |
| **Dominios y SSL** | Dominios principales y subdominios, Let's Encrypt, gestión de Cloudflare (DNS, caché, protección, certificados, estadísticas), Cloudflare Tunnel, enlaces públicos temporales, acceso privado por proyecto, dominios ya servidos por otros proxies |
| **Red y cortafuegos** | UFW y firewalld, puertos expuestos con una nota de protección y acciones recomendadas, Fail2ban y direcciones bloqueadas, un servidor TURN para videollamadas |
| **Consola** | Un terminal real y un explorador de archivos tipo SFTP en el navegador; solo administradores, con contraseña, auditado, se cierra tras 20 minutos sin pulsaciones |
| **Copias de seguridad** | restic y rclone a un disco local, otro servidor o la nube; varias tareas y destinos; cifradas, incrementales; clave de recuperación; prueba de restauración programada (mensual por defecto); espacio usado y libre en cada destino |
| **Cuentas y panel** | Roles, 2FA TOTP (opcionalmente obligatoria), sesiones, una red privada para el servidor (Tailscale y otras), exportación de la auditoría, seis idiomas de interfaz, personalización de marca, autoactualizaciones con reversión (versiones estables o cada commit, instalación automática opcional), recorrido guiado |

<a name="requisitos-no-funcionales"></a>
<img src="../assets/v1/prd-es-05.svg" width="100%" alt="05 — Requisitos no funcionales"/>

| Requisito | Regla que el producto mantiene | Cómo se cumple hoy |
|---|---|---|
| **Seguridad de los cambios** | Nada cambia en el servidor sin una confirmación explícita; las acciones destructivas piden confirmación con el foco en «Cancelar» | Confirmaciones, cola de trabajos auditada, listas de argumentos en lugar de shells |
| **Alcance** | No es accesible desde la red hasta que el propietario lo decide | Solo por túnel por defecto; el acceso directo necesita la contraseña del administrador |
| **Seguridad en reposo** | Los secretos nunca se guardan en texto plano ni se devuelven al navegador | Fernet con la clave fuera de la base de datos; scrypt para las contraseñas |
| **Responsabilidad** | Cada operación e inicio de sesión queda registrado y se puede exportar | Tabla `audit`, exportación CSV/JSON de hasta 100 000 filas |
| **Reversibilidad** | Cada actualización del panel y cada despliegue se pueden deshacer | Copias antes de cada actualización, restauración si falla la prueba de arranque, despliegues por versiones |
| **Respeto por el servidor** | Nunca sustituye software instalado de otra forma; datos, sitios y ajustes sobreviven a las actualizaciones y a la desinstalación salvo que se pida `--purge` | El descubrimiento es de solo lectura; las actualizaciones solo sustituyen código y documentación |
| **Huella** | Un proceso, pequeño y limitado | Cinco dependencias de Python, `MemoryMax=768M`, `CPUQuota=60%`, modo de efectos ligero en máquinas pequeñas |
| **Accesibilidad** | Utilizable con teclado, lectores de pantalla y preferencias del sistema | Anillos de foco, `aria-invalid`, movimiento y transparencia reducidos, acentos con contraste comprobado, objetivos táctiles de 44 px |
| **Idiomas** | Cada pantalla en el idioma de la persona | Inglés, portugués (Portugal y Brasil), español, francés y alemán; el texto de origen es portugués, el inglés tiene un diccionario completo, el portugués de Brasil se deriva del portugués mediante reglas, y español, francés y alemán recurren al inglés en lo que falta; algunas páginas más nuevas (por ejemplo *Ajustes → App Vigil*) aún muestran texto en portugués en los demás idiomas |
| **Integridad** | El panel solo se ejecuta con el código de su autor | `XDC-SIG` comprobado al arrancar y antes de cada actualización |
| **Compatibilidad** | Linux con systemd y Python 3.11+ | Validado en Ubuntu Server 24.04; Debian, Fedora, RHEL, Rocky, Alma, Arch y Alpine preparados |

<a name="metricas"></a>
<img src="../assets/v1/prd-es-06.svg" width="100%" alt="06 — Métricas"/>

El panel no envía telemetría, así que aquí no hay cifras de uso que mostrar. Estas son las medidas que se exigen al producto, comprobadas en pruebas y en servidores de prueba; los valores son objetivos, no resultados medidos.

| Medida | Objetivo | Cómo se comprueba |
|---|---|---|
| De la instalación al primer inicio de sesión | Un comando, con la clave de instalación impresa al final | Instalador en una máquina virtual nueva con Ubuntu Server 24.04 |
| Actualización del panel fallida | La versión anterior vuelve a funcionar sin ningún paso manual | La prueba de arranque y la restauración en `panel_apply`; `install.sh` restaura si falla la importación |
| Tiempo para ver el estado | Resumen dibujado primero con las métricas y el resto completándose después | El resumen carga las métricas antes que las lecturas más lentas |
| Confianza en la restauración | Una copia que se prueba, no solo que se hace | Prueba de restauración programada (mensual por defecto) |
| Pruebas automáticas | Cada pull request pasa el conjunto de pruebas | `python -m unittest discover -s tests` en GitHub |
| Mínimo de accesibilidad | Ningún texto por debajo de 11 px, objetivos táctiles de 44 px, foco visible | Puntos 12.1, 12.11 y 12.17 de la auditoría de interfaz del roadmap |

<a name="roadmap"></a>
<img src="../assets/v1/prd-es-07.svg" width="100%" alt="07 — Roadmap"/>

<img src="../assets/v1/prd-roadmap-es.svg" width="100%" alt="Roadmap 0.9 de docs/roadmap-0.9.md: doce áreas con el número de puntos y de puntos P1 en cada una."/>

El plan detallado está en [roadmap-0.9.md](../roadmap-0.9.md) (en portugués): doce áreas, cada punto con tamaño S, M o L y prioridad de P1 a P3. El tema de la 0.9 es **«ver el estado y actuar sin buscar»**. De la 0.9.0 a la 0.9.2 llegaron el nuevo menú con Monitorización y Copias de seguridad, estados de sitio coherentes, más canales de alerta y ventanas de mantenimiento, el aviso antes de que termine una sesión, visitas para cada sitio, un servidor TURN gestionado, un canal de versiones estable con instalación automática opcional, comprobaciones de espacio en disco y de copia de datos antes de actualizar el panel, y diagnóstico de acceso de Vigil ([CHANGELOG](../../CHANGELOG.md), en inglés).

Queda para la 1.0, por orden: restaurar una base de datos desde la copia automática, un historial de copias visible, reglas de alerta por métrica, passkeys, una paleta de comandos con acciones, atajos por proyecto, hacer estable el canal predeterminado (desde la 0.9.2 existe como opción), reparar lo que una actualización del panel no cambia, y documentación e interfaz con los mismos números. **La 1.0 llega cuando el instalador y las actualizaciones estén validados en varias distribuciones.**

<a name="emparejamiento-con-vigil"></a>
<img src="../assets/v1/prd-es-08.svg" width="100%" alt="08 — Emparejamiento con Vigil"/>

<img src="../assets/v1/vigil-es.svg" width="100%" alt="Vigil — app de escritorio y móvil, en desarrollo. La app compañera de XDC Keel: los servidores siempre a la vista en macOS, Windows y Android, con iOS más adelante, por un canal cifrado."/>

**Vigil** es la app compañera (en desarrollo): una vista pequeña de todos los servidores en el escritorio y una app para el teléfono con estado, alertas y acciones rápidas. La parte de Keel sigue [vigil-pairing.md](../vigil-pairing.md) (en inglés) y está en `server/vigil.py` y en *Ajustes → App Vigil*; la propia app es un prototipo, en desarrollo. Requisitos que cumple el emparejamiento:

| # | Requisito |
|---|---|
| V1 | Un servidor solo se añade mediante un código mostrado en su propio Keel: un QR para un teléfono (120 s), o texto para pegar en la app de escritorio cuando no hay teléfono (5 minutos). El administrador debe tener activada la verificación en dos pasos y vuelve a introducir la contraseña y el código 2FA; una sesión abierta desde Vigil no puede emparejar, y solo el administrador que generó el código puede aprobarlo |
| V2 | Cada dispositivo tiene su propia clave Ed25519 en el almacén seguro de la plataforma; Keel solo guarda claves públicas |
| V3 | El teléfono fija la clave pública de Keel a partir del QR y aborta si la respuesta no está firmada con ella |
| V4 | Cada emparejamiento termina con el mismo código de 6 dígitos en ambas pantallas, confirmado en Keel |
| V5 | Tras el emparejamiento, cada petición va firmada, ligada a una ventana de tiempo de 60 s y se usa una sola vez; sin tokens bearer |
| V6 | Los dispositivos reciben un rol (operador o administrador); las acciones solo para administradores siguen siendo solo para administradores |
| V7 | Cada dispositivo aparece en *Ajustes → App Vigil* y se puede revocar al instante; revocar un teléfono revoca los escritorios que delegó |
| V8 | Los fallos se auditan y se limitan por dirección |
| V9 | Antes del emparejamiento, el panel ofrece la propia app: un código QR para el APK de Android y las descargas para Windows y macOS, directamente desde la última versión de Vigil en GitHub; el iPhone llega en una fase posterior |
| V10 | Keel le dice a Vigil qué tipo de máquina es el servidor, detectado localmente y corregible por el administrador |
| V11 | Vigil solo habla con Keel a través de la red privada del servidor (*Ajustes → Red privada*: Tailscale recomendada, NetBird, ZeroTier, la red local u otra VPN) a la que también se unen los dispositivos: el código siempre lleva una dirección privada, y las rutas de dispositivos rechazan las peticiones desde fuera de esa red, aunque vayan firmadas |

Cómo funciona el protocolo está dibujado en [Arquitectura → Emparejamiento con Vigil](architecture.md#emparejamiento-con-vigil).

<br/>

<img src="../assets/v1/footer-es.svg" width="100%" alt="XDC Keel, de X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
