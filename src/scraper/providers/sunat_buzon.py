import re
import time
from playwright.sync_api import Frame, Locator, Page, Error
from src.config import flag, trusted
from src.database.db import Row
from src.scraper.base_provider import BaseProvider, Options, PortalError, pause, EMPTY

class Sunat(BaseProvider):
    entity = "sunat"
    # Enlace del menú SOL y tabla del buzón en el frame de contenido.
    menu = 'a#aOpcionBuzon, #lnkBuzon, a:has-text("Buzón Electrónico"), button:has-text("Buzón Electrónico")'
    # El listado vive en un frame descendiente de iframe#iframeApplication.
    inbox = 'ul#listaMensajes'
    tables = 'table#tblMensajes, table#tablaMensajes, table:has(th:has-text("Asunto"))'

    folders = {"notificaciones": "a#aListNoti", "mensajes": "a#aListMen"}

    def folder_view(self, page: Page, expected=None, previous=None):
        deadline = time.monotonic() + self.timeout / 1000
        while time.monotonic() < deadline:
            for frame in page.frames:
                if not trusted(frame.url):
                    continue
                try:
                    active = [name for name, css in self.folders.items()
                              if frame.locator(css + ".selectedFolder:visible").count()]
                    if len(active) != 1 or (expected and active[0] != expected):
                        continue
                    listing = frame.locator(self.inbox).first
                    if not listing.is_visible():
                        continue
                    content = listing.inner_text(timeout=500).strip()
                    if re.fullmatch(EMPTY, content, re.I):
                        # La barra puede actualizarse antes que las filas.
                        counter = self.page_counter(frame)
                        if counter and counter[2] > 0:
                            continue
                        # Un aviso vacío de la carpeta anterior puede seguir en pantalla.
                        if previous and previous[0] == "empty":
                            try:
                                if previous[1].evaluate("node => node.isConnected"):
                                    continue
                            except Error:
                                pass  # Se reemplazó el documento.
                        return active[0], frame, None, ("empty", listing.evaluate_handle("ul => ul.firstChild"))
                    if not listing.locator(":scope > li:visible a.linkMensaje").count():
                        continue
                    signature = (self.list_signature(listing), content)
                    if signature != previous:
                        return active[0], frame, listing, signature
                except Error:
                    continue  # SOL puede sustituir el frame mientras carga.
            time.sleep(.1)
        raise PortalError("cambio_no_confirmado" if expected else "carpeta_no_confirmada")

    def scan_all(self, page: Page, user: Row, options: Options) -> None:
        # find abre el menú y puede localizar el buzón en otra ventana.
        inbox_page = self.find(page)[0].page
        first, frame, listing, _ = self.folder_view(inbox_page)
        second = next(name for name in self.folders if name != first)
        errors = []
        first_error = None
        for folder in (first, second):
            try:
                if folder == second:
                    if not flag("SUNAT_ALLOW_AUTO_PREVIEW", True):
                        raise PortalError("paginacion_sol_pausada")
                    _, frame, _, previous = self.folder_view(inbox_page, first)
                    tab = frame.locator(self.folders[second] + ":visible")
                    if tab.count() != 1:
                        raise PortalError("control_no_encontrado")
                    tab.click(timeout=self.timeout)
                    pause()
                    _, frame, listing, _ = self.folder_view(inbox_page, second, previous)
                self.scan(inbox_page, user, options, folder, (frame, listing))
            except PortalError as exc:
                if str(exc) == "paginacion_sol_pausada":
                    raise
                if first_error is None:
                    first_error = exc
                errors.append(folder + ":" + str(exc))
        if errors:
            raise PortalError(",".join(errors)) from first_error

    @staticmethod
    def page_counter(frame: Frame) -> tuple[int, int, int] | None:
        # Solo avanzar si la flecha comparte la barra del contador "26-50 de 79".
        # SOL oculta la flecha si todo cabe en una página, pero conserva su contador.
        buttons = frame.locator("button.nextCorreo")
        if buttons.count() != 1:
            return None
        button = buttons.first
        counter = button.evaluate(r"""button => {
            let node = button.parentElement;
            for (let i = 0; i < 5 && node; i++, node = node.parentElement) {
                if (node.querySelector('#listaMensajes, #contenedorMensaje')) break;
                const m = node.innerText.match(/\b\d+\s*[-–—]\s*\d+\s+de\s+\d+\b/i);
                if (m) return m[0];
            }
            return null;
        }""")
        return tuple(map(int, re.findall(r"\d+", counter))) if counter else None

    def list_next(self, frame: Frame, processed: int, options: Options | None = None,
                  folder: str = "notificaciones") -> Locator | None:
        counter = self.page_counter(frame)
        if not counter:
            raise PortalError("paginacion_sol_sin_verificar")
        button = frame.locator("button.nextCorreo")
        start, end, total = counter
        if not 1 <= start <= end <= total:
            raise PortalError("rango_sol_incompleto")
        if end == total:
            if processed < end:
                raise PortalError("rango_sol_incompleto")
            if processed > total and options is not None:
                options.warnings.append(f"En {folder} SUNAT indica {total}, pero se encontraron {processed} códigos distintos.")
            return None
        # Algunas páginas intermedias entregan 24 filas para 25 posiciones.
        # Comprobar el total de códigos solo tras alcanzar la última página.
        # SOL puede abrir el primer mensaje de la siguiente página sin otro clic.
        if not flag("SUNAT_ALLOW_AUTO_PREVIEW", True):
            raise PortalError("paginacion_sol_pausada")
        if (not button.is_visible() or not button.is_enabled() or button.get_attribute("aria-disabled") == "true"
                or "disabled" in (button.get_attribute("class") or "").split()):
            raise PortalError("siguiente_sol_deshabilitado")
        return button
