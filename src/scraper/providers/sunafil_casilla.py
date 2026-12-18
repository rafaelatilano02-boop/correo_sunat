from src.scraper.base_provider import BaseProvider

class Sunafil(BaseProvider):
    entity = "sunafil"
    # Limitar la navegación a la barra y al menú, fuera de las filas.
    menu = 'nav a:has-text("Casilla Electrónica"), aside a:has-text("Notificaciones")'
    tables = 'table#tblNotificaciones, table#tablaNotificaciones, table:has(th:has-text("Asunto"))'
