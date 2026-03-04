import unittest
import logging
import json
import os
import tempfile
from pathlib import Path
from config.logging_config import setup_logging, get_logger, set_log_context, clear_log_context, get_log_context

class TestLoggingConfig(unittest.TestCase):
    """Тесты для конфигурации логирования"""
    
    def setUp(self):
        """Инициализация перед каждым тестом"""
        # Создаем временную директорию для логов
        self.temp_dir = tempfile.TemporaryDirectory()
        self.log_file = Path(self.temp_dir.name) / "test.log"
        
        # Сохраняем оригинальные настройки
        self.original_log_file = os.environ.get("LOG_FILE_PATH")
        
        # Устанавливаем временную директорию для логов
        os.environ["LOG_FILE_PATH"] = str(self.log_file)
        
        # Настраиваем логирование
        setup_logging()
    
    def tearDown(self):
        """Очистка после каждого теста"""
        # Восстанавливаем оригинальные настройки
        if self.original_log_file:
            os.environ["LOG_FILE_PATH"] = self.original_log_file
        else:
            os.environ.pop("LOG_FILE_PATH", None)
        
        # Очищаем контекст
        clear_log_context()
        
        # Удаляем временную директорию
        self.temp_dir.cleanup()
    
    def test_get_logger(self):
        """Тест получения логгера"""
        logger = get_logger(__name__)
        self.assertIsInstance(logger, logging.Logger)
        self.assertEqual(logger.name, __name__)
    
    def test_log_context(self):
        """Тест работы с контекстом логирования"""
        # Проверяем, что контекст пустой
        context = get_log_context()
        self.assertEqual(context, {})
        
        # Устанавливаем значения в контекст
        set_log_context("user_id", 123)
        set_log_context("request_id", "req-001")
        
        # Проверяем, что контекст обновился
        context = get_log_context()
        self.assertEqual(context["user_id"], 123)
        self.assertEqual(context["request_id"], "req-001")
        
        # Очищаем контекст
        clear_log_context()
        
        # Проверяем, что контекст очистился
        context = get_log_context()
        self.assertEqual(context, {})
    
    def test_json_logging(self):
        """Тест JSON формата логирования"""
        logger = get_logger("test_json_logging")
        
        # Устанавливаем контекст
        set_log_context("test_key", "test_value")
        
        # Логируем сообщение
        logger.info("Тестовое сообщение")
        
        # Проверяем, что файл лога создан
        self.assertTrue(self.log_file.exists())
        
        # Читаем лог файл
        with open(self.log_file, 'r', encoding='utf-8') as f:
            log_content = f.read()
        
        # Проверяем, что лог в формате JSON
        try:
            log_entry = json.loads(log_content.strip())
            self.assertIn("timestamp", log_entry)
            self.assertIn("level", log_entry)
            self.assertIn("logger", log_entry)
            self.assertIn("message", log_entry)
            self.assertEqual(log_entry["message"], "Тестовое сообщение")
            
            # Проверяем контекст
            self.assertIn("context", log_entry)
            self.assertEqual(log_entry["context"]["test_key"], "test_value")
        except json.JSONDecodeError:
            self.fail("Лог не в формате JSON")
    
    def test_log_levels(self):
        """Тест различных уровней логирования"""
        logger = get_logger("test_log_levels")
        
        # Логируем сообщения разных уровней
        logger.debug("Debug сообщение")
        logger.info("Info сообщение")
        logger.warning("Warning сообщение")
        logger.error("Error сообщение")
        
        # Проверяем, что файл лога создан
        self.assertTrue(self.log_file.exists())
        
        # Читаем лог файл
        with open(self.log_file, 'r', encoding='utf-8') as f:
            log_lines = f.readlines()
        
        # Проверяем количество записей (DEBUG может не попасть в лог в зависимости от настроек)
        self.assertGreaterEqual(len(log_lines), 3)
        
        # Проверяем уровни логирования
        log_entries = [json.loads(line) for line in log_lines]
        levels = [entry["level"] for entry in log_entries]
        
        self.assertIn("INFO", levels)
        self.assertIn("WARNING", levels)
        self.assertIn("ERROR", levels)

if __name__ == '__main__':
    unittest.main()