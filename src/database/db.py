from contextlib import contextmanager
from datetime import datetime
from typing import Any, Iterator
import os
import pymysql
from pymysql.cursors import DictCursor
from src.config import ROOT, URLS, required, number

Row = dict[str, Any]

@contextmanager
def cursor() -> Iterator[DictCursor]:
    with pymysql.connect(host=os.getenv("DB_HOST", "127.0.0.1"),
                         port=number("DB_PORT", 3306), user=required("DB_USER"),
                         password=required("DB_PASSWORD"), database=required("DB_NAME"),
                         charset="utf8mb4", cursorclass=DictCursor,
                         init_command="SET time_zone='-05:00'") as conn:
        with conn.cursor() as cur:
            yield cur
        conn.commit()

def init() -> None:
    with cursor() as cur:
        for sql in (ROOT / "sql/schema.sql").read_text(encoding="utf8").split(";"):
            if sql.strip():
                cur.execute(sql)

def targets(entities: list[str], ruc: str | None, limit: int | None) -> list[str]:
    enabled = " OR ".join(f"habilitado_{e}=1" for e in URLS if e in entities)
    sql = f"SELECT ruc FROM contribuyentes WHERE activo=1 AND ({enabled})"
    with cursor() as cur:
        cur.execute(sql + (" AND ruc=%s" if ruc else "") + " ORDER BY id"
                    + (" LIMIT %s" if limit else ""), tuple(x for x in (ruc, limit) if x))
        return [row["ruc"] for row in cur.fetchall()]

def account(e: str, ruc: str) -> Row | None:
    if e not in URLS:
        raise ValueError("entidad")
    with cursor() as cur:
        cur.execute(f"""SELECT ruc,usuario_sol,clave_sol_enc,descargar_pdf_{e} AS pdf
                     FROM contribuyentes WHERE activo=1 AND habilitado_{e}=1 AND ruc=%s""", (ruc,))
        return cur.fetchone()

def known(e: str, ruc: str) -> dict[tuple[str, str], str | None]:
    with cursor() as cur:
        cur.execute("""SELECT tipo_bandeja,codigo_notificacion,ruta_pdf_local FROM notificaciones
                     WHERE entidad=%s AND ruc=%s""", (e.upper(), ruc))
        return {(r["tipo_bandeja"], r["codigo_notificacion"]): r["ruta_pdf_local"] for r in cur.fetchall()}

UPSERT = """
INSERT INTO notificaciones
(entidad,ruc,tipo_bandeja,codigo_notificacion,asunto,fecha_emision,fecha_texto,estado_lectura,
 tiene_adjunto,ruta_pdf_local,sha256_pdf,requiere_revision_legal,visto_por_humano,notificado_usuario)
VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,0,0)
ON DUPLICATE KEY UPDATE asunto=VALUES(asunto),fecha_emision=VALUES(fecha_emision),
 fecha_texto=VALUES(fecha_texto),estado_lectura=COALESCE(VALUES(estado_lectura),estado_lectura),
 tiene_adjunto=VALUES(tiene_adjunto),
 ruta_pdf_local=COALESCE(VALUES(ruta_pdf_local),ruta_pdf_local),
 sha256_pdf=COALESCE(VALUES(sha256_pdf),sha256_pdf)
"""

def finish(e: str, ruc: str, start: datetime, state: str, reason: str | None,
           rows: list[Row], warnings: list[str] | None = None) -> int:
    if e not in URLS:
        raise ValueError("entidad")
    new = 0
    with cursor() as cur:
        for item in rows:
            cur.execute(UPSERT, (e.upper(), ruc, item["tipo_bandeja"], item["code"], item["subject"], item["date"],
                                item["raw"], item["status"], item["attached"], item.get("path"),
                                item.get("sha"), e == "sunafil"))
            new += cur.rowcount == 1
        cur.execute(f"""UPDATE contribuyentes SET ultima_revision_{e}=NOW(),
                     ultimo_estado_{e}=%s,ultimo_error_{e}=%s WHERE ruc=%s""",
                    ((reason or state)[:40], reason, ruc))
        cur.execute("""INSERT INTO ejecuciones_bot
                    (entidad,ruc,inicio_at,fin_at,duracion_seg,estado,nuevas_detectadas,
                     pdfs_descargados,mensaje) VALUES (%s,%s,%s,NOW(),TIMESTAMPDIFF(
                     MICROSECOND,%s,NOW(6))/1000000,%s,%s,%s,%s)""",
                    (e.upper(), ruc, start, start, state, new,
                     sum("path" in row for row in rows), reason or " ".join(warnings or []) or None))
    return new
