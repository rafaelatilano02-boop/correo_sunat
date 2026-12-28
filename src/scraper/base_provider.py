import hashlib
import os
import random
import re
import time
from typing import Callable
from contextlib import suppress
from urllib.parse import urlsplit
from dataclasses import dataclass, field
from datetime import datetime
from playwright.sync_api import Page, Frame, Locator, Error, sync_playwright
from src.config import ROOT, URLS, flag, number, trusted, login_url
from src.database.db import Row
from src.security.crypto import decrypt

class PortalError(Exception):
    """Solo códigos constantes aptos para auditoría."""

@dataclass
class Options:
    dry_run: bool
    known: dict[tuple[str, str], str | None]
    rows: list[Row] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    assisted: bool = False
    on_row: Callable[[Frame, Locator, Row], None] | None = None
    progress: Callable[[str, int, int], None] | None = None
    visible: bool = False
    reintentar_menu: bool = False
    acceso_directo: bool = False

def pause() -> None:
    time.sleep(random.uniform(0.8, 2.2))

def parse_date(raw: str) -> datetime | None:
    for date in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        for hour in (" %H:%M:%S", " %H:%M", ""):
            with suppress(ValueError):
                return datetime.strptime(raw, date + hour)
    return None

def visible(frame: Frame, css: str) -> Locator | None:
    loc = frame.locator(css).first
    return loc if loc.is_visible() else None

def etiquetas_sol(row: Locator) -> dict[str, str]:
    # Los colores dependen de CSS y pueden cambiar entre categorías de SUNAT.
    labels = row.locator("span.tag:visible, .label.tag:visible").evaluate_all("""nodes =>
        nodes.map(n => [n.innerText, getComputedStyle(n).backgroundColor])""")
    result = {}
    for text, background in labels:
        name = " ".join(text.split()).upper()
        if not name or len(name) > 150:
            continue
        rgb = re.fullmatch(r"rgb\((\d+),\s*(\d+),\s*(\d+)\)", background)
        result[name] = "#%02x%02x%02x" % tuple(map(int, rgb.groups())) if rgb else "#64748b"
    return result


# Columnas por atributo, clase o cabecera, sin depender del orden.
def extract(row: Locator, headers: list[str], *, sol_list: bool = False) -> Row:
    def cell(names: str, pattern: str) -> str:
        loc = row.locator(names).first
        if not loc.count():
            for i, title in enumerate(headers):
                if re.search(pattern, title, re.I):
                    loc = row.locator("td").nth(i)
                    break
        return " ".join(loc.inner_text().split()) if loc.count() else ""

    if sol_list:
        # El enlace puede contener también la fecha y etiquetas anidadas.
        link = row.locator("a.linkMensaje").first
        if not link.count():
            raise PortalError("fila_sol_desconocida")
        text = link.evaluate("""a => Array.from(a.childNodes)
            .filter(n => n.nodeType === 3).map(n => n.textContent).join(' ')""")
        subject = " ".join(text.split())
        raw = cell("small.fecPublica", "fecha")
        code = (row.get_attribute("id") or "").strip()
        # SUNAT repite el id en cada fila. Solo interpretar valores verificados.
        read = row.locator('input[id="idLeido"]').first
        flag_value = read.input_value().strip() if read.count() else ""
        status = {"1": "leido", "0": "no_leido"}.get(flag_value, "")
        if flag_value == "0" and row.evaluate("li => li.classList.contains('selected')") and not link.evaluate(
            "a => Number(getComputedStyle(a).fontWeight) >= 600"
        ):
            # Al cambiar de página SOL puede seleccionar la primera fila con el indicador antiguo.
            status = ""
    else:
        subject = cell(".asunto,[data-field=asunto]", "asunto|materia|descripci")
        raw = cell(".fecha,[data-field=fecha]", "fecha")
        code = row.get_attribute("data-id") or cell(".codigo,[data-field=codigo]",
                                                    r"c[oó]digo|número|^id$|^n[°º]")
        status = cell(".estado,[data-field=estado]", "estado|lectura")
    if not subject or not (code or raw):
        raise PortalError("columnas_desconocidas")
    if not code or len(code) > 120:
        code = hashlib.sha256((code + "|" + subject.casefold() + "|" + raw).encode()).hexdigest()
    return dict(code=code, subject=subject, raw=raw[:80] or None, date=parse_date(raw),
                etiquetas=etiquetas_sol(row) if sol_list else None,
                status=status[:30] or None,
                attached=bool(row.locator(PDF + ", .fa-paperclip, [title*=adjunto i]").count())
                or cell(".adjunto", "adjunto").lower() in ("sí", "si", "pdf", "1"))

# Solo controles de descarga explícitos dentro de la fila.
PDF = 'a[download],a[href$=".pdf" i],.descargar-pdf,[title*="descargar" i]'
NEXT = '.pagination .next:not(.disabled) a,button[aria-label="Siguiente"]:enabled,a.paginate_button.next:not(.disabled)'
EMPTY = r"no hay (mensajes|notificaciones|registros)|sin registros|ningún dato disponible"
CAMPO_VERIFICACION_SOL = 'iframe[src*="captcha" i],input[name*=otp i],#captcha,input[autocomplete="one-time-code"]'

class BaseProvider:
    inbox: str | None = None
    espera_bienvenida = 5.0
    espera_asistida = 180.0
    espera_menu_estable = 2.0
    modo_asistido = False
    opcion_sol_elegida = False
    bienvenida_desde: float | None = None
    recuperacion_intentada: bool | None = None  # None hasta enviar el formulario SOL.
    entity: str
    menu: str
    tables: str

    def list_next(self, frame: Frame, processed: int, options: Options | None = None,
                  folder: str = "notificaciones") -> Locator | None:
        raise PortalError("paginacion_desconocida")

    def fetch_notifications(self, contribuyente: Row, options: Options) -> list[Row]:
        self.timeout = number("TIMEOUT_MS", 30000)
        self.modo_asistido = options.assisted
        self.acceso_directo = self.entity == "sunat" and options.acceso_directo
        self.estabilizar_menu_normal = self.entity == "sunat" and options.reintentar_menu
        with sync_playwright() as pw:
            headless = not (options.assisted or options.visible) and flag("HEADLESS", True)
            browser = pw.chromium.launch(headless=headless, channel="chromium" if headless or options.visible else None,
                args=["--disable-features=Translate"])
            try:
                ctx = browser.new_context(accept_downloads=True, viewport={"width":1366,"height":820},
                    user_agent=f"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{browser.version} Safari/537.36")
                try:
                    ctx.set_default_timeout(self.timeout)
                    page = ctx.new_page()
                    try:
                        if options.progress:
                            options.progress("acceso", 0, 0)
                        self.login(page, contribuyente)
                        if options.assisted:
                            # Dar tiempo al usuario para completar cualquier verificación en SOL.
                            self.esperar_menu_asistido(page)
                        self.scan_all(page, contribuyente, options)
                    except Exception:
                        if self.entity == "sunafil" and options.visible and not page.is_closed():
                            # Dar tiempo para observar la pantalla al fallar, o cerrar la ventana para terminar.
                            with suppress(Error):
                                page.wait_for_event("close", timeout=15000)
                        if not options.assisted and flag("DEBUG_CAPTURE", False):
                            with suppress(Exception):
                                self.capture(ctx.pages[-1], contribuyente["ruc"])
                        raise
                finally:
                    ctx.close()
            finally:
                browser.close()
        return options.rows

    def esperar_menu_asistido(self, page: Page) -> None:
        self.modo_asistido = True
        limite = time.monotonic() + self.espera_asistida
        candidato = None
        desde = 0.0
        while time.monotonic() < limite:
            if self.entity == "sunat":
                self.recuperar_menu_sol(page)
            menu_actual = None
            for tab in page.context.pages:
                if self.entity == "sunat":
                    for frame in tab.frames:
                        if self.es_metodo_sol(frame) and not self.opcion_sol_elegida:
                            with suppress(Error):
                                self.elegir_opcion_sol(frame)
                    if self.aviso_sol_visible(tab):
                        continue
                for frame in tab.frames:
                    if not trusted(frame.url):
                        continue
                    try:
                        if self.inbox and visible(frame, self.inbox):
                            return
                        if menu_actual is None and visible(frame, self.menu):
                            if self.entity != "sunat":
                                return
                            menu_actual = frame
                    except Error:
                        continue
            ahora = time.monotonic()
            if menu_actual != candidato:
                candidato, desde = menu_actual, ahora
            elif candidato is not None and ahora - desde >= self.espera_menu_estable:
                return
            time.sleep(.25)
        raise PortalError("verificacion_pendiente")

    @staticmethod
    def es_metodo_sol(frame: Frame) -> bool:
        ubicacion = urlsplit(frame.url)
        return (ubicacion.scheme == "https" and ubicacion.hostname == "api-seguridad.sunat.gob.pe"
                and ubicacion.path.rstrip("/").endswith("/oauth2/proceso-seguridad"))

    def elegir_opcion_sol(self, frame: Frame, *, esperar: bool = False) -> None:
        # Solo la opción voluntaria de esta pantalla oficial. Si se pide un código, esperar al usuario.
        if frame.locator(CAMPO_VERIFICACION_SOL).filter(visible=True).count():
            return
        opcion = frame.get_by_text("Continuar sin código", exact=True).filter(visible=True)
        if esperar:
            opcion.wait_for(state="visible", timeout=5000)
        if opcion.count() == 1:
            self.opcion_sol_elegida = True
            opcion.click(timeout=4000)

    @staticmethod
    def aviso_sol_visible(page: Page) -> bool:
        dialogos = 'dialog[open],[role="dialog"],[aria-modal="true"],.modal,.modal-backdrop,' + CAMPO_VERIFICACION_SOL
        acciones = re.compile(r"^Continuar(?: sin verificar| sin confirmar)?$", re.I)
        for frame in page.frames:
            if not trusted(frame.url):
                continue
            try:
                if (frame.locator(dialogos).filter(visible=True).count()
                        or frame.get_by_role("button", name=acciones).count()):
                    return True
            except Error:
                # La pantalla está cambiando. Comprobar otra vez antes de abrir.
                return True
        return False

    def recuperar_menu_sol(self, page: Page) -> None:
        """Solo ante la bienvenida aislada, sin reutilizar la URL de autorización."""
        if self.recuperacion_intentada is None:
            return
        if page.context.pages != [page] or len(page.frames) != 1:
            self.bienvenida_desde = None
            return
        try:
            if self.recuperacion_intentada and trusted(page.url) and visible(page.main_frame, "#txtRuc"):
                raise PortalError("sesion_sol_no_iniciada")
            bienvenida = page.url.startswith("https://api-seguridad.sunat.gob.pe/") and page.evaluate("""() =>
                location.origin === 'https://api-seguridad.sunat.gob.pe' &&
                location.pathname === '/' && document.readyState === 'complete' &&
                document.body?.innerText.trim() === 'Bienvenidos a SUNAT' &&
                !document.querySelector('form,input,button,a,iframe,select,textarea,dialog,[role=alert],[role=button],#captcha')
            """)
        except Error:
            # Una navegación en curso invalida la observación anterior.
            bienvenida = False
        if not bienvenida:
            self.bienvenida_desde = None
            return
        ahora = time.monotonic()
        if self.bienvenida_desde is None:
            self.bienvenida_desde = ahora
        elif ahora - self.bienvenida_desde >= self.espera_bienvenida:
            if self.recuperacion_intentada:
                raise PortalError("retorno_sol_incompleto")
            self.recuperacion_intentada = True
            self.bienvenida_desde = None
            try:
                respuesta = page.goto(URLS["sunat"], wait_until="domcontentloaded", timeout=self.timeout)
            except Error:
                raise PortalError("retorno_sol_incompleto") from None
            if respuesta and respuesta.status >= 400:
                raise PortalError("retorno_sol_incompleto")

    def capture(self, page: Page, ruc: str) -> None:
        # Omitir formularios y conservar únicamente la estructura del HTML.
        if "proceso-seguridad" in page.url or any(f.locator("input[type=password]").count() for f in page.frames):
            return
        folder = ROOT / "storage/debug" / self.entity
        folder.mkdir(parents=True, exist_ok=True)
        base = folder / f"{ruc}_{time.time_ns()}"
        page.screenshot(path=base.with_suffix(".png"),
                        mask=[f.locator("input,textarea") for f in page.frames], timeout=3000)
        structure = page.evaluate("""() => {
            const root = document.body.cloneNode(true);
            root.querySelectorAll('script,style,template,svg').forEach(n => n.remove());
            for (const n of [root, ...root.querySelectorAll('*')]) {
                for (const a of [...n.attributes]) n.removeAttribute(a.name);
                for (const c of [...n.childNodes]) if (c.nodeType !== 1) c.remove();
            }
            return root.outerHTML;
        }""")
        base.with_suffix(".html").write_text(structure, encoding="utf8")

    def origen_login_valido(self, url: str) -> bool:
        return trusted(url)

    def url_entrada(self) -> str:
        return login_url(self.entity)

    def login(self, page: Page, user: Row) -> None:
        directo = getattr(self, "acceso_directo", False)
        if directo:
            try:
                page.goto("https://buzon.sunat.gob.pe/", wait_until="domcontentloaded")
                enlace = page.get_by_role("link", name="Mi Buzón SOL", exact=True).filter(visible=True)
                destino = urlsplit(enlace.get_attribute("href", timeout=self.timeout) or "")
                if (destino.scheme != "https" or destino.netloc != "api-seguridad.sunat.gob.pe"
                        or not destino.path.endswith("/oauth2/loginMenuSol")):
                    raise PortalError("entrada_directa_no_confirmada")
                enlace.click(timeout=self.timeout)
            except (Error, ValueError):
                raise PortalError("entrada_directa_no_confirmada") from None
        else:
            page.goto(self.url_entrada(), wait_until="domcontentloaded")
        # Formulario SOL, incluso si el proveedor delega el acceso en un iframe.
        frame, _ = self.find(page, login=True)
        def origen_valido() -> bool:
            return self.origen_login_valido(frame.url) and (not directo or urlsplit(frame.url).netloc == "api-seguridad.sunat.gob.pe")

        if self.entity == "sunat":
            try:
                frame.wait_for_load_state("load", timeout=self.timeout)
            except Error:
                raise PortalError("formulario_sol_incompleto") from None
        try:
            password = decrypt(user["clave_sol_enc"], user["ruc"])
        except Exception:
            raise PortalError("cifrado_invalido") from None
        for selector, value in (("#txtRuc", user["ruc"]), ("#txtUsuario", user["usuario_sol"]),
                                ("#txtContrasena", password)):
            if not origen_valido():
                raise PortalError("origen_invalido")
            frame.locator(selector).fill(value)
        pause()
        if not origen_valido():
            raise PortalError("origen_invalido")
        self.observar_acceso(page)
        frame.locator("#btnAceptar").click()
        if self.entity == "sunat":
            self.bienvenida_desde = None
            self.recuperacion_intentada = None if directo else False
            self.opcion_sol_elegida = False

    def observar_acceso(self, page: Page) -> None:
        """Conservar solo categorías del acceso, sin URL, cabeceras ni contenido."""
        if self.entity != "sunat":
            return
        self.incidencia_acceso = None

        def relevante(request):
            return (request.resource_type in {"document", "xhr", "fetch"}
                    and urlsplit(request.url).hostname in {
                        "api-seguridad.sunat.gob.pe", "e-menu.sunat.gob.pe"})

        def fallo(request):
            if relevante(request) and request.failure == "net::ERR_CONNECTION_RESET":
                self.incidencia_acceso = "seguridad_reset"

        def respuesta(response):
            if response.status >= 400 and relevante(response.request):
                self.incidencia_acceso = ("seguridad_http_5xx" if response.status >= 500
                                          else "seguridad_http_4xx")

        page.context.on("requestfailed", fallo)
        page.context.on("response", respuesta)

    def find(self, page: Page, login: bool = False, previous: str | None = None) -> tuple[Frame, Locator | None]:
        deadline = time.monotonic() + self.timeout / 1000
        opened = False
        espera_final_ampliada = False
        pending_error = "listado_no_confirmado"
        login_seen = False
        menu_seen = False
        menu_normal = getattr(self, "estabilizar_menu_normal", False)
        candidato_menu = None
        menu_desde = 0.0
        reintentar_desde = None
        ultima_pantalla = "sin_marco_sunat"
        while time.monotonic() < deadline:
            menu_presente = False
            if self.entity == "sunat" and not login and previous is None and not opened:
                self.recuperar_menu_sol(page)
            # Inspeccionar también ventanas nuevas y frames anidados del portal.
            pantalla = "sin_marco_sunat"
            for tab in reversed(page.context.pages):
                if (self.entity == "sunat" and self.modo_asistido and not login
                        and previous is None and not opened and self.aviso_sol_visible(tab)):
                    continue
                for frame in tab.frames:
                    if not trusted(frame.url):
                        continue
                    if self.entity == "sunat" and not login and previous is None:
                        host = urlsplit(frame.url).hostname
                        if host == "api-seguridad.sunat.gob.pe":
                            if frame == tab.main_frame:
                                pantalla = "seguridad"
                            elif pantalla != "seguridad":
                                pantalla = "seguridad_marco"
                        elif host == "e-menu.sunat.gob.pe" and not pantalla.startswith("seguridad"):
                            pantalla = "menu"
                        elif pantalla == "sin_marco_sunat":
                            pantalla = "otro_portal"
                    try:
                        if login and visible(frame, "#txtRuc"):
                            return frame, None
                        if not login and visible(frame, "#txtRuc"):
                            login_seen = True
                            continue
                        location = urlsplit(frame.url)
                        if self.entity == "sunat" and not login and self.es_metodo_sol(frame):
                            if not self.opcion_sol_elegida:
                                try:
                                    self.elegir_opcion_sol(frame, esperar=not self.modo_asistido)
                                except Error:
                                    if not self.modo_asistido:
                                        raise PortalError("elegir_autenticacion_sol") from None
                            if frame.locator(CAMPO_VERIFICACION_SOL).filter(visible=True).count():
                                raise PortalError("validacion_adicional")
                            continue
                        if (self.entity == "sunat" and not login and previous is None
                                and location.hostname and location.hostname.endswith(".sunat.gob.pe")
                                and frame.get_by_text(re.compile(r"^\s*valida tus datos de contacto\s*$", re.I)).first.is_visible()):
                            finish = frame.get_by_text("Finalizar", exact=True).first
                            skip = frame.get_by_text("Continuar sin confirmar", exact=True).first
                            if finish.is_visible() and frame.get_by_text("Informativo", exact=True).first.is_visible():
                                finish.click(timeout=2500)
                            if skip.is_visible():
                                skip.click(timeout=3500)
                                pause()
                            continue
                        if (visible(frame, 'iframe[src*="captcha" i],input[name*=otp i],#captcha')
                                or (self.entity == "sunat" and not login and previous is None
                                    and visible(frame, 'input[autocomplete="one-time-code"]'))):
                            raise PortalError("validacion_adicional")
                        alert = visible(frame, '.alert-danger:visible,#divMensajeError:visible,[role=alert]:visible,.mensajeError:visible')
                        if alert:
                            msg = alert.inner_text().lower()
                            if "bloque" in msg:
                                raise PortalError("usuario_bloqueado")
                            if re.search("captcha|verificación|validación", msg):
                                raise PortalError("validacion_adicional")
                            if re.search("incorrect|inválid|no es válid|clave|contraseña|credencial", msg):
                                raise PortalError("credenciales_invalidas")
                        if login:
                            continue
                        # Solo cerrar avisos informativos, nunca aceptar acuses.
                        close = visible(frame, '.modal.informativo button.close,.modal-info [aria-label=Cerrar]')
                        if close:
                            close.click(timeout=1000)
                        if self.inbox:
                            if previous is not None:
                                # Tras avanzar, SOL vacía temporalmente el listado. Esperar
                                # sin otro clic, sin reabrir el menú ni leer tablas del detalle.
                                listing = frame.locator(self.inbox).first
                                if listing.count():
                                    if not listing.locator(":scope > li:visible a.linkMensaje").count():
                                        pending_error = "pagina_sol_vacia"
                                        # Dar más tiempo a la última página si SUNAT anuncia filas.
                                        if self.entity == "sunat" and not espera_final_ampliada:
                                            contador = self.page_counter(frame)
                                            if contador and 1 < contador[0] <= contador[1] == contador[2]:
                                                deadline += self.timeout / 1000
                                                espera_final_ampliada = True
                                    elif self.list_signature(listing) == previous:
                                        pending_error = "paginacion_repetida"
                                    else:
                                        return frame, listing
                                continue
                            listing = visible(frame, self.inbox)
                            if listing:
                                content = listing.inner_text().strip()
                                if content and content != previous:
                                    if re.fullmatch(EMPTY, content, re.I):
                                        return frame, None
                                    if listing.locator(":scope > li:visible").count():
                                        return frame, listing
                        table = visible(frame, self.tables)
                        if table:
                            body = table.locator("tbody").first
                            if body.count():
                                content = body.inner_text()
                                if content and content != previous:
                                    if re.search(EMPTY, content, re.I) and body.locator("tr").count() == 1 and body.locator("td").count() == 1:
                                        return frame, None
                                    if body.locator("tr:has(td:nth-child(2))").count():
                                        return frame, table
                        reintentar = (reintentar_desde is not None
                                      and time.monotonic() >= reintentar_desde
                                      and not self.solicitudes_buzon)
                        if self.menu and previous is None and (not opened or reintentar) and not getattr(self, "acceso_directo", False):
                            link = visible(frame, self.menu)
                            if link:
                                menu_seen = True
                                if menu_normal and self.aviso_sol_visible(tab):
                                    candidato_menu = None
                                    continue
                                if reintentar:
                                    if frame != candidato_menu or self.estado_buzon(page) != "sin_iframe":
                                        continue
                                    reintentar_desde = None
                                elif menu_normal:
                                    menu_presente = True
                                    ahora = time.monotonic()
                                    if candidato_menu != frame:
                                        candidato_menu, menu_desde = frame, ahora
                                    if ahora - menu_desde < self.espera_menu_estable:
                                        continue
                                if self.entity == "sunat" and not opened:
                                    self.observar_carga_buzon(page)
                                link.click(timeout=3000)
                                if menu_normal and not opened:
                                    reintentar_desde = time.monotonic() + self.timeout / 1000
                                opened = True
                                # La aplicación del buzón puede tardar más que el menú en el VPS.
                                deadline = max(deadline, time.monotonic() + 2 * self.timeout / 1000)
                                pause()
                                break
                    except Error:
                        continue  # El portal puede reemplazar el frame durante la carga.
            if self.entity == "sunat" and not login and previous is None:
                ultima_pantalla = pantalla
            if not opened and not menu_presente:
                candidato_menu = None
            time.sleep(.25)
        if login:
            raise PortalError("login_no_encontrado")
        if login_seen:
            raise PortalError("sesion_sol_no_iniciada")
        if opened:
            if self.entity == "sunat":
                estado = self.estado_buzon(page)
                if estado == "sin_iframe":
                    estado = self.estado_solicitudes_buzon()
                    if estado == "documento_sin_iframe":
                        estructura = self.estructura_sin_buzon(page)
                        if estructura:
                            estado = estructura
                raise PortalError(f"buzon_no_cargado:{estado}")
            raise PortalError("buzon_no_cargado")
        if menu_seen:
            raise PortalError("menu_buzon_no_abierto")
        if self.entity == "sunat" and previous is None and pending_error == "listado_no_confirmado":
            if ultima_pantalla.startswith("seguridad"):
                incidencia = getattr(self, "incidencia_acceso", None)
                if incidencia:
                    ultima_pantalla = incidencia
                elif self.opcion_sol_elegida:
                    ultima_pantalla = "seguridad_tras_opcion"
            raise PortalError(f"listado_no_confirmado:{ultima_pantalla}")
        raise PortalError(pending_error)

    def observar_carga_buzon(self, page: Page) -> None:
        """Cuenta solo eventos de red SUNAT posteriores al clic del menú."""
        self.solicitudes_buzon = set()
        self.respuestas_buzon = set()
        self.fallos_buzon = set()
        self.http_buzon = None

        def relevante(request):
            return (request.resource_type in {"document", "xhr", "fetch"}
                    and trusted(request.url))

        def inicio(request):
            if relevante(request):
                self.solicitudes_buzon.add(request)

        def respuesta(response):
            if relevante(response.request):
                self.respuestas_buzon.add(response.request)
                if response.status >= 400:
                    self.http_buzon = "solicitud_http_5xx" if response.status >= 500 else "solicitud_http_4xx"

        def fallo(request):
            if relevante(request):
                self.fallos_buzon.add(request)
                self.fallo_red_buzon = ("solicitud_reset" if request.failure == "net::ERR_CONNECTION_RESET"
                                         else "solicitud_fallida")

        page.context.on("request", inicio)
        page.context.on("response", respuesta)
        page.context.on("requestfailed", fallo)

    def estado_solicitudes_buzon(self) -> str:
        if not hasattr(self, "solicitudes_buzon") or not self.solicitudes_buzon:
            return "sin_solicitud"
        if self.fallos_buzon:
            return self.fallo_red_buzon
        if self.http_buzon:
            return self.http_buzon
        if self.solicitudes_buzon - self.respuestas_buzon:
            return "solicitud_pendiente"
        if any(request.resource_type == "document" for request in self.respuestas_buzon):
            return "documento_sin_iframe"
        return "datos_sin_iframe"

    def estructura_sin_buzon(self, page: Page) -> str | None:
        """Identifica solo controles fijos, sin leer texto ni direcciones completas."""
        menu = aviso = otro_iframe = acceso = False
        for tab in page.context.pages:
            for frame in tab.frames:
                if not trusted(frame.url):
                    continue
                try:
                    acceso |= frame.locator("#txtRuc, #txtContrasena, input[autocomplete='one-time-code']").count() > 0
                    aviso |= frame.locator(".alert-danger, #divMensajeError, [role=alert], .mensajeError").count() > 0
                    otro_iframe |= frame.locator("iframe:not(#iframeApplication)").count() > 0
                    menu |= frame.locator(self.menu).count() > 0
                except Error:
                    continue
        if acceso:
            return "pantalla_acceso"
        if aviso:
            return "pantalla_aviso"
        if otro_iframe:
            return "otro_iframe"
        if menu:
            return "menu_sin_iframe"
        return "pantalla_sin_controles"

    def estado_buzon(self, page: Page) -> str:
        """Solo estructura observable; nunca conserva URL, texto ni datos de SOL."""
        confiable = seguridad = aplicacion = listado = visible_lista = False
        for tab in page.context.pages:
            for frame in tab.frames:
                if not trusted(frame.url):
                    continue
                confiable = True
                try:
                    if urlsplit(frame.url).hostname == "api-seguridad.sunat.gob.pe":
                        seguridad = True
                    aplicacion |= frame.locator("iframe#iframeApplication").count() > 0
                    lista = frame.locator(self.inbox).first
                    if lista.count():
                        listado = True
                        visible_lista |= lista.is_visible()
                except Error:
                    continue
        if visible_lista:
            return "lista_sin_confirmar"
        if listado:
            return "lista_oculta"
        if aplicacion:
            return "iframe_sin_lista"
        if seguridad:
            return "seguridad"
        return "sin_iframe" if confiable else "sin_marco_sunat"

    @staticmethod
    def list_signature(listing: Locator) -> str:
        # Distintas páginas pueden mostrar el mismo asunto y fecha.
        return listing.evaluate("""ul => JSON.stringify(Array.from(ul.children,
            li => li.id || li.innerText.trim()))""")

    def scan_all(self, page: Page, user: Row, options: Options) -> None:
        self.scan(page, user, options)

    def scan(self, page: Page, user: Row, options: Options, folder: str = "notificaciones",
             initial: tuple[Frame, Locator | None] | None = None) -> None:
        previous = None
        seen: set[str] = set()
        list_codes: dict[str, Row] = {}
        failed = False
        while True:
            frame, table = initial or self.find(page, previous=previous)
            initial = None
            if table is None:
                break
            is_list = table.evaluate("el => el.tagName === 'UL'")
            previous = (self.list_signature(table) if is_list else
                        table.locator("tbody").first.inner_text())
            if previous in seen:
                raise PortalError("paginacion_repetida")
            seen.add(previous)
            headers = table.locator("thead th").all_inner_texts()
            selector = ":scope > li:visible" if is_list else "tbody tr:visible:has(td)"
            total = 0
            if options.progress and is_list and self.entity == "sunat":
                counter = self.page_counter(frame)
                total = counter[2] if counter else 0
                options.progress(folder, len(list_codes), total)
            for row in table.locator(selector).all():
                item = extract(row, headers, sol_list=is_list)
                if is_list:
                    prior = list_codes.get(item["code"])
                    if prior is not None:
                        if (prior["subject"], prior["raw"]) != (item["subject"], item["raw"]):
                            raise PortalError("codigo_sol_inconsistente")
                        continue
                    list_codes[item["code"]] = item
                item["tipo_bandeja"] = folder
                key = (folder, item["code"])
                options.rows.append(item)
                if options.on_row and is_list and self.entity == "sunat" and not options.dry_run:
                    options.on_row(frame, row, item)
                if options.progress and is_list and self.entity == "sunat":
                    options.progress(folder, len(list_codes), total)
                if (not options.dry_run and user["pdf"] == 1 and item["attached"]
                        and not options.known.get(key)):
                    try:
                        self.download(frame.page, row, user["ruc"], item)
                        options.known[key] = item["path"]
                    except (Error, OSError, PortalError):
                        failed = True
            nxt = self.list_next(frame, len(list_codes), options, folder) if is_list else visible(frame, NEXT)
            if not nxt or nxt.get_attribute("aria-disabled") == "true":
                break
            nxt.click()
            pause()
        if failed:
            raise PortalError("descarga_fallida")

    def download(self, page: Page, row: Locator, ruc: str, item: Row) -> None:
        button = row.locator(PDF).first
        if not button.is_visible():
            raise PortalError("sin_enlace_pdf")
        code = item["code"]
        name = code if re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,119}", code) else hashlib.sha256(code.encode()).hexdigest()
        folder = ROOT / "storage/pdf" / self.entity / ruc
        if item["tipo_bandeja"] == "mensajes":
            folder /= "mensajes"
        target = folder / (name + ".pdf")
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(".part")
        pause()
        with page.expect_download() as result:
            button.click()
        try:
            result.value.save_as(temp)
            digest = hashlib.sha256()
            with temp.open("rb") as stream:
                if stream.read(5) != b"%PDF-":
                    raise PortalError("pdf_invalido")
                stream.seek(0)
                for chunk in iter(lambda: stream.read(65536), b""):
                    digest.update(chunk)
            os.replace(temp, target)
            item.update(path=target.relative_to(ROOT).as_posix(), sha=digest.hexdigest())
        finally:
            temp.unlink(missing_ok=True)
