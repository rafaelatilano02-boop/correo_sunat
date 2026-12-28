"""Prueba de integración en SQLite temporal, sin acceso a SOL."""
import base64
import json
import os
import secrets
import sqlite3
import subprocess
import tempfile
import unittest
import socket
import time
import urllib.request
from pathlib import Path
from unittest.mock import patch
from filelock import FileLock

from web import sunat_local
from src.scraper.providers.sunat_buzon import Sunat
from src.scraper.base_provider import PortalError
from src.security.crypto import decrypt, encrypt


class Integracion(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'Entorno de PHP -S en Windows')
    def test_playwright_desde_servidor_php(self):
        # PHP CLI por sí solo no reproduce el error WinError 10106 del servidor.
        web = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            address = f'127.0.0.1:{sock.getsockname()[1]}'
            sock.close()
            Path(tmp, 'index.php').write_text(r"""<?php
require getenv('TEST_WEB').'/vendor/autoload.php';
$root = dirname(getenv('TEST_WEB'));
$code = <<<'PY'
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel='chromium')
    browser.close()
PY;
$worker = new Symfony\Component\Process\Process(
    [$root.'/.venv/Scripts/python.exe', '-c', $code],
    $root, App\Http\Controllers\SunatController::entornoWorker()
);
$worker->disableOutput();
echo $worker->run();
""", encoding='utf8')
            with subprocess.Popen(['php','-S',address,'-t',tmp], env=dict(os.environ, TEST_WEB=str(web)),
                                  stderr=subprocess.DEVNULL) as server:
                try:
                    for attempt in range(10):
                        try:
                            with urllib.request.urlopen('http://'+address+'/', timeout=25) as response:
                                self.assertEqual(response.read(), b'0')
                            break
                        except ConnectionError:
                            time.sleep(.2)
                        except urllib.error.URLError as exc:
                            if not isinstance(exc.reason, ConnectionRefusedError):
                                raise
                            time.sleep(.2)
                    else:
                        self.fail('No arrancó PHP')
                finally:
                    server.terminate()

    @patch.dict(os.environ, {})
    def test_importacion_parcial_repetida(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db = root / "signum.sqlite"
            db.touch()
            key = base64.b64encode(secrets.token_bytes(32)).decode()
            env = dict(os.environ, APP_ENV="testing", DB_CONNECTION="sqlite", DB_DATABASE=str(db), DB_URL="")
            subprocess.run(["php", "-d", "extension=pdo_sqlite", "-d", "extension=sqlite3",
                            "artisan", "migrate", "--force"], cwd=Path(__file__).resolve().parents[1],
                           env=env, check=True, stdout=subprocess.DEVNULL)
            os.environ["MASTER_KEY"] = key
            ruc = "00000000099"
            with sqlite3.connect(db) as conn:
                conn.execute("INSERT INTO users(id,name,email,password,admin) VALUES(1,'A','a@test.invalid','-',1)")
                conn.execute("INSERT INTO clientes(id,ruc,nombre,usuario_sol,clave_sol_enc) VALUES(1,?,'A','demo',?)",
                             (ruc, encrypt("ficticia", ruc)))
            conn.close()

            etiquetas = {"COBRANZA": "#ffcc00", "FRACCIONAMIENTO": "#39baff"}
            def fake(user, opts):
                self.assertEqual(decrypt(user['clave_sol_enc'], user['ruc']), 'ficticia')
                self.assertFalse(user['pdf'])
                for folder in ('mensajes','notificaciones'):
                    opts.rows.append(dict(tipo_bandeja=folder, code="1", subject='Aviso', date=None,
                                          raw=None, attached=True, status='leido',
                                          etiquetas=etiquetas if folder == "mensajes" else {}))
                raise PortalError('pagina_sol_vacia')

            payload = dict(key=key, id=1, admin=1, assisted=False)
            with patch.object(sunat_local,'conexion',side_effect=AssertionError('No abrir otra base')):
                self.assertEqual(sunat_local.ejecutar(dict(payload,sqlite_path=str(root/'otra.sqlite'))),5)
            with patch.object(sunat_local, 'ROOT', root), patch.object(sunat_local, 'DB', db), \
                 patch.object(Sunat, 'fetch_notifications', side_effect=fake):
                locks = root / 'storage/locks'
                locks.mkdir(parents=True)
                with FileLock(locks / 'visor_sol.lock'):
                    self.assertEqual(sunat_local.ejecutar(dict(payload, visor=True)), 15)
                self.assertEqual(sunat_local.ejecutar(payload), 4)
                conn = sqlite3.connect(db)
                self.addCleanup(conn.close)
                self.assertEqual(conn.execute("SELECT count(*) FROM documentos WHERE leido_at IS NULL AND notificado_usuario=0").fetchone()[0], 2)
                conn.execute("UPDATE documentos SET lector_id=1, leido_at=CURRENT_TIMESTAMP WHERE bandeja='mensajes'")
                conn.commit()
                self.assertEqual(conn.execute("SELECT count(*) FROM documento_etiquetas").fetchone()[0], 2)
                etiquetas.clear()
                etiquetas["COBRANZA"] = "#ff0000"
                self.assertEqual(sunat_local.ejecutar(dict(payload, automatica=True)), 4)
                self.assertEqual(conn.execute("SELECT nombre,color FROM documento_etiquetas").fetchall(),
                                 [("COBRANZA", "#ff0000")])
                self.assertEqual(conn.execute("SELECT estado,nuevas,origen FROM revisiones ORDER BY id").fetchall(),
                                 [('parcial',2,'manual'),('parcial',0,'automatica')])
                self.assertEqual(conn.execute("SELECT count(*),count(lector_id) FROM documentos").fetchone(), (2,1))
                import hashlib
                pdf = b'%PDF-1.4\n%%EOF'
                file = ('aviso.pdf',hashlib.sha256(pdf).hexdigest(),len(pdf),base64.b64encode(pdf).decode())
                with patch('web.detalle.importar',return_value=('Detalle',[file],False)) as importar:
                    for _ in range(2):
                        self.assertEqual(sunat_local.ejecutar(dict(payload,documento=1)),0)
                    self.assertEqual(importar.call_args.args[-1],('mensajes','1'))
                self.assertEqual(conn.execute('SELECT count(*) FROM documento_archivos').fetchone()[0],1)
                self.assertEqual(conn.execute('SELECT cuerpo FROM documento_detalles').fetchone()[0],'Detalle')
                self.assertEqual(conn.execute('SELECT lector_id FROM documentos WHERE id=1').fetchone()[0],1)

                def listado(user, opts):
                    for folder, code in [('mensajes','1'),('notificaciones','1'),('mensajes','2'),('mensajes','3')]:
                        item = dict(tipo_bandeja=folder, code=code, subject='Aviso', date=None,
                                    raw=None, attached=code != '3', status='leido')
                        opts.rows.append(item)
                        opts.on_row(None,None,item)

                with patch.object(Sunat, 'fetch_notifications', side_effect=listado) as visitas, \
                     patch('web.detalle.extraer') as extraer:
                    extraer.side_effect = [PortalError('detalle_no_confirmado'),
                                          ('Adjunto pendiente',[],True), ('Texto',[],False)]
                    self.assertEqual(sunat_local.ejecutar(payload),4)
                    self.assertEqual(visitas.call_count,1)
                    self.assertEqual(extraer.call_count,3)
                    self.assertEqual(conn.execute('SELECT estado,motivo,nuevas FROM revisiones ORDER BY id DESC LIMIT 1').fetchone(),
                                     ('parcial','Contenido pendiente: 2',2))
                    extraer.side_effect = [('Notificación',[file],False), ('Mensaje',[file],False)]
                    self.assertEqual(sunat_local.ejecutar(payload),0)
                    self.assertEqual(sunat_local.ejecutar(payload),0)
                    self.assertEqual(extraer.call_count,5)
                    self.assertEqual(visitas.call_count,3)
                    self.assertEqual(conn.execute('SELECT count(*) FROM documento_archivos').fetchone()[0],3)
                    self.assertEqual(conn.execute('SELECT count(*),count(lector_id),sum(notificado_usuario) FROM documentos').fetchone(),(4,1,0))
                    self.assertEqual(conn.execute('SELECT estado,nuevas FROM revisiones ORDER BY id DESC LIMIT 1').fetchone(),('ok',0))
                def solo_aviso(user, opts):
                    opts.warnings.append('El contador SOL no coincide con los códigos visibles.')
                    opts.rows.append(dict(tipo_bandeja='mensajes', code='1', subject='Aviso', date=None,
                                          raw=None, attached=False, status='leido', etiquetas={}))
                with patch.object(Sunat, 'fetch_notifications', side_effect=solo_aviso):
                    self.assertEqual(sunat_local.ejecutar(payload), 0)
                    self.assertEqual(conn.execute('SELECT estado,motivo FROM revisiones ORDER BY id DESC LIMIT 1').fetchone(),
                                     ('ok', None))
                with patch.object(Sunat, 'fetch_notifications', return_value=[]) as revisar:
                    for visor in (False, True):
                        self.assertEqual(sunat_local.ejecutar(dict(payload, visor=visor)), 0)
                        opciones = revisar.call_args.args[1]
                        self.assertEqual((opciones.assisted, opciones.visible), (visor, visor))
                        self.assertEqual(opciones.reintentar_menu, not visor)
                from src.scraper.providers.sunafil_casilla import SunafilResumen
                from web.detalle import validar_archivo
                piloto = dict(payload, entidad='SUNAFIL')
                def resumen_sunafil(user, opts):
                    opts.rows.append(dict(tipo_bandeja='notificaciones', code='previas:1', subject='Resumen ficticio',
                                          date=None, raw=None, attached=True, status=None,
                                          sunafil_datos={'acuse': '03/02/2026 17:45'},
                                          archivos=[validar_archivo('prueba.pdf', b'%PDF-1.4\n%%EOF')]))
                    raise PortalError('sunafil_paginacion_pendiente')

                with patch.dict(os.environ, {'SIGNUM_SUNAFIL_URL_PRUEBA': 'enlace-ficticio'}), \
                     patch('src.scraper.providers.sunafil_casilla.SunafilResumen', wraps=SunafilResumen) as proveedor, \
                     patch.object(SunafilResumen, 'fetch_notifications', side_effect=resumen_sunafil) as revisar:
                    self.assertEqual(sunat_local.ejecutar(piloto), 2)
                    revisar.assert_not_called()
                    conn.execute('UPDATE clientes SET sunafil_habilitado=1 WHERE id=1')
                    conn.commit()
                    for opcion in ('visor', 'adjuntos_sunafil'):
                        self.assertEqual(sunat_local.ejecutar(dict(piloto, automatica=True, **{opcion: True})), 2)
                    revisar.assert_not_called()
                    self.assertEqual(sunat_local.ejecutar(dict(piloto, automatica=True)), 4)
                    self.assertEqual(proveedor.call_args.kwargs['entrada_prueba'], '')
                    opciones = revisar.call_args.args[1]
                    self.assertFalse(opciones.visible)
                    self.assertFalse(opciones.assisted)
                    self.assertEqual(sunat_local.ejecutar(piloto), 4)
                    self.assertEqual(proveedor.call_args.kwargs['entrada_prueba'], 'enlace-ficticio')
                    if os.name == 'nt':
                        self.assertEqual(sunat_local.ejecutar(dict(piloto, visor=True, sqlite_path=str(db))), 4)
                    else:
                        self.assertEqual(sunat_local.ejecutar(dict(piloto, visor=True, sqlite_path=str(db))), 13)
                        self.assertEqual(sunat_local.ejecutar(piloto), 4)
                    opciones = revisar.call_args.args[1]
                    self.assertEqual(opciones.visible, os.name == 'nt')
                    self.assertFalse(opciones.assisted)
                    self.assertIsNone(opciones.on_row)
                self.assertEqual(conn.execute("SELECT nuevas,origen FROM revisiones WHERE entidad='SUNAFIL' ORDER BY id").fetchall(),
                                 [(1, 'automatica'), (0, 'manual'), (0, 'manual')])
                self.assertEqual(conn.execute("SELECT count(*) FROM documentos WHERE entidad='SUNAFIL'").fetchone()[0],1)
                datos, cantidad = conn.execute("""SELECT sunafil_datos,
                    (SELECT count(*) FROM documento_archivos WHERE documento_id = documentos.id)
                    FROM documentos WHERE entidad='SUNAFIL'""").fetchone()
                self.assertEqual(json.loads(datos), {'acuse': '03/02/2026 17:45'})
                self.assertEqual(cantidad, 1)
                conn.close()
