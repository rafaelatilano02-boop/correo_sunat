"""Diagnóstico manual de solo lectura. No usa BD ni el almacén de credenciales."""
import json
import argparse
import re
from collections import deque
import time
from urllib.parse import urlsplit
from playwright.sync_api import Error, Request, sync_playwright
from src.config import ROOT, login_url
from src.scraper.providers.sunat_buzon import Sunat

def classify(body: bytes) -> dict:
    """Solo devuelve recuentos y señales de esquema, nunca nombres ni valores."""
    result = {}
    try:
        root = json.loads(body)
    except (ValueError, RecursionError):
        count = len(re.findall(rb"""<a\b[^>]*\blinkMensaje\b""", body, re.I))
        if count:
            result["enlaces_mensaje"] = count
        return result
    pending = [root]
    while pending:
        node = pending.pop()
        if isinstance(node, list):
            if node and all(isinstance(row, dict) for row in node):
                result["filas_objetos"] = max(len(node), result.get("filas_objetos", 0))
            pending.extend(node)
        elif isinstance(node, dict):
            for key, child in node.items():
                for pattern, label in (("leid|lectura|readstatus", "campo_lectura"),
                                       ("asunto|subject", "campo_asunto"),
                                       ("pagin|totalreg|totalfil", "campo_paginacion")):
                    if re.search(pattern, key, re.I):
                        result[label] = True
                if isinstance(child, (dict, list)):
                    pending.append(child)
    return result

REPORT = ROOT / "storage" / "sunat_lectura.json"

# Solo estructura, etiquetas conocidas e indicadores acotados de lectura.
STRUCTURE = r"""() => {
  const shape = n => {
    const safe = s => /^[a-zA-Z_-]{1,48}$/.test(s);
    return n.localName + (safe(n.id) ? '#' + n.id : '') +
      [...n.classList].filter(safe).slice(0,5).map(c=>'.'+c).join('');
  };
  const visible = n => n.getClientRects().length > 0;
  // El diseño móvil puede desplazar un panel entero fuera del marco.
  const enPantalla = n => {
    const r = n.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (x < 0 || x >= innerWidth || y < 0 || y >= innerHeight) return false;
    return n.contains(document.elementFromPoint(x, y));
  };
  const all = s => [...document.querySelectorAll(s)].filter(visible);
  const login = ['#txtRuc','#txtUsuario','#txtContrasena','#btnAceptar'].filter(
    s => all(s).length);
  if (login.length || all('input[type=password]').length) return {login};
  const rows = all('ul#listaMensajes > *');
  const lectura = {};
  rows.forEach((row, i) => {
    const flag = row.querySelector('input[id="idLeido"]')?.value.trim() || '';
    const code = /^(0|1|2|s|n|si|no|true|false|l|nl)$/i.test(flag) ? flag : 'desconocido';
    const link = row.querySelector('a.linkMensaje');
    const weight = link ? getComputedStyle(link).fontWeight : '?';
    const group = code + '/peso-' + weight;
    (lectura[group] ||= []).push(i + 1);
  });
  const paginacion = all('button.nextCorreo').map(button => {
    let node = button.parentElement;
    let rango = null;
    for (let i = 0; i < 5 && node; i++, node = node.parentElement) {
      if (node.querySelector('#listaMensajes, #contenedorMensaje')) break;
      const match = node.innerText.match(/\b\d+\s*[-–—]\s*\d+\s+de\s+\d+\b/i);
      if (match) { rango = match[0]; break; }
    }
    const rect = button.getBoundingClientRect();
    return {rango, deshabilitado: button.matches(':disabled, .disabled, [aria-disabled="true"]'),
            centroEnPantalla: enPantalla(button), x: Math.round(rect.left), y: Math.round(rect.top)};
  });
  const describe = n => ({
    selector: shape(n),
    attrs: n.getAttributeNames().filter(a => /^(data-[a-z-]+|id|title|name|role|aria-label)$/.test(a)),
    fecha: /^\s*\d{2}[/.-]\d{2}[/.-]\d{4}/.test(n.innerText || ''),
    textoDirecto: [...n.childNodes].some(c => c.nodeType === 3 && c.textContent.trim().length > 0)
  });
  return {
    cantidad: rows.length,
    ancho: innerWidth,
    seleccionadas: rows.filter(r => r.classList.contains('selected')).length,
    detalle: [...document.querySelectorAll('iframe#contenedorMensaje')].map(n => ({
      centroEnPantalla: enPantalla(n),
      fuenteAsignada: !!n.getAttribute('src') && n.getAttribute('src') !== 'about:blank'
    })),
    lectura,
    paginacion,
    muestra: rows.slice(0,2).map(r => [r,...r.querySelectorAll('*')].slice(0,40).map(describe)),
    controles: all('button,a,li').filter(n => /siguiente|anterior|next|prev/i.test(
      shape(n) + ' ' + (n.title || ''))).map(shape).slice(0,12),
    frames: all('iframe,frame').map(shape),
    menu: all('a,button,[role=menuitem]').filter(n =>
      /^buz[oó]n electr[oó]nico$/i.test(n.innerText?.trim())).map(shape),
    tables: all('table,[role=grid]').slice(0,15).map(t => ({
      selector: shape(t),
      headers: [...t.querySelectorAll('th')].slice(0,20).map(h =>
        h.innerText.trim().match(/^(asunto|fecha|estado|lectura|adjunto|código|número|tipo|mensaje|fecha de emisión|fecha de depósito|acciones)$/i)?.[0] || '-'),
      cells: [...(t.querySelector('tbody tr')?.children || [])].slice(0,20).map(shape)
    })),
    lists: all('[id],[class]').filter(n => /buzon|mensaje|inbox|notific|pagin|mailbox/i.test(
      shape(n))).map(shape).filter((v,i,a)=>a.indexOf(v)===i).slice(0,30)
  };
}"""

def report(status: str, frames: list) -> None:
    tmp = REPORT.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(estado=status, frames=frames), ensure_ascii=False, indent=2),
                   encoding="utf8")
    tmp.replace(REPORT)

def main() -> None:
    global REPORT
    parser = argparse.ArgumentParser()
    parser.add_argument("--movil", action="store_true")
    parser.add_argument("--diagnostico", action="store_true")
    args = parser.parse_args()
    mobile = args.movil
    if args.diagnostico:
        REPORT = ROOT / "storage" / "sunat_estructura.json"
    if mobile:
        REPORT = ROOT / "storage" / "sunat_movil.json"
    REPORT.parent.mkdir(exist_ok=True)
    report("iniciando", [])
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False)
        try:
            device = {"viewport": {"width":1366,"height":820}}
            if mobile:
                device = {**pw.devices["Pixel 5"], "viewport": {"width":390,"height":844},
                          "screen": {"width":390,"height":844}}
            ctx = browser.new_context(accept_downloads=False, **device)
            events = deque(maxlen=120)
            pending = {}
            finished = deque(maxlen=40)
            inbox = None
            start = time.monotonic()

            def observe(request: Request) -> None:
                if inbox is None or request.resource_type not in ("document", "xhr", "fetch"):
                    return
                try:
                    frame = request.frame
                    if frame != inbox and frame.parent_frame != inbox:
                        return
                    origin = urlsplit(request.url)
                    if origin.scheme != "https" or not ("." + (origin.hostname or "")).endswith(".sunat.gob.pe"):
                        return
                    event = dict(ms=round((time.monotonic()-start)*1000),
                                       marco="lista" if frame == inbox else "hijo",
                                       tipo=request.resource_type,
                                       metodo=request.method if request.method in ("GET","POST") else "otro")
                    events.append(event)
                    if len(pending) >= 120:
                        pending.pop(next(iter(pending)))
                    pending[request] = event
                except Error:
                    return

            def complete(request: Request) -> None:
                event = pending.pop(request, None)
                if event is not None:
                    event["fin_ms"] = round((time.monotonic()-start)*1000)
                    finished.append((request, event))

            if args.diagnostico:
                ctx.on("request", observe)
                ctx.on("requestfinished", complete)
                ctx.on("requestfailed", lambda r: pending.pop(r, None))
            page = ctx.new_page()
            try:
                page.goto(login_url("sunat"), wait_until="domcontentloaded", timeout=45000)
            except Error:
                report("revisar_navegacion", [])
            last = []
            previous = None
            while browser.is_connected() and ctx.pages:
                while finished:
                    req, event = finished.popleft()
                    try:
                        response = req.response()
                        if not response:
                            continue
                        event["estado"] = response.status
                        if event["marco"] != "lista" or event["tipo"] == "document":
                            continue
                        mime = (response.header_value("content-type") or "").lower()
                        if not any(t in mime for t in ("json", "text/html", "text/plain")):
                            continue
                        if req.sizes()["responseBodySize"] > 1000000:
                            continue
                        body = response.body()
                        if len(body) <= 2000000:
                            event.update(classify(body))
                        del body
                    except (Error, ValueError):
                        event["sin_clasificar"] = True
                frames = []
                for tab in ctx.pages:
                    for frame in tab.frames:
                        url = urlsplit(frame.url)
                        if url.scheme != "https" or not ("." + (url.hostname or "")).endswith(".sunat.gob.pe"):
                            continue
                        try:
                            data = frame.evaluate(STRUCTURE)
                            if args.diagnostico and data.get("cantidad"):
                                inbox = frame
                                counts = {k:len(v) for k,v in data["lectura"].items()}
                                state = (data["paginacion"], counts)
                                if previous != state:
                                    events.append(dict(ms=round((time.monotonic()-start)*1000),
                                                       tipo="vista", indicadores=counts,
                                                       rangos=[p["rango"] for p in data["paginacion"]]))
                                    previous = state
                                data = {k: data[k] for k in ("cantidad", "seleccionadas", "paginacion", "detalle")}
                                data["actividad"] = [dict(e) for e in events]
                            data["menu_actual"] = frame.locator(Sunat.menu).count()
                            data["tabla_actual"] = frame.locator(Sunat.tables).count()
                            frames.append(data)
                        except Error:
                            continue
                if frames != last:
                    report("visible" if frames else "sin_frame_sunat", frames)
                    last = frames
                if ctx.pages:
                    ctx.pages[0].wait_for_timeout(500 if args.diagnostico else 2100)
        finally:
            browser.close()

if __name__ == "__main__":
    try:
        main()
    except Error:
        report("cerrado_o_error_de_navegacion", [])
