#!/usr/bin/env python3
"""Keep translation catalogs in sync with the sources.

Scans ``n4bar/**/*.py`` for ``_("...")`` and ``N_("...")`` calls and, for every
``n4bar/locale/<code>.json`` (or the codes given on the command line), adds missing
source strings with an empty translation, drops strings that no longer exist, and
prints a short report.

    python3 tools/i18n_update.py            # update all existing catalogs
    python3 tools/i18n_update.py de         # create/update n4bar/locale/de.json
    python3 tools/i18n_update.py --check    # exit 1 if any catalog is incomplete
"""
from __future__ import annotations

import ast
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "n4bar")
LOCALE_DIR = os.path.join(SRC, "locale")


def extract_strings() -> list[str]:
    found: dict[str, None] = {}
    for dirpath, _dirs, files in os.walk(SRC):
        for fn in sorted(files):
            if not fn.endswith(".py"):
                continue
            path = os.path.join(dirpath, fn)
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=path)
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id in ("_", "N_") and node.args
                        and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                    found.setdefault(node.args[0].value, None)
    return list(found)


def update(code: str, strings: list[str]) -> tuple[int, int, int]:
    path = os.path.join(LOCALE_DIR, f"{code}.json")
    data: dict = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    meta = data.pop("_meta", {"name": code, "translators": []})
    added = [s for s in strings if s not in data]
    obsolete = [s for s in data if s not in strings]
    new = {"_meta": meta}
    for s in strings:
        new[s] = data.get(s, "")
    missing = [s for s in strings if not new[s]]
    os.makedirs(LOCALE_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(new, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{code}: {len(strings)} strings, {len(added)} added, {len(obsolete)} removed, {len(missing)} untranslated")
    for s in missing:
        print("   untranslated:", s)
    return len(added), len(obsolete), len(missing)


def main(argv: list[str]) -> int:
    check = "--check" in argv
    codes = [a for a in argv if not a.startswith("-")]
    if not codes:
        codes = sorted(fn[:-5] for fn in os.listdir(LOCALE_DIR) if fn.endswith(".json")) if os.path.isdir(LOCALE_DIR) else []
    strings = extract_strings()
    print(f"{len(strings)} translatable strings in sources")
    incomplete = 0
    for code in codes:
        _a, _o, missing = update(code, strings)
        incomplete += missing
    return 1 if (check and incomplete) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
