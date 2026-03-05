"""
Сервис генерации отчётов для курсов Open edX.

Инкапсулирует бизнес-логику генерации отчётов через Instructor API.
"""

import time
from typing import List, Dict, Any, Set
from dataclasses import dataclass

from config.logging_config import get_logger
from api.client import OpenEdxApiClient, ReportDefinition
from utils.retry import retry_operation

logger = get_logger(__name__)


@dataclass
class ReportStatistics:
    """Статистика генерации отчётов."""
    total_reports: int = 0
    successful_reports: int = 0
    failed_reports: int = 0
    skipped_reports: int = 0
    available_report_types: Set[str] = None
    unavailable_report_types: Set[str] = None

    def __post_init__(self):
        if self.available_report_types is None:
            self.available_report_types = set()
        if self.unavailable_report_types is None:
            self.unavailable_report_types = set()


class ReportGeneratorService:
    """
    Сервис для генерации отчётов по курсам.

    Отвечает за:
    - Генерацию отчётов для каждого курса
    - Обработку ошибок и повторные попытки
    - Сбор статистики выполнения
    """

    def __init__(
        self,
        api_client: OpenEdxApiClient,
        max_retries: int = 2,
        retry_delay: float = 5.0,
        course_delay: float = 2.0
    ):
        """
        Инициализация сервиса генерации отчётов.

        Args:
            api_client: Клиент для работы с Open edX API.
            max_retries: Количество попыток генерации отчёта.
            retry_delay: Задержка между попытками (сек).
            course_delay: Задержка между курсами (сек).
        """
        self.api_client = api_client
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.course_delay = course_delay

    def generate_reports_for_courses(
        self,
        courses: List[Dict[str, Any]],
        report_definitions: List[ReportDefinition]
    ) -> ReportStatistics:
        """
        Генерирует отчёты для списка курсов.

        Args:
            courses: Список курсов с полями id и name.
            report_definitions: Определения отчётов для генерации.

        Returns:
            ReportStatistics: Статистика выполнения операции.
        """
        stats = ReportStatistics()

        if not courses:
            logger.error("❌ КРИТИЧЕСКАЯ ОШИБКА: Не найдено ни одного курса для обработки")
            return stats

        logger.info(f"✅ Найдено курсов для обработки: {len(courses)}")

        # Генерация отчетов для каждого курса
        logger.info("\n" + "-" * 70)
        logger.info("📊 Генерация отчетов для каждого курса")
        logger.info("-" * 70)

        for i, course in enumerate(courses, 1):
            course_id = course.get("id")
            course_name = course.get("name", "Безымянный курс")

            if not course_id:
                logger.warning(f"⚠️ Пропуск курса без ID: {course_name}")
                continue

            logger.info(f"\n📖 Курс {i}/{len(courses)}: {course_name} ({course_id})")

            # Генерация всех запрошенных отчетов для курса
            for j, report_definition in enumerate(report_definitions, 1):
                stats.total_reports += 1
                logger.info(f"  📄 Отчет {j}/{len(report_definitions)}: {report_definition.key}")

                try:
                    # Генерация отчета с повторными попытками
                    result = retry_operation(
                        lambda rd=report_definition: self.api_client.generate_report(
                            course_id, course_name, rd
                        ),
                        max_retries=self.max_retries,
                        delay=self.retry_delay
                    )

                    # Обновляем статистику в зависимости от результата
                    self._update_statistics(stats, report_definition.key, result)

                except Exception as e:
                    stats.failed_reports += 1
                    stats.unavailable_report_types.add(report_definition.key)
                    logger.error(
                        f"    ❌ Не удалось сгенерировать отчет '{report_definition.key}' "
                        f"для курса {course_name} ({course_id}): {str(e)}"
                    )

            # Пауза между курсами
            if i < len(courses):
                logger.info(f"    ⏱️  Пауза {self.course_delay} секунды перед обработкой следующего курса...")
                time.sleep(self.course_delay)

        return stats

    def _update_statistics(
        self,
        stats: ReportStatistics,
        report_key: str,
        result: Dict[str, Any]
    ) -> None:
        """
        Обновляет статистику в зависимости от результата генерации.

        Args:
            stats: Объект статистики для обновления.
            report_key: Ключ отчёта.
            result: Результат генерации отчёта.
        """
        if result.get("status") == "skipped":
            stats.skipped_reports += 1
            stats.unavailable_report_types.add(report_key)
            logger.info(f"    ⏭️  Отчет '{report_key}' пропущен")
        elif result.get("status") == "failed":
            stats.failed_reports += 1
            stats.unavailable_report_types.add(report_key)
            logger.info(f"    ❌ Отчет '{report_key}' не удалось сгенерировать")
        else:
            stats.successful_reports += 1
            stats.available_report_types.add(report_key)
            logger.info(f"    ✅ Отчет '{report_key}' успешно сгенерирован")

    def log_statistics(self, stats: ReportStatistics, total_courses: int) -> None:
        """
        Выводит итоговую статистику в лог.

        Args:
            stats: Объект статистики.
            total_courses: Общее количество обработанных курсов.
        """
        logger.info("\n" + "=" * 70)
        logger.info("✅ ГЕНЕРАЦИЯ ОТЧЕТОВ ЗАВЕРШЕНА")
        logger.info("=" * 70)
        logger.info(f"📊 Всего курсов: {total_courses}")
        logger.info(f"📊 Всего отчетов: {stats.total_reports}")
        logger.info(f"✅ Успешно сгенерировано отчетов: {stats.successful_reports}")
        logger.info(f"⏭️  Пропущено отчетов: {stats.skipped_reports}")
        logger.info(f"❌ Не удалось сгенерировать отчетов: {stats.failed_reports}")

        if stats.available_report_types:
            logger.info(
                f"🟢 Доступные типы отчетов: {', '.join(sorted(stats.available_report_types))}"
            )
        if stats.unavailable_report_types:
            logger.info(
                f"🔴 Недоступные типы отчетов: {', '.join(sorted(stats.unavailable_report_types))}"
            )
        logger.info("=" * 70)

    def is_critical_failure(self, stats: ReportStatistics) -> bool:
        """
        Проверяет, была ли критическая ошибка (все отчёты не сгенерированы).

        Args:
            stats: Объект статистики.

        Returns:
            True если все отчёты не сгенерированы.
        """
        return (
            stats.failed_reports == stats.total_reports
            and stats.total_reports > 0
        )
