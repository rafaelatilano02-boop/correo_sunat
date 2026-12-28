import os
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import Mock, patch
from playwright.sync_api import sync_playwright
from src.security.crypto import encrypt, decrypt
from src.scraper.base_provider import Options, PortalError
from src.scraper.providers.sunafil_casilla import Sunafil, SunafilResumen
from src.scraper.providers.sunat_buzon import Sunat

RUC = "20123456789"

class TestWorker(unittest.TestCase):
    def test_sunafil_detiene_la_busqueda_si_se_reinicia_la_navegacion_principal(self):
        pagina = Mock()
        proveedor = SunafilResumen()
        proveedor.timeout = 30_000
        proveedor.observar_acceso(pagina)
        eventos = dict(registro.args for registro in pagina.context.on.call_args_list)
        retorno = Mock(url='https://casillaelectronica.sunafil.gob.pe/si.inbox/Login/Empresa',
                       frame=pagina.main_frame, failure='net::ERR_CONNECTION_RESET')
        retorno.is_navigation_request.return_value = True
        eventos['requestfailed'](retorno)

        with patch.object(proveedor, 'listado_categoria', wraps=proveedor.listado_categoria) as listado:
            with self.assertRaisesRegex(PortalError, '^sunafil_retorno:conexion_reiniciada$'):
                proveedor.scan_all(pagina, {}, Options(False, {}))
            listado.assert_called_once()
        self.assertEqual(pagina.context.pages.mock_calls, [])

    def test_sunafil_distingue_el_reinicio_del_retorno_de_un_menu_desconocido(self):
        pagina = Mock()
        proveedor = SunafilResumen()
        proveedor.observar_acceso(pagina)
        eventos = dict(registro.args for registro in pagina.context.on.call_args_list)
        retorno = Mock(url='https://casillaelectronica.sunafil.gob.pe/si.inbox/Login/Empresa?code=ficticio',
                       failure='net::ERR_CONNECTION_RESET')
        retorno.is_navigation_request.return_value = True
        recurso = Mock(url='https://casillaelectronica.sunafil.gob.pe/logo.png', failure='net::ERR_CONNECTION_RESET')
        recurso.is_navigation_request.return_value = False

        with patch.object(proveedor, 'listado_categoria', side_effect=PortalError('opcion_no_detectada')):
            eventos['requestfailed'](recurso)
            with self.assertRaisesRegex(PortalError, '^sunafil_retorno:sin_navegacion$'):
                proveedor.scan_all(pagina, {}, Options(False, {}))
            eventos['request'](retorno)
            with self.assertRaisesRegex(PortalError, '^sunafil_retorno:navegacion_pendiente$'):
                proveedor.scan_all(pagina, {}, Options(False, {}))
            eventos['requestfailed'](retorno)
            with self.assertRaisesRegex(PortalError, '^sunafil_retorno:conexion_reiniciada$'):
                proveedor.scan_all(pagina, {}, Options(False, {}))
            eventos['response'](Mock(request=retorno, status=200))
            with self.assertRaisesRegex(PortalError, '^sunafil_categorias_pendientes:orientacion:opcion_no_detectada$'):
                proveedor.scan_all(pagina, {}, Options(False, {}))

    def test_sunafil_entrada_de_prueba_exige_el_formulario_y_retorno_oficiales(self):
        login = 'https://api-seguridad.sunat.gob.pe/v1/clientessol/b6474e23-8a3b-4153-b301-dafcc9646250/oauth2/login'
        retorno = 'https://casillaelectronica.sunafil.gob.pe/si.inbox/Login/Empresa'
        enlace = f'{login}?originalUrl={retorno}&state=prueba'
        proveedor = SunafilResumen(entrada_prueba=enlace)
        self.assertEqual(proveedor.url_entrada(), enlace)
        self.assertTrue(proveedor.origen_login_valido(login))
        self.assertFalse(proveedor.origen_login_valido(retorno))
        for invalido in (enlace.replace(retorno, 'https://example.invalid/'),
                         enlace.replace('api-seguridad.sunat.gob.pe', 'example.invalid'),
                         enlace + '&code=prueba', enlace + '&state=otro'):
            with self.subTest(enlace=invalido), self.assertRaisesRegex(PortalError, 'sunafil_entrada_prueba_invalida'):
                SunafilResumen(entrada_prueba=invalido).url_entrada()

    def test_sol_list(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            rows = "".join(f"""
                <li id="msg{i}" class="list-group-item">
                <input type="hidden" id="idLeido" value="{i % 2}">
                <a class="linkMensaje" onclick="window.clicked=true"> Aviso {i}
                <div><small class="fecPublica">18/12/2026 10:15</small>
                {'<i class="fa fa-paperclip"></i>' if i else ''}</div>
                <span class="label tag" style="background:#ffcc00">Cobranza</span>
                <span class="label tag" style="background:#39baff"> Fraccionamiento </span>
                </a></li>"""
                for i in range(25))
            html = (f'<ul id="listaMensajes">{rows}</ul>'
                    '<button class="nextCorreo" onclick="window.clicked=true">></button>')
            page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=(
                '<iframe id="iframeApplication" src="/lista"></iframe>'
                if route.request.url.endswith("/") else html)))
            page.goto("https://e-menu.sunat.gob.pe/")
            provider = Sunat()
            provider.timeout = 3000
            opts = Options(True, {})
            with self.assertRaisesRegex(PortalError, "paginacion_sol_sin_verificar"):
                provider.scan(page, dict(ruc=RUC, pdf=1), opts)
            self.assertEqual(len(opts.rows), 25)
            self.assertEqual(opts.rows[1]["subject"], "Aviso 1")
            self.assertEqual(opts.rows[1].get("etiquetas"),
                             {"COBRANZA": "#ffcc00", "FRACCIONAMIENTO": "#39baff"})
            self.assertEqual(opts.rows[1]["code"], "msg1")
            self.assertEqual(opts.rows[1]["date"].hour, 10)
            self.assertEqual(opts.rows[1]["status"], "leido")
            self.assertEqual(opts.rows[0]["status"], "no_leido")
            self.assertFalse(opts.rows[0]["attached"])
            self.assertTrue(opts.rows[1]["attached"])
            self.assertFalse(page.frames[1].evaluate("window.clicked"))
            page.frames[1].evaluate("""() => {
                const list = document.querySelector('#listaMensajes');
                const template = list.firstElementChild.cloneNode(true);
                const bar = document.createElement('div');
                const range = document.createElement('span');
                range.id = 'page-range';
                const next = document.querySelector('.nextCorreo');
                document.body.prepend(bar);
                bar.append(range, next);
                let start = 1;
                function render() {
                    const end = Math.min(start + 24, 79);
                    range.textContent = start + '-' + end + ' de 79';
                    list.replaceChildren();
                    for (let i = start; i <= end; i++) {
                        const li = template.cloneNode(true);
                        li.id = 'msg' + i;
                        li.querySelector('a').firstChild.textContent = 'Aviso ' + i;
                        list.append(li);
                    }
                }
                next.onclick = () => { start += 25; render(); };
                render();
            }""")
            opts = Options(True, {})
            with patch.dict(os.environ, SUNAT_ALLOW_AUTO_PREVIEW="False"):
                limited = Options(True, {})
                with self.assertRaisesRegex(PortalError, "paginacion_sol_pausada"):
                    provider.scan(page, dict(ruc=RUC, pdf=1), limited)
                self.assertEqual(len(limited.rows), 25)
                self.assertEqual(page.frames[1].locator("#page-range").inner_text(), "1-25 de 79")
            with patch("src.scraper.base_provider.pause"), patch.dict(os.environ, SUNAT_ALLOW_AUTO_PREVIEW="True"):
                provider.scan(page, dict(ruc=RUC, pdf=1), opts)
            self.assertEqual([r["code"] for r in opts.rows], [f"msg{i}" for i in range(1, 80)])
            frame = page.frames[1]
            self.assertEqual(frame.locator("li").count(), 4)
            self.assertTrue(frame.locator(".nextCorreo").is_enabled())
            self.assertIsNone(provider.list_next(frame, 79))
            surplus = Options(True, {})
            self.assertIsNone(provider.list_next(frame, 80, surplus, "mensajes"))
            self.assertIn("80 códigos", surplus.warnings[0])
            frame.locator(".nextCorreo").evaluate("button => button.disabled = true")
            self.assertIsNone(provider.list_next(frame, 79))
            diferencia = Options(True, {})
            self.assertIsNone(provider.list_next(frame, 4, diferencia, "mensajes"))
            self.assertIn("4 códigos", diferencia.warnings[0])
            frame.locator('#page-range').evaluate("node => node.textContent = '5-4 de 4'")
            with self.assertRaisesRegex(PortalError, 'contador_sol_invalido'):
                provider.list_next(frame, 4)
            frame.locator('#page-range').evaluate("node => node.textContent = '1-4 de 4'")
            frame.evaluate("""() => {
                const list = document.querySelector('#listaMensajes');
                const first = list.firstElementChild;
                first.classList.add('selected');
                list.append(first.cloneNode(true));
                document.querySelector('#page-range').textContent = '1-4 de 4';
            }""")
            opts = Options(True, {})
            provider.scan(page, dict(ruc=RUC, pdf=1), opts)
            self.assertEqual(len(opts.rows), 4)
            self.assertIsNone(opts.rows[0]["status"])
            self.assertFalse(page.frames[1].evaluate("window.clicked"))
            browser.close()

    def test_sunafil_orientaciones_recorre_cinco_paginas_y_conserva_avance_si_se_repite(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            proveedor = SunafilResumen()
            proveedor.timeout = 1400
            tabla = page.locator('table')
            for repetida in (False, True):
                with self.subTest(repetida=repetida):
                    page.set_content('''
                        <div class="dataTables_wrapper">
                            <table><thead><tr><th>Asunto</th><th>Fecha de Depósito</th></tr></thead>
                                <tbody></tbody></table>
                            <div class="dataTables_info"></div>
                            <ul class="pagination"><li class="next"><a href="#">Siguiente</a></li></ul>
                        </div>
                        <script>(() => {
                            let pagina = 0;
                            window.clics = 0;
                            const dibujarFilas = () => {
                                const filas = Array.from({length: 10}, (_, i) => pagina * 10 + i + 1);
                                document.querySelector('tbody').innerHTML = filas.map(id =>
                                    '<tr data-id="' + id + '"><td>Orientación ' + id + '</td><td>01/02/2026</td></tr>'
                                ).join('');
                            };
                            const mostrarRango = () => {
                                document.querySelector('.dataTables_info').textContent =
                                    'Mostrando registros del ' + (pagina * 10 + 1) + ' al ' + ((pagina + 1) * 10)
                                    + ' de un total de 50 registros';
                                document.querySelector('li.next').classList.toggle('disabled', pagina === 4);
                            };
                            dibujarFilas();
                            mostrarRango();
                            document.querySelector('li.next a').onclick = event => {
                                event.preventDefault();
                                window.clics++;
                                pagina++;
                                mostrarRango();
                                if (!window.repetir) setTimeout(dibujarFilas, 250);
                            };
                        })();</script>''')
                    page.evaluate('valor => { window.repetir = valor; }', repetida)
                    opciones = Options(False, {})
                    if repetida:
                        with self.assertRaisesRegex(PortalError, '^paginacion_no_confirmada$'):
                            proveedor.recorrer_orientaciones(page.main_frame, tabla, opciones)
                    else:
                        proveedor.recorrer_orientaciones(page.main_frame, tabla, opciones)
                    self.assertEqual(page.evaluate('window.clics'), 1 if repetida else 4)
                    self.assertEqual([r['code'] for r in opciones.rows],
                                     [f'orientacion:{i}' for i in range(1, 11 if repetida else 51)])
            browser.close()

    @patch.dict(os.environ, MASTER_KEY="A"*43+"=")
    def test_crypto(self):
        token = encrypt("Prueba ñ", RUC)
        self.assertEqual(decrypt(token, RUC), "Prueba ñ")
        with self.assertRaises(Exception):
            decrypt(token, "20123456780")

    @patch("src.scraper.base_provider.pause")
    def test_inbox(self, pause):
        with sync_playwright() as pw, TemporaryDirectory() as folder, patch(
                "src.scraper.base_provider.ROOT", Path(folder)):
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=(
                '<iframe src="/lista"></iframe>' if route.request.url.endswith("/") else
                """<table><thead><tr><th>Asunto</th><th>Fecha</th></tr></thead>
                <tbody><tr data-id="123" onclick="window.clicked=true">
                <td>Mensaje</td><td>01/02/2026</td>
                <td><a download="a.pdf" href="data:application/pdf,%25PDF-1.4">PDF</a></td>
                </tr></tbody></table>""")))
            page.goto("https://casillaelectronica.sunafil.gob.pe/")
            for provider, dry, enabled, expected in [
                    (Sunafil(), False, 0, False), (Sunafil(), True, 1, False),
                    (Sunafil(), False, 1, True), (Sunat(), False, 1, True)]:
                provider.timeout = 3000
                opts = Options(dry, {})
                provider.scan(page, dict(ruc=RUC, pdf=enabled), opts)
                self.assertEqual(opts.rows[0]["date"].month, 2)
                self.assertEqual("sha" in opts.rows[0], expected)
                self.assertEqual(bool(page.frames[1].evaluate("window.clicked")), expected)
            browser.close()

    def test_sunafil_resumen_no_abre_filas_ni_paginas(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            nombres = ('Sunafil te Orienta', 'Notificaciones de Fiscalización', 'Notificaciones de Cobranza',
                       'Acciones Previas', 'Formalización', 'Seguridad y Salud en el Trabajo')
            menu = '<nav>' + ''.join(f'''<a onclick="location.href='/categoria/{i}'">
                                    <span>{nombre}</span><span class="badge">1</span></a>'''
                                     for i, nombre in enumerate(nombres)) + '</nav>'
            visitas = []
            ordenes = False
            cobranza = ''
            def simular(ruta):
                if ruta.request.url.endswith('/documentos'):
                    visitas.append('documentos')
                    html = ''
                elif '/categoria/' in ruta.request.url:
                    indice = int(ruta.request.url.rsplit('/', 1)[1])
                    visitas.append(indice)
                    titulo = 'Orientaciones' if indice == 0 else nombres[indice]
                    html = f'''
                        {menu}<h1>Listado de {titulo}</h1>
                        <table><thead><tr><th>Categoría</th><th>Fecha de Depósito</th><th>Asunto</th>
                            <th>Estado</th><th>Opción</th></tr></thead>
                        <tbody><tr data-id="123" onclick="window.abrio=true">
                            <td>Orientación</td><td>01/02/2026 09:30</td><td>Prueba</td><td>NO LEÍDO</td>
                            <td><a download="a.pdf" href="/archivo">PDF</a></td></tr></tbody></table>
                        <button aria-label="Siguiente" onclick="window.abrio=true">Siguiente</button>'''
                    if indice == 1:
                        cuerpo = ('<td>001</td><td>Lima</td><td>Pendiente</td>'
                                  '<td><a href="/documentos">Ver</a></td>' if ordenes else
                                  '<td colspan="4">Ningún dato disponible en esta tabla</td>')
                        html = f'''{menu}<h1>Listado de Notificaciones</h1>
                            <table><thead><tr><th>Orden de Inspección</th><th>Intendencia</th>
                            <th>Estado</th><th>Ver Documentos</th></tr></thead>
                            <tbody><tr>{cuerpo}</tr></tbody></table>'''
                    elif indice == 2:
                        html = f'''{menu}<h1>Listado de Cobranza Ordinaria</h1>
                            <table><thead><tr><th>Expediente</th><th>Estado</th></tr></thead>
                            <tbody><tr><td colspan="2">{cobranza}</td></tr></tbody></table>'''
                    elif indice == 3:
                        html = f'''{menu}<h1>Listado de Acciones Previas</h1>
                            <table><thead><tr><th>Tipo de Requerimiento</th><th>Registro</th>
                            <th>Fecha de Depósito</th><th>Fecha Acuse de Recibo</th><th>Fecha de Notificación</th>
                            <th>Ver Documento</th></tr></thead>
                            <tbody><tr><td>Carta<br>de prueba</td><td>REG-001<br>DEMO</td>
                            <td>02/02/2026<br>10:20<br>Efectos del Depósito:<br>03/02/2026</td>
                            <td>03/02/2026<br>17:45</td><td>04/02/2026</td>
                            <td><a href="/documentos">Ver</a></td></tr></tbody></table>'''
                else:
                    html = '''
                        <div class="modal"><h2>Notificaciones</h2>
                            <button class="close" onclick="this.parentElement.remove(); document.querySelector('nav').hidden=false">×</button>
                            <table><thead><tr><th>Descripción</th><th>Cantidad</th></tr></thead>
                            <tbody><tr><td>Orientaciones</td><td>1</td></tr></tbody></table>
                        </div>''' + menu.replace('<nav>', '<nav hidden>', 1)
                ruta.fulfill(content_type='text/html; charset=utf-8', body=html)
            page.route('**/*', simular)
            proveedor = SunafilResumen()
            proveedor.timeout = 3000
            for ordenes, cobranza, motivo in (
                    (False, 'Ningún dato disponible en esta tabla', 'sunafil_paginacion_pendiente'),
                    (True, 'Ningún dato disponible en esta tabla',
                     'sunafil_categorias_pendientes:fiscalizacion:ordenes_requieren_revision'),
                    (False, 'Cargando…', 'sunafil_categorias_pendientes:cobranza:listado_no_confirmado')):
                with self.subTest(ordenes=ordenes, cobranza=cobranza):
                    visitas.clear()
                    page.goto('https://casillaelectronica.sunafil.gob.pe/si.inbox/Login/SUNAT')
                    opciones = Options(False, {})
                    with self.assertRaisesRegex(PortalError, f'^{motivo}$'):
                        proveedor.scan_all(page, dict(ruc=RUC, pdf=1), opciones)
                    self.assertEqual(opciones.rows[0]['subject'], 'Prueba')
                    self.assertEqual(opciones.rows[0]['raw'], '01/02/2026 09:30')
                    self.assertEqual(visitas, [0, 1, 2, 3, 4, 5])
                    self.assertEqual([r['code'] for r in opciones.rows],
                                     ['orientacion:123', 'previas:REG-001 DEMO', 'formalizacion:123', 'seguridad:123'])
                    accion = opciones.rows[1]
                    self.assertEqual(accion['subject'], 'Carta de prueba · REG-001 DEMO')
                    self.assertEqual(accion['raw'], '02/02/2026 10:20')
                    self.assertEqual(accion['date'].isoformat(), '2026-02-02T10:20:00')
                    self.assertEqual(accion['sunafil_datos'],
                                     {'efectos': '03/02/2026', 'acuse': '03/02/2026 17:45', 'notificacion': '04/02/2026'})
                    self.assertFalse(accion['attached'])
                    self.assertFalse(page.evaluate('Boolean(window.abrio)'))
                    self.assertNotIn('path', opciones.rows[0])
            browser.close()
