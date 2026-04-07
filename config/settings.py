import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

# Загрузка переменных окружения из файла .env
load_dotenv()


class Settings:
    """Класс для управления настройками приложения"""

    def __init__(self):
        # API endpoints
        self.OPENEDU_ROOT_URL: str = os.getenv("OPENEDU_ROOT_URL", "http://localhost:8000")

        # Аутентификационные данные
        self.OPENEDU_CLIENT_ID: str = os.getenv("OPENEDU_CLIENT_ID", "")
        self.OPENEDU_CLIENT_SECRET: str = os.getenv("OPENEDU_CLIENT_SECRET", "")
        self.OPENEDU_USERNAME: str = os.getenv("OPENEDU_USERNAME", "")
        self.OPENEDU_PASSWORD: str = os.getenv("OPENEDU_PASSWORD", "")
        self.OPENEDU_EMAIL: str = os.getenv("OPENEDU_EMAIL", "")

        # Пути к файлам (конфигурируемые через env)
        self.TUTOR_ROOT: Path = Path(os.getenv("TUTOR_ROOT", "../.."))
        self.REPORTS_PATH: Path = self.TUTOR_ROOT / "data/openedx-media/grades"
        self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
        self.LOG_FILE_PATH: Path = Path(os.getenv("LOG_FILE_PATH", "./logs/app.log"))
        self.CACHE_DIR: Path = Path(os.getenv("CACHE_DIR", "./cache"))
        self.COURSES_FILE: Path = Path(os.getenv("COURSES_FILE", "./courses.txt"))

        # Настройки отчётности
        self.REPORT_FRESHNESS_DAYS: int = int(os.getenv("REPORT_FRESHNESS_DAYS", "5"))
        self.MAX_API_PAGES: int = int(os.getenv("MAX_API_PAGES", "10"))

        # Создание необходимых директорий
        self._create_directories()

        # Валидация конфигурации
        self._validate()

    def _create_directories(self) -> None:
        """Создание необходимых директорий"""
        self.REPORTS_PATH.mkdir(parents=True, exist_ok=True)
        self.LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.CACHE_DIR.mkdir(parents=True, exist_ok=True)

    def _validate(self) -> None:
        """Валидация конфигурации при запуске"""
        # Проверка наличия обязательных переменных окружения
        required_vars = []
        if not self.OPENEDU_CLIENT_ID:
            required_vars.append("OPENEDU_CLIENT_ID")
        if not self.OPENEDU_CLIENT_SECRET:
            required_vars.append("OPENEDU_CLIENT_SECRET")

        if required_vars:
            raise ValueError(
                f"Отсутствуют обязательные переменные окружения: {', '.join(required_vars)}. "
                f"Пожалуйста, установите их в файле .env"
            )

        # Проверка корректности URL
        if not self.OPENEDU_ROOT_URL.startswith(("http://", "https://")):
            raise ValueError(f"Некорректный формат OPENEDU_ROOT_URL: {self.OPENEDU_ROOT_URL}")


# Глобальный экземпляр настроек
settings = Settings()