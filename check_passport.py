"""Семантическое сравнение двух веток сборки паспорта.

Сравнивает ``passport.build_passport`` (расчёт из ``facts``) и
``passport.build_passport_from_calculation`` (расчёт из единого объекта
``calculation_data``).

Сравниваются только те поля, которые логика ``passport.py`` реально
читает, а не весь объект побайтово. Транзитные поля (кладятся в ``data``
целиком из ``facts`` и по ключу не читаются) расхождением не считаются
и выводятся отдельным списком.

Код выхода: 0 — расхождений в семантических полях нет; 1 — есть.
"""

from __future__ import annotations

import re
import sys
from datetime import date

from calculation import build_calculation_data
from facts import build_facts
from numerology import (
    build_matrix,
    interpret_digits,
    interpret_lines,
    working_numbers,
)
from passport import build_passport, build_passport_from_calculation
from schools import load_interpretations

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


DATES = [
    (1991, 2, 14),
    (2001, 12, 31),
    (2010, 7, 7),
]

# Поля данных, которые кладутся из facts/calculation_data целиком и
# логикой passport.py по ключу не читаются (транзит). Сравниваются
# только по присутствию.
# dominant / planes / karma / temporal теперь сравниваются по полям
# (см. _compare_chapter), поэтому здесь остаётся только luoshu.
PRESENCE_FIELDS = ("luoshu",)


def _as_dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _as_list(value) -> list:
    return value if isinstance(value, list) else []


def _short(value, limit: int = 60) -> str:
    text = str(value)
    return text if len(text) <= limit else text[: limit - 1] + "..."


# ------------------------------------------------------------
# Нормализация захватов/переходов: приводит к одному виду и
# «сырые» записи build_passport, и подготовленные записи
# build_passport_from_calculation.
# ------------------------------------------------------------

def _norm_capture(item) -> dict:
    item = _as_dict(item)
    calc = _as_dict(item.get("calculation")) or item
    author = _as_dict(item.get("author_interpretation")) or item
    return {
        "digit": str(calc.get("digit", "")),
        "line_cells": str(calc.get("line_cells", "")),
        "line": calc.get("line", ""),
        "archetype": calc.get("archetype", ""),
        "short": author.get("short", item.get("short", "")),
        "full": author.get("full", item.get("full", "")),
    }


def _norm_transition(item) -> dict:
    item = _as_dict(item)
    calc = _as_dict(item.get("calculation")) or item
    author = _as_dict(item.get("author_interpretation")) or item
    return {
        "from": str(calc.get("from", item.get("from", ""))),
        "to": str(calc.get("to", item.get("to", ""))),
        "short": author.get("short", item.get("short", "")),
        "full": author.get("full", author.get("text", item.get("text", ""))),
    }


def _presence(value) -> str:
    if value is None:
        return "none"
    if isinstance(value, (dict, list)):
        return "non-empty" if value else "empty"
    return "value"


# ------------------------------------------------------------
# Групповое сравнение одной главы
# ------------------------------------------------------------

def _compare_chapter(index: int, old: dict, new: dict):
    """Возвращает (rows, diffs).

    rows — список (chapter_key, group, old_repr, new_repr, ok);
    diffs — список (path, old_value, new_value) только по расхождениям.
    """

    base = f"chapters[{index}]"
    chapter = old.get("key")
    rows = []
    diffs = []

    def add_group(group, old_repr, new_repr, detail):
        ok = all(o == n for _, o, n in detail)
        rows.append((chapter, group, old_repr, new_repr, ok))
        if not ok:
            for path, o, n in detail:
                if o != n:
                    diffs.append((path, o, n))

    add_group(
        "key",
        old.get("key"),
        new.get("key"),
        [(base + ".key", old.get("key"), new.get("key"))],
    )
    add_group(
        "available",
        old.get("available"),
        new.get("available"),
        [(base + ".available", old.get("available"), new.get("available"))],
    )
    add_group(
        "depends_on",
        _short(old.get("depends_on")),
        _short(new.get("depends_on")),
        [(base + ".depends_on", old.get("depends_on"), new.get("depends_on"))],
    )

    od = _as_dict(old.get("data"))
    nd = _as_dict(new.get("data"))

    # --- birthdate / working_numbers / matrix (foundation) ---
    for field in ("birthdate", "working_numbers", "matrix"):
        if field in od or field in nd:
            add_group(
                f"data.{field}",
                _short(od.get(field)),
                _short(nd.get(field)),
                [(f"{base}.data.{field}", od.get(field), nd.get(field))],
            )

    # --- digits ---
    if "digits" in od or "digits" in nd:
        o_digits = _as_dict(od.get("digits"))
        n_digits = _as_dict(nd.get("digits"))
        detail = []
        for d in sorted(set(o_digits) | set(n_digits)):
            o = _as_dict(o_digits.get(d))
            n = _as_dict(n_digits.get(d))
            detail.append((f"{base}.data.digits.{d}.count", o.get("count"), n.get("count")))
            if "level" in o or "level" in n:
                detail.append((f"{base}.data.digits.{d}.level", o.get("level"), n.get("level")))
        add_group(
            "data.digits",
            _short(", ".join(f"{d}:{_as_dict(o_digits[d]).get('count')}" for d in sorted(o_digits))),
            _short(", ".join(f"{d}:{_as_dict(n_digits[d]).get('count')}" for d in sorted(n_digits))),
            detail,
        )

    # --- lines ---
    if "lines" in od or "lines" in nd:
        o_lines = _as_dict(od.get("lines"))
        n_lines = _as_dict(nd.get("lines"))
        detail = []
        for c in sorted(set(o_lines) | set(n_lines)):
            o = _as_dict(o_lines.get(c))
            n = _as_dict(n_lines.get(c))
            for f in ("filled", "total", "overloaded", "level"):
                if f in o or f in n:
                    detail.append((f"{base}.data.lines.{c}.{f}", o.get(f), n.get(f)))
        add_group(
            "data.lines",
            _short(", ".join(f"{c}:{_as_dict(o_lines[c]).get('filled')}" for c in sorted(o_lines))),
            _short(", ".join(f"{c}:{_as_dict(n_lines[c]).get('filled')}" for c in sorted(n_lines))),
            detail,
        )

    # --- captures / captures_of_empty_digits ---
    for field in ("captures", "captures_of_empty_digits"):
        if field in od or field in nd:
            o_list = [_norm_capture(x) for x in _as_list(od.get(field))]
            n_list = [_norm_capture(x) for x in _as_list(nd.get(field))]
            detail = [(f"{base}.data.{field}.<len>", len(o_list), len(n_list))]
            for i in range(min(len(o_list), len(n_list))):
                for f, label in (
                    ("digit", "calculation.digit"),
                    ("line_cells", "calculation.line_cells"),
                    ("line", "calculation.line"),
                    ("archetype", "calculation.archetype"),
                    ("short", "author_interpretation.short"),
                    ("full", "author_interpretation.full"),
                ):
                    detail.append((f"{base}.data.{field}[{i}].{label}", o_list[i][f], n_list[i][f]))
            add_group(
                f"data.{field}",
                _short("; ".join(f"{c['digit']}/{c['line_cells']}/{c['archetype']}" for c in o_list)) or "0",
                _short("; ".join(f"{c['digit']}/{c['line_cells']}/{c['archetype']}" for c in n_list)) or "0",
                detail,
            )

    # --- transitions / transitions_to_empty_digits ---
    for field in ("transitions", "transitions_to_empty_digits"):
        if field in od or field in nd:
            o_list = [_norm_transition(x) for x in _as_list(od.get(field))]
            n_list = [_norm_transition(x) for x in _as_list(nd.get(field))]
            detail = [(f"{base}.data.{field}.<len>", len(o_list), len(n_list))]
            for i in range(min(len(o_list), len(n_list))):
                for f, label in (
                    ("from", "calculation.from"),
                    ("to", "calculation.to"),
                    ("short", "author_interpretation.short"),
                    ("full", "author_interpretation.full"),
                ):
                    detail.append((f"{base}.data.{field}[{i}].{label}", o_list[i][f], n_list[i][f]))
            add_group(
                f"data.{field}",
                _short("; ".join(f"{t['from']}->{t['to']}" for t in o_list)) or "0",
                _short("; ".join(f"{t['from']}->{t['to']}" for t in n_list)) or "0",
                detail,
            )

    # --- conflicts (как множество) ---
    if "conflicts" in od or "conflicts" in nd:
        def key(c):
            c = _as_dict(c)
            return (
                c.get("line"),
                c.get("cells"),
                tuple(_as_list(c.get("strong"))),
                tuple(_as_list(c.get("weak"))),
                tuple(_as_list(c.get("empty"))),
                c.get("overloaded"),
                c.get("weight"),
                c.get("plane"),
            )

        o_set = {key(c) for c in _as_list(od.get("conflicts"))}
        n_set = {key(c) for c in _as_list(nd.get("conflicts"))}
        add_group(
            "data.conflicts",
            f"{len(o_set)} конфликтов",
            f"{len(n_set)} конфликтов",
            [(f"{base}.data.conflicts", o_set, n_set)],
        )

    # --- empty_digits / empty_lines ---
    for field in ("empty_digits", "empty_lines"):
        if field in od or field in nd:
            add_group(
                f"data.{field}",
                _short(od.get(field)),
                _short(nd.get(field)),
                [(f"{base}.data.{field}", od.get(field), nd.get(field))],
            )

    # --- karma: {digit|cells, name, text} (new резолвит текст) ---
    if "karma" in od or "karma" in nd:
        o_karma = _as_dict(od.get("karma"))
        n_karma = _as_dict(nd.get("karma"))
        detail = []
        for kind, id_key in (("digits", "digit"), ("lines", "cells")):
            o_items = _as_list(o_karma.get(kind))
            n_items = _as_list(n_karma.get(kind))
            detail.append((f"{base}.data.karma.{kind}.<len>", len(o_items), len(n_items)))
            for i in range(min(len(o_items), len(n_items))):
                o = _as_dict(o_items[i])
                n = _as_dict(n_items[i])
                for f in (id_key, "name", "text"):
                    detail.append((f"{base}.data.karma.{kind}[{i}].{f}", o.get(f), n.get(f)))
        add_group(
            "data.karma",
            f"digits:{len(_as_list(o_karma.get('digits')))}, lines:{len(_as_list(o_karma.get('lines')))}",
            f"digits:{len(_as_list(n_karma.get('digits')))}, lines:{len(_as_list(n_karma.get('lines')))}",
            detail,
        )

    # --- temporal: year / personal_year / theme / text ---
    if "temporal" in od or "temporal" in nd:
        o_t = _as_dict(od.get("temporal"))
        n_t = _as_dict(nd.get("temporal"))
        detail = [
            (f"{base}.data.temporal.year", o_t.get("year"), n_t.get("year")),
            (f"{base}.data.temporal.personal_year", o_t.get("personal_year"), n_t.get("personal_year")),
            (f"{base}.data.temporal.theme", o_t.get("theme"), n_t.get("theme")),
            (f"{base}.data.temporal.text", o_t.get("text"), n_t.get("text")),
        ]
        add_group(
            "data.temporal",
            _short(o_t.get("theme")),
            _short(n_t.get("theme")),
            detail,
        )

    # --- dominant: line.name / line.arch_name / plane.title ---
    if "dominant" in od or "dominant" in nd:
        o_dom = _as_dict(od.get("dominant"))
        n_dom = _as_dict(nd.get("dominant"))
        o_line = _as_dict(o_dom.get("line"))
        n_line = _as_dict(n_dom.get("line"))
        o_plane = _as_dict(o_dom.get("plane"))
        n_plane = _as_dict(n_dom.get("plane"))
        detail = [
            (f"{base}.data.dominant.line.name", o_line.get("name"), n_line.get("name")),
            (f"{base}.data.dominant.line.arch_name", o_line.get("arch_name"), n_line.get("arch_name")),
            (f"{base}.data.dominant.plane.title", o_plane.get("title"), n_plane.get("title")),
        ]
        add_group(
            "data.dominant",
            _short(f"{o_line.get('cells')}/{o_line.get('arch_name')}"),
            _short(f"{n_line.get('cells')}/{n_line.get('arch_name')}"),
            detail,
        )

    # --- planes: title ---
    if "planes" in od or "planes" in nd:
        o_planes = _as_dict(od.get("planes"))
        n_planes = _as_dict(nd.get("planes"))
        detail = []
        for k in sorted(set(o_planes) | set(n_planes)):
            o = _as_dict(o_planes.get(k))
            n = _as_dict(n_planes.get(k))
            detail.append((f"{base}.data.planes.{k}.title", o.get("title"), n.get("title")))
        add_group(
            "data.planes",
            _short(",".join(sorted(o_planes))),
            _short(",".join(sorted(n_planes))),
            detail,
        )

    # --- транзитные поля: только присутствие ---
    for field in PRESENCE_FIELDS:
        if field in od or field in nd:
            add_group(
                f"data.{field}",
                _presence(od.get(field)),
                _presence(nd.get(field)),
                [(f"{base}.data.{field}.<presence>", _presence(od.get(field)), _presence(nd.get(field)))],
            )

    # --- overloaded_lines: набор линий ---
    if "overloaded_lines" in od or "overloaded_lines" in nd:
        o_keys = sorted(_as_dict(od.get("overloaded_lines")))
        n_keys = sorted(_as_dict(nd.get("overloaded_lines")))
        add_group(
            "data.overloaded_lines",
            _short(o_keys),
            _short(n_keys),
            [(f"{base}.data.overloaded_lines.<keys>", o_keys, n_keys)],
        )

    # --- author_interpretations: digits/lines по name/level/text/symbol_* ---
    o_author = _as_dict(old.get("author_interpretations"))
    n_author = _as_dict(new.get("author_interpretations"))
    detail = []
    for group in ("digits", "lines"):
        o_group = _as_dict(o_author.get(group))
        n_group = _as_dict(n_author.get(group))
        for k in sorted(set(o_group) | set(n_group)):
            o = _as_dict(o_group.get(k))
            n = _as_dict(n_group.get(k))
            for f in ("name", "level", "text", "symbol_title", "symbol_text"):
                if f in o or f in n:
                    detail.append((f"{base}.author_interpretations.{group}.{k}.{f}", o.get(f), n.get(f)))
    add_group(
        "author_interpretations",
        f"digits:{len(_as_dict(o_author.get('digits')))}, lines:{len(_as_dict(o_author.get('lines')))}",
        f"digits:{len(_as_dict(n_author.get('digits')))}, lines:{len(_as_dict(n_author.get('lines')))}",
        detail,
    )

    return rows, diffs


def _compare_all(old_chapters, new_chapters):
    rows = []
    diffs = []
    if len(old_chapters) != len(new_chapters):
        diffs.append(("chapters.<len>", len(old_chapters), len(new_chapters)))
        return rows, diffs
    for i, (o, n) in enumerate(zip(old_chapters, new_chapters)):
        chapter_rows, chapter_diffs = _compare_chapter(i, o, n)
        rows.extend(chapter_rows)
        diffs.extend(chapter_diffs)
    return rows, diffs


# ------------------------------------------------------------
# Обнаружение транзитных полей (есть в old, нет в new)
# ------------------------------------------------------------

def _semantic_view(node):
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if k in ("captures", "captures_of_empty_digits"):
                out[k] = [_norm_capture(x) for x in v] if isinstance(v, list) else v
            elif k in ("transitions", "transitions_to_empty_digits"):
                out[k] = [_norm_transition(x) for x in v] if isinstance(v, list) else v
            elif k == "luoshu" and isinstance(v, dict) and set(v.keys()) == {"planes"}:
                out[k] = _semantic_view(v["planes"])
            else:
                out[k] = _semantic_view(v)
        return out
    if isinstance(node, list):
        return [_semantic_view(x) for x in node]
    return node


def _collect_missing(old, new, path, out):
    if isinstance(old, dict) and isinstance(new, dict):
        for k, v in old.items():
            child = f"{path}.{k}"
            if k not in new:
                out.add(child)
            else:
                _collect_missing(v, new[k], child, out)
    elif isinstance(old, list) and isinstance(new, list):
        for i in range(min(len(old), len(new))):
            o, n = old[i], new[i]
            if isinstance(o, dict) and not isinstance(n, dict):
                # old — список объектов, new — список идентификаторов
                # (например, karma.digits): поля объектов не сохраняются.
                for k in o:
                    out.add(f"{path}[{i}].{k}")
            else:
                _collect_missing(o, n, f"{path}[{i}]", out)


def _collect_extra(old, new, path, out):
    if isinstance(old, dict) and isinstance(new, dict):
        for k, v in new.items():
            child = f"{path}.{k}"
            if k not in old:
                out.add(child)
            else:
                _collect_extra(old[k], v, child, out)
    elif isinstance(old, list) and isinstance(new, list):
        for i in range(min(len(old), len(new))):
            _collect_extra(old[i], new[i], f"{path}[{i}]", out)


def _normalize_paths(paths) -> list[str]:
    result = set()
    for path in paths:
        result.add(re.sub(r"\[\d+\]", "[*]", path))
    return sorted(result)


# ------------------------------------------------------------
# Основной прогон
# ------------------------------------------------------------

def main() -> int:
    author = load_interpretations()["interpretations"]["author"]

    total_diffs = []
    transit_missing = set()
    transit_extra = set()
    current_year = date.today().year

    for year, month, day in DATES:
        birthdate = date(year, month, day)

        matrix = build_matrix(day, month, year)
        lines_data = interpret_lines(matrix)
        digits_data = interpret_digits(matrix)
        wn = working_numbers(day, month, year)

        facts = build_facts(
            matrix,
            lines_data,
            digits_data,
            birthdate=birthdate,
            current_year=current_year,
        )

        calculation_data = build_calculation_data(
            birthdate=birthdate,
            matrix=matrix,
            lines=lines_data,
            digits=digits_data,
            working_numbers=wn,
            current_year=current_year,
        )

        chapters_old = build_passport(
            {
                "facts": facts,
                "matrix": matrix,
                "birthdate": birthdate.isoformat(),
                "working_numbers": wn,
            },
            author,
        )
        chapters_new = build_passport_from_calculation(
            calculation_data, author
        )

        rows, diffs = _compare_all(chapters_old, chapters_new)

        print("=" * 78)
        print(f"Дата: {birthdate.isoformat()}")
        print("=" * 78)
        print(f"{'глава':<12} {'поле':<32} {'старое':<20} {'новое':<20} {'ок':<4}")
        print("-" * 78)
        for chapter, group, old_repr, new_repr, ok in rows:
            print(
                f"{str(chapter):<12} {group:<32} "
                f"{_short(old_repr, 20):<20} {_short(new_repr, 20):<20} "
                f"{'OK' if ok else 'DIFF'}"
            )
        print()

        if diffs:
            print(f"Расхождения ({len(diffs)}):")
            for path, o, n in diffs:
                print(f"  {path}")
                print(f"      старое: {o!r}")
                print(f"      новое:  {n!r}")
        else:
            print("Расхождений в семантических полях нет.")
        print()

        total_diffs.extend(
            (birthdate.isoformat(), path, o, n) for path, o, n in diffs
        )

        old_view = _semantic_view(chapters_old)
        new_view = _semantic_view(chapters_new)
        _collect_missing(old_view, new_view, "chapters", transit_missing)
        _collect_extra(old_view, new_view, "chapters", transit_extra)

    print("=" * 78)
    print("Транзитные поля (есть в chapters_old, нет в chapters_new)")
    print("Ожидаемо: кладутся в data целиком из facts, логикой passport.py")
    print("по ключу не читаются, сравнение семантическое (SPEC п.3/п.5).")
    print("=" * 78)
    for path in _normalize_paths(transit_missing):
        print(f"  {path}")
    print()

    print("=" * 78)
    print("Дополнительно: поля только в chapters_new (не утрата)")
    print("=" * 78)
    for path in _normalize_paths(transit_extra):
        print(f"  {path}")
    print()

    print("=" * 78)
    if total_diffs:
        print(f"ИТОГ: расхождений {len(total_diffs)} — проверка НЕ пройдена.")
        return 1
    print("ИТОГ: семантических расхождений нет — проверка пройдена.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
