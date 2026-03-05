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
│   └── client.py              # OpenEdxApiClient — аутентификация, получение курсов, генерация отчетов
├── config/
│   ├── settings.py            # Глобальные настройки (Settings)
│   ├── logging_config.py      # Настройка логирования с контекстом
│   ├── logging.yaml           # YAML-конфигурация логирования
│   └── logging.conf           # JSON-конфигурация логирования
├── docs/                      # Документация
├── logs/                      # Логи приложения
├── latest_reports/            # Директория для актуальных отчетов
├── venv/                      # Виртуальное окружение Python
│
├── main.py                    # CLI: генерация отчетов через Instructor API
├── course_reports.py          # Бизнес-логика: получение курсов, сканирование отчетов
├── reports.py                 # Streamlit-интерфейс для просмотра отчетов
├── nicegui_reports.py         # NiceGUI-интерфейс (альтернативный UI)
├── copy_latest_reports.py     # CLI: копирование последних отчетов по курсам
├── extract_course_ids.py      # Утилита: извлечение course_id из имен файлов
│
├── test_reports.py            # Юнит-тесты (unittest)
├── test_logging.py            # Тесты логирования
├── requirements.txt           # Зависимости Python
├── .env.example               # Шаблон переменных окружения
├── courses.txt                # Список course_id для генерации отчетов
└── working_endpoints_cache.json # Кэш рабочих endpoint'ов API
```

## Ключевые компоненты

### 1. API клиент (`api/client.py`)

Класс `OpenEdxApiClient` предоставляет методы:

| Метод | Описание |
|-------|----------|
| `authenticate()` | Аутентификация через `/login_ajax` с CSRF-токеном |
| `get_user_info()` | Получение информации о пользователе (права staff/superuser) |
| `get_courses_list()` | Получение списка курсов с постраничной навигацией |
| `generate_report()` | Генерация отчета через Instructor API (с кэшированием endpoint'ов) |

**Особенности:**
- Использует cookie-based аутентификацию (JWT)
- Кэширует рабочие endpoint'ы в `working_endpoints_cache.json`
- Автоматически обновляет CSRF-токен
- Экспоненциальная задержка при повторных попытках

### 2. Бизнес-логика (`course_reports.py`)

Основные функции:

| Функция | Описание |
|---------|----------|
| `get_all_courses()` | Получение списка всех курсов через API |
| `extract_course_short_id()` | Преобразование `course-v1:UrFU+PYTHON+2025_fall` → `UrFU_PYTHON_2025_fall` |
| `parse_filename()` | Парсинг имен файлов отчетов |
| `scan_grade_reports()` | Сканирование директории с CSV-отчетами |
| `process_courses_data()` | Обработка данных для отображения в таблице |

### 3. Генерация отчетов (`main.py`)

CLI-скрипт для генерации отчетов через Instructor API.

**Доступные типы отчетов:**
- `get_students_profile` — профили студентов
- `get_students_who_may_enroll` — студенты, которые могут записаться
- `get_student_anonymized_ids` — анонимизированные ID студентов
- `grade_report` — отчет по оценкам
- `problem_grade_report` — отчет по оценкам за задания
- `ora_data_report` — данные ORA (Open Response Assessment)
- `ora_summary_report` — сводный отчет ORA
- `proctored_exam_results` — результаты прокторинговых экзаменов

### 4. Копирование отчетов (`copy_latest_reports.py`)

Находит и копирует только последние (самые свежие) отчеты для каждой комбинации (курс, тип отчета).

**Формат имен файлов:**
```
UrFU_{course_code}_{semester}_{report_type}_{YYYY-MM-DD-HHMM}.csv
Пример: UrFU_PYTHON_2025_fall_grade_report_2026-01-25-1946.csv
```

### 5. Система логирования (`config/logging_config.py`)

Расширенная система логирования с поддержкой:
- JSON-формата для структурированного логирования
- Контекстной информации (ID запроса, пользователь, операция)
- Гибкой ротации логов (по размеру и времени)
- Настраиваемых уровней логирования для разных модулей

**Использование контекста:**
```python
from config.logging_config import set_log_context, clear_log_context, get_logger

logger = get_logger(__name__)
set_log_context("operation", "generate_reports")
set_log_context("course_id", course_id)
# ... код ...
clear_log_context()
```

## Установка и запуск

### Установка зависимостей

```bash
pip install -r requirements.txt
```

### Настройка переменных окружения

Скопируйте `.env.example` в `.env` и заполните:

```bash
TUTOR_ROOT=/projects/edx
OPENEDU_ROOT_URL=https://courses.openedu.urfu.ru
OPENEDU_USERNAME=service_worker
OPENEDU_PASSWORD=your_password
OPENEDU_EMAIL=user@example.com
OPENEDU_CLIENT_ID=your_client_id
OPENEDU_CLIENT_SECRET=your_client_secret
LOG_LEVEL=INFO
LOG_FILE_PATH=./logs/app.log
```

### Запуск приложений

| Команда | Описание |
|---------|----------|
| `streamlit run reports.py` | Запуск Streamlit-интерфейса |
| `python nicegui_reports.py` | Запуск NiceGUI-интерфейса |
| `python main.py` | Генерация всех отчетов по всем курсам |
| `python main.py --reports grade_report` | Генерация только отчета по оценкам |
| `python main.py --courses-file courses.txt` | Генерация отчетов по списку курсов |
| `python copy_latest_reports.py /src /dst` | Копирование последних отчетов |
| `./copy-latest.sh` | Быстрый запуск копирования (использует TUTOR_ROOT) |
| `python -m unittest test_reports.py` | Запуск юнит-тестов |

## Тестирование

Юнит-тесты в `test_reports.py` покрывают:

- Получение курсов с одной/нескольких страниц
- Обработку HTTP-ошибок, ошибок парсинга JSON, таймаутов
- Извлечение короткого ID курса и запуска курса
- Парсинг имен файлов отчетов
- Сканирование директории с отчетами

## Технологический стек

| Технология | Назначение |
|------------|------------|
| Python 3.x | Основной язык |
| requests | HTTP-запросы к API |
| pandas | Обработка CSV-данных |
| streamlit | Веб-интерфейс №1 |
| nicegui | Веб-интерфейс №2 |
| python-dotenv | Загрузка переменных окружения |
| PyYAML | Парсинг YAML-конфигурации |

## Архитектурные паттерны

1. **API Client Pattern** — инкапсуляция работы с внешним API
2. **Dependency Injection** — передача настроек через глобальный объект `settings`
3. **Contextual Logging** — контекстное логирование для отслеживания операций
4. **Retry Pattern** — повторные попытки с экспоненциальной задержкой
5. **Caching** — кэширование рабочих endpoint'ов API

## Особенности реализации

- **Аутентификация**: Cookie-based (JWT) через `/login_ajax`, требуется email вместо username
- **CSRF Protection**: Автоматическое получение и обновление CSRF-токена
- **Pagination**: Поддержка постраничной навигации при получении курсов
- **Error Handling**: Graceful degradation — продолжение работы при ошибках отдельных отчетов
- **Logging**: Структурированное логирование с контекстом для отладки

## Переменные окружения

| Переменная | Описание | По умолчанию |
|------------|----------|--------------|
| `TUTOR_ROOT` | Корневая директория Tutor | `../..` |
| `OPENEDU_ROOT_URL` | URL платформы Open edX | `http://localhost:8000` |
| `OPENEDU_USERNAME` | Имя пользователя | — |
| `OPENEDU_PASSWORD` | Пароль пользователя | — |
| `OPENEDU_EMAIL` | Email для аутентификации | — |
| `OPENEDU_CLIENT_ID` | Client ID для API | — |
| `OPENEDU_CLIENT_SECRET` | Client Secret для API | — |
| `LOG_LEVEL` | Уровень логирования | `INFO` |
| `LOG_FILE_PATH` | Путь к файлу логов | `./logs/app.log` |
