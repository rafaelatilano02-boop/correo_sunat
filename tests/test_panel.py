from contextlib import nullcontext
from datetime import datetime
import os
from unittest import TestCase, skipUnless
from unittest.mock import patch
from playwright.sync_api import sync_playwright
from src.database import db
from src.scraper.base_provider import Options, PortalError
from src.scraper.providers.sunat_buzon import Sunat
from src.security.crypto import decrypt
import panel

class PanelTest(TestCase):
    @patch("src.scraper.base_provider.pause")
    def test_menu_normal_reintenta_solo_si_no_hubo_solicitud(self, pause):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for con_solicitud in (False, True):
                with self.subTest(con_solicitud=con_solicitud):
                    page = browser.new_page()
                    accion = "fetch('/carga')" if con_solicitud else ""
                    html = f"""<a id="aOpcionBuzon" href="#" onclick="
                        window.clics = (window.clics || 0) + 1;
                        if (clics === 1) {{ {accion}; }}
                        else {{ document.body.innerHTML = '<ul id=listaMensajes>Sin registros</ul>'; }}
                        return false;">Buzón Electrónico</a>"""
                    page.route('**/*', lambda r: r.fulfill(content_type='text/html', body=html))
                    page.goto('https://e-menu.sunat.gob.pe/')
                    sol = Sunat()
                    sol.timeout = 700
                    sol.espera_menu_estable = .25
                    sol.estabilizar_menu_normal = True
                    if con_solicitud:
                        with self.assertRaisesRegex(PortalError, 'buzon_no_cargado:datos_sin_iframe'):
                            sol.find(page)
                    else:
                        self.assertIsNone(sol.find(page)[1])
                    self.assertEqual(page.evaluate('window.clics'), 1 if con_solicitud else 2)
                    page.close()
            browser.close()

    @patch("src.scraper.base_provider.pause")
    def test_abre_buzon_visible_despues_de_una_copia_oculta(self, pause):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.route("**/*", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body="""
                <a id="aOpcionBuzon" href="#" hidden onclick="window.oculto = true">Buzón Electrónico</a>
                <button onclick="window.aperturas = (window.aperturas || 0) + 1;
                    document.getElementById('buzon').innerHTML =
                      '<ul id=listaMensajes><li><a class=linkMensaje>Prueba</a></li></ul>'">
                    Buzón Electrónico
                </button>
                <div id="buzon"></div>"""))
            page.goto("https://e-menu.sunat.gob.pe/")
            sol = Sunat()
            sol.timeout = 800
            _, lista = sol.find(page)
            self.assertEqual(lista.inner_text(), "Prueba")
            self.assertEqual(page.evaluate("window.aperturas"), 1)
            self.assertIsNone(page.evaluate("window.oculto"))
            browser.close()

    def test_espera_asistida_encuentra_menu_en_marco(self):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            def simular(route):
                html = ('<a id="aOpcionBuzon">Buzón Electrónico</a>'
                        if route.request.url.endswith('/menu')
                        else '<iframe src="/menu"></iframe>')
                route.fulfill(content_type='text/html', body=html)
            page.route('**/*', simular)
            page.goto('https://e-menu.sunat.gob.pe/')
            self.assertEqual(page.locator('#aOpcionBuzon').count(), 0)
            Sunat().esperar_menu_asistido(page)
            self.assertEqual(page.frame_locator('iframe').locator('#aOpcionBuzon').count(), 1)
            browser.close()

    @patch("src.scraper.base_provider.pause")
    def test_asistida_espera_avisos_encadenados_antes_de_abrir(self, pause):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.route("**/*", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body="""
                <button id="lnkBuzon" onclick="window.aperturaConAvisos = !window.avisosResueltos;
                    document.getElementById('buzon').innerHTML = '<ul id=listaMensajes><li>Prueba</li></ul>'">
                    Buzón Electrónico
                </button>
                <div id="buzon"></div>
                <div id="aviso" class="modal" hidden><button id="accion">Continuar</button></div>
                <script>
                    const aviso = document.getElementById('aviso');
                    const accion = document.getElementById('accion');
                    setTimeout(() => aviso.hidden = false, 300);
                    accion.onclick = () => {
                        aviso.hidden = true;
                        setTimeout(() => {
                            accion.textContent = 'Continuar sin verificar';
                            aviso.hidden = false;
                            accion.onclick = () => {
                                aviso.hidden = true;
                                window.avisosResueltos = true;
                            };
                        }, 130);
                    };
                </script>"""))
            page.goto("https://e-menu.sunat.gob.pe/")
            # Representa al usuario haciendo sus dos elecciones en el visor.
            page.evaluate("""() => {
                setTimeout(() => document.getElementById('accion').click(), 850);
                setTimeout(() => document.getElementById('accion').click(), 1450);
            }""")
            sol = Sunat()
            sol.timeout = 2000
            sol.espera_menu_estable = 0.7
            sol.esperar_menu_asistido(page)
            self.assertEqual(sol.find(page)[1].inner_text(), "Prueba")
            self.assertFalse(page.evaluate("window.aperturaConAvisos"))
            browser.close()

    @patch("src.scraper.base_provider.pause")
    def test_asistida_elige_opcion_oficial_si_aparece(self, pause):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            def simular(route):
                if route.request.url.endswith("/proceso-seguridad"):
                    html = """<button onclick="location.href='/menu'">Continuar sin código</button>"""
                else:
                    html = '<ul id="listaMensajes"><li>Prueba</li></ul>'
                route.fulfill(content_type="text/html; charset=utf-8", body=html)
            page.route("**/*", simular)
            page.goto("https://api-seguridad.sunat.gob.pe/oauth2/proceso-seguridad")
            sol = Sunat()
            sol.timeout = 1000
            sol.espera_asistida = 2
            sol.esperar_menu_asistido(page)
            self.assertEqual(sol.find(page)[1].inner_text(), "Prueba")
            browser.close()

    def test_asistida_deja_un_codigo_visible_al_usuario(self):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.route("**/*", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body="""
                <input autocomplete="one-time-code">
                <button onclick="window.pulsado=true">Continuar sin código</button>
                """))
            page.goto("https://api-seguridad.sunat.gob.pe/oauth2/proceso-seguridad")
            sol = Sunat()
            sol.espera_asistida = .5
            with self.assertRaisesRegex(PortalError, "^verificacion_pendiente$"):
                sol.esperar_menu_asistido(page)
            self.assertIsNone(page.evaluate("window.pulsado"))
            browser.close()

    @patch("src.scraper.base_provider.pause")
    def test_fallo_de_carga_del_buzon_clasifica_eventos_sin_datos(self, pause):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for modo, esperado in (("reset", "solicitud_reset"),
                                   ("error", "solicitud_http_5xx"),
                                   ("respuesta", "datos_sin_iframe"),
                                   ("documento", "pantalla_sin_controles"),
                                   ("aviso", "pantalla_aviso"),
                                   ("marco", "otro_iframe")):
                with self.subTest(modo=modo):
                    page = browser.new_page()
                    sol = Sunat()
                    sol.timeout = 700
                    def simular(route):
                        if route.request.url.endswith('/carga'):
                            if modo == 'reset':
                                route.abort('connectionreset')
                            else:
                                body = {
                                    'acceso': '<input id="txtRuc">',
                                    'aviso': '<div role="alert"></div>',
                                    'marco': '<iframe id="otro"></iframe>',
                                }.get(modo, '<p>Sin marco</p>')
                                route.fulfill(status=503 if modo == 'error' else 200,
                                              content_type='text/html', body=body)
                        else:
                            action = "location.href='/carga'" if modo in {'documento','acceso','aviso','marco'} else "fetch('/carga')"
                            route.fulfill(content_type='text/html',
                                          body=f'<a id="aOpcionBuzon" onclick="{action}">Buzón</a>')
                    page.route('**/*', simular)
                    page.goto('https://e-menu.sunat.gob.pe/')
                    with self.assertRaises(PortalError) as error:
                        sol.find(page)
                    self.assertEqual(str(error.exception), 'buzon_no_cargado:' + esperado)
                    page.close()
            browser.close()

    def test_seguridad_sol_distingue_red_marco_y_verificacion(self):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for caso, codigo in [
                ("marco", "listado_no_confirmado:seguridad_marco"),
                ("reset", "listado_no_confirmado:seguridad_reset"),
                ("403", "listado_no_confirmado:seguridad_http_4xx"),
                ("503", "listado_no_confirmado:seguridad_http_5xx"),
                ("opcion", "listado_no_confirmado:seguridad_tras_opcion"),
                ("otp", "validacion_adicional"),
            ]:
                with self.subTest(caso=caso):
                    page = browser.new_page()
                    sol = Sunat()
                    sol.timeout = 650
                    sol.observar_acceso(page)
                    def simular(route):
                        if route.request.url.endswith("/consulta"):
                            if caso == "reset":
                                return route.abort("connectionreset")
                            return route.fulfill(status=int(caso), body="privado")
                        html = {
                            "marco": '<iframe src="https://api-seguridad.sunat.gob.pe/marco"></iframe>',
                            "otp": '<input autocomplete="one-time-code">',
                            "opcion": '<button>Continuar sin código</button>',
                        }.get(caso, '<script>fetch("/consulta")</script>')
                        if route.request.url.endswith("/marco"):
                            html = "<p>Marco</p>"
                        route.fulfill(content_type="text/html; charset=utf-8", body=html)
                    page.route("**/*", simular)
                    host = "e-menu" if caso == "marco" else "api-seguridad"
                    path = "oauth2/proceso-seguridad" if caso == "opcion" else ""
                    page.goto(f"https://{host}.sunat.gob.pe/{path}")
                    with self.assertRaises(PortalError) as error:
                        sol.find(page)
                    self.assertEqual(str(error.exception), codigo)
                    page.close()
            browser.close()

    @patch("src.scraper.base_provider.pause")
    def test_menu_lento_espera_listado_y_clasifica_iframe_sin_lista(self, pause):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            sol = Sunat()
            sol.timeout = 500
            page.route("**/*", lambda r: r.fulfill(content_type="text/html", body='''
                <a id="aOpcionBuzon" onclick="setTimeout(() =>
                    document.body.innerHTML='<ul id=listaMensajes><li id=m1><a class=linkMensaje>Prueba</a></li></ul>', 650)">Buzón</a>'''))
            page.goto("https://e-menu.sunat.gob.pe/")
            self.assertEqual(sol.find(page)[1].locator('li').count(), 1)
            page.close()
            page = browser.new_page()
            page.route("**/*", lambda r: r.fulfill(content_type="text/html", body='''
                <a id="aOpcionBuzon" onclick="document.body.innerHTML='<iframe id=iframeApplication></iframe>'">Buzón</a>'''))
            page.goto("https://e-menu.sunat.gob.pe/")
            with self.assertRaisesRegex(PortalError, 'buzon_no_cargado:iframe_sin_lista'):
                sol.find(page)
            browser.close()

    def test_find_identifica_pantalla_sol_sin_leer_contenido(self):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            sol = Sunat()
            sol.timeout = 500
            page.route("**/*", lambda r: r.fulfill(content_type="text/html", body="<div>Pantalla sin controles</div>"))
            for host, codigo in (("api-seguridad.sunat.gob.pe", "seguridad"),
                                 ("e-menu.sunat.gob.pe", "menu")):
                page.goto(f"https://{host}/")
                with self.assertRaisesRegex(PortalError, f"listado_no_confirmado:{codigo}"):
                    sol.find(page)
            browser.close()

    def test_find_distinguishes_expired_session_from_unloaded_inbox(self):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            sol = Sunat()
            sol.timeout = 500
            page.route("**/*", lambda r: r.fulfill(content_type="text/html; charset=utf-8",
                                                    body='<input id="txtRuc">'))
            page.goto("https://e-menu.sunat.gob.pe/")
            with self.assertRaisesRegex(PortalError, "sesion_sol_no_iniciada"):
                sol.find(page)
            page.unroute_all()
            page.route("**/*", lambda r: r.fulfill(content_type="text/html; charset=utf-8",
                                                    body='<a id="aOpcionBuzon">Buzón</a>'))
            page.goto("https://e-menu.sunat.gob.pe/")
            with self.assertRaisesRegex(PortalError, "buzon_no_cargado"):
                sol.find(page)
            browser.close()

    @patch("src.scraper.base_provider.pause")
    def test_optional_sunat_prompts(self, pause):
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            steps = {
                "/oauth2/proceso-seguridad": """<button onclick="location.href='/contacto'">Continuar sin código</button>""",
                "/contacto": """<h1>VALIDA TUS DATOS DE CONTACTO</h1>
                    <div><h2>Informativo</h2><button onclick="this.parentNode.remove();
                    document.querySelector('#skip').disabled=false">Finalizar</button></div>
                    <button id="skip" disabled onclick="location.href='/inbox'">Continuar sin confirmar</button>""",
                "/inbox": '<ul id="listaMensajes"><li>Listado</li></ul>',
            }
            from urllib.parse import urlsplit
            page.route("**/*", lambda r:r.fulfill(content_type="text/html; charset=utf-8",
                                                  body=steps.get(urlsplit(r.request.url).path,"")))
            page.goto("https://api-seguridad.sunat.gob.pe/oauth2/proceso-seguridad")
            sol = Sunat()
            sol.timeout = 7000
            self.assertEqual(sol.find(page)[1].inner_text(), "Listado")
            browser.close()

    def test_folders(self):
        with sync_playwright() as p, patch("src.scraper.providers.sunat_buzon.pause"):
            b = p.chromium.launch()
            page = b.new_page()
            html = """<a id="aListNoti" class="selectedFolder">Notificaciones</a><a id="aListMen" class="link-carpeta" onclick="aListNoti.className=''; this.classList.add('selectedFolder');
            document.querySelector('.linkMensaje').innerText='Mensaje'"> Buzón Mensajes ( 1 ) </a>
            <div>1-1 de 1<button class="nextCorreo" hidden>></button></div>
            <ul id="listaMensajes"><li id="m1"><input type="hidden" id="idLeido" value="1">
            <a class="linkMensaje">Notificación</a><small class="fecPublica">01/01/2026</small></li></ul>"""
            page.route("**/*", lambda r:r.fulfill(content_type="text/html; charset=utf-8",body=html))
            page.goto("https://e-menu.sunat.gob.pe/")
            sol = Sunat()
            sol.timeout = 3000
            opts = Options(True, {})
            with patch.dict(os.environ, SUNAT_ALLOW_AUTO_PREVIEW="True"):
                sol.scan_all(page, {"pdf":0}, opts)
            self.assertEqual([(r["tipo_bandeja"],r["code"],r["subject"]) for r in opts.rows],
                             [("notificaciones","m1","Notificación"),("mensajes","m1","Mensaje")])
            b.close()

    @skipUnless(os.getenv("TEST_LOCAL_DB")=="1", "requiere MariaDB local de prueba")
    def test_database(self):
        import secrets
        ruc = "00" + str(secrets.randbelow(10**9)).zfill(9)
        with db.cursor() as cur, patch.object(db,"cursor",side_effect=lambda:nullcontext(cur)), patch.dict(
                panel.app.config, SERVER_NAME="127.0.0.1"):
            try:
                self.assertFalse(db.account("sunat",ruc))
                client = panel.app.test_client()
                self.assertEqual(client.get("/").status_code,403)
                with client.session_transaction() as session:
                    session["csrf"]="test"
                self.assertEqual(client.post("/clientes",data={}).status_code,403)
                data = dict(csrf="test",ruc=ruc,nombre="Demo",usuario="SOL",clave="Prueba123")
                self.assertEqual(client.post("/clientes",data=data).status_code,302)
                account = db.account("sunat",ruc)
                self.assertEqual(decrypt(account["clave_sol_enc"],ruc),data["clave"])
                self.assertEqual(account["pdf"],0)
                rows = [dict(tipo_bandeja=f,code="42",subject="Aviso",date=None,raw=None,
                             status="leido",attached=False) for f in panel.folders]
                def save():
                    return db.finish("sunat",ruc,datetime.now(),"ok",None,rows)
                self.assertEqual(save(),2)
                self.assertEqual(len(db.known("sunat",ruc)),2)
                cur.execute("SELECT id,visto_por_humano,notificado_usuario FROM notificaciones WHERE ruc=%s ORDER BY id",(ruc,))
                a,b = cur.fetchall()
                self.assertEqual(a["visto_por_humano"]+b["visto_por_humano"]+a["notificado_usuario"],0)
                resp = client.post("/leido/"+str(a["id"]),data=dict(csrf="test",ruc=ruc,bandeja="notificaciones"))
                self.assertEqual(resp.status_code,302)
                result = client.post("/leido/"+str(a["id"]),data=dict(csrf="test",ruc=ruc,bandeja="notificaciones"),
                                     headers={"Accept":"application/json"})
                self.assertEqual(result.get_json(), {"pending":0, "client_pending":1})
                rows[0]["status"]="no_leido"
                self.assertEqual(save(),0)
                cur.execute("SELECT visto_por_humano FROM notificaciones WHERE ruc=%s ORDER BY id",(ruc,))
                self.assertEqual([r["visto_por_humano"] for r in cur.fetchall()],[1,0])
                rows[1]["code"]="43"
                self.assertEqual(save(),1)
                resp = client.get("/?ruc="+ruc+"&bandeja=mensajes")
                self.assertEqual(resp.status_code,200)
                self.assertIn(b"2 sin leer",resp.data)
                self.assertNotIn(b"Prueba123",resp.data)
            finally:
                cur.connection.rollback()
