import unittest
from playwright.sync_api import sync_playwright
from web.detalle import extraer


class Detalle(unittest.TestCase):
    def test_cambio_y_descarga(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            html = """<ul><li id="m2"><a class="linkMensaje"
                onclick="this.parentNode.className='selected';contenedorMensaje.src='/dos'">Dos</a></li></ul>
                <iframe id="contenedorMensaje" src="/uno"></iframe>"""
            def responder(route):
                path = route.request.url.split('.pe')[-1]
                if path == '/aviso.pdf':
                    return route.fulfill(body=b'%PDF-1.4\n%%EOF',content_type='application/pdf',
                        headers={'Content-Disposition':'attachment; filename="aviso.pdf"'})
                route.fulfill(content_type='text/html',body={
                    '/':html,'/uno':'Texto anterior',
                    '/dos':'Segundo mensaje<a href="/aviso.pdf">Descargar</a>'
                }.get(path,''))
            page.route('**/*',responder)
            page.goto('https://e-menu.sunat.gob.pe/')
            text, files, partial = extraer(page.main_frame,page.locator('li'),dict(code='m2',attached=True))
            self.assertIn('Segundo mensaje',text)
            self.assertNotIn('anterior',text)
            self.assertFalse(partial)
            self.assertEqual([f[0] for f in files],['aviso.pdf'])
            browser.close()
