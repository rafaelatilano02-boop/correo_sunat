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

En curso. Primer avance probado en Laravel con SQLite en memoria.

- Solo un administrador puede editar clientes activos. El RUC permanece fijo. Cambiar el nombre o el equipo conserva la clave y los documentos.
- Renovar usuario y clave SOL juntos, sin mostrar los valores anteriores ni conectar a SUNAT.
- Reemplazar el equipo asignado o retirar explícitamente todos los accesos de trabajadores. Comprobar los permisos en cada solicitud.
- Mostrar las diez últimas ediciones del cliente con fecha, administrador y campos modificados. No guardar valores sensibles en el historial.
- Pendiente gestionar altas y desactivaciones de trabajadores desde la web y ampliar la auditoría a creación, archivo y restauración de clientes.

## Etapas posteriores

3. Programar revisiones cada 15 minutos en el VPS con bloqueo y seguimiento de errores. No activar tareas locales.
4. Validar migración a MariaDB, capacidad, copias y restauración antes del despliegue.
5. Probar SUNAFIL en modo resumen con autorización independiente.
6. Enviar avisos móviles sin duplicados y sin modificar lecturas. Definir el tratamiento del historial inicial.
