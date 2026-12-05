import json
from pathlib import Path

_INTERP = json.loads(
    Path(__file__).with_name("interpretations.json").read_text(encoding="utf-8")
)


def working_numbers(day: int, month: int, year: int) -> list[int]:
    digits = [int(c) for c in f"{day:02d}{month:02d}{year:04d}"]
    w1 = sum(digits)
    w2 = sum(int(c) for c in str(w1))
    if year >= 2000:
        w3 = w1 + 19
    else:
        w3 = w1 - 2 * int(str(day)[0])
    w4 = sum(int(c) for c in str(w3))
    return [w1, w2, w3, w4]
def birth_day_number(day: int) -> dict:
    """Число дня рождения: исходное значение и цифровое сведение."""
    if not 1 <= day <= 31:
        raise ValueError("День рождения должен быть от 1 до 31")

    reduced = day

    while reduced > 9:
        reduced = sum(int(c) for c in str(reduced))

    return {
        "original": day,
        "reduced": reduced,
    }

def interpret_birth_day(day: int) -> dict:
    """Интерпретация дня рождения: составное число и базовый архетип."""
    number = birth_day_number(day)

    original = number["original"]
    reduced = number["reduced"]

    base = _INTERP["birth_day"]["base"][str(reduced)]

    compound = None
    if original > 9:
        compound = _INTERP["birth_day"]["compound"][str(original)]

    return {
        "original": original,
        "reduced": reduced,
        "notation": f"{original}/{reduced}",
        "base": base,
        "compound": compound,
    }

def build_matrix(day: int, month: int, year: int) -> dict[str, int]:
    all_digits = [int(c) for c in f"{day:02d}{month:02d}{year:04d}"]
    for n in working_numbers(day, month, year):
        all_digits += [int(c) for c in str(n)]
    return {str(d): all_digits.count(d) for d in range(1, 10)}


def _digit_level(count: int, levels: dict) -> str:
    if count >= 4:
        return levels.get("4+", levels.get("3", ""))
    return levels.get(str(count), "")



def interpret_digits(matrix):
    result = []
    for d in "123456789":
        entry = _INTERP["digits"][d]
        count = matrix[d]
        result.append({
            "digit": d,
            "name": entry["name"],
            "count": count,
            "text": _digit_level(count, entry["levels"]),
            "symbol_title": entry["symbol_title"],
            "symbol_text": entry["symbol_text"],
        })
    return result



def interpret_lines(matrix: dict[str, int]) -> list[dict]:
    result = []
    for cells, entry in _INTERP["lines"].items():
        filled = sum(1 for c in cells if matrix[c] > 0)
        total = sum(matrix[c] for c in cells)
        overloaded = total >= 6
        if overloaded:
            key = "overload"
        else:
            key = "3+" if filled >= 3 else str(filled)
        result.append({
            "cells": cells,
            "name": entry["name"],
            "filled": filled,
            "total": total,
            "overloaded": overloaded,
            "captured_digits": list(cells) if overloaded else [],
            "captured_digits_filled": [c for c in cells if matrix[c] > 0] if overloaded else [],
            "text": entry["levels"].get(key, ""),
            "symbol_title": entry["symbol_title"],
            "symbol_text": entry["symbol_text"],
        })
    return result
def personal_year(birthdate, current_year: int) -> int:
    """Персональный год: день + месяц + текущий год, свёрнутые до 1–9."""
    total = (
        sum(int(c) for c in str(birthdate.day))
        + sum(int(c) for c in str(birthdate.month))
        + sum(int(c) for c in str(current_year))
    )
    while total > 9:
        total = sum(int(c) for c in str(total))
    return total    