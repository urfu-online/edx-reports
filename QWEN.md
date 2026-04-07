# Проект: Отчеты по курсам Open edX

## Обзор проекта

Python-проект для сбора, генерации и анализа отчетов по курсам платформы **Open edX**. Предоставляет инструменты для:

- Генерации отчетов через **Instructor API** (оценки, профили студентов, ORA-данные и др.)
- Сканирования локальных CSV-отчетов
- Веб-интерфейсов для просмотра и скачивания отчетов (Streamlit, NiceGUI)
- Копирования только актуальных (последних) отчетов по каждому курсу

## Структура проекта

```
reports/
├── api/
│   └── client.py              # OpenEdxApiClient — аутентификация, курсы, генерация отчётов
├── config/
│   ├── settings.py            # Глобальные настройки (Settings)
│   └── logging_config.py      # Контекстное логирование с push/pop через стек
├── utils/
│   ├── report_types.py        # Enum ReportType — единый источник правды для типов
│   └── filename_parser.py     # Единый парсер имён файлов отчётов
├── main.py                    # CLI: генерация отчётов через Instructor API
├── course_reports.py          # Бизнес-логика: курсы, сканирование, обработка данных
├── reports.py                 # Streamlit-интерфейс
├── nicegui_reports.py         # NiceGUI-интерфейс
├── copy_latest_reports.py     # CLI: копирование последних отчётов
├── extract_course_ids.py      # Утилита: извлечение course_id из имён файлов
├── test_reports.py            # Юнит-тесты (course_reports, log_context)
├── test_filename_parser.py    # Юнит-тесты (filename_parser)
├── test_copy_latest_reports.py # Юнит-тесты (copy_latest_reports)
├── test_logging.py            # Юнит-тесты (logging_config)
├── requirements.txt           # Зависимости
├── .env.example               # Шаблон переменных окружения
├── courses.txt                # Список course_id
└── working_endpoints_cache.json # Кэш рабочих endpoint'ов API
```

## Ключевые компоненты

### 1. API клиент (`api/client.py`)

Класс `OpenEdxApiClient` поддерживает **context manager** (`with OpenEdxApiClient() as client:`).

| Метод | Описание |
|-------|----------|
| `authenticate()` | Аутентификация через `/login_ajax` с CSRF-токеном |
| `get_user_info()` | Информация о пользователе (права staff/superuser) |
| `get_courses_list()` | Список курсов с постраничной навигацией |
| `generate_report()` | Генерация отчёта через Instructor API (с кэшированием endpoint'ов) |
| `check_report_status()` | Проверка статуса задачи генерации |
| `download_report()` | Скачивание отчёта и сохранение в кэш |
| `close()` | Закрытие сессии + сохранение кэша |

**Особенности:**
- Context manager (`__enter__`/`__exit__`) для автоматического закрытия сессии
- CSRF-токен — домен извлекается динамически из `base_url`
- Чувствительные данные (пароль, CSRF) маскируются в логах
- Кэширует рабочие endpoint'ы в `working_endpoints_cache.json` (TTL 24ч)

### 2. Бизнес-логика (`course_reports.py`)

| Функция | Описание |
|---------|----------|
| `get_all_courses()` | Получение списка курсов через API (использует context manager) |
| `extract_course_short_id()` | `course-v1:UrFU+PYTHON+2025_fall` → `UrFU_PYTHON_2025_fall` |
| `extract_course_run()` | Извлечение запуска курса (RUN) |
| `scan_grade_reports()` | Сканирование директории с CSV-отчётами |
| `process_courses_data()` | Обработка данных — включает курсы без отчётов |

### 3. Утилиты (`utils/`)

**`report_types.py`** — enum `ReportType` со всеми типами отчётов:
- `grade_report`, `problem_grade_report`
- `student_profile_info`, `may_enroll_info`, `anonymized_ids`
- `ORA_data`, `ORA_summary`
- `proctored_exam_results_report`

**`filename_parser.py`** — единый парсер имён файлов. Поддерживает:
- Полный формат: `UrFU_{code}_{semester}_{type}_{date}.csv`
- Короткий формат: `{course_id}_{type}_{date}.csv`

### 4. Генерация отчётов (`main.py`)

CLI-скрипт для генерации отчётов через Instructor API.

```bash
python main.py                              # Все отчёты по всем курсам
python main.py --reports grade_report       # Только оценки
python main.py --courses-file courses.txt   # По списку курсов
python main.py --reset-cache                # Сброс кэша endpoint'ов
```

### 5. Копирование отчётов (`copy_latest_reports.py`)

Находит и копиет только последние отчёты для каждой комбинации (курс, тип отчёта).
Возвращает код ошибки (1) при проблемах с копированием.

### 6. Система логирования (`config/logging_config.py`)

| Компонент | Описание |
|-----------|----------|
| `setup_logging()` | Идемпотентна — вызов один раз, повторные игнорируются |
| `set_log_context()` | Установка ключа в контекст |
| `clear_log_context()` | Восстановление предыдущего состояния (через стек) |
| `log_context(**kwargs)` | Контекстный менеджер — гарантирует восстановление |
| `JSONFormatter` | Форматирование логов в JSON |
| `ContextFilter` | Добавление контекста к LogRecord |

**Использование:**
```python
from config.logging_config import log_context, get_logger

logger = get_logger(__name__)

# Рекомендуемый способ — контекстный менеджер
with log_context(operation="generate_reports", course_id=course_id):
    logger.info("Начало генерации...")
# Контекст автоматически восстановлен
```

## Установка и запуск

```bash
pip install -r requirements.txt
```

### Переменные окружения

```bash
TUTOR_ROOT=/projects/edx
OPENEDU_ROOT_URL=https://courses.openedu.urfu.ru
OPENEDU_EMAIL=user@example.com
OPENEDU_USERNAME=service_worker
OPENEDU_PASSWORD=your_password
OPENEDU_CLIENT_ID=your_client_id
OPENEDU_CLIENT_SECRET=your_client_secret
LOG_LEVEL=INFO
REPORT_FRESHNESS_DAYS=5
MAX_API_PAGES=10
```

### Запуск

| Команда | Описание |
|---------|----------|
| `streamlit run reports.py` | Streamlit-интерфейс |
| `python nicegui_reports.py` | NiceGUI-интерфейс |
| `python main.py` | Генерация всех отчётов |
| `python main.py --reports grade_report` | Только отчёт по оценкам |
| `python copy_latest_reports.py /src /dst` | Копирование последних отчётов |
| `./copy-latest.sh` | Быстрый запуск (через TUTOR_ROOT) |
| `python -m pytest test_*.py -v` | Запуск всех тестов (41 тест) |

## Архитектурные паттерны

1. **Context Manager** — `OpenEdxApiClient` для управления ресурсами
2. **Enum** — `ReportType` как единый источник правды для типов отчётов
3. **Strategy** — перебор endpoint'ов с кэшированием рабочего
4. **Contextual Logging** — стек контекста через `contextvars`
5. **Graceful Degradation** — продолжение работы при ошибках отдельных отчётов

## Особенности реализации

- **Аутентификация**: Cookie-based (JWT) через `/login_ajax`, требуется email
- **CSRF Protection**: Домен извлекается из `base_url` динамически
- **Pagination**: Поддержка постраничной навигации (лимит `MAX_API_PAGES`)
- **Error Handling**: Graceful degradation при ошибках отдельных отчётов
- **Logging**: Идемпотентная инициализация, стек контекста, JSON-формат
- **Security**: XSS-экранирование в Streamlit, маскировка секретов в логах
- **Типизация**: Type hints во всех публичных функциях
