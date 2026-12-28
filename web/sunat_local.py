"""Sincronización de Signum Web en SQLite o MariaDB."""
import json
import os
import re
import sqlite3
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

from filelock import FileLock, Timeout
import pymysql
from contextlib import ExitStack, contextmanager

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "web/database/signum.sqlite"

CODIGOS_PORTAL = {
    'formulario_sol_incompleto', 'retorno_sol_incompleto', 'sesion_sol_no_iniciada',
    'detalle_no_confirmado', 'documento_no_encontrado', 'carpeta_no_confirmada',
    'cambio_no_confirmado', 'control_no_encontrado', 'pagina_sol_vacia',
    'paginacion_repetida', 'paginacion_sol_sin_verificar', 'rango_sol_incompleto',
    'contador_sol_inconsistente', 'contador_sol_invalido', 'codigo_sol_inconsistente',
    'siguiente_sol_deshabilitado', 'listado_no_confirmado', 'buzon_no_cargado',
}
ETAPAS_DETALLE = {
    'iframe_ausente', 'iframe_ambiguo', 'fila_sin_seleccionar',
    'frame_sin_contenido', 'cuerpo_vacio', 'documento_anterior', 'consulta_iframe_fallida',
    'contenedor_directo_sin_codigo', 'cuerpo_directo_vacio',
}
ETAPAS_LISTADO = {'sin_marco_sunat', 'seguridad', 'menu', 'otro_portal',
                  'seguridad_marco', 'seguridad_reset', 'seguridad_http_4xx',
                  'seguridad_http_5xx', 'seguridad_tras_opcion'}
ETAPAS_BUZON = {'lista_sin_confirmar', 'lista_oculta', 'iframe_sin_lista',
                'seguridad', 'sin_iframe', 'sin_marco_sunat', 'sin_solicitud',
                'solicitud_reset', 'solicitud_fallida', 'solicitud_http_4xx',
                'solicitud_http_5xx', 'solicitud_pendiente', 'respuesta_sin_iframe',
                'documento_sin_iframe', 'datos_sin_iframe', 'pantalla_acceso',
                'pantalla_aviso', 'otro_iframe', 'menu_sin_iframe', 'pantalla_sin_controles'}


def error_playwright_seguro(mensaje):
    for frase, codigo in (
        ('net::ERR_CONNECTION_RESET', 'conexion_reiniciada'),
        ('net::ERR_TIMED_OUT', 'conexion_agotada'),
        ('net::ERR_NAME_NOT_RESOLVED', 'dns_no_resuelto'),
        ('net::ERR_CERT_', 'certificado_rechazado'),
        ('Execution context was destroyed', 'contexto_destruido'),
        ('Frame was detached', 'frame_desconectado'),
        ('Cannot find context with specified id', 'contexto_perdido'),
        ('Target closed', 'navegador_cerrado'),
        ('Timeout', 'tiempo_agotado'),
    ):
        if frase.lower() in mensaje.lower():
            return codigo
    return ''


def codigo_portal_seguro(mensaje):
    seguros = []
    for fragmento in mensaje.split(','):
        match = re.fullmatch(r'(?:(notificaciones|mensajes):)?([a-z_]+)(?::([a-z_45]+))?', fragmento)
        if not match:
            continue
        bandeja, codigo, etapa = match.groups()
        if codigo not in CODIGOS_PORTAL or (etapa and etapa not in {
            'detalle_no_confirmado': ETAPAS_DETALLE,
            'listado_no_confirmado': ETAPAS_LISTADO,
            'buzon_no_cargado': ETAPAS_BUZON,
        }.get(codigo, set())):
            continue
        seguros.append(':'.join(parte for parte in (bandeja, codigo, etapa) if parte))
    return ','.join(seguros)


def registrar_fallo_detalle(exc, archivo='detalle_worker.log'):
    """Diagnóstico local sin URL, credenciales ni texto devuelto por el portal."""
    partes = []
    actual = exc
    while actual is not None and len(partes) < 3:
        ubicacion = traceback.extract_tb(actual.__traceback__)
        proyecto = Path(__file__).resolve().parents[1]
        punto = next((frame for frame in reversed(ubicacion)
                      if Path(frame.filename).is_relative_to(proyecto)
                      and '.venv' not in Path(frame.filename).parts),
                     ubicacion[-1] if ubicacion else None)
        nombre = type(actual).__name__
        if type(actual).__name__ == 'PortalError':
            codigo = codigo_portal_seguro(str(actual))
            if codigo:
                nombre += ':' + codigo
        elif type(actual).__name__ in ('Error', 'TimeoutError'):
            codigo = error_playwright_seguro(str(actual))
            if codigo:
                nombre += ':' + codigo
        partes.append(f"{nombre}@{Path(punto.filename).name}:{punto.lineno}" if punto else nombre)
        actual = actual.__cause__
    destino = ROOT / 'web/storage/logs'
    destino.mkdir(parents=True, exist_ok=True)
    with (destino / archivo).open('a', encoding='utf-8') as log:
        log.write(datetime.now(timezone.utc).isoformat() + ' ' + ' <- '.join(partes) + '\n')


def progreso(etapa, hechos=0, total=0):
    print(f"avance|{etapa}|{hechos}|{total}", flush=True)


@contextmanager
def conexion(db):
    if db is None:
        conn = sqlite3.connect(DB.as_uri()+"?mode=rw", uri=True, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
    else:
        conn = pymysql.connect(host=db["host"], port=int(db["port"]), user=db["username"],
            password=db["password"], database=db["database"], charset="utf8mb4", autocommit=True,
            sql_mode="STRICT_ALL_TABLES", connect_timeout=10, read_timeout=30, write_timeout=30)
    try:
        yield conn
    finally:
        conn.close()


def guardar(conn, cliente, admin, filas, motivo, *, avance=False, altas=0, origen='manual', entidad='SUNAT'):
    maria = isinstance(conn, pymysql.connections.Connection)
    cur = conn.cursor()

    def ejecutar_sql(sql, args):
        cur.execute(sql.replace("?", "%s") if maria else sql, args)
        return cur

    try:
        cur.execute("START TRANSACTION" if maria else "BEGIN IMMEDIATE")
        lock = " FOR UPDATE" if maria else ""
        acceso = "SELECT 1 FROM clientes WHERE id=? AND archivado_at IS NULL"
        if entidad == 'SUNAFIL':
            acceso += " AND sunafil_habilitado=1"
        if not ejecutar_sql(acceso+lock, (cliente,)).fetchone():
            raise ValueError("cliente_inactivo")
        for row in filas:
            if row.get('_guardado'):
                continue
            identity = (cliente, entidad, row["tipo_bandeja"], row["code"])
            data = (row["subject"], row["date"].isoformat(" ") if row["date"] else None,
                    row["raw"], int(row["attached"]), row["status"])
            existing = ejecutar_sql("""SELECT id FROM documentos WHERE cliente_id=? AND entidad=?
                       AND bandeja=? AND codigo=?""", identity).fetchone()
            if not existing:
                ejecutar_sql("""INSERT INTO documentos
                    (cliente_id, entidad, bandeja, codigo, asunto, fecha, fecha_texto, adjunto, estado_lectura)
                    VALUES (?,?,?,?,?,?,?,?,?)""", identity + data)
                doc_id = cur.lastrowid
                altas += 1
            else:
                doc_id = existing[0]
                ejecutar_sql("""UPDATE documentos SET asunto=?, fecha=?, fecha_texto=?,
                    adjunto=(? OR EXISTS(SELECT 1 FROM documento_archivos WHERE documento_id=documentos.id)),
                    estado_lectura=coalesce(?,estado_lectura)
                    WHERE cliente_id=? AND entidad=? AND bandeja=? AND codigo=?""", data + identity)
            if entidad == 'SUNAFIL' and 'sunafil_datos' in row:
                anterior = ejecutar_sql("SELECT sunafil_datos FROM documentos WHERE id=?", (doc_id,)).fetchone()[0]
                datos = dict(row["sunafil_datos"])
                if 'archivos_pendientes' not in datos and anterior:
                    pendientes = json.loads(anterior).get('archivos_pendientes')
                    if pendientes is not None:
                        datos['archivos_pendientes'] = pendientes
                ejecutar_sql("UPDATE documentos SET sunafil_datos=? WHERE id=?",
                             (json.dumps(datos, ensure_ascii=False), doc_id))
                for nombre, sha, tamanio, contenido in row.get('archivos', []):
                    if not ejecutar_sql("SELECT id FROM documento_archivos WHERE documento_id=? AND sha256=?",
                                        (doc_id, sha)).fetchone():
                        ejecutar_sql("""INSERT INTO documento_archivos (documento_id,nombre,sha256,bytes,contenido)
                            VALUES (?,?,?,?,?)""", (doc_id, nombre, sha, tamanio, contenido))
            # Solo reemplazar etiquetas de filas observadas. Conservar las de páginas pendientes.
            if row.get("etiquetas") is not None:
                ejecutar_sql("DELETE FROM documento_etiquetas WHERE documento_id=?", (doc_id,))
                for name, color in row["etiquetas"].items():
                    ejecutar_sql("INSERT INTO documento_etiquetas(documento_id,nombre,color) VALUES (?,?,?)",
                                 (doc_id, name, color))
        if avance:
            conn.commit()
            return doc_id, altas
        estado = ("parcial" if filas else "error") if motivo else "ok"
        ejecutar_sql("""INSERT INTO revisiones (cliente_id,user_id,fecha,estado,motivo,nuevas,origen,entidad)
            VALUES (?,?,?,?,?,?,?,?)""", (cliente, admin, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                                        estado, motivo, altas, origen, entidad))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


class Contenidos:
    """Guarda un documento por vez sin retener todos los archivos en memoria."""

    def __init__(self, db, cliente, admin):
        self.db, self.cliente, self.admin = db, cliente, admin
        self.altas = self.pendientes = 0
        self.inicio = time.monotonic()
        with conexion(db) as conn:
            cur = conn.cursor()
            sql = """SELECT d.bandeja, d.codigo,
                     EXISTS(SELECT 1 FROM documento_archivos a WHERE a.documento_id=d.id)
                     FROM documentos d JOIN documento_detalles t ON d.id=t.documento_id
                     WHERE d.cliente_id=? AND d.entidad='SUNAT' AND t.incompleto=0
                     AND t.enlaces_revisados=1 AND t.cuerpo<>''
                     AND (t.enlaces IS NOT NULL OR NOT EXISTS
                         (SELECT 1 FROM documento_archivos f WHERE f.documento_id=d.id AND f.origen='enlace'))"""
            cur.execute(sql.replace('?', '%s') if db is not None else sql, (cliente,))
            self.completos = {(b, c): bool(archivos) for b, c, archivos in cur.fetchall()}

    def visitar(self, frame, row, item):
        from web.detalle import extraer, guardar_detalle
        key = (item['tipo_bandeja'], item['code'])
        if key in self.completos and (not item['attached'] or self.completos[key]):
            return
        # Reservar tiempo para completar la paginación y la auditoría antes de los 900 s.
        if time.monotonic() - self.inicio >= 600:
            self.pendientes += 1
            return
        try:
            result = extraer(frame, row, item)
            with conexion(self.db) as conn:
                doc_id, nuevas = guardar(conn, self.cliente, self.admin, [item], None, avance=True)
                self.altas += nuevas
                item['_guardado'] = True
                guardar_detalle(conn, self.db is not None, self.cliente, doc_id, key, result)
            if result[2]:
                self.pendientes += 1
        except Exception:
            # Un fallo de detalle no impide guardar el asunto ni revisar las otras filas.
            self.pendientes += 1


def ejecutar(payload):
    entidad = payload.get('entidad', 'SUNAT')
    if entidad not in ('SUNAT', 'SUNAFIL'):
        return 2
    sunafil = entidad == 'SUNAFIL'
    if sunafil:
        if any(payload.get(modo) for modo in ('documento', 'assisted', 'directo')):
            return 2
        if payload.get('automatica') and (payload.get('visor') or payload.get('adjuntos_sunafil')):
            return 2
        if payload.get('visor') and (os.name != 'nt' or payload.get('mariadb') is not None or not payload.get('sqlite_path')):
            return 13
    os.environ.update(MASTER_KEY=payload["key"], DEBUG_CAPTURE="False", HEADLESS="True",
                      PYTHON_DOTENV_DISABLED="1", SUNAT_LOGIN_URL="", SUNAFIL_LOGIN_URL="", SUNAT_ALLOW_AUTO_PREVIEW="True")
    from src.scraper.base_provider import Options, PortalError
    from src.scraper.providers.sunat_buzon import Sunat
    from src.scraper.providers.sunafil_casilla import SunafilResumen
    db = payload.get("mariadb")
    if db is None and payload.get('sqlite_path') is not None and Path(payload['sqlite_path']).resolve() != DB.resolve():
        return 5
    with conexion(db) as conn:
        sql = """SELECT ruc, usuario_sol, clave_sol_enc, 0 AS pdf FROM clientes
            WHERE id=? AND archivado_at IS NULL AND clave_sol_enc IS NOT NULL
            AND EXISTS(SELECT 1 FROM users WHERE id=? AND admin=1 AND activo=1)"""
        if sunafil:
            sql += " AND sunafil_habilitado=1 AND usuario_sol<>'' AND clave_sol_enc<>''"
        cur = conn.cursor()
        cur.execute(sql.replace("?", "%s") if db is not None else sql, (payload["id"], payload["admin"]))
        values = cur.fetchone()
        if not values:
            return 2
        row = dict(zip([col[0] for col in cur.description], values))
        documento = payload.get('documento')
        if documento is not None:
            sql = "SELECT bandeja,codigo FROM documentos WHERE id=? AND cliente_id=? AND entidad='SUNAT'"
            cur.execute(sql.replace('?', '%s') if db is not None else sql, (documento,payload['id']))
            target = cur.fetchone()
            if not target:
                return 11
            target = tuple(target)
    # No mantener una conexión abierta durante la navegación.
    if row:
        locks = ROOT / "storage/locks"
        locks.mkdir(parents=True, exist_ok=True)
        visor = payload.get("visor", False)
        with ExitStack() as stack:
            if visor or (payload["assisted"] and os.getenv("SIGNUM_VISUAL_DIAG") == "true"):
                try:
                    stack.enter_context(FileLock(locks / "visor_sol.lock", timeout=0))
                except Timeout:
                    return 15
            stack.enter_context(FileLock(locks / f"sunat_{row['ruc']}.lock", timeout=0))
            asistida = payload["assisted"] or (visor and not sunafil)
            directo = payload.get("directo", False) and documento is None
            opts = Options(False, {}, assisted=asistida, visible=visor,
                           reintentar_menu=not sunafil and not asistida and not directo and documento is None,
                           acceso_directo=directo)
            if documento is not None:
                from web.detalle import importar, guardar_detalle
                try:
                    result = importar(Sunat(), row, opts, target)
                    with conexion(db) as destino:
                        guardar_detalle(destino, db is not None, payload['id'], documento, target, result)
                    return 12 if result[2] else 0
                except (sqlite3.Error, pymysql.MySQLError):
                    return 6
                except Exception as exc:
                    try:
                        registrar_fallo_detalle(exc)
                    except OSError:
                        pass
                    return 11
            motivo = None
            if payload.get('progreso'):
                opts.progress = progreso
            contenidos = None if sunafil else Contenidos(db, payload['id'], payload['admin'])
            if contenidos is not None:
                opts.on_row = contenidos.visitar
            try:
                if sunafil:
                    from web.sunafil_archivos import AdjuntosSunafil
                    descargar = AdjuntosSunafil() if payload.get('adjuntos_sunafil') is True else None
                    entrada_prueba = '' if payload.get('automatica') else os.getenv('SIGNUM_SUNAFIL_URL_PRUEBA', '')
                    proveedor = SunafilResumen(descargar_adjuntos=descargar, entrada_prueba=entrada_prueba.strip())
                else:
                    proveedor = Sunat()
                proveedor.fetch_notifications(dict(row), opts)
            except PortalError as exc:
                motivo = str(exc)
            except Exception as exc:
                categoria = error_playwright_seguro(str(exc))
                motivo = 'error_navegador' + (':' + categoria if categoria else '')
                try:
                    registrar_fallo_detalle(exc, 'navegador_worker.log')
                except OSError:
                    pass
            if contenidos is not None and contenidos.pendientes:
                pendiente = f"Contenido pendiente: {contenidos.pendientes}"
                motivo = f"{motivo[:200]} · {pendiente}" if motivo else pendiente
            try:
                if opts.progress:
                    progreso("guardando")
                with conexion(db) as destino:
                    origen = 'automatica' if payload.get('automatica') is True else 'manual'
                    guardar(destino, payload["id"], payload["admin"], opts.rows, motivo,
                            altas=contenidos.altas if contenidos else 0, origen=origen, entidad=entidad)
            except (sqlite3.Error, pymysql.MySQLError):
                return 6
            return 4 if motivo else 0


if __name__ == "__main__":
    try:
        entrada = json.load(sys.stdin)
        if not entrada.get('mariadb') and not entrada.get('sqlite_path'):
            sys.exit(5)
        sys.exit(ejecutar(entrada))
    except Timeout:
        sys.exit(3)
    except (sqlite3.Error, pymysql.MySQLError):
        sys.exit(5)
    except ImportError:
        sys.exit(8)
    except OSError as exc:
        sys.exit(7 if getattr(exc, "winerror", None) == 10106 else 2)
    except Exception:
        sys.exit(2)
