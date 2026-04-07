import unittest
import logging
import tempfile
from pathlib import Path
from config.logging_config import (
    get_logger,
    set_log_context,
    clear_log_context,
    get_log_context,
    log_context,
    JSONFormatter,
    ContextFilter,
)


class TestLoggingConfig(unittest.TestCase):
    """Тесты для конфигурации логирования (юнит-тесты без интеграции с файлами)."""

    def setUp(self):
        clear_log_context()

    def tearDown(self):
        clear_log_context()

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

    def test_log_context_manager(self):
        """Тест контекстного менеджера log_context."""
        set_log_context("interface", "streamlit")

        with log_context(operation="test_op"):
            ctx = get_log_context()
            self.assertEqual(ctx["interface"], "streamlit")
            self.assertEqual(ctx["operation"], "test_op")

        ctx = get_log_context()
        self.assertEqual(ctx.get("interface"), "streamlit")
        self.assertNotIn("operation", ctx)

    def test_json_formatter(self):
        """Тест JSON форматировщика"""
        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=42,
            msg="Тестовое сообщение",
            args=(),
            exc_info=None,
        )

        set_log_context("test_key", "test_value")
        result = formatter.format(record)

        import json
        log_entry = json.loads(result)
        self.assertIn("timestamp", log_entry)
        self.assertIn("level", log_entry)
        self.assertEqual(log_entry["message"], "Тестовое сообщение")
        self.assertEqual(log_entry["context"]["test_key"], "test_value")

    def test_context_filter(self):
        """Тест фильтра контекста"""
        filter_obj = ContextFilter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="msg",
            args=(),
            exc_info=None,
        )

        set_log_context("custom_key", "custom_value")
        result = filter_obj.filter(record)

        self.assertTrue(result)
        self.assertEqual(record.custom_key, "custom_value")


if __name__ == '__main__':
    unittest.main()
