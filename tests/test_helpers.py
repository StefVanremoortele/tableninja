from __future__ import annotations

import json
from pathlib import Path


def load_json_fixture(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))
