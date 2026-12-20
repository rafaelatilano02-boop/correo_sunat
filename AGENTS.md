# AGENTS.md — Signum SOL

Actualizar [PRD.md](PRD.md), crear un commit por fase y subirlo al repositorio del usuario tras verificar el remoto. Comprobar el hash publicado. Distinguir las pruebas simuladas de la validación real.

## Retomar la web Laravel

- Decisión de despliegue vigente. Contabo tiene una instalación nueva con MariaDB vacía, volumen propio, APP_KEY nueva y un administrador creado desde la terminal privada del usuario. No copiar la base, el archivo .env, los clientes, usuarios, credenciales SOL, documentos, adjuntos ni lecturas de Windows. El registro de clientes comenzará desde cero. Conservar intacta la instalación local. No ejecutar signum:importar-sqlite ni cargar la demo en producción.

- El administrador sincroniza clientes individuales o seleccionados desde el panel. Mantener la transmisión de progreso limitada a etapas y recuentos. Para probar usar web.tests.test_lote con servidor, base y entorno Python temporales. No sustituir el worker mediante PYTHONPATH. El proceso debe comprobar que la ruta SQLite que le pasa Laravel coincide con su base antes de acceder a ella. Nunca usar credenciales reales en pruebas.

- Fase 2 implementada y probada en SQLite. Al iniciar cada avance, leer README.md, AGENTS.md, web/README.md y PRD.md y revisar los pendientes anteriores. La edición administrativa de clientes activos conserva el RUC y las lecturas. La migración de `cambios_cliente` registra solo administrador, cliente, fecha y campos editados. Consulta [PRD.md](PRD.md) para los pendientes.

- Signum Web guarda etiquetas por documento en `documento_etiquetas`. Se extraen de `span.tag` y `.label.tag` en el listado SOL con el color CSS calculado. Verificar las categorías y colores reales en la próxima sincronización autorizada. La extracción y la interfaz se probaron con datos simulados. No se añadieron tablas de etiquetas al escritorio.
- La fila de etiquetas de colores se alinea a la izquierda bajo el buscador y se adapta al ancho disponible. El filtro por etiqueta se combina con búsqueda, pendientes y adjuntos por cliente y bandeja. «Marcar todos como leídos» requiere confirmación, incluye todos los filtros y páginas de esa bandeja y conserva el primer lector. Los documentos posteriores al último ID mostrado al generar la vista quedan fuera. No enviar cambios de lectura a SUNAT.

- La ruta /panel muestra pendientes, clientes visibles e incidencias recientes. /todos combina ambas bandejas solo para clientes autorizados y pagina los resultados. Mantener BuzonController como fuente de autorización. Visitar la bandeja unificada no cambia la lectura compartida.
- La bandeja local numera los documentos cuyo cuerpo o adjuntos siguen pendientes y muestra el total por carpeta. El indicador identifica asuntos guardados aunque su detalle esté incompleto; falta validación visual antes de desplegar. No tocar el VPS hasta probarlo localmente.
- Los adjuntos de texto con sufijo anómalo `.txt.pdf` se guardan como `.txt` si sus bytes son texto; la vista usa `text/plain` y ofrece Abrir TXT. Solo mostrar Ver PDF cuando el archivo tenga firma `%PDF-`. Mantener la validación local antes de desplegar al VPS.

En Windows, probar primero `.\web\iniciar_web.cmd --check`. Busca PHP 8.x desde 8.3 por PATH y ubicaciones comunes, sin fijar una versión de Laragon. Solo habilita los módulos SQLite que falten para el proceso. El modo de comprobación no inicia el servidor ni ejecuta migraciones.
Tras actualizar código local con migraciones, cerrar y volver a abrir `web/iniciar_web.cmd` para aplicarlas. La tabla `programacion_diaria` ya se creó en la base SQLite local existente; su ausencia causó un 500 mientras seguía abierto el servidor anterior. El buzón ahora tolera esa tabla pendiente y Configuración pide reiniciar. Resumen ya no se contrae en escritorio; se comprobó con datos ficticios en Chromium. La validación visual con la sesión del usuario sigue pendiente.

Lee también [web/README.md](web/README.md). El usuario quiere usar Signum SOL localmente con cuentas autorizadas, mantener el escritorio intacto y desplegar buzon.erpfcs.com como aplicación independiente de QPOS. El VPS compartido usa Docker; la inspección real mostró 5.8 GiB de RAM, 50 GB libres y el proxy en `proxynet`. El DNS de buzon.erpfcs.com ya apunta al VPS. El certificado de erpfcs.com cubre el subdominio y vence el 22 de febrero de 2027. QPOS anuncia un comodín para sus subdominios; Signum anuncia su nombre exacto. La serie MariaDB 10.6 ya no recibe mantenimiento comunitario; producción usa 10.11. En /opt/signum hay web y base nuevas, migraciones y administrador creados, HTTPS, CSS y Chromium ficticio verificados, QPOS intacto. El VPS coincidía con el commit 913a12e al consultar. No se ha activado la cola, el programador, SUNAT real ni modificado Cron. Ver [despliegue Contabo](deploy/CONTABO.md).

- Arranque de Windows en `web/iniciar_web.cmd` con PHP 8.3, Laravel 12, puerto 8183 y SQLite. El lanzador activa el perfil local con SUNAT. No publicar el servidor integrado de PHP. El puerto 8181 corresponde al entorno anterior y Compose en 8182 no incluye el worker.
- La base `web/database/signum.sqlite` y el `APP_KEY` de `web/.env` son independientes del escritorio. El cifrado de SOL deriva su clave mediante HKDF. Nunca regenerar APP_KEY ni ejecutar migraciones destructivas sobre una instalación existente. Mantener fuera de Git bases, sesiones, credenciales y logs.
- El administrador registra, edita, asigna, sincroniza, archiva y restaura clientes. El trabajador solo ve sus asignaciones activas. Abrir el detalle local marca leído para el equipo. La lectura compartida conserva el primer lector y la hora; `documento_lecturas` guarda la primera apertura de cada usuario y el detalle muestra el registro. Bandeja, `/todos` y `/panel` no marcan leído y se vuelven a consultar al regresar del detalle, incluso desde el historial del navegador. No enviar cambios de lectura a SUNAT. El archivo reversible mantiene documentos, credenciales cifradas y asignaciones. Configuración permite crear, desactivar y reactivar trabajadores. AccesoVigente invalida sesiones por versión. Auditar altas, cambios, archivo y restauración de clientes dentro de la misma transacción.
- `web/app/Http/Controllers/SunatController.php` invoca `web/sunat_local.py` mediante Symfony Process. Conserva el paso explícito de las rutas de Windows desde PHP -S. La omisión de SystemRoot reprodujo WinError 10106 al importar asyncio. Se verificaron Chromium oculto y visible en páginas simuladas. El usuario confirmó el funcionamiento de la sincronización real desde la web local.
- La validación local no implica autorización para iniciar nuevas sesiones. Una vista previa puede cambiar el estado remoto. En Windows la sincronización sigue siendo manual. Por decisión del usuario, Sincronizar y la cola web importan cuerpo y adjuntos pendientes en la misma sesión mediante Contenidos.visitar y web/detalle.py. Omitir completos y conservar la lectura interna. La apertura puede marcar cada documento en SOL. El usuario confirmó que sus correos llegan con PDF; una prueba autorizada en una notificación ya leída confirmó dos PDF distintos. Recorrer tanto la lista listArchivosAdjuntos del frame padre como los enlaces de descarga de archivo en iframe#contenedorMensaje. Algunos correos muestran el cuerpo directamente en div#contenedorMensaje.contentDiv; confirmar el código con input#idCodigoDetalle antes de importarlo. No suponer que siempre son dos adjuntos. Conservar el origen y deduplicar por SHA-256. Guardar en documento_detalles.enlaces solo posiciones en bytes UTF-8 y hash. Resolver contra archivos del documento y servir por la ruta privada, sin HTML del portal. Verificar otras variantes solo con autorización. No aplicar a SUNAFIL ni iniciar pruebas reales sin autorización. Ejecutar web.tests.test_detalle además de las pruebas del worker. Fase 3 preparada en web/routes/console.php y web/app/Jobs/RevisarSunat.php. Ver [operación de la cola](web/README.md#cola-web-del-vps). No activar en esta PC. Fase 4 en curso. Leer [ensayo MariaDB](deploy/ENSAYO.md) y [despliegue Contabo](deploy/CONTABO.md). El worker conserva SQLite por defecto. La prueba web.tests.ensayo_mariadb usa 100 clientes ficticios en contenedores temporales. La instalación base del VPS está activa; faltan la prueba autorizada de SUNAT en Linux, la cola, respaldos externos y monitoreo.
- Ejecutar PHPUnit y `web.tests.test_worker_local` según la guía web, además de las pruebas de escritorio. La prueba HTTP de Windows requiere PHP en PATH, Composer instalado en web y Chromium. No confundir la configuración de la raíz con la de web.

## Cómo retomar el trabajo

Responde en español. Lee este archivo y [README.md](README.md) antes de modificar el proyecto. Revisa el estado de Git y el código actual. Si la documentación quedó desactualizada, corrígela junto con el cambio. No presupongas acceso a conversaciones previas, a la PC original ni a cuentas reales.

El objetivo es centralizar los buzones de varios contribuyentes peruanos en MySQL/MariaDB para integrarlos con Laravel. Existe un panel local para SUNAT, un worker por CLI y una instalación web vacía en el VPS. La integración con el ERP, la puesta en marcha de la automatización del VPS y la validación real de SUNAFIL siguen pendientes.

**Primera tarea recomendada** — ejecutar la suite simulada y comprobar que la ventana diga Signum SOL y muestre el selector Tema. Después, ampliar las simulaciones con un cambio de bandeja que mantiene filas antiguas durante la carga. La validación de buzones vacíos en SOL requiere autorización.

El contador por cliente se probó con MariaDB portátil 10.11.20 y datos ficticios con rollback. La carpeta inicial y el reemplazo del frame al cambiar de bandeja ya tienen pruebas simuladas. El caso de paginación parcial ya está reproducido en `tests/test_paginacion.py`. Al avanzar se reevalúa la lista hasta TIMEOUT_MS sin otro clic. Si sigue vacía o repetida, conservar los registros y reportar revisión parcial.

## Último avance y decisiones del usuario

- El usuario aprobó el diseño tipo correo. Conservar el selector de temas con preferencia local en `storage/tema.txt`, la barra lateral, los contadores por bandeja, los dos buscadores y los filtros Todos, Sin leer y Con adjunto. La vista adaptable de escritorio y celular se probó en Chromium con datos ficticios. Los estilos y scripts son locales y se sirven con la sesión del panel.
- La búsqueda y la paginación de 25 filas se ejecutan en el navegador sobre toda la carpeta importada. No confundirlas con la navegación remota de SOL. Al marcar leído, la respuesta JSON del servidor actualiza el contador sin perder el filtro. Verificar también el envío tradicional del formulario. Para historiales grandes queda pendiente evaluar paginación desde la BD.
- En el worker, una página posterior vacía genera `pagina_sol_vacia` y una repetida, `paginacion_repetida`. Se usan los identificadores de fila para distinguir páginas con texto similar. La corrección se probó con simulaciones. No se ha recuperado la información que SUNAT omitió en el caso B.
- El usuario acepta la vista previa automática de SOL. La app móvil y las notificaciones push son una etapa futura. El estado interno y el indicador de aviso enviado son independientes. No dar por enviado un aviso al importar una fila.
- Decisión de despliegue vigente: preparar frecuencias por cliente (manual por defecto, 15, 30 o 60 minutos) y una opción diaria global a hora de Perú, exclusivamente para el VPS sin instalar tareas en Windows. La opción diaria, desactivada por defecto, sustituye las frecuencias individuales mientras esté activa. No activar el Cron ni conectar cuentas reales por el mero hecho de clonar este repositorio.

## Otra PC

El repositorio es [rafaelatilano02-boop/correo_sunat](https://github.com/rafaelatilano02-boop/correo_sunat). Si ya está clonado, revisar `git status -sb` y usar `git pull --ff-only` en main con el árbol limpio. Si hay cambios locales o divergencia, conservarlos y examinar las diferencias antes de integrar. Para un clon nuevo desde PowerShell:

```powershell
git clone https://github.com/rafaelatilano02-boop/correo_sunat.git
Set-Location correo_sunat
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Se probaron Python 3.14 y 3.13 en Windows. Con 3.13 usar `py -3.13 -m venv .venv`. El código apunta a Python 3.10+. Instalar Chromium completo para el panel y el canal Chromium del worker oculto. Las pruebas normales usan páginas simuladas y omiten la prueba de BD. Se puede desarrollar sin clientes reales.

Si la carpeta carece de `.git`, clonar en otra carpeta y comparar antes de integrar. En una instalación existente conservar el motor original. El lanzador prioriza MariaDB portátil sobre XAMPP. No colocar los binarios portátiles encima de una instalación anterior sin planificar la migración. El tema es local y no viaja con Git.

Elegir **una** de estas configuraciones antes de crear el archivo de entorno.

- **Windows con MariaDB portátil o XAMPP** — En un clon limpio sin `.env`, ejecutar `.\iniciar_panel.cmd`. Busca primero los binarios de MariaDB en `storage/mariadb-10.11.20-winx64/bin` y, si falta esa carpeta, en `C:\xampp\mysql\bin`, incluidos mysql_install_db.exe y mysqld.exe. `local_db.py` inicializa una instancia separada en `127.0.0.1:33971`, genera `.env` y guarda la BD en `storage/mysql-local`. No copiar antes `.env.example` en esta modalidad. Cerrar el panel deja el motor en ejecución. En el equipo original se probó MariaDB 10.4.32, únicamente para desarrollo.
- **BD propia** — Crear una base vacía y un usuario con permisos adecuados, copiar `.env.example` a `.env` solo si aún no existe, configurar conexión y clave siguiendo README. Ejecutar `python main.py --init-db` y `python panel.py` con el entorno virtual activo. El panel requiere escritorio. En Linux seguir la instalación de README. El objetivo de producción es MariaDB 10.5/10.6 o MySQL 8.x.
- **BD anterior a las bandejas** — Respaldar y revisar el esquema antes de aplicar una sola vez `sql/migrate_bandejas.sql`. La migración clasifica el historial como notificaciones. No aplicarla sobre el esquema nuevo. `--init-db` crea tablas faltantes y no migra tablas existentes.

Git solo transporta código y documentación. Un clon nuevo empieza sin clientes. Si se necesita el historial real, restaurar por canales privados un respaldo lógico de la BD y la misma MASTER_KEY original. Ajustar los datos de conexión al destino. No generar otra clave para registros previamente cifrados. Evitar ejecutar Cron en dos equipos contra las mismas cuentas.

## Mapa de implementación

| Archivo | Responsabilidad |
| --- | --- |
| `main.py` | CLI, selección de RUC activos, límite, trabajadores, lock por entidad y RUC, resultado y auditoría. |
| `panel.py`, `templates/panel.html` | Flask y Waitress en loopback con puerto dinámico, ventana Chromium propia, sesión de arranque y CSRF. Registro de clientes SUNAT, sincronización normal o asistida, bandejas y lectura interna. |
| `static/panel.css`, `static/panel.js` | Panel tipo correo con búsqueda local, filtros, lectura sin recarga y páginas de 25 filas. Pruebas de interfaz en `tests/test_inbox_ui.py`. |
| `deploy/sunat.crontab` | Plantilla sin instalar para el VPS Linux. Solo SUNAT cada 15 minutos con bloqueo de lote. No activar en la PC local. |
| `src/config.py`, `src/security/crypto.py` | Entorno, dominios permitidos y AES-256-GCM con RUC autenticado. Formato v1 y ejemplo PHP en README. |
| `src/database/db.py`, `sql/schema.sql` | PyMySQL, contribuyentes, notificaciones y ejecuciones_bot. Transacción al terminar cada entidad y RUC. |
| `src/scraper/base_provider.py` | Playwright síncrono, login SOL, frames, extracción, controles opcionales, descargas y cierre de recursos. |
| `src/scraper/providers/sunat_buzon.py` | Cambio de carpeta SOL, contador y paginación. |
| `src/scraper/providers/sunafil_casilla.py` | Selectores iniciales de SUNAFIL. No verificados en el portal real. |
| `sunat_visual.py` | Diagnóstico manual independiente del panel. Solo para pruebas autorizadas. Opciones `--movil` o `--diagnostico`. |
| `src/utils/logger.py`, `tests/` | Logs rotativos y pruebas CLI, Chromium simulado, cifrado y panel con BD opcional. |

## Decisiones que hay que preservar

1. La identidad es `(entidad, ruc, tipo_bandeja, codigo_notificacion)`. Los tipos son `notificaciones` y `mensajes`. El mismo código en dos carpetas puede representar dos registros. Detectar altas por identidad aun si el total no varía. No borrar filas porque dejan de aparecer.
2. Cada alta entra con `visto_por_humano=0` y `notificado_usuario=0`, incluso si SOL indica leído. `estado_lectura` pertenece al portal. El panel marca leído solo en la BD local. Los upserts deben preservar lecturas humanas, avisos ya enviados, revisión legal y PDF previos. Los contadores del panel muestran pendientes locales. La alerta de cada cliente suma ambas bandejas SUNAT y se oculta en cero.
3. La primera sincronización importa el historial disponible. Las siguientes vuelven a recorrer las páginas y actualizan sin duplicar. En fallos parciales se guarda el avance. No convertir errores de carga en éxitos vacíos. La auditoría cuenta altas reales. No hay envío automático de avisos al usuario implementado.
4. En SUNAT se aceptó que el portal abra y pueda marcar como leído el primer elemento al acceder o paginar. `SUNAT_ALLOW_AUTO_PREVIEW=True` permite avanzar. False detiene la revisión antes de avanzar y deja estado parcial. Incluso `--dry-run` puede cambiar el estado remoto, aunque evita escrituras de BD y descargas.
5. SUNAFIL conserva reglas independientes. Deshabilitado de inicio, solo resumen, sin abrir detalle ni descargar salvo autorización explícita por RUC. Las altas requieren revisión legal. No trasladar automáticamente a SUNAFIL las decisiones sobre vista previa de SUNAT.
6. El panel registra clientes con PDF desactivado. El esquema SQL tiene descarga SUNAT activa por defecto si se inserta fuera del panel. Revisar esta diferencia antes de pruebas. Solo se admiten controles directos de descarga y se calcula SHA-256. No está validada la descarga real de cada tipo de adjunto.

## Evidencia de las pruebas SOL

- Entrada comprobada en `https://e-menu.sunat.gob.pe/cl-ti-itmenu/MenuInternet.htm`. Abrir directamente AutenticaMenuInternet.htm produjo “Error en la invocación”. Login con `#txtRuc`, `#txtUsuario`, `#txtContrasena` y `#btnAceptar`.
- Algunas cuentas muestran “Método de Autenticación”. Usar “Continuar sin código” solo cuando SUNAT lo ofrece en su pantalla oficial. En “Valida tus datos de contacto”, cerrar el aviso “Informativo” con “Finalizar” y usar “Continuar sin confirmar” si está disponible. No modificar datos de contacto ni intentar eludir validaciones obligatorias. El botón de verificación abre una ventana visible durante hasta tres minutos para intervención del usuario.
- El menú `a#aOpcionBuzon` abre contenido en frames bajo `iframe#iframeApplication`. La lista real es `ul#listaMensajes > li`. Notificaciones usa `a#aListNoti` y Mensajes `a#aListMen.link-carpeta`. La carpeta seleccionada lleva `selectedFolder`. El worker exige una única carpeta activa visible y vuelve a localizar el frame al cambiar de bandeja. Confirmar en SOL con autorización.
- ID de fila, texto directo de `a.linkMensaje`, fecha `small.fecPublica`, clip `.fa-paperclip` e indicador `input#idLeido` dentro de cada fila. Valor 1 leído, 0 no leído. La negrita suele indicar pendiente. Una fila seleccionada con valor 0 y texto normal puede tener el indicador desactualizado. No sobrescribir un estado anterior con uno incierto. El hash de respaldo por asunto y fecha puede colisionar.
- El botón `button.nextCorreo` puede ocultarse cuando hay una sola página o permanecer visible en la última. Leer el contador de su barra. La vista móvil también abre el primer documento. El diagnóstico pasivo encontró respuestas con cantidades coincidentes con el listado. No se determinó qué operación registra lectura. No reproducir sesiones, almacenar tokens ni asumir que una solicitud es inocua por ser GET.
- **Caso A** — Notificaciones 79 en cuatro páginas. Mensajes mostró 37 en el contador pero 38 códigos distintos, con 13 filas en el último tramo. Se conservaron los 38 con aviso. La segunda sincronización oculta terminó sin altas duplicadas.
- **Caso B** — 23 notificaciones completas, flecha oculta. Mensajes mostró 1–25 de 30 con 24 filas. Al avanzar, el rango cambió a 26–30 de 30 con cero filas. También falló en navegación manual. Se conservaron 24 mensajes con `mensajes:listado_no_confirmado`. Es posible un problema del portal, la causa sigue sin confirmar. No usar estas cantidades como constantes.

## Pruebas y pendientes priorizados

La suite de escritorio tiene 17 pruebas con MariaDB, o 16 ejecutadas y una omitida sin BD. `tests/test_inbox_ui.py` cubre la interfaz con datos ficticios. `tests/test_paginacion.py` cubre ocho escenarios, incluidos la recuperación tras una espera, el exceso de códigos y la página repetida. La aplicación de escritorio y el worker son procesos distintos. Para ver cambios del panel, cerrar y volver a abrir la ventana desde el lanzador.

Para la prueba de MariaDB usar una BD **de prueba** inicializada, definir `TEST_LOCAL_DB=1` en el proceso y ejecutar unittest. La prueba usa datos ficticios y rollback. Para cambios de autenticación, validar primero las rutas simuladas. No sincronizar cuentas reales sin autorización.

1. Validar en pruebas autorizadas buzones completamente vacíos y clientes con solo Mensajes. El manejo de páginas parciales se verificó con datos simulados. No se ha confirmado por qué el portal omite filas en el caso B.
2. Validar en SOL la detección de carpeta inicial y cambio de frame. Revisar la estabilidad de los códigos. Verificar el flujo asistido real cuando se requiera código. Evitar reintentos automáticos de credenciales fallidas.
3. Validar otras variantes de adjuntos con autorización, luego SUNAFIL en modo resumen. Verificar compatibilidad en las versiones objetivo de MySQL/MariaDB y la migración sobre una copia.
4. Mantener las pruebas de permisos y auditoría de Laravel. A futuro, app móvil con avisos de mensajes nuevos sin duplicados. Definir política de avisos del historial inicial. Recibir una alerta no cambia visto_por_humano. La lectura interna es la referencia para el usuario. El panel de escritorio sigue sin control multiusuario. No exponerlo a Internet.
5. Preparar despliegue VPS con usuario dedicado, protección de secretos, copias de seguridad probadas, monitoreo y Cron. `MAX_WORKERS=1` es el valor inicial. FileLock solo coordina procesos con almacenamiento compartido. No se configuraron tareas de producción.

## Seguridad y cierre de cada avance

Nunca incluir en Git ni en respuestas la Clave SOL, RUC reales, correos de clientes, datos de contacto, contenido tributario, enlaces de sesión, cookies, claves, volcados o capturas. Mantener `DEBUG_CAPTURE=False`. Excluir `.env`, `.venv/`, `logs/` y `storage/` (incluye BD, credenciales de administración, PDF y diagnósticos). Solo versionar `.env.example` con valores sensibles vacíos. No imprimir el entorno ni datos de solicitudes privadas.

Al terminar, ejecutar pruebas relevantes, actualizar esta guía si cambian decisiones o pendientes, revisar `git status -sb` y `git diff --cached --stat`. Añadir archivos concretos. Cuando se solicite publicar, verificar el remoto y el commit tras el push. No forzar la subida ni mezclar repositorios de carpetas superiores.
