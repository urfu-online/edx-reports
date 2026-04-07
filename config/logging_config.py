"""
Модуль настройки логирования.

Использует contextvars для потокобезопасного контекстного логирования.
Поддерживает стек контекста через Token для корректной работы с вложенными вызовами.
"""

import logging
import logging.config
import logging.handlers
import json
import yaml
import os
from pathlib import Path
from typing import Optional, Dict, Any
from contextvars import ContextVar, Token
from contextlib import contextmanager
from datetime import datetime

from .settings import settings

# Стек полных состояний контекста для поддержки вложенности через log_context
_log_context: ContextVar[Dict[str, Any]] = ContextVar('log_context', default={})
_context_stack: ContextVar[list] = ContextVar('context_stack', default=[])


class ContextFilter(logging.Filter):
    """Фильтр для добавления контекстной информации к логам"""

    def filter(self, record):
        # Добавляем контекстную информацию
        context = get_log_context()
        for key, value in context.items():
            setattr(record, key, value)
        return True


class JSONFormatter(logging.Formatter):
    """Форматировщик для вывода логов в JSON формате"""

    def format(self, record):
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "message": record.getMessage(),
        }

        # Добавляем контекстную информацию
        context = get_log_context()
        if context:
            log_entry["context"] = context

        # Добавляем информацию об исключении, если есть
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        # Добавляем дополнительные поля, если есть
        for key, value in record.__dict__.items():
            if key not in ["name", "msg", "args", "levelname", "levelno", "pathname",
                          "filename", "module", "lineno", "funcName", "created",
                          "msecs", "relativeCreated", "thread", "threadName",
                          "processName", "process", "exc_info", "exc_text",
                          "stack_info", "message"]:
                log_entry[key] = value

        return json.dumps(log_entry, ensure_ascii=False)


def load_logging_config() -> Dict[str, Any]:
    """
    Загрузка конфигурации логирования из YAML файла.

    Returns:
        Словарь с конфигурацией логирования.
    """
    yaml_config_path = Path("config/logging.yaml")
    if yaml_config_path.exists():
        try:
            with open(yaml_config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            print(f"Ошибка загрузки YAML конфигурации логирования: {e}")

    # Дефолтная конфигурация
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "standard": {
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(module)s - %(message)s"
            },
            "json": {
                "()": "config.logging_config.JSONFormatter"
            }
        },
        "filters": {
            "context": {
                "()": "config.logging_config.ContextFilter"
            }
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "level": settings.LOG_LEVEL,
                "formatter": "standard",
                "filters": ["context"],
                "stream": "ext://sys.stdout"
            },
            "file": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": settings.LOG_LEVEL,
                "formatter": "json",
                "filters": ["context"],
                "filename": str(settings.LOG_FILE_PATH),
                "maxBytes": 10 * 1024 * 1024,
                "backupCount": 10,
                "encoding": "utf-8"
            },
            "timed_file": {
                "class": "logging.handlers.TimedRotatingFileHandler",
                "level": settings.LOG_LEVEL,
                "formatter": "json",
                "filters": ["context"],
                "filename": str(settings.LOG_FILE_PATH.with_suffix('.timed.log')),
                "when": "midnight",
                "interval": 1,
                "backupCount": 30,
                "encoding": "utf-8"
            }
        },
        "loggers": {
            "": {
                "level": settings.LOG_LEVEL,
                "handlers": ["console", "file"],
                "propagate": False
            }
        }
    }


# Флаг для предотвращения повторной инициализации логирования
_logging_initialized = False


def setup_logging() -> None:
    """Настройка системы логирования с ротацией и JSON форматом.

    Вызывается только один раз — последующие вызовы игнорируются.
    """
    global _logging_initialized
    if _logging_initialized:
        return

    try:
        # Создание директории для логов
        settings.LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)

        # Загрузка конфигурации
        config = load_logging_config()

        # Применение конфигурации
        logging.config.dictConfig(config)

        # Установка уровней для известных библиотек
        logging.getLogger("urllib3").setLevel(logging.WARNING)
        logging.getLogger("requests").setLevel(logging.WARNING)

        _logging_initialized = True

    except Exception as e:
        # Резервная конфигурация в случае ошибки
        print(f"Ошибка настройки логирования, используется резервная конфигурация: {e}")
        setup_fallback_logging()
        _logging_initialized = True


def setup_fallback_logging() -> None:
    """Резервная конфигурация логирования"""
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(module)s - %(message)s'
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings.LOG_LEVEL))
    root_logger.handlers.clear()

    file_handler = logging.handlers.RotatingFileHandler(
        filename=settings.LOG_FILE_PATH,
        maxBytes=10*1024*1024,
        backupCount=10,
        encoding='utf-8'
    )
    file_handler.setLevel(getattr(logging, settings.LOG_LEVEL))
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, settings.LOG_LEVEL))
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)


def get_logger(name: str) -> logging.Logger:
    """
    Получение настроенного логгера.

    Args:
        name: Имя логгера (обычно __name__)

    Returns:
        Настроенный экземпляр логгера.
    """
    return logging.getLogger(name)


def set_log_context(key: str, value: Any) -> None:
    """
    Установка контекстной информации для логов (потокобезопасно).

    Args:
        key: Ключ контекста.
        value: Значение контекста.
    """
    context = _log_context.get().copy()
    context[key] = value
    _log_context.set(context)


def clear_log_context() -> None:
    """
    Очистка всей контекстной информации (потокобезопасно).

    Для вложенного контекста используйте контекстный менеджер log_context().
    """
    stack = _context_stack.get().copy()
    if stack:
        # Восстанавливаем предыдущее состояние
        prev_context = stack.pop()
        _log_context.set(prev_context)
        _context_stack.set(stack)
    else:
        _log_context.set({})


@contextmanager
def log_context(**kwargs):
    """
    Контекстный менеджер для удобной установки/восстановления контекста логирования.

    Сохраняет полное текущее состояние и восстанавливает его при выходе.

    Пример использования:
        with log_context(operation="generate_reports", course_id=course_id):
            # код, логи которого будут содержать контекст
            ...
    """
    # Сохраняем текущее состояние в стек
    current = _log_context.get().copy()
    stack = _context_stack.get().copy()
    stack.append(current)
    _context_stack.set(stack)

    # Устанавливаем новый контекст
    new_context = current.copy()
    for key, value in kwargs.items():
        new_context[key] = value
    _log_context.set(new_context)

    try:
        yield
    finally:
        # Восстанавливаем предыдущее состояние
        clear_log_context()


def get_log_context() -> Dict[str, Any]:
    """
    Получение текущего контекста логирования (потокобезопасно).

    Returns:
        Словарь с текущим контекстом.
    """
    return _log_context.get().copy()
