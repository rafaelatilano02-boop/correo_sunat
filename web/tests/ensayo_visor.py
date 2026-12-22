"""Ensayo del botón desde dos contenedores sin salida a Internet."""
import base64
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import unittest


class Visor(unittest.TestCase):
    def test_sincronizar_con_visor(self):
        root = Path(__file__).resolve().parents[2]
        project = 'signum-visor-test-' + secrets.token_hex(6)
        env = dict(os.environ, SIGNUM_APP_KEY='base64:' + base64.b64encode(secrets.token_bytes(32)).decode(),
                   SIGNUM_DB_PASSWORD=secrets.token_hex(16), SIGNUM_ROOT_PASSWORD=secrets.token_hex(16),
                   SIGNUM_VPS_SYNC='false', SIGNUM_VPS_ADMIN_ID='0')
        with tempfile.TemporaryDirectory() as carpeta:
            prueba = Path(carpeta)
            config = prueba / 'compose.json'
            provider = prueba / 'base_provider.py'
            production = ['docker', 'compose', '-p', project, '-f', 'deploy/compose.prod.yaml']
            compose = ['docker', 'compose', '-p', project, '-f', str(config)]

            def run(command, *args):
                resultado = subprocess.run([*command, *args], cwd=root, env=env, timeout=180, stdout=subprocess.PIPE)
                if resultado.returncode:
                    raise AssertionError(resultado.stdout.decode(errors='replace')[-4000:])
                return resultado.stdout

            modelo = json.loads(run(production, '--profile', 'diagnostico', 'config', '--format', 'json'))
            modelo['networks'] = {'private': {'internal': True}}
            modelo['services'] = {k: modelo['services'][k] for k in ('db', 'web', 'visual')}
            modelo['services']['db']['image'] = 'mariadb:10.6'
            web = modelo['services']['web']
            web['networks'] = {'private': None}
            web['environment'].update(APP_URL='http://127.0.0.1', SESSION_SECURE_COOKIE='false',
                                      SIGNUM_TRUST_PROXY='false', TIMEOUT_MS='5000')
            visual = modelo['services']['visual']
            for servicio in (web, visual):
                for opcion in ('ports', 'build', 'profiles'):
                    servicio.pop(opcion, None)
            provider.write_text((root / 'src/scraper/base_provider.py').read_text(encoding='utf8') + r"""

def login_simulado(self, page, cliente):
    assert os.environ['DISPLAY'] == ':99'
    assert self.modo_asistido
    page.goto('chrome://version')
    assert '--headless' not in page.locator('#command_line').inner_text()
    page.goto('chrome://policy')
    page.locator('policy-row').filter(has_text='TranslateEnabled').get_by_text('false', exact=True).first.wait_for()
    html = '''<a id="aListNoti" class="selectedFolder">Notificaciones</a>
        <a id="aListMen" onclick="aListNoti.className='';this.className='selectedFolder';
            listaMensajes.replaceChildren(document.createTextNode('Sin registros'))">Mensajes</a>
        <ul id="listaMensajes">Sin registros</ul>'''
    page.route('**/*', lambda route: route.fulfill(content_type='text/html', body=html))
    page.goto('https://e-menu.sunat.gob.pe/')

BaseProvider.login = login_simulado
""", encoding='utf8')
            web['volumes'].append({'type': 'bind', 'source': str(provider), 'read_only': True,
                                   'target': '/opt/signum/src/scraper/base_provider.py'})
            config.write_text(json.dumps(modelo), encoding='utf8')
            try:
                run(compose, 'up', '-d', '--wait', '--no-build', 'db', 'web')
                cli = ('exec', '-T', '--user', 'www-data', 'web')
                run(compose, *cli, 'php', 'artisan', 'migrate', '--force')
                run(compose, *cli, 'php', '-r', r"""
require 'vendor/autoload.php';
$app = require 'bootstrap/app.php';
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
foreach ([true, false] as $admin) {
    $user = new App\Models\User(['name'=>'Prueba', 'email'=>($admin?'admin':'equipo').'@example.test',
        'password'=>'clave-ficticia-de-ensayo']);
    $user->admin = $admin;
    $user->save();
}
Illuminate\Support\Facades\DB::table('clientes')->insert([
    'ruc'=>'00000000004','nombre'=>'Cliente de prueba','usuario_sol'=>'demo','clave_sol_enc'=>'ficticia',
]);
""")
                self.comprobar_panel(lambda *args: run(compose, *cli, *args), activo=False)
                run(compose, 'up', '-d', '--no-build', 'visual')
                run(compose, *cli, 'env', 'DISPLAY=:99', '/opt/signum/.venv/bin/python', '-c', """
from playwright.sync_api import sync_playwright
from pathlib import Path
from time import sleep
from urllib.request import urlopen
for _ in range(20):
    if Path('/tmp/.X11-unix/X99').exists():
        break
    sleep(.25)
with sync_playwright() as p:
    browser = p.chromium.launch(headless=False, channel='chromium', timeout=12000)
    browser.close()
with urlopen('http://visual:6080/vnc.html', timeout=5) as r:
    assert r.status == 200
""")
                self.comprobar_panel(lambda *args: run(compose, *cli, *args), activo=True)
                run(compose, 'stop', 'visual')
                self.comprobar_panel(lambda *args: run(compose, *cli, *args), activo=False)
            finally:
                run(compose, 'down', '--volumes')

    def comprobar_panel(self, ejecutar, activo):
        ejecutar('/opt/signum/.venv/bin/python', '-c', r"""
import sys
from playwright.sync_api import sync_playwright, expect

activo = sys.argv[1] == '1'
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel='chromium')
    page = browser.new_page()
    assert page.goto('http://127.0.0.1/ingresar').ok
    page.fill('input[name=email]', 'admin@example.test')
    page.fill('input[name=password]', 'clave-ficticia-de-ensayo')
    page.click('button')
    boton = page.get_by_role('button', name='Sincronizar con visor')
    if activo:
        # Si la web se abrió antes de Xvfb, esperar otra carga de la bandeja.
        for _ in range(12):
            if boton.count():
                break
            page.wait_for_timeout(500)
            page.reload()
        boton.click(timeout=2000)
        expect(page.get_by_role('link', name='Abrir visor noVNC')).to_be_visible()
        try:
            expect(page.locator('#batch-title')).to_have_text('Sincronización completada', timeout=40000)
        except AssertionError:
            print(page.locator('#batch-phase').inner_text(), page.locator('#batch-results').inner_text(), flush=True)
            raise
        page.get_by_role('button', name='Actualizar buzón').click()
        expect(page.get_by_text('Última revisión', exact=False)).to_contain_text(' · ok · ')
        equipo = browser.new_page()
        equipo.goto('http://127.0.0.1/ingresar')
        equipo.fill('input[name=email]', 'equipo@example.test')
        equipo.fill('input[name=password]', 'clave-ficticia-de-ensayo')
        equipo.click('button')
        expect(equipo.get_by_role('button', name='Sincronizar con visor')).to_have_count(0)
        denegado = equipo.request.post('http://127.0.0.1/clientes/1/sincronizar', form={
            '_token': equipo.locator('form[action="/salir"] input[name=_token]').input_value(), 'visor': '1'},
            headers={'Accept': 'application/x-ndjson'})
        assert denegado.status == 403, denegado.status
    else:
        expect(boton).to_have_count(0)
        resultado = page.request.post('http://127.0.0.1/clientes/1/sincronizar',
            form={'_token': page.locator('#sync input[name=_token]').input_value(), 'visor': '1'},
            headers={'Accept': 'application/x-ndjson'})
        assert '"codigo":14' in resultado.text(), resultado.status
    browser.close()
""", '1' if activo else '0')
