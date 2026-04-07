# reports.py (Streamlit interface)
"""Streamlit-интерфейс для просмотра и скачивания отчётов Open edX."""

import os
import html
import pandas as pd
import streamlit as st
from datetime import datetime, timezone

from course_reports import (
    get_all_courses,
    scan_grade_reports,
    process_courses_data,
    GRADES_DIR,
)
from config.settings import settings
from config.logging_config import setup_logging, get_logger, log_context

# === ЛОГИРОВАНИЕ ===
setup_logging()
logger = get_logger(__name__)

# === STREAMLIT ===
st.set_page_config("Отчёты по курсам Open edX", layout="wide")
st.title("📊 Отчёты по курсам Open edX")

# Получаем курсы
with log_context(interface="streamlit", operation="load_courses"):
    with st.spinner("Загружаем список курсов..."):
        try:
            courses = get_all_courses()
            logger.info(f"Успешно загружено {len(courses)} курсов")
        except Exception as e:
            logger.error(f"Ошибка загрузки курсов: {e}")
            st.error(f"Ошибка загрузки курсов: {e}")
            st.stop()

with log_context(interface="streamlit", operation="scan_reports"):
    df_reports = scan_grade_reports(GRADES_DIR)
    logger.info(f"Сканирование завершено. Найдено отчётов: {len(df_reports)}")

# Обрабатываем данные курсов и отчётов
df_all = process_courses_data(courses, df_reports)

# === Фильтры ===
st.sidebar.header("🔍 Фильтры")
course_options = ["Все"] + sorted(df_all["Название курса"].unique().tolist())
selected_course = st.sidebar.selectbox("Курс", course_options)

type_options = ["Все"] + sorted(df_all["Тип отчёта"].unique().tolist())
selected_type = st.sidebar.selectbox("Тип отчёта", type_options)

run_options = ["Все"] + sorted(df_all["Запуск курса"].unique().tolist())
selected_run = st.sidebar.selectbox("Запуск курса", run_options)

max_days = int(df_all["Дней с отчёта"].max() if df_all["Дней с отчёта"].dropna().any() else 0)
days_max_for_slider = max_days if max_days > 0 else settings.REPORT_FRESHNESS_DAYS * 6
selected_days = st.sidebar.slider(
    "Макс. дней с отчёта", 0, days_max_for_slider,
    settings.REPORT_FRESHNESS_DAYS if max_days == 0 else max_days,
)

# Применяем фильтры (без копирования — используем loc)
filtered = df_all
if selected_course != "Все":
    filtered = filtered[filtered["Название курса"] == selected_course]
if selected_type != "Все":
    filtered = filtered[filtered["Тип отчёта"] == selected_type]
if selected_run != "Все":
    filtered = filtered[filtered["Запуск курса"] == selected_run]

filtered = filtered[
    filtered["Дней с отчёта"].apply(lambda x: x is None or x <= selected_days)
]
logger.info(f"Применены фильтры. Отобрано записей: {len(filtered)}")

# === Таблица с информацией и кнопками скачивания ===
st.markdown("### 📋 Сводная информация по отчётам")

table_data = filtered.copy()

# Функция для определения цвета ячейки "Дней с отчёта"
def color_days(days):
    if pd.isna(days):
        return "—"
    elif days <= settings.REPORT_FRESHNESS_DAYS:
        return f"<span style='color: green; font-weight: bold;'>{int(days)} дн.</span>"
    else:
        return f"<span style='color: red; font-weight: bold;'>{int(days)} дн.</span>"


# Функция для генерации HTML кнопки скачивания (с экранированием XSS)
def create_download_button(file_path):
    if file_path and os.path.exists(file_path):
        file_name = os.path.basename(file_path)
        safe_path = html.escape(file_path)
        safe_name = html.escape(file_name)
        return (
            f'<a href="?file={safe_path}" target="_blank" download="{safe_name}">'
            f'<button style="background-color: #4CAF50; color: white; padding: 8px 16px;'
            f'border: none; border-radius: 4px; cursor: pointer; font-size: 14px;">'
            f'📥 Скачать</button></a>'
        )
    else:
        return "<span style='color: gray;'>Нет файла</span>"


# Применяем функцию к столбцу "Дней с отчёта"
table_data["Дней с отчёта"] = table_data["Дней с отчёта"].apply(color_days)

# Добавляем столбец с кнопками скачивания
table_data["Скачать"] = table_data["Файл"].apply(create_download_button)

# Отображение таблицы
st.write(
    table_data[
        ["Название курса", "Курс", "Запуск курса", "Тип отчёта", "Последний отчёт", "Дней с отчёта", "Скачать"]
    ].to_html(escape=False),
    unsafe_allow_html=True,
)

st.caption(f"🟢 Зелёный — отчёт моложе {settings.REPORT_FRESHNESS_DAYS} дней. 🔴 Красный — старше.")
