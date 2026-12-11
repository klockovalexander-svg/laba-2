import io
import json
import runpy
import sys
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from django.core.exceptions import ObjectDoesNotExist
from django.db import DatabaseError

SOURCE = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SOURCE))

from expert_system import review_diagonals  # noqa: E402


class TestExpertSystem(unittest.TestCase):
    def run_cli(self, values=(), args=()):
        stdout = io.StringIO()
        stderr = io.StringIO()
        status = 0
        with (
            patch("sys.argv", ["expert_system.py", *args]),
            patch("builtins.input", side_effect=values),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            try:
                runpy.run_path(
                    str(SOURCE / "expert_system.py"), run_name="__main__"
                )
            except SystemExit as error:
                status = error.code
        return status, stdout.getvalue(), stderr.getvalue()

    def test_manual_scenarios_explain_all_seven_rules(self):
        normal = [[1, 2], [3, 4]]
        cases = [
            ([[1, 2]], 0, 0, "Исправить входные данные"),
            (normal, 4, 5, "Проверить главную диагональ"),
            (normal, 5, 4, "Проверить побочную диагональ"),
            ([[7]], 7, 7, "один и тот же элемент"),
            (normal, 5, 5, "суммы диагоналей равны"),
            ([[2, 0], [0, 2]], 4, 0, "сумма главной диагонали больше"),
            ([[0, 2], [2, 0]], 0, 4, "сумма побочной диагонали больше"),
        ]
        for number, (matrix, main, side, expected) in enumerate(cases, 1):
            with self.subTest(rule=number):
                status, output, error = self.run_cli(
                    [json.dumps(matrix), str(main), str(side)]
                )
                self.assertEqual((status, error), (0, ""))
                self.assertIn(expected, output)
                explanation = output.split("Объяснение:\n", 1)[1]
                self.assertTrue(explanation.startswith(f"Правило {number}:"))
                self.assertEqual(len(explanation.splitlines()), 1)

    def test_two_discrepancies_report_both_rules(self):
        matrix = [[1, 2], [3, 4]]
        status, output, error = self.run_cli([json.dumps(matrix), "4", "4"])
        self.assertEqual((status, error), (0, ""))
        self.assertIn("Правило 2:", output)
        self.assertIn("Правило 3:", output)
        recommendations = review_diagonals(matrix, 4, 4)
        self.assertEqual(len(recommendations), 2)
        for recommendation in recommendations:
            self.assertIn(recommendation, output)

    def test_invalid_inputs_report_an_error(self):
        cases = [
            (["{", "0", "0"], "Ошибка ввода"),
            (["[[true]]", "0", "0"], "конечные числовые суммы"),
            (["[[1]]", "inf", "1"], "конечные числовые суммы"),
        ]
        for values, expected in cases:
            with self.subTest(values=values):
                status, output, error = self.run_cli(values)
                self.assertEqual(status, 1)
                self.assertIn(expected, error)
                self.assertNotIn("Рекомендация:", output)

    def test_nonfinite_calculated_sum_is_rejected(self):
        status, output, error = self.run_cli(
            ["[[1e308, 0], [0, 1e308]]", "0", "0"]
        )
        self.assertEqual((status, error), (0, ""))
        self.assertIn("суммы выходят за допустимый диапазон", output)

    def test_matrix_id_reads_stored_facts(self):
        read_result = Mock(return_value=([[5, 7], [8, 9]], 14, 15))
        with patch.dict(
            sys.modules, {"storage": types.SimpleNamespace(
                read_result=read_result
            )}
        ):
            status, output, error = self.run_cli(args=["--matrix-id", "11"])
        read_result.assert_called_once_with(11)
        self.assertEqual((status, error), (0, ""))
        self.assertIn("Идентификатор записи: 11.", output)
        self.assertIn("Правило 7: обе суммы подтверждены, 15 > 14.", output)

    def test_matrix_id_handles_storage_errors(self):
        cases = [
            (ObjectDoesNotExist, "Нет матрицы"),
            (DatabaseError, "Не удалось прочитать данные"),
        ]
        for exception, expected in cases:
            with self.subTest(exception=exception):
                read_result = Mock(side_effect=exception)
                storage = types.SimpleNamespace(read_result=read_result)
                with patch.dict(sys.modules, {"storage": storage}):
                    status, _, error = self.run_cli(args=["--matrix-id", "9"])
                self.assertEqual(status, 1)
                self.assertIn(expected, error)

    def test_nonpositive_id_is_rejected_before_storage_access(self):
        status, _, error = self.run_cli(args=["--matrix-id", "0"])
        self.assertEqual(status, 2)
        self.assertIn("положительным числом", error)
