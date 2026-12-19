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

Permitir al administrador editar clientes, renovar credenciales y gestionar asignaciones sin alterar el historial. Registrar cambios administrativos sin secretos y comprobar la revocación de acceso.

## Etapas posteriores

3. Programar revisiones cada 15 minutos en el VPS con bloqueo y seguimiento de errores. No activar tareas locales.
4. Validar migración a MariaDB, capacidad, copias y restauración antes del despliegue.
5. Probar SUNAFIL en modo resumen con autorización independiente.
6. Enviar avisos móviles sin duplicados y sin modificar lecturas. Definir el tratamiento del historial inicial.
