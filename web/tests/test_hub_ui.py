"""Medidas del resumen con contenido ficticio, sin consultar la base local."""
import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright


class ResumenVisual(unittest.TestCase):
    def test_resumen_ocupa_el_ancho_disponible(self):
        css = (Path(__file__).resolve().parents[1] / 'public/panel.css').read_text(encoding='utf-8')
        html = f'''<style>{css}</style><aside><div class="brand">Signum SOL</div></aside>
            <main class="workspace"><h1>Resumen</h1><div class="hub-stats">
            <article class="card"><strong>3</strong><span>Correos</span></article>
            <article class="card"><strong>2</strong><span>Clientes</span></article>
            <article class="card"><strong>0</strong><span>Incidencias</span></article>
            </div><h2>Clientes</h2><div class="card hub-list">Cliente ficticio</div></main>'''
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={'width': 1440, 'height': 900})
            page.set_content(html)
            self.assertGreater(page.locator('main').bounding_box()['width'], 900)
            page.set_viewport_size({'width': 390, 'height': 844})
            self.assertGreater(page.locator('main').bounding_box()['width'], 350)
            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), 390)
            browser.close()
