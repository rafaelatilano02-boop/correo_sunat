from hashlib import sha256
import re
import time
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Error
from src.scraper.base_provider import BaseProvider, EMPTY, NEXT, Options, PortalError, extract, parse_date, visible

class Sunafil(BaseProvider):
    entity = "sunafil"
    # Limitar la navegación a la barra y al menú, fuera de las filas.
    menu = 'nav a:has-text("Casilla Electrónica"), aside a:has-text("Notificaciones")'
    tables = 'table#tblNotificaciones, table#tablaNotificaciones, table:has(th:has-text("Asunto"))'


class SunafilResumen(Sunafil):
    """Consultar los listados visibles de SUNAFIL sin abrir filas."""
    categorias = (
        ('orientacion', 'Sunafil te Orienta', r'Orientaciones'),
        ('fiscalizacion', 'Notificaciones de Fiscalización', r'Fiscalizaci[oó]n'),
        ('cobranza', 'Notificaciones de Cobranza', r'Cobranza'),
        ('previas', 'Acciones Previas', r'Acciones Previas'),
        ('formalizacion', 'Formalización', r'Formalizaci[oó]n'),
        ('seguridad', 'Seguridad y Salud en el Trabajo', r'Seguridad y Salud en el Trabajo'),
    )
    columnas_previas = ('Tipo de Requerimiento', 'Registro', 'Fecha de Depósito')
    datos_previas = {
        'Fecha Acuse de Recibo': 'acuse',
        'Fecha de Notificación': 'notificacion',
        'Fecha Límite de Presentación': 'fecha_limite',
        'Plazo': 'plazo',
    }

    def __init__(self, descargar_adjuntos=None, *, entrada_prueba=''):
        super().__init__()
        self.descargar_adjuntos = descargar_adjuntos
        self.entrada_prueba = entrada_prueba
        self.retorno = None
        self.retorno_principal_reiniciado = False

    def url_entrada(self) -> str:
        if not self.entrada_prueba:
            return super().url_entrada()
        destino = urlsplit(self.entrada_prueba)
        parametros = parse_qs(destino.query, keep_blank_values=True)
        estado = parametros.get('state', [])
        if (destino.scheme != 'https' or destino.netloc != 'api-seguridad.sunat.gob.pe'
                or destino.path != '/v1/clientessol/b6474e23-8a3b-4153-b301-dafcc9646250/oauth2/login'
                or destino.fragment or set(parametros) != {'originalUrl', 'state'}
                or parametros['originalUrl'] != ['https://casillaelectronica.sunafil.gob.pe/si.inbox/Login/Empresa']
                or len(estado) != 1 or not estado[0]):
            raise PortalError('sunafil_entrada_prueba_invalida')
        return self.entrada_prueba

    def origen_login_valido(self, url: str) -> bool:
        origen = urlsplit(url)
        if self.entrada_prueba:
            return origen.scheme == 'https' and origen.netloc == 'api-seguridad.sunat.gob.pe'
        return origen.scheme == 'https' and origen.netloc in {
            'casillaelectronica.sunafil.gob.pe', 'api-seguridad.sunat.gob.pe', 'e-menu.sunat.gob.pe',
        }

    def observar_acceso(self, page) -> None:
        self.retorno = 'sin_navegacion'
        self.retorno_principal_reiniciado = False

        def es_retorno(request):
            return (request.is_navigation_request()
                    and urlsplit(request.url).hostname == 'casillaelectronica.sunafil.gob.pe')

        def es_principal(request):
            try:
                return request.frame == page.main_frame
            except Error:
                return False

        def inicio(request):
            if es_retorno(request):
                if self.retorno == 'sin_navegacion':
                    self.retorno = 'navegacion_pendiente'
                if es_principal(request):
                    self.retorno_principal_reiniciado = False

        def fallo(request):
            if es_retorno(request):
                if request.failure == 'net::ERR_CONNECTION_RESET':
                    self.retorno = 'conexion_reiniciada'
                    if es_principal(request):
                        self.retorno_principal_reiniciado = True
                elif request.failure and request.failure != 'net::ERR_ABORTED':
                    self.retorno = 'navegacion_fallida'

        def respuesta(response):
            if es_retorno(response.request):
                if response.status >= 400:
                    self.retorno = 'http_5xx' if response.status >= 500 else 'http_4xx'
                elif 200 <= response.status < 300:
                    self.retorno = 'documento_recibido'
                elif self.retorno in ('sin_navegacion', 'navegacion_pendiente'):
                    self.retorno = 'redireccion'

        page.context.on('request', inicio)
        page.context.on('requestfailed', fallo)
        page.context.on('response', respuesta)

    def listado_categoria(self, page, clave, nombre, tema):
        limite = time.monotonic() + self.timeout / 1000
        abrio = cerro_aviso = False
        paso = 'opcion_no_detectada'
        while time.monotonic() < limite:
            if self.retorno_principal_reiniciado:
                raise PortalError('sunafil_retorno:conexion_reiniciada')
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
                                if self.listado_vacio(ordenes):
                                    return frame, None
                                if ordenes.locator('tbody tr:visible:has(td:nth-child(2))').count():
                                    raise PortalError('ordenes_requieren_revision')
                        titulo = frame.get_by_role('heading', name=re.compile(tema, re.I)).or_(
                            frame.get_by_text(re.compile(rf'^Listado de .*{tema}.*$', re.I)))
                        if titulo.filter(visible=True).count():
                            paso = 'listado_no_confirmado'
                            selector = 'table:has(th:text-is("Asunto")):has(th:has-text("Fecha"))'
                            if clave == 'previas':
                                selector += ', table' + ''.join(f':has(th:text-is("{columna}"))'
                                                                for columna in self.columnas_previas)
                            tabla = frame.locator(selector).filter(visible=True)
                            if tabla.count() == 1:
                                cuerpo = tabla.locator('tbody')
                                if cuerpo.locator('tr:visible:has(td:nth-child(2))').count():
                                    return frame, tabla
                                if self.listado_vacio(tabla):
                                    return frame, None
                            if clave == 'cobranza' and abrio and not tabla.count():
                                listado_cobranza = frame.locator('table:has(thead th)').filter(visible=True)
                                if listado_cobranza.count() == 1 and self.listado_vacio(listado_cobranza):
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

    @staticmethod
    def listado_vacio(tabla):
        celdas = tabla.locator('tbody tr:visible > td')
        return celdas.count() == 1 and bool(re.fullmatch(
            rf'(?:{EMPTY})(?: en esta tabla)?|no se encontraron resultados|no hay datos disponibles',
            ' '.join(celdas.inner_text(timeout=1000).split()), re.I))

    def extraer_accion_previa(self, fila, encabezados, indices):
        celdas = fila.locator('td')
        tipo, registro, deposito = (' '.join(celdas.nth(i).inner_text().split()) for i in indices)
        fecha_deposito = re.match(r'^\d{2}/\d{2}/\d{4}(?: \d{2}:\d{2}(?::\d{2})?)?', deposito)
        raw = fecha_deposito[0] if fecha_deposito else ''
        fecha = parse_date(raw)
        if not tipo or not registro or not fecha:
            raise PortalError('columnas_desconocidas')
        datos = {}
        for columna, clave in self.datos_previas.items():
            if columna in encabezados:
                valor = ' '.join(celdas.nth(encabezados.index(columna)).inner_text().split())
                datos[clave] = valor[:80]
        efectos = re.search(r'Efectos del Depósito:\s*(\d{2}/\d{2}/\d{4})', deposito, re.I)
        if efectos:
            datos['efectos'] = efectos[1]
        archivos = []
        if self.descargar_adjuntos and 'Ver Documento' in encabezados:
            archivos, datos['archivos_pendientes'] = self.descargar_adjuntos(
                celdas.nth(encabezados.index('Ver Documento')))
        return dict(code=registro, subject=f'{tipo} · {registro}', raw=raw, date=fecha,
                    etiquetas=None, status=None, attached=bool(archivos), sunafil_datos=datos, archivos=archivos)

    def filas_listado(self, tabla, clave=None):
        encabezados = [' '.join(texto.split()) for texto in tabla.locator('thead th').all_inner_texts()]
        if clave == 'previas' and all(columna in encabezados for columna in self.columnas_previas):
            indices = [encabezados.index(columna) for columna in self.columnas_previas]
            return [self.extraer_accion_previa(fila, encabezados, indices)
                    for fila in tabla.locator('tbody tr:visible:has(td:nth-child(2))').all()]
        return [extract(fila, encabezados)
                for fila in tabla.locator('tbody tr:visible:has(td:nth-child(2))').all()]

    @staticmethod
    def guardar_filas(filas, clave, options):
        for documento in filas:
            codigo = documento['code']
            if len(clave) + len(codigo) + 1 > 120:
                codigo = sha256(codigo.encode()).hexdigest()
            options.rows.append(dict(documento, code=f'{clave}:{codigo}', tipo_bandeja='notificaciones'))
        if options.progress:
            options.progress('notificaciones', len(options.rows), 0)

    @staticmethod
    def rango_orientaciones(paginador):
        for texto in paginador.locator('.dataTables_info:visible, .dt-info:visible, [id$="_info"]:visible').all_inner_texts():
            rango = re.search(r'registros\s+del\s+(\d+)\s+al\s+(\d+)\s+de\s+un\s+total\s+de\s+(\d+)', texto, re.I)
            if rango:
                return tuple(map(int, rango.groups()))
        return None

    def recorrer_orientaciones(self, frame, tabla, options):
        wrapper = tabla.locator(
            "xpath=ancestor::*[contains(concat(' ', normalize-space(@class), ' '), ' dataTables_wrapper ') "
            "or contains(concat(' ', normalize-space(@class), ' '), ' dt-container ')][1]"
        )
        paginador = wrapper if wrapper.count() else frame
        selector = (
            '.pagination .next:not(.disabled) a, a.paginate_button.next:not(.disabled), '
            '.dt-paging .next:not(.disabled), .pagination [aria-label="Siguiente"], '
            '.dataTables_paginate [aria-label="Siguiente"]'
        )
        vistos = set()
        anterior = None
        while True:
            limite = time.monotonic() + self.timeout / 1000
            while time.monotonic() < limite:
                try:
                    rango = self.rango_orientaciones(paginador)
                    filas = self.filas_listado(tabla)
                    codigos = {fila['code'] for fila in filas}
                    rango_valido = anterior is None
                    if rango:
                        inicio, fin, total = rango
                        esperado = anterior[1] + 1 if anterior else 1
                        rango_valido = (inicio == esperado and inicio <= fin <= total
                                       and (anterior is None or anterior[2] == total)
                                       and len(filas) == fin - inicio + 1)
                    if rango_valido and codigos and len(codigos) == len(filas) and vistos.isdisjoint(codigos):
                        break
                except (Error, PortalError):
                    pass
                time.sleep(.2)
            else:
                raise PortalError('paginacion_no_confirmada')
            self.guardar_filas(filas, 'orientacion', options)
            vistos.update(codigos)
            if rango and rango[1] == rango[2]:
                return
            siguiente = paginador.locator(selector).filter(visible=True).and_(
                frame.locator(':not(table *):not(:disabled,.disabled,.disabled *,[aria-disabled="true"],[aria-disabled="true"] *)')
            )
            if siguiente.count() != 1:
                if rango is None and siguiente.count() == 0:
                    return
                raise PortalError('paginacion_no_confirmada')
            anterior = rango
            try:
                siguiente.click(timeout=self.timeout)
            except Error as exc:
                raise PortalError('paginacion_no_confirmada') from exc

    def scan_all(self, page, user, options: Options) -> None:
        pendiente = None
        paginacion = False
        listado_confirmado = False
        for clave, nombre, tema in self.categorias:
            try:
                frame, tabla = self.listado_categoria(page, clave, nombre, tema)
                listado_confirmado = True
                if tabla is None:
                    continue
                if clave == 'orientacion':
                    self.recorrer_orientaciones(frame, tabla, options)
                    continue
                self.guardar_filas(self.filas_listado(tabla, clave), clave, options)
                paginacion |= bool(visible(frame, NEXT))
            except PortalError as exc:
                if str(exc) == 'sunafil_retorno:conexion_reiniciada':
                    raise
                if pendiente is None:
                    pendiente = (clave, str(exc))
            except Error:
                if pendiente is None:
                    pendiente = (clave, 'listado_no_confirmado')
        if pendiente:
            if (not listado_confirmado and pendiente[1] == 'opcion_no_detectada'
                    and self.retorno and self.retorno != 'documento_recibido'):
                raise PortalError(f'sunafil_retorno:{self.retorno}')
            raise PortalError(f'sunafil_categorias_pendientes:{pendiente[0]}:{pendiente[1]}')
        if any(fila.get('sunafil_datos', {}).get('archivos_pendientes') for fila in options.rows):
            raise PortalError('sunafil_adjuntos_pendientes')
        if paginacion:
            raise PortalError('sunafil_paginacion_pendiente')
