"""Importación individual por bandeja y código, independiente del barrido de altas."""
import base64
import hashlib
import json
import secrets
import re
import time
from urllib.parse import urlsplit

from playwright.sync_api import Error
from src.scraper.base_provider import PortalError


class Encontrado(Exception):
    """Finaliza el recorrido al recuperar el documento solicitado."""


def oficial(url):
    parsed = urlsplit(url)
    return parsed.scheme == 'https' and (parsed.hostname or '').endswith('.sunat.gob.pe')


def archivo(download):
    if not oficial(download.url.removeprefix('blob:')):
        raise ValueError()
    path = download.path()
    if not path or not 0 < path.stat().st_size <= 8 * 1024 * 1024:
        raise ValueError()
    return validar_archivo(download.suggested_filename, path.read_bytes())


def validar_archivo(nombre, data):
    nombre = re.sub(r'[/\\:\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]', '_', nombre)[-180:].strip()
    if data.startswith(b'%PDF-'):
        if nombre.lower().endswith('.txt.pdf'):
            nombre = nombre[:-8] + '.pdf'
        elif not nombre.lower().endswith('.pdf'):
            nombre = 'adjunto.pdf'
    elif nombre.lower().endswith('.pdf') and data and b'\0' not in data and not re.search(
            br'[\x01-\x08\x0b\x0c\x0e-\x1f]', data):
        # Algunos avisos entregan texto con nombre *.txt.pdf. No hacer pasar ese texto por PDF.
        base = nombre[:-4]
        nombre = base if base.lower().endswith('.txt') else base + '.txt'
    ext = nombre.lower().rsplit('.', 1)[-1]
    if not 0 < len(data) <= 8 * 1024 * 1024 or ext not in ('pdf','zip','xml','txt'):
        raise ValueError()
    if ext == 'pdf' and (not data.startswith(b'%PDF-') or b'%%EOF' not in data[-1024:]):
        raise ValueError()
    if ext == 'zip' and not data.startswith(b'PK\x03\x04'):
        raise ValueError()
    if ext in ('xml','txt') and (b'\0' in data or re.search(br'<(?:html|!doctype html|script)\b',data[:1024],re.I)):
        raise ValueError()
    return nombre, hashlib.sha256(data).hexdigest(), len(data), base64.b64encode(data).decode('ascii')


def descargar(page, control):
    href = control.evaluate("el => el.href || ''")
    if href and not href.startswith('javascript:') and not oficial(href.removeprefix('blob:')):
        raise ValueError()
    downloads, pdfs, opened = [], [], []

    def popup(p):
        opened.append(p)
        p.on('download', downloads.append)

    def respuesta(response):
        if (response.ok and oficial(response.url)
                and response.headers.get('content-type','').split(';')[0].strip() == 'application/pdf'
                and 'attachment' not in response.headers.get('content-disposition','').lower()):
            pdfs.append(response)

    context = page.context
    recibir = downloads.append
    page.on('download', recibir)
    page.on('popup', popup)
    context.on('response', respuesta)
    try:
        control.click(timeout=4000, no_wait_after=True)
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            if downloads:
                return archivo(downloads[0])
            if pdfs:
                response = pdfs.pop(0)
                try:
                    if int(response.headers.get('content-length','0')) <= 8 * 1024 * 1024:
                        return validar_archivo('adjunto.pdf', response.body())
                except Error:
                    pass
            page.wait_for_timeout(100)
        raise ValueError()
    finally:
        page.remove_listener('download', recibir)
        page.remove_listener('popup', popup)
        context.remove_listener('response', respuesta)
        for p in opened:
            if not p.is_closed():
                p.close()


def posicion_enlace(control, texto):
    # Identificar la ocurrencia exacta aunque dos enlaces se llamen "aquí".
    marca = secrets.token_hex(12)
    marcado = control.evaluate("""(el, marca) => {
        const inicio = document.createTextNode(marca), fin = document.createTextNode(marca);
        try {
            el.prepend(inicio);
            el.append(fin);
            return (el.closest('#contenedorMensaje') || document.body).innerText;
        } finally { inicio.remove(); fin.remove(); }
    }""", marca)
    partes = marcado.split(marca)
    if len(partes) != 3 or ''.join(partes).strip() != texto:
        return None
    antes, etiqueta, _ = partes
    visible = etiqueta.strip()
    if not visible:
        return None
    prefijo = (antes + etiqueta[:etiqueta.index(visible)]).lstrip()
    # PHP substr trabaja en bytes UTF-8.
    return len(prefijo.encode()), len(visible.encode())


def extraer(frame, row, item):
    if not oficial(frame.url) or row.get_attribute('id') != item['code']:
        raise PortalError('detalle_no_confirmado')
    container = frame.locator('iframe#contenedorMensaje')
    directo = frame.locator('div#contenedorMensaje.contentDiv')
    selected = row.evaluate("li => li.classList.contains('selected')")
    previous = None
    texto_anterior = ''
    directo_anterior = ''
    if not selected:
        try:
            if directo.count() == 1:
                directo_anterior = directo.inner_text(timeout=1000).strip()
        except Error:
            pass
        if container.count() == 1:
            old = container.element_handle().content_frame()
            if old:
                previous = old.evaluate_handle('document')
                texto_anterior = old.evaluate("document.body?.innerText || ''").strip()
        row.locator('a.linkMensaje').first.click(timeout=4000)
    deadline = time.monotonic() + 15
    etapa = 'iframe_ausente'
    ultima_excepcion = None
    candidato = None
    cambio_desde = None
    while time.monotonic() < deadline:
        try:
            if previous:
                try:
                    if previous.evaluate('d => d === document'):
                        etapa = 'documento_anterior'
                        actual = previous.evaluate("d => document.body?.innerText || ''").strip()
                        if not actual or actual == texto_anterior or re.match(r'^cargando\b', actual, re.I):
                            time.sleep(.1)
                            continue
                        if actual != candidato:
                            candidato, cambio_desde = actual, time.monotonic()
                        if time.monotonic() - cambio_desde < .8:
                            time.sleep(.1)
                            continue
                except Error as exc:
                    ultima_excepcion = exc
                    previous = None
            etapa = 'consulta_iframe_fallida'
            cantidad_iframes = container.count()
            if cantidad_iframes == 0:
                etapa = 'iframe_ausente'
                if directo.count() == 1 and row.evaluate("li => li.classList.contains('selected')"):
                    etapa = 'contenedor_directo_sin_codigo'
                    codigo_detalle = frame.locator('input#idCodigoDetalle')
                    if codigo_detalle.count() == 1 and codigo_detalle.input_value() == item['code']:
                        etapa = 'cuerpo_directo_vacio'
                        actual = directo.inner_text(timeout=1000).strip()
                        if actual and (selected or actual != directo_anterior) and not re.match(r'^cargando\b', actual, re.I):
                            if actual != candidato:
                                candidato, cambio_desde = actual, time.monotonic()
                            if time.monotonic() - cambio_desde >= .8:
                                text, detail = actual, directo
                                break
            if cantidad_iframes > 1:
                etapa = 'iframe_ambiguo'
            if cantidad_iframes == 1:
                etapa = 'fila_sin_seleccionar'
            if cantidad_iframes == 1 and row.evaluate("li => li.classList.contains('selected')"):
                etapa = 'frame_sin_contenido'
                detail = container.element_handle().content_frame()
                if detail and oficial(detail.url) and detail.evaluate("document.readyState === 'complete'"):
                    etapa = 'cuerpo_vacio'
                    text = detail.locator('body').inner_text(timeout=1000).strip()
                    if text and not detail.locator('input[type=password]').count():
                        break
        except Error as exc:
            ultima_excepcion = exc
        time.sleep(.1)
    else:
        raise PortalError(f'detalle_no_confirmado:{etapa}') from ultima_excepcion
    if len(text) > 500000 or row.get_attribute('id') != item['code']:
        raise PortalError('detalle_no_confirmado')
    files = {}
    controls = detail.locator('a[href^="javascript:" i][href*="descarg" i][href*="archivo" i], '
                              'a[download], a[href$=".pdf" i], a[href$=".zip" i], a[href$=".xml" i], '
                              'a[href$=".txt" i], :is(a,button)[title*="descargar" i], '
                              ':is(a,button):has(.fa-download), :is(a,button):text-is("Descargar")')
    # SOL presenta la lista de archivos en el frame padre, al lado del iframe del texto.
    externos = frame.locator('ul#listArchivosAdjuntos > li a:visible, ul.listArchivosAdjuntos > li a:visible')
    if item['attached'] and not externos.count() and not controls.count():
        try:
            externos.first.wait_for(state='visible', timeout=1200)
        except Error:
            pass
    candidates = [(n, 'adjunto') for n in externos.all()]
    candidates.extend((n, 'enlace') for n in controls.all() if n.is_visible())
    partial = len(candidates) > 10 or (item['attached'] and not candidates)
    for n, origen in candidates[:10]:
        try:
            if row.evaluate("li => li.classList.contains('selected') && li.id", timeout=2000) != item['code']:
                raise PortalError('detalle_no_confirmado')
            posicion = posicion_enlace(n, text) if origen == 'enlace' else None
            file = descargar(frame.page, n)
            registro = files.setdefault(file[1], (*file, origen, []))
            if posicion:
                registro[5].append(posicion)
        except (Error, ValueError, OSError):
            partial = True
    return text, list(files.values()), partial


def importar(provider, user, opts, target):
    result = None
    fallo = None

    def visitar(frame, row, item):
        nonlocal result, fallo
        if (item['tipo_bandeja'], item['code']) == target:
            try:
                result = extraer(frame, row, item)
            except Exception as exc:
                fallo = exc
            raise Encontrado()

    opts.on_row = visitar
    try:
        provider.fetch_notifications(user, opts)
    except Encontrado:
        if fallo is not None:
            raise fallo
        return result
    raise PortalError('documento_no_encontrado')


def guardar_detalle(conn, maria, cliente, documento, target, result):
    cuerpo, files, partial = result
    cur = conn.cursor()

    def sql(q, args):
        cur.execute(q.replace('?', '%s') if maria else q, args)
        return cur.fetchone() if q.startswith('SELECT') else None

    try:
        cur.execute('START TRANSACTION' if maria else 'BEGIN IMMEDIATE')
        if not sql("""SELECT d.id FROM documentos d JOIN clientes c ON c.id=d.cliente_id
            WHERE d.id=? AND d.cliente_id=? AND d.entidad='SUNAT' AND d.bandeja=? AND d.codigo=?
            AND c.archivado_at IS NULL""" + (' FOR UPDATE' if maria else ''), (documento,cliente,*target)):
            raise PortalError('documento_no_disponible')
        sql('DELETE FROM documento_detalles WHERE documento_id=?', (documento,))
        enlaces = sorted((inicio, largo, file[1]) for file in files if len(file)>5
                         for inicio, largo in file[5])
        sql('INSERT INTO documento_detalles (documento_id,cuerpo,importado_at,incompleto,enlaces_revisados,enlaces) VALUES (?,?,CURRENT_TIMESTAMP,?,1,?)',
            (documento,cuerpo,int(partial),json.dumps(enlaces)))
        for file in files:
            if not sql('SELECT id FROM documento_archivos WHERE documento_id=? AND sha256=?', (documento,file[1])):
                sql('INSERT INTO documento_archivos (documento_id,nombre,sha256,bytes,contenido,origen) VALUES (?,?,?,?,?,?)',
                    (documento,*file[:4],file[4] if len(file)>4 else 'adjunto'))
        if files:
            sql('UPDATE documentos SET adjunto=1 WHERE id=?', (documento,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
