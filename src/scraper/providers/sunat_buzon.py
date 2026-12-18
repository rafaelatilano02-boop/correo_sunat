import re
from playwright.sync_api import Frame, Locator, Page, TimeoutError
from src.config import flag
from src.database.db import Row
from src.scraper.base_provider import BaseProvider, Options, PortalError, pause, EMPTY

class Sunat(BaseProvider):
    entity = "sunat"
    # Enlace del menú SOL y tabla del buzón en el frame de contenido.
    menu = 'a#aOpcionBuzon, #lnkBuzon, a:has-text("Buzón Electrónico"), button:has-text("Buzón Electrónico")'
    # El listado vive en un frame descendiente de iframe#iframeApplication.
    inbox = 'ul#listaMensajes'
    tables = 'table#tblMensajes, table#tablaMensajes, table:has(th:has-text("Asunto"))'

    def scan_all(self, page: Page, user: Row, options: Options) -> None:
        # Al abrir el buzón SOL desde el menú, la bandeja inicial es Notificaciones.
        frame, listing = self.find(page)
        errors = []
        try:
            self.scan(page, user, options, "notificaciones", (frame, listing))
        except PortalError as exc:
            if str(exc) == "paginacion_sol_pausada":
                raise
            errors.append("notificaciones:" + str(exc))
        if not flag("SUNAT_ALLOW_AUTO_PREVIEW", True):
            raise PortalError("paginacion_sol_pausada")
        try:
            messages = self.open_messages(frame)
            self.scan(page, user, options, "mensajes", (frame, messages))
        except PortalError as exc:
            errors.append("mensajes:" + str(exc))
        if errors:
            raise PortalError(",".join(errors))

    def open_messages(self, frame: Frame) -> Locator | None:
        # El texto incluye espacios y un contador. Preferir el id de la carpeta SOL.
        tabs = frame.locator("a#aListMen.link-carpeta:visible")
        if not tabs.count():
            label = re.compile(r"^\s*(?:buz[oó]n\s+(?:de\s+)?)?mensajes(?:\s*\(?\s*\d+\s*\)?)?\s*$", re.I)
            tabs = frame.locator('a:visible:not(.linkMensaje), button:visible, [role=tab]:visible').filter(
                has_text=label)
        tab = tabs.first
        if not tabs.count() or tab.evaluate("el => !!el.closest('#listaMensajes, #contenedorMensaje')"):
            raise PortalError("control_no_encontrado")
        listing = frame.locator(self.inbox).first
        previous = listing.inner_text() if listing.count() else ""
        tab.click()
        pause()
        # No etiquetar como mensajes las filas antiguas mientras SOL cambia de bandeja.
        try:
            frame.wait_for_function("""before => {
                const list = document.querySelector('ul#listaMensajes');
                const menu = document.querySelector('a#aListMen.link-carpeta');
                return (!menu || menu.classList.contains('selectedFolder')) &&
                    list && list.innerText.trim() && list.innerText !== before &&
                    (list.querySelector('li a.linkMensaje') || /sin registros|no hay mensajes/i.test(list.innerText));
            }""", arg=previous, timeout=self.timeout)
        except TimeoutError:
            raise PortalError("cambio_no_confirmado") from None
        if re.fullmatch(EMPTY, listing.inner_text().strip(), re.I):
            return None
        return listing

    def list_next(self, frame: Frame, processed: int, options: Options | None = None,
                  folder: str = "notificaciones") -> Locator | None:
        # Solo avanzar si la flecha comparte la barra del contador "26-50 de 79".
        # SOL oculta la flecha si todo cabe en una página, pero conserva su contador.
        buttons = frame.locator("button.nextCorreo")
        if buttons.count() != 1:
            raise PortalError("paginacion_sol_sin_verificar")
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
        if not counter:
            raise PortalError("paginacion_sol_sin_verificar")
        start, end, total = map(int, re.findall(r"\d+", counter))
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
