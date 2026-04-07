"""Юнит-тесты для модуля course_reports."""

import unittest
import tempfile
import os
import logging
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone

import pandas as pd

from config.logging_config import (
    setup_logging,
    get_logger,
    set_log_context,
    clear_log_context,
    get_log_context,
    log_context,
)

# Отключаем логирование во время тестов
setup_logging()
logging.disable(logging.CRITICAL)

# Импортируем тестируемые функции
from course_reports import (
    extract_course_short_id,
    extract_course_run,
    parse_filename,
    scan_grade_reports,
    process_courses_data,
    get_all_courses,
)


class TestExtractCourseShortId(unittest.TestCase):
    """Тесты для функции extract_course_short_id."""

    def test_valid_course_id(self):
        """Извлечение короткого ID из валидного course_id."""
        course_id = "course-v1:UrFU+PYTHON+2025_fall"
        expected = "UrFU_PYTHON_2025_fall"
        result = extract_course_short_id(course_id)
        self.assertEqual(result, expected)

    def test_invalid_course_id(self):
        """Невалидный course_id возвращается без изменений."""
        course_id = "invalid_course_id"
        result = extract_course_short_id(course_id)
        self.assertEqual(result, course_id)

    def test_course_with_dots(self):
        """Course_id с точками в course_code."""
        course_id = "course-v1:UrFU+CPESOC.c.Hu-0128+2025_fall"
        expected = "UrFU_CPESOC.c.Hu-0128_2025_fall"
        result = extract_course_short_id(course_id)
        self.assertEqual(result, expected)


class TestExtractCourseRun(unittest.TestCase):
    """Тесты для функции extract_course_run."""

    def test_valid_course_id(self):
        """Извлечение запуска курса из валидного course_id."""
        course_id = "course-v1:UrFU+PYTHON+2025_fall"
        expected = "2025_fall"
        result = extract_course_run(course_id)
        self.assertEqual(result, expected)


class TestParseFilename(unittest.TestCase):
    """Тесты для функции parse_filename из utils.filename_parser."""

    def test_full_format_grade_report(self):
        """Парсинг полного формата: grade_report."""
        filename = "UrFU_PYTHON_2025_fall_grade_report_2025-10-14-2015.csv"
        result = parse_filename(filename)
        self.assertIsNotNone(result)
        self.assertEqual(result["course_id"], "UrFU_PYTHON_2025_fall")
        self.assertEqual(result["report_type"], "grade_report")
        self.assertEqual(result["date"].year, 2025)
        self.assertEqual(result["date"].month, 10)
        self.assertEqual(result["date"].day, 14)
        self.assertEqual(result["date"].hour, 20)
        self.assertEqual(result["date"].minute, 15)

    def test_full_format_student_profile_info(self):
        """Парсинг полного формата: student_profile_info."""
        filename = "UrFU_PYTHON_2025_fall_student_profile_info_2025-10-14-2015.csv"
        result = parse_filename(filename)
        self.assertIsNotNone(result)
        self.assertEqual(result["course_id"], "UrFU_PYTHON_2025_fall")
        self.assertEqual(result["report_type"], "student_profile_info")

    def test_full_format_proctored_exam(self):
        """Парсинг полного формата: proctored_exam_results_report."""
        filename = "UrFU_PYTHON_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv"
        result = parse_filename(filename)
        self.assertIsNotNone(result)
        self.assertEqual(result["course_id"], "UrFU_PYTHON_2025_fall")
        self.assertEqual(result["report_type"], "proctored_exam_results_report")

    def test_short_format(self):
        """Парсинг короткого формата: {course_id}_{type}_{date}.csv."""
        filename = "UrFU_PYTHON_2025_fall_grade_report_2025-10-14-2015.csv"
        result = parse_filename(filename)
        self.assertIsNotNone(result)
        self.assertEqual(result["course_id"], "UrFU_PYTHON_2025_fall")
        self.assertEqual(result["report_type"], "grade_report")

    def test_invalid_filename(self):
        """Невалидное имя файла возвращает None."""
        filename = "invalid_filename.csv"
        result = parse_filename(filename)
        self.assertIsNone(result)

    def test_non_csv(self):
        """Файлы не .csv возвращают None."""
        filename = "report.txt"
        result = parse_filename(filename)
        self.assertIsNone(result)


class TestScanGradeReports(unittest.TestCase):
    """Тесты для функции scan_grade_reports."""

    @patch('course_reports.os.walk')
    def test_with_files(self, mock_walk):
        """Сканирование директории с файлами отчётов."""
        mock_walk.return_value = [
            ('/test/path', (), [
                'UrFU_PYTHON_2025_fall_grade_report_2025-10-14-2015.csv',
                'invalid_file.txt',
            ])
        ]

        df = scan_grade_reports('/test/path')

        self.assertIsInstance(df, pd.DataFrame)
        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]['course_id'], 'UrFU_PYTHON_2025_fall')
        self.assertEqual(df.iloc[0]['report_type'], 'grade_report')

    @patch('course_reports.os.walk')
    def test_empty_directory(self, mock_walk):
        """Сканирование пустой директории."""
        mock_walk.return_value = [('/test/path', (), [])]
        df = scan_grade_reports('/test/path')
        self.assertIsInstance(df, pd.DataFrame)
        self.assertEqual(len(df), 0)

    def test_real_directory(self):
        """Сканирование реальной директории с временными файлами."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Создаём тестовый файл
            test_file = os.path.join(
                tmpdir,
                "UrFU_MATH_2025_spring_grade_report_2025-06-01-1200.csv",
            )
            with open(test_file, 'w') as f:
                f.write("test\n")

            df = scan_grade_reports(tmpdir)
            self.assertEqual(len(df), 1)
            self.assertEqual(df.iloc[0]['course_id'], 'UrFU_MATH_2025_spring')
            self.assertEqual(df.iloc[0]['report_type'], 'grade_report')


class TestProcessCoursesData(unittest.TestCase):
    """Тесты для функции process_courses_data."""

    def test_with_reports(self):
        """Обработка курсов с отчётами."""
        courses = [
            {"id": "course-v1:UrFU+PYTHON+2025_fall", "name": "Python Course"},
        ]
        now = datetime.now(timezone.utc)
        df_reports = pd.DataFrame([
            {
                "course_id": "UrFU_PYTHON_2025_fall",
                "report_type": "grade_report",
                "date": now,
                "path": "/path/to/report.csv",
                "filename": "report.csv",
            }
        ])

        result = process_courses_data(courses, df_reports)

        self.assertIsInstance(result, pd.DataFrame)
        # grade_report должен быть найден
        grade_row = result[result["Тип отчёта"] == "grade_report"]
        self.assertEqual(len(grade_row), 1)
        self.assertEqual(grade_row.iloc[0]["Название курса"], "Python Course")

    def test_without_reports(self):
        """Курсы без отчётов всё равно попадают в результат."""
        courses = [
            {"id": "course-v1:UrFU+MATH+2025_fall", "name": "Math Course"},
        ]
        df_reports = pd.DataFrame(
            columns=["course_id", "report_type", "date", "path", "filename"]
        )

        result = process_courses_data(courses, df_reports)

        self.assertIsInstance(result, pd.DataFrame)
        # Все типы отчётов должны присутствовать, но с None значениями
        self.assertGreater(len(result), 0)
        math_rows = result[result["Название курса"] == "Math Course"]
        self.assertGreater(len(math_rows), 0)
        # Все значения "Последний отчёт" должны быть None
        self.assertTrue(math_rows["Последний отчёт"].isna().all())

    def test_empty_courses(self):
        """Пустой список курсов возвращает пустой DataFrame."""
        result = process_courses_data([], pd.DataFrame())
        self.assertIsInstance(result, pd.DataFrame)
        self.assertEqual(len(result), 0)


class TestLogContext(unittest.TestCase):
    """Тесты для контекстного логирования."""

    def setUp(self):
        clear_log_context()

    def tearDown(self):
        clear_log_context()

    def test_set_and_get_context(self):
        """Установка и получение контекста."""
        set_log_context("user_id", 123)
        set_log_context("request_id", "req-001")

        context = get_log_context()
        self.assertEqual(context["user_id"], 123)
        self.assertEqual(context["request_id"], "req-001")

        clear_log_context()
        context = get_log_context()
        self.assertEqual(context, {})

    def test_log_context_manager_saves_and_restores(self):
        """Контекстный менеджер log_context сохраняет и восстанавливает."""
        set_log_context("interface", "streamlit")

        with log_context(operation="test_op", course_id="test_course"):
            ctx = get_log_context()
            self.assertEqual(ctx["interface"], "streamlit")
            self.assertEqual(ctx["operation"], "test_op")
            self.assertEqual(ctx["course_id"], "test_course")

        # После выхода — только interface
        ctx = get_log_context()
        self.assertEqual(ctx.get("interface"), "streamlit")
        self.assertNotIn("operation", ctx)
        self.assertNotIn("course_id", ctx)

    def test_nested_log_context_manager(self):
        """Вложенные контекстные менеджеры корректно восстанавливают."""
        with log_context(outer="value1", operation="op1"):
            ctx = get_log_context()
            self.assertEqual(ctx["outer"], "value1")
            self.assertEqual(ctx["operation"], "op1")

            with log_context(inner="value2", operation="op2"):
                ctx = get_log_context()
                self.assertEqual(ctx["outer"], "value1")
                self.assertEqual(ctx["inner"], "value2")
                self.assertEqual(ctx["operation"], "op2")

            # После выхода из внутреннего — outer + operation=op1
            ctx = get_log_context()
            self.assertEqual(ctx["outer"], "value1")
            self.assertEqual(ctx["operation"], "op1")
            self.assertNotIn("inner", ctx)

        # После выхода из внешнего — пусто
        ctx = get_log_context()
        self.assertEqual(ctx, {})


class TestGetAllCourses(unittest.TestCase):
    """Тесты для функции get_all_courses."""

    @patch('course_reports.OpenEdxApiClient')
    def test_get_all_courses_success(self, mock_client_class):
        """Успешное получение списка курсов."""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_client_class.return_value.__exit__ = MagicMock(return_value=False)
        mock_client.authenticate.return_value = None
        mock_client.get_courses_list.return_value = [
            {"id": "course-v1:UrFU+PYTHON+2025_fall", "name": "Python Course"},
            {"id": "course-v1:UrFU+MATH+2025_fall", "name": "Math Course"},
        ]

        courses = get_all_courses()

        self.assertEqual(len(courses), 2)
        self.assertEqual(courses[0]["id"], "course-v1:UrFU+PYTHON+2025_fall")
        mock_client.authenticate.assert_called_once()
        mock_client.get_courses_list.assert_called_once()

    @patch('course_reports.OpenEdxApiClient')
    def test_get_all_courses_error(self, mock_client_class):
        """Ошибка API возвращает пустой список."""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_client_class.return_value.__exit__ = MagicMock(return_value=False)
        mock_client.authenticate.side_effect = Exception("Auth failed")

        courses = get_all_courses()

        self.assertEqual(courses, [])


if __name__ == '__main__':
    unittest.main()
