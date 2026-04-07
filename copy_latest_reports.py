#!/usr/bin/env python3
"""
Скрипт для копирования только актуальных (последних) отчётов по каждому курсу.

Находит последний по дате файл для каждой комбинации (курс, тип отчёта)
и копирует его в целевую папку. Использует единый модуль парсинга имён файлов
из utils.filename_parser.
"""

import os
import shutil
import argparse
from pathlib import Path
from typing import Optional, List, Dict, Any

from utils.filename_parser import parse_filename


def _load_target_courses(file_path: Optional[str]) -> Optional[set]:
    """Загружает список course_id из файла для фильтрации.

    Args:
        file_path: Путь к файлу со списком курсов.

    Returns:
        Множество course_id или None (если файл не указан).
    """
    if not file_path:
        return None

    target_courses = set()
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                # Конвертируем course-v1:UrFU+...+... в UrFU+...+...
                if line.startswith('course-v1:'):
                    colon_pos = line.find(':')
                    course_id = line[colon_pos + 1:] if colon_pos != -1 else line
                else:
                    course_id = line
                target_courses.add(course_id)

    return target_courses


def find_latest_reports(
    source_dir: str,
    target_courses: Optional[set] = None,
) -> List[Dict[str, Any]]:
    """Находит последние (самые свежие) отчёты для каждого курса и типа отчёта.

    Args:
        source_dir: Исходная директория для поиска.
        target_courses: Множество course_id для фильтрации (опционально).

    Returns:
        Список словарей с информацией о последних отчётах.
    """
    latest_reports: Dict[tuple, Dict[str, Any]] = {}
    source_path = Path(source_dir)

    for root, _, files in os.walk(source_path):
        for filename in files:
            if not filename.endswith('.csv'):
                continue

            parsed = parse_filename(filename)
            if not parsed:
                continue

            course_id = parsed['course_id']

            # Фильтрация по списку курсов, если указан
            if target_courses and course_id not in target_courses:
                continue

            report_type = parsed['report_type']
            key = (course_id, report_type)

            # Проверяем, является ли этот файл более новым
            file_datetime = parsed['date']
            if key not in latest_reports or file_datetime > latest_reports[key]['datetime']:
                latest_reports[key] = {
                    'path': os.path.join(root, filename),
                    'filename': filename,
                    'course_id': course_id,
                    'report_type': report_type,
                    'datetime': file_datetime,
                    'date_str': file_datetime.strftime("%Y-%m-%d-%H%M"),
                }

    return list(latest_reports.values())


def copy_latest_reports(
    source_dir: str,
    target_dir: str,
    target_courses_file: Optional[str] = None,
    dry_run: bool = False,
) -> int:
    """Копирует последние отчёты в целевую дирекорию.

    Args:
        source_dir: Исходная директория.
        target_dir: Целевая директория.
        target_courses_file: Файл со списком course_id (опционально).
        dry_run: Если True, только показывает что будет скопировано.

    Returns:
        0 при успехе, 1 при ошибках копирования.
    """
    # Загружаем список курсов для фильтрации
    target_courses = _load_target_courses(target_courses_file)
    if target_courses:
        print(f"📋 Загружено {len(target_courses)} курсов из {target_courses_file}")

    # Находим последние отчёты
    print(f"🔍 Поиск последних отчётов в {source_dir}...")
    latest_reports = find_latest_reports(source_dir, target_courses)

    if not latest_reports:
        print("❌ Отчёты не найдены")
        return 0

    # Сортируем по course_id и типу отчёта
    latest_reports.sort(key=lambda x: (x['course_id'], x['report_type']))

    # Создаем целевую директорию
    if not dry_run:
        os.makedirs(target_dir, exist_ok=True)

    print(f"\n📊 Найдено {len(latest_reports)} актуальных отчётов:")
    print("=" * 100)

    copied = 0
    skipped = 0
    had_errors = False

    for report in latest_reports:
        src_path = report['path']
        dst_path = os.path.join(target_dir, report['filename'])

        # Проверяем, существует ли уже файл
        if os.path.exists(dst_path):
            print(f"⏭️  Пропущен (уже существует): {report['filename']}")
            skipped += 1
            continue

        if dry_run:
            print(f"📋 Будет скопировано: {report['filename']}")
            print(f"   От: {src_path}")
            print(f"   В:  {dst_path}")
            print(f"   Курс: {report['course_id']}, Тип: {report['report_type']}, Дата: {report['date_str']}")
        else:
            try:
                shutil.copy2(src_path, dst_path)
                print(f"✅ Скопировано: {report['filename']} ({report['course_id']}, {report['report_type']}, {report['date_str']})")
                copied += 1
            except Exception as e:
                print(f"❌ Ошибка копирования {report['filename']}: {e}")
                had_errors = True

    print("=" * 100)
    if dry_run:
        print(f"📋 РЕЖИМ ПРОБНОГО ЗАПУСКА. Всего будет скопировано: {len(latest_reports)}")
    else:
        print(f"✅ Готово! Скопировано: {copied}, Пропущено: {skipped}")

    return 1 if had_errors else 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description='Копирование только актуальных (последних) отчётов по каждому курсу',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  # Копировать все последние отчёты
  python copy_latest_reports.py /source/dir /target/dir

  # Копировать только отчёты для курсов из списка
  python copy_latest_reports.py /source/dir /target/dir --courses courses.txt

  # Пробный запуск (показать что будет скопировано)
  python copy_latest_reports.py /source/dir /target/dir --dry-run
        """
    )

    parser.add_argument('source_dir', help='Исходная директория с отчётами')
    parser.add_argument('target_dir', help='Целевая директория для копирования')
    parser.add_argument('--courses', '-c', help='Файл со списком course_id для фильтрации')
    parser.add_argument('--dry-run', '-n', action='store_true', help='Пробный запуск (без копирования)')

    args = parser.parse_args()

    # Проверяем существование исходной директории
    if not os.path.isdir(args.source_dir):
        print(f"❌ Исходная директория не найдена: {args.source_dir}")
        return 1

    return copy_latest_reports(
        args.source_dir,
        args.target_dir,
        args.courses,
        args.dry_run,
    )


if __name__ == "__main__":
    exit(main())
