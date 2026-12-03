"""Сохранение и чтение матриц через модели Django."""

import os
import sys
from pathlib import Path

import django

# Сервер запускается из папки src, поэтому добавляем корень проекта в поиск.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "matrix_project.settings")
django.setup()

from django.db import transaction  # noqa: E402
from matrix_storage.models import (  # noqa: E402
    ComparisonResult, Matrix, MatrixElement,
)


def save_result(matrix, main_sum, side_sum):
    # При ошибке любая часть незавершённой записи отменяется целиком.
    with transaction.atomic():
        saved = Matrix.objects.create(size=len(matrix))
        for row_number, row in enumerate(matrix, start=1):
            for column_number, value in enumerate(row, start=1):
                MatrixElement.objects.create(
                    matrix=saved,
                    row_number=row_number,
                    column_number=column_number,
                    value=value,
                )
        ComparisonResult.objects.create(
            matrix=saved, main_sum=main_sum, side_sum=side_sum
        )
    return saved.id


def read_result(matrix_id):
    # Восстанавливаем строки матрицы в порядке их номеров.
    saved = Matrix.objects.get(pk=matrix_id)
    elements = saved.matrixelement_set.order_by("row_number", "column_number")
    matrix = [[] for _ in range(saved.size)]
    for element in elements:
        matrix[element.row_number - 1].append(element.value)
    result = saved.comparisonresult
    return matrix, result.main_sum, result.side_sum
