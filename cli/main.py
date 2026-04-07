#!/usr/bin/env python3
"""
CLI для генерации отчётов об оценках через OpenEdX Instructor API.

Использует модульную архитектуру с разделением ответственности:
- cli.argparser: парсинг аргументов командной строки
- services.report_generator: бизнес-логика генерации отчётов
- api.client: HTTP-клиент для работы с Open edX API
"""

import sys
from typing import List, Dict, Any

from config.settings import settings
from config.logging_config import setup_logging, get_logger
from api.client import OpenEdxApiClient
from cli.argparser import parse_arguments, CliArguments
from services.report_generator import ReportGeneratorService

# Настройка логирования
setup_logging()
logger = get_logger(__name__)


def load_courses_from_file(courses_file: str) -> List[Dict[str, Any]]:
    """
    Загружает список курсов из файла.

    Args:
        courses_file: Путь к файлу со списком course_id.

    Returns:
        Список словарей с информацией о курсах.
    """
    courses = []
    logger.info(f"📁 Загрузка списка курсов из файла: {courses_file}")
    try:
        with open(courses_file, 'r', encoding='utf-8') as f:
            for line in f:
                course_id = line.strip()
                if course_id and not course_id.startswith('#'):
                    courses.append({"id": course_id, "name": course_id})
        logger.info(f"✅ Загружено {len(courses)} course_id из файла")
    except Exception as e:
        logger.error(f"❌ Ошибка чтения файла {courses_file}: {e}")
    return courses


def main() -> int:
    """
    Основная функция CLI.

    Returns:
        int: Код завершения (0 - успех, 1 - ошибка).
    """
    logger.info("=" * 70)
    logger.info("🚀 ЗАПУСК СКРИПТА ГЕНЕРАЦИИ ОТЧЕТОВ ОБ ОЦЕНКАХ")
    logger.info("=" * 70)
    logger.info(f"🌐 Базовый URL: {settings.OPENEDU_ROOT_URL}")
    logger.info(f"👤 Пользователь: {settings.OPENEDU_USERNAME}")

    email = settings.OPENEDU_EMAIL
    logger.info(f"📧 Для аутентификации будет использован email: {email}")

    # Парсинг аргументов командной строки
    args = parse_arguments()

    # Создание клиента API
    api_client = OpenEdxApiClient()

    try:
        # Шаг 1: Аутентификация
        logger.info("\n" + "-" * 70)
        logger.info("🔐 Шаг 1: Аутентификация через /login_ajax")
        logger.info("-" * 70)

        api_client.authenticate()
        logger.info("✅ Сессия успешно создана")

        # Шаг 2: Информация о пользователе
        logger.info("\n" + "-" * 70)
        logger.info("👤 Шаг 2: Получение информации о пользователе")
        logger.info("-" * 70)

        user_info = api_client.get_user_info()
        username = user_info.get("username", "unknown")
        is_staff = user_info.get("is_staff", False)
        is_superuser = user_info.get("is_superuser", False)

        logger.info(f"✅ Аутентифицирован пользователь: {username}")
        logger.info(f"🔑 Права пользователя: staff={is_staff}, superuser={is_superuser}")

        if not (is_staff or is_superuser):
            logger.warning("⚠️ ПРЕДУПРЕЖДЕНИЕ: Пользователь не имеет прав staff/superuser.")
            logger.warning("ℹ️  Для генерации отчетов требуются права инструктора или администратора")

        # Шаг 3: Получение списка курсов
        logger.info("\n" + "-" * 70)
        logger.info("📚 Шаг 3: Получение списка курсов")
        logger.info("-" * 70)

        courses = []
        if args.courses_file:
            courses = load_courses_from_file(args.courses_file)
        else:
            courses = api_client.get_courses_list()

        if not courses:
            logger.error("❌ КРИТИЧЕСКАЯ ОШИБКА: Не найдено ни одного курса")
            return 1

        logger.info(f"✅ Найдено курсов для обработки: {len(courses)}")

        # Шаг 4: Сброс кэша (если запрошено)
        if args.reset_cache:
            logger.info("\n" + "-" * 70)
            logger.info("🔄 Шаг 4: Сброс кэша рабочих endpoint'ов")
            logger.info("-" * 70)

            api_client.working_endpoints_cache = {}
            try:
                if api_client.working_endpoints_cache_file.exists():
                    api_client.working_endpoints_cache_file.unlink()
                    logger.info(f"✅ Файл кэша удален")
            except Exception as e:
                logger.warning(f"⚠️  Не удалось удалить файл кэша: {e}")

        # Шаг 5: Генерация отчетов
        logger.info("\n" + "-" * 70)
        logger.info("📊 Шаг 5: Генерация отчетов")
        logger.info("-" * 70)

        report_generator = ReportGeneratorService(api_client)
        stats = report_generator.generate_reports_for_courses(
            courses, args.report_definitions
        )

        # Вывод статистики
        report_generator.log_statistics(stats, len(courses))

        # Проверка на критическую ошибку
        if report_generator.is_critical_failure(stats):
            logger.error("❌ КРИТИЧЕСКАЯ ОШИБКА: Не удалось сгенерировать ни один отчет")
            return 1

        return 0

    except Exception as e:
        logger.critical(f"❌ КРИТИЧЕСКАЯ ОШИБКА: {str(e)}", exc_info=True)
        return 1

    finally:
        api_client.close()
        logger.info("🛑 Скрипт завершил работу")


if __name__ == "__main__":
    sys.exit(main())
