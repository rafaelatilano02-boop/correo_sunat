import unittest

from web.detalle import validar_archivo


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


if __name__ == '__main__':
    unittest.main()
