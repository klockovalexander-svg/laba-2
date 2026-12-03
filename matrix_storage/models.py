from django.db import models


class Matrix(models.Model):
    size = models.PositiveIntegerField()


class MatrixElement(models.Model):
    matrix = models.ForeignKey(Matrix, on_delete=models.CASCADE)
    row_number = models.PositiveIntegerField()
    column_number = models.PositiveIntegerField()
    value = models.FloatField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["matrix", "row_number", "column_number"],
                name="unique_matrix_element_position",
            ),
        ]


class ComparisonResult(models.Model):
    matrix = models.OneToOneField(Matrix, on_delete=models.CASCADE)
    main_sum = models.FloatField()
    side_sum = models.FloatField()
