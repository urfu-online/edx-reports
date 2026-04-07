"""Тесты для модуля utils.filename_parser."""

import unittest
from datetime import datetime, timezone

from utils.filename_parser import parse_filename


class TestParseFilename(unittest.TestCase):
    """Тесты парсинга имён файлов отчётов."""

    def test_full_format_grade_report(self):
        """Полный формат: grade_report."""
        filename = "UrFU_PYTHON_2025_fall_grade_report_2026-01-25-1946.csv"
        result = parse_filename(filename)
        self.assertIsNotNone(result)
        self.assertEqual(result["course_id"], "UrFU_PYTHON_2025_fall")
        self.assertEqual(result["report_type"], "grade_report")
        self.assertEqual(result["date"].year, 2026)
        self.assertEqual(result["date"].month, 1)
        self.assertEqual(result["date"].day, 25)
        self.assertEqual(result["date"].hour, 19)
        self.assertEqual(result["date"].minute, 46)

    def test_full_format_proctored_exam(self):
        """Полный формат: proctored_exam_results_report."""
        filename = "UrFU_APPDATANALYS_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv"
        result = parse_filename(filename)
        self.assertIsNotNone(result)
        self.assertEqual(result["course_id"], "UrFU_APPDATANALYS_2025_fall")
        self.assertEqual(result["report_type"], "proctored_exam_results_report")

    def test_full_format_with_dots_in_course_code(self):
        """Полный формат: course_code с точками и дефисами."""
        filename = "UrFU_CPESOC.c.Hu-0128_2025_fall_grade_report_2026-01-25-1944.csv"
        result = parse_filename(filename)
        self.assertIsNotNone(result)
        self.assertEqual(result["course_id"], "UrFU_CPESOC.c.Hu-0128_2025_fall")
        self.assertEqual(result["report_type"], "grade_report")

    def test_full_format_with_underscores(self):
        """Полный формат: course_code с подчёркиваниями."""
        filename = "UrFU_RESDIGSCISERV_EN_2025_fall_proctored_exam_results_report_2026-01-26-0730.csv"
        result = parse_filename(filename)
        self.assertIsNotNone(result)
        self.assertEqual(result["course_id"], "UrFU_RESDIGSCISERV_EN_2025_fall")
        self.assertEqual(result["report_type"], "proctored_exam_results_report")

    def test_short_format(self):
        """Короткий формат: {course_id}_{type}_{date}.csv."""
        filename = "UrFU_PYTHON_2025_fall_grade_report_2025-10-14-2015.csv"
        result = parse_filename(filename)
        self.assertIsNotNone(result)
        self.assertEqual(result["course_id"], "UrFU_PYTHON_2025_fall")
        self.assertEqual(result["report_type"], "grade_report")

    def test_non_csv_returns_none(self):
        """Файлы не .csv возвращают None."""
        self.assertIsNone(parse_filename("report.txt"))
        self.assertIsNone(parse_filename("data.json"))

    def test_invalid_format_returns_none(self):
        """Невалидный формат возвращает None."""
        self.assertIsNone(parse_filename("invalid.csv"))
        self.assertIsNone(parse_filename("UrFU_PYTHON.csv"))

    def test_all_report_types(self):
        """Проверка всех известных типов отчётов."""
        from utils.report_types import ReportType
        for rt in ReportType:
            filename = f"UrFU_TEST_2025_fall_{rt.value}_2025-06-01-1200.csv"
            result = parse_filename(filename)
            self.assertIsNotNone(result, f"Не удалось распарсить: {filename}")
            self.assertEqual(result["report_type"], rt.value)


if __name__ == "__main__":
    unittest.main()
