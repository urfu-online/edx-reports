#!/usr/bin/env python3
"""
Скрипт для извлечения course_id из имен файлов отчетов
и конвертации их в полный формат course-v1:...
"""

import re
import sys

# Примеры имен файлов
FILENAMES_DATA = """
UrFU_APPDATANALYS_2025_fall_grade_report_2026-01-25-1944.csv
UrFU_APPDATANALYS_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv
UrFU_APPDATANALYS_2025_fall_student_profile_info_2026-01-25-1944.csv
UrFU_CPESOC.c.Hu-0128_2025_fall_grade_report_2026-01-25-1944.csv
UrFU_CPESOC.c.Hu-0128_2025_fall_student_profile_info_2026-01-25-1944.csv
UrFU_CYBERSECURITYEn_2025_fall_grade_report_2026-01-25-1944.csv
UrFU_CYBERSECURITYEn_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv
UrFU_CYBERSECURITYEn_2025_fall_student_profile_info_2026-01-25-1944.csv
UrFU_CYBERSECURITYRu_2025_fall_grade_report_2026-01-25-1944.csv
UrFU_CYBERSECURITYRu_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv
UrFU_CYBERSECURITYRu_2025_fall_student_profile_info_2026-01-25-1944.csv
UrFU_digitransedu_2025_fall_grade_report_2026-01-25-1944.csv
UrFU_digitransedu_2025_fall_student_profile_info_2026-01-25-1944.csv
UrFU_DIGTRANSF_2025_fall_grade_report_2026-01-25-1944.csv
UrFU_DIGTRANSF_2025_fall_student_profile_info_2026-01-25-1944.csv
UrFU_ENERGYSYSTEM_2025_fall_grade_report_2026-01-25-1944.csv
UrFU_ENERGYSYSTEM_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv
UrFU_ENERGYSYSTEM_2025_fall_student_profile_info_2026-01-25-1944.csv
UrFU_FILOSOFBASE_2025_fall_grade_report_2026-01-25-1944.csv
UrFU_FILOSOFBASE_2025_fall_student_profile_info_2026-01-25-1944.csv
UrFU_FSSCTECHPRSTPROG_2025_fall_grade_report_2026-01-25-1944.csv
UrFU_FSSCTECHPRSTPROG_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv
UrFU_FSSCTECHPRSTPROG_2025_fall_student_profile_info_2026-01-25-1944.csv
UrFU_GEOINFECON_2025_fall_grade_report_2026-01-25-1944.csv
UrFU_GEOINFECON_2025_fall_student_profile_info_2026-01-25-1944.csv
UrFU_grades_26-01
UrFU_HISTPOW_2025_fall_grade_report_2026-01-25-1944.csv
UrFU_HISTPOW_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv
UrFU_HISTPOW_2025_fall_student_profile_info_2026-01-25-1945.csv
UrFU_HISTPOWEn_2025_fall_grade_report_2026-01-25-1945.csv
UrFU_HISTPOWEn_2025_fall_student_profile_info_2026-01-25-1945.csv
UrFU_IHA.b.Hu-0061_2025_fall_grade_report_2026-01-25-1945.csv
UrFU_IHA.b.Hu-0061_2025_fall_student_profile_info_2026-01-25-1945.csv
UrFU_ISGB.b.SS-0028_2025_fall_grade_report_2026-01-25-1945.csv
UrFU_ISGB.b.SS-0028_2025_fall_student_profile_info_2026-01-25-1946.csv
UrFU_ISGB.m.BM-0089_2025_fall_grade_report_2026-01-25-1945.csv
UrFU_ISGB.m.BM-0089_2025_fall_student_profile_info_2026-01-25-1946.csv
UrFU_ISPS.c.Et-0023_2025_fall_grade_report_2026-01-25-1946.csv
UrFU_ISPS.c.Et-0023_2025_fall_student_profile_info_2026-01-25-1946.csv
UrFU_LOCCOMDEVREG_2025_fall_grade_report_2026-01-25-1946.csv
UrFU_LOCCOMDEVREG_2025_fall_student_profile_info_2026-01-25-1946.csv
UrFU_managerial-economics_2025_fall_grade_report_2026-01-25-1946.csv
UrFU_managerial-economics_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv
UrFU_managerial-economics_2025_fall_student_profile_info_2026-01-25-1947.csv
UrFU_MLENERGY_2025_fall_grade_report_2026-01-25-1946.csv
UrFU_MLENERGY_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv
UrFU_MLENERGY_2025_fall_student_profile_info_2026-01-25-1947.csv
UrFU_MLENERGYEN_2025_fall_grade_report_2026-01-25-1946.csv
UrFU_MLENERGYEN_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv
UrFU_MLENERGYEN_2025_fall_student_profile_info_2026-01-25-1947.csv
UrFU_PUBLSPEAK_2025_fall_grade_report_2026-01-25-1946.csv
UrFU_PUBLSPEAK_2025_fall_student_profile_info_2026-01-25-1947.csv
UrFU_PYTHON_2025_fall_grade_report_2026-01-25-1946.csv
UrFU_PYTHON_2025_fall_proctored_exam_results_report_2026-01-26-0729.csv
UrFU_PYTHON_2025_fall_student_profile_info_2026-01-25-1948.csv
UrFU_RESDIGSCISERV_2025_fall_grade_report_2026-01-25-1947.csv
UrFU_RESDIGSCISERV_2025_fall_student_profile_info_2026-01-25-1948.csv
UrFU_RESDIGSCISERV_EN_2025_fall_grade_report_2026-01-25-1947.csv
UrFU_RESDIGSCISERV_EN_2025_fall_proctored_exam_results_report_2026-01-26-0730.csv
UrFU_RESDIGSCISERV_EN_2025_fall_student_profile_info_2026-01-25-1948.csv
UrFU_SCIENCEPROJ_2025_fall_grade_report_2026-01-25-1947.csv
UrFU_SCIENCEPROJ_2025_fall_proctored_exam_results_report_2026-01-26-0730.csv
UrFU_SCIENCEPROJ_2025_fall_student_profile_info_2026-01-25-1948.csv
UrFU_SYSANALYSIS_2025_fall_grade_report_2026-01-25-1947.csv
UrFU_SYSANALYSIS_2025_fall_proctored_exam_results_report_2026-01-26-0730.csv
UrFU_SYSANALYSIS_2025_fall_student_profile_info_2026-01-25-1948.csv
UrFU_UralENIN.b.Ch-0010_2025_fall_grade_report_2026-01-25-1947.csv
UrFU_UralENIN.b.Ch-0010_2025_fall_student_profile_info_2026-01-25-1948.csv
UrFU_urbandev_2025_fall_grade_report_2026-01-25-1947.csv
UrFU_urbandev_2025_fall_proctored_exam_results_report_2026-01-26-0730.csv
UrFU_urbandev_2025_fall_student_profile_info_2026-01-25-1948.csv
"""

def extract_course_info(filename):
    """
    Извлекает информацию о курсе из имени файла.
    Формат: UrFU_{course_code}_{semester}_{report_type}_{date}.csv
    """
    # Пропускаем файлы, не соответствующие шаблону
    if not filename.strip() or not filename.endswith('.csv'):
        return None
    
    # Удаляем .csv и расширение
    name = filename.strip().replace('.csv', '')
    
    # Шаблон: UrFU_{course_code}_{semester}_{report_type}_{date}
    # course_code может содержать точки и дефисы
    # semester имеет формат YYYY_fall или YYYY_spring
    
    # Ищем шаблон с концом семестра (2025_fall, 2026_spring и т.д.)
    match = re.match(r'UrFU_(.+)_(\d{4}_(?:fall|spring|summer))_.*', name)
    if match:
        course_code = match.group(1)
        semester = match.group(2)
        return (course_code, semester)
    
    return None

def convert_to_course_id(course_code, semester):
    """
    Конвертирует short course code в полный course-v1 формат.
    Пример: (PYTHON, 2025_fall) -> course-v1:UrFU+PYTHON+2025_fall
    """
    return f"course-v1:UrFU+{course_code}+{semester}"

def main():
    # Если передан файл с именами, читаем из него
    if len(sys.argv) > 1:
        with open(sys.argv[1], 'r', encoding='utf-8') as f:
            input_text = f.read()
    else:
        input_text = FILENAMES_DATA
    
    # Разбиваем на строки
    lines = [line.strip() for line in input_text.strip().split('\n') if line.strip()]
    
    # Извлекаем уникальные course_id
    unique_courses = set()
    
    for filename in lines:
        info = extract_course_info(filename)
        if info:
            course_code, semester = info
            course_id = convert_to_course_id(course_code, semester)
            unique_courses.add(course_id)
    
    # Сортируем и выводим
    sorted_courses = sorted(unique_courses)
    
    print(f"# Список course_id для генерации отчетов")
    print(f"# Сгенерировано автоматически из {len(lines)} имен файлов")
    print(f"# Уникальных курсов: {len(sorted_courses)}")
    print()
    
    for course_id in sorted_courses:
        print(course_id)

if __name__ == "__main__":
    main()
