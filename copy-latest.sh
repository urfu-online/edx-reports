#!/bin/bash
# Скрипт для копирования актуальных отчетов из grades.txt
# Использует copy_latest_reports.py

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GRADES_DIR="/home/gowen/Загрузки/reports/grades" 
TARGET_DIR="${SCRIPT_DIR}/reports"

echo "📋 Копирование актуальных отчетов"
echo "=================================="
echo "📂 Исходная директория: ${GRADES_DIR}"
echo "📂 Целевая директория: ${TARGET_DIR}"
echo ""

# Проверяем существование директории
if [ ! -d "${GRADES_DIR}" ]; then
    echo "❌ Директория не найдена: ${GRADES_DIR}"
    echo "💡 Установите переменную окружения TUTOR_ROOT или проверьте путь"
    exit 1
fi

# Запускаем скрипт копирования
python3 "${SCRIPT_DIR}/copy_latest_reports.py" "${GRADES_DIR}" "${TARGET_DIR}" --courses "${SCRIPT_DIR}/courses.txt"
