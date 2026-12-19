# Fase 4 · Ensayo aislado de Signum

Windows continúa con SQLite en 8183. La demo de web/compose.yaml usa 8182. El entorno de este directorio usa 8184, MariaDB en red privada y un volumen propio. No activar SOL ni programadores durante las pruebas. El VPS compartido con QPOS aún no se ha modificado.

## Ensayo automático de datos

Desde la raíz con Docker, PHP 8.3, PDO SQLite y MySQL, Composer instalado en web y el entorno virtual del proyecto. El ensayo usa puertos aleatorios en loopback, crea su propia clave y base temporal, simula el portal y elimina su contenedor al terminar.

```powershell
$env:TEST_MARIA_VERSION='10.6'
.\.venv\Scripts\python.exe -m unittest web.tests.ensayo_mariadb
$env:TEST_MARIA_VERSION='10.5'
.\.venv\Scripts\python.exe -m unittest web.tests.ensayo_mariadb
```

Comprueba el rechazo de una clave incorrecta y un destino ocupado, ensayo reversible, importación, idempotencia, códigos que solo difieren en mayúsculas, lecturas, etiquetas, avisos y restauración en otra base. Compara los volcados sin comentarios mediante SHA-256. La duración de escritura no predice el tiempo de navegación en SOL.

## Ensayo de la web

Con la imagen signum-ensayo:local ya construida y el puerto 8184 libre, ejecutar desde la raíz `.\.venv\Scripts\python.exe -m unittest web.tests.ensayo_compose`. El script genera sus propias variables, comprueba Laravel y Chromium y retira únicamente el proyecto temporal y sus volúmenes.

Usar un archivo de variables privado fuera del repositorio, con SIGNUM_APP_KEY de Laravel en formato base64 de 32 bytes aleatorios, SIGNUM_DB_PASSWORD y SIGNUM_ROOT_PASSWORD independientes. Mantener esos valores durante toda la vida del volumen. Usar solo cuentas ficticias. Desde la raíz, definir RUTA_PRIVADA con la ruta del archivo y ejecutar en Linux.

```sh
compose() { docker compose --env-file "$RUTA_PRIVADA" -f deploy/compose.signum.yaml "$@"; }
compose config --quiet
compose build web
compose up -d --wait db
compose run --rm --user www-data web php artisan migrate --force
compose run --rm --user www-data web php artisan signum:admin
compose up -d web
curl -fsS http://127.0.0.1:8184/up
compose exec --user www-data web php artisan schedule:list
```

Crear el administrador del ensayo en la base vacía. Para detener, usar `compose down` conservando los volúmenes. El perfil cola queda apagado. La imagen contiene PHP, Python y Chromium. El entorno de ensayo no se expone a Internet.

## Ensayo opcional de migración con datos ficticios

Este procedimiento queda fuera del despliegue en Contabo. Contabo será una instalación nueva con MariaDB vacía, volumen propio, APP_KEY nueva y un administrador creado en el VPS. No copiar la base, el archivo .env, los clientes, usuarios, credenciales SOL, documentos, adjuntos ni lecturas de Windows. El registro de clientes comenzará desde cero. Conservar intacta la instalación local.

1. Detener escritores, vaciar la cola y hacer una copia coherente con la función de respaldo de SQLite. Mantener la base original intacta y guardar su APP_KEY por un canal privado separado. Nunca copiar el archivo en caliente sin incorporar el WAL.
2. Preparar una base MariaDB dedicada, vacía y con migraciones de Laravel actualizadas. Usar InnoDB, modo estricto, DB_CONNECTION=mariadb y DB_COLLATION=utf8mb4_bin. Mantener la zona horaria UTC. Emplear la misma APP_KEY del origen, sin caché de configuración antigua. Mantener SIGNUM_VPS_SYNC y SIGNUM_SUNAT_LOCAL desactivados.
3. Desde web ejecutar `php artisan signum:importar-sqlite /ruta/privada/copia.sqlite` con una copia de solo lectura. Revisar recuentos. El ensayo revierte filas aunque puede avanzar los contadores AUTO_INCREMENT. El comando excluye sesiones, tokens de sesión persistente, cachés, colas y tablas técnicas. Requiere la versión actual del esquema de origen.
4. Solo para confirmar en destino vacío, repetir añadiendo `--aplicar`. Validar accesos, lecturas, etiquetas y recuentos antes de aceptar cambios de usuarios. Si falla antes del cambio de servicio, mantener el origen como única base activa. Si ya hubo escrituras nuevas, reconciliarlas antes de volver al origen.
5. Antes de producción, probar el respaldo cifrado externo y su restauración con la clave original, fijar objetivos de recuperación y retención, verificar HTTPS y acceso privado a la base, supervisar colas y medir CPU, RAM y duración con un único consumidor junto a QPOS. Probar el navegador con autorización antes de habilitar automatización. No usar el Cron de escritorio sobre las mismas cuentas.
