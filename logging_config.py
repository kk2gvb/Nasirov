"""Единая настройка логирования приложения NeoQC.

Сообщения пишутся в консоль и в файл с ротацией.
Персональные данные и пароли в сообщения не включаются.
"""
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

DEFAULT_LOG_FILE = Path(__file__).resolve().parent / "logs" / "neoqc.log"


def configure_logging() -> logging.Logger:
    """Создаёт обработчики при первом вызове; повторный вызов их не дублирует."""
    logger = logging.getLogger("neoqc")
    if logger.handlers:
        return logger

    level_name = os.getenv("NEOQC_LOG_LEVEL", "DEBUG").upper()
    level = getattr(logging, level_name, logging.DEBUG)
    if not isinstance(level, int):
        level = logging.DEBUG

    log_path = Path(os.getenv("NEOQC_LOG_FILE", str(DEFAULT_LOG_FILE)))
    log_path.parent.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(level)
    console.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)

    logger.setLevel(level)
    logger.addHandler(console)
    logger.addHandler(file_handler)
    logger.propagate = False
    logger.info("Логирование NeoQC настроено: уровень=%s", logging.getLevelName(level))
    return logger
