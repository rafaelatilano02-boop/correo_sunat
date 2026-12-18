-- Aplicar una vez sobre el esquema anterior. Las filas históricas eran notificaciones.
ALTER TABLE notificaciones
 ADD COLUMN tipo_bandeja ENUM('notificaciones','mensajes') NOT NULL DEFAULT 'notificaciones' AFTER ruc,
 DROP INDEX uq_entidad_ruc_codigo,
 ADD UNIQUE KEY uq_bandeja_codigo (entidad,ruc,tipo_bandeja,codigo_notificacion),
 ADD INDEX pendientes (ruc,entidad,tipo_bandeja,visto_por_humano,created_at);
