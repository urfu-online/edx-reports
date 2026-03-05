#!/usr/bin/env python3
"""
Скрипт для генерации отчетов об оценках через OpenEdX Instructor API
Использует рабочую авторизацию как в connect.py
"""

import os
import time
import json
from typing import List, Dict, Any, Tuple, Sequence
import argparse
from dataclasses import dataclass

# Импорт модуля конфигурации
from config.settings import settings
from config.logging_config import setup_logging, get_logger
from api.client import OpenEdxApiClient, ReportDefinition

# -----------------------------
# Настройка логгера
# -----------------------------
setup_logging()
logger = get_logger(__name__)

# Импортируем дополнительные функции для контекстного логирования
from config.logging_config import set_log_context, clear_log_context

# -----------------------------
# Определения типов отчетов
# -----------------------------

REPORT_DEFINITIONS: Dict[str, ReportDefinition] = {
    "get_students_profile": ReportDefinition(
        key="get_students_profile",
        trigger_endpoints=("get_students_features/csv", "get_students_profile"),
        task_types=(
            "get_students_features",
            "get_students_profile",
            "student_profile_info",
            "get_students_features/csv",
        ),
        download_types=(
            "student_profile_info",
            "students_features",
            "students_features_csv",
        ),
    ),
    "get_students_who_may_enroll": ReportDefinition(
        key="get_students_who_may_enroll",
        trigger_endpoints=("get_students_who_may_enroll",),
        task_types=("get_students_who_may_enroll", "may_enroll_info"),
        download_types=("may_enroll_info",),
    ),
    "get_student_anonymized_ids": ReportDefinition(
        key="get_student_anonymized_ids",
        trigger_endpoints=("get_anon_ids", "get_student_anonymized_ids"),
        task_types=(
            "get_anon_ids",
            "get_student_anonymized_ids",
            "anonymized_ids",
            "anonimized_ids",
            "anon_ids",
        ),
        download_types=("anonymized_ids", "anonimized_ids", "anon_ids"),
    ),
    "grade_report": ReportDefinition(
        key="grade_report",
        trigger_endpoints=("calculate_grades_csv",),
        task_types=("calculate_grades_csv", "graded", "grade_report"),
        download_types=("grade_report",),
    ),
    "problem_grade_report": ReportDefinition(
        key="problem_grade_report",
        trigger_endpoints=("problem_grade_report", "generate_problem_grade_report"),
        task_types=("problem_grade_report", "problem_grade"),
        download_types=("problem_grade_report",),
    ),
    "ora_data_report": ReportDefinition(
        key="ora_data_report",
        trigger_endpoints=("generate_ora2_data_report", "generate_ora_data_report"),
        task_types=("ora2_data", "ora_data_report"),
        download_types=("ORA_data", "ora2_data"),
    ),
    "ora_summary_report": ReportDefinition(
        key="ora_summary_report",
        trigger_endpoints=(
            "generate_ora2_summary_report",
            "generate_ora2_status_report",
        ),
        task_types=("ora2_summary", "ora2_status", "ora_summary_report"),
        download_types=("ORA_summary", "ora2_summary", "ORA_status", "ora2_status"),
    ),
    # "get_problem_responses": ReportDefinition(
    #     key="get_problem_responses",
    #     trigger_endpoints=("get_problem_responses", "calculate_problem_responses_csv"),
    #     task_types=(
    #         "get_problem_responses",
    #         "calculate_problem_responses_csv",
    #         "problem_responses",
    #         "student_state_from",
    #     ),
    #     download_types=("student_state_from", "student_state_from_block"),
    #     requires_additional_info=True,  # TODO: реализовать выбор block_id.
    # ),
    "proctored_exam_results": ReportDefinition(
        key="proctored_exam_results",
        trigger_endpoints=("get_proctored_exam_results",),
        task_types=("proctored_exam_results",),
        download_types=("proctored_exam_results",),
    ),
    # "onboarding_exam_results": ReportDefinition(
    #     key="onboarding_exam_results",
    #     trigger_endpoints=("generate_onboarding_exam_results",),
    #     task_types=("onboarding_exam_results",),
    #     download_types=("onboarding_exam_results",),
    # ),
}


DEFAULT_REPORT_KEYS: List[str] = list(REPORT_DEFINITIONS.keys())


def resolve_report_definitions(keys: Sequence[str]) -> List[ReportDefinition]:
    """Возвращает список определений по ключам."""
    if not keys or (len(keys) == 1 and keys[0] == "all"):
        return [REPORT_DEFINITIONS[key] for key in DEFAULT_REPORT_KEYS]
    definitions: List[ReportDefinition] = []
    for key in keys:
        if key not in REPORT_DEFINITIONS:
            raise KeyError(f"Unknown report key: {key}")
        definitions.append(REPORT_DEFINITIONS[key])
    return definitions


def retry_operation(operation, max_retries=2, delay=5):
    """
    Повторяет выполнение операции при возникновении ошибок с экспоненциальной задержкой.
    
    Выполняет указанную операцию до max_retries раз в случае возникновения исключений.
    Между попытками делает паузу, которая увеличивается в 2 раза после каждой неудачной попытки.
    
    Args:
        operation (callable): Функция или callable объект, который нужно выполнить.
        max_retries (int, optional): Максимальное количество попыток выполнения. По умолчанию 2.
        delay (int, optional): Начальная задержка между попытками в секундах. По умолчанию 5.
        
    Returns:
        Any: Результат выполнения операции, если она завершилась успешно.
        
    Raises:
        Exception: Исключение, возникшее при последней неудачной попытке выполнения операции.
        
    Example:
        >>> def risky_operation():
        ...     # Какая-то операция, которая может завершиться ошибкой
        ...     pass
        >>>
        >>> result = retry_operation(risky_operation, max_retries=3, delay=2)
    """
    for attempt in range(max_retries):
        try:
            return operation()
        except Exception as e:
            logger.warning(f"🔄 Попытка {attempt + 1}/{max_retries} не удалась: {str(e)}")
            if attempt < max_retries - 1:
                logger.info(f"⏱️ Повтор через {delay} секунд...")
                time.sleep(delay)
                delay *= 2  # Экспоненциальная задержка
            else:
                logger.error("❌ Все попытки исчерпаны")
                raise


def parse_arguments() -> Tuple[List[ReportDefinition], bool, str]:
   """Парсит аргументы командной строки и возвращает список определений отчетов для генерации, флаг сброса кэша и путь к файлу курсов.

   Returns:
       Tuple[List[ReportDefinition], bool, str]: Кортеж из списка определений отчетов, флага сброса кэша и пути к файлу курсов.
   """
   parser = argparse.ArgumentParser(
       description="Скрипт для генерации отчетов через OpenEdX Instructor API",
       formatter_class=argparse.RawDescriptionHelpFormatter,
       epilog="""
   Примеры использования:
     python main.py                                    # Генерация всех отчетов (по умолчанию)
     python main.py --reports all                      # Генерация всех отчетов
     python main.py --reports grade_report             # Генерация только отчета по оценкам
     python main.py --reports grade_report,problem_grade_report  # Генерация нескольких отчетов
     python main.py --reports get_students_profile,get_student_anonymized_ids  # Генерация нескольких отчетов
     python main.py --reset-cache                      # Сброс кэша рабочих endpoint'ов
     python main.py --reports all --reset-cache        # Генерация всех отчетов с предварительным сбросом кэша
     python main.py --courses-file courses.txt         # Генерация отчетов по списку курсов из файла
       """
   )

   parser.add_argument(
       '--reports',
       type=str,
       default='all',
       help='Список отчетов для генерации, разделенных запятыми. По умолчанию: all (все отчеты). '
            'Доступные отчеты: ' + ', '.join(DEFAULT_REPORT_KEYS) + '.'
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
       help='Путь к файлу со списком course_id (по одному в строке). Если указан, курсы не запрашиваются через API.'
   )

   args = parser.parse_args()

   # Парсим список отчетов
   if args.reports.lower() == 'all':
       report_keys = 'all'
   else:
       report_keys = [key.strip() for key in args.reports.split(',') if key.strip()]

   # Получаем определения отчетов
   try:
       report_definitions = resolve_report_definitions(report_keys if report_keys != 'all' else ['all'])
       return report_definitions, args.reset_cache, args.courses_file
   except KeyError as e:
       logger.error(f"❌ Неизвестный тип отчета: {e}")
       logger.info("Доступные типы отчетов: " + ", ".join(DEFAULT_REPORT_KEYS))
       raise SystemExit(1)


def main():
    """
    Основная функция скрипта генерации отчетов об оценках.

    Выполняет следующие шаги:
    1. Настраивает логирование и загружает переменные окружения
    2. Парсит аргументы командной строки
    3. Создает аутентифицированную сессию через /login_ajax
    4. Получает информацию о пользователе и проверяет права доступа
    5. Получает список курсов (из файла или через API)
    6. Генерирует отчеты об оценках для каждого курса с повторными попытками при ошибках
    7. Выводит итоговую статистику

    Args:
        None

    Returns:
        int: Код завершения программы:
            - 0: Успешное завершение (все отчеты сгенерированы или большинство успешно)
            - 1: Критическая ошибка (не удалось сгенерировать ни один отчет)

    Example:
        >>> exit_code = main()
        >>> sys.exit(exit_code)
    """
    # Устанавливаем контекст для логирования
    set_log_context("script", "main")
    set_log_context("operation", "generate_reports")

    try:
        # Парсим аргументы командной строки в первую очередь
        report_definitions, reset_cache, courses_file = parse_arguments()
        report_keys = [rd.key for rd in report_definitions]

        logger.info("=" * 70)
        logger.info("🚀 ЗАПУСК СКРИПТА ГЕНЕРАЦИИ ОТЧЕТОВ ОБ ОЦЕНКАХ")
        logger.info("=" * 70)
        logger.info(f"🌐 Базовый URL: {settings.OPENEDU_ROOT_URL}")
        logger.info(f"👤 Пользователь: {settings.OPENEDU_USERNAME}")
        # Используем email из переменной окружения OPENEDU_EMAIL, если она определена
        email = os.environ.get("OPENEDU_EMAIL", settings.OPENEDU_EMAIL)
        logger.info(f"📧 Для аутентификации будет использован email: {email}")
        logger.info(f"📊 Типы отчетов: {', '.join(report_keys)}")
        if courses_file:
            logger.info(f"📁 Список курсов загружается из файла: {courses_file}")
        else:
            logger.info("📚 Список курсов будет получен через API")

        # Создаем клиент API
        api_client = OpenEdxApiClient()

        # Шаг 1: Аутентификация через /login_ajax
        logger.info("\n" + "-" * 70)
        logger.info("🔐 Шаг 1: Аутентификация через /login_ajax")
        logger.info("-" * 70)

        api_client.authenticate()
        logger.info("✅ Сессия успешно создана")

        # Шаг 2: Получение информации о пользователе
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
            logger.warning("⚠️ ПРЕДУПРЕЖДЕНИЕ: Пользователь не имеет прав staff/superuser. Некоторые операции могут завершиться ошибкой.")
            logger.warning("ℹ️  Для генерации отчетов об оценках требуются права инструктора или администратора курса")

        # Если запрошен сброс кэша, очищаем его
        if reset_cache:
            logger.info("🔄 Запрошен сброс кэша рабочих endpoint'ов")
            api_client.working_endpoints_cache = {}
            # Удаляем файл кэша, если он существует
            if os.path.exists(api_client.working_endpoints_cache_file):
                try:
                    os.remove(api_client.working_endpoints_cache_file)
                    logger.info(f"✅ Файл кэша {api_client.working_endpoints_cache_file} удален")
                except Exception as e:
                    logger.warning(f"⚠️  Не удалось удалить файл кэша: {e}")

        # Шаг 3: Получение списка курсов (из файла или через API)
        logger.info("\n" + "-" * 70)
        logger.info("📚 Шаг 3: Получение списка курсов")
        logger.info("-" * 70)

        # Получаем список курсов (из файла или через API)
        courses = []
        if courses_file:
            # Загрузка курсов из файла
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
                return 1
        else:
            # Получение курсов через API
            courses = api_client.get_courses_list()

        if not courses:
            logger.error("❌ КРИТИЧЕСКАЯ ОШИБКА: Не найдено ни одного курса для обработки")
            return 1

        logger.info(f"✅ Найдено курсов для обработки: {len(courses)}")
        
        # Шаг 5: Генерация отчетов для каждого курса
        logger.info("\n" + "-" * 70)
        logger.info("📊 Шаг 5: Генерация отчетов для каждого курса")
        logger.info("-" * 70)
        
        # Статистика по отчетам
        total_reports = 0
        successful_reports = 0
        failed_reports = 0
        skipped_reports = 0
        
        # Словарь для отслеживания доступных и недоступных типов отчетов
        available_report_types = set()
        unavailable_report_types = set()
        
        for i, course in enumerate(courses, 1):
            course_id = course.get("id")
            course_name = course.get("name", "Безымянный курс")
            
            if not course_id:
                logger.warning(f"⚠️ Пропуск курса без ID: {course_name}")
                continue
            
            logger.info(f"\n📖 Курс {i}/{len(courses)}: {course_name} ({course_id})")
            
            # Генерация всех запрошенных отчетов для курса
            for j, report_definition in enumerate(report_definitions, 1):
                total_reports += 1
                logger.info(f"  📄 Отчет {j}/{len(report_definitions)}: {report_definition.key}")
                
                try:
                    # Генерация отчета с повторными попытками
                    result = retry_operation(
                        lambda rd=report_definition: api_client.generate_report(course_id, course_name, rd),
                        max_retries=2,
                        delay=5
                    )
                    
                    # Обновляем статистику в зависимости от результата
                    if result.get("status") == "skipped":
                        skipped_reports += 1
                        unavailable_report_types.add(report_definition.key)
                        logger.info(f"    ⏭️  Отчет '{report_definition.key}' пропущен")
                    elif result.get("status") == "failed":
                        failed_reports += 1
                        unavailable_report_types.add(report_definition.key)
                        logger.info(f"    ❌ Отчет '{report_definition.key}' не удалось сгенерировать")
                    else:
                        successful_reports += 1
                        available_report_types.add(report_definition.key)
                        logger.info(f"    ✅ Отчет '{report_definition.key}' успешно сгенерирован")
                        
                except Exception as e:
                    failed_reports += 1
                    unavailable_report_types.add(report_definition.key)
                    logger.error(f"    ❌ Не удалось сгенерировать отчет '{report_definition.key}' для курса {course_name} ({course_id}): {str(e)}")
                    # Продолжаем генерацию других отчетов, не останавливаемся из-за ошибки
            
            # Пауза между курсами
            if i < len(courses):
                logger.info(f"    ⏱️  Пауза 2 секунды перед обработкой следующего курса...")
                time.sleep(2)
        
        # Итоговая статистика
        logger.info("\n" + "=" * 70)
        logger.info("✅ ГЕНЕРАЦИЯ ОТЧЕТОВ ЗАВЕРШЕНА")
        logger.info("=" * 70)
        logger.info(f"📊 Всего курсов: {len(courses)}")
        logger.info(f"📊 Всего отчетов: {total_reports}")
        logger.info(f"✅ Успешно сгенерировано отчетов: {successful_reports}")
        logger.info(f"⏭️  Пропущено отчетов: {skipped_reports}")
        logger.info(f"❌ Не удалось сгенерировать отчетов: {failed_reports}")
        
        # Выводим информацию о доступных и недоступных типах отчетов
        if available_report_types:
            logger.info(f"🟢 Доступные типы отчетов: {', '.join(sorted(available_report_types))}")
        if unavailable_report_types:
            logger.info(f"🔴 Недоступные типы отчетов: {', '.join(sorted(unavailable_report_types))}")
        
        logger.info("=" * 70)
        
        # Если все операции завершились неудачей, выходим с ошибкой
        if failed_reports == total_reports and total_reports > 0:
            logger.error("❌ КРИТИЧЕСКАЯ ОШИБКА: Не удалось сгенерировать ни один отчет")
            return 1
        
        return 0
    
    except Exception as e:
        logger.critical(f"❌ КРИТИЧЕСКАЯ ОШИБКА выполнения скрипта: {str(e)}", exc_info=True)
        return 1
    
    finally:
        # Закрываем клиент API (сохраняем кэш)
        if 'api_client' in locals():
            api_client.close()
        logger.info("🛑 Скрипт завершил работу")
        # Очищаем контекст после завершения операции
        clear_log_context()


if __name__ == "__main__":
    # Запускаем скрипт и выходим с соответствующим кодом
    exit(main())