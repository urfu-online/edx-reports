# Система логирования

## Обзор

Проект использует расширенную систему логирования, которая предоставляет следующие возможности:

- Структурированное логирование в формате JSON
- Контекстную информацию в логах
- Гибкую конфигурацию через файлы
- Ротацию логов по размеру и времени
- Различные уровни логирования для разных модулей

## Конфигурация

Система логирования может быть настроена через конфигурационные файлы:

1. `config/logging.yaml` - основная конфигурация в формате YAML (приоритетный формат)
2. `config/logging.conf` - альтернативная конфигурация в формате JSON

Если ни один из файлов не найден, используется дефолтная конфигурация.

## Переменные окружения

Следующие переменные окружения влияют на систему логирования:

- `LOG_LEVEL` - уровень логирования (DEBUG, INFO, WARNING, ERROR, CRITICAL), по умолчанию INFO
- `LOG_FILE_PATH` - путь к файлу логов, по умолчанию ./logs/app.log

Дополнительные переменные окружения:

- `TUTOR_ROOT` - корневая директория Tutor, используется для определения пути к отчетам
- `OPENEDU_EMAIL` - email пользователя для аутентификации (если не задан, используется API_CLIENT_ID)

## Форматы логов

### Стандартный формат (консоль)

```
2023-01-01 12:00:00,000 - module_name - INFO - function_name - Сообщение
```

### JSON формат (файлы)

```json
{
  "timestamp": "2023-01-01T12:00:00",
  "level": "INFO",
  "logger": "module_name",
  "module": "module_file",
  "function": "function_name",
  "line": 123,
  "message": "Сообщение",
  "context": {
    "user_id": 123,
    "request_id": "req-001"
  }
}
```

## Использование в коде

### Базовое использование

```python
from config.logging_config import setup_logging, get_logger

# Настройка логирования (выполняется один раз при запуске приложения)
setup_logging()

# Получение логгера
logger = get_logger(__name__)

# Логирование сообщений
logger.debug("Debug сообщение")
logger.info("Info сообщение")
logger.warning("Warning сообщение")
logger.error("Error сообщение")
logger.critical("Critical сообщение")
```

### Контекстное логирование

```python
from config.logging_config import set_log_context, clear_log_context

# Установка контекста
set_log_context("user_id", 123)
set_log_context("request_id", "req-001")

# Все последующие логи будут содержать этот контекст
logger.info("Сообщение с контекстом")

# Очистка контекста
clear_log_context()
```

## Ротация логов

Система поддерживает два типа ротации:

1. **По размеру** - файлы ротируются при достижении 10MB
2. **По времени** - файлы ротируются ежедневно в полночь

## Уровни логирования

Для разных модулей можно настраивать различные уровни логирования:

- `api` - DEBUG уровень для подробного логирования API вызовов
- `course_reports` - INFO уровень для логирования обработки курсов
- Корневой логгер - INFO уровень по умолчанию

## Примеры конфигурации

### YAML конфигурация

```yaml
version: 1
disable_existing_loggers: false

formatters:
  standard:
    format: "%(asctime)s - %(name)s - %(levelname)s - %(module)s - %(message)s"
  json:
    "()": config.logging_config.JSONFormatter

filters:
  context:
    "()": config.logging_config.ContextFilter

handlers:
  console:
    class: logging.StreamHandler
    level: INFO
    formatter: standard
    filters: [context]
    stream: ext://sys.stdout

  file:
    class: logging.handlers.RotatingFileHandler
    level: INFO
    formatter: json
    filters: [context]
    filename: logs/app.json.log
    maxBytes: 10485760
    backupCount: 10
    encoding: utf-8

loggers:
  "":
    level: INFO
    handlers: [console, file]
    propagate: false
```

### JSON конфигурация

```json
{
  "version": 1,
  "disable_existing_loggers": false,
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
      "level": "INFO",
      "formatter": "standard",
      "filters": ["context"],
      "stream": "ext://sys.stdout"
    },
    "file": {
      "class": "logging.handlers.RotatingFileHandler",
      "level": "INFO",
      "formatter": "json",
      "filters": ["context"],
      "filename": "logs/app.json.log",
      "maxBytes": 10485760,
      "backupCount": 10,
      "encoding": "utf-8"
    }
  },
  "loggers": {
    "": {
      "level": "INFO",
      "handlers": ["console", "file"],
      "propagate": false
    }
  }
}