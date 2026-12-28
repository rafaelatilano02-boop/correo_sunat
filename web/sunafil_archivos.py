"""Recuperación de adjuntos directos del listado de Acciones Previas."""
from email.message import Message
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit

from playwright.sync_api import Error

from web.detalle import validar_archivo


class AdjuntosSunafil:
    def __init__(self):
        self.restante = 32 * 1024 * 1024

    def __call__(self, celda):
        controles = celda.locator('a:visible, button:visible, [role="button"]:visible')
        enlaces = controles.evaluate_all("""nodos => nodos.map(el =>
            [el.href || '', el.getAttribute('href') || '', el.getAttribute('download')])""")
        archivos = []
        pendientes = False
        for url, href, descarga in enlaces:
            destino = urlsplit(url)
            nombre = PurePosixPath(unquote(destino.path)).name
            if (not href or href.startswith('#') or destino.scheme != 'https'
                    or destino.netloc != 'casillaelectronica.sunafil.gob.pe'
                    or (descarga is None and not nombre.lower().endswith(('.pdf', '.txt', '.xml', '.zip')))):
                pendientes = True
                continue
            limite = min(self.restante, 8 * 1024 * 1024)
            if not limite:
                pendientes = True
                break
            respuesta = None
            try:
                respuesta = celda.page.context.request.get(url, max_redirects=0, timeout=8000)
                longitud = int(respuesta.headers.get('content-length', '0'))
                if not respuesta.ok or longitud > limite:
                    pendientes = True
                    continue
                cabecera = Message()
                cabecera['Content-Disposition'] = respuesta.headers.get('content-disposition', '')
                data = respuesta.body()
                if len(data) > limite:
                    pendientes = True
                    continue
                archivo = validar_archivo(descarga or cabecera.get_filename() or nombre, data)
                archivos.append(archivo)
                self.restante -= archivo[2]
            except (Error, ValueError, TypeError):
                pendientes = True
            finally:
                if respuesta is not None:
                    respuesta.dispose()
        return archivos, pendientes
