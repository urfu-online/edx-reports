"""
Модуль для повторного выполнения операций с экспоненциальной задержкой.

Предоставляет декоратор @retry и функцию retry_operation для обработки
временных ошибок и нестабильности внешних сервисов.
"""

import time
import logging
from functools import wraps
from typing import Callable, Any, Optional, Tuple, Type

logger = logging.getLogger(__name__)


def retry(
    max_retries: int = 2,
    delay: float = 5.0,
    backoff: float = 2.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,)
):
    """
    Декоратор для повторного выполнения функции с экспоненциальной задержкой.

    Args:
        max_retries: Максимальное количество попыток выполнения. По умолчанию 2.
        delay: Начальная задержка между попытками в секундах. По умолчанию 5.0.
        backoff: Множитель задержки после каждой неудачной попытки. По умолчанию 2.0.
        exceptions: Кортеж исключений, при которых следует повторять попытку.
                    По умолчанию перехватывает все Exception.

    Returns:
        Декоратор для обёртывания функции.

    Example:
        >>> @retry(max_retries=3, delay=2)
        ... def risky_operation():
        ...     # Код, который может завершиться ошибкой
        ...     pass
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            current_delay = delay
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    if attempt == max_retries - 1:
                        logger.error(f"❌ Все попытки исчерпаны после {max_retries} попыток")
                        raise
                    logger.warning(f"🔄 Попытка {attempt + 1}/{max_retries} не удалась: {e}")
                    logger.info(f"⏱️ Повтор через {current_delay} секунд...")
                    time.sleep(current_delay)
                    current_delay *= backoff
        return wrapper
    return decorator


def retry_operation(
    operation: Callable[[], Any],
    max_retries: int = 2,
    delay: float = 5.0,
    backoff: float = 2.0
) -> Any:
    """
    Выполняет операцию с retry-логикой и экспоненциальной задержкой.

    Args:
        operation: Функция без аргументов для выполнения.
        max_retries: Максимальное количество попыток. По умолчанию 2.
        delay: Начальная задержка в секундах. По умолчанию 5.0.
        backoff: Множитель задержки. По умолчанию 2.0.

    Returns:
        Результат выполнения операции.

    Raises:
        Exception: Исключение последней неудачной попытки.

    Example:
        >>> result = retry_operation(
        ...     lambda: api_client.generate_report(course_id, course_name, report_def),
        ...     max_retries=3,
        ...     delay=5
        ... )
    """
    current_delay = delay
    for attempt in range(max_retries):
        try:
            return operation()
        except Exception as e:
            if attempt == max_retries - 1:
                logger.error(f"❌ Все попытки исчерпаны после {max_retries} попыток")
                raise
            logger.warning(f"🔄 Попытка {attempt + 1}/{max_retries} не удалась: {e}")
            logger.info(f"⏱️ Повтор через {current_delay} секунд...")
            time.sleep(current_delay)
            current_delay *= backoff
