"""
Модуль для парсинга имён файлов отчётов.

Единый источник правды для разбора имён файлов отчётов Open edX.
Поддерживает два формата:
  1. Полный: UrFU_{course_code}_{semester}_{report_type}_{YYYY-MM-DD-HHMM}.csv
  2. Короткий: {course_id}_{report_type}_{YYYY-MM-DD-HHMM}.csv

Используется в course_reports.py, copy_latest_reports.py, extract_course_ids.py.
"""

import re
from datetime import datetime, timezone
from typing import Optional, Dict, Any

from utils.report_types import ReportType


# Regex для полного формата: UrFU_{course_code}_{semester}_{report_type}_{date}.csv
# course_code может содержать точки, дефисы, буквы и цифры
# semester имеет формат YYYY_fall | YYYY_spring | YYYY_summer
_FULL_FILENAME_RE = re.compile(
    r'^UrFU_(?P<course_code>.+?)_'
    r'(?P<semester>\d{4}_(?:fall|spring|summer))_'
    r'(?P<report_type>' + ReportType.for_filename_regex() + r')_'
    r'(?P<date>\d{4}-\d{2}-\d{2}-\d{4})'
    r'\.csv$'
)

# Regex для короткого формата: {course_id}_{report_type}_{date}.csv
# course_id = всё до последнего вхождения типа отчёта
_SHORT_FILENAME_RE = re.compile(
    r'^(?P<course_id>.+?)_'
    r'(?P<report_type>' + ReportType.for_filename_regex() + r')_'
    r'(?P<date>\d{4}-\d{2}-\d{2}-\d{4})'
    r'\.csv$'
)


def parse_filename(filename: str) -> Optional[Dict[str, Any]]:
    """Парсит имя файла отчёта и извлекает метаинформацию.

    Поддерживаемые форматы:
      - UrFU_PYTHON_2025_fall_grade_report_2026-01-25-1946.csv
      - UrFU_PYTHON_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv
      - UrFU_PYTHON_2025_fall_grade_report_2026-01-25-1946.csv

    Args:
        filename: Имя файла (без пути), например
                   "UrFU_PYTHON_2025_fall_grade_report_2026-01-25-1946.csv".

    Returns:
        Словарь с ключами:
            - course_id (str): Короткий ID курса, например "UrFU_PYTHON_2025_fall"
            - report_type (str): Тип отчёта, например "grade_report"
            - date (datetime): Дата и время создания отчёта (UTC)
            - filename (str): Исходное имя файла
        Или None, если имя файла не соответствует известному формату.
    """
    if not filename.endswith('.csv'):
        return None

    # Сначала пробуем полный формат
    match = _FULL_FILENAME_RE.match(filename)
    if match:
        course_code = match.group('course_code')
        semester = match.group('semester')
        report_type = match.group('report_type')
        date_str = match.group('date')

        course_id = f"UrFU_{course_code}_{semester}"
        return _build_result(course_id, report_type, date_str, filename)

    # Затем пробуем короткий формат
    match = _SHORT_FILENAME_RE.match(filename)
    if match:
        course_id = match.group('course_id')
        report_type = match.group('report_type')
        date_str = match.group('date')

        return _build_result(course_id, report_type, date_str, filename)

    return None


def _build_result(
    course_id: str,
    report_type: str,
    date_str: str,
    filename: str,
) -> Dict[str, Any]:
    """Вспомогательная функция: парсит дату и возвращает результат."""
    try:
        report_dt = datetime.strptime(date_str, "%Y-%m-%d-%H%M").replace(
            tzinfo=timezone.utc
        )
    except ValueError:
        return None

    return {
        "course_id": course_id,
        "report_type": report_type,
        "date": report_dt,
        "filename": filename,
    }
