# Signum SOL · Requisitos del producto

El estudio necesita revisar varios clientes en una sola web, separar Notificaciones y Mensajes y saber qué documentos faltan por atender. El primer lector del equipo queda registrado. Una vista previa en SOL no equivale a lectura interna.

## Fase 1 · Sincronización y bandejas

Implementada con pruebas locales. Falta validación real autorizada desde Laravel.

- Identificar altas por cliente, entidad, bandeja y código. Importarlas sin leer y sin aviso enviado. Repetir una revisión debe conservar lecturas y evitar duplicados.
- Mostrar etiquetas y colores, combinar filtros y permitir marcar toda la carpeta como leída sin afectar documentos posteriores ni otras carpetas.
- Conservar el avance parcial. Si el contador muestra documentos y aparece «Sin registros», esperar la carga y reportar el fallo si persiste.
- Evidencia simulada en tests/test_paginacion.py, web/tests/test_worker_local.py y web/tests/Feature/ExampleTest.php. Incluye dos carpetas vacías, solo Mensajes, cambio de frame, página incompleta y carga tardía.
- Pendiente contrastar recuentos, etiquetas, colores y segunda sincronización en SOL. Validar adjuntos por separado. La web no descarga PDF.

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

- Cada 15 minutos Laravel encola una revisión por cliente activo con credenciales y sin error pendiente. El intervalo indica cuándo se buscan trabajos, no cuándo terminará cada revisión.
- Mantener un solo trabajo pendiente o activo por cliente. Volver a comprobar permisos y estado antes de iniciar Python. No incluir credenciales en la cola.
- Conservar el avance parcial. Una revisión con estado error pausa al cliente hasta una revisión manual sin error. Registrar fallos del proceso y evitar reintentos inmediatos.
- Evidencia en web/tests/Feature/RevisionProgramadaTest.php. Pendiente probar Linux, supervisión del proceso, duración y volumen de la cola en el VPS. El worker web aún requiere SQLite.

## Etapas posteriores

4. Validar migración a MariaDB, capacidad, copias y restauración antes del despliegue.
5. Probar SUNAFIL en modo resumen con autorización independiente.
6. Enviar avisos móviles sin duplicados y sin modificar lecturas. Definir el tratamiento del historial inicial.
