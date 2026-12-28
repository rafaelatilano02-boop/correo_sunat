# Signum SOL · Requisitos del producto

El estudio necesita revisar varios clientes en una sola web, separar Notificaciones y Mensajes y saber qué documentos faltan por atender. Abrir el detalle local marca el correo como leído para el equipo y registra la primera apertura de cada usuario. El primer lector compartido se conserva. El historial por usuario comienza con la nueva migración; no se infieren aperturas anteriores. Una vista previa en SOL no equivale a lectura interna. Al volver del detalle, la bandeja, Todos y Resumen deben reflejar inmediatamente la lectura y los contadores actuales, incluso si el navegador restaura una página del historial. Se añadieron respuestas sin caché y recarga de vistas restauradas; la prueba usa páginas ficticias y queda pendiente la comprobación visual con la sesión local del usuario.

## Fase 1 · Sincronización y bandejas

- Una consulta manual real en Contabo con el formulario directo confirmó `sunafil_retorno:conexion_reiniciada` y tardó unos tres minutos. El worker detiene la búsqueda de categorías cuando se reinicia la navegación principal hacia SUNAFIL. El corte temprano está probado con eventos simulados. El problema de conectividad en el VPS sigue pendiente.

- SUNAFIL admite una prueba manual con el enlace oficial del formulario SOL configurado temporalmente en el entorno privado del VPS. Chromium local confirmó que la entrada pública genera ese enlace. El worker valida el formulario y el retorno exactos. La prueba no se aplica a las revisiones programadas. Falta comprobar con un cliente si el VPS puede completar el retorno a SUNAFIL.

- La consulta manual de SUNAFIL fallaba de inmediato en Contabo con `ModuleNotFoundError`: el filtro de Docker excluía `web/sunafil_archivos.py`. La imagen incluye el archivo y comprueba su importación al construirse. El worker también acepta la consulta programada en modo de resumen, sin visor ni adjuntos, y registra su origen automático. Falta validar la imagen actualizada en Contabo.

- SUNAFIL tiene un horario diario propio en hora de Perú, desactivado por defecto. El programador del VPS encola el resumen de clientes activos con SUNAFIL habilitado y credenciales SOL. Comparte la cola con SUNAT y conserva el historial por entidad en Automatización. Un error requiere revisión manual antes de reanudar ese cliente. La programación se verifica con datos ficticios; queda pendiente la primera ejecución real en producción.

- El resumen SUNAFIL presenta una fila por registro. Acciones Previas alinea las fechas, el plazo y los adjuntos en columnas. Las categorías y la tabla se pueden desplazar horizontalmente si faltan ancho.

- La consulta real importó siete Acciones Previas y mantuvo Cobranza pendiente. El listado guarda por separado depósito, efectos, acuse, fecha de notificación, plazo y fecha límite cuando aparecen. Una opción de consulta permite guardar PDF y otros archivos con enlaces directos de la casilla. El listado indica si quedan archivos para consultar en SUNAFIL. Las pruebas de fechas, descarga y permisos usan contenido ficticio. Falta verificar qué controles usa la casilla real para entregar los archivos.

- El usuario observó Cobranza vacía y mostró el listado real de Acciones Previas. El worker confirma Cobranza vacía si identifica su vista y la tabla lo indica expresamente. En Acciones Previas importa el tipo de requerimiento, el registro y la fecha de depósito. El recorrido y los estados vacíos se prueban con páginas ficticias. Falta confirmar el ajuste en el portal real.

- SUNAFIL usa la barra lateral del buzón y conserva la bandeja seleccionada al cambiar de cliente. Editar cliente contiene la habilitación de SUNAFIL e indica por separado si el usuario SOL y la clave están registrados, sin cargar su valor en los controles.

- El usuario vio cinco páginas con 50 registros en Sunafil te Orienta. El worker recorre sus páginas, verifica los cambios de rango y filas, y conserva el avance si la siguiente página no se confirma. La prueba ficticia recorre cinco páginas y reproduce una página repetida. En el panel, SUNAFIL aparece en Bandejas para el cliente seleccionado.

- El resumen web de SUNAFIL separa las seis categorías y muestra el total importado por cliente en cada una. Cada categoría tiene su propio listado paginado. Los registros anteriores cuyo código carece de una categoría reconocida siguen disponibles sin asignarles una categoría.

- La consulta con visor de SUNAFIL llegó al inicio del empleador y quedó allí con el menú visible. El piloto reconoce también opciones del menú sin enlace navegable y reporta la primera categoría pendiente junto a la etapa que no pudo confirmar. La consulta real posterior importó siete registros y terminó parcial con `sunafil_categorias_pendientes:fiscalizacion:listado_no_confirmado`.

- La captura real de Fiscalización mostró «Listado de Notificaciones» con una tabla de órdenes de inspección y el mensaje «Ningún dato disponible en esta tabla». El worker reconoce esa tabla cuando está vacía. Si contiene órdenes, devuelve `ordenes_requieren_revision` y continúa con las demás categorías. Ambas variantes se prueban con páginas ficticias. Falta confirmar el ajuste en el portal real.

- La primera consulta automática local de SUNAFIL terminó con `sunafil_categorias_pendientes` y cero altas. Para observar en qué pantalla se detiene, **Consultar con visor** abre Chromium en Windows local. Ejecuta la misma consulta de resumen y, si falla, deja la ventana disponible hasta 15 segundos para observar el resultado. Falta la validación contra el portal.

- La navegación manual de SUNAFIL en Windows mostró primero un resumen de notificaciones por categoría. Tras cerrar el cuadro, «Sunafil te Orienta» abrió un listado con Categoría, Fecha de Depósito, Asunto, Estado y Opción. El piloto entra a las seis secciones de notificaciones observadas en el menú e importa solo la primera página de cada una sin operar sobre las filas. La identidad de los documentos distingue las categorías. Si alguna sección no se confirma o tiene más páginas, conserva lo importado y devuelve una incidencia. El recorrido se valida con datos ficticios. Las demás variantes de listados y la consulta automatizada real quedan pendientes.

- Se incorpora **Casilla SUNAFIL** como piloto web manual para empleadores. Requiere habilitación del entorno y autorización por cliente. Solo registra el resumen visible de la primera página, con revisiones y notificaciones separadas de SUNAT. Los selectores se comprueban con páginas ficticias. La autenticación y el listado reales quedan pendientes de una prueba autorizada.

- La primera consulta real de SUNAFIL se preparó en Windows. La migración del piloto ya está aplicada en la base local y Laravel confirmó que el módulo está disponible. Pasaron 21 pruebas de PHPUnit, 10 pruebas web del worker, detalle y lote, y 43 pruebas de escritorio. Se omitió una prueba que requiere MariaDB de ensayo. La primera consulta contra el portal queda pendiente de la autorización del cliente.

- Cada revisión web nueva registra si fue manual o automática. El panel muestra el origen y el módulo de Automatización lista por cliente el último resultado automático, aunque haya una revisión manual posterior. Los registros previos conservan el origen desconocido. La migración y el registro se comprueban con datos ficticios antes de desplegar.

- La cola y el programador reciben `SIGTERM` al detenerlos. La imagen Apache usa por defecto `SIGWINCH`, que no solicita el cierre normal del worker Laravel. El actualizador conserva el margen de 16 minutos para revisiones activas. Falta comprobar el apagado con los contenedores recreados en Contabo.

- El usuario confirmó manualmente que **Mi Buzón SOL** abre Notificaciones al ingresar. Se agrega una prueba manual por cliente desde la página pública, sin guardar enlaces de autorización ni abrir el Menú SOL como alternativa. El recorrido se comprueba con páginas ficticias. Falta validarlo desde Signum con una cuenta real autorizada.

- La barra lateral reserva espacio para los contadores aunque el nombre del cliente sea largo. Configuración separa los controles de la sincronización diaria y da márgenes uniformes a las tarjetas.

- En escritorio, la barra lateral web tiene un único desplazamiento para todos los clientes, con un indicador fino y semitransparente que sigue el tema. En móvil se muestran tres por página. La búsqueda por nombre o RUC recorre todos los clientes autorizados.

- La pantalla de ingreso web incorpora la identidad visual de Signum SOL, un formulario adaptable y un aviso de credenciales visible junto a los campos. Conserva el flujo de autenticación y admite autocompletado de correo y contraseña.

- Signum Web incorpora el directorio de clientes con acciones por fila, una barra lateral más amplia y tarjetas adaptables. `/todos` ordena por fecha del correo con el ID como desempate. Configuración permite editar credenciales y retirar al trabajador conservando su historial. El alta masiva se hace con una plantilla CSV vacía, valida el lote y aplica el mismo cifrado que el alta individual. Falta aplicar y comprobar estos cambios en Contabo.

- En Contabo, el usuario confirmó que apareció la página ficticia en noVNC y que el comando asistido completó una revisión que el botón web con visor había terminado con `buzon_no_cargado:pantalla_aviso`. El botón pasa al flujo asistido. El worker web normal espera dos segundos de menú estable y puede repetir una vez el clic si sigue en el mismo menú y no se observó ninguna solicitud posterior. La validación de ambas rutas actualizadas con SUNAT real queda pendiente.

- En Contabo, noVNC respondió HTTP 200, pero websockify registró `Connection refused` al conectar al puerto interno 5900. El visor ahora inicia x11vnc con `-noshm`, coherente con MIT-SHM desactivado en Xvfb, y espera su arranque antes de iniciar websockify. Queda comprobar la conexión VNC y la página ficticia en Contabo.

- La prueba ficticia con Chromium visible desde `web` abrió una ventana, pero noVNC solo mostró blanco incluso con fondo negro y texto grande. Esto aísla el problema visual del acceso SOL. `web` y `visual` comparten el socket X11, pero no el espacio de memoria IPC; Xvfb ahora anuncia la extensión MIT-SHM desactivada para forzar el dibujo por el protocolo X11. Es una hipótesis técnica sustentada por el montaje y la prueba visual; falta reconstruir el visor en Contabo y repetir la página ficticia antes de otra sincronización real. Docker local no estaba disponible para ensayar el cambio.

- La revisión web con visor del cliente 1 terminó a las 14:40 con `error_navegador:tiempo_agotado`; noVNC estuvo blanco mientras el panel indicaba «Ingresando a SOL». El registro seguro solo señaló `zones.py:58`, una línea interna de Playwright que no identifica el paso. Se cambia para preferir la línea más profunda de Signum en la traza. La comprobación es simulada; no se ha identificado aún si venció el arranque, una navegación o un selector. Antes de otra sesión SOL, comprobar el navegador visible contra una página ficticia en el contenedor web.

- El usuario confirmó en Contabo que la sincronización normal del cliente 1 terminó correctamente, mientras que «Sincronizar con visor» produjo `error_navegador` y noVNC quedó blanco durante el intento. El modo visible se ejecuta desde el contenedor web mediante el socket X11 compartido; aún no se identificó la excepción. El worker ahora clasifica fallos de red conocidos y registra solo tipo de excepción y ubicación del código en `navegador_worker.log`, sin mensaje, URL ni datos SOL. Las pruebas de este diagnóstico son simuladas; falta obtener el resultado en el VPS antes de modificar Chromium o Xvfb.

- El cliente 4 completó la revisión asistida en Contabo. La sincronización normal terminó con `buzon_no_cargado:pantalla_aviso`. Se añade «Sincronizar con visor» para administradores, con el flujo normal en Chromium visible, el progreso del panel y el mismo guardado de resultados. El visor usa el túnel SSH y comparte un bloqueo con el comando de diagnóstico. La prueba con el portal real queda pendiente.

- Después de actualizar Contabo a `080e8ba`, el usuario confirmó en una revisión real del cliente 2 que Signum pulsó «Continuar sin código» y abrió el buzón automáticamente. La revisión terminó con código 4 y `mensajes:pagina_sol_vacia`, igual que antes de la ampliación de la espera. El acceso asistido quedó confirmado para esa cuenta. La última página sigue pendiente y la revisión permanece parcial.

- En Contabo el usuario vio dos avisos sucesivos tras elegir el método de autenticación y observó que el worker intentó abrir el buzón cuando todavía estaban encima. Las pruebas simuladas reprodujeron el clic prematuro y también un menú con la primera coincidencia oculta. En modo asistido Signum espera a que el enlace visible se mantenga dos segundos sin avisos y vuelve a comprobarlo antes de abrir. El panel explica cuándo se detectó el control pero no se pudo abrir.

- El usuario autorizó elegir «Continuar sin código» cuando la pantalla oficial de método de autenticación ofrece esa opción. La espera asistida la usa una vez en las cuentas que la muestran y deja al usuario los otros avisos o verificaciones. La revisión de Contabo confirmó acceso al buzón y terminó parcial con `mensajes:pagina_sol_vacia`. Si el contador anuncia filas en la última página vacía, Signum amplía la espera una vez y conserva lo ya leído si persiste el vacío. Los escenarios se simulan sin conexión a SOL.

- En una revisión asistida posterior, el cliente 2 llegó a «Método de Autenticación». El usuario eligió la opción oficial y la revisión avanzó a la búsqueda de mensajes. El navegador volvió a mostrar el cuadro de traducción. La imagen del visor aplica la política `TranslateEnabled=false` en las rutas de Chrome for Testing y Chromium. Queda pendiente verificar en Contabo que el navegador cargue la política y confirmar el resultado de la revisión.

- La imagen del visor compiló en Docker Desktop y noVNC respondió HTTP 200. Chrome 161.0.8219.4 en modo visible mostró `TranslateEnabled=false` en `chrome://policy` dentro de un contenedor sin red externa. El contexto de compilación incluye el JSON y el script conserva saltos de línea Linux al obtenerlo con Git en Windows.

- El retorno a «Bienvenidos a SUNAT» también apareció de forma intermitente en una cuenta que había completado una revisión. Se reprodujo con un formulario ficticio que el worker podía rellenar campos antes del evento de carga. Se desconoce si esto causa el fallo real. El worker espera la carga del formulario y, ante la bienvenida aislada y estable durante cinco segundos, abre una vez la entrada pública en la misma pestaña. No reenvía credenciales ni reutiliza enlaces de autorización. Si no logra confirmar la sesión conserva el estado de error. La validación en Contabo sigue pendiente.

- En revisiones visuales anteriores en Contabo, el cliente 2 terminó con `verificacion_pendiente` tras 180 segundos sin detectar el menú y mostró una página de retorno de SUNAT en blanco. Los clientes 1 y 3 completaron revisiones. En una sesión del cliente 1, el usuario cerró manualmente el cuadro de traducción y pulsó «Buzón». El acceso terminó correctamente y se añadió un argumento de arranque para desactivar la traducción. La causa del retorno en blanco sigue sin confirmarse.

- El worker conserva como entrada `MenuInternet.htm`, que redirige al endpoint de autenticación de `api-seguridad.sunat.gob.pe`. La raíz de ese host muestra «Bienvenidos a SUNAT» y no es el formulario de acceso. No fijar una URL capturada que incluya `state` o `code` de autorización.

- En una sesión visual autorizada anterior, SUNAT mostró «Método de Autenticación» y el comando terminó con código 4. La espera asistida se cambió para buscar el menú en marcos y ventanas confiables. Después de actualizar el VPS, dos revisiones visuales de cuentas autorizadas terminaron correctamente; otra cuenta informó `verificacion_pendiente` y una página de retorno vacía, descritas arriba. La prueba automatizada del cambio usa páginas ficticias.

- Se preparó un visor temporal de Chromium mediante Xvfb, x11vnc y noVNC dentro de un servicio Docker con perfil `diagnostico`. Solo se publica en loopback del VPS y se abre mediante túnel SSH. El usuario construyó la imagen en Linux, comprobó el visor HTTP y observó una sesión autorizada. El servicio se apaga al terminar el diagnóstico.

- El usuario confirmó que noVNC conecta en Contabo después de reconstruir el visor con `-ac` en Xvfb y TCP deshabilitado.

- KUYCHI terminó con `listado_no_confirmado:seguridad` después de que otra cuenta del mismo VPS completó 19 altas. «Con verificación» terminó en dos segundos dentro del contenedor, que no dispone de ventana de escritorio para intervenir. Ocultar ese control en Linux y rechazarlo en el controlador. La revisión de KUYCHI queda pendiente; no interpretar cero altas como buzón vacío ni iniciar reintentos automáticos.

- Una revisión normal posterior de KUYCHI terminó en `buzon_no_cargado:sin_iframe`. Se añadió observación de eventos de red después del clic del menú para distinguir solicitud ausente, pendiente, fallida, reiniciada, respuesta HTTP 4xx/5xx o respuesta sin iframe. Solo se guardan esos códigos. Tres escenarios se probaron con Chromium simulado. Falta validar el código observado en una próxima sincronización autorizada en Linux; no atribuir aún la causa a red o al portal.

- La siguiente revisión de KUYCHI informó `buzon_no_cargado:respuesta_sin_iframe`. Ese código incluía cualquier respuesta SUNAT posterior al clic, sin identificar el recurso. Se separan ahora respuestas de documento y de datos en `documento_sin_iframe` y `datos_sin_iframe`. Ambos escenarios se comprobaron con páginas ficticias. Ninguno demuestra por sí solo que respondió la aplicación del buzón.

- KUYCHI informó luego `buzon_no_cargado:documento_sin_iframe`. Tras recibir un documento sin el iframe esperado, el worker clasifica solo controles estructurales fijos: aviso, otro iframe, menú persistente o pantalla sin controles. Un formulario de acceso persistente conserva el código existente `sesion_sol_no_iniciada`. Pruebas simuladas satisfactorias; sigue pendiente identificar la pantalla real en Linux. No se guardan texto ni URL del portal.

- Verificación local de la fase anterior: PHPUnit completó 16 pruebas y 245 aserciones. Las pruebas simuladas de navegación y detalle pasaron. La prueba de lote también pasó al habilitar SQLite en el PHP de Laragon. La restricción específica de Linux está comprobada por revisión de la condición y sintaxis PHP; queda pendiente verificar la interfaz tras desplegarla en el contenedor. No se hizo otra sesión SOL.

- Diagnóstico posterior a los reinicios del VPS. Ambas IP públicas probadas desde Contabo devolvieron `curl` HTTP 000 con reinicio tras el GET. Una comprobación posterior desde Windows local también devolvió reinicio con `curl` y Chromium headless en la URL pública, sin credenciales. La sincronización local satisfactoria fue anterior y no es una comparación simultánea. El reset no demuestra un problema exclusivo del VPS ni identifica al responsable. Repetir las comprobaciones públicas en el mismo momento desde ambas redes antes de modificar el worker.

- Incidencia comunicada en Contabo el 20/12/2026 a las 20:30. El resultado `listado_no_confirmado:seguridad` indica que al vencer la espera se observó el dominio de seguridad sin confirmar la bandeja. Cero altas no acredita que no haya correos. El registro anterior no distingue un marco secundario ni permite atribuir el fallo a credenciales, red o verificación.
- Diagnóstico local con páginas ficticias. Diferenciar un marco secundario, espera tras la opción oficial, campo de código, reinicio de conexión y respuestas HTTP 4xx/5xx durante el acceso. Mostrar una advertencia también para el código previo. Sin reintentos, URL ni cuerpos en el diagnóstico. Pendientes la comparación pública TLS/redirecciones y la validación autorizada en Linux. No se ha demostrado una corrección de la incidencia real.

Implementada. El usuario confirmó que la sincronización real funciona desde la web local.

- Identificar altas por cliente, entidad, bandeja y código. Importarlas sin leer y sin aviso enviado. Repetir una revisión debe conservar lecturas y evitar duplicados.
- Mostrar una fila de etiquetas con sus colores de fondo a la izquierda bajo el buscador, combinar filtros y permitir marcar toda la carpeta como leída sin afectar documentos posteriores ni otras carpetas.
- Conservar el avance parcial. Si el contador muestra documentos y aparece «Sin registros», esperar la carga y reportar el fallo si persiste. Una diferencia entre el total del contador y los códigos visibles por sí sola queda como aviso, sin declarar incompleta una carga que recorrió sus páginas.
- Evidencia simulada en tests/test_paginacion.py, web/tests/test_worker_local.py y web/tests/Feature/ExampleTest.php. Incluye dos carpetas vacías, solo Mensajes, cambio de frame, página incompleta y carga tardía.
- La confirmación general no documenta casos individuales de recuentos, etiquetas o colores. Se validaron dos PDF distintos en una misma notificación real de SOL, uno de la lista de adjuntos y otro enlazado desde el cuerpo. Se probó con datos ficticios la descarga desde el texto original y el enlace al pie para correos sin posición guardada. Falta comprobar el enlace en línea tras una sincronización real y otras variantes.
- Sincronizar y la tarea del VPS importan el texto y adjuntos directos en la misma sesión de SOL, también para el historial sin contenido. Se saltan documentos completos con enlaces ya revisados y se reintentan pendientes. El lector distingue los dos orígenes y compacta espacios y párrafos sin cambiar el texto guardado. El administrador puede forzar una actualización individual. Cada apertura en SOL puede cambiar la lectura remota. Los trabajadores asignados pueden ver el contenido guardado y descargar adjuntos. Abrir el detalle local marca leído para el equipo y guarda una primera apertura por usuario, visible en el correo. Pruebas simuladas en Chromium y Laravel, persistencia y respaldo con SQLite y MariaDB 10.6.
- La bandeja muestra el número de correos con contenido pendiente y coloca un indicador secuencial junto a cada asunto incompleto para localizarlos entre páginas y filtros.
- Las capturas de una sesión autorizada mostraron una variante con cuerpo directo en `div#contenedorMensaje.contentDiv` e identificador en `input#idCodigoDetalle`; no se conservaron los datos del correo en el repositorio. Signum ahora admite esta estructura y exige que el código y la fila seleccionada correspondan al documento antes de importar texto estable. La simulación pasó; falta confirmar la importación real de esa variante.
- La importación individual que termina con código 11 registra en el volumen local de la web códigos internos permitidos, bandeja, etapa y ubicación. La línea real `PortalError@sunat_buzon.py:80` solo identificó el agregador de errores y no conservó el motivo; el importador ahora detiene el barrido al fallar el correo objetivo y el registro conserva la causa. El intento siguiente registró `detalle_no_confirmado:iframe_ausente` y un error genérico de Playwright; esa etapa también era el valor inicial si fallaba la consulta al iframe, por lo que no demuestra que faltara. El diagnóstico ahora separa ambos casos y clasifica errores conocidos sin guardar sus mensajes. El usuario observó que las Notificaciones importaron y el fallo afecta solo a algunos correos, que visualmente se abren igual dentro del buzón; no se conoce todavía la variante responsable. Una simulación reprodujo la espera agotada cuando el cuerpo cambia dentro del mismo documento del iframe; el lector espera texto nuevo y estable. Pendiente contrastar el diagnóstico corregido con el fallo real; las simulaciones no confirman su causa en SOL.
- En el VPS, una revisión terminó antes de importar contenido con `listado_no_confirmado`, cero altas y un diagnóstico individual en `base_provider.py:299`. La página pública de entrada respondió HTTP 200 desde el contenedor y el checkout coincidía con el commit publicado. Esto no identifica la pantalla que Chromium vio después del acceso SOL ni demuestra un fallo del iframe. El diagnóstico del listado ahora agrega una categoría fija de pantalla (`seguridad`, `menu`, `otro_portal` o `sin_marco_sunat`) sin conservar URL, HTML ni datos de la cuenta. Las pruebas de esa clasificación son simuladas; falta contrastarla en otra revisión autorizada del VPS antes de decidir la corrección del acceso.
- Tras actualizar el VPS, una nueva revisión devolvió `buzon_no_cargado`: se encontró y pulsó el menú, pero el listado no quedó confirmado dentro de la espera. Se amplió solo la espera posterior al clic y, si vuelve a vencer, se informará una categoría fija de estructura (lista visible u oculta, iframe sin lista, pantalla de seguridad o ausencia de frame). Se probó con un buzón ficticio de carga tardía; aún no se ha demostrado que el tiempo de carga sea la causa real en el VPS.
- La versión `add6b7c` volvió a informar `buzon_no_cargado:sin_iframe` y el usuario reporta que la sincronización local tarda unos 10 segundos, mientras que en el VPS pasa de un minuto antes de fallar. Una prueba puntual con Chromium en VPS recibió `ERR_CONNECTION_RESET` al abrir la URL pública. No se ha comparado desde la misma ejecución con curl/PHP ni probado más destinos; el HTTP 200 reportado anteriormente no identifica herramienta ni momento equivalente. La evidencia apunta a conectividad o respuesta de red en el VPS, pero no determina causa ni permite optimizar el barrido. Solicitar comparativa de página pública desde curl, PHP y Chromium antes de iniciar más sesiones SOL.
- La comparación posterior en una misma ejecución del contenedor dio `curl: 000` tras `Recv failure: Connection reset by peer`, PHP recibió respuesta y Chromium falló con `ERR_CONNECTION_RESET`. Esto confirma una diferencia entre clientes HTTP, pero no permite concluir que Chromium esté dañado ni que PHP haya recibido HTTP 200 (la comprobación solo imprimió `HTTP recibido`). Falta revisar redirecciones/certificado y comparar salida TLS de los tres clientes antes de cambiar Chromium o el worker.
- Los adjuntos entregados como texto con nombre terminado en `.txt.pdf` se normalizan a `.txt`; la vista permite abrirlos como texto plano. La firma `%PDF-` decide si el archivo es PDF.

## Fase 2 · Administración

Alcance implementado y probado en Laravel con SQLite en memoria.

- Solo un administrador puede editar clientes activos. El RUC permanece fijo. Cambiar el nombre o el equipo conserva la clave y los documentos.
- Renovar usuario y clave SOL juntos, sin mostrar los valores anteriores ni conectar a SUNAT.
- Reemplazar el equipo asignado o retirar explícitamente todos los accesos de trabajadores. Comprobar los permisos en cada solicitud.
- Mostrar las diez últimas ediciones del cliente con fecha, administrador y campos modificados. No guardar valores sensibles en el historial.
- Crear, desactivar y reactivar trabajadores desde Configuración. Invalidar sesiones anteriores, exigir un nuevo ingreso tras la reactivación y excluir usuarios inactivos de nuevas asignaciones.
- Registrar también creación, archivo y restauración de clientes. Mostrar los últimos 20 eventos en Configuración. Cobertura en web/tests/Feature/ExampleTest.php.

## Fase 3 · Revisiones programadas

Preparada y probada con datos ficticios. Desactivada en Windows y sin despliegue real.

- El administrador puede sincronizar uno, todos o una selección de clientes disponibles. El lote manual usa la pestaña abierta y admite detener después del cliente actual.
- Mostrar clientes procesados, avance por bandeja si SOL informa el total, tiempo transcurrido y aviso tras 60 segundos sin novedades. Al terminar mostrar el resultado y, con permiso, un aviso de navegador por ejecución manual. Sin contenido fiscal en el aviso.
- Frecuencia por cliente de solo manual (por defecto), 15, 30 o 60 minutos. Como alternativa, el administrador puede activar en Configuración una hora diaria común para todos los clientes activos con credenciales, en hora de Perú (23:00 por defecto). Mientras está activa, sustituye las frecuencias por cliente; al desactivarla, estas vuelven a aplicarse. La siguiente hora diaria después de activarla es la primera elegible; si el programador estuvo detenido en esa hora, recupera el turno pendiente al volver. En el VPS habilitado Laravel comprueba cada minuto las cuentas sin error pendiente. La sincronización manual sigue disponible.
- Mantener un solo trabajo pendiente o activo por cliente. Volver a comprobar permisos y estado antes de iniciar Python. No incluir credenciales en la cola.
- Conservar el avance parcial. Una revisión con estado error pausa al cliente hasta una revisión manual sin error. Registrar fallos del proceso y evitar reintentos inmediatos.
- Evidencia en web/tests/Feature/RevisionProgramadaTest.php. Pendiente probar Linux, supervisión del proceso, duración y volumen de la cola en el VPS.

## Fase 4 · MariaDB y preparación del VPS

En curso. La instalación de Windows conserva SQLite. El dominio `buzon.erpfcs.com` resuelve al VPS compartido con QPOS y responde por HTTPS con un certificado comodín vigente hasta el 22 de febrero de 2027. Se desplegaron web y MariaDB 10.11 de Signum en contenedores propios; QPOS conservó sus contenedores. La programación permanece desactivada.

- Imagen Docker construida y comprobada con web/tests/ensayo_compose.py. Se validaron las migraciones de Laravel, la pantalla de ingreso, Chromium con una página ficticia y la ausencia de programación automática.
- `deploy/compose.prod.yaml` usa MariaDB 10.11 propia, volumen de adjuntos, el proxy existente y cola y programador como perfil separado. La serie 10.6 del ensayo terminó su mantenimiento comunitario en julio de 2026. En Contabo se comprobaron migraciones, Chromium ficticio, `/up`, ingreso y CSS por HTTPS y ruta exacta del proxy. El usuario creó un administrador desde su terminal. Se verificaron un administrador y cero clientes, documentos, archivos, revisiones y trabajos.
- La imagen de producción debe incluir `web/public/signum.css`: la primera compilación lo omitió y `/ingresar` apareció sin estilo. Comprobar el recurso CSS desde el dominio después de reconstruir la web.
- `web/actualizar_vps.sh` prepara actualizaciones repetibles de la instalación existente: valida el remoto y el árbol limpio, exige respaldo comprobado si hay datos, avanza `main`, reconstruye la web, migra y verifica `/up`. Si había automatización activa, la detiene y reanuda. Pendiente ejecutar el script por primera vez en Contabo; la preparación local no valida el VPS.

- Contabo tiene una instalación nueva con MariaDB vacía, volumen propio, APP_KEY nueva y un administrador creado en el VPS. No copiar la base, el archivo .env, los clientes, usuarios, credenciales SOL, documentos, adjuntos ni lecturas de Windows. El registro de clientes comenzará desde cero. Conservar intacta la instalación local. Antes del primer registro se verificó que solo existe el administrador nuevo y que clientes, documentos y adjuntos están vacíos.
- Ensayo local en Docker con MariaDB 10.5 y 10.6 superado. Por versión se migraron 100 clientes ficticios y se hicieron 101 revisiones simuladas. Se verificaron 300 documentos, 300 etiquetas, cero altas al repetir y restauración del respaldo en otra base.
- La nueva tabla de programación diaria y la selección de candidatos se probaron con SQLite en PHPUnit. Falta repetir la migración y consulta en MariaDB antes de activar el horario global en el VPS; Docker no estaba disponible en esta PC durante este avance.
- Falta validar la cola y los tiempos reales del navegador en Linux con una cuenta autorizada, la capacidad compartida durante la revisión, monitoreo, respaldos externos cifrados y recuperación antes de registrar clientes en producción. Ver [guía de ensayo](deploy/ENSAYO.md) y [despliegue Contabo](deploy/CONTABO.md).

## Etapas posteriores

5. Probar SUNAFIL en modo resumen con autorización independiente.
6. Enviar avisos móviles sin duplicados y sin modificar lecturas. Definir el tratamiento del historial inicial.

## Mejoras de administración

Implementadas en Laravel:

- **Resumen** con total de correos pendientes, clientes asignados y las 20 revisiones recientes que terminaron con error o quedaron parciales.
- Resumen debe ocupar el ancho disponible en escritorio. Una prueba visual ficticia reprodujo que se contraía a unos 259 px a 1440 px y confirmó la corrección en escritorio y celular. Después de una actualización local con migraciones pendientes, el buzón debe seguir accesible y Configuración pedir reiniciar el lanzador; la migración real de la nueva tabla ya se aplicó en la base local existente sin borrar datos.
- **Todos los correos** reúne mensajes y notificaciones de los clientes visibles para el usuario. Permite buscar por asunto, nombre o RUC, filtrar por bandeja, pendientes y adjuntos y navegar por páginas.
- El resumen y la bandeja unificada aplican la lista de clientes autorizados del buzón individual. Visitar la bandeja no cambia la lectura compartida.
- Verificación visual y de permisos pendiente.
