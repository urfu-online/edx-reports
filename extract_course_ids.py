#!/usr/bin/env python3
"""
Скрипт для извлечения course_id из имён файлов отчётов
и конвертации их в полный формат course-v1:...

Использует единый модуль парсинга из utils.filename_parser.
"""

import sys
from typing import Optional, Tuple

from utils.filename_parser import parse_filename


def convert_to_course_id(course_id_short: str) -> str:
    """Конвертирует короткий course_id в полный course-v1 формат.

    Формат короткого ID: UrFU_{course_code}_{semester}
    Пример: UrFU+PYTHON+2025_fall → course-v1:UrFU+PYTHON+2025_fall

    Args:
        course_id_short: Короткий ID (например, UrFU_PYTHON_2025_fall).

    Returns:
        Полный ID курса в формате course-v1:Org+Course+Run.
    """
    # Заменяем подчёркивания на '+' но аккуратно:
    # Формат: UrFU_{course_code}_{semester}
    # course_code может содержать подчёркивания, поэтому берём первые 2 части + остальное
    parts = course_id_short.split('_', 2)
    if len(parts) >= 3:
        org = parts[0]
        course = parts[1]
        run = parts[2]
        return f"course-v1:{org}+{course}+{run}"
    return f"course-v1:{course_id_short}"


def main() -> None:
    """Основная функция: читает имена файлов, извлекает уникальные course_id."""
    if len(sys.argv) > 1:
        try:
            with open(sys.argv[1], 'r', encoding='utf-8') as f:
                input_text = f.read()
        except FileNotFoundError:
            print(f"Ошибка: файл не найден: {sys.argv[1]}", file=sys.stderr)
            sys.exit(1)
        except PermissionError:
            print(f"Ошибка: нет прав на чтение: {sys.argv[1]}", file=sys.stderr)
            sys.exit(1)
    else:
        print("Использование: python extract_course_ids.py <файл_с_именами>", file=sys.stderr)
        print("Каждая строка файла должна содержать имя файла отчёта.", file=sys.stderr)
        sys.exit(1)

    # Разбиваем на строки
    lines = [line.strip() for line in input_text.strip().split('\n') if line.strip()]

    # Извлекаем уникальные course_id
    unique_courses = set()

    for filename in lines:
        parsed = parse_filename(filename)
        if parsed:
            course_id = convert_to_course_id(parsed['course_id'])
            unique_courses.add(course_id)

    # Сортируем и выводим
    sorted_courses = sorted(unique_courses)

    print(f"# Список course_id для генерации отчётов")
    print(f"# Сгенерировано автоматически из {len(lines)} имён файлов")
    print(f"# Уникальных курсов: {len(sorted_courses)}")
    print()

    for course_id in sorted_courses:
        print(course_id)


if __name__ == "__main__":
    main()
