"""Panel de escritorio. Solo la ventana lanzada por el usuario recibe la sesión."""
import os
import re
import secrets
import threading
from datetime import timedelta
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from playwright.sync_api import sync_playwright, Error
from waitress import create_server
from src.config import ROOT
from src.database import db
from src.security.crypto import encrypt, cipher
from src.utils.logger import setup
from main import run

app = Flask(__name__)
app.config.update(SECRET_KEY=secrets.token_bytes(32), MAX_CONTENT_LENGTH=8192,
                  SESSION_COOKIE_SAMESITE="Strict", SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_NAME="buzon_local", TRUSTED_HOSTS=["127.0.0.1"],
                  PERMANENT_SESSION_LIFETIME=timedelta(hours=4))
launch_key = secrets.token_urlsafe(32)
lock = threading.Lock()
busy: set[str] = set()
folders = ("notificaciones", "mensajes")
themes = ("Azul", "Esmeralda", "Violeta", "Terracota", "Nocturno")
theme_file = ROOT / "storage/tema.txt"

@app.context_processor
def theme_settings():
    try:
        theme = theme_file.read_text(encoding="utf8").strip()
    except (OSError, UnicodeError):
        theme = None
    return dict(themes=themes, theme=theme if theme in themes else themes[0])

@app.post("/tema")
def save_theme():
    theme = request.form.get("tema")
    if theme not in themes:
        abort(400)
    theme_file.parent.mkdir(exist_ok=True)
    theme_file.write_text(theme, encoding="utf8")
    return "", 204

@app.before_request
def protect():
    if request.endpoint == "launch":
        return
    if not session.get("csrf"):
        abort(403)
    if request.method == "POST" and not secrets.compare_digest(
            request.form.get("csrf", "").encode(), session["csrf"].encode()):
        abort(403)

@app.after_request
def headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; "
        "form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    )
    response.headers["Referrer-Policy"] = "no-referrer"
    return response

@app.post("/inicio")
def launch():
    global launch_key
    with lock:
        if not launch_key or not secrets.compare_digest(request.headers.get("X-Launch", "").encode(), launch_key.encode()):
            abort(403)
        launch_key = ""
    session.clear()
    session.permanent = True
    session["csrf"] = secrets.token_hex(32)
    return "", 204

@app.get("/")
def home():
    folder = request.args.get("bandeja", folders[0])
    if folder not in folders:
        abort(400)
    with db.cursor() as cur:
        cur.execute("""SELECT ruc,razon_social,ultima_revision_sunat,ultimo_estado_sunat,
                    ultimo_error_sunat, COALESCE(p.pendientes,0) AS pendientes
                    FROM contribuyentes LEFT JOIN (
                        SELECT ruc, COUNT(*) AS pendientes FROM notificaciones
                        WHERE entidad='SUNAT' AND visto_por_humano=0 GROUP BY ruc
                    ) p USING (ruc)
                    WHERE activo=1 AND habilitado_sunat=1
                    ORDER BY razon_social,ruc""")
        clients = list(cur.fetchall())
        selected = request.args.get("ruc")
        client = next((c for c in clients if c["ruc"] == selected), clients[0] if clients else None)
        counts = {}
        rows = []
        if client:
            cur.execute("""SELECT mensaje FROM ejecuciones_bot WHERE entidad='SUNAT' AND ruc=%s
                        ORDER BY id DESC LIMIT 1""", (client["ruc"],))
            client["aviso"] = (cur.fetchone() or {}).get("mensaje")
            cur.execute("""SELECT tipo_bandeja, COUNT(*) AS total, SUM(visto_por_humano=0) AS pendientes
                        FROM notificaciones WHERE entidad='SUNAT' AND ruc=%s GROUP BY tipo_bandeja""",
                        (client["ruc"],))
            counts = {r["tipo_bandeja"]:r for r in cur.fetchall()}
            cur.execute("""SELECT id,asunto,fecha_texto,visto_por_humano,tiene_adjunto
                        FROM notificaciones WHERE entidad='SUNAT' AND ruc=%s AND tipo_bandeja=%s
                        ORDER BY fecha_emision DESC,id DESC""", (client["ruc"], folder))
            rows = list(cur.fetchall())
    return render_template("panel.html", clients=clients, client=client, folders=folders,
                           folder=folder, counts=counts, rows=rows, busy=bool(busy),
                           add=request.args.get("alta") == "1" or not clients)

@app.post("/clientes")
def register():
    ruc = request.form["ruc"].strip()
    name = request.form["nombre"].strip()
    user = request.form["usuario"].strip()
    password = request.form["clave"]
    if not re.fullmatch("[0-9]{11}", ruc) or not 0 < len(user) <= 60 or not password or len(name)>200:
        abort(400)
    from pymysql.err import IntegrityError
    try:
        with db.cursor() as cur:
            cur.execute("""INSERT INTO contribuyentes
                        (ruc,razon_social,usuario_sol,clave_sol_enc,descargar_pdf_sunat)
                        VALUES (%s,%s,%s,%s,0)""", (ruc,name or None,user,encrypt(password,ruc)))
        flash("Cliente registrado. Pulsa Sincronizar para consultar SUNAT.")
    except IntegrityError:
        flash("El RUC ya está registrado. Se conservaron sus credenciales.")
    return redirect(url_for("home", ruc=ruc))

@app.post("/sincronizar/<ruc>")
def sync(ruc: str):
    folder = request.form.get("bandeja", folders[0])
    if not re.fullmatch("[0-9]{11}", ruc) or folder not in folders:
        abort(400)
    with lock:
        if busy:
            abort(409)
        busy.add(ruc)
    try:
        ok = run("sunat", ruc, False, assisted=request.form.get("asistida") == "1")
        flash("Sincronización completada." if ok else "Revisión incompleta. Consulta el estado de la última ejecución.")
    finally:
        with lock:
            busy.discard(ruc)
    return redirect(url_for("home", ruc=ruc, bandeja=folder))

@app.post("/leido/<int:item>")
def read(item: int):
    ruc = request.form["ruc"]
    folder = request.form["bandeja"]
    if folder not in folders:
        abort(400)
    with db.cursor() as cur:
        cur.execute("""UPDATE notificaciones SET visto_por_humano=1
                    WHERE id=%s AND entidad='SUNAT' AND ruc=%s AND tipo_bandeja=%s""",
                    (item,ruc,folder))
        if request.accept_mimetypes.best == "application/json":
            cur.execute("""SELECT COUNT(CASE WHEN tipo_bandeja=%s THEN 1 END) AS pending,
                        COUNT(*) AS client_pending FROM notificaciones
                        WHERE entidad='SUNAT' AND ruc=%s AND visto_por_humano=0""", (folder,ruc))
            return cur.fetchone()
    return redirect(url_for("home", ruc=ruc, bandeja=folder))

def desktop() -> None:
    os.umask(0o077)
    setup()
    cipher()
    (ROOT / "storage/locks").mkdir(parents=True, exist_ok=True)
    server = create_server(app, host="127.0.0.1", port=0, threads=3, channel_timeout=1800)
    url = f"http://127.0.0.1:{server.effective_port}"
    threading.Thread(target=server.run, daemon=True).start()
    page = None
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=False)
            ctx = browser.new_context(no_viewport=True, accept_downloads=False)
            if not ctx.request.post(url+"/inicio", headers={"X-Launch":launch_key}).ok:
                raise RuntimeError("No se pudo iniciar el panel")
            page = ctx.new_page()
            page.goto(url)
            while not page.is_closed():
                page.wait_for_timeout(500)
    except Error:
        if page is None or not page.is_closed():
            raise
    finally:
        server.close()

if __name__ == "__main__":
    desktop()
