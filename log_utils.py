import logging
import os
from datetime import datetime
from pathlib import Path

LOGS_DIR = Path(__file__).parent / "logs"
MAX_LOG_FILES = 3


def setup_logging() -> logging.Logger:
    """初始化日志系统。每次启动创建新 log 文件，保留最近 3 个。"""
    LOGS_DIR.mkdir(exist_ok=True)
    _cleanup_old_logs()

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log_file = LOGS_DIR / f"{timestamp}.log"

    formatter = logging.Formatter(
        fmt="%(asctime)s  %(levelname)-7s  [%(name)s]  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    root.addHandler(file_handler)
    root.addHandler(console_handler)

    logger = logging.getLogger("backup")
    logger.info("日志系统初始化完成，日志文件: %s", log_file)
    return logger


def _cleanup_old_logs() -> None:
    """只保留最近 MAX_LOG_FILES 个日志文件。"""
    log_files = sorted(LOGS_DIR.glob("*.log"), key=os.path.getmtime)
    for old_file in log_files[:-MAX_LOG_FILES]:
        try:
            old_file.unlink()
        except OSError:
            pass
