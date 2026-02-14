from __future__ import annotations

import copy
import json
from pathlib import Path

from hotkey_loop import parse_hotkey_string

CURRENT_CONFIG_VERSION = 4

DEFAULT_ROOT_CONFIG: dict = {
    "config_version": CURRENT_CONFIG_VERSION,
    "hotkey": "ctrl+shift+t",
    "hotkey_tile_all": "ctrl+shift+t",
    "hotkey_tile_active_monitor": "ctrl+shift+a",
    "hotkey_tile_platform": "ctrl+shift+p",
    "hotkey_minimize_all": "ctrl+shift+m",
    "hotkey_restore_all": "ctrl+shift+r",
    "hotkey_maximize_active": "ctrl+shift+x",
    "hotkey_cycle_next": "f5",
    "hotkey_cycle_prev": "f6",
    "layout_commands": {
        "platform_filter": [],
    },
    "logging": {
        "enabled": True,
        "directory": "logs",
        "level": "INFO",
        "max_file_bytes": 1_048_576,
        "backup_count": 5,
        "redact_window_titles": False,
    },
    "diagnostics": {
        "directory": "diagnostics",
        "include_config": True,
        "max_logs": 5,
        "max_total_bytes": 10 * 1024 * 1024,
    },
    "platforms": {},
    "grid": {
        "padding": 0,
        "gap": 0,
        "monitor_indices": [0],
        "distribution": "balanced",
        "layout_mode": "fixed",
        "auto_window_size_policy": "ignore_fixed_size",
        "resize_mode": "resize_fill",
        "per_monitor": {
            "cols": 2,
            "rows": 2,
        },
        "window_size": None,
    },
    "cycling": {
        "highlight_color": [255, 165, 0],
        "border_thickness": 4,
        "auto_dismiss_ms": 3000,
        "wrap": True,
        "skip_minimized": False,
        "scope": "all",
    },
    "tracking": {
        "enabled": True,
        "focus_guard_mode": "strict",
        "focus_allowlist": [],
    },
}

DEFAULT_PLATFORM_CONFIG: dict = {
    "enabled": True,
    "monitor": None,
    "detection": {
        "window_class": None,
        "title_pattern": None,
        "title_contains_any": [],
        "exclude_titles": [],
    },
}

_ALLOWED_DISTRIBUTIONS = {"balanced", "fill_first"}
_ALLOWED_LAYOUT_MODES = {"fixed", "auto_per_monitor"}
_ALLOWED_AUTO_WINDOW_SIZE_POLICIES = {
    "ignore_fixed_size",
    "honor_fixed_size",
    "disable_auto_if_set",
}
_ALLOWED_RESIZE_MODES = {"resize_fill", "move_only", "ratio_fit"}


class ConfigValidationError(Exception):
    def __init__(self, errors: list[str]):
        super().__init__("Configuration is invalid")
        self.errors = errors


def _deep_merge(defaults: dict, raw: dict) -> dict:
    result = copy.deepcopy(defaults)
    for key, value in raw.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def normalize_config(raw_config: dict) -> dict:
    merged = _deep_merge(DEFAULT_ROOT_CONFIG, raw_config)

    # Backward-compatible alias behavior
    tile_all = merged.get("hotkey_tile_all") or merged.get("hotkey") or "ctrl+shift+t"
    merged["hotkey"] = tile_all
    merged["hotkey_tile_all"] = tile_all

    # Normalize platforms with per-platform defaults
    platforms = merged.get("platforms", {})
    if isinstance(platforms, dict):
        normalized_platforms: dict[str, dict] = {}
        for key, cfg in platforms.items():
            if not isinstance(cfg, dict):
                continue
            normalized_platforms[str(key)] = _deep_merge(DEFAULT_PLATFORM_CONFIG, cfg)
        merged["platforms"] = normalized_platforms

    # Keep platform filter only for known platforms
    known_platforms = set(merged.get("platforms", {}).keys())
    raw_filter = merged.get("layout_commands", {}).get("platform_filter", [])
    if not isinstance(raw_filter, list):
        raw_filter = []
    merged["layout_commands"]["platform_filter"] = [
        str(p).strip() for p in raw_filter if str(p).strip() and str(p).strip() in known_platforms
    ]

    return merged


def _validate_hotkey(name: str, value: object, errors: list[str]) -> None:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{name} must be a non-empty string.")
        return
    try:
        parse_hotkey_string(value)
    except Exception as exc:
        errors.append(f"{name} is invalid: {exc}")


def _validate_platforms(config: dict, errors: list[str]) -> None:
    platforms = config.get("platforms")
    if not isinstance(platforms, dict) or not platforms:
        errors.append("platforms must be a non-empty object.")
        return

    for pkey, pcfg in platforms.items():
        if not isinstance(pcfg, dict):
            errors.append(f"platform '{pkey}' must be an object.")
            continue

        enabled = pcfg.get("enabled")
        if not isinstance(enabled, bool):
            errors.append(f"platform '{pkey}'.enabled must be a boolean.")

        monitor = pcfg.get("monitor")
        if monitor is not None and (not isinstance(monitor, int) or monitor < 0):
            errors.append(f"platform '{pkey}'.monitor must be null or a non-negative integer.")

        detection = pcfg.get("detection")
        if not isinstance(detection, dict):
            errors.append(f"platform '{pkey}'.detection must be an object.")
            continue

        window_class = detection.get("window_class")
        title_pattern = detection.get("title_pattern")
        title_contains_any = detection.get("title_contains_any", [])
        exclude_titles = detection.get("exclude_titles", [])

        has_window_class = isinstance(window_class, str) and bool(window_class.strip())
        has_title_pattern = isinstance(title_pattern, str) and bool(title_pattern.strip())
        has_keywords = isinstance(title_contains_any, list) and any(
            isinstance(k, str) and bool(k.strip()) for k in title_contains_any
        )

        if not (has_window_class or has_title_pattern or has_keywords):
            errors.append(
                f"platform '{pkey}' detection must include one positive matcher "
                "(window_class, title_pattern, or title_contains_any)."
            )

        if title_contains_any is not None and not isinstance(title_contains_any, list):
            errors.append(f"platform '{pkey}'.detection.title_contains_any must be a list.")
        if exclude_titles is not None and not isinstance(exclude_titles, list):
            errors.append(f"platform '{pkey}'.detection.exclude_titles must be a list.")


def _validate_grid(config: dict, errors: list[str]) -> None:
    grid = config.get("grid")
    if not isinstance(grid, dict):
        errors.append("grid must be an object.")
        return

    for key in ("padding", "gap"):
        value = grid.get(key)
        if not isinstance(value, int) or value < 0:
            errors.append(f"grid.{key} must be a non-negative integer.")

    indices = grid.get("monitor_indices")
    if not isinstance(indices, list) or not all(isinstance(i, int) and i >= 0 for i in indices):
        errors.append("grid.monitor_indices must be a list of non-negative integers.")

    distribution = grid.get("distribution")
    if distribution not in _ALLOWED_DISTRIBUTIONS:
        errors.append(
            f"grid.distribution must be one of {sorted(_ALLOWED_DISTRIBUTIONS)}."
        )

    layout_mode = grid.get("layout_mode")
    if layout_mode not in _ALLOWED_LAYOUT_MODES:
        errors.append(
            f"grid.layout_mode must be one of {sorted(_ALLOWED_LAYOUT_MODES)}."
        )

    auto_window_size_policy = grid.get("auto_window_size_policy")
    if auto_window_size_policy not in _ALLOWED_AUTO_WINDOW_SIZE_POLICIES:
        errors.append(
            "grid.auto_window_size_policy must be one of "
            f"{sorted(_ALLOWED_AUTO_WINDOW_SIZE_POLICIES)}."
        )

    resize_mode = grid.get("resize_mode")
    if resize_mode not in _ALLOWED_RESIZE_MODES:
        errors.append(
            f"grid.resize_mode must be one of {sorted(_ALLOWED_RESIZE_MODES)}."
        )

    per_monitor = grid.get("per_monitor")
    if not isinstance(per_monitor, dict):
        errors.append("grid.per_monitor must be an object.")
    else:
        for key in ("cols", "rows"):
            value = per_monitor.get(key)
            if not isinstance(value, int) or value < 0:
                errors.append(f"grid.per_monitor.{key} must be a non-negative integer.")

    window_size = grid.get("window_size")
    if window_size is not None:
        if not isinstance(window_size, dict):
            errors.append("grid.window_size must be null or an object.")
        else:
            width = window_size.get("width")
            height = window_size.get("height")
            if not isinstance(width, int) or width <= 0:
                errors.append("grid.window_size.width must be a positive integer.")
            if not isinstance(height, int) or height <= 0:
                errors.append("grid.window_size.height must be a positive integer.")


def _validate_cycling(config: dict, errors: list[str]) -> None:
    cycling = config.get("cycling")
    if not isinstance(cycling, dict):
        errors.append("cycling must be an object.")
        return

    color = cycling.get("highlight_color")
    if not isinstance(color, list) or len(color) != 3 or not all(
        isinstance(c, int) and 0 <= c <= 255 for c in color
    ):
        errors.append("cycling.highlight_color must be [r, g, b] with values 0-255.")

    thickness = cycling.get("border_thickness")
    if not isinstance(thickness, int) or thickness <= 0:
        errors.append("cycling.border_thickness must be a positive integer.")

    auto_dismiss_ms = cycling.get("auto_dismiss_ms")
    if not isinstance(auto_dismiss_ms, int) or auto_dismiss_ms < 0:
        errors.append("cycling.auto_dismiss_ms must be a non-negative integer.")

    wrap = cycling.get("wrap")
    if not isinstance(wrap, bool):
        errors.append("cycling.wrap must be a boolean.")

    skip_minimized = cycling.get("skip_minimized")
    if not isinstance(skip_minimized, bool):
        errors.append("cycling.skip_minimized must be a boolean.")

    scope = cycling.get("scope")
    if scope not in {"all", "platform", "current_monitor"}:
        errors.append("cycling.scope must be one of ['all', 'platform', 'current_monitor'].")


def _validate_tracking(config: dict, errors: list[str]) -> None:
    tracking = config.get("tracking")
    if not isinstance(tracking, dict):
        errors.append("tracking must be an object.")
        return
    enabled = tracking.get("enabled")
    if not isinstance(enabled, bool):
        errors.append("tracking.enabled must be a boolean.")

    mode = tracking.get("focus_guard_mode")
    if mode not in {"strict", "normal", "relaxed"}:
        errors.append("tracking.focus_guard_mode must be one of ['strict', 'normal', 'relaxed'].")

    allowlist = tracking.get("focus_allowlist")
    if not isinstance(allowlist, list):
        errors.append("tracking.focus_allowlist must be a list.")
    elif not all(isinstance(item, str) and item.strip() for item in allowlist):
        errors.append("tracking.focus_allowlist values must be non-empty strings.")


def _validate_layout_commands(config: dict, errors: list[str]) -> None:
    layout_commands = config.get("layout_commands")
    if not isinstance(layout_commands, dict):
        errors.append("layout_commands must be an object.")
        return

    platform_filter = layout_commands.get("platform_filter")
    if not isinstance(platform_filter, list):
        errors.append("layout_commands.platform_filter must be a list.")
        return

    known = set(config.get("platforms", {}).keys())
    for p in platform_filter:
        if not isinstance(p, str) or not p.strip():
            errors.append("layout_commands.platform_filter values must be non-empty strings.")
            continue
        if p not in known:
            errors.append(
                f"layout_commands.platform_filter references unknown platform '{p}'."
            )


def _validate_logging(config: dict, errors: list[str]) -> None:
    logging_cfg = config.get("logging")
    if not isinstance(logging_cfg, dict):
        errors.append("logging must be an object.")
        return

    if not isinstance(logging_cfg.get("enabled"), bool):
        errors.append("logging.enabled must be a boolean.")
    if not isinstance(logging_cfg.get("directory"), str) or not logging_cfg["directory"].strip():
        errors.append("logging.directory must be a non-empty string.")
    if not isinstance(logging_cfg.get("level"), str) or not logging_cfg["level"].strip():
        errors.append("logging.level must be a non-empty string.")
    if not isinstance(logging_cfg.get("max_file_bytes"), int) or logging_cfg["max_file_bytes"] <= 0:
        errors.append("logging.max_file_bytes must be a positive integer.")
    if not isinstance(logging_cfg.get("backup_count"), int) or logging_cfg["backup_count"] < 0:
        errors.append("logging.backup_count must be a non-negative integer.")
    if not isinstance(logging_cfg.get("redact_window_titles"), bool):
        errors.append("logging.redact_window_titles must be a boolean.")


def _validate_diagnostics(config: dict, errors: list[str]) -> None:
    diag_cfg = config.get("diagnostics")
    if not isinstance(diag_cfg, dict):
        errors.append("diagnostics must be an object.")
        return

    if not isinstance(diag_cfg.get("directory"), str) or not diag_cfg["directory"].strip():
        errors.append("diagnostics.directory must be a non-empty string.")
    if not isinstance(diag_cfg.get("include_config"), bool):
        errors.append("diagnostics.include_config must be a boolean.")
    if not isinstance(diag_cfg.get("max_logs"), int) or diag_cfg["max_logs"] < 0:
        errors.append("diagnostics.max_logs must be a non-negative integer.")
    if not isinstance(diag_cfg.get("max_total_bytes"), int) or diag_cfg["max_total_bytes"] <= 0:
        errors.append("diagnostics.max_total_bytes must be a positive integer.")


def validate_config(config: dict) -> list[str]:
    errors: list[str] = []

    version = config.get("config_version")
    if not isinstance(version, int) or version <= 0:
        errors.append("config_version must be a positive integer.")

    _validate_hotkey("hotkey_tile_all", config.get("hotkey_tile_all"), errors)
    _validate_hotkey("hotkey_tile_active_monitor", config.get("hotkey_tile_active_monitor"), errors)
    _validate_hotkey("hotkey_tile_platform", config.get("hotkey_tile_platform"), errors)
    _validate_hotkey("hotkey_minimize_all", config.get("hotkey_minimize_all"), errors)
    _validate_hotkey("hotkey_restore_all", config.get("hotkey_restore_all"), errors)
    _validate_hotkey("hotkey_maximize_active", config.get("hotkey_maximize_active"), errors)
    _validate_hotkey("hotkey_cycle_next", config.get("hotkey_cycle_next"), errors)
    _validate_hotkey("hotkey_cycle_prev", config.get("hotkey_cycle_prev"), errors)

    _validate_platforms(config, errors)
    _validate_grid(config, errors)
    _validate_cycling(config, errors)
    _validate_tracking(config, errors)
    _validate_layout_commands(config, errors)
    _validate_logging(config, errors)
    _validate_diagnostics(config, errors)

    return errors


def migrate_config(raw_config: dict) -> tuple[dict, bool, list[str]]:
    migrated = copy.deepcopy(raw_config)
    notes: list[str] = []

    version = migrated.get("config_version")
    if not isinstance(version, int) or version < 1:
        version = 1

    changed = False

    if version < 2:
        legacy_tile = migrated.get("hotkey", "ctrl+shift+t")
        if "hotkey_tile_all" not in migrated:
            migrated["hotkey_tile_all"] = legacy_tile
            changed = True
        if "hotkey_tile_active_monitor" not in migrated:
            migrated["hotkey_tile_active_monitor"] = "ctrl+shift+a"
            changed = True
        if "hotkey_tile_platform" not in migrated:
            migrated["hotkey_tile_platform"] = "ctrl+shift+p"
            changed = True
        if "layout_commands" not in migrated or not isinstance(migrated["layout_commands"], dict):
            migrated["layout_commands"] = {"platform_filter": []}
            changed = True
        elif "platform_filter" not in migrated["layout_commands"]:
            migrated["layout_commands"]["platform_filter"] = []
            changed = True

        migrated["config_version"] = 2
        notes.append("Migrated config from v1 to v2.")
        version = 2
        changed = True

    if version < 3:
        if "hotkey_minimize_all" not in migrated:
            migrated["hotkey_minimize_all"] = "ctrl+shift+m"
            changed = True
        if "hotkey_restore_all" not in migrated:
            migrated["hotkey_restore_all"] = "ctrl+shift+r"
            changed = True
        if "hotkey_maximize_active" not in migrated:
            migrated["hotkey_maximize_active"] = "ctrl+shift+x"
            changed = True
        if "grid" not in migrated or not isinstance(migrated["grid"], dict):
            migrated["grid"] = {"resize_mode": "resize_fill"}
            changed = True
        elif "resize_mode" not in migrated["grid"]:
            migrated["grid"]["resize_mode"] = "resize_fill"
            changed = True

        migrated["config_version"] = 3
        notes.append("Migrated config from v2 to v3.")
        version = 3
        changed = True

    if version < 4:
        if "grid" not in migrated or not isinstance(migrated["grid"], dict):
            migrated["grid"] = {
                "layout_mode": "fixed",
                "auto_window_size_policy": "ignore_fixed_size",
            }
            changed = True
        else:
            if "layout_mode" not in migrated["grid"]:
                migrated["grid"]["layout_mode"] = "fixed"
                changed = True
            if "auto_window_size_policy" not in migrated["grid"]:
                migrated["grid"]["auto_window_size_policy"] = "ignore_fixed_size"
                changed = True

        migrated["config_version"] = 4
        notes.append("Migrated config from v3 to v4.")
        version = 4
        changed = True

    if version != CURRENT_CONFIG_VERSION:
        migrated["config_version"] = CURRENT_CONFIG_VERSION
        notes.append(f"Set config_version to {CURRENT_CONFIG_VERSION}.")
        changed = True

    return migrated, changed, notes


def prepare_config(raw_config: dict) -> tuple[dict, bool, list[str]]:
    migrated, migration_changed, notes = migrate_config(raw_config)
    normalized = normalize_config(migrated)
    normalized["config_version"] = CURRENT_CONFIG_VERSION

    normalized_changed = normalized != raw_config
    errors = validate_config(normalized)
    if errors:
        raise ConfigValidationError(errors)

    return normalized, (migration_changed or normalized_changed), notes


def load_config_file(path: str) -> tuple[dict, bool, list[str]]:
    cfg_path = Path(path)
    if not cfg_path.exists():
        raise ConfigValidationError([f"Config file not found: {path}"])

    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigValidationError([f"Config file is not valid JSON: {exc}"]) from exc

    if not isinstance(raw, dict):
        raise ConfigValidationError(["Config file root must be a JSON object."])

    return prepare_config(raw)


def save_config_file(path: str, config: dict) -> None:
    Path(path).write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
