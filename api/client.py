#!/usr/bin/env python3
"""
API клиент для работы с OpenEdX API
Содержит методы для аутентификации, получения курсов и генерации отчетов
"""

import os
import time
import json
import urllib.parse
from typing import List, Dict, Any, Optional, Tuple, Sequence
from dataclasses import dataclass
import requests
from requests.exceptions import RequestException

from config.settings import settings
from config.logging_config import get_logger

# Настройка логирования
logger = get_logger(__name__)

# Импортируем дополнительные функции для контекстного логирования
from config.logging_config import set_log_context, clear_log_context

# Константы таймаутов (секунды)
CONNECT_TIMEOUT = 10
READ_TIMEOUT = 20
DEFAULT_TIMEOUT = 30

# TTL кэша endpoint'ов (24 часа)
CACHE_TTL_SECONDS = 24 * 60 * 60


@dataclass(frozen=True)
class ReportDefinition:
    """Описание одного типа отчёта."""
    key: str
    trigger_endpoints: Sequence[str]
    task_types: Sequence[str]
    download_types: Sequence[str]
    requires_additional_info: bool = False


# Определения типов отчётов
REPORT_DEFINITIONS: Dict[str, ReportDefinition] = {
    "get_students_profile": ReportDefinition(
        key="get_students_profile",
        trigger_endpoints=("get_students_features/csv", "get_students_profile"),
        task_types=(
            "get_students_features",
            "get_students_profile",
            "student_profile_info",
            "get_students_features/csv",
        ),
        download_types=(
            "student_profile_info",
            "students_features",
            "students_features_csv",
        ),
    ),
    "get_students_who_may_enroll": ReportDefinition(
        key="get_students_who_may_enroll",
        trigger_endpoints=("get_students_who_may_enroll",),
        task_types=("get_students_who_may_enroll", "may_enroll_info"),
        download_types=("may_enroll_info",),
    ),
    "get_student_anonymized_ids": ReportDefinition(
        key="get_student_anonymized_ids",
        trigger_endpoints=("get_anon_ids", "get_student_anonymized_ids"),
        task_types=(
            "get_anon_ids",
            "get_student_anonymized_ids",
            "anonymized_ids",
            "anonimized_ids",
            "anon_ids",
        ),
        download_types=("anonymized_ids", "anonimized_ids", "anon_ids"),
    ),
    "grade_report": ReportDefinition(
        key="grade_report",
        trigger_endpoints=("calculate_grades_csv",),
        task_types=("calculate_grades_csv", "graded", "grade_report"),
        download_types=("grade_report",),
    ),
    "problem_grade_report": ReportDefinition(
        key="problem_grade_report",
        trigger_endpoints=("problem_grade_report", "generate_problem_grade_report"),
        task_types=("problem_grade_report", "problem_grade"),
        download_types=("problem_grade_report",),
    ),
    "ora_data_report": ReportDefinition(
        key="ora_data_report",
        trigger_endpoints=("generate_ora2_data_report", "generate_ora_data_report"),
        task_types=("ora2_data", "ora_data_report"),
        download_types=("ORA_data", "ora2_data"),
    ),
    "ora_summary_report": ReportDefinition(
        key="ora_summary_report",
        trigger_endpoints=(
            "generate_ora2_summary_report",
            "generate_ora2_status_report",
        ),
        task_types=("ora2_summary", "ora2_status", "ora_summary_report"),
        download_types=("ORA_summary", "ora2_summary", "ORA_status", "ora2_status"),
    ),
}

# Ключи отчётов по умолчанию
DEFAULT_REPORT_KEYS: List[str] = list(REPORT_DEFINITIONS.keys())


class OpenEdxApiClient:
    """Клиент для работы с OpenEdX API"""

    def __init__(self):
        """Инициализация клиента API"""
        self.session: Optional[requests.Session] = None
        self.base_url = settings.OPENEDU_ROOT_URL.rstrip("/")
        self.working_endpoints_cache: Dict[str, str] = {}
        self.working_endpoints_cache_file = settings.CACHE_DIR / "working_endpoints_cache.json"
        self._load_working_endpoints_cache()

    def _create_session(self) -> requests.Session:
        """Создаёт и настраивает новую сессию с заголовками браузера."""
        session = requests.Session()
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "ru-RU,ru;q=0.8,en-US;q=0.5,en;q=0.3",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
        })
        return session

    def __enter__(self):
        """Контекстный менеджер: создаёт сессию при входе."""
        self.session = self._create_session()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Контекстный менеджер: закрывает сессию при выходе."""
        self.close()
        return False

    def close(self) -> None:
        """Закрывает HTTP-сессию и сохраняет кэш endpoint'ов."""
        self._save_working_endpoints_cache()
        if self.session:
            self.session.close()
            self.session = None

    def _load_working_endpoints_cache(self) -> None:
        """
        Загружает кэш рабочих endpoint'ов из файла с проверкой TTL.

        Если кэш устарел (старше CACHE_TTL_SECONDS), он автоматически сбрасывается.
        """
        try:
            if os.path.exists(self.working_endpoints_cache_file):
                with open(self.working_endpoints_cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                # Проверяем TTL кэша
                cached_at = data.get('_cached_at', 0)
                if time.time() - cached_at > CACHE_TTL_SECONDS:
                    logger.info("🔄 Кэш устарел (TTL истёк), сбрасываем")
                    self.working_endpoints_cache = {}
                else:
                    self.working_endpoints_cache = data.get('endpoints', {})
                    hours_left = (CACHE_TTL_SECONDS - (time.time() - cached_at)) / 3600
                    logger.info(
                        f"✅ Загружен кэш ({len(self.working_endpoints_cache)} endpoint'ов, "
                        f"TTL: {hours_left:.1f} ч.)"
                    )
                logger.debug(f"Кэш endpoint'ов: {self.working_endpoints_cache}")
            else:
                logger.info(f"ℹ️  Файл кэша {self.working_endpoints_cache_file} не найден, будет создан новый")
        except Exception as e:
            logger.warning(f"⚠️  Ошибка загрузки кэша endpoint'ов: {e}")
            self.working_endpoints_cache = {}

    def _save_working_endpoints_cache(self) -> None:
        """Сохраняет кэш рабочих endpoint'ов в файл с timestamp для TTL."""
        try:
            data = {
                '_cached_at': time.time(),
                'endpoints': self.working_endpoints_cache
            }
            with open(self.working_endpoints_cache_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            logger.info(f"✅ Кэш рабочих endpoint'ов сохранен в {self.working_endpoints_cache_file}")
        except Exception as e:
            logger.error(f"❌ Ошибка сохранения кэша endpoint'ов: {e}")

    def _log_request_details(self, request: requests.PreparedRequest) -> None:
        """
        Логирует детали HTTP запроса для отладки.
        Маскирует чувствительные данные (пароли, токены).
        """
        logger.debug(f"URL: {request.url}")
        logger.debug(f"Method: {request.method}")
        logger.debug(f"Headers: {json.dumps(dict(request.headers), indent=2)}")
        if request.body:
            body_content = request.body.decode() if isinstance(request.body, bytes) else request.body
            # Маскируем пароль и CSRF-токен
            import re
            sanitized = re.sub(r'(password=)[^&]*', r'\1***', body_content)
            sanitized = re.sub(r'(csrftoken=)[^&]*', r'\1***', sanitized)
            logger.debug(f"Body: {sanitized[:500]}{'...' if len(sanitized) > 500 else ''}")
    
    def _log_response_details(self, response: requests.Response) -> None:
        """
        Логирует детали HTTP ответа для отладки.
        """
        logger.debug(f"Status Code: {response.status_code}")
        logger.debug(f"Response Headers: {json.dumps(dict(response.headers), indent=2)}")
        logger.debug(f"Response Text: {response.text[:500]}{'...' if len(response.text) > 500 else ''}")
    
    def _sanitize_course_id(self, course_id: str) -> str:
        """
        Очищает и нормализует ID курса от пробелов и некорректных символов.
        
        Выполняет следующие операции:
        1. Удаляет все пробелы и лишние символы
        2. Исправляет формат ID курса (заменяет "::" на ":" и "coursev1" на "course-v1")
        3. Применяет URL encode для обеспечения безопасности
        
        Args:
            course_id (str): Исходный ID курса, который может содержать пробелы
                         и другие некорректные символы.
            
        Returns:
            str: Очищенный и нормализованный ID курса, готовый к использованию в URL.
                 Если входной ID пустой, возвращает его без изменений.
        """
        if not course_id:
            return course_id
        
        # Удаляем все пробелы и лишние символы
        cleaned = ''.join(course_id.split())
        
        # Исправляем формат
        cleaned = cleaned.replace("::", ":").replace("coursev1", "course-v1")
        
        # URL encode для безопасности
        cleaned = urllib.parse.quote(cleaned, safe=':/+')
        
        return cleaned
    
    def authenticate(self) -> requests.Session:
        """
        Создает сессию с аутентификацией через /login_ajax.
        
        Выполняет следующие шаги:
        1. Создает новую сессию requests
        2. Устанавливает базовые заголовки, имитирующие браузер
        3. Получает главную страницу для установки начальных cookies
        4. Извлекает CSRF-токен
        5. Отправляет данные для входа через /login_ajax
        6. Обновляет заголовки для API запросов
        
        Returns:
            requests.Session: Сессия с установленной аутентификацией и необходимыми cookies.
            
        Raises:
            Exception: Если не удалось выполнить вход или получить необходимые cookies.
        """
        # Устанавливаем контекст для логирования
        set_log_context("operation", "authenticate")
        set_log_context("base_url", self.base_url)
        
        logger.info("Создание сессии с аутентификацией через /login_ajax")

        # Создаем новую сессию через фабричный метод
        self.session = self._create_session()
        
        try:
            # Шаг 1: Получаем главную страницу для установки начальных cookies
            logger.debug("Получение главной страницы для установки cookies")
            homepage_response = self.session.get(
                self.base_url,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT)
            )

            # Извлекаем CSRF-токен из cookies
            csrftoken = self.session.cookies.get('csrftoken')
            if not csrftoken:
                logger.warning("CSRF-токен не найден в cookies после загрузки главной страницы")
                # Попытка получить CSRF через API
                csrf_url = f"{self.base_url}/csrf/api/v1/token"
                csrf_response = self.session.get(
                    csrf_url,
                    headers={
                        "X-Requested-With": "XMLHttpRequest",
                        "Referer": self.base_url + "/"
                    },
                    timeout=(CONNECT_TIMEOUT, READ_TIMEOUT)
                )
                
                if csrf_response.status_code == 200:
                    csrf_data = csrf_response.json()
                    csrftoken = csrf_data.get("csrf_token") or csrf_data.get("csrfToken")
                    if csrftoken:
                        # Извлекаем домен из base_url динамически
                        from urllib.parse import urlparse
                        domain = urlparse(self.base_url).hostname
                        self.session.cookies.set('csrftoken', csrftoken, domain=domain, path='/')
                        logger.info("✅ CSRF-токен получен через API")
                    else:
                        raise Exception("CSRF-токен не найден в ответе API")
                else:
                    raise Exception(f"Ошибка получения CSRF через API. Статус: {csrf_response.status_code}")

            logger.info("✅ CSRF-токен получен")
            
            # Шаг 2: Отправляем данные для входа как в connect.py
            logger.debug("Отправка данных для аутентификации через /login_ajax")
            login_post_url = f"{self.base_url}/login_ajax"
            
            # КРИТИЧЕСКИЙ ИСПРАВЛЕНИЕ: используем email вместо username
            # В OpenEdX с Keycloak требуется email для аутентификации
            email = os.environ.get("OPENEDU_EMAIL", settings.OPENEDU_EMAIL)
            logger.info(f"ℹ️ Используем email для аутентификации: {email}")
            
            # Подготовка данных для входа
            login_data = {
                "email": email,  # ИСПРАВЛЕНО: используем email вместо username
                "password": settings.OPENEDU_PASSWORD,
                "remember": False
            }
            
            # Заголовки для запроса входа (как в connect.py)
            login_headers = {
                "Referer": f"{self.base_url}/login",
                "X-CSRFToken": csrftoken,
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                "X-Requested-With": "XMLHttpRequest",
                "Origin": self.base_url
            }
            
            login_response = self.session.post(
                login_post_url,
                data=login_data,
                headers=login_headers,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT)
            )
            
            logger.debug(f"Статус ответа входа: {login_response.status_code}")
            logger.debug(f"Тело ответа входа: {login_response.text[:500]}")
            
            if login_response.status_code not in [200, 201]:
                error_msg = login_response.text
                try:
                    error_json = login_response.json()
                    error_msg = error_json.get("value", error_json.get("error", login_response.text))
                except (json.JSONDecodeError, ValueError, TypeError):
                    pass
                logger.error(f"❌ Ошибка входа. Статус: {login_response.status_code}, Ошибка: {error_msg}")
                # Дополнительная отладка для ошибки "Unknown user email or username"
                if "Unknown user email or username" in error_msg:
                    logger.error("❗ В OpenEdX с Keycloak требуется использовать email-адрес для входа")
                    logger.error(f"❗ Попробуйте использовать email вместо username")
                raise Exception(f"Не удалось выполнить вход: {error_msg}")
            
            try:
                login_result = login_response.json()
                if not login_result.get("success", False):
                    error_value = login_result.get("value", "Неизвестная ошибка аутентификации")
                    logger.error(f"❌ Ошибка входа: {error_value}")
                    # Дополнительная проверка для ошибки с email
                    if "неверный адрес электронной почты" in error_value.lower():
                        logger.error("❗ Требуется использовать email-адрес вместо имени пользователя")
                    raise Exception(f"Ошибка входа: {error_value}")
            except json.JSONDecodeError:
                logger.warning("⚠️ Не удалось распарсить ответ о входе как JSON, но статус 200")
            
            logger.info("✅ Успешный вход в систему")
            
            # Проверяем наличие критически важных cookie
            required_cookies = ['edx-jwt-cookie-header-payload', 'edx-jwt-cookie-signature', 'sessionid', 'csrftoken']
            missing_cookies = [cookie for cookie in required_cookies if cookie not in self.session.cookies]
            
            if missing_cookies:
                logger.warning("⚠️ Отсутствуют критически важные cookie для instructor API:")
                for cookie in missing_cookies:
                    logger.warning(f"  - {cookie}")
            else:
                logger.info("✅ Все необходимые cookie получены")
            
            # Шаг 3: Обновляем заголовки для API запросов (как в connect.py)
            self.session.headers.update({
                "Accept": "application/json, text/javascript, */*; q=0.01",
                "X-Requested-With": "XMLHttpRequest",
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",  # ИСПРАВЛЕНО: правильный Content-Type
                "USE-JWT-COOKIE": "true",  # Критически важный заголовок для JWT cookie авторизации
                "Origin": self.base_url,
                "X-CSRFToken": csrftoken
            })
            
            # Удаляем Authorization заголовок, так как используем cookie авторизацию
            if "Authorization" in self.session.headers:
                del self.session.headers["Authorization"]
                logger.debug("🗑️ Удален заголовок Authorization (используется cookie-авторизация)")
            
            logger.info("✅ Сессия с аутентификацией успешно создана")
            return self.session
            
        except Exception as e:
            logger.error(f"❌ Ошибка создания сессии с аутентификацией: {str(e)}", exc_info=True)
            raise
        finally:
            # Очищаем контекст после завершения операции
            clear_log_context()
    
    def get_user_info(self) -> Dict[str, Any]:
        """
        Получает информацию о пользователе из различных API endpoints.
        
        Пытается получить информацию о пользователе через несколько методов:
        1. Стандартный endpoint /api/user/v1/me
        2. Страница профиля пользователя
        3. Админка
        
        Returns:
            Dict[str, Any]: Словарь с информацией о пользователе, содержащий как минимум:
                - username (str): Имя пользователя
                - is_staff (bool): Флаг принадлежности к персоналу
                - is_superuser (bool): Флаг суперпользователя
            В случае ошибки возвращает словарь с базовой информацией и установленными
            флагами is_staff и is_superuser в False.
        """
        try:
            # Попытка 1: Стандартный endpoint
            user_url = f"{self.base_url}/api/user/v1/me"
            response = self.session.get(
                user_url,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT)
            )

            if response.status_code == 200:
                try:
                    user_info = response.json()
                    logger.info(f"✅ Информация о пользователе получена: {user_info.get('username')}")
                    logger.info(f"Права пользователя: staff={user_info.get('is_staff', False)}, superuser={user_info.get('is_superuser', False)}")
                    return user_info
                except json.JSONDecodeError:
                    logger.warning("⚠️ Не удалось распарсить ответ о пользователе")

            # Попытка 2: Страница профиля
            profile_url = f"{self.base_url}/u/{settings.OPENEDU_CLIENT_ID}"
            profile_response = self.session.get(
                profile_url,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT)
            )
            if profile_response.status_code == 200:
                logger.info("✅ Пользователь имеет доступ к странице профиля, вероятно имеет права staff")
                return {"username": settings.OPENEDU_CLIENT_ID, "is_staff": True, "is_superuser": False}

            # Попытка 3: Админка
            admin_url = f"{self.base_url}/admin/"
            admin_response = self.session.get(
                admin_url,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT)
            )
            if admin_response.status_code == 200:
                logger.info("✅ Пользователь имеет доступ к админке - права подтверждены")
                return {"username": settings.OPENEDU_CLIENT_ID, "is_staff": True, "is_superuser": True}

            logger.warning("⚠️ Не удалось определить права пользователя, предполагаем базовые права")
            return {"username": settings.OPENEDU_CLIENT_ID, "is_staff": False, "is_superuser": False}

        except Exception as e:
            logger.error(f"❌ Ошибка получения информации о пользователе: {str(e)}", exc_info=True)
            return {"username": settings.OPENEDU_CLIENT_ID, "is_staff": False, "is_superuser": False}
    
    def get_courses_list(self) -> List[Dict[str, Any]]:
        """
        Получает список всех курсов через API с постраничной навигацией.

        Выполняет запросы к API курсов с постраничной навигацией, собирая все доступные курсы.
        Максимальное количество страниц ограничено 10 для предотвращения бесконечных циклов.

        Returns:
            List[Dict[str, Any]]: Список словарей с информацией о курсах.
            Каждый словарь содержит информацию о курсе, включая:
                - id (str): Уникальный идентификатор курса
                - name (str): Название курса
                - ... другие поля, возвращаемые API

            В случае ошибки возвращает пустой список.
        """
        # Устанавливаем контекст для логирования
        set_log_context("operation", "get_courses_list")
        set_log_context("base_url", self.base_url)

        logger.info("📚 Получение списка всех курсов")

        try:
            courses = []
            page = 1
            has_more = True

            while has_more:
                url = f"{self.base_url}/api/courses/v1/courses/"
                params = {
                    "page": page,
                    "page_size": 100
                }

                logger.debug(f"Запрос курсов, страница {page}")
                response = self.session.get(
                    url,
                    params=params,
                    timeout=(CONNECT_TIMEOUT, READ_TIMEOUT)
                )

                if response.status_code == 200:
                    try:
                        data = response.json()
                        results = data.get("results", [])
                        if not results:
                            break

                        # Логируем поля первого курса для отладки
                        if len(courses) == 0 and results:
                            logger.info(f"🔍 Поля курса: {list(results[0].keys())}")
                            logger.debug(f"📋 Первый курс: {results[0]}")

                        courses.extend(results)
                        logger.info(f"✅ Добавлено {len(results)} курсов. Всего: {len(courses)}")

                        # Проверяем, есть ли следующая страница
                        next_page = data.get("next")
                        if not next_page or page >= 10:  # Максимум 10 страниц
                            has_more = False
                        else:
                            page += 1
                    except json.JSONDecodeError:
                        logger.error("❌ Не удалось распарсить ответ с курсами")
                        break
                else:
                    logger.warning(f"⚠️ Не удалось получить курсы. Статус: {response.status_code}")
                    break

            logger.info(f"✅ Итоговое количество курсов для обработки: {len(courses)}")
            return courses

        except Exception as e:
            logger.error(f"❌ Критическая ошибка при получении списка курсов: {str(e)}", exc_info=True)
            return []
        finally:
            # Очищаем контекст после завершения операции
            clear_log_context()

    def generate_report(self, course_id: str, course_name: str, report_definition: ReportDefinition) -> Dict[str, Any]:
        """
        Генерирует отчет указанного типа для курса через Instructor API.
        
        Отправляет POST запрос к Instructor API для генерации отчета.
        Отчет генерируется асинхронно, функция возвращает информацию о статусе задачи.
        При первом запуске для каждого типа отчета происходит перебор всех возможных endpoint'ов
        для определения рабочего. Рабочий endpoint кэшируется для последующих запусков.
        
        Args:
            course_id (str): Идентификатор курса в формате course-v1:Org+Course+Run.
            course_name (str): Название курса для логирования.
            report_definition (ReportDefinition): Определение типа отчета для генерации.
            
        Returns:
            Dict[str, Any]: Словарь с информацией о статусе генерации отчета, содержащий:
                - task_status (str): Статус задачи генерации отчета
                - task_id (str): Идентификатор задачи для отслеживания статуса
                - status (str): Общий статус операции (в случае успеха)
                - message (str): Сообщение о результате операции
                
            В случае ошибки выбрасывает исключение.
            
        Raises:
            RequestException: При сетевых ошибках.
            Exception: При других ошибках генерации отчета.
        """
        # Устанавливаем контекст для логирования
        set_log_context("operation", "generate_report")
        set_log_context("course_id", course_id)
        set_log_context("report_type", report_definition.key)
        
        # Пропускаем отчеты, требующие дополнительной информации
        if report_definition.requires_additional_info:
            logger.warning(f"⚠️  Отчет '{report_definition.key}' требует дополнительной информации и будет пропущен")
            return {"status": "skipped", "message": "Требуется дополнительная информация"}
        
        # Очищаем ID курса
        clean_course_id = self._sanitize_course_id(course_id)
        logger.info(f"📊 Генерация отчёта '{report_definition.key}' для курса: {course_name} ({clean_course_id})")
        
        try:
            # Убеждаемся, что у нас есть свежий CSRF-токен
            csrftoken = self.session.cookies.get('csrftoken')
            if not csrftoken:
                logger.warning("⚠️ CSRF-токен отсутствует в сессии, выполняем повторный GET запрос")
                self.session.get(
                    self.base_url,
                    timeout=(CONNECT_TIMEOUT, READ_TIMEOUT)
                )
                csrftoken = self.session.cookies.get('csrftoken')
            
            if not csrftoken:
                raise Exception("❌ CSRF-токен недоступен даже после обновления сессии")
            
            # Проверяем, есть ли уже рабочий endpoint в кэше
            report_key = report_definition.key
            working_endpoint = self.working_endpoints_cache.get(report_key)
            
            # URL для генерации отчета - перебираем все endpoint'ы из определения
            last_exception = None
            url = None
            
            if working_endpoint:
                logger.info(f"✅ Используем закэшированный рабочий endpoint для отчета '{report_key}': {working_endpoint}")
                url = f"{self.base_url}/courses/{clean_course_id}/instructor/api/{working_endpoint}"
            else:
                # Заголовки для запроса (как в connect.py)
                headers = {
                    "X-CSRFToken": csrftoken,
                    "Referer": f"{self.base_url}/courses/{clean_course_id}/instructor",
                    "X-Requested-With": "XMLHttpRequest",
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "USE-JWT-COOKIE": "true",
                    "Origin": self.base_url
                }

                for endpoint in report_definition.trigger_endpoints:
                    url = f"{self.base_url}/courses/{clean_course_id}/instructor/api/{endpoint}"
                    logger.debug(f"📤 Попытка генерации отчета через endpoint: {endpoint}")

                    try:
                        # Выполняем POST запрос для генерации отчета
                        response = self.session.post(
                            url,
                            headers=headers,
                            data={},
                            timeout=(CONNECT_TIMEOUT, READ_TIMEOUT * 10)  # Для генерации отчётов увеличенный timeout
                        )

                        # Проверяем статус ответа
                        if response.status_code == 200:
                            working_endpoint = endpoint
                            # Сохраняем рабочий endpoint в кэш
                            self.working_endpoints_cache[report_key] = working_endpoint
                            logger.info(f"✅ Найден рабочий endpoint для отчета '{report_key}': {working_endpoint}")
                            break
                        else:
                            logger.warning(f"⚠️  Endpoint '{endpoint}' вернул статус {response.status_code}")
                            if response.status_code == 403:
                                # Если 403, пробуем следующий endpoint
                                logger.warning(f"⚠️  Доступ запрещен к endpoint '{endpoint}', пробуем следующий")
                                continue
                            elif response.status_code == 404:
                                # Если 404, endpoint не существует, пробуем следующий
                                logger.warning(f"⚠️  Endpoint '{endpoint}' не найден, пробуем следующий")
                                continue
                            else:
                                # Для других ошибок сохраняем исключение и пробуем следующий endpoint
                                last_exception = Exception(f"Endpoint '{endpoint}' вернул статус {response.status_code}")
                                continue

                    except RequestException as e:
                        logger.warning(f"⚠️  Сетевая ошибка при попытке через endpoint '{endpoint}': {str(e)}")
                        last_exception = e
                        continue
                    except Exception as e:
                        logger.warning(f"⚠️  Ошибка при попытке через endpoint '{endpoint}': {str(e)}")
                        last_exception = e
                        continue

                # Если ни один endpoint не сработал, логируем ошибку, но не выбрасываем исключение
                if working_endpoint is None:
                    if last_exception:
                        logger.error(f"❌ Ни один из endpoint'ов не сработал для отчета '{report_definition.key}': {last_exception}")
                    else:
                        logger.error(f"❌ Ни один из endpoint'ов не сработал для отчета '{report_definition.key}': {report_definition.trigger_endpoints}")
                    # Возвращаем специальный результат, чтобы продолжить работу
                    return {"status": "failed", "message": "Не найдено рабочих endpoint'ов"}
            
            # Заголовки для запроса (как в connect.py)
            headers = {
                "X-CSRFToken": csrftoken,
                "Referer": f"{self.base_url}/courses/{clean_course_id}/instructor",
                "X-Requested-With": "XMLHttpRequest",
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                "USE-JWT-COOKIE": "true",
                "Origin": self.base_url
            }
            
            logger.debug(f"📤 Отправка запроса на генерацию отчета '{report_definition.key}' для курса {clean_course_id}")
            logger.debug(f"🔗 URL: {url}")

            # Выполняем POST запрос для генерации отчета
            response = self.session.post(
                url,
                headers=headers,
                data={},
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT * 10)  # Для генерации отчётов увеличенный timeout
            )
            
            # Логируем детали для отладки
            self._log_request_details(response.request)
            self._log_response_details(response)
            
            # Проверяем статус ответа
            if response.status_code != 200:
                logger.error(f"❌ Ошибка при генерации отчёта '{report_definition.key}' для {clean_course_id}. Статус: {response.status_code}")
                if response.status_code == 403:
                    logger.error("🔍 Детальная диагностика ошибки 403 Forbidden:")
                    logger.error(f"- URL запроса: {response.request.url}")
                    logger.error(f"- Заголовки запроса: {dict(response.request.headers)}")
                    logger.error(f"- Cookies сессии: {list(self.session.cookies.keys())}")
                    logger.error(f"- Наличие необходимых cookie:")
                    logger.error(f"  * csrftoken: {'csrftoken' in self.session.cookies}")
                    logger.error(f"  * edx-jwt-cookie-header-payload: {'edx-jwt-cookie-header-payload' in self.session.cookies}")
                    logger.error(f"  * edx-jwt-cookie-signature: {'edx-jwt-cookie-signature' in self.session.cookies}")
                    logger.error(f"  * sessionid: {'sessionid' in self.session.cookies}")
                    
                    # Проверяем права пользователя
                    user_info = self.get_user_info()
                    logger.error(f"- Права пользователя: staff={user_info.get('is_staff', False)}, superuser={user_info.get('is_superuser', False)}")
                    
                    logger.error("ℹ️  Для работы с instructor API необходимы права инструктора или администратора курса")
                
                response.raise_for_status()
            
            try:
                result = response.json()
                task_status = result.get("task_status", "unknown")
                task_id = result.get("task_id", "unknown")
                logger.info(f"✅ Успешная генерация отчёта '{report_definition.key}' для {clean_course_id}. Статус задачи: {task_status}, ID задачи: {task_id}")
                return result
            except json.JSONDecodeError:
                logger.warning("⚠️ Ответ не является JSON, но запрос был успешным")
                return {"status": "success", "message": "Отчет успешно поставлен в очередь на генерацию"}
        
        except RequestException as e:
            if e.response is not None:
                status_code = e.response.status_code
                error_text = e.response.text[:500]
                logger.error(f"❌ Ошибка при генерации отчёта '{report_definition.key}' для {clean_course_id}. "
                             f"Статус: {status_code}, Тело ответа: {error_text}")
            else:
                logger.error(f"❌ Сетевая ошибка при генерации отчёта '{report_definition.key}' для {clean_course_id}: {str(e)}")
            
            raise
        
        except Exception as e:
            logger.error(f"❌ Неожиданная ошибка при генерации отчёта '{report_definition.key}' для {clean_course_id}: {str(e)}", exc_info=True)
            raise
        finally:
            # Очищаем контекст после завершения операции
            clear_log_context()
    
    def check_report_status(self, task_id: str) -> Dict[str, Any]:
        """
        Проверяет статус генерации отчёта по ID задачи.

        Args:
            task_id: Идентификатор задачи генерации отчёта.

        Returns:
            Словарь со статусом задачи или пустой словарь при ошибке.
        """
        logger.warning(f"⚠️ Проверка статуса отчёта {task_id} пока не реализована")
        return {"task_id": task_id, "status": "not_implemented"}

    def download_report(self, download_url: str, filename: str) -> str:
        """
        Скачивает отчёт по указанному URL и сохраняет в директорию кэша.

        Args:
            download_url: URL для скачивания отчёта.
            filename: Имя файла для сохранения.

        Returns:
            Путь к сохранённому файлу.

        Raises:
            RequestException: При сетевых ошибках.
        """
        import os
        dest = os.path.join(settings.CACHE_DIR, "reports", filename)
        os.makedirs(os.path.dirname(dest), exist_ok=True)

        logger.info(f"📥 Скачивание отчёта: {download_url} → {dest}")
        response = self.session.get(
            download_url,
            timeout=(CONNECT_TIMEOUT, READ_TIMEOUT * 10),
            stream=True,
        )
        response.raise_for_status()

        with open(dest, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        logger.info(f"✅ Отчёт сохранён: {dest}")
        return dest
    
