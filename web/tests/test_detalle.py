import unittest
import tempfile
import traceback
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from playwright.sync_api import Error, sync_playwright
from web.detalle import extraer, importar, PortalError
from web import sunat_local


class Detalle(unittest.TestCase):
    def test_cuerpo_directo_confirmado_por_codigo(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            html = '''<ul><li id="m2"><a class="linkMensaje" onclick="
                this.parentNode.className='selected';
                const cuerpo = document.getElementById('contenedorMensaje');
                cuerpo.textContent='Contenido ajeno';
                setTimeout(() => {
                    document.getElementById('idCodigoDetalle').value='m2';
                    cuerpo.textContent='Contenido nuevo';
                }, 1100);
                ">Dos</a></li></ul>
                <input type="hidden" id="idCodigoDetalle" value="m1">
                <ul id="listArchivosAdjuntos"><li><a href="/archivo.pdf">Adjunto</a></li></ul>
                <div id="contenedorMensaje" class="contentDiv">Contenido anterior</div>'''
            def responder(route):
                if route.request.url.endswith('/archivo.pdf'):
                    return route.fulfill(body=b'%PDF-1.4\n%%EOF', content_type='application/pdf',
                        headers={'Content-Disposition': 'attachment; filename="archivo.pdf"'})
                route.fulfill(content_type='text/html', body=html)
            page.route('**/*', responder)
            page.goto('https://e-menu.sunat.gob.pe/')
            text, files, partial = extraer(page.main_frame, page.locator('#m2'),
                dict(code='m2', attached=True))
            self.assertEqual(text, 'Contenido nuevo')
            self.assertEqual([(archivo[0], archivo[4]) for archivo in files], [('archivo.pdf', 'adjunto')])
            self.assertFalse(partial)
            browser.close()

    def test_fallo_al_consultar_iframe_no_se_confunde_con_iframe_ausente(self):
        frame, row = Mock(), Mock()
        frame.url = 'https://e-menu.sunat.gob.pe/buzon'
        frame.locator.return_value.count.side_effect = Error('Execution context was destroyed')
        row.get_attribute.return_value = 'm2'
        row.evaluate.return_value = True
        with patch('web.detalle.time.monotonic', side_effect=[0, 0, 16]), \
             patch('web.detalle.time.sleep'):
            with self.assertRaisesRegex(PortalError, 'consulta_iframe_fallida') as fallo:
                extraer(frame, row, dict(code='m2', attached=False))
        self.assertIsInstance(fallo.exception.__cause__, Error)

    def test_fallo_del_correo_objetivo_detiene_el_barrido(self):
        class Proveedor:
            continuo = False

            def fetch_notifications(self, user, opts):
                opts.on_row(None, None, {'tipo_bandeja': 'mensajes', 'code': 'm2'})
                self.continuo = True

        proveedor = Proveedor()
        with patch('web.detalle.extraer', side_effect=PortalError('detalle_no_confirmado:documento_anterior')):
            with self.assertRaisesRegex(PortalError, 'documento_anterior'):
                importar(proveedor, {}, SimpleNamespace(on_row=None), ('mensajes', 'm2'))
        self.assertFalse(proveedor.continuo)

    def test_cuerpo_cambia_sin_navegar_el_iframe(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            html = '''<li id="m2"><a class="linkMensaje" onclick="
                this.parentNode.className='selected';
                const cuerpo = document.getElementById('contenedorMensaje').contentDocument.body;
                cuerpo.textContent='Cargando...';
                setTimeout(() => cuerpo.textContent='Contenido nuevo', 1100);
                ">Dos</a></li><iframe id="contenedorMensaje" src="/anterior"></iframe>'''
            page.route('**/*', lambda route: route.fulfill(content_type='text/html',
                body=html if route.request.url.endswith('.pe/') else 'Contenido anterior'))
            page.goto('https://e-menu.sunat.gob.pe/')
            text, files, partial = extraer(page.main_frame, page.locator('#m2'),
                dict(code='m2', attached=False))
            self.assertEqual(text, 'Contenido nuevo')
            self.assertEqual(files, [])
            self.assertFalse(partial)
            browser.close()

    def test_diagnostico_privado_no_guarda_mensaje_de_excepcion(self):
        with tempfile.TemporaryDirectory() as temporal, patch.object(sunat_local, 'ROOT', Path(temporal)):
            try:
                raise RuntimeError('https://ejemplo.invalid/sesion?clave=secreto')
            except RuntimeError as exc:
                sunat_local.registrar_fallo_detalle(exc)
            registro = (Path(temporal) / 'web/storage/logs/detalle_worker.log').read_text()
            self.assertIn('RuntimeError@test_detalle.py:', registro)
            self.assertNotIn('secreto', registro)
            self.assertNotIn('https://', registro)
            self.assertEqual(sunat_local.codigo_portal_seguro(
                'notificaciones:detalle_no_confirmado:documento_anterior,mensajes:claveprivada'),
                'notificaciones:detalle_no_confirmado:documento_anterior')
            self.assertEqual(sunat_local.codigo_portal_seguro('listado_no_confirmado:seguridad'),
                             'listado_no_confirmado:seguridad')
            for etapa in ('seguridad_marco', 'seguridad_reset', 'seguridad_http_4xx',
                          'seguridad_http_5xx', 'seguridad_tras_opcion'):
                codigo = 'listado_no_confirmado:' + etapa
                self.assertEqual(sunat_local.codigo_portal_seguro(codigo), codigo)
            self.assertEqual(sunat_local.codigo_portal_seguro('listado_no_confirmado:seguridad_privado'), '')
            for codigo in ('formulario_sol_incompleto', 'retorno_sol_incompleto', 'sesion_sol_no_iniciada'):
                self.assertEqual(sunat_local.codigo_portal_seguro(codigo), codigo)
                self.assertEqual(sunat_local.codigo_portal_seguro(codigo + ':privado'), '')
            self.assertEqual(sunat_local.codigo_portal_seguro('buzon_no_cargado:iframe_sin_lista'),
                             'buzon_no_cargado:iframe_sin_lista')
            self.assertEqual(sunat_local.error_playwright_seguro(
                'Execution context was destroyed; https://ejemplo.invalid/?clave=secreto'),
                'contexto_destruido')
            self.assertEqual(sunat_local.error_playwright_seguro(
                'net::ERR_CONNECTION_RESET; https://ejemplo.invalid/?clave=secreto'),
                'conexion_reiniciada')
            try:
                raise RuntimeError('https://ejemplo.invalid/sesion?clave=secreto')
            except RuntimeError as exc:
                sunat_local.registrar_fallo_detalle(exc, 'navegador_worker.log')
            registro_navegador = (Path(temporal) / 'web/storage/logs/navegador_worker.log').read_text()
            self.assertIn('RuntimeError@test_detalle.py:', registro_navegador)
            self.assertNotIn('secreto', registro_navegador)
            self.assertNotIn('https://', registro_navegador)
            cuadros = [traceback.FrameSummary(str(Path(__file__).resolve()), 42, 'worker'),
                       traceback.FrameSummary('/opt/signum/.venv/lib/zones.py', 58, 'run')]
            with patch.object(sunat_local.traceback, 'extract_tb', return_value=cuadros):
                sunat_local.registrar_fallo_detalle(RuntimeError('secreto'), 'navegador_worker.log')
            ultima = (Path(temporal) / 'web/storage/logs/navegador_worker.log').read_text().splitlines()[-1]
            self.assertIn('RuntimeError@test_detalle.py:42', ultima)
            self.assertNotIn('zones.py', ultima)

    def test_adjunto_externo_y_enlace_de_descarga_en_el_cuerpo(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            html = """<ul><li id="m2" class="selected"><a class="linkMensaje">Dos</a></li></ul>
                <div id="divArchivosAdjuntos"><ul id="listArchivosAdjuntos">
                <li><a href="/archivo">Documento</a></li></ul></div>
                <iframe id="contenedorMensaje" src="/cuerpo"></iframe>"""
            def responder(route):
                path = route.request.url.split('.pe')[-1]
                if path in ('/archivo','/segundo'):
                    return route.fulfill(body=b'%PDF-1.4\n'+path.encode()+b'\n%%EOF',content_type='application/pdf',
                        headers={'Content-Disposition':f'attachment; filename="{path[1:]}.pdf"'})
                body = """<script>function descargarArchivo(){location.href='/segundo'}</script>
                    <p>Contenido con tildes aquí</p>Pulse <a href="javascript:descargarArchivo()"><b>aquí</b></a>
                    <a href="/archivo" title="Descargar copia">Copia</a>"""
                route.fulfill(content_type='text/html; charset=utf-8',body=html if path=='/' else body)
            page.route('**/*',responder)
            page.goto('https://e-menu.sunat.gob.pe/')
            text, files, partial = extraer(page.main_frame,page.locator('#m2'),dict(code='m2',attached=True))
            self.assertIn('Contenido',text)
            self.assertEqual([(f[0],f[4]) for f in files],[('archivo.pdf','adjunto'),('segundo.pdf','enlace')])
            self.assertEqual(files[1][5],[(text.encode().rindex('aquí'.encode()),len('aquí'.encode()))])
            self.assertEqual(len(files[0][5]),1)
            self.assertFalse(partial)
            browser.close()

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
