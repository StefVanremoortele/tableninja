from __future__ import annotations

import ctypes
import re
from dataclasses import dataclass

from win32_types import user32, WNDENUMPROC


@dataclass
class PokerWindow:
    """A detected poker table window."""

    hwnd: int
    title: str
    platform: str  # key from config, e.g. "pokerstars"


def _get_window_text(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    if length == 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def _get_class_name(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def _is_excluded(title: str, exclude_patterns: list[str]) -> bool:
    title_lower = title.lower()
    return any(p.lower() in title_lower for p in exclude_patterns)


def _matches_platform(title: str, class_name: str, platform_cfg: dict) -> bool:
    """Check if a window matches a platform's detection rules."""
    rules = platform_cfg.get("detection", {})

    # Class name match (exact, most reliable - used for PokerStars)
    expected_class = rules.get("window_class")
    if expected_class:
        if class_name != expected_class:
            return False
        # Class matched - just check exclusions
        return not _is_excluded(title, rules.get("exclude_titles", []))

    # Title pattern match (regex, for GGPoker/Unibet)
    title_pattern = rules.get("title_pattern")
    if title_pattern and not re.search(title_pattern, title, re.IGNORECASE):
        return False

    # Title must contain at least one keyword
    keywords = rules.get("title_contains_any", [])
    if keywords:
        title_lower = title.lower()
        if not any(kw.lower() in title_lower for kw in keywords):
            return False

    # Exclude lobby/cashier windows
    if _is_excluded(title, rules.get("exclude_titles", [])):
        return False

    # Must have matched at least one positive rule
    if not title_pattern and not keywords:
        return False

    return True


def _matches_any_enabled_platform(title: str, class_name: str, platforms: dict) -> bool:
    """Check if a title/class pair matches any enabled platform rules."""
    return any(
        _matches_platform(title, class_name, cfg)
        for cfg in platforms.values()
        if cfg.get("enabled", True)
    )


def is_poker_window(hwnd: int, platforms: dict) -> bool:
    """Fast check: is this single hwnd a poker table window?"""
    if not user32.IsWindowVisible(hwnd):
        return False
    title = _get_window_text(hwnd)
    if not title:
        return False
    class_name = _get_class_name(hwnd)
    return _matches_any_enabled_platform(title, class_name, platforms)


def find_poker_tables(platforms: dict) -> list[PokerWindow]:
    """Enumerate all windows and return those matching poker table rules.

    Args:
        platforms: The "platforms" dict from config.json.

    Returns:
        Detected poker table windows, sorted by hwnd for stable ordering.
    """
    results: list[PokerWindow] = []

    def enum_callback(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd):
            return True

        title = _get_window_text(hwnd)
        if not title:
            return True

        class_name = _get_class_name(hwnd)

        for platform_key, platform_cfg in platforms.items():
            if not platform_cfg.get("enabled", True):
                continue
            if _matches_platform(title, class_name, platform_cfg):
                results.append(
                    PokerWindow(hwnd=hwnd, title=title, platform=platform_key)
                )
                break

        return True

    user32.EnumWindows(WNDENUMPROC(enum_callback), 0)
    results.sort(key=lambda w: w.hwnd)
    return results
