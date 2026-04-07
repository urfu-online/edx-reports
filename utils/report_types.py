"""
Модуль с константами типов отчётов.

Единый источник правды для всех типов отчётов, используемых
в парсинге имён файлов, генерации через API и отображении в UI.
"""

from enum import Enum
from typing import Dict, Sequence


class ReportType(str, Enum):
    """Перечисление всех поддерживаемых типов отчётов.

    Значения enum используются как:
    - Ключи в REPORT_DEFINITIONS (api/client.py)
    - Идентификаторы в именах файлов отчётов
    - Значения для фильтрации в UI
    """

    GRADE_REPORT = "grade_report"
    PROBLEM_GRADE_REPORT = "problem_grade_report"
    STUDENT_PROFILE_INFO = "student_profile_info"
    MAY_ENROLL_INFO = "may_enroll_info"
    ANONYMIZED_IDS = "anonymized_ids"
    ORA_DATA = "ORA_data"
    ORA_SUMMARY = "ORA_summary"
    PROCTORED_EXAM_RESULTS = "proctored_exam_results_report"

    @classmethod
    def all_values(cls) -> list[str]:
        """Возвращает список всех значений enum (имена типов отчётов)."""
        return [e.value for e in cls]

    @classmethod
    def for_filename_regex(cls) -> str:
        """Возвращает строку для использования в regex парсинга имён файлов."""
        return "|".join(e.value for e in cls)


# Маппинг «человекочитаемое название → ReportType»
REPORT_TYPE_LABELS: Dict[ReportType, str] = {
    ReportType.GRADE_REPORT: "Отчёт по оценкам",
    ReportType.PROBLEM_GRADE_REPORT: "Отчёт по оценкам за задания",
    ReportType.STUDENT_PROFILE_INFO: "Профили студентов",
    ReportType.MAY_ENROLL_INFO: "Студенты, которые могут записаться",
    ReportType.ANONYMIZED_IDS: "Анонимизированные ID студентов",
    ReportType.ORA_DATA: "Данные ORA",
    ReportType.ORA_SUMMARY: "Сводный отчёт ORA",
    ReportType.PROCTORED_EXAM_RESULTS: "Результаты прокторинговых экзаменов",
}
