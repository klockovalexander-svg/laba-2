from http.server import BaseHTTPRequestHandler, HTTPServer
import json


# Хранилище клиентов и заявок
CRM_DB = {
    "contacts": [],
    "deals": []
}


class MockCRMHandler(BaseHTTPRequestHandler):

    # Отправка ответа в формате JSON
    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header(
            "Content-Type", "application/json; charset=utf-8"
        )
        self.end_headers()

        self.wfile.write(
            json.dumps(
                data, ensure_ascii=False, indent=4
            ).encode("utf-8")
        )

    # Получение содержимого CRM
    def do_GET(self):
        self.send_json({
            "status": "CRM работает",
            "database": CRM_DB
        })

    # Обработка входящих запросов
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))

        try:
            raw = self.rfile.read(length).decode("utf-8")
            payload = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            self.send_json({"error": "Некорректный JSON"}, 400)
            return

        if not isinstance(payload, dict):
            self.send_json({"error": "Ожидается объект JSON"}, 400)
            return

        fields = payload.get("fields", payload)

        if not isinstance(fields, dict):
            self.send_json({"error": "Некорректные поля"}, 400)
            return

        # Создание карточки клиента
        if self.path == "/crm.contact.add":
            new_id = len(CRM_DB["contacts"]) + 1
            record = {**fields, "ID": new_id}

            CRM_DB["contacts"].append(record)

            print(f"Создан клиент ID={new_id}")
            self.send_json({"result": new_id})

        # Создание заявки
        elif self.path == "/crm.deal.add":
            new_id = len(CRM_DB["deals"]) + 1
            record = {**fields, "ID": new_id}

            CRM_DB["deals"].append(record)

            print(f"Создана заявка ID={new_id}")
            self.send_json({"result": new_id})

        else:
            self.send_json({"error": "Метод не найден"}, 404)


if __name__ == "__main__":
    HOST = "127.0.0.1"
    PORT = 8001

    print("Эмулятор CRM запущен")
    print(f"Адрес: http://{HOST}:{PORT}")

    HTTPServer((HOST, PORT), MockCRMHandler).serve_forever()