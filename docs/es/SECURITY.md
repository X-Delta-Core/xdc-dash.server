<p align="center"><a href="../../SECURITY.md"><img src="../assets/v1/lang-en-off.svg" height="34" alt="English"/></a>&nbsp;<a href="../pt-PT/SECURITY.md"><img src="../assets/v1/lang-pt-off.svg" height="34" alt="Português"/></a>&nbsp;<a href="../pt-BR/SECURITY.md"><img src="../assets/v1/lang-br-off.svg" height="34" alt="Português (Brasil)"/></a>&nbsp;<img src="../assets/v1/lang-es-on.svg" height="34" alt="Español (current)"/>&nbsp;<a href="../fr/SECURITY.md"><img src="../assets/v1/lang-fr-off.svg" height="34" alt="Français"/></a>&nbsp;<a href="../de/SECURITY.md"><img src="../assets/v1/lang-de-off.svg" height="34" alt="Deutsch"/></a></p>

<img src="../assets/v1/page-security-es.svg" width="100%" alt="XDC Keel · Seguridad — infórmalo en privado. Cómo comunicar una vulnerabilidad y qué pasa después."/>

# Política de seguridad

XDC Keel se ejecuta en el servidor que gestiona, con los permisos que necesita para cambiar ese servidor: servicios, sitios, cortafuegos, bases de datos y copias de seguridad. Un fallo en él puede importar más que un fallo en la mayoría de las aplicaciones web, así que los informes son bienvenidos y se toman en serio.

## Informar de una vulnerabilidad

**No abras una issue, una discusión ni un pull request públicos para una vulnerabilidad.**

Envía un correo a **operations@xdeltacore.com**, o un mensaje privado al autor en GitHub ([@Leonwardo](https://github.com/Leonwardo)), con:

- qué está afectado (el panel en `server/` o `web/`, el instalador en `scripts/install.sh`, las actualizaciones del panel, el emparejamiento de Vigil en la parte del panel) y la versión o el commit;
- los pasos para reproducirlo, o una prueba de concepto;
- qué gana un atacante y qué necesita antes (posición en la red, una cuenta con sesión iniciada y su rol, acceso al servidor…);
- si quieres que se te mencione, y con qué nombre.

Usa solo servidores de prueba. No accedas a datos que no sean tuyos, no perjudiques servidores de otras personas y danos un tiempo razonable para corregir el problema antes de hablar de él en público.

## Qué pasa después

1. Recibes un acuse de recibo.
2. Se reproduce el informe y se evalúa su gravedad.
3. La corrección se prepara en privado. Cuando el problema está en el protocolo de emparejamiento, se corrige a la vez en XDC Keel y en [Vigil](https://github.com/X-Delta-Core/xdc-vigil.server), porque ambos implementan el mismo [contrato](../vigil-pairing.md) (en inglés).
4. Se publica una versión y el [CHANGELOG](../../CHANGELOG.md) (en inglés) indica qué se corrigió. Los paneles instalados la ven en **Actualización del panel disponible**. Se te menciona si lo deseas.

## Alcance

Dentro del alcance: el panel y su interfaz (`server/`, `web/`), el instalador y desinstalador (`scripts/install.sh`), la actualización y la reversión del panel, la pantalla de estado (`xdc-screen`), el emparejamiento de Vigil y las peticiones firmadas de los dispositivos tal como están implementados en `server/vigil.py`, la red privada del servidor en `server/privatenet.py`, y cualquier cosa que permita a alguien:

- iniciar sesión, mantener una sesión o actuar sin las comprobaciones que aplica el panel: la cookie `xdc_session` (HttpOnly, SameSite=Strict, guardada solo como hash SHA-256), la cabecera `x-csrf-token` y la comprobación de Origin en cada cambio, el límite de 10 intentos por dirección en 15 minutos, los roles (administrador, operador, solo lectura) y la verificación en dos pasos (TOTP, con códigos de recuperación de un solo uso guardados solo como hashes);
- llegar al panel desde la red mientras está configurado solo para túnel SSH, o a través de la red privada después de haberlo desactivado;
- llegar a una ruta de dispositivos de Vigil desde fuera de la red privada del servidor, o conseguir que el panel ponga una dirección pública en un código de emparejamiento;
- ejecutar un comando a través de una shell, o escapar del usuario de sistema aislado de un sitio o una API;
- leer secretos que el panel guarda cifrados en reposo (tokens, contraseñas SMTP, secretos 2FA, sellados con una clave en `secret.key` fuera de la base de datos) o valores de `.env` que nunca vuelven al navegador;
- conseguir que el panel instale código distinto del commit exacto que se confirmó, o saltarse las comprobaciones que se hacen antes de que una actualización sustituya nada;
- añadir un dispositivo de Vigil, hacerse pasar por uno o mantenerlo emparejado sin la contraseña del administrador, la 2FA y el código de 6 dígitos coincidente descritos en la [arquitectura](architecture.md#emparejamiento-con-vigil).

**Vigil y la red privada.** Las rutas de Vigil nunca se exponen a internet pública. La app solo habla con el panel a través de la red privada del servidor (Tailscale recomendada, NetBird, ZeroTier, la red local u otra VPN), la dirección de un código de emparejamiento es siempre privada, y las rutas de dispositivos responden 403 a cualquier dirección fuera de los rangos de esa red, incluso con una firma válida. Por eso una clave de dispositivo robada no basta por sí sola: el atacante también tiene que estar en la red privada.

Fuera del alcance: problemas que ya requieren root en el servidor, ataques a GitHub, Cloudflare u otros servicios con los que habla el panel, e informes de escáneres automáticos sin un caso que funcione.

Sobre las líneas `XDC-SIG`: son una marca de autoría que la licencia prohíbe eliminar, comprobada al arrancar por `server/provenance.py`. Son un SHA-256 del autor y de la ruta del archivo, no una firma criptográfica, así que por sí solas no dicen nada sobre si el código es seguro. Una actualización del panel confía en el commit exacto que confirmaste en GitHub y, si lo activas en **Ajustes → Actualizaciones del panel**, en una firma del commit verificada por GitHub.

Los problemas del propio Vigil van a la misma dirección; su política propia está en el `SECURITY.md` del [repositorio de Vigil](https://github.com/X-Delta-Core/xdc-vigil.server).

## Versiones compatibles

XDC Keel está en la fase 0.x (hoy, 0.9.2). Las correcciones de seguridad van a la última versión de la rama `main`, a la que cualquier panel instalado puede actualizarse desde **Ajustes → Actualizaciones del panel** o volviendo a ejecutar el comando de instalación. Las versiones anteriores no reciben correcciones por separado.

<br/>

<img src="../assets/v1/footer-es.svg" width="100%" alt="XDC Keel, de X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
