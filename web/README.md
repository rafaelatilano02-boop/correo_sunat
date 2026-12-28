# Signum SOL Web · uso local con SUNAT

## Piloto de SUNAFIL

Para una prueba manual en Contabo, se puede definir `SIGNUM_SUNAFIL_URL_PRUEBA` en `/root/signum-sol.env` con el enlace al formulario SOL que publica la casilla. Usa comillas simples alrededor del valor y recrea el servicio `web`. El worker valida el origen del formulario y el retorno de SUNAFIL. Prueba con un cliente autorizado. Quita la variable y recrea `web` al terminar. La consulta programada sigue iniciando en la entrada habitual de la casilla.

Si una consulta termina de inmediato con `error_navegador` y `navegador_worker.log` indica `ModuleNotFoundError` en la importación de `web.sunafil_archivos`, reconstruye la imagen con el actualizador del VPS. La imagen comprueba esa importación durante la construcción.

Si no se confirma ningún listado tras el formulario, `sunafil_retorno:conexion_reiniciada` identifica un reinicio en una navegación a SUNAFIL. Si falla la navegación principal, la consulta termina sin esperar las demás categorías. `sunafil_retorno:sin_navegacion` indica que el navegador no observó esa navegación. `sunafil_categorias_pendientes` indica que quedó una categoría sin confirmar. El diagnóstico solo guarda una categoría, sin URL, cookies ni texto del portal.

En Windows local, **Consultar con visor** abre una ventana de Chromium mientras se ejecuta la misma consulta. Si la consulta falla, puedes observar la pantalla hasta 15 segundos o cerrar la ventana para terminar antes.

El resumen de cada cliente permite elegir entre las seis categorías de la casilla. Los números indican cuántos registros tiene guardados Signum en cada categoría. El listado muestra un registro por fila. Si la tabla es más ancha que la pantalla, puedes desplazarla de lado. Al abrir el resumen se selecciona la primera categoría con registros en el orden del menú. En Fiscalización, Signum confirma una tabla de órdenes de inspección vacía cuando la casilla lo indica. Si hay órdenes en esa tabla, muestra `ordenes_requieren_revision` para consultarlas en la casilla oficial.

En **Acciones Previas**, Signum muestra el depósito, sus efectos, el acuse, la fecha de notificación, el plazo y la fecha límite que aparecen en el listado. Para recuperar archivos, marca **Incluir PDF y adjuntos de Acciones Previas** antes de consultar. Signum guarda los archivos disponibles mediante enlaces directos oficiales y los muestra en cada registro. Si algún control del portal requiere abrir el documento, Signum lo indica para consultarlo en la casilla oficial. En **Cobranza**, una tabla identificada que indique expresamente que está vacía se confirma con cero registros.

La bandeja **SUNAFIL** muestra el resumen de la casilla del empleador para los clientes visibles. En Contabo, para preparar una prueba autorizada, configura `SIGNUM_SUNAFIL=true` en `/root/signum-sol.env` y aplica la actualización web para cargar la variable y la migración. En una instalación local se puede definir en `web/.env`. El administrador habilita o deshabilita la consulta desde **Editar cliente → Casilla SUNAFIL**. Esa pantalla indica por separado si el usuario SOL y la clave están registrados. Desde la bandeja, el administrador pulsa **Consultar resumen**. El worker usa las credenciales SOL guardadas del cliente y la [entrada oficial de la casilla](https://casillaelectronica.sunafil.gob.pe/si.inbox/Login/SUNAT).

En **Bandejas**, el enlace **SUNAFIL** abre la casilla del cliente seleccionado. El piloto queda deshabilitado de inicio. Al consultar, cierra el resumen de **Notificaciones** si aparece y recorre todas las páginas de **Sunafil te Orienta**. En **Fiscalización**, **Cobranza**, **Acciones Previas**, **Formalización** y **Seguridad y Salud en el Trabajo** consulta la primera página. Si no puede confirmar un listado o completar un recorrido, conserva lo importado y avisa. El botón **Abrir casilla oficial** permite consultar los documentos en el portal. El worker obtiene los datos visibles del listado sin abrir filas ni registrar lecturas. Los datos de SUNAFIL quedan fuera de las bandejas y la programación de SUNAT.

**Probar acceso directo** en la bandeja de un cliente abre la página pública del Buzón SOL y pulsa **Mi Buzón SOL**. Signum espera que el portal entregue la bandeja al autenticar. Esta opción manual registra una revisión normal del cliente. Si SUNAT no entrega el listado, el resultado conserva el motivo y puedes elegir el botón habitual en otra revisión. La cola programada conserva su entrada habitual.

En el acceso normal y asistido, Signum espera a que cargue el documento del formulario antes de rellenarlo. Si tras enviarlo solo aparece «Bienvenidos a SUNAT» durante cinco segundos en la raíz de seguridad, abre una vez la entrada pública de SOL en la misma pestaña. Si la sesión permite llegar al menú, continúa la revisión. Si SUNAT vuelve a pedir la clave, el proceso se detiene sin volver a enviarla.

En **Última revisión**, `formulario_sol_incompleto` indica que falló la carga antes de rellenar los campos. `retorno_sol_incompleto` indica que persistió la bienvenida o falló la navegación de recuperación. `sesion_sol_no_iniciada` indica que se detectó el formulario sin confirmar la sesión. No se debe inferir que la clave sea incorrecta. La recuperación se ha probado con páginas ficticias y queda pendiente de confirmación en Contabo.

En modo asistido, Signum pulsa **Continuar sin código** si SUNAT ofrece esa opción en su pantalla de método de autenticación. Completa los otros avisos que aparezcan en el visor. Signum espera a que el menú lleve dos segundos visible y sin avisos antes de pulsar **Buzón Electrónico**.

En Contabo, **Sincronizar con visor** ejecuta el flujo asistido de `signum:ver-acceso`. El botón aparece para administradores cuando el visor está activo. Conserva abierto el túnel SSH y usa **Abrir visor noVNC** para ver la ventana y atender los avisos mientras avanza la revisión. Consulta la [guía del visor](../deploy/CONTABO.md#visor-temporal-del-acceso-sunat).

**Sincronizar** espera dos segundos con el menú visible y sin avisos antes de pulsar **Buzón Electrónico**. Si el primer clic no genera solicitudes de SUNAT y sigue visible el mismo menú sin bandeja, Signum puede repetir el clic una vez después del tiempo normal de espera. El reintento se limita al menú y ocurre dentro de la misma sesión.

Si «Sincronizar con visor» termina con `error_navegador` y noVNC estuvo blanco durante el proceso, revisar la última línea de `web/storage/logs/navegador_worker.log` dentro del contenedor web. El registro guarda solo tipo de excepción, ubicación en el código y una categoría fija para algunos fallos de Chromium; no contiene mensajes de Playwright, URLs ni datos de la cuenta. La pantalla blanca después de terminar una revisión es normal porque Chromium se cierra.
Desde la siguiente actualización, la ubicación del registro prioriza una línea del código Signum si Playwright añade frames internos. La línea anterior `zones.py:58` solo indicó una espera agotada dentro de Playwright.
Una prueba local en Contabo con una página ficticia de fondo negro confirmó que noVNC mostraba blanco mientras Chromium visible se abría desde `web`. El visor ahora desactiva MIT-SHM en Xvfb por la separación IPC de los contenedores. La corrección visual sigue pendiente de comprobar en Contabo; primero repetir la página ficticia tras reconstruir `visual`.

Si la última página anuncia correos y queda vacía, Signum amplía una vez la espera sin volver a pulsar la flecha. Si persiste vacía, conserva el avance y muestra `pagina_sol_vacia`.

## Resumen y bandeja unificada

En la barra lateral abre **Resumen** para ver los correos pendientes, tus clientes visibles y sus revisiones recientes con errores o estado parcial. **Todos los correos** combina Notificaciones y Mensajes y muestra primero los correos más recientes, también cuando se aplican filtros. Busca por asunto, nombre o RUC, filtra por bandeja, pendientes o adjuntos y navega por páginas. La consulta respeta las asignaciones del usuario. Abrir la vista unificada no marca correos como leídos.

En esta PC abre `web/iniciar_web.cmd`. El primer arranque solicita el correo del administrador y una contraseña propia de 12 caracteres como mínimo, con confirmación. Cuando la consola indique que el servidor está listo, abre http://127.0.0.1:8183. Para detenerlo usa Ctrl+C. No se necesita Docker.

La pantalla de ingreso se adapta a escritorio y celular. Usa el correo y la contraseña de tu cuenta del panel. El navegador puede autocompletar ambos campos.

Después de actualizar el código local, cierra el servidor y vuelve a iniciarlo con `web/iniciar_web.cmd` para aplicar las migraciones nuevas. Si una versión anterior sigue abierta, Configuración pedirá reiniciarla y el buzón seguirá accesible. Resumen ocupa el ancho disponible en escritorio y se adapta al celular.

El lanzador configura Laravel en production, depuración desactivada y sesiones cifradas. Usa el servidor integrado de PHP solo en loopback. No lo expongas a la red ni a Internet. El usuario confirmó que la sincronización real funciona en esta instalación local. No es el servidor de producción del VPS.

## Trabajadores y actividad

En **Configuración → Trabajadores**, abre **Editar credenciales** para cambiar el nombre, el correo o la contraseña. Deja en blanco los dos campos de contraseña para conservarla. Un cambio de correo o contraseña obliga a volver a iniciar sesión. **Eliminar** retira las credenciales y asignaciones, y conserva la autoría de las lecturas anteriores.

Desde **Configuración**, el administrador puede registrar trabajadores con correo y contraseña del panel de al menos 12 caracteres. Asigna clientes desde **Editar cliente**. Desactivar impide el siguiente acceso y conserva las lecturas. Reactivar requiere un nuevo inicio de sesión y devuelve acceso a los clientes que sigan asignados. Revisa las asignaciones antes de reactivar.

## Directorio e importación de clientes

En escritorio puedes deslizar la barra lateral para recorrer todos tus clientes. El indicador de desplazamiento toma el color del tema. En móvil se muestran tres por página con flechas. Busca por nombre o RUC para filtrar toda la lista.

Abre **Clientes** en la barra lateral. Cada fila muestra el nombre, el RUC y el total sin leer. Los administradores pueden sincronizar, abrir el visor cuando esté disponible, editar y archivar desde esa fila. Los trabajadores ven los clientes que tienen asignados.

Para un alta masiva, abre **Importar varios clientes** y descarga la plantilla. Completa `ruc`, `razon_social`, `usuario_sol` y `clave_sol` en una fila por cliente. Conserva la columna RUC como texto y guarda en CSV UTF-8, con `;` o `,` como separador. El límite es de 500 clientes por carga. Si hay una fila inválida o un RUC duplicado, corrige el archivo y súbelo de nuevo. Los clientes se crean sin asignar y con sincronización manual. Las claves se cifran al guardarlas. La plantilla descargada viene vacía y conviene borrar del equipo las copias del CSV que contengan claves cuando termines.

**Actividad de clientes** muestra los 20 cambios más recientes, incluido el archivo y la restauración. El registro empieza al instalar esta actualización y no reconstruye eventos pasados.

## Editar cliente

Como administrador, selecciona un cliente activo y pulsa **Editar cliente**. Mantén vacíos los dos campos SOL para conservar la clave. Si deseas renovarla, escribe ambos datos. El RUC queda fijo. El formulario muestra las diez últimas ediciones.

Marca a todos los trabajadores que deban conservar acceso. Para dejar el cliente solo a administradores, desmarca los trabajadores y activa **Retirar todos los accesos de trabajadores**. Si todas las casillas están vacías, se conserva la asignación actual.

## Preparación

En otra PC prepara Python y Chromium siguiendo la guía principal. Desde la raíz ejecuta `composer install --working-dir=web` con PHP 8.3 o posterior de la serie 8. Composer utiliza el PHP de la terminal.

Ejecuta `.\web\iniciar_web.cmd --check` para ver la versión y ruta de PHP y comprobar Laravel, SQLite y la presencia del entorno Python sin abrir el puerto ni ejecutar migraciones. Para iniciar usa `.\web\iniciar_web.cmd` sin argumentos. Si ya está activo, abre http://127.0.0.1:8183.

El lanzador busca primero en PATH, luego en las instalaciones de usuario, Program Files, Laragon, C:\php y XAMPP. Selecciona el primer PHP 8.x desde 8.3 con mbstring, OpenSSL y soporte SQLite. Si falta activar pdo_sqlite o sqlite3, intenta cargar solo las extensiones necesarias para ese proceso. No modifica php.ini ni el PATH permanente. Para instalaciones en otras carpetas, agrega la carpeta de php.exe al PATH.

La primera vez genera web/.env si no existe y no hay una base previa. Conserva APP_KEY, necesaria para recuperar las claves SOL cifradas con AES-256-GCM. Respalda web/.env y web/database/signum.sqlite por separado. No uses key:generate con datos existentes. Restringe el acceso de Windows a ambas rutas.

La base de escritorio, la antigua demo database.sqlite y la base signum.sqlite son independientes. No hay usuarios ni contribuyentes precargados en la instalación nueva. No se transfieren lecturas o cuentas entre bases. La antigua demo del puerto 8181 puede cerrarse.

## Operación

1. Como administrador, pulsa **Registrar cliente**. Solo registra cuentas autorizadas. Indica el RUC, el usuario y la Clave SOL. La razón social y la asignación a un trabajador existente son opcionales.
2. Selecciona **Sincronizar** o **Con verificación** para intervenir en Chromium. El worker usa la misma lógica SUNAT del escritorio. SOL puede marcar como leído cada documento abierto para traer el contenido. La revisión interna sigue pendiente hasta marcarla. En Windows la tarea automática permanece desactivada.
3. Espera a que termine la revisión. El servidor local atiende una solicitud a la vez. El panel muestra el estado y las altas, conserva avances parciales y registra el primer lector. No repitas accesos con credenciales incorrectas.
4. **Eliminar cliente** requiere confirmación. Quita el acceso del equipo y conserva los datos, incluidas las credenciales cifradas. **Configuración** permite restaurar el cliente con las asignaciones anteriores.

## Sincronizar clientes

«Con verificación» requiere Chromium visible y se ofrece solo en Windows local. En el VPS Linux, la solicitud se rechaza antes de abrir SUNAT. Si una cuenta termina con `listado_no_confirmado:seguridad`, revisar el resultado guardado y la conectividad pública; una cuenta distinta puede sincronizar correctamente en el mismo VPS. No reintentar automáticamente ni interpretar cero altas como buzón vacío.

Si ves **0 nuevos** junto a **error**, la revisión no acredita que el buzón esté al día. En particular, `listado_no_confirmado:seguridad` significa que al agotarse la espera se detectó el dominio de seguridad de SUNAT. En versiones anteriores podía ser un marco secundario. Evita reintentar en lote o cambiar la clave basándote solo en este aviso.

Si el menú abre pero no aparece el iframe del buzón, el diagnóstico informa `buzon_no_cargado` seguido de `sin_solicitud`, `solicitud_pendiente`, `solicitud_reset`, `solicitud_fallida`, `solicitud_http_4xx`, `solicitud_http_5xx` o `respuesta_sin_iframe`. Es una categoría observada tras el clic, no una conclusión sobre la causa. No se conservan direcciones, cabeceras ni contenido.

Las revisiones nuevas distinguen `documento_sin_iframe` si respondió algún recurso de página y `datos_sin_iframe` si solo respondieron solicitudes de datos. El código anterior `respuesta_sin_iframe` no indicaba cuál de los dos ocurrió. La respuesta puede pertenecer a un recurso secundario de SUNAT.

Cuando se recibe un documento sin el iframe, la revisión siguiente puede indicar `pantalla_aviso`, `otro_iframe`, `menu_sin_iframe` o `pantalla_sin_controles`. Son señales de estructura, no del contenido. Un formulario de acceso que persiste tiene el código `sesion_sol_no_iniciada`. Ninguno de estos resultados debe interpretarse como buzón vacío.

Las revisiones nuevas distinguen `seguridad_marco` (marco secundario), `seguridad_tras_opcion` (espera tras la opción ofrecida por SOL), `seguridad_reset` (conexión reiniciada) y `seguridad_http_4xx` o `seguridad_http_5xx`. Las incidencias de red reflejan la última categoría observada en documentos o solicitudes de datos del menú o seguridad durante el acceso. No demuestran por sí mismas la causa. La detección de un campo de código visible requiere intervención. Estos diagnósticos no guardan URL, respuestas, cabeceras ni códigos de verificación.

Como administrador, usa **Sincronizar** para un cliente o **Sincronizar todos** para abrir la selección. Desmarca Todos los disponibles para elegir desde cero. La búsqueda por nombre o RUC no cambia las casillas. Los clientes sin credenciales quedan deshabilitados. Los archivados quedan fuera. La ejecución en grupo es manual e incluye los de frecuencia manual si se marcan. Si uno requiere verificación, usa después su botón individual.

Mantén abierta la pestaña hasta terminar. Se procesa un cliente por vez y puedes detener el lote después del cliente actual. El porcentaje superior representa clientes procesados, incluidos los que terminaron con incidencias. La otra barra usa el total informado por SOL para cada bandeja y vuelve a empezar al cambiar de carpeta. Si se desconoce el total, la barra es indeterminada. Tras 60 segundos sin avance se avisa de la espera, sin asumir que el proceso falló. El límite por cliente es de 15 minutos.

Activa **Avisarme al terminar la sincronización** antes de iniciar y concede permiso al navegador. Se muestra un resumen por ejecución manual, incluso con incidencias. Los avisos del sistema dependen del navegador y sus permisos. No hay notificaciones push de tareas desatendidas. Pulsa **Actualizar buzón** para refrescar los contadores.

En **Registrar cliente** o **Editar cliente**, elige Solo manual, Cada 15 minutos, Cada 30 minutos o Cada hora. La programación se guarda en la base y solo funciona con el programador del VPS activo. El tiempo se cuenta desde la última revisión registrada, incluida una revisión manual. Las cuentas sin historial entran al primer ciclo si tienen frecuencia automática.

En **Configuración → Sincronización diaria** puedes activar y guardar un horario para cada entidad en hora de Perú. SUNAT cubre a todos los clientes activos con credenciales y su horario sustituye temporalmente las frecuencias individuales. SUNAFIL consulta el resumen de los clientes activos con credenciales y con la casilla habilitada en **Editar cliente**. Requiere también `SIGNUM_SUNAFIL=true` en el VPS. El horario de SUNAFIL se instala desactivado y las descargas se solicitan desde la consulta manual.

Cada horario comienza en el siguiente turno tras guardarlo. Si el programador estuvo detenido, recupera el turno pendiente al volver. Una revisión manual de la misma entidad desde la hora del turno cuenta como revisión del día. Ambas entidades usan la misma cola y sus resultados se consultan por separado en **Automatización**. Se requiere el perfil de automatización activo en el VPS.

## Mensaje y adjuntos

Pulsa el asunto en Notificaciones o Mensajes. Abrir el detalle marca el correo como leído en Signum para todo el equipo y registra la primera apertura de cada usuario con fecha y hora; el detalle muestra quiénes lo abrieron. Recargarlo no duplica la apertura. El primer lector y su hora compartida no cambian cuando entra otra persona. El historial de aperturas por usuario empieza con esta actualización; para correos anteriores sigue visible la primera lectura compartida. La bandeja, Todos y Resumen vuelven a consultar sus lecturas y contadores al regresar, incluso con el botón Atrás del navegador. Para recuperar un correo puntual, el administrador puede pulsar **Reintentar ahora** o **Actualizar desde SUNAT**. En Windows existe la opción **Con verificación**. Consultar SOL puede marcar el documento y vistas previas de otras páginas como leídas allí; Signum no envía a SOL su estado de lectura interno.

El texto y los adjuntos quedan en tablas privadas de la base. Protege también sus respaldos. Los trabajadores asignados pueden consultar el texto, abrir PDF y descargar archivos. Se prueban hasta diez controles de descarga directa por importación y se aceptan PDF, ZIP, XML y TXT de hasta 8 MiB por archivo. Un mismo contenido se guarda una vez por documento mediante SHA-256. Se conservan versiones anteriores. No se ejecuta HTML del correo ni se descomprimen archivos. La extensión y el formato no garantizan que un archivo sea seguro.

Si SUNAT entrega contenido de texto con un nombre terminado en `.txt.pdf`, Signum lo guarda con extensión `.txt` cuando los bytes son texto, y lo ofrece como **Abrir TXT**. Los PDF reales se identifican por la firma del archivo.

Si una importación individual termina con el código 11, revisar `web/storage/logs/detalle_worker.log` en la raíz del proyecto. En el VPS, esta ruta pertenece al volumen persistente de la web. El registro indica el código interno, la bandeja, la etapa de espera del iframe y la ubicación de la excepción cuando se conocen. Solo admite códigos previstos; no guarda URLs, credenciales ni contenido del mensaje. Una línea anterior que solo diga `PortalError@sunat_buzon.py:80` no conserva el motivo y no permite reconstruirlo sin otro intento autorizado.
La etapa `consulta_iframe_fallida` indica que Playwright no pudo consultar el iframe; `iframe_ausente` indica que la consulta respondió sin encontrarlo. La versión anterior no distinguía ambos casos. El registro clasifica algunos errores de Playwright sin incluir su mensaje original.
Si la revisión termina con `listado_no_confirmado`, el worker no confirmó la bandeja y aún no llegó al cuerpo del correo. El sufijo `seguridad`, `menu`, `otro_portal` o `sin_marco_sunat` identifica solo la categoría de pantalla observada al agotarse la espera. No prueba por sí solo la causa ni autoriza reintentos automáticos. En el VPS, `detalle_worker.log` está dentro del contenedor en `/opt/signum/web/storage/logs/`.
`buzon_no_cargado` indica que se pulsó el menú pero no apareció un listado confirmado. En el VPS el trabajador espera más tiempo después de ese clic; si aun así falla, el motivo añade una categoría estructural como `iframe_sin_lista` o `lista_oculta`. No se guardan capturas, texto, URL ni identificadores del portal.
En un diagnóstico del VPS Chromium recibió `ERR_CONNECTION_RESET` al solicitar la página pública de entrada, mientras que una consulta anterior con PHP había respondido HTTP 200. Como no se midieron en la misma ejecución, falta comparar `curl`, PHP y Chromium antes de atribuir el retraso al worker o al navegador.
En una comparación posterior, `curl` y Chromium recibieron reset, mientras que PHP recibió algún contenido (no se imprimió su código HTTP). La diferencia está observada en la misma imagen, pero su causa puede estar en TLS, negociación HTTP, redirecciones o el extremo remoto; no se ha validado una solución.

En una comprobación posterior, `curl` y Chromium headless desde Windows local también recibieron un reinicio al abrir la entrada pública sin credenciales. La prueba local que sincronizó correctamente fue anterior. La incidencia no está aislada al VPS. Comparar ambas redes en el mismo momento antes de cambiar Chromium o el scraper.
En algunos correos SOL coloca el cuerpo directamente en `div#contenedorMensaje.contentDiv`. El lector espera a que `input#idCodigoDetalle` identifique el mismo correo y a que el texto se estabilice antes de guardarlo. La variante de iframe sigue admitida. Esta extracción se probó con páginas ficticias; falta comprobar el resultado de esos correos en una sincronización real autorizada.

Sincronizar, Con verificación y la cola del VPS usan la misma sesión para traer el listado, el cuerpo y los adjuntos. Se incluyen los correos antiguos sin contenido que sigan apareciendo en SOL. Los completos se omiten salvo que aparezca un indicador de adjunto sin archivo local. Si un archivo falla, se conserva el avance y se indica cuántos documentos quedaron pendientes. Pasados diez minutos se dejan de iniciar detalles para reservar tiempo al listado. La próxima revisión vuelve a intentar los pendientes. En una notificación real se verificaron dos PDF distintos. El lector distingue **Adjunto del correo** y **Enlace del mensaje**. Pulsa el texto subrayado para descargar la copia guardada. Si no se conoce la posición original, el enlace aparece al final del cuerpo. La siguiente sincronización revisa los documentos anteriores con archivos de origen enlace para recuperar su posición. La migración de origen hace que la siguiente sincronización vuelva a revisar los detalles antiguos sin comprobación de enlaces. El lector compacta los espacios y párrafos al mostrar el contenido, conservando el texto original. Queda validar otros tipos de archivo y ventanas emergentes. Cuando falte un archivo, comprobar el original en SUNAT.

Si SOL anuncia un total distinto de los códigos que efectivamente muestra, la revisión terminada ya no se etiqueta como incompleta solo por ese contador. Una página vacía, repetida o un rango inválido sigue generando estado parcial y conserva el avance.

En la bandeja aparece un indicador numerado junto a cada asunto cuyo cuerpo o adjuntos siguen pendientes. La banda superior informa cuántos hay. Los números siguen el orden por fecha dentro de la carpeta, aunque se cambien filtros o páginas; abre el correo correspondiente para revisar lo que sí se importó. No significa que el asunto no se haya guardado.

## Etiquetas y lectura compartida

El lanzador aplica la migración de `documento_etiquetas`. Al sincronizar, Signum importa de las filas visibles de SOL las etiquetas y su color de fondo. Los documentos anteriores reciben las etiquetas al volver a sincronizar la página correspondiente. No se infieren por asunto. Si el portal no entrega una página, se conservan las etiquetas de los documentos no revisados.

Pulsa una etiqueta bajo el asunto o en la fila de colores situada bajo el buscador. La seleccionada muestra una marca y un borde. Se filtra la bandeja actual del cliente, combinando el resultado con la búsqueda y los filtros de lectura o adjunto. Selecciona «Todas las etiquetas» para quitar esa restricción.

«Marcar todos como leídos» pide confirmación y afecta a todos los pendientes de la bandeja de ese cliente para el equipo, incluso fuera del filtro y en otras páginas. Conserva el primer lector y la hora de documentos ya revisados. No modifica SOL ni la otra bandeja.

## Pruebas y despliegue pendiente

Desde web ejecuta `php -d extension=pdo_sqlite -d extension=sqlite3 vendor/bin/phpunit` en Laragon. Desde la raíz ejecuta `.venv\Scripts\python.exe -m unittest web.tests.test_worker_local` con PHP en PATH. Las pruebas usan datos ficticios en bases temporales.

Docker Compose en `web/compose.yaml` sigue siendo un entorno aislado de desarrollo en el puerto 8182, sin worker ni conexión SUNAT habilitada. No lo uses para clientes reales. La [guía de MariaDB](../deploy/ENSAYO.md) describe el ensayo independiente en el puerto 8184. La composición distinta de producción ya sirve la instalación vacía en Contabo, con automatización desactivada.

## Primera instalación en Contabo

Contabo tiene una instalación nueva con MariaDB vacía, volumen propio, APP_KEY nueva y un administrador creado con signum:admin en la terminal privada. No se copiaron la base, el archivo .env, los clientes, usuarios, credenciales SOL, documentos, adjuntos ni lecturas de Windows. El registro de clientes comenzará desde cero. La instalación local sigue intacta. Las migraciones de estructura se aplicaron en la base nueva. Se verificó que no hay clientes ni documentos. La primera sincronización de cada cliente nuevo traerá el historial disponible en SOL. La programación sigue desactivada.

La composición de producción y su procedimiento están en [Contabo](../deploy/CONTABO.md). Usa MariaDB 10.11 separada de QPOS, el certificado comodín y la red `proxynet` del VPS. El archivo de claves se crea allí una sola vez y queda fuera de Git.

Para actualizar la instalación existente desde el VPS, ejecuta `bash /opt/signum/web/actualizar_vps.sh`. La primera instalación del script y el requisito de respaldo cuando ya hay datos se explican en la guía de Contabo. Ejecutarlo no activa la cola ni inicia una sesión en SUNAT.

## Cola web del VPS

**Última revisión** indica si Signum ejecutó la revisión de forma **Automática** o **Manual**. El menú **Automatización** para administradores muestra por cliente activo la última revisión automática, su fecha en hora de Perú y su resultado. **Sin ejecución automática registrada** significa que todavía no hay una revisión identificada como automática. Las revisiones anteriores a la migración dicen **Origen no registrado**.

Preparación para Linux. No se instaló Cron ni se inició la cola. El worker admite SQLite local o MariaDB por TCP con DB_CONNECTION=mariadb, DB_COLLATION=utf8mb4_bin y SIGNUM_WEB_MARIADB=true. Requiere migraciones, entorno Python y Chromium. No ejecutar además deploy/sunat.crontab para las mismas cuentas.

1. Mantener SIGNUM_VPS_SYNC=false hasta autorizar la puesta en marcha. Configurar APP_ENV=production, APP_DEBUG=false, SIGNUM_SUNAT_LOCAL=true, SIGNUM_VPS_ADMIN_ID con el ID interno del administrador responsable, CACHE_STORE=database y DB_QUEUE_RETRY_AFTER=1000. Compartir base, clave de aplicación y directorio de bloqueos entre procesos.
2. En el VPS autorizado, poner SIGNUM_VPS_SYNC=true, actualizar la caché de configuración y verificar con `php artisan schedule:list` desde web. Ejecutar `php artisan schedule:run` cada minuto con un solo programador. Laravel evalúa cada minuto si ya corresponde encolar cada cliente según su frecuencia. SOL puede marcar como leído cada documento consultado.
3. Supervisar un proceso separado `php artisan queue:work database --queue=sunat --tries=1 --timeout=930 --sleep=3` con PCNTL. Reiniciarlo después de cambios de código o configuración. Python tiene 900 segundos por cliente. Vigilar la antigüedad de trabajos pendientes y `php artisan queue:failed`.
4. El estado parcial conserva filas y permite otra revisión en el siguiente ciclo. El estado error excluye al cliente hasta una revisión manual sin error. Revisar la causa antes de volver a ingresar. Los códigos worker_9 y worker_10 corresponden a tiempo agotado y Python ausente. Para detener la automatización, detener programador y consumidor, desactivar la opción y renovar la configuración.
En Windows el controlador pasa al worker las rutas de sistema y de perfil necesarias para Winsock y Chromium. Si aparece 10106, prueba el arranque desde PHP -S con la suite del worker. La prueba de PHP por consola no reproduce este caso. Las pruebas no acceden a SUNAT.
