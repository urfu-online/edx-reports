"""
Модуль бизнес-логики для работы с отчётами Open edX.

Содержит функции для:
- Получения списка курсов через API
- Сканирования директории с CSV-отчётами
- Обработки и агрегации данных курсов и отчётов
"""

import os
import re
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

import pandas as pd

from config.settings import settings
from config.logging_config import (
    setup_logging,
    get_logger,
    log_context,
    set_log_context,
    clear_log_context,
)
from api.client import OpenEdxApiClient
from utils.filename_parser import parse_filename
from utils.report_types import ReportType

# === НАСТРОЙКИ ===
GRADES_DIR = os.path.join(
    os.environ.get("TUTOR_ROOT", "../.."),
    "data/openedx-media/grades",
)

# === ЛОГИРОВАНИЕ ===
# Вызываем setup_logging лениво — при первом импорте этого модуля.
# Последующие вызовы игнорируются благодаря флагу в setup_logging().
setup_logging()
logger = get_logger(__name__)


def get_all_courses() -> List[Dict[str, Any]]:
    """Получает список всех курсов с платформы через API клиент.

    Returns:
        Список словарей с информацией о курсах.
        При ошибке возвращает пустой список.
    """
    with log_context(operation="get_all_courses"):
        logger.info("Начало загрузки списка курсов через API клиент")

        try:
            with OpenEdxApiClient() as api_client:
                api_client.authenticate()
                logger.info("✅ Успешная аутентификация через API клиент")

                courses = api_client.get_courses_list()
                logger.info(f"Загрузка курсов завершена. Всего курсов: {len(courses)}")
                return courses
        except Exception as e:
            logger.error(f"❌ Ошибка при получении списка курсов: {e}", exc_info=True)
            return []


def extract_course_short_id(course_id: str) -> str:
    """Приводит course_id к формату файлов отчётов.

    Пример: course-v1:UrFU+PYTHON+2025_fall → UrFU_PYTHON_2025_fall

    Args:
        course_id: Полный ID курса в формате course-v1:Org+Course+Run.

    Returns:
        Короткий ID курса, используемый в именах файлов отчётов.
    """
    logger.debug(f"Извлечение короткого ID для курса: {course_id}")
    m = re.match(r"course-v1:(.*?)\+(.*?)\+(.*)", course_id)
    if not m:
        logger.warning(f"Не удалось извлечь короткий ID для курса: {course_id}")
        return course_id
    short_id = f"{m[1]}_{m[2]}_{m[3]}"
    logger.debug(f"Короткий ID курса: {short_id}")
    return short_id


def extract_course_run(course_id: str) -> str:
    """Извлекает запуск курса (RUN) из полного course_id.

    Пример: course-v1:UrFU+PYTHON+2025_fall → 2025_fall

    Args:
        course_id: Полный ID курса.

    Returns:
        Строка запуска курса (последняя часть после '+').
    """
    logger.debug(f"Извлечение запуска курса: {course_id}")
    run = course_id.split("+")[-1]
    logger.debug(f"Запуск курса: {run}")
    return run


def scan_grade_reports(base_dir: str) -> pd.DataFrame:
    """Сканирует директорию с CSV-отчётами и собирает метаинформацию.

    Рекурсивно обходит все поддиректории, парсит имена файлов
    через единый модуль utils.filename_parser.

    Args:
        base_dir: Корневая директория для сканирования.

    Returns:
        DataFrame с колонками: course_id, report_type, date, path, filename.
    """
    with log_context(operation="scan_grade_reports", base_dir=base_dir):
        logger.info(f"Начало сканирования директории отчётов: {base_dir}")
        rows = []
        file_count = 0

        for root, _, files in os.walk(base_dir):
            for f in files:
                file_count += 1
                parsed = parse_filename(f)
                if parsed:
                    parsed["path"] = os.path.join(root, f)
                    rows.append(parsed)

        logger.info(
            f"Сканирование завершено. Обработано файлов: {file_count}, "
            f"найдено отчётов: {len(rows)}"
        )

        if not rows:
            return pd.DataFrame(
                columns=["course_id", "report_type", "date", "path", "filename"]
            )
        return pd.DataFrame(rows)


def process_courses_data(
    courses: List[Dict[str, Any]],
    df_reports: pd.DataFrame,
) -> pd.DataFrame:
    """Обрабатывает данные курсов и отчётов для отображения в таблице.

    Для каждого курса и каждого типа отчёта находит самый свежий отчёт
    и вычисляет количество дней с момента его создания.

    Args:
        courses: Список словарей с информацией о курсах (от API).
        df_reports: DataFrame со сканированными отчётами.

    Returns:
        DataFrame со сводной информацией по каждому курсу и типу отчёта.
        Включает курсы без отчётов (со значениями None).
    """
    if not courses:
        return pd.DataFrame()

    data = []
    now = datetime.now(timezone.utc)

    report_types = ReportType.all_values()

    for course in courses:
        cid_api = course["id"]
        cid_short = extract_course_short_id(cid_api)
        cname = course["name"]
        run = extract_course_run(cid_api)

        reports = (
            df_reports[df_reports["course_id"] == cid_short]
            if not df_reports.empty
            else pd.DataFrame(columns=["course_id", "report_type", "date", "path"])
        )

        for rtype in report_types:
            sub = reports[reports["report_type"] == rtype]

            if not sub.empty:
                sub_sorted = sub.sort_values("date", ascending=False)
                last = sub_sorted.iloc[0]
                date = last["date"]
                days = (now - date).days
                path = last["path"]
                logger.debug(
                    f"Последний отчёт для {cid_short} ({rtype}): "
                    f"{date}, {days} дней назад"
                )

                data.append({
                    "Название курса": cname,
                    "Курс": cid_short,
                    "Запуск курса": run,
                    "Тип отчёта": rtype,
                    "Последний отчёт": date.strftime("%Y-%m-%d %H:%M") if date else "—",
                    "Дней с отчёта": days,
                    "Файл": path,
                })
            else:
                logger.debug(f"Для курса {cid_short} ({rtype}) отчёты не найдены")
                data.append({
                    "Название курса": cname,
                    "Курс": cid_short,
                    "Запуск курса": run,
                    "Тип отчёта": rtype,
                    "Последний отчёт": None,
                    "Дней с отчёта": None,
                    "Файл": None,
                })

    return pd.DataFrame(data)
