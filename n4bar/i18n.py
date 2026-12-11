"""Minimal translation layer.

Source strings are English. Catalogs live in ``n4bar/locale/<code>.json`` as a flat
``{"English source": "translation"}`` mapping (plus an optional ``"_meta"`` entry).
The language is picked from ``N4BAR_LANG``, then the usual ``LANGUAGE`` / ``LC_ALL`` /
``LC_MESSAGES`` / ``LANG`` variables; anything without a catalog falls back to English.

Usage::

    from .i18n import _
    label = _("Save and apply")

``tools/i18n_update.py`` extracts ``_()`` strings from the sources and keeps the catalogs
in sync (see CONTRIBUTING.md).
"""
from __future__ import annotations

import json
import os

LOCALE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locale")
DEFAULT_LANGUAGE = "en"

_catalog: dict[str, str] = {}
_language = DEFAULT_LANGUAGE


def detect_language() -> str:
    """Language code ("tr", "en", ...) from the environment, gettext precedence order."""
    for var in ("N4BAR_LANG", "LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "")
        if not value:
            continue
        code = value.split(":")[0].split(".")[0].split("@")[0].split("_")[0].strip().lower()
        if code and code not in ("c", "posix"):
            return code
    return DEFAULT_LANGUAGE


def available_languages() -> list[str]:
    codes = {DEFAULT_LANGUAGE}
    if os.path.isdir(LOCALE_DIR):
        for fn in os.listdir(LOCALE_DIR):
            if fn.endswith(".json"):
                codes.add(fn[:-5])
    return sorted(codes)


def load_catalog(code: str) -> dict[str, str]:
    path = os.path.join(LOCALE_DIR, f"{code}.json")
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if k != "_meta" and isinstance(v, str) and v}


def set_language(code: str) -> str:
    """Activate a language; returns the code actually in use."""
    global _catalog, _language
    code = (code or DEFAULT_LANGUAGE).lower()
    _catalog = load_catalog(code) if code != DEFAULT_LANGUAGE else {}
    _language = code if (_catalog or code == DEFAULT_LANGUAGE) else DEFAULT_LANGUAGE
    return _language


def current_language() -> str:
    return _language


def _(text: str) -> str:
    """Translate ``text`` (an English source string)."""
    return _catalog.get(text) or text


def N_(text: str) -> str:
    """Mark a string for extraction without translating it now."""
    return text


set_language(detect_language())
