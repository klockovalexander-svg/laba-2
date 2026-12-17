import json
import logging
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener
from urllib.error import HTTPError

from django.core.exceptions import ObjectDoesNotExist
from django.db import DatabaseError

from storage import read_result


# Загрузка конфигурации
config_path = Path(__file__).resolve().parent.parent / "config.json"

with open(config_path, encoding="utf-8") as file:
    config = json.load(file)

CRM_URL = config["crm_url"]
TIMEOUT = config["timeout"]
LOG_PATH = config_path.with_name("crm_sync.log")

# К локальному эмулятору подключаемся напрямую, без системного прокси.
if urlsplit(CRM_URL).hostname in {"localhost", "127.0.0.1", "::1"}:
    opener = build_opener(ProxyHandler({}))
else:
    opener = build_opener()


# Отправка запроса в CRM
def send_request(method, fields):
    url = f"{CRM_URL}/{method}"

    data = json.dumps(
        {"fields": fields},
        ensure_ascii=False
    ).encode("utf-8")

    request = Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    reply = exchange(request, method)
    if reply is None:
        return None
    if not isinstance(reply, dict) or not reply.get("result"):
        logging.error("%s | Нет идентификатора в ответе", method)
        print("CRM не вернула идентификатор записи")
        return None
    return reply["result"]


def exchange(request, method):
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            logging.info("%s | HTTP %s", method, response.status)
            return json.load(response)

    except HTTPError as error:
        logging.error("%s | HTTP %s", method, error.code)
        print(f"Ошибка HTTP: {error.code}")

    except TimeoutError:
        logging.error("%s | Тайм-аут", method)
        print("Превышено время ожидания ответа CRM")

    except OSError as error:
        logging.error("%s | Ошибка соединения: %s", method, error)
        print(f"Ошибка соединения с CRM: {error}")

    except (json.JSONDecodeError, UnicodeDecodeError):
        logging.error("%s | Некорректный JSON", method)
        print("Некорректный ответ CRM")

    return None


# Создание карточки клиента
def create_contact(name, email):
    fields = {
        "NAME": name,
        "EMAIL": email
    }

    return send_request("crm.contact.add", fields)


# Создание заявки с результатами вычислений
def create_deal(contact_id, matrix_id, size, main_sum, side_sum):
    if main_sum > side_sum:
        result = "Главная диагональ больше"
    elif main_sum < side_sum:
        result = "Побочная диагональ больше"
    else:
        result = "Суммы диагоналей равны"

    fields = {
        "TITLE": f"Расчет матрицы №{matrix_id}",
        "CONTACT_ID": contact_id,
        "MATRIX_ID": matrix_id,
        "SIZE": size,
        "MAIN_SUM": main_sum,
        "SIDE_SUM": side_sum,
        "RESULT": result,
        "STATUS": "Новая"
    }

    return send_request("crm.deal.add", fields)


def find_existing(email, matrix_id):
    # При ошибке чтения нельзя считать базу пустой и создавать записи.
    reply = exchange(Request(CRM_URL, method="GET"), "GET /")
    try:
        db = reply["database"]
        contacts, deals = db["contacts"], db["deals"]
        if not isinstance(contacts, list) or not isinstance(deals, list):
            raise TypeError
        contact_id = next((
            row["ID"] for row in contacts
            if row["EMAIL"].strip().casefold() == email.casefold()
        ), None)
        deal_id = next((
            row["ID"] for row in deals
            if (row["CONTACT_ID"] == contact_id
                and row["MATRIX_ID"] == matrix_id)
        ), None)
    except (KeyError, TypeError, AttributeError):
        logging.error("Проверка дубликатов | Нет данных CRM")
        return None

    logging.info(
        "Проверка дубликатов | Матрица %s | Клиент: %s | Заявка: %s",
        matrix_id, contact_id or "новый", deal_id or "новая",
    )
    return contact_id, deal_id


# Основная функция программы
def main():
    logging.basicConfig(
        filename=LOG_PATH,
        encoding="utf-8",
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%d.%m.%Y %H:%M:%S",
    )
    try:
        matrix_id = int(input("Введите ID матрицы: "))
        if matrix_id <= 0:
            raise ValueError
    except ValueError:
        logging.error("read_result | Некорректный ID")
        print("Введите положительный целый ID матрицы")
        return

    # Сначала проверяем запись, чтобы не создать клиента без расчета.
    try:
        matrix, main_sum, side_sum = read_result(matrix_id)
    except ObjectDoesNotExist:
        logging.error("read_result | ID=%s | Нет матрицы или сумм", matrix_id)
        print("Матрица или результат расчета не найдены")
        return
    except DatabaseError:
        logging.error("read_result | ID=%s | Ошибка базы данных", matrix_id)
        print("Не удалось прочитать данные из базы ЛР №5")
        return

    size = len(matrix)
    logging.info("read_result | ID=%s | Успешно", matrix_id)
    print(f"Матрица №{matrix_id} из хранилища ЛР №5: {size} x {size}")
    print(f"Главная диагональ: {main_sum}, побочная: {side_sum}")

    name = input("Введите ФИО клиента: ")
    email = input("Введите электронную почту: ").strip()
    if not email:
        print("Для поиска клиента укажите электронную почту")
        return

    existing = find_existing(email, matrix_id)
    if existing is None:
        print("Не удалось проверить дубликаты. Отправка отменена.")
        return

    contact_id, deal_id = existing
    if contact_id is None:
        contact_id = create_contact(name, email)
        if contact_id is None:
            print("Не удалось создать клиента")
            return
        print(f"Клиент успешно создан. ID: {contact_id}")
    else:
        print(f"Клиент уже существует. ID: {contact_id}")

    if deal_id is not None:
        print(f"Заявка для матрицы №{matrix_id} уже существует. ID: {deal_id}")
        print("Повторная отправка пропущена.")
        logging.info("Повторная отправка пропущена | Заявка %s", deal_id)
        return

    deal_id = create_deal(contact_id, matrix_id, size, main_sum, side_sum)

    if deal_id is not None:
        print(f"Заявка успешно создана. ID: {deal_id}")
    else:
        print("Не удалось создать заявку")


if __name__ == "__main__":
    main()
