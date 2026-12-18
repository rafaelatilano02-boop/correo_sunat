import os
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pathlib import Path
from unittest import TestCase
from flask import render_template, session
from playwright.sync_api import sync_playwright
from panel import app


class InboxUI(TestCase):
    def test_theme_saved(self):
        with TemporaryDirectory() as tmp, patch("panel.theme_file", Path(tmp)/"tema.txt"):
            client = app.test_client()
            with client.session_transaction(base_url="http://127.0.0.1") as session_data:
                session_data["csrf"] = "demo"
            for name, status in [("Violeta", 204), ("otro", 400)]:
                response = client.post("/tema", base_url="http://127.0.0.1",
                                       data=dict(csrf="demo", tema=name))
                self.assertEqual(response.status_code, status)
            with app.test_request_context("/", base_url="http://127.0.0.1"):
                session["csrf"] = "demo"
                html = render_template("panel.html", clients=[], client=None, add=True)
                self.assertIn('data-theme="Violeta"', html)

    def test_mailbox(self):
        clients = [dict(ruc="00000000001", razon_social="Comercial Andina", ultimo_error_sunat=None,
                        ultima_revision_sunat=None, aviso=None, pendientes=25),
                   dict(ruc="00000000002", razon_social="Grupo del Pacífico", pendientes=0)]
        subjects = ["Resolución de intendencia", "Aviso de vencimiento", "Constancia de recepción",
                    "Comunicación informativa", "Orden de pago", "Recordatorio de declaración mensual"]
        rows = [dict(id=i, asunto=subjects[i%6], fecha_texto="18/12/2026", visto_por_humano=i%3==2,
                     tiene_adjunto=i%2==0) for i in range(31)]
        with app.test_request_context("/", base_url="http://127.0.0.1"):
            session["csrf"] = "demo"
            html = render_template("panel.html", clients=clients, client=clients[0], add=False,
                                   folders=("notificaciones","mensajes"), folder="notificaciones",
                                   rows=rows, counts={"notificaciones":{"pendientes":21,"total":31},
                                   "mensajes":{"pendientes":4,"total":7}}, busy=False)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width":1280,"height":780})
            def serve(route):
                path = route.request.url.split("/")[-1]
                if "/leido/" in route.request.url:
                    route.fulfill(json={"pending":20, "client_pending":24})
                elif path == "tema":
                    route.fulfill(status=204)
                elif path in ("panel.css", "panel.js"):
                    route.fulfill(path=Path("static") / path)
                else:
                    route.fulfill(body=html,content_type="text/html; charset=utf-8")
            page.route("**/*",serve)
            page.goto("http://127.0.0.1/")
            self.assertTrue(page.title().startswith("Signum SOL"))
            self.assertEqual(page.locator(".brand").inner_text().strip(), "Signum SOL")
            page.evaluate("document.documentElement.dataset.theme = ''")
            self.assertEqual(page.locator("aside").evaluate("el => getComputedStyle(el).backgroundColor"),
                             "rgb(17, 37, 63)")
            badge = page.locator(".chosen .client-pending")
            self.assertTrue(badge.text_content().startswith("25 "))
            self.assertEqual(page.locator(".client-pending:visible").count(), 1)
            if os.getenv("PREVIEW_UI"):
                page.screenshot(path="storage/demo-panel.png")
            self.assertEqual(page.get_by_role("searchbox").count(),2)
            self.assertEqual(page.locator("article:visible").count(),25)
            page.get_by_label("Página siguiente").click()
            self.assertEqual(page.locator("article:visible").count(),6)
            search=page.get_by_label("Buscar en la bandeja")
            search.fill("resolucion")
            colors = set()
            for theme in ("Azul", "Esmeralda", "Violeta", "Terracota", "Nocturno"):
                page.get_by_label("Tema", exact=True).select_option(label=theme)
                colors.add(page.locator("aside").evaluate("el => getComputedStyle(el).backgroundColor"))
            self.assertEqual(len(colors), 5)
            self.assertEqual(page.locator("article:visible").count(),6)
            page.get_by_role("button",name="Marcar leído").first.click()
            page.get_by_text("20 sin leer",exact=True).wait_for(timeout=2000)
            self.assertTrue(badge.text_content().startswith("24 "))
            self.assertEqual(search.input_value(), "resolucion")
            page.get_by_role("button",name="Con adjunto").click()
            search.fill("vencimiento")
            self.assertTrue(page.get_by_text("Sin coincidencias",exact=True).is_visible())
            page.get_by_role("button",name="Limpiar filtros").click()
            page.get_by_role("button",name="Sin leer",exact=True).click()
            self.assertEqual(page.locator("article:visible").count(),20)
            page.get_by_label("Buscar cliente").fill("pacifico")
            self.assertEqual(page.locator(".client:visible").count(),1)
            page.set_viewport_size({"width":375,"height":780})
            if os.getenv("PREVIEW_UI"):
                page.screenshot(path="storage/demo-movil.png")
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            browser.close()
