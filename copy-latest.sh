#!/bin/bash
# Скрипт для копирования актуальных отчётов из директории с grades
# Использует copy_latest_reports.py

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Определяем директорию с отчётами
if [ -n "$TUTOR_ROOT" ]; then
    GRADES_DIR="${TUTOR_ROOT}/data/openedx-media/grades"
else
    GRADES_DIR="${SCRIPT_DIR}/reports"
fi

TARGET_DIR="${SCRIPT_DIR}/latest_reports"

echo "📋 Копирование актуальных отчётов"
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
COURSES_FILE="${SCRIPT_DIR}/courses.txt"
if [ -f "$COURSES_FILE" ]; then
    python3 "${SCRIPT_DIR}/copy_latest_reports.py" "${GRADES_DIR}" "${TARGET_DIR}" --courses "${COURSES_FILE}"
else
    python3 "${SCRIPT_DIR}/copy_latest_reports.py" "${GRADES_DIR}" "${TARGET_DIR}"
fi
