import logging
import logging.config
import logging.handlers
import json
import yaml
import os
from pathlib import Path
from typing import Optional, Dict, Any
import threading
from datetime import datetime

from .settings import settings

# Глобальный лок для потокобезопасности
_lock = threading.Lock()

# Контекстный класс для добавления контекста к логам
class LogContext:
    def __init__(self):
        self._context = {}
    
    def set(self, key: str, value: Any):
        self._context[key] = value
    
    def get(self, key: str, default: Any = None):
        return self._context.get(key, default)
    
    def clear(self):
        self._context.clear()
    
    def to_dict(self):
        return self._context.copy()

# Глобальный контекст логирования
_log_context = LogContext()

class ContextFilter(logging.Filter):
    """Фильтр для добавления контекстной информации к логам"""
    
    def filter(self, record):
        # Добавляем контекстную информацию
        context = _log_context.to_dict()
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
        context = _log_context.to_dict()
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
    """Загрузка конфигурации логирования из файла или использование дефолтной"""
    # Пытаемся загрузить YAML конфигурацию
    yaml_config_path = Path("config/logging.yaml")
    if yaml_config_path.exists():
        try:
            with open(yaml_config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            print(f"Ошибка загрузки YAML конфигурации логирования: {e}")
    
    # Пытаемся загрузить JSON конфигурацию
    json_config_path = Path("config/logging.conf")
    if json_config_path.exists():
        try:
            with open(json_config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Ошибка загрузки JSON конфигурации логирования: {e}")
    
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
                "maxBytes": 10 * 1024 * 1024,  # 10MB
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
            "": {  # root logger
                "level": settings.LOG_LEVEL,
                "handlers": ["console", "file"],
                "propagate": False
            }
        }
    }

def setup_logging() -> None:
    """Настройка системы логирования с ротацией и JSON форматом"""
    with _lock:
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
            
        except Exception as e:
            # Резервная конфигурация в случае ошибки
            print(f"Ошибка настройки логирования, используется резервная конфигурация: {e}")
            setup_fallback_logging()

def setup_fallback_logging() -> None:
    """Резервная конфигурация логирования"""
    # Создание форматировщика
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(module)s - %(message)s'
    )
    
    # Настройка корневого логгера
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings.LOG_LEVEL))
    
    # Очистка существующих обработчиков
    root_logger.handlers.clear()
    
    # Создание обработчика для файла с ротацией
    file_handler = logging.handlers.RotatingFileHandler(
        filename=settings.LOG_FILE_PATH,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=10,  # 10 файлов ротации
        encoding='utf-8'
    )
    file_handler.setLevel(getattr(logging, settings.LOG_LEVEL))
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)
    
    # Создание обработчика для консоли
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, settings.LOG_LEVEL))
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

def get_logger(name: str) -> logging.Logger:
    """Получение настроенного логгера
    
    Args:
        name: Имя логгера (обычно __name__)
        
    Returns:
        Настроенный экземпляр логгера
    """
    return logging.getLogger(name)

def set_log_context(key: str, value: Any) -> None:
    """Установка контекстной информации для логов
    
    Args:
        key: Ключ контекста
        value: Значение контекста
    """
    _log_context.set(key, value)

def clear_log_context() -> None:
    """Очистка контекстной информации для логов"""
    _log_context.clear()

def get_log_context() -> Dict[str, Any]:
    """Получение текущего контекста логирования
    
    Returns:
        Словарь с текущим контекстом
    """
    return _log_context.to_dict()