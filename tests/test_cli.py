from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import main
from src.scraper.base_provider import PortalError

class TestRun(TestCase):
    def test_dry_and_failure(self):
        with TemporaryDirectory() as tmp, patch.object(main, "ROOT", Path(tmp)), \
                patch.object(main, "db") as db, patch.object(main.Sunafil, "fetch_notifications") as fetch:
            db.known.return_value = {}
            ruc = "20123456789"
            self.assertTrue(main.run("sunafil", ruc, True))
            db.finish.assert_not_called()
            fetch.side_effect = PortalError("usuario_bloqueado")
            self.assertFalse(main.run("sunafil", ruc, False))
            db.finish.assert_called_once()
            args = db.finish.call_args.args
            self.assertEqual(args[:2], ("sunafil", ruc))
            self.assertEqual(args[3:], ("error", "usuario_bloqueado", []))
