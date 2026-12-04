"""Резолвер авторских текстов захватов и переходов по ``interpretation_ref``.

Разрешает стабильные ссылки единого расчётного объекта в авторские тексты:

* ``captures.<digit>.<archetype>`` -> ``captures.json``
  ``["captures"][digit][archetype]`` = ``{"full": ..., "short": ...}``;
* ``transitions.<from>_to_<to>`` -> ``transitions.json`` ``["pairs"]``
  с соответствующими ``from``/``to`` = ``{"text": ..., "short": ...}``;
* ``karma.digits.<d>`` / ``karma.lines.<cells>`` -> ``narrative.json``
  ``["karma"]["digits"|"lines"][key]`` (строка-текст);
* Ло-Шу плоскость ``(key, level)`` -> ``narrative.json``
  ``["luoshu"]["planes"][key][level]`` = ``{"name": ..., "text": ...}``;
* ``personal_year`` -> ``narrative.json``
  ``["temporal"]["years"][str(personal_year)]`` = ``{"theme": ..., "text": ...}``.

Метаданные (``planes[].title``, ``arch_names``) читаются из ``metadata.json``
лениво и один раз (кэш).

JSON-файлы загружаются один раз при импорте (кэш), файл не читается на каждый
вызов. Отсутствующий ``ref`` — не ошибка: возвращаются пустые строки.
Отсутствующий или битый JSON-файл — ошибка: модуль падает громко при импорте.
"""

from __future__ import annotations

import json
from pathlib import Path

_CAPTURES_FILE = Path(__file__).with_name("captures.json")
_TRANSITIONS_FILE = Path(__file__).with_name("transitions.json")
_NARRATIVE_FILE = Path(__file__).with_name("narrative.json")
_METADATA_FILE = Path(__file__).with_name("metadata.json")

# Загрузка выполняется один раз при импорте модуля.
_CAPTURES = json.loads(_CAPTURES_FILE.read_text(encoding="utf-8"))
_TRANSITIONS = json.loads(_TRANSITIONS_FILE.read_text(encoding="utf-8"))
_NARRATIVE = json.loads(_NARRATIVE_FILE.read_text(encoding="utf-8"))

_CAPTURES_BY_ARCHETYPE = _CAPTURES.get("captures", {})

# Индекс переходов по паре (from, to) для быстрого поиска.
_TRANSITIONS_BY_PAIR = {
    (str(pair.get("from", "")), str(pair.get("to", ""))): pair
    for pair in _TRANSITIONS.get("pairs", [])
    if isinstance(pair, dict)
}

_EMPTY_CAPTURE = {"full": "", "short": ""}
_EMPTY_TRANSITION = {"short": "", "text": ""}


def resolve_capture(ref: str) -> dict:
    """``captures.<digit>.<archetype>`` -> ``{"full": str, "short": str}``.

    При отсутствии записи возвращает ``{"full": "", "short": ""}``.
    """

    parts = str(ref).split(".")

    if len(parts) != 3 or parts[0] != "captures":
        return dict(_EMPTY_CAPTURE)

    _, digit, archetype = parts

    entry = (
        _CAPTURES_BY_ARCHETYPE.get(digit, {}).get(archetype)
    )

    if not isinstance(entry, dict):
        return dict(_EMPTY_CAPTURE)

    return {
        "full": entry.get("full", ""),
        "short": entry.get("short", ""),
    }


def resolve_transition(ref: str) -> dict:
    """``transitions.<from>_to_<to>`` -> ``{"short": str, "text": str}``.

    При отсутствии записи возвращает ``{"short": "", "text": ""}``.
    Поле берётся из ``text`` (в ``transitions.json`` оно называется ``text``).
    """

    parts = str(ref).split(".")

    if len(parts) != 2 or parts[0] != "transitions":
        return dict(_EMPTY_TRANSITION)

    pair_key = parts[1]

    if "_to_" not in pair_key:
        return dict(_EMPTY_TRANSITION)

    source, target = pair_key.split("_to_", 1)

    pair = _TRANSITIONS_BY_PAIR.get((source, target))

    if not isinstance(pair, dict):
        return dict(_EMPTY_TRANSITION)

    return {
        "short": pair.get("short", ""),
        "text": pair.get("text", ""),
    }


def resolve_luoshu(key: str, level: str) -> dict:
    """Ло-Шу плоскость -> ``{"name": str, "cells": str, "text": str}``.

    Берётся из ``narrative.json`` ``["luoshu"]["planes"][key]``:
    ``name`` / ``cells`` — общие для плоскости, ``text`` — по уровню
    (``empty`` / ``partial`` / ``complete``).
    При отсутствии записи возвращает пустые строки.
    """

    planes = _NARRATIVE.get("luoshu", {}).get("planes", {})
    entry = planes.get(key)

    if not isinstance(entry, dict):
        return {"name": "", "cells": "", "text": ""}

    text = entry.get(level, "")

    return {
        "name": entry.get("name", ""),
        "cells": entry.get("cells", ""),
        "text": text if isinstance(text, str) else "",
    }


def resolve_temporal(personal_year) -> dict:
    """Персональный год -> ``{"theme": str, "text": str}``.

    Берётся из ``narrative.json`` ``["temporal"]["years"][str(personal_year)]``.
    При отсутствии записи возвращает ``{"theme": "", "text": ""}``.
    """

    years = _NARRATIVE.get("temporal", {}).get("years", {})
    entry = years.get(str(personal_year))

    if not isinstance(entry, dict):
        return {"theme": "", "text": ""}

    return {
        "theme": entry.get("theme", ""),
        "text": entry.get("text", ""),
    }


def resolve_karma(ref: str) -> str:
    """``karma.digits.<d>`` / ``karma.lines.<cells>`` -> строка-текст кармы.

    При отсутствии записи возвращает ``""``.
    """

    parts = str(ref).split(".")

    if len(parts) != 3 or parts[0] != "karma":
        return ""

    _, kind, key = parts

    karma = _NARRATIVE.get("karma", {})

    if kind == "digits":
        value = karma.get("digits", {}).get(key, "")
    elif kind == "lines":
        value = karma.get("lines", {}).get(key, "")
    else:
        return ""

    return value if isinstance(value, str) else ""


_metadata_cache: dict | None = None


def load_metadata() -> dict:
    """Читает ``metadata.json`` один раз и кэширует результат."""

    global _metadata_cache
    if _metadata_cache is None:
        _metadata_cache = json.loads(_METADATA_FILE.read_text(encoding="utf-8"))
    return _metadata_cache
