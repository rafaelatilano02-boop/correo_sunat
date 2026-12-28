import unittest
from unittest.mock import Mock

from web.detalle import validar_archivo
from web.sunafil_archivos import AdjuntosSunafil


class ArchivosTest(unittest.TestCase):
    def test_txt_con_sufijo_pdf_se_guarda_como_txt(self):
        contenido = b"Documento de texto de SUNAT"
        nombre, _, bytes_archivo, _ = validar_archivo("aviso.txt.pdf", contenido)
        self.assertEqual(nombre, "aviso.txt")
        self.assertEqual(bytes_archivo, len(contenido))

    def test_contenido_pdf_conserva_extension_pdf(self):
        contenido = b"%PDF-1.4\n%%EOF"
        nombre, _, _, _ = validar_archivo("aviso.txt.pdf", contenido)
        self.assertEqual(nombre, "aviso.pdf")

    def test_sunafil_solo_solicita_archivos_directos_oficiales(self):
        celda = Mock()
        oficial = 'https://casillaelectronica.sunafil.gob.pe/prueba.pdf'
        celda.locator.return_value.evaluate_all.return_value = [
            [oficial, '/prueba.pdf', None],
            ['https://example.invalid/ajeno.pdf', 'https://example.invalid/ajeno.pdf', 'ajeno.pdf'],
            ['javascript:mostrar()', 'javascript:mostrar()', None],
        ]
        peticion = celda.page.context.request.get
        respuesta = peticion.return_value
        respuesta.ok = True
        respuesta.headers = {'content-disposition': 'attachment; filename="requerimiento.pdf"'}
        respuesta.body.return_value = b'%PDF-1.4\n%%EOF'

        archivos, pendientes = AdjuntosSunafil()(celda)

        peticion.assert_called_once_with(oficial, max_redirects=0, timeout=8000)
        respuesta.dispose.assert_called_once()
        self.assertEqual([archivo[0] for archivo in archivos], ['requerimiento.pdf'])
        self.assertTrue(pendientes)


if __name__ == '__main__':
    unittest.main()
