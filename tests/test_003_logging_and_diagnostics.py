from __future__ import annotations

import json
import logging
import tempfile
from pathlib import Path
from unittest import TestCase
from zipfile import ZipFile

from diagnostics import export_diagnostics
from logging_setup import configure_logging


class LoggingAndDiagnosticsTests(TestCase):
    def test_configure_logging_creates_rotating_log_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "logging": {
                    "enabled": True,
                    "directory": "logs",
                    "level": "INFO",
                    "max_file_bytes": 4096,
                    "backup_count": 2,
                    "redact_window_titles": False,
                }
            }

            log_file = configure_logging(config, tmp)
            logger = logging.getLogger("tableninja.test")
            logger.info("hello diagnostics")

            for handler in logging.getLogger().handlers:
                handler.flush()

            self.assertTrue(log_file.exists())
            content = log_file.read_text(encoding="utf-8")
            self.assertIn("hello diagnostics", content)

            # Release file handles before TemporaryDirectory cleanup on Windows.
            root = logging.getLogger()
            for handler in list(root.handlers):
                handler.close()
                root.removeHandler(handler)

    def test_export_diagnostics_creates_zip_and_applies_limits_and_redaction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            log_dir = base / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)

            (log_dir / "tableninja.log").write_text(
                "INFO table title=My Table A\n", encoding="utf-8"
            )
            (log_dir / "tableninja.log.1").write_text(
                "INFO backup table title=My Table B\n", encoding="utf-8"
            )

            config = {
                "config_version": 2,
                "logging": {
                    "directory": "logs",
                    "redact_window_titles": True,
                },
                "diagnostics": {
                    "directory": "diagnostics",
                    "include_config": True,
                    "max_logs": 1,
                    "max_total_bytes": 1024 * 1024,
                },
            }
            config_path = base / "config.json"
            config_path.write_text(json.dumps(config), encoding="utf-8")

            zip_path = export_diagnostics(config, str(config_path))

            self.assertTrue(zip_path.exists())
            with ZipFile(zip_path, "r") as zf:
                names = zf.namelist()
                self.assertIn("metadata.json", names)
                self.assertIn("config/config.json", names)
                log_entries = [n for n in names if n.startswith("logs/")]
                self.assertEqual(len(log_entries), 1)

                log_blob = zf.read(log_entries[0]).decode("utf-8")
                self.assertIn("<redacted>", log_blob)
