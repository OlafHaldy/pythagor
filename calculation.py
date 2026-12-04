"""Единый расчётный объект ``calculation_data``.

Собирает объект строго по структуре из ``docs/SPEC_calculation_data.md`` (раздел 2).
Содержит только значения, классификации и ссылки на смысловые источники
(``interpretation_ref``), без готовых повествовательных текстов
(``thesis`` / ``short`` / ``full`` / ``text``).

Данные берутся из существующих функций ``numerology.py`` и ``facts.py``;
эти модули не изменяются.
"""

import facts

SCHEMA_VERSION = "1.0"
SYSTEM = "pythagor"
CALCULATION_VERSION = "3.1"


def _interpretation_ref_capture(digit: str, archetype: str) -> str:
    # Правило из SPEC (раздел 2, пример): captures.<digit>.<archetype>
    return f"captures.{digit}.{archetype}"


def _interpretation_ref_transition(src: str, dst: str) -> str:
    # Правило из SPEC (раздел 2, пример): transitions.<from>_to_<to>
    return f"transitions.{src}_to_{dst}"


def _build_captures(facts_data: dict) -> list[dict]:
    captures = []
    for cap in facts_data.get("relationships", {}).get("captures", []):
        captures.append({
            "digit": cap["digit"],
            "line_cells": cap["line_cells"],
            "archetype": cap["archetype"],
            "interpretation_ref": _interpretation_ref_capture(
                cap["digit"], cap["archetype"]
            ),
        })
    return captures


def _build_transitions(facts_data: dict) -> list[dict]:
    transitions = []
    for tr in facts_data.get("relationships", {}).get("transitions", []):
        transitions.append({
            "from": tr["from"],
            "to": tr["to"],
            "interpretation_ref": _interpretation_ref_transition(
                tr["from"], tr["to"]
            ),
        })
    return transitions


def build_calculation_data(
    birthdate,
    matrix,
    lines,
    digits,
    working_numbers,
    current_year,
) -> dict:
    """Собирает единый расчётный объект ``calculation_data``.

    :param birthdate: дата рождения (``datetime.date`` или строка ISO)
    :param matrix: словарь цифр матрицы ``{"1": int, ..., "9": int}``
    :param lines: результат ``numerology.interpret_lines(matrix)``
    :param digits: результат ``numerology.interpret_digits(matrix)``
    :param working_numbers: список из четырёх рабочих чисел
    :param current_year: текущий год для персонального года
    """
    facts_data = facts.build_facts(
        matrix,
        lines,
        digits,
        birthdate=birthdate,
        current_year=current_year,
    )

    lines_by_cells = {line["cells"]: line for line in lines}
    temporal = facts_data["temporal"]

    if hasattr(birthdate, "isoformat"):
        birthdate_str = birthdate.isoformat()
    else:
        birthdate_str = str(birthdate)

    return {
        "schema_version": SCHEMA_VERSION,
        "meta": {
            "system": SYSTEM,
            "calculation_version": CALCULATION_VERSION,
        },
        "input": {
            "birthdate": birthdate_str,
            "working_numbers": list(working_numbers),
        },
        "matrix": {d: matrix[d] for d in "123456789"},
        "indicators": {
            "digits": {
                d: {
                    "count": facts_data["digits"][d]["count"],
                    "level": facts_data["digits"][d]["level"],
                }
                for d in "123456789"
            },
            "lines": {
                cells: {
                    "filled": facts_data["lines"][cells]["filled"],
                    "total": facts_data["lines"][cells]["total"],
                    "overloaded": facts_data["lines"][cells]["overloaded"],
                    "level": facts_data["lines"][cells]["level"],
                    # семантика captured_digits_filled: только реально
                    # присутствующие в матрице цифры линии (при перегрузке)
                    "captured_digits": list(
                        lines_by_cells[cells]["captured_digits_filled"]
                    ),
                }
                for cells in facts_data["lines"]
            },
            "planes": {
                key: {
                    "total": plane["total"],
                    "filled": plane["filled"],
                    "level": plane["level"],
                }
                for key, plane in facts_data["planes"].items()
            },
            "dominant": {
                "line": {
                    "cells": facts_data["dominant"]["line"]["cells"],
                    "type": facts_data["dominant"]["line"]["type"],
                    "arch": facts_data["dominant"]["line"]["arch"],
                    "overloaded": facts_data["dominant"]["line"]["overloaded"],
                    "total": facts_data["dominant"]["line"]["total"],
                },
                "digit": {
                    "digit": facts_data["dominant"]["digit"]["digit"],
                    "count": facts_data["dominant"]["digit"]["count"],
                },
                "plane": {
                    "key": facts_data["dominant"]["plane"]["key"],
                    "level": facts_data["dominant"]["plane"]["level"],
                },
            },
            "conflicts": [
                {
                    "line": conflict["line"],
                    "cells": conflict["cells"],
                    "strong": list(conflict["strong"]),
                    "weak": list(conflict["weak"]),
                    "empty": list(conflict["empty"]),
                    "overloaded": conflict["overloaded"],
                    "weight": conflict["weight"],
                    # правило «перегруженная плоскость ↔ пустая линия»
                    **({"plane": conflict["plane"]} if "plane" in conflict else {}),
                }
                for conflict in facts_data["conflicts"]
            ],
            "karma": {
                "digits": [k["digit"] for k in facts_data["karma"]["digits"]],
                "lines": [k["cells"] for k in facts_data["karma"]["lines"]],
                # Ссылки для резолва текстов karma. Самих текстов здесь нет
                # (SPEC v1.1): тексты живут в narrative.json.
                "karma_refs": {
                    "digits": {
                        k["digit"]: f"karma.digits.{k['digit']}"
                        for k in facts_data["karma"]["digits"]
                    },
                    "lines": {
                        k["cells"]: f"karma.lines.{k['cells']}"
                        for k in facts_data["karma"]["lines"]
                    },
                },
            },
            "temporal": (
                None
                if temporal is None
                else {
                    "current_year": temporal["year"],
                    "personal_year": temporal["personal_year"],
                    # Ссылка для резолва темы/текста года (без текстов).
                    "interpretation_ref": (
                        f"temporal.years.{temporal['personal_year']}"
                    ),
                }
            ),
            "luoshu": {
                "planes": {
                    key: {
                        "total": plane["total"],
                        "level": plane["level"],
                    }
                    for key, plane in facts_data["luoshu"].items()
                },
            },
        },
        "relationships": {
            "captures": _build_captures(facts_data),
            "transitions": _build_transitions(facts_data),
        },
    }
