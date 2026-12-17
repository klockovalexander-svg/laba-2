import io
import sys
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import crm_client as client  # noqa: E402
import crm_mock_server as crm  # noqa: E402


class TestDuplicates(unittest.TestCase):
    def setUp(self):
        self.db = {"contacts": [], "deals": []}
        self.enterContext(patch.object(crm, "CRM_DB", self.db))
        server = crm.HTTPServer(("127.0.0.1", 0), crm.MockCRMHandler)
        self.addCleanup(server.server_close)
        url = f"http://127.0.0.1:{server.server_port}"
        self.enterContext(patch.object(client, "CRM_URL", url))
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.enterContext(patch.object(client, "read_result",
                                       return_value=([[5]], 5, 5)))
        self.enterContext(patch("logging.basicConfig"))

    def submit(self, email="a@example.org", matrix="11"):
        with patch("builtins.input", side_effect=[matrix, "Test", email]):
            with redirect_stdout(io.StringIO()):
                client.main()

    def test_repeat(self):
        self.submit()
        with self.assertLogs(level="INFO") as logs:
            self.submit(" A@Example.org ")
        self.assertIn("Повторная отправка пропущена", logs.output[-1])
        self.assertEqual(len(self.db["contacts"]), 1)
        self.assertEqual(len(self.db["deals"]), 1)

    def test_new_matrix(self):
        self.submit()
        self.submit(matrix="12")
        self.assertEqual(len(self.db["contacts"]), 1)
        self.assertEqual([(r["CONTACT_ID"], r["MATRIX_ID"])
                          for r in self.db["deals"]], [(1, 11), (1, 12)])

    def test_other_client(self):
        self.submit()
        self.submit("b@example.org")
        self.assertEqual([r["CONTACT_ID"] for r in self.db["deals"]], [1, 2])

    def test_unavailable_database(self):
        with patch.object(client, "exchange", return_value={}), \
                patch.object(client, "send_request") as post, \
                self.assertLogs(level="ERROR"):
            self.submit()
            post.assert_not_called()
