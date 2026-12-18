"""Instancia de prueba Windows aislada. No usa las tablas ni la configuración de XAMPP."""
import base64
import secrets
import subprocess
import time
from pathlib import Path
import socket
import pymysql
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent
PORTABLE = ROOT / "storage/mariadb-10.11.20-winx64/bin"
BIN = PORTABLE if PORTABLE.is_dir() else Path(r"C:\xampp\mysql\bin")
DATA = ROOT / "storage/mysql-local"
ENV = ROOT / ".env"
PORT = 33971

def protect(path: Path) -> None:
    # Limitar los archivos creados para esta instancia al usuario local y al sistema.
    import csv
    identity = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"])
    sid = next(csv.reader(identity.decode("ascii", "replace").splitlines()))[1]
    inherit = "(OI)(CI)" if path.is_dir() else ""
    subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r",
                    f"*{sid}:{inherit}F", f"*S-1-5-18:{inherit}F"],
                   check=True, capture_output=True)

def start() -> None:
    first = not DATA.exists()
    if first and ENV.exists():
        raise RuntimeError("Ya existe .env. Usa panel.py con la BD configurada.")
    if not first:
        cfg = dotenv_values(ENV, interpolate=False)
        if cfg.get("DB_PORT") != str(PORT) or not (DATA / ".panel-local").exists():
            raise RuntimeError("No se reconoce la instancia local")
    with socket.socket() as sock:
        occupied = sock.connect_ex(("127.0.0.1", PORT)) == 0
    if occupied:
        if first:
            raise RuntimeError("Puerto ocupado")
        from src.database.db import cursor
        with cursor() as cur:
            cur.execute("SELECT 1")
        return
    for name in ("mysql_install_db.exe", "mysqld.exe"):
        if not (BIN / name).is_file():
            raise RuntimeError(f"Falta {BIN / name}. Instala MariaDB portátil según README.md.")
    root = secrets.token_hex(32)
    if first:
        DATA.parent.mkdir(exist_ok=True)
        result = subprocess.run([BIN/"mysql_install_db.exe", f"--datadir={DATA}",
                                 f"--password={root}", f"--port={PORT}"], capture_output=True)
        if result.returncode:
            raise RuntimeError("Falló la inicialización local")
        protect(DATA)
    proc = subprocess.Popen([BIN/"mysqld.exe","--no-defaults",f"--basedir={BIN.parent}",
                             f"--datadir={DATA}",f"--port={PORT}","--bind-address=127.0.0.1",
                             "--local-infile=0","--innodb-buffer-pool-size=64M",
                             f"--log-error={DATA/'local.log'}"], creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError("Ver storage/mysql-local/local.log")
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", PORT)) == 0:
                break
        time.sleep(.2)
    else:
        raise RuntimeError("MariaDB no respondió")
    if first:
        password = secrets.token_hex(32)
        master = base64.b64encode(secrets.token_bytes(32)).decode()
        with pymysql.connect(host="127.0.0.1", port=PORT, user="root", password=root) as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE DATABASE correo_sunat CHARACTER SET utf8mb4")
                cur.execute("CREATE USER 'worker'@'127.0.0.1' IDENTIFIED BY %s", (password,))
                cur.execute("GRANT SELECT, INSERT, UPDATE, CREATE ON correo_sunat.* TO 'worker'@'127.0.0.1'")
        (DATA/".panel-local").write_text(root, encoding="ascii")
        with ENV.open("x", encoding="ascii") as out:
            out.write(f"DB_HOST=127.0.0.1\nDB_PORT={PORT}\nDB_NAME=correo_sunat\nDB_USER=worker\n"
                      f"DB_PASSWORD={password}\nMASTER_KEY={master}\nHEADLESS=True\n"
                      "SUNAT_ALLOW_AUTO_PREVIEW=True\nDEBUG_CAPTURE=False\nMAX_WORKERS=1\n")
        protect(ENV)
    from src.database import db
    db.init()

if __name__ == "__main__":
    start()
