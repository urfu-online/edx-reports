#!/usr/bin/env python3
"""
CLI-скрипт для генерации отчётов через Instructor API Open edX.

Поддерживаемые типы отчётов:
  - grade_report              — отчёт по оценкам
  - problem_grade_report      — отчёт по оценкам за задания
  - student_profile_info      — профили студентов
  - may_enroll_info           — студенты, которые могут записаться
  - anonymized_ids            — анонимизированные ID студентов
  - ORA_data                  — данные ORA
  - ORA_summary               — сводный отчёт ORA
  - proctored_exam_results    — результаты прокторинговых экзаменов

Примеры:
    # Сгенерировать все отчёты по всем курсам
    python main.py

    # Сгенерировать только отчёты по оценкам
    python main.py --reports grade_report

    # Сгенерировать отчёты по списку курсов из файла
    python main.py --courses-file courses.txt

    # Сбросить кэш рабочих endpoint'ов
    python main.py --reset-cache
"""

import argparse
import sys
import os
from typing import List, Dict, Any

from config.settings import settings
from config.logging_config import setup_logging, get_logger, log_context
from api.client import OpenEdxApiClient, REPORT_DEFINITIONS, DEFAULT_REPORT_KEYS
from course_reports import extract_course_short_id

# === ЛОГИРОВАНИЕ ===
setup_logging()
logger = get_logger(__name__)


def _load_courses_from_file(file_path: str) -> List[Dict[str, Any]]:
    """Загружает список курсов из файла.

    Формат файла: один course_id на строку.
    Поддерживаются оба формата:
      - course-v1:UrFU+PYTHON+2025_fall
      - UrFU_PYTHON_2025_fall

    Args:
        file_path: Путь к файлу.

    Returns:
        Список словарей с ключами 'id' и 'name'.
    """
    courses = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                # Определяем формат
                if line.startswith('course-v1:'):
                    course_id = line
                else:
                    # Конвертируем короткий формат в полный
                    parts = line.split('_', 2)
                    if len(parts) >= 3:
                        course_id = f"course-v1:{parts[0]}+{parts[1]}+{parts[2]}"
                    else:
                        logger.warning(f"Не удалось распознать course_id: {line}")
                        continue

                courses.append({
                    "id": course_id,
                    "name": line,  # Используем сам course_id как имя
                })

    logger.info(f"Загружено {len(courses)} курсов из {file_path}")
    return courses


def _load_all_courses(api_client: OpenEdxApiClient) -> List[Dict[str, Any]]:
    """Загружает все курсы через API."""
    logger.info("Получение списка всех курсов через API...")
    courses = api_client.get_courses_list()
    logger.info(f"Получено {len(courses)} курсов")
    return courses


def generate_reports(
    api_client: OpenEdxApiClient,
    courses: List[Dict[str, Any]],
    report_keys: List[str],
) -> Dict[str, int]:
    """Генерирует отчёты для списка курсов.

    Args:
        api_client: Инициализированный API-клиент.
        courses: Список курсов.
        report_keys: Ключи отчётов для генерации.

    Returns:
        Словарь со статистикой: {success, skipped, failed}.
    """
    stats = {"success": 0, "skipped": 0, "failed": 0}

    # Фильтруем только известные ключи
    valid_keys = [k for k in report_keys if k in REPORT_DEFINITIONS]
    invalid_keys = set(report_keys) - set(valid_keys)
    if invalid_keys:
        logger.warning(f"Неизвестные типы отчётов (будут пропущены): {invalid_keys}")
        logger.info(f"Доступные типы: {list(REPORT_DEFINITIONS.keys())}")

    for course in courses:
        course_id = course["id"]
        course_name = course.get("name", course_id)
        cid_short = extract_course_short_id(course_id)

        for key in valid_keys:
            report_def = REPORT_DEFINITIONS[key]

            with log_context(operation="generate_report", course_id=cid_short, report_type=key):
                logger.info(f"📊 Генерация: {key} → {course_name}")

                try:
                    result = api_client.generate_report(course_id, course_name, report_def)
                    status = result.get("status", "unknown")

                    if status == "skipped":
                        stats["skipped"] += 1
                        logger.info(f"⏭️  Пропущен: {key} для {cid_short}")
                    else:
                        stats["success"] += 1
                        logger.info(f"✅ Успешно: {key} для {cid_short}")

                except Exception as e:
                    stats["failed"] += 1
                    logger.error(f"❌ Ошибка генерации {key} для {cid_short}: {e}")

    return stats


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Генерация отчётов через Instructor API Open edX",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  python main.py                           # Все отчёты по всем курсам
  python main.py --reports grade_report    # Только отчёты по оценкам
  python main.py --courses-file courses.txt  # По списку курсов
  python main.py --reset-cache             # Сбросить кэш endpoint'ов
        """,
    )

    parser.add_argument(
        "--reports", "-r",
        nargs="+",
        default=None,
        help="Типы отчётов для генерации (по умолчанию — все)",
    )
    parser.add_argument(
        "--courses-file", "-c",
        default=None,
        help="Файл со списком course_id (по умолчанию — все курсы через API)",
    )
    parser.add_argument(
        "--reset-cache",
        action="store_true",
        help="Сбросить кэш рабочих endpoint'ов",
    )

    args = parser.parse_args()

    # Сброс кэша
    if args.reset_cache:
        cache_file = settings.CACHE_DIR / "working_endpoints_cache.json"
        if cache_file.exists():
            cache_file.unlink()
            logger.info("✅ Кэш endpoint'ов сброшен")
        else:
            logger.info("ℹ️  Кэш endpoint'ов не найден")
        return 0

    # Определяем типы отчётов
    report_keys = args.reports if args.reports else DEFAULT_REPORT_KEYS

    # Загружаем курсы
    with OpenEdxApiClient() as api_client:
        api_client.authenticate()
        logger.info("✅ Аутентификация успешна")

        if args.courses_file:
            courses = _load_courses_from_file(args.courses_file)
        else:
            courses = _load_all_courses(api_client)

        if not courses:
            logger.warning("⚠️  Курсы не найдены")
            return 1

        # Генерируем отчёты
        logger.info(f"🚀 Генерация отчётов: {report_keys}")
        logger.info(f"📚 Курсов для обработки: {len(courses)}")

        stats = generate_reports(api_client, courses, report_keys)

        # Итоги
        total = stats["success"] + stats["skipped"] + stats["failed"]
        print("\n" + "=" * 60)
        print(f"📊 Итоги генерации отчётов:")
        print(f"   Всего запросов: {total}")
        print(f"   ✅ Успешно:     {stats['success']}")
        print(f"   ⏭️  Пропущено:   {stats['skipped']}")
        print(f"   ❌ Ошибки:      {stats['failed']}")
        print("=" * 60)

        return 0 if stats["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
