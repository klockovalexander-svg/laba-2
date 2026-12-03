from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import logging
import math

# Если модуль расчёта отсутствует, сервер всё равно отвечает на GET.
try:
    from matrix import calculate_diagonals
except ModuleNotFoundError as error:
    if error.name != "matrix":
        raise
    calculate_diagonals = None
    logging.error("Calculation module is missing")


class MatrixHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        # По адресу /history/1 возвращаем сохранённую матрицу с номером 1.
        if self.path.startswith('/history/'):
            try:
                matrix_id = int(self.path.removeprefix('/history/'))
                from storage import read_result
                matrix, main_sum, side_sum = read_result(matrix_id)
            except ValueError:
                self.send_error(400, 'Invalid matrix number')
                return
            except Exception:
                logging.exception('Reading matrix failed')
                self.send_error(503, 'Reading matrix failed')
                return
            response = json.dumps({'matrix': matrix, 'main_sum': main_sum,
                                   'side_sum': side_sum}).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(response)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Server works")

    def do_POST(self):
        try:
            length = int(self.headers["Content-Length"])
            body = self.rfile.read(length)
            data = json.loads(body)
            matrix = data["matrix"]
        except (TypeError, ValueError, KeyError, UnicodeDecodeError):
            self.send_error(400, "Invalid JSON or missing matrix")
            return

        # Код 409 позволяет клиенту отдельно сообщить о несовместимой версии
        # запроса.
        if type(data.get("version")) is not int or data["version"] != 1:
            self.send_error(409, "Unsupported request version")
            return

        if not isinstance(matrix, list):
            self.send_error(400, "Matrix must be an array")
            return
        if len(matrix) == 0:
            self.send_error(400, "Matrix must not be empty")
            return

        # Модуль расчёта ожидает квадратную матрицу с конечными числами.
        for row in matrix:
            if not isinstance(row, list) or len(row) != len(matrix):
                self.send_error(400, "Matrix must be square")
                return
            for value in row:
                try:
                    valid = (type(value) in (int, float) and
                             math.isfinite(value))
                except OverflowError:
                    valid = False
                if not valid:
                    self.send_error(400, "Matrix elements must be numbers")
                    return

        if calculate_diagonals is None:
            self.send_error(503, "Calculation module unavailable")
            return

        # При сбое расчёта подробности остаются в журнале, клиент получает HTTP
        # 503.
        try:
            main_sum, side_sum = calculate_diagonals(matrix)
        except Exception:
            logging.exception("Calculation module failed")
            self.send_error(503, "Calculation module unavailable")
            return

        # Сохраняем исходную матрицу вместе с вычисленными суммами.
        try:
            from storage import save_result
            matrix_id = save_result(matrix, main_sum, side_sum)
        except Exception:
            logging.exception("Saving matrix failed")
            self.send_error(503, "Saving matrix failed")
            return

        result = {
            "matrix_id": matrix_id,
            "main_sum": main_sum,
            "side_sum": side_sum
        }
        response = json.dumps(result).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(response)


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8000), MatrixHandler)
    print("Сервер запущен")
    server.serve_forever()
