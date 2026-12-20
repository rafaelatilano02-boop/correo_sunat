"""La bandeja restaurada del historial vuelve a consultar su estado, con datos ficticios."""
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright


class LecturaAlVolverUI(unittest.TestCase):
    def test_vista_restaurada_actualiza_lectura_y_contadores(self):
        script = (Path(__file__).resolve().parents[1] / 'public/panel.js').read_text(encoding='utf-8')
        visitas = 0
        errores = []

        def responder(route):
            nonlocal visitas
            if route.request.url.endswith('/panel.js'):
                route.fulfill(status=200, content_type='application/javascript', body=script)
                return
            visitas += 1
            estado = 'Sin leer' if visitas == 1 else 'Leido'
            route.fulfill(status=200, content_type='text/html', body=f'''<!doctype html>
                <html><head><script src="/panel.js" defer></script></head><body>
                <select id="palette"><option>Azul</option></select>
                <span id="estado">{estado}</span>
                </body></html>''')

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.on('pageerror', lambda error: errores.append(str(error)))
            page.route('https://signum.test/**', responder)
            page.goto('https://signum.test/')
            self.assertEqual(page.locator('#estado').inner_text(), 'Sin leer')
            page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")
            page.get_by_text('Leido', exact=True).wait_for()
            self.assertEqual(visitas, 2)
            self.assertEqual(errores, [])
            browser.close()
