# Signum SOL Web · uso local con SUNAT

En esta PC abre `web/iniciar_web.cmd`. El primer arranque solicita el correo del administrador y una contraseña propia de 12 caracteres como mínimo, con confirmación. Cuando la consola indique que el servidor está listo, abre http://127.0.0.1:8183. Para detenerlo usa Ctrl+C. No se necesita Docker.

El lanzador configura Laravel en production, depuración desactivada y sesiones cifradas. Usa el servidor integrado de PHP solo en loopback. No lo expongas a la red ni a Internet. Es una instalación de uso local, pendiente de validación en SOL. No es el servidor de producción del VPS.

## Preparación

En otra PC prepara el entorno Python y Chromium de la guía principal y ejecuta `composer install` dentro de web. El lanzador usa PHP 8.3 de Laragon con SQLite. Ajusta la ruta si cambia. La primera vez genera web/.env si no existe. Conserva APP_KEY, necesaria para recuperar las claves SOL cifradas con AES-256-GCM. Respalda web/.env y web/database/signum.sqlite por separado. No uses key:generate con datos existentes. Restringe el acceso de Windows a ambas rutas.

La base de escritorio, la antigua demo database.sqlite y la base signum.sqlite son independientes. No hay usuarios ni contribuyentes precargados en la instalación nueva. No se transfieren lecturas o cuentas entre bases. La antigua demo del puerto 8181 puede cerrarse.

## Operación

1. Como administrador, pulsa **Registrar cliente**. Solo registra cuentas autorizadas. Indica el RUC, el usuario y la Clave SOL. La razón social y la asignación a un trabajador existente son opcionales.
2. Selecciona **Sincronizar** o **Con verificación** para intervenir en Chromium. El worker usa la misma lógica SUNAT del escritorio. SOL puede marcar el primer documento de cada página como leído. La revisión interna sigue pendiente hasta marcarla. No hay descargas de PDF, SUNAFIL, avisos ni programación automática.
3. Espera a que termine la revisión. El servidor local atiende una solicitud a la vez. El panel muestra el estado y las altas, conserva avances parciales y registra el primer lector. No repitas accesos con credenciales incorrectas.
4. **Eliminar cliente** requiere confirmación. Quita el acceso del equipo y conserva los datos, incluidas las credenciales cifradas. **Configuración** permite restaurar el cliente con las asignaciones anteriores.

## Pruebas y despliegue pendiente

Desde web ejecuta `php -d extension=pdo_sqlite -d extension=sqlite3 vendor/bin/phpunit` en Laragon. Desde la raíz ejecuta `.venv\Scripts\python.exe -m unittest web.tests.test_worker_local` con PHP en PATH. Las pruebas usan datos ficticios en bases temporales.

Docker Compose sigue siendo un entorno aislado de desarrollo en el puerto 8182, sin worker ni conexión SUNAT habilitada. No lo uses para clientes reales. Falta completar la gestión de usuarios y credenciales, migrar a MariaDB, separar la cola del servidor HTTP y preparar el despliegue en Contabo.
En Windows el controlador pasa al worker las rutas de sistema y de perfil necesarias para Winsock y Chromium. Si aparece 10106, prueba el arranque desde PHP -S con la suite del worker. La prueba de PHP por consola no reproduce este caso. Las pruebas no acceden a SUNAT.
