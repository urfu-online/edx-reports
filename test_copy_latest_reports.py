"""Тесты для модуля copy_latest_reports."""

import unittest
import tempfile
import os
from pathlib import Path

from copy_latest_reports import find_latest_reports, copy_latest_reports


class TestFindLatestReports(unittest.TestCase):
    """Тесты функции find_latest_reports."""

    def test_finds_latest(self):
        """Находит самый свежий отчёт для каждой комбинации (курс, тип)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Создаём два отчёта разной даты
            older = Path(tmpdir) / "UrFU_PYTHON_2025_fall_grade_report_2025-01-01-1200.csv"
            newer = Path(tmpdir) / "UrFU_PYTHON_2025_fall_grade_report_2025-06-01-1200.csv"
            older.write_text("old")
            newer.write_text("new")

            results = find_latest_reports(tmpdir)

            self.assertEqual(len(results), 1)
            self.assertIn("2025-06-01", results[0]["path"])

    def test_multiple_courses(self):
        """Разные курсы — разные отчёты."""
        with tempfile.TemporaryDirectory() as tmpdir:
            f1 = Path(tmpdir) / "UrFU_PYTHON_2025_fall_grade_report_2025-01-01-1200.csv"
            f2 = Path(tmpdir) / "UrFU_MATH_2025_spring_grade_report_2025-01-01-1200.csv"
            f1.write_text("python")
            f2.write_text("math")

            results = find_latest_reports(tmpdir)

            self.assertEqual(len(results), 2)
            course_ids = {r["course_id"] for r in results}
            self.assertIn("UrFU_PYTHON_2025_fall", course_ids)
            self.assertIn("UrFU_MATH_2025_spring", course_ids)

    def test_multiple_report_types(self):
        """Разные типы отчётов для одного курса."""
        with tempfile.TemporaryDirectory() as tmpdir:
            f1 = Path(tmpdir) / "UrFU_PYTHON_2025_fall_grade_report_2025-01-01-1200.csv"
            f2 = Path(tmpdir) / "UrFU_PYTHON_2025_fall_student_profile_info_2025-01-01-1200.csv"
            f1.write_text("grade")
            f2.write_text("profile")

            results = find_latest_reports(tmpdir)

            self.assertEqual(len(results), 2)
            types = {r["report_type"] for r in results}
            self.assertIn("grade_report", types)
            self.assertIn("student_profile_info", types)

    def test_filter_by_courses(self):
        """Фильтрация по списку курсов."""
        with tempfile.TemporaryDirectory() as tmpdir:
            f1 = Path(tmpdir) / "UrFU_PYTHON_2025_fall_grade_report_2025-01-01-1200.csv"
            f2 = Path(tmpdir) / "UrFU_MATH_2025_spring_grade_report_2025-01-01-1200.csv"
            f1.write_text("python")
            f2.write_text("math")

            results = find_latest_reports(tmpdir, target_courses={"UrFU_PYTHON_2025_fall"})

            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["course_id"], "UrFU_PYTHON_2025_fall")


class TestCopyLatestReports(unittest.TestCase):
    """Тесты функции copy_latest_reports."""

    def test_dry_run(self):
        """Пробный запуск не копирует файлы."""
        with tempfile.TemporaryDirectory() as srcdir, \
             tempfile.TemporaryDirectory() as dstdir:

            f = Path(srcdir) / "UrFU_PYTHON_2025_fall_grade_report_2025-01-01-1200.csv"
            f.write_text("content")

            exit_code = copy_latest_reports(srcdir, dstdir, dry_run=True)

            self.assertEqual(exit_code, 0)
            # Файл не должен быть скопирован
            self.assertEqual(len(list(Path(dstdir).glob("*.csv"))), 0)

    def test_copies_files(self):
        """Копирование файлов в целевую директорию."""
        with tempfile.TemporaryDirectory() as srcdir, \
             tempfile.TemporaryDirectory() as dstdir:

            f = Path(srcdir) / "UrFU_PYTHON_2025_fall_grade_report_2025-01-01-1200.csv"
            f.write_text("content")

            exit_code = copy_latest_reports(srcdir, dstdir)

            self.assertEqual(exit_code, 0)
            # Файл должен быть скопирован
            dst_files = list(Path(dstdir).glob("*.csv"))
            self.assertEqual(len(dst_files), 1)
            self.assertEqual(dst_files[0].name, f.name)

    def test_skips_existing(self):
        """Пропускает уже существующие файлы."""
        with tempfile.TemporaryDirectory() as srcdir, \
             tempfile.TemporaryDirectory() as dstdir:

            filename = "UrFU_PYTHON_2025_fall_grade_report_2025-01-01-1200.csv"
            src = Path(srcdir) / filename
            dst = Path(dstdir) / filename
            src.write_text("source")
            dst.write_text("existing")

            exit_code = copy_latest_reports(srcdir, dstdir)

            self.assertEqual(exit_code, 0)
            # Содержимое не должно измениться
            self.assertEqual(dst.read_text(), "existing")


if __name__ == "__main__":
    unittest.main()
