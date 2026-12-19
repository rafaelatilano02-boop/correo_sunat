"""Sincronización exclusiva de la BD de Signum Web local."""
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from filelock import FileLock, Timeout

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "web/database/signum.sqlite"


def guardar(conn, cliente, admin, filas, motivo):
    altas = 0
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        if not conn.execute("SELECT 1 FROM clientes WHERE id=? AND archivado_at IS NULL", (cliente,)).fetchone():
            raise ValueError("cliente_inactivo")
        for row in filas:
            identity = (cliente, "SUNAT", row["tipo_bandeja"], row["code"])
            data = (row["subject"], row["date"].isoformat(" ") if row["date"] else None,
                    row["raw"], int(row["attached"]), row["status"])
            cur = conn.execute("""INSERT INTO documentos
                (cliente_id, entidad, bandeja, codigo, asunto, fecha, fecha_texto, adjunto, estado_lectura)
                VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(cliente_id,entidad,bandeja,codigo) DO NOTHING""",
                identity + data)
            if cur.rowcount:
                altas += 1
            else:
                conn.execute("""UPDATE documentos SET asunto=?, fecha=?, fecha_texto=?, adjunto=?,
                    estado_lectura=coalesce(?,estado_lectura)
                    WHERE cliente_id=? AND entidad=? AND bandeja=? AND codigo=?""", data + identity)
            # Solo reemplazar etiquetas de filas observadas. Conservar las de páginas pendientes.
            if row.get("etiquetas") is not None:
                doc_id = cur.lastrowid if cur.rowcount else conn.execute(
                    """SELECT id FROM documentos WHERE cliente_id=? AND entidad=?
                       AND bandeja=? AND codigo=?""", identity).fetchone()[0]
                conn.execute("DELETE FROM documento_etiquetas WHERE documento_id=?", (doc_id,))
                conn.executemany(
                    "INSERT INTO documento_etiquetas(documento_id,nombre,color) VALUES (?,?,?)",
                    [(doc_id, name, color) for name, color in row["etiquetas"].items()])
        estado = ("parcial" if filas else "error") if motivo else "ok"
        conn.execute("""INSERT INTO revisiones (cliente_id,user_id,fecha,estado,motivo,nuevas)
            VALUES (?,?,?,?,?,?)""", (cliente, admin, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                                     estado, motivo, altas))


def ejecutar(payload):
    os.environ.update(MASTER_KEY=payload["key"], DEBUG_CAPTURE="False", HEADLESS="True",
                      PYTHON_DOTENV_DISABLED="1", SUNAT_LOGIN_URL="", SUNAT_ALLOW_AUTO_PREVIEW="True")
    from src.scraper.base_provider import Options, PortalError
    from src.scraper.providers.sunat_buzon import Sunat
    from contextlib import closing

    with closing(sqlite3.connect(DB.as_uri()+"?mode=rw", uri=True, timeout=10)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        row = conn.execute("""SELECT ruc, usuario_sol, clave_sol_enc, 0 AS pdf FROM clientes
            WHERE id=? AND archivado_at IS NULL AND clave_sol_enc IS NOT NULL
            AND EXISTS(SELECT 1 FROM users WHERE id=? AND admin=1)""",
            (payload["id"], payload["admin"])).fetchone()
        if not row:
            return 2
        locks = ROOT / "storage/locks"
        locks.mkdir(parents=True, exist_ok=True)
        with FileLock(locks / f"sunat_{row['ruc']}.lock", timeout=0):
            opts = Options(False, {}, assisted=payload["assisted"])
            motivo = None
            try:
                Sunat().fetch_notifications(dict(row), opts)
            except PortalError as exc:
                motivo = str(exc)
            except Exception:
                motivo = "error_navegador"
            if opts.warnings and not motivo:
                motivo = "contador_sol_inconsistente"
            try:
                guardar(conn, payload["id"], payload["admin"], opts.rows, motivo)
            except sqlite3.Error:
                return 6
            return 4 if motivo else 0


if __name__ == "__main__":
    try:
        sys.exit(ejecutar(json.load(sys.stdin)))
    except Timeout:
        sys.exit(3)
    except sqlite3.Error:
        sys.exit(5)
    except ImportError:
        sys.exit(8)
    except OSError as exc:
        sys.exit(7 if getattr(exc, "winerror", None) == 10106 else 2)
    except Exception:
        sys.exit(2)
