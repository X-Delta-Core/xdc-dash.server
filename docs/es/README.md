<p align="center"><a href="../../README.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/README.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/README.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<img src="../assets/v1/lang-es-on.svg" height="34" alt="Español (current)"/>&nbsp;<a href="../fr/README.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/README.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-translation-en.svg" width="100%" alt="XDC Keel — panel de administración para servidores Linux, instalado en el propio servidor."/>

# XDC Keel

**Panel de administración para servidores Linux, instalado en la propia máquina.** Observa el servidor en tiempo real, publica sitios y aplicaciones desde GitHub, gestiona dominios y HTTPS, bases de datos, contenedores y cortafuegos, con terminal y archivos en el navegador.

<img src="../assets/v1/flows/overview-monitoring.gif" width="100%" alt="Vista general de XDC Keel con gráficos en vivo (datos de demostración)"/>

> **Nuevo nombre:** XDC Keel es el nuevo nombre de XDC Control. El repositorio se llama ahora [`X-Delta-Core/xdc-keel.server`](https://github.com/X-Delta-Core/xdc-keel.server) (la dirección antigua `xdc-dash.server` redirige aquí). El servicio (`xdc-panel`), las carpetas y los comandos mantienen sus nombres; las instalaciones existentes pasan solas a la nueva dirección en la próxima actualización.

> Esta es una guía resumida. La documentación completa y de referencia está en [inglés](../../README.md).

## Instalar (un comando)

Requisitos: Linux con systemd, Python 3.11 o superior y un usuario con `sudo`. Probado en Ubuntu Server 24.04.

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh | sudo bash
```

## Abrir el panel

Por seguridad, el panel solo se abre por un túnel SSH. En tu equipo:

```bash
ssh -L 8095:127.0.0.1:8095 USER@SERVER-IP
```

Después abre **http://127.0.0.1:8095** y pega la clave de instalación que muestra el instalador.

## Qué hace

- Resumen en vivo: CPU, memoria, disco, red y alertas.
- Sitios y aplicaciones (estáticos, Node.js, PHP, Python, Docker) con versiones y reversión.
- Dominios, subdominios, HTTPS y bases de datos PostgreSQL y MariaDB.
- Cortafuegos, Fail2ban, copias cifradas, usuarios y 2FA.

## Acceder desde cualquier lugar

¿Sin IP pública? Usa Tailscale, el **enlace público temporal** de cada proyecto o **Cloudflare Tunnel** en *Dominios y SSL* (token con Zone · DNS · Edit y Account · Cloudflare Tunnel · Edit). Los registros de correo nunca se tocan.

![Cómo acceder a un proyecto](../screenshots/13-how-to-access.jpg)

## Actualizar y quitar

Actualiza desde el panel o repitiendo el comando de instalación. Para quitar el panel conservando los datos:

```bash
curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-keel.server/main/scripts/install.sh | sudo bash -s -- --uninstall
```

## Variables .env, bases de datos y ASP.NET

Cada proyecto tiene la pestaña **Entorno** para el `.env` (se queda solo en el servidor, permisos 600; los valores nunca vuelven al navegador), creación de una base MariaDB o PostgreSQL con cuenta propia e importación de `.sql`/`.sql.gz`. Los proyectos ASP.NET se publican con `dotnet publish`. Detalles en el [README en inglés](../guide.md#project-configuration-databases-and-aspnet).

En la tarjeta del dominio, **Gestionar en Cloudflare** reúne token, seguridad, caché, DNS, bloqueos, estadísticas y acceso por correo. Los permisos del token están en el [README en inglés](../guide.md#managing-cloudflare-from-the-panel).

## Licencia

Código público y de uso gratuito bajo la [XDC Source-Available License 1.0](../../LICENSE): no se puede modificar, revender ni redistribuir.

© 2026 X Delta Core

<img src="../assets/v1/footer-en.svg" width="100%" alt="XDC Keel by X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
