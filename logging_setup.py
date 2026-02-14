from __future__ import annotations

import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

_DEFAULT_LOG_LEVEL = "INFO"
_REDACT_WINDOW_TITLES = False


def configure_logging(config: dict, base_dir: str | Path) -> Path:
    """Configure app logging with rotating file + console handlers."""
    global _REDACT_WINDOW_TITLES

    logging_cfg = config.get("logging", {}) if isinstance(config, dict) else {}
    enabled = bool(logging_cfg.get("enabled", True))
    log_dir_name = logging_cfg.get("directory", "logs")
    level_name = str(logging_cfg.get("level", _DEFAULT_LOG_LEVEL)).upper()
    max_file_bytes = int(logging_cfg.get("max_file_bytes", 1_048_576))
    backup_count = int(logging_cfg.get("backup_count", 5))
    _REDACT_WINDOW_TITLES = bool(logging_cfg.get("redact_window_titles", False))

    base_path = Path(base_dir)
    log_dir = base_path / log_dir_name
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "tableninja.log"

    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)

    if not enabled:
        root.setLevel(logging.CRITICAL)
        return log_file

    level = getattr(logging, level_name, logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=max_file_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    root.setLevel(level)
    root.addHandler(file_handler)
    root.addHandler(console_handler)

    return log_file


def sanitize_window_title(title: str) -> str:
    if _REDACT_WINDOW_TITLES:
        return "<redacted>"
    return title


def is_title_redaction_enabled(config: dict | None = None) -> bool:
    if config and isinstance(config, dict):
        return bool(config.get("logging", {}).get("redact_window_titles", False))
    return _REDACT_WINDOW_TITLES


def log_event(logger: logging.Logger, level: int, event: str, **details: object) -> None:
    payload = {"event": event, **details}
    logger.log(level, json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str))
