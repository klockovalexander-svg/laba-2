import json
from math import isfinite

from matrix import calculate_diagonals


def review_diagonals(matrix, stated_main, stated_side):
    size = len(matrix)
    if not size or any(len(row) != size for row in matrix):
        return ["Исправить входные данные: нужна квадратная матрица."]

    main, side = calculate_diagonals(matrix)
    if not (isfinite(main) and isfinite(side)):
        return [
            "Исправить входные данные: суммы выходят за допустимый диапазон."
        ]

    tolerance = 0.0000001
    recommendations = []
    if abs(main - stated_main) >= tolerance:
        recommendations.append(
            f"Проверить главную диагональ: указано {stated_main:g}, "
            f"при пересчёте получено {main:g}."
        )
    if abs(side - stated_side) >= tolerance:
        recommendations.append(
            f"Проверить побочную диагональ: указано {stated_side:g}, "
            f"при пересчёте получено {side:g}."
        )
    if recommendations:
        return recommendations

    if size == 1:
        return ["Суммы равны: обе диагонали содержат один и тот же элемент."]
    if abs(main - side) < tolerance:
        return ["Результат подтверждён: суммы диагоналей равны."]
    if main > side:
        return ["Результат подтверждён: сумма главной диагонали больше."]
    return ["Результат подтверждён: сумма побочной диагонали больше."]


def main():
    print("Экспертная система проверки сумм диагоналей")
    try:
        matrix = json.loads(input("Матрица (например, [[1, 2], [3, 4]]): "))
        stated_main = float(input("Указанная сумма главной диагонали: "))
        stated_side = float(input("Указанная сумма побочной диагонали: "))
        if not isinstance(matrix, list) or not all(
            isinstance(row, list)
            and all(type(value) in (int, float) and isfinite(value)
                    for value in row)
            for row in matrix
        ) or not (isfinite(stated_main) and isfinite(stated_side)):
            raise ValueError
    except (ValueError, EOFError, OverflowError):
        print("Ошибка ввода: укажите матрицу и две конечные числовые суммы.")
        return

    print("\nВходные данные:")
    print(f"Матрица: {matrix}")
    print(f"Главная диагональ: {stated_main:g}")
    print(f"Побочная диагональ: {stated_side:g}")
    print("\nРекомендация:")
    for recommendation in review_diagonals(matrix, stated_main, stated_side):
        print(recommendation)


if __name__ == "__main__":
    main()
