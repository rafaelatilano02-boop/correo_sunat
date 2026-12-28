"""Prueba del panel con servidor PHP, SQLite y un emisor de progreso ficticio."""
import base64
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import tempfile
import unittest

from playwright.sync_api import sync_playwright, expect


class Lote(unittest.TestCase):
    def test_progreso_y_aviso(self):
        web = Path(__file__).resolve().parents[1]
        self.assertFalse((web/'bootstrap/cache/config.php').exists())
        with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
            root = Path(temp)
            db = root/'signum.sqlite'
            db.touch()
            env = dict(os.environ, APP_ENV='testing', APP_DEBUG='false', DB_CONNECTION='sqlite',
                       DB_URL='', DB_DATABASE=str(db), CACHE_STORE='array', SESSION_DRIVER='database',
                       SIGNUM_SUNAT_LOCAL='true', SIGNUM_SUNAFIL='true', SIGNUM_VPS_SYNC='false',
                       APP_KEY='base64:'+base64.b64encode(secrets.token_bytes(32)).decode())
            subprocess.run(['php','artisan','migrate','--force'],cwd=web,env=env,check=True,stdout=subprocess.DEVNULL)
            password = subprocess.check_output(['php','-r',"echo password_hash('clave-local-demo',PASSWORD_BCRYPT);"]).decode()
            conn = sqlite3.connect(db)
            with conn:
                conn.execute("INSERT INTO users(name,email,password,admin) VALUES('Admin','demo@example.test',?,1)",(password,))
                for i in range(1,5):
                    conn.execute("INSERT INTO clientes(ruc,nombre,usuario_sol,clave_sol_enc) VALUES(?,?,'demo',?)",
                                 (f'{i:011d}',f'Cliente {i}',None if i == 4 else 'simulado'))
                conn.execute("""INSERT INTO revisiones(cliente_id,user_id,fecha,estado,nuevas,motivo)
                    VALUES(1,1,CURRENT_TIMESTAMP,'error',0,'listado_no_confirmado:seguridad')""")
            conn.close()
            (root/'web').mkdir()
            subprocess.run([os.sys.executable,'-m','venv','--without-pip',str(root/'.venv')],check=True)
            (root/'web/__init__.py').touch()
            (root/'web/sunat_local.py').write_text("""
import sys,json,time
p=json.load(sys.stdin)
assert p['progreso']
if p['entidad'] == 'SUNAFIL':
    assert p['id'] == 1 and not p['automatica'] and not p['assisted']
    assert p['adjuntos_sunafil'] == (not p['visor'])
    print('avance|notificaciones|1|1',flush=True)
    sys.exit(4 if p['visor'] else 0)
print('no transmitir',flush=True)
print('avance|mensajes|1|2',flush=True)
time.sleep(1.3)
print('avance|guardando|0|0',flush=True)
sys.exit(4 if p['id']==3 else 0)
""")
            router = root/'router.php'
            router.write_text(r"""<?php
if (in_array(parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH), ['/panel.css','/panel.js','/signum.css'])) return false;
require getenv('TEST_WEB').'/vendor/autoload.php';
$app = require getenv('TEST_WEB').'/bootstrap/app.php';
$app->useDatabasePath(__DIR__);
if (str_ends_with($_SERVER['REQUEST_URI'], '/sincronizar')) {
    $app->make(Illuminate\Contracts\Http\Kernel::class)->bootstrap();
    $app->setBasePath(__DIR__.'/web');
    $app->useDatabasePath(__DIR__);
    if (realpath(base_path()) !== realpath(__DIR__.'/web')) exit;
}
$app->handleRequest(Illuminate\Http\Request::capture());
""")
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0))
                address = '127.0.0.1:'+str(sock.getsockname()[1])
            with subprocess.Popen(['php','-S',address,'-t','public',str(router)],cwd=web,
                                  env=dict(env,APP_ENV='production',TEST_WEB=str(web)),stderr=subprocess.DEVNULL) as server:
                try:
                    browser = pw.chromium.launch()
                    page = browser.new_page()
                    page.set_default_timeout(6500)
                    page.add_init_script("""window.avisos=[];window.Notification=class {
                        static permission='granted';
                        static async requestPermission(){return 'granted'}
                        constructor(title,opts){avisos.push([title,opts.body])}
                    }""")
                    page.goto('http://'+address+'/ingresar')
                    page.fill('input[name=email]','demo@example.test')
                    page.fill('input[name=password]','clave-local-demo')
                    page.click('button')
                    expect(page.get_by_text('No se pudo comprobar si hay correos nuevos', exact=False)).to_be_visible()
                    page.check('#sync-notify')
                    page.click('#sync-many')
                    expect(page.locator('#batch-count')).to_have_text('3 de 3')
                    page.uncheck('.batch-list input[value="2"]')
                    page.click('#batch-start')
                    expect(page.locator('#batch-phase')).to_contain_text('50%')
                    expect(page.locator('#batch-results li')).to_have_count(2)
                    expect(page.locator('#batch-summary')).to_contain_text('100%')
                    expect(page.locator('#batch-title')).to_contain_text('incidencias')
                    self.assertEqual(len(page.evaluate('avisos')),1)
                    self.assertNotIn('Cliente',str(page.evaluate('avisos')))
                    page.click('#batch-close')
                    page.set_viewport_size({'width':390,'height':840})
                    page.click('#sync .primary')
                    expect(page.locator('#batch-title')).to_contain_text('completada')
                    self.assertEqual(len(page.evaluate('avisos')),1)
                    page.click('#batch-close')
                    page.click('#sync-many')
                    page.click('#batch-start')
                    page.click('#batch-stop')
                    expect(page.locator('#batch-title')).to_contain_text('detenida')
                    expect(page.locator('#batch-results li')).to_have_count(1)
                    expect(page.locator('#batch-phase')).to_contain_text('2 pendientes')
                    page.goto('http://'+address+'/clientes')
                    expect(page.get_by_role('heading', name='Clientes', exact=True)).to_be_visible()
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), 390)
                    fila = page.locator('.directory-row').filter(has_text='Cliente 3')
                    fila.get_by_role('button', name='Sincronizar', exact=True).click()
                    expect(page.locator('#batch-results li')).to_have_count(1)
                    expect(page.locator('#batch-results li')).to_contain_text('Cliente 3')
                    expect(page.locator('#batch-title')).to_contain_text('incidencias')
                    page.goto('http://'+address+'/sunafil?cliente=1')
                    expect(page.get_by_role('button', name='Consultar resumen')).to_have_count(0)
                    expect(page.get_by_role('navigation', name='Bandejas', exact=True)
                           .get_by_role('link', name='SUNAFIL')).to_have_attribute('aria-current', 'page')
                    page.get_by_role('link', name='Editar cliente').click()
                    page.get_by_role('button', name='Habilitar SUNAFIL').click()
                    page.get_by_role('link', name='Abrir SUNAFIL').click()
                    page.get_by_role('checkbox', name='Incluir PDF y adjuntos de Acciones Previas').check()
                    page.get_by_role('button', name='Consultar resumen').click()
                    expect(page.locator('#batch-title')).to_contain_text('completada')
                    expect(page.locator('#batch-results li')).to_contain_text('Cliente 1')
                    if os.name == 'nt':
                        page.click('#batch-close')
                        page.get_by_role('checkbox', name='Incluir PDF y adjuntos de Acciones Previas').uncheck()
                        page.get_by_role('button', name='Consultar con visor').click()
                        expect(page.locator('#batch-title')).to_contain_text('incidencias')
                        expect(page.locator('#batch-visor')).to_be_hidden()
                    browser.close()
                finally:
                    server.terminate()
