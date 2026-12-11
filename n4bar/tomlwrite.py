"""Basit TOML yazici. Standart kutuphanede okuyucu (tomllib) var, yazici yok.

Cikti bicimi n4bar config dosyasina gore secildi:
  - ust duzey sozlukler  -> [tablo]
  - sozluk listeleri     -> [[tablo.dizisi]] (ic ice olanlar iki bosluk girintili)
  - dizi elemani icindeki sozlukler -> satir ici tablo: action = { type = "app", desktop = "firefox" }
tomllib.loads(dumps(d)) == d garantisi tests/test_config_roundtrip.py ile dogrulanir.
"""
from __future__ import annotations

import datetime as _dt
import math
import re
from typing import Any

_BARE = re.compile(r"^[A-Za-z0-9_-]+$")
_ESC = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\t": "\\t", "\r": "\\r", "\b": "\\b", "\f": "\\f"}


def _str(s: str) -> str:
    out = []
    for ch in s:
        if ch in _ESC:
            out.append(_ESC[ch])
        elif ord(ch) < 0x20 or ch == "\x7f":
            out.append(f"\\u{ord(ch):04X}")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def _key(k: Any) -> str:
    k = str(k)
    return k if _BARE.match(k) else _str(k)


def _path(parts: list[str]) -> str:
    return ".".join(_key(p) for p in parts)


def _value(v: Any) -> str:
    if isinstance(v, bool):               # bool, int'ten once (bool int'in alt sinifi)
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if math.isnan(v):
            return "nan"
        if math.isinf(v):
            return "inf" if v > 0 else "-inf"
        r = repr(v)
        return r if ("." in r or "e" in r or "E" in r) else r + ".0"
    if isinstance(v, str):
        return _str(v)
    if isinstance(v, (_dt.datetime, _dt.date, _dt.time)):
        return v.isoformat()
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_value(x) for x in v) + "]"
    if isinstance(v, dict):
        if not v:
            return "{}"
        return "{ " + ", ".join(f"{_key(k)} = {_value(x)}" for k, x in v.items()) + " }"
    raise TypeError(f"TOML'a yazilamayan deger: {type(v).__name__}")


def _is_table_array(v: Any) -> bool:
    return isinstance(v, list) and len(v) > 0 and all(isinstance(x, dict) for x in v)


def _emit_table(lines: list[str], path: list[str], d: dict, indent: str) -> None:
    """Bir tablonun icerigi: once skaler/satir-ici degerler, sonra alt tablolar, sonra tablo dizileri."""
    scalars = [(k, v) for k, v in d.items() if not isinstance(v, dict) and not _is_table_array(v)]
    tables = [(k, v) for k, v in d.items() if isinstance(v, dict)]
    arrays = [(k, v) for k, v in d.items() if _is_table_array(v)]
    for k, v in scalars:
        lines.append(f"{indent}{_key(k)} = {_value(v)}")
    for k, v in tables:
        p = path + [k]
        has_direct = (not v) or any(not isinstance(x, dict) and not _is_table_array(x) for x in v.values())
        if has_direct:
            lines.append("")
            lines.append(f"[{_path(p)}]")
        _emit_table(lines, p, v, "")
    for k, v in arrays:
        p = path + [k]
        for el in v:
            lines.append("")
            lines.append(f"{indent}[[{_path(p)}]]")
            _emit_array_element(lines, p, el, indent)


def _emit_array_element(lines: list[str], path: list[str], d: dict, indent: str) -> None:
    """[[...]] elemani: sozluk degerleri satir ici; ic ice sozluk listeleri yeni [[...]] bloklari."""
    nested = [(k, v) for k, v in d.items() if _is_table_array(v)]
    for k, v in d.items():
        if _is_table_array(v):
            continue
        lines.append(f"{indent}{_key(k)} = {_value(v)}")
    for k, v in nested:
        p = path + [k]
        for el in v:
            lines.append("")
            lines.append(f"{indent}  [[{_path(p)}]]")
            _emit_array_element(lines, p, el, indent + "  ")


def dumps(data: dict, header: str = "") -> str:
    lines: list[str] = []
    if header:
        lines.extend("# " + h if h else "#" for h in header.splitlines())
    _emit_table(lines, [], data, "")
    text = "\n".join(lines).strip("\n") + "\n"
    return text
