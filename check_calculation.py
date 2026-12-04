"""Проверка согласованности ``build_calculation_data`` и ``build_facts``.

Скрипт пересобирает расчётные данные двумя способами (старым ``facts.build_facts``
и новым ``calculation.build_calculation_data``) и сравнивает значения, уровни,
связи и служебные поля. Готовые повествовательные тексты в расчётный объект
попадать не должны — это тоже проверяется.

Дополнительно выполняется независимая проверка по эталонным значениям из SPEC
(п.7) — словарь ``EXPECTED``. Она ловит ошибку в самом ``build_facts``: если,
например, ``_build_dominant`` выберет не ту линию, обе реализации унаследуют
ошибку, и сверка ``calc``/``facts`` этого не заметит, а эталон — заметит.

Встроенные тесты:
* отсутствие временных показателей (``temporal is None``) не должно ломать сборку;
* ``calculation_data`` не зависит от последующей мутации входных структур.

Запуск:
    python check_calculation.py                 # прогон по всем датам из EXPECTED
    python check_calculation.py --day 14 --month 2 --year 1991

Код выхода: 0 — все даты OK, 1 — хотя бы одна FAIL.
"""

import argparse
import copy
import sys
from datetime import date

from numerology import (
    build_matrix,
    interpret_digits,
    interpret_lines,
    working_numbers,
)
from facts import build_facts
from calculation import build_calculation_data

DEFAULT_DAY = 14
DEFAULT_MONTH = 2
DEFAULT_YEAR = 1991

# Ключи повествовательных трактовок, которых не должно быть в расчётном объекте.
FORBIDDEN_KEYS = (
    "thesis",
    "short",
    "full",
    "text",
    "symbol_title",
    "symbol_text",
    "theme",
)

# Эталонные значения (SPEC п.7 и зафиксированные факты для проверочных дат).
# Проверяются независимо от build_facts, чтобы ловить ошибку в самой реализации.
EXPECTED = {
    # SPEC_calculation_data.md, п.7 (значения зафиксированы спецификацией).
    "1991-02-14": {
        "transitions": {("1", "8"), ("2", "5"), ("2", "6"), ("9", "3"), ("9", "5")},
        "min_captures": 6,
        "lines_147_total": 6,
        "dominant_line": "159",
    },
    # Значения получены из build_facts и сверены глазами с transitions.json
    # (все пары from/to присутствуют) и captures.json (archetype каждой линии).
    "2001-12-31": {
        "transitions": {("1", "8"), ("2", "5"), ("2", "6")},
        "min_captures": 6,
        "lines_147_total": 7,
        "dominant_line": "123",
    },
    "2010-07-07": {
        "transitions": {("7", "8")},
        "min_captures": 0,
        "lines_147_total": 5,
        "dominant_line": "789",
    },
}

# Поля конфликтов, участвующие в сравнении (сравнение как множеств).
_CONFLICT_FIELDS = (
    "line", "cells", "strong", "weak", "empty", "overloaded", "weight", "plane",
)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Сравнить calculation_data с build_facts и с эталоном EXPECTED."
        ),
    )
    # Без аргументов — прогон по всем датам из EXPECTED. Значения по умолчанию
    # (None) позволяют отличить «аргументы не переданы» от явной даты.
    parser.add_argument("--day", type=int, default=None)
    parser.add_argument("--month", type=int, default=None)
    parser.add_argument("--year", type=int, default=None)
    return parser.parse_args()


def _compare(diffs: list, field: str, expected, actual) -> None:
    if expected != actual:
        diffs.append((field, expected, actual))


def _conflict_rows(conflicts: list) -> list:
    """Нормализует конфликты в сортируемые кортежи расчётных полей.

    Тексты (``text``) игнорируются; ``plane`` включается как часть кортежа
    (``None``, если поля нет — ловим потерю plane для правила
    «перегруженная плоскость ↔ пустая линия»). Порядок не важен —
    строки сортируются по (cells, line).
    """
    rows = []
    for c in conflicts:
        rows.append(tuple(
            tuple(c[f]) if isinstance(c.get(f), list) else c.get(f)
            for f in _CONFLICT_FIELDS
        ))
    return sorted(rows, key=lambda r: (str(r[1]), str(r[0])))


def _find_forbidden(obj, path: str = "") -> list:
    """Ищет запрещённые повествовательные ключи во вложенной структуре."""
    found = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in FORBIDDEN_KEYS:
                found.append(path + "/" + str(key))
            found += _find_forbidden(value, path + "/" + str(key))
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            found += _find_forbidden(value, path + "[" + str(index) + "]")
    return found


def _capture_signature(capture: dict) -> tuple:
    ref = f"captures.{capture['digit']}.{capture['archetype']}"
    return (capture["digit"], capture["line_cells"], capture["archetype"], ref)


def _transition_signature(transition: dict) -> tuple:
    ref = f"transitions.{transition['from']}_to_{transition['to']}"
    return (transition["from"], transition["to"], ref)


def check_against_expected(calc: dict, birthdate_iso: str) -> list:
    """Сверяет расчётный объект с эталонными значениями из ``EXPECTED``.

    Проверка идёт напрямую по ``calc`` и **не зависит** от ``build_facts``:
    именно она ловит ошибку в самой реализации (например, неверный выбор
    доминирующей линии). Для даты, которой нет в ``EXPECTED``, проверок нет.
    """
    diffs = []
    expected = EXPECTED.get(birthdate_iso)
    if expected is None:
        return diffs

    # Переходы: сравнение как множеств пар (from, to)
    actual_transitions = {
        (t["from"], t["to"]) for t in calc["relationships"]["transitions"]
    }
    _compare(
        diffs, f"expected[{birthdate_iso}].transitions",
        expected["transitions"], actual_transitions,
    )

    # Захваты: не меньше эталонного порога (min_captures — именно минимум)
    actual_captures = len(calc["relationships"]["captures"])
    if actual_captures < expected["min_captures"]:
        diffs.append((
            f"expected[{birthdate_iso}].min_captures",
            f">= {expected['min_captures']}", actual_captures,
        ))

    # Перегрузка линии 147 (только если ключ задан)
    if "lines_147_total" in expected:
        actual_total = calc["indicators"]["lines"]["147"]["total"]
        _compare(
            diffs, f"expected[{birthdate_iso}].lines_147_total",
            expected["lines_147_total"], actual_total,
        )

    # Доминирующая линия (только если ключ задан)
    if "dominant_line" in expected:
        actual_dominant = calc["indicators"]["dominant"]["line"]["cells"]
        _compare(
            diffs, f"expected[{birthdate_iso}].dominant_line",
            expected["dominant_line"], actual_dominant,
        )

    return diffs


def _collect_diffs(calc, facts, matrix, lines, digits, wn, birthdate) -> list:
    """Собирает полный список расхождений между расчётным объектом и фактами."""
    diffs = []

    # --- служебные поля ---
    _compare(diffs, "schema_version", "1.0", calc["schema_version"])
    _compare(diffs, "meta.system", "pythagor", calc["meta"]["system"])
    _compare(
        diffs, "meta.calculation_version",
        "3.1", calc["meta"]["calculation_version"],
    )

    # --- input ---
    _compare(
        diffs, "input.birthdate",
        birthdate.isoformat(), calc["input"]["birthdate"],
    )
    _compare(
        diffs, "input.working_numbers",
        list(wn), calc["input"]["working_numbers"],
    )

    # --- matrix ---
    _compare(diffs, "matrix", matrix, calc["matrix"])
    if "matrix" in facts:
        _compare(diffs, "matrix(facts)", facts["matrix"], calc["matrix"])

    # --- indicators.digits ---
    for d, fact in facts["digits"].items():
        c = calc["indicators"]["digits"][d]
        _compare(diffs, f"indicators.digits.{d}.count", fact["count"], c["count"])
        _compare(diffs, f"indicators.digits.{d}.level", fact["level"], c["level"])

    # --- indicators.lines ---
    lines_by_cells = {line["cells"]: line for line in lines}
    for cells, fact in facts["lines"].items():
        c = calc["indicators"]["lines"][cells]
        for name in ("filled", "total", "overloaded", "level"):
            _compare(diffs, f"indicators.lines.{cells}.{name}", fact[name], c[name])
        source = lines_by_cells[cells]
        expected_captured = (
            list(source["captured_digits_filled"])
            if source["overloaded"] else []
        )
        _compare(
            diffs, f"indicators.lines.{cells}.captured_digits",
            expected_captured, c["captured_digits"],
        )

    # --- indicators.planes ---
    for key, fact in facts["planes"].items():
        c = calc["indicators"]["planes"][key]
        for name in ("total", "filled", "level"):
            _compare(diffs, f"indicators.planes.{key}.{name}", fact[name], c[name])

    # --- indicators.dominant (полностью) ---
    dom_f = facts["dominant"]
    dom_c = calc["indicators"]["dominant"]
    _compare(diffs, "indicators.dominant.line.cells",
             dom_f["line"]["cells"], dom_c["line"]["cells"])
    _compare(diffs, "indicators.dominant.line.type",
             dom_f["line"]["type"], dom_c["line"]["type"])
    _compare(diffs, "indicators.dominant.line.arch",
             dom_f["line"]["arch"], dom_c["line"]["arch"])
    _compare(diffs, "indicators.dominant.line.overloaded",
             dom_f["line"]["overloaded"], dom_c["line"]["overloaded"])
    _compare(diffs, "indicators.dominant.line.total",
             dom_f["line"]["total"], dom_c["line"]["total"])
    _compare(diffs, "indicators.dominant.digit.digit",
             dom_f["digit"]["digit"], dom_c["digit"]["digit"])
    _compare(diffs, "indicators.dominant.digit.count",
             dom_f["digit"]["count"], dom_c["digit"]["count"])
    _compare(diffs, "indicators.dominant.plane.key",
             dom_f["plane"]["key"], dom_c["plane"]["key"])
    _compare(diffs, "indicators.dominant.plane.level",
             dom_f["plane"]["level"], dom_c["plane"]["level"])

    # --- indicators.conflicts (как множества, включая plane) ---
    rows_f = _conflict_rows(facts.get("conflicts", []))
    rows_c = _conflict_rows(calc["indicators"]["conflicts"])
    _compare(diffs, "indicators.conflicts", rows_f, rows_c)

    # --- indicators.karma ---
    karma_f = {
        "digits": [k["digit"] for k in facts["karma"]["digits"]],
        "lines": [k["cells"] for k in facts["karma"]["lines"]],
    }
    _compare(diffs, "indicators.karma", karma_f, calc["indicators"]["karma"])

    # --- indicators.temporal (включая случай None) ---
    t_f = facts["temporal"]
    expected_temporal = (
        None if t_f is None
        else {"current_year": t_f["year"], "personal_year": t_f["personal_year"]}
    )
    _compare(diffs, "indicators.temporal", expected_temporal,
             calc["indicators"]["temporal"])

    # --- indicators.luoshu ---
    for key, fact in facts["luoshu"].items():
        c = calc["indicators"]["luoshu"]["planes"][key]
        _compare(diffs, f"indicators.luoshu.{key}.total", fact["total"], c["total"])
        _compare(diffs, f"indicators.luoshu.{key}.level", fact["level"], c["level"])

    # --- relationships.captures (по содержимому; повтор ref допустим) ---
    expected_caps = sorted(
        _capture_signature(cap)
        for cap in facts["relationships"]["captures"]
    )
    actual_caps = sorted(
        _capture_signature(cap)
        for cap in calc["relationships"]["captures"]
    )
    _compare(diffs, "relationships.captures", expected_caps, actual_caps)

    # уникальность комбинации digit + line_cells + archetype
    combos = [
        (cap["digit"], cap["line_cells"], cap["archetype"])
        for cap in calc["relationships"]["captures"]
    ]
    duplicates = sorted({c for c in combos if combos.count(c) > 1})
    _compare(diffs, "relationships.captures.unique_combos", [], duplicates)

    # --- relationships.transitions (по содержимому и направлению) ---
    expected_tr = sorted(
        _transition_signature(t) for t in facts["transitions"]
    )
    actual_tr = sorted(
        _transition_signature(t) for t in calc["relationships"]["transitions"]
    )
    _compare(diffs, "relationships.transitions", expected_tr, actual_tr)

    # --- отсутствие повествовательных ключей ---
    _compare(diffs, "forbidden_keys", [], _find_forbidden(calc))

    return diffs


def _build_sample(day: int, month: int, year: int):
    matrix = build_matrix(day, month, year)
    lines = interpret_lines(matrix)
    digits = interpret_digits(matrix)
    wn = working_numbers(day, month, year)
    return matrix, lines, digits, wn


def _self_tests() -> list:
    """Встроенные тесты: temporal=None и независимость от мутации входов."""
    diffs = []
    matrix, lines, digits, wn = _build_sample(14, 2, 1991)
    current_year = date.today().year

    # 1) Нет временных показателей -> temporal: None, без исключений
    try:
        calc = build_calculation_data(None, matrix, lines, digits, wn, None)
        _compare(
            diffs, "selftest.temporal_none",
            None, calc["indicators"]["temporal"],
        )
    except Exception as error:  # noqa: BLE001 - тест должен перехватить любую ошибку
        diffs.append((
            "selftest.temporal_none",
            "без исключения",
            f"{type(error).__name__}: {error}",
        ))

    # 2) Независимость от последующей мутации входных структур
    matrix, lines, digits, wn = _build_sample(14, 2, 1991)
    calc = build_calculation_data(
        date(1991, 2, 14), matrix, lines, digits, wn, current_year,
    )
    snapshot = copy.deepcopy(calc)
    matrix["1"] = matrix.get("1", 0) + 10
    for line in lines:
        line["captured_digits"].append("9")
        line["captured_digits_filled"].append("9")
        line["filled"] = 99
        line["total"] = 99
        line["overloaded"] = not line["overloaded"]
    for digit in digits:
        digit["count"] = 42
        digit["text"] = "изменено"
    wn.append(999)
    _compare(diffs, "selftest.independence", snapshot, calc)

    return diffs


def _run_date(day: int, month: int, year: int, current_year: int) -> tuple:
    """Собирает ``calc``/``facts`` для одной даты и возвращает (iso, расхождения)."""
    birthdate = date(year, month, day)
    matrix = build_matrix(day, month, year)
    lines = interpret_lines(matrix)
    digits = interpret_digits(matrix)
    wn = working_numbers(day, month, year)

    facts = build_facts(
        matrix,
        lines,
        digits,
        birthdate=birthdate,
        current_year=current_year,
    )
    calc = build_calculation_data(
        birthdate, matrix, lines, digits, wn, current_year,
    )

    diffs = _collect_diffs(
        calc, facts, matrix, lines, digits, wn, birthdate,
    )
    diffs += check_against_expected(calc, birthdate.isoformat())
    return birthdate.isoformat(), diffs


def _print_result(label: str, diffs: list) -> None:
    if diffs:
        print(f"FAIL: {label}")
        for field, expected, actual in diffs:
            print(f"  - {field}: ожидалось {expected!r}, получено {actual!r}")
    else:
        print(f"OK: {label}")


def main() -> int:
    args = _parse_args()
    current_year = date.today().year

    if args.day is None and args.month is None and args.year is None:
        # Без аргументов — прогон по всем датам из EXPECTED
        targets = [date.fromisoformat(iso) for iso in EXPECTED]
    else:
        day = args.day if args.day is not None else DEFAULT_DAY
        month = args.month if args.month is not None else DEFAULT_MONTH
        year = args.year if args.year is not None else DEFAULT_YEAR
        targets = [date(year, month, day)]

    failures = 0

    for bd in targets:
        label, diffs = _run_date(bd.day, bd.month, bd.year, current_year)
        _print_result(label, diffs)
        if diffs:
            failures += 1

    # Встроенные тесты выполняются один раз (не на каждую дату)
    self_diffs = _self_tests()
    _print_result(
        "self-tests (temporal=None и независимость от мутации)", self_diffs,
    )
    if self_diffs:
        failures += 1

    if failures:
        print(f"ИТОГ: FAIL (провалено проверок: {failures})")
        return 1

    print(f"ИТОГ: OK (проверено дат: {len(targets)}, self-tests: пройдены)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
