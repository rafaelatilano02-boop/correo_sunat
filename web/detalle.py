"""Importación individual por bandeja y código, independiente del barrido de altas."""
import base64
import hashlib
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
    nombre = re.sub(r'[/\\:\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]', '_', download.suggested_filename)[-180:]
    ext = nombre.lower().rsplit('.', 1)[-1]
    if not oficial(download.url) or ext not in ('pdf','zip','xml','txt'):
        raise ValueError()
    path = download.path()
    if not path or not 0 < path.stat().st_size <= 8 * 1024 * 1024:
        raise ValueError()
    data = path.read_bytes()
    if ext == 'pdf' and (not data.startswith(b'%PDF-') or b'%%EOF' not in data[-1024:]):
        raise ValueError()
    if ext == 'zip' and not data.startswith(b'PK\x03\x04'):
        raise ValueError()
    if ext in ('xml','txt') and (b'\0' in data or re.search(br'<(?:html|!doctype html|script)\b',data[:1024],re.I)):
        raise ValueError()
    return nombre, hashlib.sha256(data).hexdigest(), len(data), base64.b64encode(data).decode('ascii')


def extraer(frame, row, item):
    if not oficial(frame.url) or row.get_attribute('id') != item['code']:
        raise PortalError('detalle_no_confirmado')
    container = frame.locator('iframe#contenedorMensaje')
    selected = row.evaluate("li => li.classList.contains('selected')")
    previous = None
    if not selected:
        if container.count() == 1:
            old = container.element_handle().content_frame()
            if old:
                previous = old.evaluate_handle('document')
        row.locator('a.linkMensaje').first.click()
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            if previous:
                try:
                    if previous.evaluate('d => d === document'):
                        time.sleep(.1)
                        continue
                except Error:
                    previous = None
            if container.count() == 1 and row.evaluate("li => li.classList.contains('selected')"):
                detail = container.element_handle().content_frame()
                if detail and oficial(detail.url) and detail.evaluate("document.readyState === 'complete'"):
                    text = detail.locator('body').inner_text(timeout=1000).strip()
                    if text and not detail.locator('input[type=password]').count():
                        break
        except Error:
            pass
        time.sleep(.1)
    else:
        raise PortalError('detalle_no_confirmado')
    if len(text) > 500000 or row.get_attribute('id') != item['code']:
        raise PortalError('detalle_no_confirmado')
    files = {}
    controls = detail.locator('a[download], a[href$=".pdf" i], a[href$=".zip" i], a[href$=".xml" i], '
                              'a[href$=".txt" i], :is(a,button)[title*="descargar" i], '
                              ':is(a,button):has(.fa-download), :is(a,button):text-is("Descargar")')
    candidates = [n for n in controls.all() if n.is_visible()]
    partial = len(candidates) > 10 or (item['attached'] and not candidates)
    for n in candidates[:10]:
        try:
            href = n.evaluate("el => el.href || ''")
            if href and not href.startswith('javascript:') and not oficial(href):
                partial = True
                continue
            with frame.page.expect_download(timeout=12000) as event:
                n.click(timeout=4000)
            file = archivo(event.value)
            files[file[1]] = file
        except (Error, ValueError, OSError):
            partial = True
    return text, list(files.values()), partial


def importar(provider, user, opts, target):
    result = None

    def visitar(frame, row, item):
        nonlocal result
        if (item['tipo_bandeja'], item['code']) == target:
            result = extraer(frame, row, item)
            raise Encontrado()

    opts.on_row = visitar
    try:
        provider.fetch_notifications(user, opts)
    except Encontrado:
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
        sql('INSERT INTO documento_detalles (documento_id,cuerpo,importado_at,incompleto) VALUES (?,?,CURRENT_TIMESTAMP,?)',
            (documento,cuerpo,int(partial)))
        for file in files:
            if not sql('SELECT id FROM documento_archivos WHERE documento_id=? AND sha256=?', (documento,file[1])):
                sql('INSERT INTO documento_archivos (documento_id,nombre,sha256,bytes,contenido) VALUES (?,?,?,?,?)',
                    (documento,*file))
        if files:
            sql('UPDATE documentos SET adjunto=1 WHERE id=?', (documento,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
