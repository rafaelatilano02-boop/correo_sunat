from hashlib import sha256
import re
import time
from urllib.parse import urlsplit

from playwright.sync_api import Error
from src.scraper.base_provider import BaseProvider, EMPTY, NEXT, Options, PortalError, extract, visible

class Sunafil(BaseProvider):
    entity = "sunafil"
    # Limitar la navegación a la barra y al menú, fuera de las filas.
    menu = 'nav a:has-text("Casilla Electrónica"), aside a:has-text("Notificaciones")'
    tables = 'table#tblNotificaciones, table#tablaNotificaciones, table:has(th:has-text("Asunto"))'


class SunafilResumen(Sunafil):
    """Piloto web: consultar la primera página de cada categoría sin abrir filas."""
    categorias = (
        ('orientacion', 'Sunafil te Orienta', r'Orientaciones'),
        ('fiscalizacion', 'Notificaciones de Fiscalización', r'Fiscalizaci[oó]n'),
        ('cobranza', 'Notificaciones de Cobranza', r'Cobranza'),
        ('previas', 'Acciones Previas', r'Acciones Previas'),
        ('formalizacion', 'Formalización', r'Formalizaci[oó]n'),
        ('seguridad', 'Seguridad y Salud en el Trabajo', r'Seguridad y Salud en el Trabajo'),
    )

    def origen_login_valido(self, url: str) -> bool:
        origen = urlsplit(url)
        return origen.scheme == 'https' and origen.netloc in {
            'casillaelectronica.sunafil.gob.pe', 'api-seguridad.sunat.gob.pe', 'e-menu.sunat.gob.pe',
        }

    def listado_categoria(self, page, clave, nombre, tema):
        limite = time.monotonic() + self.timeout / 1000
        abrio = cerro_aviso = False
        paso = 'opcion_no_detectada'
        while time.monotonic() < limite:
            for pestana in page.context.pages:
                for frame in pestana.frames:
                    origen = urlsplit(frame.url)
                    if origen.scheme != 'https' or origen.netloc != 'casillaelectronica.sunafil.gob.pe':
                        continue
                    try:
                        if clave == 'fiscalizacion' and abrio:
                            titulo_ordenes = frame.get_by_text('Listado de Notificaciones', exact=True)
                            ordenes = frame.locator(
                                'table:has(th:text-is("Orden de Inspección")):has(th:text-is("Intendencia"))'
                                ':has(th:text-is("Ver Documentos"))'
                            ).filter(visible=True)
                            if titulo_ordenes.filter(visible=True).count() and ordenes.count() == 1:
                                celdas = ordenes.locator('tbody tr:visible > td')
                                if celdas.count() == 1 and re.fullmatch(
                                        r'Ningún dato disponible en esta tabla', celdas.inner_text().strip(), re.I):
                                    return frame, None
                                if ordenes.locator('tbody tr:visible:has(td:nth-child(2))').count():
                                    raise PortalError('ordenes_requieren_revision')
                        titulo = frame.get_by_role('heading', name=re.compile(tema, re.I)).or_(
                            frame.get_by_text(re.compile(rf'^Listado de .*{tema}.*$', re.I)))
                        if titulo.filter(visible=True).count():
                            paso = 'listado_no_confirmado'
                            tabla = frame.locator('table:has(th:text-is("Asunto")):has(th:has-text("Fecha"))').filter(visible=True)
                            if tabla.count() == 1:
                                cuerpo = tabla.locator('tbody')
                                if cuerpo.locator('tr:visible:has(td:nth-child(2))').count():
                                    return frame, tabla
                                if cuerpo.locator('tr:visible > td[colspan]').count() == 1 and re.search(
                                        EMPTY + r'|no se encontraron resultados|no hay datos disponibles',
                                        cuerpo.inner_text(timeout=1000), re.I):
                                    return frame, None
                            continue
                        if not cerro_aviso:
                            aviso = frame.locator('.modal,[role="dialog"],dialog[open]').filter(
                                has=frame.get_by_text('Notificaciones', exact=True)).filter(visible=True)
                            cerrar = aviso.locator('button.close,button[aria-label="Cerrar"]').filter(visible=True)
                            if cerrar.count() == 1:
                                cerrar.click(timeout=1200)
                                cerro_aviso = True
                                continue
                        if not abrio:
                            rotulo = re.compile(rf'^\s*{re.escape(nombre)}(?:\s*\d+)?\s*$', re.I)
                            enlace = frame.get_by_role('link', name=rotulo).and_(
                                frame.locator(':not(table *)')).filter(visible=True)
                            if not enlace.count():
                                # Algunos controles del menú abren la categoría con JavaScript y carecen de href.
                                enlace = frame.locator(
                                    'a:not(table *),button:not(table *),[role="menuitem"]:not(table *)'
                                ).filter(has_text=rotulo).filter(visible=True)
                            if not enlace.count():
                                enlace = frame.locator('nav,aside,[role="navigation"],.sidebar-menu').get_by_text(
                                    rotulo).filter(visible=True)
                            if enlace.count() == 1:
                                paso = 'opcion_no_abierta'
                                enlace.click(timeout=1200)
                                abrio = True
                                paso = 'listado_no_confirmado'
                    except Error:
                        continue
            time.sleep(.2)
        raise PortalError(paso)

    def scan_all(self, page, user, options: Options) -> None:
        pendiente = None
        paginacion = False
        for clave, nombre, tema in self.categorias:
            try:
                frame, tabla = self.listado_categoria(page, clave, nombre, tema)
                if tabla is None:
                    continue
                encabezados = tabla.locator('thead th').all_inner_texts()
                for fila in tabla.locator('tbody tr:visible:has(td:nth-child(2))').all():
                    documento = extract(fila, encabezados)
                    codigo = documento['code']
                    if len(clave) + len(codigo) + 1 > 120:
                        codigo = sha256(codigo.encode()).hexdigest()
                    options.rows.append(dict(documento, code=f'{clave}:{codigo}', tipo_bandeja='notificaciones'))
                paginacion |= bool(visible(frame, NEXT))
                if options.progress:
                    options.progress('notificaciones', len(options.rows), 0)
            except PortalError as exc:
                if pendiente is None:
                    pendiente = (clave, str(exc))
            except Error:
                if pendiente is None:
                    pendiente = (clave, 'listado_no_confirmado')
        if pendiente:
            raise PortalError(f'sunafil_categorias_pendientes:{pendiente[0]}:{pendiente[1]}')
        if paginacion:
            raise PortalError('sunafil_paginacion_pendiente')
