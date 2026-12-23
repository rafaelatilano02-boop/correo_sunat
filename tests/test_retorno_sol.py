"""El navegador solo recibe páginas locales simuladas, sin acceso a la red."""
from unittest import TestCase
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from src.scraper.base_provider import PortalError
from src.scraper.providers.sunat_buzon import Sunat


ENTRADA = "https://e-menu.sunat.gob.pe/cl-ti-itmenu/MenuInternet.htm"
ENTRADA_DIRECTA = "https://buzon.sunat.gob.pe/"
LOGIN_DIRECTO = "https://api-seguridad.sunat.gob.pe/demo/oauth2/loginMenuSol"
SEGURIDAD = "https://api-seguridad.sunat.gob.pe/"
BIENVENIDA = "<h1>Bienvenidos a SUNAT</h1>"
LISTA = '<ul id="listaMensajes"><li>Prueba</li></ul>'
FORMULARIO = """<form method="post" action="https://api-seguridad.sunat.gob.pe/">
    <input id="txtRuc"><input id="txtUsuario"><input id="txtContrasena" type="password">
    <button id="btnAceptar">Entrar</button></form>"""


class RetornoSol(TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch()
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.sol = Sunat()
        self.sol.timeout = 2000
        self.sol.espera_bienvenida = .4
        self.peticiones = []
        self.retorno = BIENVENIDA
        self.recuperacion = LISTA
        self.formulario = FORMULARIO
        self.page.context.route("**/*", self.responder)

    def responder(self, route):
        req = route.request
        if req.resource_type != "document":
            return route.abort()
        self.peticiones.append((req.method, req.url))
        if req.url == ENTRADA_DIRECTA:
            html = f'<a href="{LOGIN_DIRECTO}">Mi Buzón SOL</a>'
        elif req.url == LOGIN_DIRECTO:
            html = self.formulario
        elif req.url == ENTRADA:
            html = self.formulario if len(self.peticiones) == 1 else self.recuperacion
        elif req.url == SEGURIDAD:
            html = self.retorno
        else:
            return route.abort()
        route.fulfill(content_type="text/html; charset=utf-8", body=html)

    def ingresar(self):
        with patch("src.scraper.base_provider.decrypt", return_value="ficticia"), \
                patch("src.scraper.base_provider.pause"), \
                patch.dict("os.environ", SUNAT_LOGIN_URL=""):
            self.sol.login(self.page, dict(ruc="00000000000", usuario_sol="demo", clave_sol_enc="demo"))

    def test_recupera_menu_sin_repetir_envio(self):
        self.ingresar()
        self.assertEqual(self.sol.find(self.page)[1].inner_text(), "Prueba")
        self.assertEqual(self.peticiones, [("GET", ENTRADA), ("POST", SEGURIDAD), ("GET", ENTRADA)])

    def test_acceso_directo_confirma_listado_sin_abrir_menu(self):
        self.sol.acceso_directo = True
        self.retorno = LISTA
        self.ingresar()
        self.assertEqual(self.sol.find(self.page)[1].inner_text(), "Prueba")
        self.assertEqual(self.peticiones, [("GET", ENTRADA_DIRECTA), ("GET", LOGIN_DIRECTO), ("POST", SEGURIDAD)])

    def test_acceso_directo_no_vuelve_al_menu_ante_bienvenida(self):
        self.sol.acceso_directo = True
        self.ingresar()
        with self.assertRaisesRegex(PortalError, "^listado_no_confirmado:seguridad$"):
            self.sol.find(self.page)
        self.assertEqual(self.peticiones, [("GET", ENTRADA_DIRECTA), ("GET", LOGIN_DIRECTO), ("POST", SEGURIDAD)])

    def test_bienvenida_persistente_no_entra_en_bucle(self):
        # La segunda entrada vuelve a la raíz de seguridad.
        self.recuperacion = f'<script>location.replace("{SEGURIDAD}")</script>'
        self.ingresar()
        with self.assertRaisesRegex(PortalError, "^retorno_sol_incompleto$"):
            self.sol.find(self.page)
        self.assertEqual(len(self.peticiones), 4)

    def test_formulario_de_vuelta_no_recibe_credenciales(self):
        self.recuperacion = FORMULARIO
        self.ingresar()
        with self.assertRaisesRegex(PortalError, "^sesion_sol_no_iniciada$"):
            self.sol.find(self.page)
        self.assertEqual(self.page.locator("#txtUsuario").input_value(), "")
        self.assertEqual(len(self.peticiones), 3)

    def test_no_interrumpe_redireccion_tardia(self):
        self.retorno += f"<script>setTimeout(() => document.body.innerHTML = '{LISTA}', 250)</script>"
        self.ingresar()
        self.assertEqual(self.sol.find(self.page)[1].inner_text(), "Prueba")
        self.assertEqual(len(self.peticiones), 2)

    def test_no_interrumpe_verificacion(self):
        self.retorno += '<input autocomplete="one-time-code">'
        self.ingresar()
        with self.assertRaisesRegex(PortalError, "^validacion_adicional$"):
            self.sol.find(self.page)
        self.assertEqual(len(self.peticiones), 2)

    def test_no_navega_si_la_bienvenida_tiene_controles(self):
        self.retorno += '<button aria-label="Acción"></button>'
        self.ingresar()
        with self.assertRaisesRegex(PortalError, "^listado_no_confirmado:seguridad$"):
            self.sol.find(self.page)
        self.assertEqual(len(self.peticiones), 2)

    def test_no_envia_si_el_formulario_no_carga(self):
        self.sol.timeout = 600
        self.formulario += '<img src="/pendiente">'
        self.page.route("**/pendiente", lambda route: None)
        with self.assertRaisesRegex(PortalError, "^formulario_sol_incompleto$"):
            self.ingresar()
        self.assertEqual(self.peticiones, [("GET", ENTRADA)])
        self.assertEqual(self.page.locator("#txtUsuario").input_value(), "")

    def test_asistida_recupera_menu_sin_otro_envio(self):
        self.ingresar()
        self.sol.esperar_menu_asistido(self.page)
        self.assertEqual(self.sol.find(self.page)[1].inner_text(), "Prueba")
        self.assertEqual(len(self.peticiones), 3)

    def test_espera_carga_antes_de_rellenar(self):
        # La imagen mantiene el documento en estado interactive hasta su error.
        self.formulario += """<script>
            const img = new Image();
            img.src = '/pendiente';
            document.body.appendChild(img);
            txtRuc.oninput = () => document.body.dataset.estado = document.readyState;
            document.querySelector('form').onsubmit = e => e.preventDefault();
            setTimeout(() => img.src = '', 750);
        </script>"""
        self.page.route("**/pendiente", lambda route: None)
        self.ingresar()
        self.assertEqual(self.page.locator("body").get_attribute("data-estado"), "complete")
