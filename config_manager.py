import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger("backup.config")

CONFIG_FILE = Path(__file__).parent / "config.json"
LOG_FILE = Path(__file__).parent / "backup_log.json"

MAX_HISTORY = 50

DEFAULT_CONFIG = {
    "target_drive": "",
    "backup_folder_name": "file-backup-manager-bak",
    "port": 8080,
    "conda_env": "",
    "source_directories": [],
    "skip_patterns": [
        "*.tmp",
        "*.log",
        "__pycache__",
        ".git",
        "node_modules",
    ],
}


def load_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            merged = {**DEFAULT_CONFIG, **saved}
            logger.info("已加载配置: %s", CONFIG_FILE)
            return merged
        except (json.JSONDecodeError, OSError) as e:
            logger.warning("读取配置失败，使用默认配置: %s", e)
    return dict(DEFAULT_CONFIG)


def save_config(config: dict) -> None:
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def add_directory(config: dict, path: str, alias: str = "") -> bool:
    """添加源目录。返回 True 表示添加成功，False 表示已存在。"""
    normalized = os.path.normpath(path)
    for d in config["source_directories"]:
        if os.path.normpath(d["path"]) == normalized:
            logger.debug("目录已存在，跳过添加: %s", normalized)
            return False
    config["source_directories"].append({
        "path": normalized,
        "enabled": True,
        "alias": alias or os.path.basename(normalized),
    })
    save_config(config)
    logger.info("已添加备份目录: %s (别名: %s)", normalized, alias)
    return True


def remove_directory(config: dict, path: str) -> None:
    normalized = os.path.normpath(path)
    config["source_directories"] = [
        d for d in config["source_directories"]
        if os.path.normpath(d["path"]) != normalized
    ]
    save_config(config)


def toggle_directory(config: dict, path: str, enabled: bool) -> None:
    normalized = os.path.normpath(path)
    for d in config["source_directories"]:
        if os.path.normpath(d["path"]) == normalized:
            d["enabled"] = enabled
            break
    save_config(config)


# ── 备份历史 ──

def load_history() -> list[dict]:
    if LOG_FILE.exists():
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data.get("history", [])
        except (json.JSONDecodeError, OSError):
            pass
    return []


def save_history(history: list[dict]) -> None:
    trimmed = history[-MAX_HISTORY:]
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump({"history": trimmed}, f, ensure_ascii=False, indent=2)


def add_history_entry(
    target_drive: str,
    target_folder: str,
    files_count: int,
    total_size_bytes: int,
    duration_seconds: float,
    errors: Optional[list[str]] = None,
) -> None:
    history = load_history()
    history.append({
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "target_drive": target_drive,
        "target_folder": target_folder,
        "files_count": files_count,
        "total_size_mb": round(total_size_bytes / (1024 * 1024), 1),
        "duration_seconds": round(duration_seconds, 1),
        "errors": errors or [],
    })
    save_history(history)
