"""
Модуль парсинга аргументов командной строки для CLI отчётов.
"""

import argparse
from typing import List, Tuple
from dataclasses import dataclass

from api.client import ReportDefinition

# Список ключей отчётов по умолчанию
DEFAULT_REPORT_KEYS: List[str] = [
    "get_students_profile",
    "get_students_who_may_enroll",
    "get_student_anonymized_ids",
    "grade_report",
    "problem_grade_report",
    "ora_data_report",
    "ora_summary_report",
]


@dataclass
class CliArguments:
    """Структура аргументов командной строки."""
    report_definitions: List[ReportDefinition]
    reset_cache: bool
    courses_file: str


def resolve_report_definitions(keys: List[str]) -> List[ReportDefinition]:
    """
    Возвращает список определений отчётов по ключам.

    Args:
        keys: Список ключей отчётов или ['all'] для всех отчётов.

    Returns:
        Список объектов ReportDefinition.

    Raises:
        KeyError: Если указан неизвестный ключ отчёта.
    """
    from api.client import REPORT_DEFINITIONS

    if not keys or (len(keys) == 1 and keys[0] == "all"):
        return [REPORT_DEFINITIONS[key] for key in DEFAULT_REPORT_KEYS]

    definitions: List[ReportDefinition] = []
    for key in keys:
        if key not in REPORT_DEFINITIONS:
            raise KeyError(f"Unknown report key: {key}")
        definitions.append(REPORT_DEFINITIONS[key])
    return definitions


def parse_arguments() -> CliArguments:
    """
    Парсит аргументы командной строки.

    Returns:
        CliArguments: Структура с аргументами командной строки.

    Raises:
        SystemExit: При ошибке парсинга аргументов.
    """
    parser = argparse.ArgumentParser(
        description="Скрипт для генерации отчетов через OpenEdX Instructor API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  python -m cli.main                                    # Генерация всех отчетов
  python -m cli.main --reports all                      # Генерация всех отчетов
  python -m cli.main --reports grade_report             # Генерация только отчета по оценкам
  python -m cli.main --reports grade_report,problem_grade_report
  python -m cli.main --reset-cache                      # Сброс кэша endpoint'ов
  python -m cli.main --courses-file courses.txt         # Генерация по списку курсов
        """
    )

    parser.add_argument(
        '--reports',
        type=str,
        default='all',
        help='Список отчетов для генерации, разделенных запятыми. '
             f'По умолчанию: all (все отчеты). Доступные: {", ".join(DEFAULT_REPORT_KEYS)}.'
    )

    parser.add_argument(
        '--reset-cache',
        action='store_true',
        help='Сбросить кэш рабочих endpoint\'ов перед запуском'
    )

    parser.add_argument(
        '--courses-file',
        type=str,
        default=None,
        help='Путь к файлу со списком course_id (по одному в строке). '
             'Если указан, курсы не запрашиваются через API.'
    )

    args = parser.parse_args()

    # Парсим список отчетов
    if args.reports.lower() == 'all':
        report_keys = 'all'
    else:
        report_keys = [key.strip() for key in args.reports.split(',') if key.strip()]

    # Получаем определения отчетов
    try:
        report_definitions = resolve_report_definitions(
            report_keys if report_keys != 'all' else ['all']
        )
    except KeyError as e:
        parser.error(f"Неизвестный тип отчета: {e}. Доступные: {', '.join(DEFAULT_REPORT_KEYS)}")

    return CliArguments(
        report_definitions=report_definitions,
        reset_cache=args.reset_cache,
        courses_file=args.courses_file
    )
