# Signum SOL en Contabo

Esta instalación usa `buzon.erpfcs.com` en el VPS que aloja QPOS. No se copia ningún dato de Windows. QPOS y su base conservan sus contenedores y volúmenes. La composición de Signum usa otra MariaDB, su propio volumen y el proxy compartido `proxynet`.

Al desplegar el commit `4a0ca31`, la imagen se construyó en el VPS, se aplicaron las migraciones y arrancaron `signum-sol-db-1` y `signum-sol-web-1`. La base registró cero usuarios, clientes, documentos y archivos antes de crear el administrador. Chromium abrió una página ficticia. `https://buzon.erpfcs.com/up` y `/ingresar` respondieron HTTP 200 con certificado válido, la página mostró Signum y QPOS siguió en ejecución. El commit `913a12e` incorporó el CSS del ingreso: `/signum.css` responde HTTP 200 y Chromium aplica los estilos. El propietario creó el administrador desde su terminal; se comprobaron un administrador y cero clientes, documentos, archivos, revisiones y trabajos. El perfil de automatización permanece apagado.

## Estado comprobado antes del despliegue

- DNS de `buzon.erpfcs.com` hacia el VPS. El proxy anuncia `erpfcs.com` y `*.erpfcs.com` para QPOS; el contenedor Signum anuncia el nombre exacto.
- Certificado público de `erpfcs.com` con SAN `*.erpfcs.com`, vigente hasta el 22 de febrero de 2027. Programar su renovación antes de esa fecha y verificarla desde el dominio.
- 50 GB libres en `/` y 5.8 GiB de RAM total al inspeccionar el host. No hay swap. Un solo consumidor de cola es el punto de partida.
- QPOS ocupa los puertos 80, 443 y 3306. Signum no publica puertos propios ni usa la base de QPOS.

## Instalación nueva

Trabajar desde una copia limpia del commit publicado en `/opt/signum`. Mantener `/root/signum-sol.env` fuera del repositorio. El script `python3 deploy/crear_entorno_vps.py` crea ese archivo una sola vez con permisos 0600; aborta si ya existe. Nunca imprimirlo ni regenerar la clave sobre datos existentes.

```bash
cd /opt/signum
python3 deploy/crear_entorno_vps.py
docker compose --env-file /root/signum-sol.env -f deploy/compose.prod.yaml config --quiet
docker compose --env-file /root/signum-sol.env -f deploy/compose.prod.yaml build web
docker compose --env-file /root/signum-sol.env -f deploy/compose.prod.yaml up -d --wait db
docker compose --env-file /root/signum-sol.env -f deploy/compose.prod.yaml run --rm --user www-data web php artisan migrate --force
docker compose --env-file /root/signum-sol.env -f deploy/compose.prod.yaml run --rm --user www-data web php artisan signum:admin
docker compose --env-file /root/signum-sol.env -f deploy/compose.prod.yaml up -d web
```

`signum:admin` pregunta por el correo y la contraseña en el terminal del administrador. No compartir esa contraseña en chat ni almacenarla en un archivo del proyecto. El comando solo crea el usuario cuando la tabla de usuarios está vacía. No ejecutar `signum:demo` ni `signum:importar-sqlite`.

Antes de registrar clientes, verificar que `/up` responde, que el certificado del subdominio es válido, que aparece el ingreso de Signum y que QPOS sigue respondiendo. Contar `users`, `clientes`, `documentos` y `documento_archivos` en la base nueva sin mostrar filas ni secretos: debe haber un administrador y cero registros en las otras tablas. Revisar `docker compose ps` y logs limitados de Signum. Una prueba de Chromium con página ficticia permite verificar el navegador sin entrar a SUNAT.
Comprobar también que `/signum.css`, `/panel.css` y `/panel.js` responden desde el dominio; un HTML correcto con CSS ausente deja el ingreso sin diseño.

## Actualizar el código

Publicar primero el commit en GitHub y verificar que `main` apunta al hash esperado. En la instalación existente, ejecutar:

```bash
ssh root@89.116.28.143
bash /opt/signum/web/actualizar_vps.sh
```

Para instalar el script por primera vez en un VPS que aún tenga un commit anterior, ejecutar una sola vez `cd /opt/signum && git pull --ff-only origin main`, tras comprobar que el árbol está limpio. Desde entonces basta el comando anterior. El script exige `/opt/signum`, la rama `main`, el remoto esperado, un árbol limpio y el archivo de entorno privado; hace `fetch` y avance rápido, comprueba Compose y la base, construye la imagen, pone la web en mantenimiento, migra y verifica `/up`. Si la cola o el programador estaban activos, los detiene y los vuelve a crear tras la verificación. No activa la automatización por sí mismo.

Cuando existan clientes o documentos, el script exige haber comprobado un respaldo externo cifrado y su restauración. Después de esa comprobación, ejecutar `bash /opt/signum/web/actualizar_vps.sh --respaldo-verificado`. El argumento confirma una comprobación humana; el script no crea ni valida ese respaldo. Si falla después de `artisan down`, deja el sitio en mantenimiento para revisar el error antes de ejecutar `artisan up`. Comprobar el hash publicado, `docker compose ps`, `schedule:list` y `queue:failed` tras una actualización con automatización activa. Nunca usar `compose down --volumes`: borraría la base y los adjuntos de Signum.

## Programación

El horario diario de SUNAFIL se activa por separado en **Configuración → Sincronización diaria**. Usa la misma cola y programador del VPS y requiere `SIGNUM_SUNAFIL=true` en el entorno, además de habilitar la casilla en cada cliente autorizado. El resultado por cliente aparece al seleccionar **SUNAFIL** en **Automatización**.

La cola y el programador se detienen con `SIGTERM`. Si una actualización anterior quedó esperando el apagado de la cola con la configuración antigua, se puede solicitar el cierre normal con `docker kill --signal=TERM signum-sol-cola-1` desde otra terminal. Esperar a que termine el actualizador antes de recrear los servicios.

La instalación inicial usa `SIGNUM_VPS_SYNC=false` y no inicia el perfil `automatizacion`. Después de validar un cliente autorizado en Linux, establecer el ID interno del administrador en `SIGNUM_VPS_ADMIN_ID` y activar `SIGNUM_VPS_SYNC=true` en el archivo privado. Reiniciar `web` y arrancar **una sola** instancia de `cola` y `programador` con el perfil `automatizacion`. Comprobar `php artisan schedule:list` y `php artisan queue:failed`. No instalar el Cron de escritorio. La revisión automática usa la frecuencia elegida por cliente; de inicio todos quedan en manual. El administrador también puede activar desde Configuración un horario diario común en hora de Perú para todos los clientes activos con credenciales; mientras esté activo, sustituye las frecuencias individuales. Guardar el horario no activa por sí mismo el perfil de automatización.

## Respaldo y operación

### Visor temporal del acceso SUNAT

El servicio `visual` permanece apagado por defecto y no se anuncia en el proxy. Publica noVNC únicamente en `127.0.0.1:6080` del VPS. La conexión se hace por túnel SSH desde la PC. El visor permite ver e intervenir en una sesión real de Chromium. Evitar grabaciones y cerrar el visor al terminar. Cualquier persona con acceso local al VPS mientras esté activo podría ver la ventana.

Xvfb usa un socket Unix en un volumen que solo comparten `visual` y `web`. Escucha en ese socket con `-ac`, TCP deshabilitado y MIT-SHM desactivado: los contenedores no comparten el espacio IPC que requiere esa extensión. Si noVNC muestra `Failed to connect to server`, revisar `docker compose ... logs --tail=40 visual`. Un `Connection refused` hacia `127.0.0.1:5900` indica que x11vnc no arrancó. Tras reconstruir el visor, comprobar primero una página ficticia visible desde `web` antes de iniciar SOL.

El navegador del visor recibe la política `TranslateEnabled=false` desde su imagen. Se puede comprobar en `chrome://policy` en una pestaña del navegador remoto. Si hay una revisión asistida abierta, esperar a que termine antes de reconstruir el visor.

x11vnc usa `-noshm` y completa el arranque antes de que se inicie websockify. Si el visor falla al arrancar, `logs visual` conserva el error de inicio.

Tras actualizar la web con `web/actualizar_vps.sh`, reconstruir el visor desde `/opt/signum` con la imagen base actualizada:

```bash
docker compose --env-file /root/signum-sol.env -f deploy/compose.prod.yaml --profile diagnostico build visual
docker compose --env-file /root/signum-sol.env -f deploy/compose.prod.yaml --profile diagnostico up -d --force-recreate --no-deps visual
```

En una terminal PowerShell de la PC, mantener abierto `ssh -N -L 6080:127.0.0.1:6080 root@89.116.28.143`. Entrar al panel como administrador y pulsar **Sincronizar con visor** en la bandeja del cliente. El progreso ofrece **Abrir visor noVNC**. El botón ejecuta el flujo asistido de `signum:ver-acceso`. Solo se permite una revisión en el visor a la vez.

Para usar el modo asistido desde una sesión SSH, ejecutar el comando siguiente con el ID interno del cliente. El administrador configurado en `SIGNUM_VPS_ADMIN_ID` debe existir y estar activo.

```bash
docker compose --env-file /root/signum-sol.env -f deploy/compose.prod.yaml --profile diagnostico exec -T visual php artisan signum:ver-acceso ID_INTERNO
```

No compartir capturas, códigos ni contenido de la sesión. La sincronización puede modificar lecturas en SOL. Al terminar, detener el servicio con `docker compose --env-file /root/signum-sol.env -f deploy/compose.prod.yaml --profile diagnostico stop visual` y cerrar el túnel SSH. No usar `down --volumes`.

Antes de registrar clientes reales, definir destino externo cifrado, retención y una restauración de prueba de la base, el volumen `storage` y `/root/signum-sol.env`. Sin la misma `SIGNUM_APP_KEY`, las claves SOL cifradas no se recuperan. Restringir el acceso al archivo de entorno y a las copias. Vigilar disco, memoria, cola, errores de revisión y caducidad del certificado. Mantener una sola revisión de SUNAT a la vez hasta medir la carga junto a QPOS.
