import json
from pathlib import Path

_NARR = json.loads(
    Path(__file__).with_name("narrative.json").read_text(encoding="utf-8")
)

PLANES = [
    {"title": "Ментальная плоскость (верхняя строка)", "cells": "147"},
    {"title": "Эмоциональная плоскость (средняя строка)", "cells": "258"},
    {"title": "Физическая плоскость (нижняя строка)", "cells": "369"},
]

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


def _genitive_by_key(key: str) -> str:
    """Родительный падеж для названий плоскостей по ключу."""
    return {
        "mental": "ментальной плоскости",
        "emotional": "эмоциональной плоскости",
        "physical": "физической плоскости",
    }.get(key, "плоскости")


def _join_sentences(parts: list[str]) -> str:
    """Склеивает непустые части через ';', ставит заглавную и точку."""
    clean = [p.strip() for p in parts if p and p.strip()]
    if not clean:
        return ""
    text = "; ".join(clean)
    return text[0].upper() + text[1:] + "."


def build_planes(matrix: dict[str, int]) -> list[dict]:
    return [
        {"title": p["title"], "text": _plane_text(p["cells"], matrix)}
        for p in PLANES
    ]


def build_transitions_block(facts: dict) -> dict | None:
    tr = facts.get("transitions", [])
    if not tr:
        return None
    text = _join_sentences([t.get("short", "") for t in tr])
    if not text:
        return None
    return {"title": "Переходы", "text": text}


def build_narrative(matrix: dict[str, int], lines: list[dict], facts: dict) -> list[dict]:
    line_map = {l["cells"]: l for l in lines}
    blocks = []

    for theme in THEMES:
        parts = []

        for d in theme["digits"]:
            c = matrix[d]
            fact = facts["digits"][d]

            if "captures" in fact:
                # все capture-описания (у одной цифры может быть несколько линий)
                for cap in fact["captures"]:
                    parts.append(cap["short"])
            elif c == 0 or c >= 2:
                parts.append(_digit_short(d, c))

        for cells in theme["lines"]:
            line = line_map[cells]
            f, o = line["filled"], line["overloaded"]

            if o or f == 0 or f >= 2:
                parts.append(_line_short(cells, f, o))

        if not parts:
            for d in theme["digits"]:
                parts.append(_digit_short(d, matrix[d]))

        text = _join_sentences(parts)
        if not text:
            continue  # тема не даёт осмысленного текста — пропускаем
        blocks.append({"title": theme["title"], "text": text})

    return blocks


def build_portrait(facts: dict) -> dict | None:
    d = facts.get("dominant")
    if not d:
        return None

    line = d["line"]
    digit = d["digit"]
    plane = d["plane"]

    # 1. Доминанта
    parts = [f"Это {line['type']}"]
    if line["arch_name"]:
        parts[0] += f" (линия {line['arch_name']}, «{line['name']}»)"
    parts[0] += "."

    # 2. Ведущая цифра
    parts.append(
        f"Ведущая цифра — {digit['digit']} "
        f"({facts['digits'][digit['digit']]['name']}), в количестве {digit['count']}."
    )

    # 3. Перегруз / зона
    if line["overloaded"]:
        parts.append(
            f"Линия «{line['name']}» перегружена — человек вкладывает в неё больше, "
            f"чем требуется, и рискует износом."
        )
    elif line["total"] <= 2:
        parts.append(
            f"Линия «{line['name']}» в зоне развития — опора формируется через опыт."
        )

    # 4. Плоскость
    if plane["level"] == "overload":
        parts.append(
            f"На фоне перегруженной {_genitive_by_key(plane['key'])} — "
            f"ресурс уходит в одну сферу, остальные ждут."
        )
    elif plane["level"] == "zone":
        parts.append(
            f"{plane['title']} пуста — эта сфера требует сознательного внимания."
        )

    # 5. Следствие
    parts.append(
        "Сила — в способности держать направление; задача — "
        "направить её в русло, а не тратить на всё сразу."
    )

    return {"title": "Портрет", "text": " ".join(parts)}


def build_conflicts_block(facts: dict) -> dict | None:
    conflicts = facts.get("conflicts", [])
    if not conflicts:
        return None

    blocks = []
    for c in conflicts:
        line = c["line"]
        strong = c.get("strong", [])
        weak = c.get("weak", [])
        empty = c.get("empty", [])
        overloaded = c.get("overloaded", False)

        if strong and weak:
            text = (
                f"Сильные цифры ({', '.join(strong)}) тянут линию «{line}», "
                f"но слабые ({', '.join(weak)}) не дают опоры — "
                f"сила уходит в перекос."
            )
            if overloaded and empty:
                text += (
                    f" При этом линия перегружена, а цифра "
                    f"{', '.join(empty)} пуста — линия держится на сильных, "
                    f"третья остаётся зоной развития."
                )
            elif overloaded:
                text += " Линия перегружена — работает на пределе."
        elif "plane" in c:
            text = (
                f"{c['plane']} перегружена, а линия «{line}» пуста — "
                f"плоскость давит на линию, которая не готова её держать."
            )
        else:
            continue

        blocks.append({"title": line, "text": text})

    if not blocks:
        return None

    return {
        "top": blocks[:3],
        "rest": blocks[3:] if len(blocks) > 3 else [],
    }
def build_karma_block(facts: dict) -> dict | None:
    karma = facts.get("karma", {})
    digits = karma.get("digits", [])
    lines = karma.get("lines", [])

    if not digits and not lines:
        return None

    return {
        "title": "Кармические уроки",
        "digits": digits,
        "lines": lines,
    }
def build_scenarios_block(facts: dict) -> dict | None:
    scenarios = _NARR.get("scenarios", {})
    lines_scenarios = scenarios.get("lines", {})
    digits_scenarios = scenarios.get("digits", {})

    blocks = []

    # 1. Сценарии линий (overload / zone)
    for cells, line in facts.get("lines", {}).items():
        level = line["level"]
        if level not in ("overload", "zone"):
            continue
        text = lines_scenarios.get(cells, {}).get(level)
        if not text:
            continue
        blocks.append({"title": line["name"], "text": text})

    # 2. Сценарии перегруженных цифр (count >= 4)
    for dgt, fact in facts.get("digits", {}).items():
        if fact["count"] >= 4:
            text = digits_scenarios.get(dgt)
            if text:
                blocks.append({
                    "title": f"{dgt} — {fact['name']} (перегруз)",
                    "text": text,
                })

    if not blocks:
        return None
    return {"title": "Сценарии", "blocks": blocks}
def build_temporal_block(facts: dict) -> dict | None:
    temporal = facts.get("temporal")
    if not temporal:
        return None
    return {
        "title": "Текущий год",
        "text": (
            f"{temporal['year']} год — персональный год {temporal['personal_year']} "
            f"({temporal['theme'].lower()}). {temporal['text']}"
        ),
    }
def build_recommendations_block(facts: dict) -> dict | None:
    recs = _NARR.get("recommendations", {})
    lines_recs = recs.get("lines", {})
    digits_recs = recs.get("digits", {})

    blocks = []

    # 1. Перегруженные линии (overload) — приоритет
    for cells, line in facts.get("lines", {}).items():
        if line["level"] == "overload":
            text = lines_recs.get(cells, {}).get("overload")
            if text:
                blocks.append({"title": f"{line['name']} (перегруз)", "text": text})

    # 2. Пустые линии (zone)
    for cells, line in facts.get("lines", {}).items():
        if line["level"] == "zone":
            text = lines_recs.get(cells, {}).get("zone")
            if text:
                blocks.append({"title": f"{line['name']} (зона)", "text": text})

    # 3. Кармические цифры (count=0)
    karma = facts.get("karma", {})
    for k in karma.get("digits", []):
        text = digits_recs.get(k["digit"])
        if text:
            blocks.append({"title": f"{k['digit']} — {k['name']}", "text": text})

    if not blocks:
        return None

    # Ограничение: не больше 5 советов
    blocks = blocks[:5]

    return {"title": "Рекомендации", "blocks": blocks}
def build_luoshu_block(facts: dict) -> dict | None:
    luoshu = facts.get("luoshu", {})
    if not luoshu:
        return None

    narr = _NARR.get("luoshu", {}).get("planes", {})
    blocks = []
    for key, p in luoshu.items():
        text = narr.get(key, {}).get(p["level"])
        if not text:
            continue
        blocks.append({"title": p["name"], "text": text})

    if not blocks:
        return None
    return {"title": "Дополнительные плоскости", "blocks": blocks}