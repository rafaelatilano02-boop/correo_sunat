CREATE TABLE IF NOT EXISTS contribuyentes (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 ruc VARCHAR(11) NOT NULL UNIQUE,
 razon_social VARCHAR(200),
 usuario_sol VARCHAR(60) NOT NULL,
 clave_sol_enc TEXT NOT NULL,
 activo TINYINT(1) NOT NULL DEFAULT 1,
 habilitado_sunat TINYINT(1) NOT NULL DEFAULT 1,
 descargar_pdf_sunat TINYINT(1) NOT NULL DEFAULT 1,
 ultima_revision_sunat DATETIME NULL,
 ultimo_estado_sunat VARCHAR(40),
 ultimo_error_sunat TEXT,
 habilitado_sunafil TINYINT(1) NOT NULL DEFAULT 0,
 descargar_pdf_sunafil TINYINT(1) NOT NULL DEFAULT 0,
 ultima_revision_sunafil DATETIME NULL,
 ultimo_estado_sunafil VARCHAR(40),
 ultimo_error_sunafil TEXT,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS notificaciones (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 entidad ENUM('SUNAT','SUNAFIL') NOT NULL,
 ruc VARCHAR(11) NOT NULL,
 tipo_bandeja ENUM('notificaciones','mensajes') NOT NULL DEFAULT 'notificaciones',
 codigo_notificacion VARCHAR(120) COLLATE utf8mb4_bin NOT NULL,
 asunto TEXT NOT NULL,
 fecha_emision DATETIME NULL,
 fecha_texto VARCHAR(80),
 estado_lectura VARCHAR(30),
 tiene_adjunto TINYINT(1) NOT NULL DEFAULT 0,
 ruta_pdf_local VARCHAR(255),
 sha256_pdf VARCHAR(64),
 requiere_revision_legal TINYINT(1) NOT NULL DEFAULT 0,
 visto_por_humano TINYINT(1) NOT NULL DEFAULT 0,
 fecha_vencimiento_estimada DATE NULL,
 notificado_usuario TINYINT(1) NOT NULL DEFAULT 0,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
 UNIQUE KEY uq_bandeja_codigo (entidad,ruc,tipo_bandeja,codigo_notificacion),
 INDEX pendientes (ruc,entidad,tipo_bandeja,visto_por_humano,created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ejecuciones_bot (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 entidad ENUM('SUNAT','SUNAFIL') NOT NULL,
 ruc VARCHAR(11),
 inicio_at DATETIME NOT NULL,
 fin_at DATETIME NULL,
 duracion_seg DECIMAL(8,2),
 estado ENUM('ok','parcial','error') NOT NULL,
 nuevas_detectadas INT NOT NULL DEFAULT 0,
 pdfs_descargados INT NOT NULL DEFAULT 0,
 mensaje TEXT,
 INDEX historial (entidad,ruc,inicio_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
