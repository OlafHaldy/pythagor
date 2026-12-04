import json
from pathlib import Path

_CAPTURES = json.loads(
    Path(__file__).with_name("captures.json").read_text(encoding="utf-8")
)
_TRANSITIONS = json.loads(
    Path(__file__).with_name("transitions.json").read_text(encoding="utf-8")
)
_NARR = json.loads(
    Path(__file__).with_name("narrative.json").read_text(encoding="utf-8")
)

_ARCH_BY_LINE = {}
for _arch, _data in _CAPTURES["archetypes"].items():
    for _line in _data["lines"]:
        _ARCH_BY_LINE[_line] = _arch

_LINE_TYPE = {
    "147": "человек-цель",
    "258": "человек-семья",
    "369": "человек-стабильность",
    "123": "человек-самооценка",
    "456": "человек-быт",
    "789": "человек-талант",
    "159": "человек-знание",
    "357": "человек-темперамент",
}

_ARCH_TYPE = {
    "action": "действия",
    "connection": "связи",
    "stability": "устойчивости",
    "intensity": "накала",
}

_DIGIT_PRIORITY = "129754836"


def _digit_level(count: int) -> str:
    if count == 0:
        return "zone"
    if count == 1:
        return "weak"
    if count == 2:
        return "balanced"
    if count == 3:
        return "strong"
    return "overload"


def _line_level(filled: int, overloaded: bool) -> str:
    if overloaded:
        return "overload"
    if filled == 0:
        return "zone"
    if filled == 1:
        return "weak"
    if filled == 2:
        return "balanced"
    return "strong"


def _plane_level(total: int, filled: int) -> str:
    if total == 0:
        return "zone"
    if total >= 6:
        return "overload"
    if filled == 3:
        return "balanced"
    return "partial"


def build_transitions(matrix: dict[str, int]) -> list[dict]:
    result = []
    for pair in _TRANSITIONS["pairs"]:
        src, dst = pair["from"], pair["to"]
        if matrix[src] >= 3 and matrix[dst] <= 1:
            result.append({
                "from": src,
                "to": dst,
                "text": pair["text"],
                "short": pair["short"],
            })
    return result


def _build_dominant(matrix, lines, plane_facts):
    lead_line = max(lines, key=lambda l: (l["total"], l["filled"]))
    arch = _ARCH_BY_LINE.get(lead_line["cells"], "")
    lead_digit = max(
        "123456789",
        key=lambda d: (matrix[d], -_DIGIT_PRIORITY.index(d)),
    )
    lead_plane_key, lead_plane = max(
        plane_facts.items(), key=lambda kv: kv[1]["total"]
    )
    return {
        "line": {
            "cells": lead_line["cells"],
            "name": lead_line["name"],
            "type": _LINE_TYPE.get(lead_line["cells"], "человек"),
            "arch": arch,
            "arch_name": _ARCH_TYPE.get(arch, ""),
            "overloaded": lead_line["overloaded"],
            "total": lead_line["total"],
        },
        "digit": {
            "digit": lead_digit,
            "count": matrix[lead_digit],
        },
        "plane": {
            "key": lead_plane_key,
            "title": lead_plane["title"],
            "level": lead_plane["level"],
        },
    }


def _build_conflicts(matrix, lines, plane_facts):
    by_line = {}  # cells -> conflict dict

    # Правило 1 + 2: объединяем по линии
    for line in lines:
        cells = line["cells"]
        strong = [c for c in cells if matrix[c] >= 3]
        weak = [c for c in cells if matrix[c] <= 1]
        empty = [c for c in cells if matrix[c] == 0]
        overloaded = line["overloaded"]

        if not (strong and weak):
            continue

        # вес: сумма сильных * количество слабых (+ бонус за перегруз)
        weight = sum(matrix[c] for c in strong) * len(weak)
        if overloaded:
            weight += 2

        by_line[cells] = {
            "line": line["name"],
            "cells": cells,
            "strong": strong,
            "weak": weak,
            "empty": empty,
            "overloaded": overloaded,
            "weight": weight,
        }

    # Правило 3: перегруженная плоскость ↔ пустая линия
    plane_lines = {
        "mental": ["147", "123", "159"],
        "emotional": ["258", "357"],
        "physical": ["369", "456", "789"],
    }
    line_map = {l["cells"]: l for l in lines}
    for key, pf in plane_facts.items():
        if pf["level"] != "overload":
            continue
        for cells in plane_lines.get(key, []):
            line = line_map.get(cells)
            if line and line["filled"] == 0:
                # вес ниже, чем у line-конфликтов, но выше нуля
                by_line.setdefault(cells, {
                    "line": line["name"],
                    "cells": cells,
                    "strong": [],
                    "weak": [],
                    "empty": [],
                    "overloaded": False,
                    "weight": 0,
                    "plane": pf["title"],
                })

    # сортировка по весу (убывание), стабильная по порядку линий
    result = sorted(by_line.values(), key=lambda c: -c["weight"])
    return result

def _build_karma(matrix, lines, digits):
    digit_lessons = []
    for d in digits:
        dgt = d["digit"]
        if matrix[dgt] == 0:
            digit_lessons.append({
                "digit": dgt,
                "name": d["name"],
                "text": _NARR["karma"]["digits"][dgt],
            })

    line_lessons = []
    for line in lines:
        if line["filled"] == 0:
            line_lessons.append({
                "cells": line["cells"],
                "name": line["name"],
                "text": _NARR["karma"]["lines"][line["cells"]],
            })

    return {
        "digits": digit_lessons,
        "lines": line_lessons,
    }

def _build_temporal(birthdate, current_year: int):
    from numerology import personal_year

    year_num = personal_year(birthdate, current_year)
    year_data = _NARR["temporal"]["years"][str(year_num)]
    return {
        "year": current_year,
        "personal_year": year_num,
        "theme": year_data["theme"],
        "text": year_data["text"],
    }
def _build_luoshu(matrix):
    luoshu_planes = {
        "intellect": {"name": "Интеллект", "cells": "438"},
        "will": {"name": "Воля", "cells": "951"},
        "instinct": {"name": "Инстинкт", "cells": "276"},
        "golden": {"name": "Золотая плоскость", "cells": "456"},
        "silver": {"name": "Серебряная плоскость", "cells": "258"},
    }
    result = {}
    for key, p in luoshu_planes.items():
        cells = p["cells"]
        total = sum(matrix[c] for c in cells)
        filled = sum(1 for c in cells if matrix[c] > 0)
        if filled == 3:
            level = "complete"
        elif filled == 0:
            level = "empty"
        else:
            level = "partial"
        result[key] = {
            "name": p["name"],
            "cells": cells,
            "total": total,
            "filled": filled,
            "level": level,
        }
    return result

def build_facts(
    matrix: dict[str, int],
    lines: list[dict],
    digits: list[dict],
    birthdate=None,
    current_year: int | None = None,
) -> dict:
    captured_by = {}

    for line in lines:
        if line["overloaded"]:
            for dgt in line["captured_digits_filled"]:
                if matrix[dgt] > 0:
                    captured_by.setdefault(dgt, []).append(line)

    digit_facts = {}
    capture_relationships = []

    for d in digits:
        dgt = d["digit"]
        count = d["count"]

        fact = {
            "name": d["name"],
            "count": count,
            "level": _digit_level(count),
            "thesis": d["text"].split(".")[0].strip().lower(),
        }

        if dgt in captured_by:
            capture_texts = []

            for line in captured_by[dgt]:
                arch = _ARCH_BY_LINE.get(line["cells"])

                if not arch:
                    continue

                cap = _CAPTURES["captures"][dgt][arch]

                capture = {
                    "digit": dgt,
                    "line_cells": line["cells"],
                    "line": line["name"],
                    "archetype": arch,
                    "short": cap["short"],
                    "full": cap["full"],
                }

                capture_texts.append(capture)
                capture_relationships.append(capture)

            fact["captured_by"] = [
                line["name"] for line in captured_by[dgt]
            ]
            fact["captures"] = capture_texts

        digit_facts[dgt] = fact

    line_facts = {}

    for line in lines:
        line_facts[line["cells"]] = {
            "name": line["name"],
            "filled": line["filled"],
            "total": line["total"],
            "overloaded": line["overloaded"],
            "level": _line_level(
                line["filled"],
                line["overloaded"],
            ),
            "thesis": line["text"].split(".")[0].strip().lower(),
            "captures": (
                line["captured_digits_filled"]
                if line["overloaded"] else []
            ),
        }

    planes = [
        {
            "key": "mental",
            "title": "Ментальная плоскость",
            "cells": "147",
        },
        {
            "key": "emotional",
            "title": "Эмоциональная плоскость",
            "cells": "258",
        },
        {
            "key": "physical",
            "title": "Физическая плоскость",
            "cells": "369",
        },
    ]

    plane_facts = {}

    for p in planes:
        total = sum(matrix[c] for c in p["cells"])
        filled = sum(1 for c in p["cells"] if matrix[c] > 0)

        plane_facts[p["key"]] = {
            "title": p["title"],
            "total": total,
            "filled": filled,
            "level": _plane_level(total, filled),
        }

    transitions = build_transitions(matrix)

    relationships = {
        "captures": capture_relationships,
        "transitions": transitions,
    }

    return {
        "digits": digit_facts,
        "lines": line_facts,
        "planes": plane_facts,
        "transitions": transitions,
        "relationships": relationships,
        "dominant": _build_dominant(
            matrix, lines, plane_facts
        ),
        "conflicts": _build_conflicts(
            matrix, lines, plane_facts
        ),
        "karma": _build_karma(matrix, lines, digits),
        "temporal": (
            _build_temporal(birthdate, current_year)
            if birthdate and current_year else None
        ),
        "luoshu": _build_luoshu(matrix),
    }
