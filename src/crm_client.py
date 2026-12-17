import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener
from urllib.error import HTTPError, URLError


# Загрузка конфигурации
config_path = Path(__file__).resolve().parent.parent / "config.json"

with open(config_path, encoding="utf-8") as file:
    config = json.load(file)

CRM_URL = config["crm_url"]
TIMEOUT = config["timeout"]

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

    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            result = json.load(response)
            return result.get("result")

    except HTTPError as error:
        print(f"Ошибка HTTP: {error.code}")

    except URLError as error:
        print(f"Ошибка соединения с CRM: {error.reason}")

    except TimeoutError:
        print("Превышено время ожидания ответа CRM")

    except json.JSONDecodeError:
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


# Основная функция программы
def main():
    name = input("Введите ФИО клиента: ")
    email = input("Введите электронную почту: ")

    contact_id = create_contact(name, email)

    if contact_id is None:
        print("Не удалось создать клиента")
        return

    print(f"Клиент успешно создан. ID: {contact_id}")

    # Тестовые данные матрицы
    deal_id = create_deal(contact_id, 11, 3, 14, 15)

    if deal_id is not None:
        print(f"Заявка успешно создана. ID: {deal_id}")
    else:
        print("Не удалось создать заявку")


if __name__ == "__main__":
    main()
