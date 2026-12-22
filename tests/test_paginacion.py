import os
import unittest
from unittest.mock import patch
from playwright.sync_api import sync_playwright
from src.scraper.base_provider import Options, PortalError
from src.scraper.providers.sunat_buzon import Sunat


@patch.dict(os.environ, SUNAT_ALLOW_AUTO_PREVIEW="True")
class PaginationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.sol = Sunat()
        self.sol.timeout = 950
        self.opts = Options(True, {})

    def scan(self, first, total, action):
        html = f"""<div><span id="range">1-25 de {total}</span>
        <button class="nextCorreo">Avanzar</button></div><ul id="listaMensajes"></ul>
        <script>
        const list = document.querySelector('ul');
        function show(start, count) {{
          list.replaceChildren();
          for (let i=start; i<start+count; i++) {{
            const li=document.createElement('li');
            li.id='m'+i;
            li.innerHTML='<a class="linkMensaje">Aviso '+i+'</a>';
            list.append(li);
          }}
        }}
        show(1,{first});
        window.clicks=0;
        document.querySelector('button').onclick=()=>{{
          window.clicks++;
          document.querySelector('span').innerText='26-{total} de {total}';
          {action}
        }};
        </script>"""
        self.page.route("**/*", lambda r:r.fulfill(content_type="text/html",body=html))
        self.page.goto("https://e-menu.sunat.gob.pe/")
        with patch("src.scraper.base_provider.pause"):
            self.sol.scan(self.page, {"pdf":0}, self.opts, "mensajes")

    def test_empty_after_advance_keeps_partial_rows(self):
        for action in ["list.innerText='Sin registros'", "list.replaceChildren()"]:
            with self.subTest(action=action):
                self.opts = Options(True, {})
                with self.assertRaisesRegex(PortalError, "pagina_sol_vacia"):
                    self.scan(24, 30, action)
                self.assertEqual(len(self.opts.rows), 24)
                self.assertEqual(self.page.evaluate("clicks"), 1)

    def test_temporary_empty_recovers(self):
        self.scan(24, 30, "list.innerText='Sin registros'; setTimeout(()=>show(25,6),350)")
        self.assertEqual(len(self.opts.rows), 30)
        self.assertEqual(self.page.evaluate("clicks"), 1)

    def test_ultima_pagina_vacia_tarda_mas_que_la_espera_inicial(self):
        self.scan(25, 30, "list.innerText='Sin registros'; setTimeout(()=>show(26,5),1300)")
        self.assertEqual(len(self.opts.rows), 30)
        self.assertEqual(self.page.evaluate("clicks"), 1)

    def test_repeated_page(self):
        with self.assertRaisesRegex(PortalError, "paginacion_repetida"):
            self.scan(25, 30, "show(1,25)")
        self.assertEqual(len(self.opts.rows), 25)

    def test_surplus(self):
        self.scan(25, 37, "show(26,13)")
        self.assertEqual(len(self.opts.rows), 38)
        self.assertTrue(self.opts.warnings)

    def test_contador_mayor_que_codigos_visibles_no_es_error_de_carga(self):
        self.scan(24, 30, "show(26,5)")
        self.assertEqual(len(self.opts.rows), 29)
        self.assertTrue(self.opts.warnings)

    def test_empty_first_page(self):
        self.page.route("**/*", lambda r:r.fulfill(content_type="text/html",
                        body='<ul id="listaMensajes">Sin registros</ul>'))
        self.page.goto("https://e-menu.sunat.gob.pe/")
        self.sol.scan(self.page, {"pdf":0}, self.opts)
        self.assertEqual(self.opts.rows, [])

    def folders(self, first, second):
        pages = {"/": '<iframe src="/first"></iframe>', "/first": first, "/second": second}
        self.page.route("**/*", lambda r: r.fulfill(content_type="text/html",
                        body=pages.get(r.request.url.split(".pe")[-1], "")))
        self.page.goto("https://e-menu.sunat.gob.pe/")
        with patch("src.scraper.providers.sunat_buzon.pause"):
            self.sol.scan_all(self.page, {"pdf": 0}, self.opts)

    def test_messages_first_and_replaced_frame(self):
        first = """<a id="aListMen" class="selectedFolder">Mensajes</a>
        <a id="aListNoti" onclick="parent.document.body.innerHTML='<iframe src=/second></iframe>'">Notificaciones</a>
        <div>1-1 de 1<button class="nextCorreo" hidden>></button></div>
        <ul id="listaMensajes"><li id="m1"><a class="linkMensaje">Aviso</a></li></ul>"""
        second = """<a id="aListNoti" class="selectedFolder">Notificaciones</a>
        <ul id="listaMensajes">Sin registros</ul>"""
        self.folders(first, second)
        self.assertEqual([r["tipo_bandeja"] for r in self.opts.rows], ["mensajes"])

    def test_unconfirmed_folder(self):
        with self.assertRaisesRegex(PortalError, "carpeta_no_confirmada"):
            self.folders('<ul id="listaMensajes"><li><a class="linkMensaje">Aviso</a></li></ul>', "")
        self.assertFalse(self.opts.rows)

    def test_empty_with_positive_counter_is_not_success(self):
        with self.assertRaisesRegex(PortalError, "mensajes:cambio_no_confirmado"):
            self.folders("""<a id="aListNoti" class="selectedFolder">Notificaciones</a>
            <a id="aListMen" onclick="location.href='/second'">Mensajes</a>
            <div>1-1 de 1<button class="nextCorreo" hidden>></button></div>
            <ul id="listaMensajes"><li id="n1"><a class="linkMensaje">Aviso</a></li></ul>""",
            """<a id="aListMen" class="selectedFolder">Mensajes</a>
            <div>1-1 de 1<button class="nextCorreo" hidden>></button></div>
            <ul id="listaMensajes">Sin registros</ul>""")
        self.assertEqual([r["tipo_bandeja"] for r in self.opts.rows], ["notificaciones"])

    def test_delayed_messages_after_empty_notifications(self):
        self.folders("""<a id="aListNoti" class="selectedFolder">Notificaciones</a>
        <a id="aListMen" onclick="location.href='/second'">Mensajes</a>
        <div>0-0 de 0<button class="nextCorreo" hidden>></button></div>
        <ul id="listaMensajes">Sin registros</ul>""",
        """<a id="aListMen" class="selectedFolder">Mensajes</a>
        <div>1-1 de 1<button class="nextCorreo" hidden>></button></div>
        <ul id="listaMensajes">Sin registros</ul>
        <script>setTimeout(()=>listaMensajes.innerHTML=
          '<li id="m1"><a class="linkMensaje">Aviso</a></li>', 350)</script>""")
        self.assertEqual([r["tipo_bandeja"] for r in self.opts.rows], ["mensajes"])

    def test_both_empty(self):
        self.folders("""<a id="aListNoti" class="selectedFolder">Notificaciones</a>
        <a id="aListMen" onclick="aListNoti.className=''; this.className='selectedFolder';
        listaMensajes.innerHTML='Sin registros'">Mensajes</a>
        <ul id="listaMensajes">Sin registros</ul>""", "")
        self.assertFalse(self.opts.rows)
