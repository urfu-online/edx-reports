#!/usr/bin/env python3
"""
Скрипт для копирования только актуальных (последних) отчетов по каждому курсу.
Находит последний по дате файл для каждого типа отчета и копирует его в целевую папку.
"""

import os
import re
import shutil
import argparse
from datetime import datetime
from pathlib import Path
from collections import defaultdict


def parse_filename(filename):
    """
    Парсит имя файла отчета и извлекает информацию о курсе, типе отчета и дате.
    
    Формат: UrFU_{course_code}_{semester}_{report_type}_{YYYY-MM-DD-HHMM}.csv
    Пример: UrFU_PYTHON_2025_fall_grade_report_2026-01-25-1946.csv
    
    Returns:
        dict или None: {course_id, report_type, date_str, datetime} или None если не удалось распарсить
    """
    if not filename.endswith('.csv'):
        return None
    
    # Шаблон: UrFU_{course_code}_{semester}_{report_type}_{date}.csv
    # course_code может содержать точки и дефисы
    match = re.match(
        r'UrFU_(.+?)_(\d{4}_(?:fall|spring|summer))_(.+?)_(\d{4}-\d{2}-\d{2}-\d{4})\.csv$',
        filename
    )
    
    if not match:
        return None
    
    course_code = match.group(1)
    semester = match.group(2)
    report_type = match.group(3)
    date_str = match.group(4)
    
    # Формируем полный course_id
    course_id = f"UrFU+{course_code}+{semester}"
    
    # Парсим дату
    try:
        file_datetime = datetime.strptime(date_str, "%Y-%m-%d-%H%M")
    except ValueError:
        return None
    
    return {
        'course_id': course_id,
        'report_type': report_type,
        'date_str': date_str,
        'datetime': file_datetime,
        'filename': filename
    }


def find_latest_reports(source_dir, target_courses=None):
    """
    Находит последние (самые свежие) отчеты для каждого курса и типа отчета.
    
    Args:
        source_dir (str): Исходная директория для поиска
        target_courses (list): Список course_id для фильтрации (опционально)
    
    Returns:
        list: Список путей к последним отчетам
    """
    # Словарь для хранения последнего отчета для каждой комбинации (course_id, report_type)
    latest_reports = {}
    
    source_path = Path(source_dir)
    
    # Рекурсивно обходим все поддиректории
    for root, dirs, files in os.walk(source_path):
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
            if key not in latest_reports or parsed['datetime'] > latest_reports[key]['datetime']:
                latest_reports[key] = {
                    'path': os.path.join(root, filename),
                    'filename': filename,
                    'course_id': course_id,
                    'report_type': report_type,
                    'datetime': parsed['datetime'],
                    'date_str': parsed['date_str']
                }
    
    return list(latest_reports.values())


def copy_latest_reports(source_dir, target_dir, target_courses_file=None, dry_run=False):
    """
    Копирует последние отчеты в целевую директорию.
    
    Args:
        source_dir (str): Исходная директория
        target_dir (str): Целевая директория
        target_courses_file (str): Файл со списком course_id (опционально)
        dry_run (bool): Если True, только показывает что будет скопировано, но не копирует
    """
    # Загружаем список курсов для фильтрации
    target_courses = None
    if target_courses_file:
        target_courses = set()
        with open(target_courses_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    # Конвертируем course-v1:UrFU+...+... в UrFU+...+...
                    if line.startswith('course-v1:'):
                        # Находим позицию ':' и берем все после нее
                        colon_pos = line.find(':')
                        course_id = line[colon_pos + 1:] if colon_pos != -1 else line
                    else:
                        course_id = line
                    target_courses.add(course_id)
        
        print(f"📋 Загружено {len(target_courses)} курсов из {target_courses_file}")
    
    # Находим последние отчеты
    print(f"🔍 Поиск последних отчетов в {source_dir}...")
    latest_reports = find_latest_reports(source_dir, target_courses)
    
    if not latest_reports:
        print("❌ Отчеты не найдены")
        return
    
    # Сортируем по course_id и типу отчета
    latest_reports.sort(key=lambda x: (x['course_id'], x['report_type']))
    
    # Создаем целевую директорию
    if not dry_run:
        os.makedirs(target_dir, exist_ok=True)
    
    print(f"\n📊 Найдено {len(latest_reports)} актуальных отчетов:")
    print("=" * 100)
    
    copied = 0
    skipped = 0
    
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
    
    print("=" * 100)
    if dry_run:
        print(f"📋 РЕЖИМ ПРОБНОГО ЗАПУСКА. Всего будет скопировано: {len(latest_reports)}")
    else:
        print(f"✅ Готово! Скопировано: {copied}, Пропущено: {skipped}")


def main():
    parser = argparse.ArgumentParser(
        description='Копирование только актуальных (последних) отчетов по каждому курсу',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  # Копировать все последние отчеты
  python copy_latest_reports.py /source/dir /target/dir
  
  # Копировать только отчеты для курсов из списка
  python copy_latest_reports.py /source/dir /target/dir --courses courses.txt
  
  # Пробный запуск (показать что будет скопировано)
  python copy_latest_reports.py /source/dir /target/dir --dry-run
        """
    )
    
    parser.add_argument('source_dir', help='Исходная директория с отчетами')
    parser.add_argument('target_dir', help='Целевая директория для копирования')
    parser.add_argument('--courses', '-c', help='Файл со списком course_id для фильтрации')
    parser.add_argument('--dry-run', '-n', action='store_true', help='Пробный запуск (без копирования)')
    
    args = parser.parse_args()
    
    # Проверяем существование исходной директории
    if not os.path.isdir(args.source_dir):
        print(f"❌ Исходная директория не найдена: {args.source_dir}")
        return 1
    
    copy_latest_reports(
        args.source_dir,
        args.target_dir,
        args.courses,
        args.dry_run
    )
    
    return 0


if __name__ == "__main__":
    exit(main())
