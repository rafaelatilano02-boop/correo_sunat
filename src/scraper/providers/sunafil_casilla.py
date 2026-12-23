from urllib.parse import urlsplit

from src.scraper.base_provider import BaseProvider, NEXT, Options, PortalError, extract, visible

class Sunafil(BaseProvider):
    entity = "sunafil"
    # Limitar la navegación a la barra y al menú, fuera de las filas.
    menu = 'nav a:has-text("Casilla Electrónica"), aside a:has-text("Notificaciones")'
    tables = 'table#tblNotificaciones, table#tablaNotificaciones, table:has(th:has-text("Asunto"))'


class SunafilResumen(Sunafil):
    """Piloto web: importar únicamente el listado visible al llegar a la casilla."""
    menu = ''

    def origen_login_valido(self, url: str) -> bool:
        origen = urlsplit(url)
        return origen.scheme == 'https' and origen.netloc in {
            'casillaelectronica.sunafil.gob.pe', 'api-seguridad.sunat.gob.pe', 'e-menu.sunat.gob.pe',
        }

    def scan_all(self, page, user, options: Options) -> None:
        frame, tabla = self.find(page)
        if urlsplit(frame.url).netloc != 'casillaelectronica.sunafil.gob.pe':
            raise PortalError('listado_sunafil_no_confirmado')
        if tabla is None:
            return
        encabezados = tabla.locator('thead th').all_inner_texts()
        filas = tabla.locator('tbody tr:visible:has(td)').all()
        if options.progress:
            options.progress('notificaciones', 0, len(filas))
        for fila in filas:
            documento = extract(fila, encabezados)
            options.rows.append(dict(documento, tipo_bandeja='notificaciones'))
        if visible(frame, NEXT):
            raise PortalError('sunafil_paginacion_pendiente')
