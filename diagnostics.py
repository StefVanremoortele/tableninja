from __future__ import annotations

import json
import platform
import sys
from datetime import datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def _sanitize_text(content: str, redact: bool) -> str:
    if not redact:
        return content
    # Conservative redaction for exported logs/config snapshots.
    return content.replace("Table", "<redacted>")


def export_diagnostics(config: dict, config_path: str) -> Path:
    """Export a diagnostics zip with metadata, logs, and config snapshot."""
    base_dir = Path(config_path).resolve().parent

    diag_cfg = config.get("diagnostics", {})
    log_cfg = config.get("logging", {})

    diag_dir = base_dir / str(diag_cfg.get("directory", "diagnostics"))
    log_dir = base_dir / str(log_cfg.get("directory", "logs"))
    include_config = bool(diag_cfg.get("include_config", True))
    max_logs = int(diag_cfg.get("max_logs", 5))
    max_total_bytes = int(diag_cfg.get("max_total_bytes", 10 * 1024 * 1024))
    redact_titles = bool(log_cfg.get("redact_window_titles", False))

    diag_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    zip_path = diag_dir / f"diagnostics-{ts}.zip"

    metadata = {
        "created_at": datetime.now().isoformat(),
        "python_version": sys.version,
        "platform": platform.platform(),
        "config_version": config.get("config_version"),
    }

    total_bytes = 0

    with ZipFile(zip_path, "w", compression=ZIP_DEFLATED) as zf:
        zf.writestr("metadata.json", json.dumps(metadata, indent=2, ensure_ascii=False))

        if include_config:
            cfg_snapshot = json.dumps(config, indent=2, ensure_ascii=False)
            cfg_snapshot = _sanitize_text(cfg_snapshot, redact_titles)
            cfg_bytes = cfg_snapshot.encode("utf-8")
            if total_bytes + len(cfg_bytes) <= max_total_bytes:
                zf.writestr("config/config.json", cfg_bytes)
                total_bytes += len(cfg_bytes)

        if log_dir.exists() and log_dir.is_dir():
            candidates = sorted(log_dir.glob("*.log*"), key=lambda p: p.stat().st_mtime, reverse=True)
            selected = candidates[:max_logs]
            for log_path in selected:
                content = log_path.read_text(encoding="utf-8", errors="replace")
                content = _sanitize_text(content, redact_titles)
                blob = content.encode("utf-8")
                if total_bytes + len(blob) > max_total_bytes:
                    break
                zf.writestr(f"logs/{log_path.name}", blob)
                total_bytes += len(blob)

    return zip_path
