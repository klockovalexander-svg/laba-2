import json
import math

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from rest_framework.decorators import api_view, renderer_classes
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response

from src.matrix import calculate_diagonals

from .models import ComparisonResult, Matrix, MatrixElement


def read_matrix(request):
    return validate_matrix(request.data["matrix"])


def validate_matrix(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError
    for row in rows:
        if not isinstance(row, list) or len(row) != len(rows):
            raise ValueError
        for value in row:
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError
    sums = calculate_diagonals(rows)
    if not all(math.isfinite(value) for value in sums):
        raise ValueError
    return rows, sums


def matrix_data(matrix):
    rows = [[] for _ in range(matrix.size)]
    for element in matrix.matrixelement_set.order_by(
        "row_number", "column_number"
    ):
        rows[element.row_number - 1].append(element.value)
    result = matrix.comparisonresult
    return {
        "id": matrix.pk, "size": matrix.size, "matrix": rows,
        "main_sum": result.main_sum, "side_sum": result.side_sum,
    }


def write_matrix(matrix, rows, sums):
    # Вызывается внутри транзакции вместе с созданием или заменой записи.
    MatrixElement.objects.bulk_create([
        MatrixElement(matrix=matrix, row_number=i, column_number=j, value=v)
        for i, row in enumerate(rows, 1)
        for j, v in enumerate(row, 1)
    ])
    ComparisonResult.objects.update_or_create(
        matrix=matrix, defaults={"main_sum": sums[0], "side_sum": sums[1]}
    )


@api_view(["GET", "POST"])
@renderer_classes([JSONRenderer])
@csrf_protect
def matrix_list(request):
    if request.method == "GET":
        records = Matrix.objects.order_by("id").values(
            "id", "size", "comparisonresult__main_sum",
            "comparisonresult__side_sum",
        )
        return Response({"matrices": [
            {"id": row["id"], "size": row["size"],
             "main_sum": row["comparisonresult__main_sum"],
             "side_sum": row["comparisonresult__side_sum"]}
            for row in records
        ]})
    try:
        rows, sums = read_matrix(request)
    except (ValueError, KeyError, TypeError, OverflowError):
        return Response({"error": "Некорректная матрица"}, status=400)
    with transaction.atomic():
        matrix = Matrix.objects.create(size=len(rows))
        write_matrix(matrix, rows, sums)
    return Response(matrix_data(matrix), status=201)


@api_view(["GET", "PUT", "DELETE"])
@renderer_classes([JSONRenderer])
@csrf_protect
@transaction.atomic
def matrix_detail(request, matrix_id):
    # Сериализуем изменения одной записи, включая её удаление.
    matrix = Matrix.objects.select_for_update().filter(pk=matrix_id).first()
    if matrix is None:
        return Response({"error": "Матрица не найдена"}, status=404)
    if request.method == "DELETE":
        matrix.delete()
        return Response(status=204)
    if request.method == "PUT":
        try:
            rows, sums = read_matrix(request)
        except (ValueError, KeyError, TypeError, OverflowError):
            return Response({"error": "Некорректная матрица"}, status=400)
        matrix.size = len(rows)
        matrix.save(update_fields=["size"])
        matrix.matrixelement_set.all().delete()
        write_matrix(matrix, rows, sums)
    return Response(matrix_data(matrix))


@require_http_methods(["GET", "POST"])
def dashboard(request):
    error = ""
    source = request.POST.get("matrix", "")
    item_id = request.POST.get("id") or request.GET.get("edit")
    if item_id and (not item_id.isdecimal() or len(item_id) > 18):
        return HttpResponse(status=400)
    if request.method == "POST":
        with transaction.atomic():
            matrix = (get_object_or_404(Matrix.objects.select_for_update(),
                                        pk=item_id) if item_id else None)
            if request.POST.get("action") == "delete" and matrix:
                matrix.delete()
                return redirect("matrix-dashboard")
            try:
                rows, sums = validate_matrix(json.loads(source))
            except (ValueError, KeyError, TypeError, OverflowError):
                error = "Введите непустую квадратную матрицу в формате JSON."
            else:
                if matrix is None:
                    matrix = Matrix.objects.create(size=len(rows))
                else:
                    matrix.size = len(rows)
                    matrix.save(update_fields=["size"])
                    matrix.matrixelement_set.all().delete()
                write_matrix(matrix, rows, sums)
                return redirect("matrix-dashboard")
    elif item_id:
        matrix = get_object_or_404(Matrix, pk=item_id)
        source = json.dumps(matrix_data(matrix)["matrix"])

    orderings = {"new": ("-id",), "old": ("id",), "size": ("size", "id")}
    order = request.GET.get("sort", request.session.get("matrix_sort", "new"))
    if order not in orderings:
        order = "new"
    request.session["matrix_sort"] = order
    records = Matrix.objects.select_related("comparisonresult").order_by(
        *orderings[order]
    )
    search = request.GET.get("search", "").strip()
    size = request.GET.get("size", "")
    if search:
        records = records.filter(id__contains=search)
    if size.isdecimal() and len(size) <= 9:
        records = records.filter(size=int(size))

    return render(request, "matrix_storage/dashboard.html", {
        "records": records, "source": source, "edit_id": item_id,
        "error": error, "search": search, "size": size, "sort": order,
    })
