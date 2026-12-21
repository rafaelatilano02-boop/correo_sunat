"""Prueba el instalador en una carpeta temporal, sin SUNAT, accesos directos ni registro de Windows.

Uso: .venv\\Scripts\\python.exe instalador\\probar.py dist\\Instalar-SignumSOL.exe
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

# En la copia de prueba, Python no llega a abrir SUNAT: goto deja una marca y falla.
CORTE = '''
import os, sys
if 'web.sunat_local' in ' '.join(sys.orig_argv):
    from playwright.sync_api import Page, Error
    def goto(self, *a, **k):
        import pathlib
        pathlib.Path(sys.base_prefix, 'marca.txt').write_text(self.context.browser.version + '|' + os.environ['PLAYWRIGHT_BROWSERS_PATH'], 'utf-8')
        raise Error('prueba')
    Page.goto = goto
'''
ENTORNO = {k: v for k, v in os.environ.items() if k.upper() in (
    'SYSTEMROOT', 'WINDIR', 'SYSTEMDRIVE', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'TEMP', 'TMP', 'COMSPEC',
    'PROGRAMDATA', 'PROGRAMFILES', 'NUMBER_OF_PROCESSORS')}
# Como una PC sin Laragon ni Python.
ENTORNO['PATH'] = os.environ['SystemRoot'] + r'\System32'
CLAVE = 'clave ficticia ñ 123'


ABIERTOS = []


def paso(texto):
    print(f'{time.time() - INICIO:5.0f} s  {texto}', flush=True)


def instalar(exe, dir_):
    subprocess.run([exe, '/silencioso', '/sinaccesos', f'/carpeta={dir_}'], env=ENTORNO, check=True, timeout=300)


def abrir(dir_):
    p = subprocess.Popen([dir_ / 'SignumSOL.exe', '/prueba'], env=ENTORNO)
    ABIERTOS.append(p)
    f = dir_ / 'web/storage/puerto.txt'
    for _ in range(240):
        if f.exists() and f.read_text():
            url = 'http://127.0.0.1:' + f.read_text()
            assert urllib.request.urlopen(url + '/ingresar').status == 200
            return p, url
        assert p.poll() is None, (dir_ / 'web/storage/logs/programa.log').read_text('utf8')
        time.sleep(.25)
    raise AssertionError('no abrió')


def procesos(dir_):
    orden = "Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -like ($env:DIR + '\\*') } | ForEach-Object Name"
    return subprocess.check_output(['powershell', '-NoProfile', '-Command', orden], env=dict(os.environ, DIR=str(dir_)), text=True).split()


def ingresar(page, url):
    page.goto(url)
    page.fill('input[name=email]', 'demo@example.test')
    page.fill('input[name=password]', CLAVE)
    page.locator('form button').first.click()
    page.wait_for_url(lambda u: '/ingresar' not in u)


def main():
    exe = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(prefix='signum_', ignore_cleanup_errors=True) as temp:
        dir_ = Path(temp).resolve() / 'Peña y Cía' / 'SignumSOL'
        try:
            probar(exe, dir_)
        finally:
            # Al terminar el programa, Windows cierra también su servidor PHP.
            for p in ABIERTOS:
                if p.poll() is None:
                    p.kill()
                    p.wait()
            time.sleep(1)
    print('TODO CORRECTO')


def probar(exe, dir_):
    instalar(exe, dir_)
    paso('instalado en una carpeta con espacios, ñ y tilde')
    privados = [f for f in dir_.rglob('*') if f.name == '.env' or f.suffix in ('.sqlite', '.log')]
    assert not privados, privados

    (dir_ / '.venv/Lib/site-packages/sitecustomize.py').write_text(CORTE)
    p, url = abrir(dir_)
    paso('abre sin Laragon ni Python en PATH')
    env = (dir_ / 'web/.env').read_text()
    assert re.search(r'(?m)^APP_KEY=base64:.{44}\r?$', env)

    php = [dir_ / 'php/php.exe', '-c', dir_ / 'php', '-d', f'extension_dir={dir_ / "php/ext"}', 'artisan', 'signum:admin']
    e = dict(ENTORNO, APP_ENV='production', DB_CONNECTION='sqlite', DB_DATABASE=str(dir_ / 'web/database/signum.sqlite'))
    def admin(opcion, datos=None):
        return subprocess.run([*php, opcion], cwd=dir_ / 'web', env=e, input=json.dumps(datos).encode()).returncode
    assert admin('--falta') == 3
    assert admin('--entrada', dict(email='demo@example.test', password='corta')) == 1
    assert admin('--entrada', dict(email='demo@example.test', password=CLAVE)) == 0
    assert admin('--falta') == 0

    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        page = nav.new_page()
        ingresar(page, url)
        paso('entra el administrador')
        with sqlite3.connect(dir_ / 'web/database/signum.sqlite') as c:
            c.execute("INSERT INTO clientes(id,ruc,nombre,usuario_sol,clave_sol_enc) VALUES(1,'00000000099','Cliente ficticio','demo','simulado')")
        c.close()
        page.goto(url + '/?cliente=1')
        cuerpo = page.evaluate('''async () => {
            const t = document.querySelector('input[name=_token]').value;
            const r = await fetch('/clientes/1/sincronizar', {method:'POST', headers:{'X-CSRF-TOKEN':t, 'Accept':'application/x-ndjson'}});
            return r.text(); }''')
        assert json.loads(cuerpo.strip().splitlines()[-1])['codigo'] == 4, cuerpo
        marca = (dir_ / 'python/marca.txt').read_text('utf-8')
        assert str(dir_) in marca, marca
        paso('sincronizar usa el Python y el Chromium incluidos ' + marca.split('|')[0])

        subprocess.run([dir_ / 'SignumSOL.exe', '/prueba'], env=ENTORNO, check=True, timeout=20)
        paso('abrirlo dos veces no crea otro')

        instalar(exe, dir_)
        assert p.wait(20) == 0
        assert not (dir_ / '_viejo').exists() and not (dir_ / '_nuevo').exists()
        assert (dir_ / 'web/.env').read_text() == env
        p, url = abrir(dir_)
        # La sesión sigue abierta tras actualizar; borrarla para probar también la contraseña.
        page.context.clear_cookies()
        ingresar(page, url)
        assert page.get_by_text('Cliente ficticio').count()
        paso('actualizar con el programa abierto conserva usuario, clientes y clave')
        nav.close()

    subprocess.run([dir_ / 'SignumSOL.exe', '/desinstalar', '/silencioso'], env=ENTORNO, check=True)
    assert p.wait(30) == 0
    for _ in range(120):
        if not (dir_ / 'SignumSOL.exe').exists():
            break
        time.sleep(.5)
    time.sleep(1)
    assert not procesos(dir_)
    assert (dir_ / 'web/.env').exists() and (dir_ / 'web/database/signum.sqlite').exists()
    assert not (dir_ / 'php').exists() and not (dir_ / 'web/app').exists()
    paso('desinstala, conserva los datos y no deja procesos')


if __name__ == '__main__':
    INICIO = time.time()
    main()
