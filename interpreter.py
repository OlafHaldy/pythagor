import json
from pathlib import Path

_NARR = json.loads(
    Path(__file__).with_name("narrative.json").read_text(encoding="utf-8")
)

THEMES = [
    {"title": "Воля и характер", "digits": ["1"], "lines": ["123"]},
    {"title": "Энергия и деятельность", "digits": ["2"], "lines": ["357"]},
    {"title": "Ум и знание", "digits": ["3", "5", "9"], "lines": ["159"]},
    {"title": "Практика и быт", "digits": ["4", "6"], "lines": ["456", "369"]},
    {"title": "Судьба и долг", "digits": ["7", "8"], "lines": ["147", "258"]},
]


def _digit_short(d: str, count: int) -> str:
    levels = _NARR["digits_short"][d]
    key = "4+" if count >= 4 else str(count)
    return levels.get(key, "")


def _line_short(cells: str, filled: int, overloaded: bool) -> str:
    levels = _NARR["lines_short"][cells]
    if overloaded:
        key = "overload"
    else:
        key = "3+" if filled >= 3 else str(filled)
    return levels.get(key, "")

PLANES = [
    {"title": "Ментальная плоскость (верхняя строка)", "cells": "147"},
    {"title": "Эмоциональная плоскость (средняя строка)", "cells": "258"},
    {"title": "Физическая плоскость (нижняя строка)", "cells": "369"},
]


def _plane_text(cells: str, matrix: dict[str, int]) -> str:
    total = sum(matrix[c] for c in cells)
    filled = sum(1 for c in cells if matrix[c] > 0)
    if total == 0:
        return "Плоскость пуста: качество не задано и формируется опытом."
    if total >= 6:
        return "Плоскость перегружена: работает на полную, требует русла и управления."
    if filled == 3:
        return "Плоскость работает ровно: все три ячейки заполнены без перегруза."
    return "Плоскость работает частично: не все ячейки заполнены, есть зоны развития."
def build_narrative(matrix: dict[str, int], lines: list[dict]) -> list[dict]:
    line_map = {l["cells"]: (l["filled"], l["overloaded"]) for l in lines}
    blocks = []
    for theme in THEMES:
        parts = []
        for d in theme["digits"]:
            c = matrix[d]
            if c == 0 or c >= 2:
                parts.append(_digit_short(d, c))
        for cells in theme["lines"]:
            f, o = line_map[cells]
            if o or f == 0 or f >= 2:
                parts.append(_line_short(cells, f, o))
      
        if not parts:
            for d in theme["digits"]:
                parts.append(_digit_short(d, matrix[d]))
        text = "; ".join(parts)
        text = text[0].upper() + text[1:] + "."
        blocks.append({"title": theme["title"], "text": text})
    return blocks
    PLANES = [
    {"title": "Ментальная плоскость (верхняя строка)", "cells": "147"},
    {"title": "Эмоциональная плоскость (средняя строка)", "cells": "258"},
    {"title": "Физическая плоскость (нижняя строка)", "cells": "369"},
]


def _plane_text(cells: str, matrix: dict[str, int]) -> str:
    total = sum(matrix[c] for c in cells)
    filled = sum(1 for c in cells if matrix[c] > 0)
    if total == 0:
        return "Плоскость пуста: качество не задано и формируется опытом."
    if total >= 6:
        return "Плоскость перегружена: работает на полную, требует русла и управления."
    if filled == 3:
        return "Плоскость работает ровно: все три ячейки заполнены без перегруза."
    return "Плоскость работает частично: не все ячейки заполнены, есть зоны развития."


def build_planes(matrix: dict[str, int]) -> list[dict]:
    return [
        {"title": p["title"], "text": _plane_text(p["cells"], matrix)}
        for p in PLANES
    ]