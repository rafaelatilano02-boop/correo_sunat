"""Prueba de humo de la imagen de ensayo ya construida. Solo con recursos temporales."""
import base64
import os
from pathlib import Path
import secrets
import subprocess
import unittest
from urllib.request import urlopen


class Compose(unittest.TestCase):
    def test_web(self):
        root = Path(__file__).resolve().parents[2]
        project = 'signum-test-'+secrets.token_hex(8)
        env = dict(os.environ, SIGNUM_APP_KEY='base64:'+base64.b64encode(secrets.token_bytes(32)).decode(),
                   SIGNUM_DB_PASSWORD=secrets.token_hex(24), SIGNUM_ROOT_PASSWORD=secrets.token_hex(24))

        def compose(*args):
            return subprocess.check_output(['docker','compose','-p',project,'-f','deploy/compose.signum.yaml',
                                            *args], cwd=root, env=env, timeout=180)

        compose('--profile','cola','config','--quiet')
        self.addCleanup(compose, 'down','--volumes')
        compose('up','-d','--wait','--no-build','db')
        compose('run','--rm','--user','www-data','web','php','artisan','migrate','--force')
        compose('up','-d','--wait','--no-build','web')
        with urlopen('http://127.0.0.1:8184/ingresar',timeout=15) as page:
            self.assertIn(b'password',page.read())
        cli = ('exec','-T','--user','www-data','web')
        self.assertNotIn(b'signum:revisar',compose(*cli,'php','artisan','schedule:list'))
        compose(*cli,'sh','-ec','cd .. && .venv/bin/python -c "$1"','sh',"""
from playwright.sync_api import sync_playwright
from web import sunat_local
from src.scraper.providers.sunat_buzon import Sunat
with sync_playwright() as p:
    browser = p.chromium.launch(channel='chromium')
    page = browser.new_page()
    page.set_content('<h1>Ensayo</h1>')
    assert page.locator('h1').inner_text() == 'Ensayo'
    browser.close()
""")
