import argparse
import json
from math import isfinite

from matrix import calculate_diagonals


def evaluate_rules(matrix, stated_main, stated_side):
    """Вернуть рекомендации вместе с объяснениями сработавших правил."""
    size = len(matrix)
    if not size or any(len(row) != size for row in matrix):
        rows = [len(row) for row in matrix]
        return [(
            "Исправить входные данные: нужна квадратная матрица.",
            f"Правило 1: число строк {size}, длины строк {rows}. "
            "Нужна непустая матрица с одинаковым числом строк и столбцов.",
        )]

    main, side = calculate_diagonals(matrix)
    if not (isfinite(main) and isfinite(side)):
        return [(
            "Исправить входные данные: суммы выходят за допустимый диапазон.",
            "Проверка данных: пересчитанные суммы должны быть конечными.",
        )]

    tolerance = 0.0000001
    decisions = []
    # Обе суммы проверяются независимо.
    if abs(main - stated_main) >= tolerance:
        decisions.append((
            f"Проверить главную диагональ: указано {stated_main:g}, "
            f"при пересчёте получено {main:g}.",
            f"Правило 2: указанная сумма {stated_main} отличается "
            f"от контрольной {main} на {abs(main - stated_main):g}.",
        ))
    if abs(side - stated_side) >= tolerance:
        decisions.append((
            f"Проверить побочную диагональ: указано {stated_side:g}, "
            f"при пересчёте получено {side:g}.",
            f"Правило 3: указанная сумма {stated_side} отличается "
            f"от контрольной {side} на {abs(side - stated_side):g}.",
        ))
    if decisions:
        return decisions

    if size == 1:
        return [(
            "Суммы равны: обе диагонали содержат один и тот же элемент.",
            f"Правило 4: размер 1 × 1, обе суммы подтверждены, "
            f"единственный элемент равен {main:g}.",
        )]
    if abs(main - side) < tolerance:
        return [(
            "Результат подтверждён: суммы диагоналей равны.",
            f"Правило 5: обе суммы подтверждены, разность "
            f"{abs(main - side):g} "
            f"меньше допуска {tolerance:.7f}.",
        )]
    if main > side:
        return [(
            "Результат подтверждён: сумма главной диагонали больше.",
            f"Правило 6: обе суммы подтверждены, {main:g} > {side:g}.",
        )]
    return [(
        "Результат подтверждён: сумма побочной диагонали больше.",
        f"Правило 7: обе суммы подтверждены, {side:g} > {main:g}.",
    )]


def review_diagonals(matrix, stated_main, stated_side):
    return [
        recommendation for recommendation, _ in
        evaluate_rules(matrix, stated_main, stated_side)
    ]


def main():
    parser = argparse.ArgumentParser(
        description="Экспертная система проверки сумм диагоналей"
    )
    parser.add_argument("--matrix-id", type=int, help="ID записи в базе ЛР №5")
    args = parser.parse_args()
    print("Экспертная система проверки сумм диагоналей")

    if args.matrix_id is None:
        try:
            raw = input("Матрица (например, [[1, 2], [3, 4]]): ")
            matrix = json.loads(raw)
            stated_main = float(
                input("Указанная сумма главной диагонали: ")
            )
            stated_side = float(
                input("Указанная сумма побочной диагонали: ")
            )
        except (ValueError, EOFError, OverflowError):
            parser.exit(1, "Ошибка ввода: нужны матрица и две суммы.\n")
    else:
        if args.matrix_id <= 0:
            parser.error("ID матрицы должен быть положительным числом.")
        # Ручной режим не требует запуска Django или подключения к базе.
        try:
            from storage import read_result
        except ModuleNotFoundError as error:
            parser.exit(1, f"Не установлена зависимость: {error.name}.\n")
        from django.core.exceptions import ObjectDoesNotExist
        from django.db import DatabaseError

        try:
            matrix, stated_main, stated_side = read_result(args.matrix_id)
        except ObjectDoesNotExist:
            parser.exit(1, f"Нет матрицы №{args.matrix_id} или её сумм.\n")
        except DatabaseError:
            parser.exit(1, "Не удалось прочитать данные из базы ЛР №5.\n")
        print("Источник: хранилище лабораторной работы 5.")
        print(f"Идентификатор записи: {args.matrix_id}.")

    try:
        if not isinstance(matrix, list) or not all(
            isinstance(row, list)
            and all(type(value) in (int, float) and isfinite(value)
                    for value in row)
            for row in matrix
        ) or not (isfinite(stated_main) and isfinite(stated_side)):
            raise ValueError
        decisions = evaluate_rules(matrix, stated_main, stated_side)
    except (ValueError, OverflowError):
        parser.exit(1, "Укажите матрицу и две конечные числовые суммы.\n")

    print("\nВходные данные:")
    print(f"Матрица: {matrix}")
    print(f"Главная диагональ: {stated_main:g}")
    print(f"Побочная диагональ: {stated_side:g}")
    print("\nРекомендация:")
    for recommendation, _ in decisions:
        print(recommendation)
    print("\nОбъяснение:")
    for _, explanation in decisions:
        print(explanation)


if __name__ == "__main__":
    main()
