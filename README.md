# Signum SOL · Web, escritorio y worker

Consulta el [PRD y avance por fases](PRD.md).

## Elegir cómo iniciar

| Modalidad | Inicio en Windows | Datos |
| --- | --- | --- |
| [Web local Laravel 12](web/README.md) | `web\iniciar_web.cmd` y [abrir el buzón](http://127.0.0.1:8183) | SQLite en `web/database/signum.sqlite`, clave en `web/.env` |
| Escritorio | `iniciar_panel.cmd` | MariaDB y `.env` de la raíz |
| Docker Compose | Entorno experimental de desarrollo en 8182 | Volumen aparte, sin conexión SUNAT |

La web permite registrar y archivar clientes, restaurarlos desde Configuración, gestionar trabajadores desde Configuración, asignarles clientes y consultar las dos bandejas. El administrador puede sincronizar manualmente o con verificación. La primera lectura se comparte con el equipo y conserva el autor y la hora. El usuario confirmó la sincronización real desde la web local, incluidos correos con sus PDF. La [fase 4](deploy/ENSAYO.md) se prueba por separado con MariaDB y datos ficticios.

Para [consultar el mensaje y sus adjuntos](web/README.md#mensaje-y-adjuntos), pulsa el asunto. La sincronización web importa el cuerpo y adjuntos pendientes en la misma sesión. SOL puede marcar como leídos los correos consultados. Se comprobó una notificación real con un PDF adjunto y otro enlazado. El enlace en el texto descarga la copia privada del sistema.

En la web, [Sincronizar todos](web/README.md#sincronizar-clientes) permite elegir clientes, seguir el avance y activar avisos de finalización. Al registrar o editar un cliente se define si es manual o se programa en el VPS.

El [resumen](web/README.md#resumen-y-bandeja-unificada) muestra pendientes e incidencias recientes. **Todos los correos** combina ambas bandejas de los clientes visibles para cada usuario.

Abre **Clientes** para buscar por nombre o RUC y gestionar cada cuenta desde su fila. El administrador puede [importar varios clientes desde una plantilla CSV](web/README.md#directorio-e-importación-de-clientes) y editar o eliminar accesos desde **Configuración**.

### Retomar la web en otra PC

La web permite filtrar con una fila de etiquetas de colores importadas de SUNAT y marcar toda una bandeja como leída para el equipo. Consulta [etiquetas y lectura compartida](web/README.md#etiquetas-y-lectura-compartida) antes de usar la acción masiva, que también afecta a documentos fuera del filtro.

En un clon existente, cierra el servidor local y revisa `git status -sb`. Con `main` limpio ejecuta `git pull --ff-only`. Si el clon es nuevo, sigue los pasos de Python y Chromium de la sección de Windows de abajo. Para la web no hace falta crear la base de escritorio ni instalar XAMPP.

Con PHP 8.3 o posterior de la serie 8 y Composer disponibles en PowerShell, desde la raíz ejecuta los comandos siguientes. El lanzador detecta PHP automáticamente. Para verificar el entorno sin iniciar otro servidor usa `.\web\iniciar_web.cmd --check`.

```powershell
composer install --working-dir=web
.\web\iniciar_web.cmd
```

El primer arranque solicita un administrador propio. No hay cuentas precargadas. Para recuperar una instalación web existente, conserva por separado una copia coherente de SQLite y el `APP_KEY` original. No regeneres esa clave. Los datos de escritorio requieren su propia base y `MASTER_KEY`. Git no transporta estas bases ni secretos.

Consulta [la guía web](web/README.md) antes de sincronizar. El servidor PHP integrado es solo local. La integración con el ERP sigue pendiente. La [instalación nueva en Contabo](deploy/CONTABO.md) ya sirve la web en `buzon.erpfcs.com` con MariaDB vacía, volumen propio, APP_KEY nueva y un administrador creado; la programación sigue desactivada. No se copiaron la base, el archivo .env, los clientes, usuarios, credenciales SOL, documentos, adjuntos ni lecturas de Windows. El registro de clientes comenzará desde cero. La instalación local permanece intacta.

## Programa de escritorio y worker

El sistema reúne notificaciones y mensajes de SUNAT de varios clientes en una base MySQL o MariaDB. El panel permite revisar los asuntos, las fechas y los indicadores de adjuntos. El worker también puede ejecutarse desde la línea de comandos sin abrir el panel.

| Componente | Estado |
| --- | --- |
| SUNAT | Ambas bandejas probadas con cuentas autorizadas. Hay casos de paginación incompleta en el portal. |
| Panel local | Registro de clientes, sincronización normal o asistida, búsqueda, filtros y lectura independiente por registro. |
| SUNAFIL | Casilla web con consulta manual y horario diario independiente del VPS. Deshabilitado de forma predeterminada. La programación se probó con datos ficticios. |
| VPS | Web y MariaDB nuevas en Contabo. [Cola web con frecuencia por cliente](web/README.md#cola-web-del-vps) preparada y desactivada. La plantilla del CLI es independiente. |
| Próximas etapas | Web en el VPS, aplicación móvil y avisos de ingresos nuevos sin duplicados. |

## Continuar desde otra PC con Windows

**Si ya tienes el repositorio**, cierra la ventana del panel, abre PowerShell en la carpeta del proyecto y revisa `git status -sb`. En `main` sin cambios locales, ejecuta `git pull --ff-only`. Si hay cambios o divergencia, consérvalos y revisa las diferencias antes de integrar. Mantén el entorno, el motor de base de datos y la clave existentes. Si ya usabas el lanzador, vuelve a abrir `iniciar_panel.cmd`.

**Si tienes una copia sin historial Git**, clona en una carpeta nueva y compara las dos copias antes de trasladar cualquier archivo local.

**Para una instalación nueva**, usa Git y Python 3.14 o 3.13. Con Python 3.13 sustituye `py -3.14` por `py -3.13` en PowerShell.

```powershell
git clone https://github.com/rafaelatilano02-boop/correo_sunat.git
Set-Location correo_sunat
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Para una instancia local nueva, elegir una de estas opciones antes de iniciar el panel.

- **MariaDB portátil sin XAMPP**. Descargar [el ZIP winx64 de MariaDB 10.11.20](https://archive.mariadb.org/mariadb-10.11.20/winx64-packages/), comprobar el SHA-256 con sha256sums.txt y extraerlo dentro de `storage`. Debe quedar `storage/mariadb-10.11.20-winx64/bin/mysqld.exe`. No requiere instalar un servicio ni modificar Laragon.
- **XAMPP**. Comprobar que incluya `mysqld.exe` y `mysql_install_db.exe` en `C:\xampp\mysql\bin`. Se usa si falta el directorio bin portátil.

Mantener el mismo motor para una base existente. Antes de cambiar de versión, hacer un respaldo lógico y planificar la migración.
Ejecutar `.\iniciar_panel.cmd` desde el clon limpio **antes de crear un archivo .env**. Si ya se dispone de una base propia, seguir la configuración de BD de la sección de Linux y abrir el panel con `.\.venv\Scripts\python.exe panel.py`.

El clon contiene código y documentación. Para transferir clientes se necesitan un respaldo privado de la base y la clave maestra original. No subir estos archivos a GitHub. [AGENTS.md](AGENTS.md) reúne el contexto técnico y los pendientes para continuar en Codex.

## Panel local de prueba

Comprueba que la ventana diga **Signum SOL** y que aparezca **Tema** debajo de **Registrar cliente**. Si aún dice «Buzón SOL», cierra la ventana anterior y abre el lanzador de la carpeta actualizada. Una instalación nueva mostrará cero clientes.

En este equipo, abrir `iniciar_panel.cmd` para usar la instancia local aislada de MariaDB (127.0.0.1, puerto 33971). No modifica las bases de XAMPP ni las de Laragon. El lanzador arranca la instancia si está detenida y deja el motor en ejecución al salir. Para otra instalación con .env y BD ya preparados, ejecutar `python panel.py`. Requiere Chromium de escritorio. La sesión se autoriza al iniciar la ventana de Playwright, dura hasta cuatro horas y se cierra al cerrar el panel. Cualquier persona que pueda ejecutar el proyecto con esa cuenta de Windows puede entrar. No publicar este panel en Internet. Proteger .env, storage/mysql-local (incluye la credencial de administración en .panel-local) y el directorio de trabajo. Respaldar BD y clave maestra por separado.

Registrar un RUC, guardar y pulsar Sincronizar. El panel inicia con descargas desactivadas y solo sincroniza SUNAT. Cada alta entra con visto_por_humano=0 y notificado_usuario=0 aunque SOL la indique leída. Marcar leído solo modifica visto_por_humano en el ERP para ese registro. Los contadores muestran pendientes por RUC y bandeja. El panel muestra resúmenes, sin enviar alertas externas. Esperar a que termine la sincronización antes de cerrar.

En bases del esquema anterior respaldar primero y ejecutar una vez `sql/migrate_bandejas.sql` con permisos ALTER antes de actualizar el worker. Clasifica los registros previos como notificaciones. Revisar si hubo importaciones manuales de mensajes. La identidad es entidad, RUC, tipo_bandeja y codigo_notificacion. En una instalación nueva usar únicamente --init-db.

## Archivos

```text
.
├── .env.example
├── .gitignore
├── README.md
├── AGENTS.md
├── web/                    (Laravel y worker local SQLite)
├── deploy/sunat.crontab
├── iniciar_panel.cmd
├── local_db.py
├── panel.py
├── static/
│   ├── panel.css
│   └── panel.js
├── templates/panel.html
├── sunat_visual.py
├── main.py
├── requirements.txt
├── sql/
│   ├── schema.sql
│   └── migrate_bandejas.sql
├── src/
│   ├── config.py
│   ├── database/db.py
│   ├── security/crypto.py
│   ├── scraper/
│   │   ├── base_provider.py
│   │   └── providers/
│   │       ├── sunat_buzon.py
│   │       └── sunafil_casilla.py
│   └── utils/logger.py
└── tests/
    ├── test_cli.py
    ├── test_inbox_ui.py
    ├── test_paginacion.py
    ├── test_panel.py
    └── test_worker.py
```

Se generan .env, .venv/, logs/bot.log, storage/locks/, storage/debug/{entidad}/ y storage/pdf/{entidad}/{ruc}/. Mantener todo fuera del directorio público de Laravel.

## Instalación en Linux

1. Usar Python 3.10 o posterior y un usuario dedicado. Desde el directorio del proyecto ejecutar

```bash
cd /opt/correo_sunat
umask 077
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install --with-deps chromium
cp -n .env.example .env
chmod 600 .env
python -m unittest discover -s tests -v
```

La instalación de dependencias del sistema puede pedir sudo. Si ya están instaladas basta con `python -m playwright install chromium`. Instalar el navegador con el usuario que ejecutará cron.

2. Configurar DB_HOST, DB_PORT, DB_NAME, DB_USER y DB_PASSWORD en .env para una base existente en MySQL 8 o MariaDB 10.5/10.6. Usar conexión local o túnel protegido. Para generar MASTER_KEY una sola vez sin mostrarla, con el campo todavía vacío, ejecutar

```bash
python - <<'PY'
from pathlib import Path
import base64, secrets
p = Path('.env')
s = p.read_text()
assert s.splitlines().count('MASTER_KEY=') == 1
p.write_text(s.replace('MASTER_KEY=\n', 'MASTER_KEY=' + base64.b64encode(secrets.token_bytes(32)).decode() + '\n'))
PY
```

Conservar una copia segura. Cambiarla exige volver a cifrar los registros. Usar la misma clave en el backend, separada de APP_KEY.

3. Revisar sql/schema.sql y ejecutar `python main.py --init-db` con permisos CREATE. No migra tablas previas. El worker usa SELECT y UPDATE sobre contribuyentes, SELECT, INSERT y UPDATE sobre notificaciones e INSERT sobre ejecuciones_bot. El panel también necesita INSERT sobre contribuyentes y SELECT sobre ejecuciones_bot. Los tiempos de revisión usan UTC-5.

4. Registrar cada RUC de 11 dígitos con usuario_sol y clave_sol_enc desde el backend. Para el piloto establecer ambas banderas descargar_pdf en cero explícitamente. El esquema habilita SUNAT y sus descargas por defecto. SUNAFIL requiere habilitado_sunafil=1 y mantiene descargar_pdf_sunafil=0.

## Interoperabilidad PHP

AES-256-GCM. MASTER_KEY en Base64 estándar con relleno representa 32 bytes aleatorios. El texto es UTF-8 sin normalización. Los datos autenticados adicionales son los 11 bytes ASCII del RUC. El token es el prefijo literal `v1:` seguido de Base64 estándar de nonce de 12 bytes, ciphertext crudo y etiqueta de 16 bytes concatenados. Laravel puede usar este código con la clave inyectada desde configuración.

```php
function cifrarSol(string $clave, string $ruc, string $master): string {
    $key = base64_decode($master, true);
    if ($key === false || strlen($key) !== 32 || !preg_match('/^[0-9]{11}$/D', $ruc)) {
        throw new InvalidArgumentException('Configuración inválida');
    }
    $iv = random_bytes(12);
    $ct = openssl_encrypt($clave, 'aes-256-gcm', $key, OPENSSL_RAW_DATA, $iv, $tag, $ruc, 16);
    if ($ct === false) throw new RuntimeException('Error de cifrado');
    return 'v1:' . base64_encode($iv . $ct . $tag);
}
```

Guardar el resultado con parámetros enlazados. No incluir la clave SOL en comandos, logs ni grabaciones de codegen.

## Prueba visual y operación

Con `SUNAT_ALLOW_AUTO_PREVIEW=True` (predeterminado) SUNAT puede abrir y marcar como leído el primer documento de cada página, incluso en dry-run. El worker identifica la carpeta seleccionada por SOL y luego busca la otra, incluso si cambia el frame. Si no confirma la carpeta inicial, detiene la importación para evitar clasificar mal los registros. Verificar ambas bandejas en la primera ejecución. Con False se limita la consulta a la primera página y se registra revisión parcial. Esta opción es independiente de la descarga de PDF.

En una máquina con escritorio establecer HEADLESS=False y usar una cuenta autorizada. Primero verificar las dos rutas por separado.

```bash
python main.py --entidad sunat --ruc 20123456789 --dry-run
python main.py --entidad sunafil --ruc 20123456789 --dry-run
python main.py --all --limit 5 --dry-run
python main.py --all --entidad all
```

El RUC es ilustrativo. El límite cuenta RUC distintos en orden de id antes de distribuirlos por entidad. Dry-run inicia sesión y navega por el listado, genera logs y locks, sin escribir en BD ni solicitar PDF. No garantiza que el portal no registre la visita. El bot no entra al detalle. Solo pulsa descargas directas cuando hay autorización por entidad, falta la ruta y no se usa dry-run. Un adjunto sin control compatible produce estado parcial. Validar el efecto del acceso y de los controles antes de habilitarlos.

Los selectores principales de SUNAT se comprobaron en el portal. Siguen pendientes la validación de SUNAFIL y otras variantes de descarga. La URL empresarial procede del [aviso de SUNAFIL](https://www.gob.pe/institucion/sunafil/noticias/1317003-sunafil-restablece-plataformas-virtuales-de-atencion-a-la-ciudadania). Solo se procesan frames HTTPS de SUNAT y SUNAFIL.

En el panel, **Sincronizar** usa el navegador oculto con HEADLESS=True. Si SUNAT ofrece continuar sin código o posponer la confirmación de contacto, el worker puede seleccionar esas opciones. Si requiere intervención, elegir **Con verificación** y completar el acceso directamente en la ventana de SUNAT en un plazo de tres minutos. No compartir códigos ni enlaces de sesión.

Si falta código, dos filas con igual asunto normalizado y fecha pueden coincidir. Para nombres de archivo inseguros se usa SHA-256. El worker conserva los indicadores de revisión humana y marca las altas SUNAFIL para revisión legal. No calcula vencimientos. Si falla una página, guarda el avance como parcial. Si falla la BD, revisar el log y posibles PDF sin registro. La transacción se confirma por entidad y RUC al terminar.

DEBUG_CAPTURE=True habilita PNG y HTML estructural en errores del navegador sin formulario de contraseña visible en el DOM. Pueden contener datos personales. Restringir permisos y eliminar después de diagnosticar. MAX_WORKERS=1 por defecto. Los locks requieren que los procesos compartan directorio local. Salidas 0 éxito, 1 error, parcial, bloqueo o RUC solicitado no disponible, 2 configuración o inicio fallido.

## Panel tipo correo

En la barra lateral, elegir **Tema** para aplicar Azul, Esmeralda, Violeta, Terracota o Nocturno sin recargar. La preferencia se guarda en `storage/tema.txt` para todos los clientes de esta instalación.

Buscar por razón social o RUC en la barra lateral. El número naranja junto a cada cliente suma los pendientes locales de Notificaciones y Mensajes, incluido el historial inicial. Desaparece al llegar a cero. Se actualiza al marcar leído, al regresar de sincronizar o al recargar el panel si la sincronización fue externa. La búsqueda de la bandeja filtra por asunto o fecha, sin distinguir acentos ni mayúsculas. Los filtros Todos, Sin leer y Con adjunto se aplican a todos los registros locales de la carpeta elegida. La interfaz presenta 25 por página. Marcar leído actualiza el contador conservando la búsqueda. Cerrar y volver a abrir el panel tras actualizar el código.

Si SOL muestra una página vacía después de avanzar, el worker vuelve a comprobar el listado durante TIMEOUT_MS sin volver a pulsar la flecha. Si sigue vacío o repite las filas, guarda el avance como parcial. Una bandeja inicial con aviso explícito de ausencia de registros sí puede estar vacía.

Si el contador del portal es menor que la cantidad de códigos distintos recuperados, se conservan los registros y se muestra un aviso. Si faltan filas al finalizar, volver a sincronizar más tarde. El historial permanece en la base y los registros existentes conservan su lectura interna. Aunque SOL marque un documento como leído, cualquier alta local queda pendiente hasta que se pulse **Marcar leído**.

## Verificación local

La suite de escritorio incluye 17 pruebas. Sin habilitar la base se ejecutan 16 y se omite la de integración. Para incluirla, configurar una BD de prueba inicializada y ejecutar desde PowerShell:

```powershell
$env:TEST_LOCAL_DB = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
Remove-Item Env:TEST_LOCAL_DB
```

La prueba de BD usa registros ficticios y revierte la transacción al finalizar. Las pruebas de Chromium usan páginas simuladas y cubren los filtros, el diseño móvil, la actualización de lectura y la paginación del portal. No se necesita una cuenta SOL real.

## Cron de SUNAT en el VPS Linux

[deploy/sunat.crontab](deploy/sunat.crontab) es una plantilla inactiva para el crontab del usuario del worker. Ejecuta SUNAT para todos los RUC activos y habilitados a los minutos 00, 15, 30 y 45 de cada hora. No incluye SUNAFIL. No hace falta abrir el panel. La BD del VPS debe tener sus propios clientes registrados o una restauración con su clave original.

1. Completar la instalación en el VPS y configurar HEADLESS=True, MAX_WORKERS=1 y DEBUG_CAPTURE=False. Revisar la autorización de vistas previas y descargas de cada cliente. Confirmar que la ruta de instalación sea /opt/correo_sunat o ajustar la plantilla.
2. Ejecutar desde la carpeta del proyecto como usuario del worker:

```bash
umask 077
mkdir -p storage/locks logs
test -x /usr/bin/flock && test -x .venv/bin/python
cat deploy/sunat.crontab
```

3. Cuando se autorice la activación, añadir la línea de la plantilla una sola vez mediante `crontab -e`, preservando las otras tareas. Verificar con `crontab -l`. Si el lote anterior sigue activo, flock omite el nuevo turno. No instalar el mismo Cron en dos equipos.
4. Revisar logs/bot.log y ejecuciones_bot tras el primer ciclo. Los logs rotan a 5 MB con cinco copias. Para pausar, comentar la línea en el crontab. El proceso actual seguirá hasta terminar. La programación no envía avisos móviles.

