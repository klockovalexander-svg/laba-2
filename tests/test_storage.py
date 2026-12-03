import io
import runpy
import sys
import types
import unittest
from contextlib import nullcontext, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.request import urlopen
from http.server import HTTPServer
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import storage  # noqa: E402
from server import MatrixHandler  # noqa: E402


class TestStorage(unittest.TestCase):
    def test_save_and_read(self):
        matrix = Mock(id=1, size=1)
        matrix.matrixelement_set.order_by.return_value = [
            types.SimpleNamespace(row_number=1, value=5)
        ]
        matrix.comparisonresult = types.SimpleNamespace(main_sum=5, side_sum=5)
        with patch.object(storage.transaction, 'atomic', return_value=nullcontext()):  # noqa: E501
            with patch.object(storage.Matrix.objects, 'create', return_value=matrix):  # noqa: E501
                with patch.object(storage.Matrix.objects, 'get', return_value=matrix):  # noqa: E501
                    with patch.object(storage.MatrixElement.objects, 'create') as element:  # noqa: E501
                        with patch.object(storage.ComparisonResult.objects, 'create'):  # noqa: E501
                            self.assertEqual(
                                storage.save_result([[5]], 5, 5), 1)
                            self.assertEqual(
                                storage.read_result(1), ([[5]], 5, 5))
                            element.assert_called_once()

    def test_history_endpoint(self):
        server = HTTPServer(('127.0.0.1', 0), MatrixHandler)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            with patch.object(storage, 'read_result', return_value=([[5]], 5, 5)):  # noqa: E501
                with urlopen(f'http://127.0.0.1:{server.server_port}/history/1') as response:  # noqa: E501
                    self.assertIn(b'"matrix": [[5]]', response.read())
        finally:
            server.shutdown()
            thread.join()
            server.server_close()

    def test_client_reads_history(self):
        path = Path(__file__).resolve().parents[1] / 'src' / 'main.py'
        response = io.BytesIO(
            b'{"matrix": [[5]], "main_sum": 5, "side_sum": 5}')
        output = io.StringIO()
        with patch('sys.argv', ['main.py', '1']):
            with patch('urllib.request.urlopen', return_value=response):
                with redirect_stdout(output):
                    with self.assertRaises(SystemExit):
                        runpy.run_path(str(path), run_name='__main__')
        self.assertIn('Матрица: [[5]]', output.getvalue())
