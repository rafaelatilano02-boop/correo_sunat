# Worker de buzones SOL y SUNAFIL

## Panel local de prueba

En este equipo, abrir `iniciar_panel.cmd` para usar la instancia local aislada de MariaDB de XAMPP (127.0.0.1, puerto 33971). No modifica las bases de XAMPP. El lanzador arranca la instancia si está detenida y deja el motor en ejecución al salir. Para otra instalación con .env y BD ya preparados, ejecutar `python panel.py`. Requiere Chromium de escritorio. La sesión se autoriza al iniciar la ventana de Playwright, dura hasta cuatro horas y se cierra al cerrar el panel. Cualquier persona que pueda ejecutar el proyecto con esa cuenta de Windows puede entrar. No publicar este panel en Internet. Proteger .env, storage/mysql-local (incluye la credencial de administración en .panel-local) y el directorio de trabajo. Respaldar BD y clave maestra por separado.

Registrar un RUC, guardar y pulsar Sincronizar. El panel inicia con descargas desactivadas y solo sincroniza SUNAT. Cada alta entra con visto_por_humano=0 y notificado_usuario=0 aunque SOL la indique leída. Marcar leído solo modifica visto_por_humano en el ERP para ese registro. Los contadores muestran pendientes por RUC y bandeja. El panel muestra resúmenes, sin enviar alertas externas. Esperar a que termine la sincronización antes de cerrar.

En bases del esquema anterior respaldar primero y ejecutar una vez `sql/migrate_bandejas.sql` con permisos ALTER antes de actualizar el worker. Clasifica los registros previos como notificaciones. Revisar si hubo importaciones manuales de mensajes. La identidad es entidad, RUC, tipo_bandeja y codigo_notificacion. En una instalación nueva usar únicamente --init-db.

## Archivos

```text
.
├── .env.example
├── .gitignore
├── README.md
├── main.py
├── requirements.txt
├── sql/schema.sql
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

3. Revisar sql/schema.sql y ejecutar `python main.py --init-db` con permisos CREATE. No migra tablas previas. En producción bastan SELECT y UPDATE sobre contribuyentes, SELECT, INSERT y UPDATE sobre notificaciones e INSERT sobre ejecuciones_bot. Los tiempos de revisión usan UTC-5.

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

Con `SUNAT_ALLOW_AUTO_PREVIEW=True` (predeterminado) SUNAT puede abrir y marcar como leído el primer documento de cada página, incluso en dry-run. El worker presupone que SOL inicia en Notificaciones y después busca la opción Mensajes. Verificar ambas bandejas en la primera ejecución. Con False se limita la consulta a la primera página y se registra revisión parcial. Esta opción es independiente de la descarga de PDF.

En una máquina con escritorio establecer HEADLESS=False y usar una cuenta autorizada. Primero verificar las dos rutas por separado.

```bash
python main.py --entidad sunat --ruc 20123456789 --dry-run
python main.py --entidad sunafil --ruc 20123456789 --dry-run
python main.py --all --limit 5 --dry-run
python main.py --all --entidad all
```

El RUC es ilustrativo. El límite cuenta RUC distintos en orden de id antes de distribuirlos por entidad. Dry-run inicia sesión y navega por el listado, genera logs y locks, sin escribir en BD ni solicitar PDF. No garantiza que el portal no registre la visita. El bot no entra al detalle. Solo pulsa descargas directas cuando hay autorización por entidad, falta la ruta y no se usa dry-run. Un adjunto sin control compatible produce estado parcial. Validar el efecto del acceso y de los controles antes de habilitarlos.

Los selectores autenticados son hipótesis pendientes de validar. Comparar cantidades, fechas y paginación con la interfaz. Para inspeccionar usar `python -m playwright codegen` sin grabar credenciales reales. Revisar menu y tables en cada proveedor, luego login, find, extract, PDF y NEXT en base_provider.py. La URL empresarial procede del [aviso de SUNAFIL](https://www.gob.pe/institucion/sunafil/noticias/1317003-sunafil-restablece-plataformas-virtuales-de-atencion-a-la-ciudadania). Solo se procesan frames HTTPS de SUNAT y SUNAFIL. Ante una validación adicional detener la automatización de esa cuenta y revisar manualmente.

Si falta código, dos filas con igual asunto normalizado y fecha pueden coincidir. Para nombres de archivo inseguros se usa SHA-256. El worker conserva los indicadores de revisión humana y marca las altas SUNAFIL para revisión legal. No calcula vencimientos. Si falla una página, guarda el avance como parcial. Si falla la BD, revisar el log y posibles PDF sin registro. La transacción se confirma por entidad y RUC al terminar.

DEBUG_CAPTURE=True habilita PNG y HTML estructural en errores del navegador sin formulario de contraseña visible en el DOM. Pueden contener datos personales. Restringir permisos y eliminar después de diagnosticar. MAX_WORKERS=1 por defecto. Los locks requieren que los procesos compartan directorio local. Salidas 0 éxito, 1 error, parcial, bloqueo o RUC solicitado no disponible, 2 configuración o inicio fallido.

## Cron

Restablecer HEADLESS=True. Editar con `crontab -e` bajo el usuario del worker. Ejemplo con dos horarios independientes en hora del servidor

```cron
15 8,14 * * 1-5 cd /opt/correo_sunat && .venv/bin/python main.py --all --entidad sunat
45 9 * * 1-5 cd /opt/correo_sunat && .venv/bin/python main.py --all --entidad sunafil
```

Revisar logs/bot.log y ejecuciones_bot después del primer ciclo. Los logs rotan a 5 MB con cinco copias.

