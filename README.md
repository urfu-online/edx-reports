# Отчёты по курсам Open edX

Этот проект предназначен для сбора, генерации и анализа отчётов по курсам платформы Open edX.

## Функциональность

- Генерация отчётов через **Instructor API** (оценки, профили студентов, ORA-данные и др.)
- Сканирование локальных CSV-отчётов
- Веб-интерфейсы для просмотра и скачивания отчётов (Streamlit, NiceGUI)
- Копирование только актуальных (последних) отчётов по каждому курсу

## Установка

```bash
pip install -r requirements.txt
```

## Использование

### Streamlit (классический интерфейс)

```bash
streamlit run reports.py
```

### NiceGUI (современный интерфейс)

```bash
python nicegui_reports.py
```

### Генерация отчётов через Instructor API (main.py)

```bash
# Все отчёты по всем курсам
python main.py

# Только отчёт по оценкам
python main.py --reports grade_report

# По списку курсов из файла
python main.py --courses-file courses.txt

# Сбросить кэш рабочих endpoint'ов
python main.py --reset-cache
```

**Доступные типы отчётов:**

| Ключ | Описание |
|------|----------|
| `grade_report` | Отчёт по оценкам |
| `problem_grade_report` | Отчёт по оценкам за задания |
| `student_profile_info` | Профили студентов |
| `may_enroll_info` | Студенты, которые могут записаться |
| `anonymized_ids` | Анонимизированные ID студентов |
| `ORA_data` | Данные ORA |
| `ORA_summary` | Сводный отчёт ORA |
| `proctored_exam_results_report` | Результаты прокторинговых экзаменов |

### Копирование актуальных отчётов

```bash
# Копировать все последние отчёты
python copy_latest_reports.py /source/dir /target/dir

# Пробный запуск
python copy_latest_reports.py /source/dir /target/dir --dry-run

# Быстрый запуск (использует TUTOR_ROOT)
./copy-latest.sh
```

### Извлечение course_id из имён файлов

```bash
python extract_course_ids.py filenames.txt
```

## Структура проекта

```
reports/
├── api/
│   └── client.py              # OpenEdxApiClient — аутентификация, курсы, генерация отчётов
├── config/
│   ├── settings.py            # Глобальные настройки
│   ├── logging_config.py      # Контекстное логирование
│   └── logging.yaml           # YAML-конфигурация логирования
├── utils/
│   ├── report_types.py        # Единый источник правды для типов отчётов (enum)
│   └── filename_parser.py     # Единый парсер имён файлов отчётов
├── main.py                    # CLI: генерация отчётов через Instructor API
├── course_reports.py          # Бизнес-логика: курсы, сканирование, обработка данных
├── reports.py                 # Streamlit-интерфейс
├── nicegui_reports.py         # NiceGUI-интерфейс
├── copy_latest_reports.py     # CLI: копирование последних отчётов
├── extract_course_ids.py      # Утилита: извлечение course_id
├── test_reports.py            # Юнит-тесты (course_reports)
├── test_filename_parser.py    # Юнит-тесты (filename_parser)
├── test_copy_latest_reports.py # Юнит-тесты (copy_latest_reports)
├── test_logging.py            # Юнит-тесты (logging_config)
├── requirements.txt           # Зависимости
├── .env.example               # Шаблон переменных окружения
└── courses.txt                # Список course_id
```

## Тестирование

```bash
python -m pytest test_*.py -v
```

Все 41 тест покрывают:
- Парсинг имён файлов (все типы отчётов, форматы, ошибки)
- Сканирование директорий с отчётами
- Обработку данных курсов
- Контекстное логирование (push/pop, вложенность)
- API-клиент (мокирование)
- Копирование последних отчётов

## Переменные окружения

| Переменная | Описание | По умолчанию |
|------------|----------|--------------|
| `TUTOR_ROOT` | Корневая директория Tutor | `../..` |
| `OPENEDU_ROOT_URL` | URL платформы | `http://localhost:8000` |
| `OPENEDU_EMAIL` | Email для аутентификации | — |
| `OPENEDU_USERNAME` | Имя пользователя | — |
| `OPENEDU_PASSWORD` | Пароль | — |
| `OPENEDU_CLIENT_ID` | Client ID для API | — |
| `OPENEDU_CLIENT_SECRET` | Client Secret для API | — |
| `LOG_LEVEL` | Уровень логирования | `INFO` |
| `LOG_FILE_PATH` | Путь к файлу логов | `./logs/app.log` |
| `CACHE_DIR` | Директория кэша | `./cache` |
| `COURSES_FILE` | Файл со списком курсов | `./courses.txt` |
| `REPORT_FRESHNESS_DAYS` | Порог «свежести» отчёта (дней) | `5` |
| `MAX_API_PAGES` | Макс. страниц при запросе курсов | `10` |

## Архитектура

```
┌─────────────┐     ┌──────────────┐     ┌───────────────┐
│  main.py    │────▶│ api/client.py│────▶│ Open edX API  │
│ (CLI)       │     │ (context mgr)│     │ (Instructor)  │
└─────────────┘     └──────────────┘     └───────────────┘

┌─────────────┐     ┌──────────────────┐     ┌──────────────────┐
│ reports.py  │────▶│ course_reports.py│────▶│ utils/           │
│ nicegui     │     │ (бизнес-логика)  │     │  report_types    │
└─────────────┘     └──────────────────┘     │  filename_parser │
                                              └──────────────────┘

┌──────────────────────┐     ┌──────────────────┐
│ copy_latest_reports  │────▶│ filename_parser  │
│ (CLI, автономный)    │     │ (единый модуль)  │
└──────────────────────┘     └──────────────────┘
```

## Лицензия

MIT
