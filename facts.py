import json
from pathlib import Path

_CAPTURES = json.loads(
    Path(__file__).with_name("captures.json").read_text(encoding="utf-8")
)
_TRANSITIONS = json.loads(
    Path(__file__).with_name("transitions.json").read_text(encoding="utf-8")
)

_ARCH_BY_LINE = {}
for _arch, _data in _CAPTURES["archetypes"].items():
    for _line in _data["lines"]:
        _ARCH_BY_LINE[_line] = _arch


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
def build_facts(matrix: dict[str, int], lines: list[dict], digits: list[dict]) -> dict:
    # карта: цифра -> список перегруженных линий (только для непустых цифр)
    captured_by = {}
    for line in lines:
        if line["overloaded"]:
            for dgt in line["captured_digits"]:
                if matrix[dgt] > 0:
                    captured_by.setdefault(dgt, []).append(line)

    digit_facts = {}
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
            archetypes = []
            capture_texts = []
            for line in captured_by[dgt]:
                arch = _ARCH_BY_LINE.get(line["cells"])
                if arch and arch not in archetypes:
                    archetypes.append(arch)
                    cap = _CAPTURES["captures"][dgt][arch]
                    capture_texts.append({
                        "archetype": arch,
                        "line": line["name"],
                        "short": cap["short"],
                        "full": cap["full"],
                    })
            fact["captured_by"] = [l["name"] for l in captured_by[dgt]]
            fact["captures"] = capture_texts
        digit_facts[dgt] = fact

    line_facts = {}
    for line in lines:
        line_facts[line["cells"]] = {
            "name": line["name"],
            "filled": line["filled"],
            "total": line["total"],
            "overloaded": line["overloaded"],
            "level": _line_level(line["filled"], line["overloaded"]),
            "thesis": line["text"].split(".")[0].strip().lower(),
            "captures": line["captured_digits"] if line["overloaded"] else [],
        }

    planes = [
        {"key": "mental", "title": "Ментальная плоскость", "cells": "147"},
        {"key": "emotional", "title": "Эмоциональная плоскость", "cells": "258"},
        {"key": "physical", "title": "Физическая плоскость", "cells": "369"},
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

    return {
        "digits": digit_facts,
        "lines": line_facts,
        "planes": plane_facts,
        "transitions": build_transitions(matrix),
    }