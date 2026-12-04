
from __future__ import annotations

from typing import Any

import resolver


# ============================================================
# Вспомогательные функции
# ============================================================

def _as_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list:
    return value if isinstance(value, list) else []


def _get_digit(facts: dict, digit: str) -> dict:
    return _as_dict(
        _as_dict(facts.get("digits")).get(str(digit))
    )


def _get_line(facts: dict, cells: str) -> dict:
    return _as_dict(
        _as_dict(facts.get("lines")).get(cells)
    )


def _digit_level(count: int) -> str:
    if count >= 4:
        return "4+"
    return str(count)


def _line_level(line: dict) -> str:
    if line.get("overloaded"):
        return "overload"

    filled = int(line.get("filled", 0))

    if filled >= 3:
        return "3+"

    return str(filled)


def _digits_without_captures(digits_data: dict) -> dict:
    """
    Убирает вложенные полные списки захватов из цифр.
    Исходные данные не изменяются.
    """

    result = {}

    for digit, value in _as_dict(digits_data).items():
        item = dict(_as_dict(value))
        item.pop("captures", None)
        result[digit] = item

    return result


# ============================================================
# Авторские трактовки
# ============================================================

def _select_digit_author(
    digit: str,
    fact: dict,
    author: dict,
) -> dict:

    item = _as_dict(
        _as_dict(author.get("digits")).get(str(digit))
    )

    if not item:
        return {}

    count = int(fact.get("count", 0))
    level = _digit_level(count)

    return {
        "digit": str(digit),
        "name": item.get("name", ""),
        "level": level,
        "text": _as_dict(item.get("levels")).get(level, ""),
        "symbol_title": item.get("symbol_title", ""),
        "symbol_text": item.get("symbol_text", ""),
    }


def _select_line_author(
    cells: str,
    fact: dict,
    author: dict,
) -> dict:

    item = _as_dict(
        _as_dict(author.get("lines")).get(cells)
    )

    if not item:
        return {}

    level = _line_level(fact)

    return {
        "cells": cells,
        "name": item.get("name", ""),
        "level": level,
        "text": _as_dict(item.get("levels")).get(level, ""),
        "symbol_title": item.get("symbol_title", ""),
        "symbol_text": item.get("symbol_text", ""),
    }


def _digits_data(facts: dict, digits: list[str]) -> dict:
    return {
        digit: _get_digit(facts, digit)
        for digit in digits
    }


def _lines_data(facts: dict, lines: list[str]) -> dict:
    return {
        cells: _get_line(facts, cells)
        for cells in lines
    }


def _author_digits(
    facts: dict,
    author: dict,
    digits: list[str],
) -> dict:

    result = {}

    for digit in digits:
        fact = _get_digit(facts, digit)

        interpretation = _select_digit_author(
            digit, fact, author
        )

        if interpretation:
            result[digit] = interpretation

    return result


def _author_lines(
    facts: dict,
    author: dict,
    lines: list[str],
) -> dict:

    result = {}

    for cells in lines:
        fact = _get_line(facts, cells)

        interpretation = _select_line_author(
            cells, fact, author
        )

        if interpretation:
            result[cells] = interpretation

    return result


# ============================================================
# Захваты и переходы
# ============================================================

def _get_captures(
    facts: dict,
    digits: list[str] | None = None,
) -> list[dict]:
    """
    Возвращает захваты без объединения одинаковых архетипов.
    Каждый захват остаётся отдельной записью.
    """

    relationships = _as_dict(facts.get("relationships"))
    captures = list(
        _as_list(relationships.get("captures"))
    )

    # Совместимость со старой структурой facts.
    if not captures:
        for digit, fact in _as_dict(facts.get("digits")).items():
            for capture in _as_list(fact.get("captures")):
                item = dict(capture)
                item.setdefault("digit", digit)
                captures.append(item)

    if digits is not None:
        allowed = {str(d) for d in digits}

        captures = [
            capture
            for capture in captures
            if str(_as_dict(capture).get("digit")) in allowed
        ]

    return captures


def _get_transitions(facts: dict) -> list[dict]:
    """Получает полный список рассчитанных переходов."""

    transitions = _as_list(facts.get("transitions"))

    if not transitions:
        relationships = _as_dict(facts.get("relationships"))
        transitions = _as_list(
            relationships.get("transitions")
        )

    return transitions


def _transition_source(transition: dict) -> str:
    return str(
        transition.get(
            "from",
            transition.get("source", "")
        )
    )


def _transition_target(transition: dict) -> str:
    return str(
        transition.get(
            "to",
            transition.get("target", "")
        )
    )


def _get_transitions_for_digits(
    facts: dict,
    digits: list[str],
) -> list[dict]:
    """
    Возвращает переходы, в которых выбранные цифры
    выступают источником или целью.
    """

    allowed = {str(d) for d in digits}

    return [
        transition
        for transition in _get_transitions(facts)
        if (
            _transition_source(transition) in allowed
            or _transition_target(transition) in allowed
        )
    ]


def _get_transitions_to_digits(
    facts: dict,
    digits: list[str],
) -> list[dict]:
    """
    Возвращает только переходы, направленные
    к указанным целевым цифрам.
    """

    allowed = {str(d) for d in digits}

    return [
        transition
        for transition in _get_transitions(facts)
        if _transition_target(transition) in allowed
    ]

def _prepare_captures(captures: list[dict]) -> list[dict]:
    """Разделяет расчётный факт захвата и его авторскую трактовку."""

    result = []

    for capture in captures:
        item = dict(_as_dict(capture))

        item["mechanism_type"] = "capture"
        item["interpretation_status"] = "authorial_interpretation"

        item["calculation"] = {
            "digit": str(item.get("digit", "")),
            "line_cells": str(item.get("line_cells", "")),
            "line": item.get("line", ""),
            "archetype": item.get("archetype", ""),
        }

        item["author_interpretation"] = {
            "short": item.get("short", ""),
            "full": item.get("full", ""),
        }

        result.append(item)

    return result


def _prepare_transitions(transitions: list[dict]) -> list[dict]:
    """Отделяет зарегистрированный переход от гипотезы его действия."""

    result = []

    for transition in transitions:
        item = dict(_as_dict(transition))

        source = _transition_source(item)
        target = _transition_target(item)

        item["mechanism_type"] = "compensation_transition"
        item["interpretation_status"] = "potential_mechanism"

        item["calculation"] = {
            "from": source,
            "to": target,
        }

        item["author_interpretation"] = {
            "short": item.get("short", ""),
            "full": item.get("text", ""),
        }

        result.append(item)

    return result
# ============================================================
# Создание главы
# ============================================================

def _chapter(
    key: str,
    title: str,
    purpose: str,
    data: dict,
    author: dict | None = None,
    depends_on: list[str] | None = None,
) -> dict:

    return {
        "key": key,
        "title": title,
        "purpose": purpose,
        "available": bool(data),
        "data": data,
        "author_interpretations": author or {},
        "depends_on": depends_on or [],
    }


# ============================================================
# Основная сборка смыслового паспорта
# ============================================================

def build_passport(
    data: dict,
    author_interpretations: dict,
) -> list[dict]:

    data = _as_dict(data)
    facts = _as_dict(data.get("facts"))
    author = _as_dict(author_interpretations)

    matrix = _as_dict(data.get("matrix"))

    common = {
        "birthdate": data.get("birthdate"),
        "working_numbers": data.get("working_numbers", []),
        "matrix": matrix,
    }

    digits_all = [str(n) for n in range(1, 10)]

    lines_all = [
        "147", "258", "369",
        "123", "456", "789",
        "159", "357",
    ]

    # Определяем отсутствующие цифры один раз.
    empty_digits = [
        digit
        for digit in digits_all
        if int(_get_digit(facts, digit).get("count", 0)) == 0
    ]

    # Определяем пустые линии.
    empty_lines = [
        cells
        for cells in lines_all
        if int(_get_line(facts, cells).get("filled", 0)) == 0
    ]

    chapters = []

    # --------------------------------------------------------
    # 1. Исходный строй личности
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="foundation",
        title="Исходный строй личности",
        purpose=(
            "Описать исходную конфигурацию матрицы, "
            "соотношение качеств и общую структуру."
        ),
        data={
            **common,
            "digits": _digits_data(facts, digits_all),
            "lines": _lines_data(facts, lines_all),
            "dominant": facts.get("dominant"),
            "planes": facts.get("planes"),
            "luoshu": facts.get("luoshu"),
        },
        author={
            "digits": _author_digits(
                facts, author, digits_all
            ),
            "lines": _author_lines(
                facts, author, lines_all
            ),
        },
    ))

    # --------------------------------------------------------
    # 2. Волевой склад
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="will",
        title="Волевой склад",
        purpose=(
            "Рассмотреть проявление воли и характера, "
            "их положение в общей структуре."
        ),
        data={
            "digits": _digits_without_captures(
                _digits_data(facts, ["1"])
            ),
            "lines": _lines_data(facts, ["147", "123"]),
            "captures": _get_captures(facts, ["1"]),
        },
        author={
            "digits": _author_digits(
                facts, author, ["1"]
            ),
            "lines": _author_lines(
                facts, author, ["147", "123"]
            ),
        },
    ))

    # --------------------------------------------------------
    # 3. Жизненная сила и темперамент
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="vitality",
        title="Жизненная сила и темперамент",
        purpose=(
            "Рассмотреть энергетический показатель, "
            "темперамент и соответствующие связи."
        ),
        data={
            "digits": _digits_without_captures(
                _digits_data(facts, ["2"])
            ),
            "lines": _lines_data(facts, ["357"]),
            "captures": _get_captures(facts, ["2"]),
            "transitions": _get_transitions_for_digits(
                facts, ["2"]
            ),
        },
        author={
            "digits": _author_digits(
                facts, author, ["2"]
            ),
            "lines": _author_lines(
                facts, author, ["357"]
            ),
        },
    ))

    # --------------------------------------------------------
    # 4. Интеллектуальный склад
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="intellect",
        title="Интеллектуальный склад",
        purpose=(
            "Рассмотреть интерес к знанию, логику, "
            "память и отношения между этими показателями."
        ),
        data={
            "digits": _digits_without_captures(
                _digits_data(facts, ["3", "5", "9"])
            ),
            "lines": _lines_data(facts, ["159"]),
            "captures": _get_captures(
                facts, ["3", "5", "9"]
            ),
            "transitions": _get_transitions_for_digits(
                facts, ["3", "5", "9"]
            ),
        },
        author={
            "digits": _author_digits(
                facts, author, ["3", "5", "9"]
            ),
            "lines": _author_lines(
                facts, author, ["159"]
            ),
        },
    ))

    # --------------------------------------------------------
    # 5. Отношение к людям и обязательствам
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="relations",
        title="Отношение к людям и обязательствам",
        purpose=(
            "Рассмотреть семейную линию, обязательства "
            "и связанные с ними показатели."
        ),
        data={
            "digits": _digits_without_captures(
                _digits_data(facts, ["8"])
            ),
            "lines": _lines_data(facts, ["258"]),
            "captures": _get_captures(facts, ["8"]),
            "transitions": _get_transitions_for_digits(
                facts, ["8"]
            ),
        },
        author={
            "digits": _author_digits(
                facts, author, ["8"]
            ),
            "lines": _author_lines(
                facts, author, ["258"]
            ),
        },
    ))

    # --------------------------------------------------------
    # 6. Практическое воплощение
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="practice",
        title="Практическое воплощение",
        purpose=(
            "Рассмотреть телесный ресурс, труд, "
            "практические навыки и их соотношение."
        ),
        data={
            "digits": _digits_without_captures(
                _digits_data(facts, ["4", "6"])
            ),
            "lines": _lines_data(
                facts, ["456", "369", "789"]
            ),
            "captures": _get_captures(facts, ["4", "6"]),
            "transitions": _get_transitions_for_digits(
                facts, ["4", "6"]
            ),
        },
        author={
            "digits": _author_digits(
                facts, author, ["4", "6"]
            ),
            "lines": _author_lines(
                facts, author, ["456", "369", "789"]
            ),
        },
    ))

    # --------------------------------------------------------
    # 7. Целеустремлённость и самооценка
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="direction",
        title="Целеустремлённость и самооценка",
        purpose=(
            "Рассмотреть направление усилий, "
            "самооценку и соответствующие линии."
        ),
        data={
            "digits": _digits_without_captures(
                _digits_data(facts, ["1", "7"])
            ),
            "lines": _lines_data(facts, ["147", "123"]),
            "captures": _get_captures(facts, ["1", "7"]),
            "transitions": _get_transitions_for_digits(
                facts, ["1", "7"]
            ),
        },
        author={
            "digits": _author_digits(
                facts, author, ["1", "7"]
            ),
            "lines": _author_lines(
                facts, author, ["147", "123"]
            ),
        },
    ))

    # --------------------------------------------------------
    # 8. Внутренние противоречия
    # --------------------------------------------------------

    overloaded_lines = {
        cells: line
        for cells, line in _as_dict(
            facts.get("lines")
        ).items()
        if line.get("overloaded")
    }

    chapters.append(_chapter(
        key="contradictions",
        title="Внутренние противоречия",
        purpose=(
            "Показать зафиксированные расчётом напряжения "
            "и несоответствия, не придумывая причинных связей."
        ),
        data={
            "conflicts": facts.get("conflicts", []),
            "overloaded_lines": overloaded_lines,
            "dominant": facts.get("dominant"),
            "planes": facts.get("planes"),
        },
    ))

# --------------------------------------------------------
    # 9. Захваты и компенсационные механизмы
    # --------------------------------------------------------

    all_captures = _prepare_captures(
        _get_captures(facts)
    )

    all_transitions = _prepare_transitions(
        _get_transitions(facts)
    )

    related_digit_set = set()

    for capture in all_captures:
        digit = str(capture.get("digit", ""))
        if digit in digits_all:
            related_digit_set.add(digit)

    for transition in all_transitions:
        source = _transition_source(transition)
        target = _transition_target(transition)

        if source in digits_all:
            related_digit_set.add(source)

        if target in digits_all:
            related_digit_set.add(target)

    related_digits = [
        digit
        for digit in digits_all
        if digit in related_digit_set
    ]

    chapters.append(_chapter(
        key="compensations",
        title="Захваты и компенсационные механизмы",
        purpose=(
            "Раздельно рассмотреть зарегистрированные захваты "
            "качеств и потенциальные компенсационные переходы. "
            "Не отождествлять эти механизмы."
        ),
        data={
            "digits": _digits_without_captures(
                _digits_data(facts, related_digits)
            ),
            "captures": all_captures,
            "transitions": all_transitions,
        },
        author={
            "digits": _author_digits(
                facts, author, related_digits
            ),
        },
    ))
    # --------------------------------------------------------
    # 10. Символические задачи развития
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="development",
        title="Символические задачи развития",
        purpose=(
            "Рассмотреть отсутствующие показатели, "
            "связанные с ними опоры и авторские "
            "символические задачи."
        ),
        data={
            "karma": facts.get("karma", {}),
            "empty_digits": empty_digits,
            "empty_lines": empty_lines,

            # Только переходы, направленные к отсутствующим
            # цифрам. Источник и цель сохраняются.
            "transitions_to_empty_digits": (
                _get_transitions_to_digits(
                    facts, empty_digits
                )
            ),

            # Захваты отсутствующих качеств, если они есть.
            "captures_of_empty_digits": (
                _get_captures(facts, empty_digits)
            ),
        },
        author={
            "digits": _author_digits(
                facts, author, empty_digits
            ),
        },
    ))

    # --------------------------------------------------------
    # 11. Временной срез
    # --------------------------------------------------------

    temporal = facts.get("temporal")

    chapters.append(_chapter(
        key="temporal",
        title="Временной срез",
        purpose=(
            "Рассмотреть временные показатели, "
            "если они рассчитаны."
        ),
        data={
            "temporal": temporal,
        } if temporal else {},
    ))

    # --------------------------------------------------------
    # 12. Целостный портрет
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="synthesis",
        title="Целостный портрет",
        purpose=(
            "Синтезировать содержание предыдущих глав "
            "в единый непротиворечивый портрет."
        ),
        data={},
        depends_on=[
            "foundation",
            "will",
            "vitality",
            "intellect",
            "relations",
            "practice",
            "direction",
            "contradictions",
            "compensations",
            "development",
            "temporal",
        ],
    ))

    return chapters


# ============================================================
# Параллельная сборка из единого расчётного объекта
# (calculation_data, SPEC v1.1).
# build_passport не изменяется и остаётся рабочим путём.
# ============================================================

def _get_digit_calc(calculation_data: dict, digit: str) -> dict:
    """Расчётная запись цифры из ``indicators.digits``."""

    digits = _as_dict(
        _as_dict(calculation_data.get("indicators")).get("digits")
    )

    return _as_dict(digits.get(str(digit)))


def _get_line_calc(calculation_data: dict, cells: str) -> dict:
    """Расчётная запись линии из ``indicators.lines``."""

    lines = _as_dict(
        _as_dict(calculation_data.get("indicators")).get("lines")
    )

    return _as_dict(lines.get(cells))


def _digits_data_calc(
    calculation_data: dict,
    digits: list[str],
) -> dict:
    return {
        digit: _get_digit_calc(calculation_data, digit)
        for digit in digits
    }


def _lines_data_calc(
    calculation_data: dict,
    lines: list[str],
) -> dict:
    return {
        cells: _get_line_calc(calculation_data, cells)
        for cells in lines
    }


def _author_digits_calc(
    calculation_data: dict,
    author: dict,
    digits: list[str],
) -> dict:

    result = {}

    for digit in digits:
        fact = _get_digit_calc(calculation_data, digit)

        interpretation = _select_digit_author(
            digit, fact, author
        )

        if interpretation:
            result[digit] = interpretation

    return result


def _author_lines_calc(
    calculation_data: dict,
    author: dict,
    lines: list[str],
) -> dict:

    result = {}

    for cells in lines:
        fact = _get_line_calc(calculation_data, cells)

        interpretation = _select_line_author(
            cells, fact, author
        )

        if interpretation:
            result[cells] = interpretation

    return result


def _prepare_captures_from_calc(
    captures: list[dict],
    author_interpretations: dict,
) -> list[dict]:
    """Собирает захваты из calculation_data, разрешая авторские тексты.

    ``line`` (имя линии) берётся из ``author_interpretations["lines"]``
    по ``line_cells``, так как SPEC не хранит имя линии в расчётном
    объекте. Тексты — через ``resolver.resolve_capture``.
    """

    author_lines = _as_dict(
        _as_dict(author_interpretations).get("lines")
    )

    result = []

    for capture in _as_list(captures):
        item = _as_dict(capture)

        line_cells = str(item.get("line_cells", ""))

        resolved = resolver.resolve_capture(
            item.get("interpretation_ref", "")
        )

        line = _as_dict(author_lines.get(line_cells)).get("name", "")

        result.append({
            "mechanism_type": "capture",
            "interpretation_status": "authorial_interpretation",
            "calculation": {
                "digit": str(item.get("digit", "")),
                "line_cells": line_cells,
                "line": line,
                "archetype": item.get("archetype", ""),
            },
            "author_interpretation": {
                "short": resolved.get("short", ""),
                "full": resolved.get("full", ""),
            },
        })

    return result


def _prepare_transitions_from_calc(
    transitions: list[dict],
) -> list[dict]:
    """Собирает переходы из calculation_data, разрешая авторские тексты.

    В ``transitions.json`` поле называется ``text``; оно кладётся
    в ``author_interpretation.full`` (как в ``_prepare_transitions``).
    """

    result = []

    for transition in _as_list(transitions):
        item = _as_dict(transition)

        resolved = resolver.resolve_transition(
            item.get("interpretation_ref", "")
        )

        result.append({
            "mechanism_type": "compensation_transition",
            "interpretation_status": "potential_mechanism",
            "calculation": {
                "from": str(item.get("from", "")),
                "to": str(item.get("to", "")),
            },
            "author_interpretation": {
                "short": resolved.get("short", ""),
                "full": resolved.get("text", ""),
            },
        })

    return result


def _capture_calc_digit(capture: dict) -> str:
    return str(
        _as_dict(_as_dict(capture).get("calculation")).get("digit", "")
    )


def _transition_calc_source(transition: dict) -> str:
    return str(
        _as_dict(_as_dict(transition).get("calculation")).get("from", "")
    )


def _transition_calc_target(transition: dict) -> str:
    return str(
        _as_dict(_as_dict(transition).get("calculation")).get("to", "")
    )


def _filter_captures_by_digits(
    captures: list[dict],
    digits: list[str],
) -> list[dict]:
    """Фильтрует уже подготовленные захваты по расчётной цифре."""

    allowed = {str(d) for d in digits}

    return [
        capture
        for capture in _as_list(captures)
        if _capture_calc_digit(capture) in allowed
    ]


def _filter_transitions_for_digits(
    transitions: list[dict],
    digits: list[str],
) -> list[dict]:
    """Переходы, где выбранные цифры — источник или цель."""

    allowed = {str(d) for d in digits}

    return [
        transition
        for transition in _as_list(transitions)
        if (
            _transition_calc_source(transition) in allowed
            or _transition_calc_target(transition) in allowed
        )
    ]


def _filter_transitions_to_digits(
    transitions: list[dict],
    digits: list[str],
) -> list[dict]:
    """Переходы, направленные к указанным целевым цифрам."""

    allowed = {str(d) for d in digits}

    return [
        transition
        for transition in _as_list(transitions)
        if _transition_calc_target(transition) in allowed
    ]


def _metadata_plane_titles(metadata: dict) -> dict:
    """``metadata.json`` -> ``{key: title}`` для плоскостей."""

    return {
        key: _as_dict(value).get("title", "")
        for key, value in _as_dict(
            _as_dict(metadata).get("planes")
        ).items()
    }


def _dominant_from_calc(
    calculation_data: dict,
    author: dict,
    metadata: dict,
):
    """Дополняет ``indicators.dominant`` именем линии, arch_name и title.

    Новый расчётный объект (SPEC v1.1) не хранит имя линии, arch_name и
    title плоскости. Имя линии берётся из ``author_interpretations``,
    arch_name и title — из ``metadata.json``.
    """

    dominant = _as_dict(
        _as_dict(calculation_data.get("indicators")).get("dominant")
    )

    if not dominant:
        return dominant

    author_lines = _as_dict(_as_dict(author).get("lines"))
    arch_names = _as_dict(_as_dict(metadata).get("arch_names"))
    plane_titles = _metadata_plane_titles(metadata)

    line = _as_dict(dominant.get("line"))
    new_line = dict(line)
    cells = str(line.get("cells", ""))

    if cells:
        new_line["name"] = _as_dict(
            author_lines.get(cells)
        ).get("name", "")

    new_line["arch_name"] = arch_names.get(line.get("arch", ""), "")

    plane = _as_dict(dominant.get("plane"))
    new_plane = dict(plane)
    new_plane["title"] = plane_titles.get(plane.get("key", ""), "")

    result = dict(dominant)
    result["line"] = new_line
    result["plane"] = new_plane
    return result


def _planes_from_calc(calculation_data: dict, metadata: dict) -> dict:
    """Дополняет ``indicators.planes`` заголовками из ``metadata.json``."""

    planes = _as_dict(
        _as_dict(calculation_data.get("indicators")).get("planes")
    )

    plane_titles = _metadata_plane_titles(metadata)

    result = {}

    for key, value in planes.items():
        item = dict(_as_dict(value))
        item["title"] = plane_titles.get(key, "")
        result[key] = item

    return result


def _karma_from_calc(calculation_data: dict, author: dict) -> dict:
    """Собирает ``karma`` в форме old: ``{digits, lines}``.

    Каждая запись — ``{digit|cells, name, text}``. Имя берётся из
    ``author_interpretations`` (в SPEC его нет), текст — через
    ``resolver.resolve_karma`` по ``karma_refs``.
    """

    karma = _as_dict(
        _as_dict(calculation_data.get("indicators")).get("karma")
    )
    refs = _as_dict(karma.get("karma_refs"))

    author_digits = _as_dict(_as_dict(author).get("digits"))
    author_lines = _as_dict(_as_dict(author).get("lines"))

    digits = []

    for digit in _as_list(karma.get("digits")):
        d = str(digit)
        ref = _as_dict(refs.get("digits")).get(d, f"karma.digits.{d}")
        digits.append({
            "digit": d,
            "name": _as_dict(author_digits.get(d)).get("name", ""),
            "text": resolver.resolve_karma(ref),
        })

    lines = []

    for cells in _as_list(karma.get("lines")):
        c = str(cells)
        ref = _as_dict(refs.get("lines")).get(c, f"karma.lines.{c}")
        lines.append({
            "cells": c,
            "name": _as_dict(author_lines.get(c)).get("name", ""),
            "text": resolver.resolve_karma(ref),
        })

    return {"digits": digits, "lines": lines}


def build_passport_from_calculation(
    calculation_data: dict,
    author_interpretations: dict,
) -> list[dict]:
    """Собирает главы паспорта из единого расчётного объекта.

    Параллельная ветка к ``build_passport``: расчёт берётся из
    ``calculation_data``, авторские тексты цифр/линий — из
    ``author_interpretations``, тексты захватов/переходов — через
    ``resolver``. ``build_passport`` не изменяется.
    """

    calculation = _as_dict(calculation_data)
    author = _as_dict(author_interpretations)
    metadata = resolver.load_metadata()

    indicators = _as_dict(calculation.get("indicators"))
    input_data = _as_dict(calculation.get("input"))
    relationships = _as_dict(calculation.get("relationships"))

    matrix = _as_dict(calculation.get("matrix"))

    common = {
        "birthdate": input_data.get("birthdate"),
        "working_numbers": input_data.get("working_numbers", []),
        "matrix": matrix,
    }

    digits_all = [str(n) for n in range(1, 10)]

    lines_all = [
        "147", "258", "369",
        "123", "456", "789",
        "159", "357",
    ]

    empty_digits = [
        digit
        for digit in digits_all
        if int(_get_digit_calc(calculation, digit).get("count", 0)) == 0
    ]

    empty_lines = [
        cells
        for cells in lines_all
        if int(_get_line_calc(calculation, cells).get("filled", 0)) == 0
    ]

    all_captures = _prepare_captures_from_calc(
        _as_list(relationships.get("captures")),
        author,
    )

    all_transitions = _prepare_transitions_from_calc(
        _as_list(relationships.get("transitions"))
    )

    chapters = []

    # --------------------------------------------------------
    # 1. Исходный строй личности
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="foundation",
        title="Исходный строй личности",
        purpose=(
            "Описать исходную конфигурацию матрицы, "
            "соотношение качеств и общую структуру."
        ),
        data={
            **common,
            "digits": _digits_data_calc(calculation, digits_all),
            "lines": _lines_data_calc(calculation, lines_all),
            "dominant": _dominant_from_calc(calculation, author, metadata),
            "planes": _planes_from_calc(calculation, metadata),
            "luoshu": indicators.get("luoshu"),
        },
        author={
            "digits": _author_digits_calc(
                calculation, author, digits_all
            ),
            "lines": _author_lines_calc(
                calculation, author, lines_all
            ),
        },
    ))

    # --------------------------------------------------------
    # 2. Волевой склад
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="will",
        title="Волевой склад",
        purpose=(
            "Рассмотреть проявление воли и характера, "
            "их положение в общей структуре."
        ),
        data={
            "digits": _digits_data_calc(calculation, ["1"]),
            "lines": _lines_data_calc(calculation, ["147", "123"]),
            "captures": _filter_captures_by_digits(
                all_captures, ["1"]
            ),
        },
        author={
            "digits": _author_digits_calc(
                calculation, author, ["1"]
            ),
            "lines": _author_lines_calc(
                calculation, author, ["147", "123"]
            ),
        },
    ))

    # --------------------------------------------------------
    # 3. Жизненная сила и темперамент
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="vitality",
        title="Жизненная сила и темперамент",
        purpose=(
            "Рассмотреть энергетический показатель, "
            "темперамент и соответствующие связи."
        ),
        data={
            "digits": _digits_data_calc(calculation, ["2"]),
            "lines": _lines_data_calc(calculation, ["357"]),
            "captures": _filter_captures_by_digits(
                all_captures, ["2"]
            ),
            "transitions": _filter_transitions_for_digits(
                all_transitions, ["2"]
            ),
        },
        author={
            "digits": _author_digits_calc(
                calculation, author, ["2"]
            ),
            "lines": _author_lines_calc(
                calculation, author, ["357"]
            ),
        },
    ))

    # --------------------------------------------------------
    # 4. Интеллектуальный склад
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="intellect",
        title="Интеллектуальный склад",
        purpose=(
            "Рассмотреть интерес к знанию, логику, "
            "память и отношения между этими показателями."
        ),
        data={
            "digits": _digits_data_calc(
                calculation, ["3", "5", "9"]
            ),
            "lines": _lines_data_calc(calculation, ["159"]),
            "captures": _filter_captures_by_digits(
                all_captures, ["3", "5", "9"]
            ),
            "transitions": _filter_transitions_for_digits(
                all_transitions, ["3", "5", "9"]
            ),
        },
        author={
            "digits": _author_digits_calc(
                calculation, author, ["3", "5", "9"]
            ),
            "lines": _author_lines_calc(
                calculation, author, ["159"]
            ),
        },
    ))

    # --------------------------------------------------------
    # 5. Отношение к людям и обязательствам
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="relations",
        title="Отношение к людям и обязательствам",
        purpose=(
            "Рассмотреть семейную линию, обязательства "
            "и связанные с ними показатели."
        ),
        data={
            "digits": _digits_data_calc(calculation, ["8"]),
            "lines": _lines_data_calc(calculation, ["258"]),
            "captures": _filter_captures_by_digits(
                all_captures, ["8"]
            ),
            "transitions": _filter_transitions_for_digits(
                all_transitions, ["8"]
            ),
        },
        author={
            "digits": _author_digits_calc(
                calculation, author, ["8"]
            ),
            "lines": _author_lines_calc(
                calculation, author, ["258"]
            ),
        },
    ))

    # --------------------------------------------------------
    # 6. Практическое воплощение
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="practice",
        title="Практическое воплощение",
        purpose=(
            "Рассмотреть телесный ресурс, труд, "
            "практические навыки и их соотношение."
        ),
        data={
            "digits": _digits_data_calc(calculation, ["4", "6"]),
            "lines": _lines_data_calc(
                calculation, ["456", "369", "789"]
            ),
            "captures": _filter_captures_by_digits(
                all_captures, ["4", "6"]
            ),
            "transitions": _filter_transitions_for_digits(
                all_transitions, ["4", "6"]
            ),
        },
        author={
            "digits": _author_digits_calc(
                calculation, author, ["4", "6"]
            ),
            "lines": _author_lines_calc(
                calculation, author, ["456", "369", "789"]
            ),
        },
    ))

    # --------------------------------------------------------
    # 7. Целеустремлённость и самооценка
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="direction",
        title="Целеустремлённость и самооценка",
        purpose=(
            "Рассмотреть направление усилий, "
            "самооценку и соответствующие линии."
        ),
        data={
            "digits": _digits_data_calc(calculation, ["1", "7"]),
            "lines": _lines_data_calc(calculation, ["147", "123"]),
            "captures": _filter_captures_by_digits(
                all_captures, ["1", "7"]
            ),
            "transitions": _filter_transitions_for_digits(
                all_transitions, ["1", "7"]
            ),
        },
        author={
            "digits": _author_digits_calc(
                calculation, author, ["1", "7"]
            ),
            "lines": _author_lines_calc(
                calculation, author, ["147", "123"]
            ),
        },
    ))

    # --------------------------------------------------------
    # 8. Внутренние противоречия
    # --------------------------------------------------------

    overloaded_lines = {
        cells: line
        for cells, line in _as_dict(
            indicators.get("lines")
        ).items()
        if _as_dict(line).get("overloaded")
    }

    chapters.append(_chapter(
        key="contradictions",
        title="Внутренние противоречия",
        purpose=(
            "Показать зафиксированные расчётом напряжения "
            "и несоответствия, не придумывая причинных связей."
        ),
        data={
            "conflicts": indicators.get("conflicts", []),
            "overloaded_lines": overloaded_lines,
            "dominant": _dominant_from_calc(calculation, author, metadata),
            "planes": _planes_from_calc(calculation, metadata),
        },
    ))

    # --------------------------------------------------------
    # 9. Захваты и компенсационные механизмы
    # --------------------------------------------------------

    related_digit_set = set()

    for capture in all_captures:
        digit = _capture_calc_digit(capture)
        if digit in digits_all:
            related_digit_set.add(digit)

    for transition in all_transitions:
        source = _transition_calc_source(transition)
        target = _transition_calc_target(transition)

        if source in digits_all:
            related_digit_set.add(source)

        if target in digits_all:
            related_digit_set.add(target)

    related_digits = [
        digit
        for digit in digits_all
        if digit in related_digit_set
    ]

    chapters.append(_chapter(
        key="compensations",
        title="Захваты и компенсационные механизмы",
        purpose=(
            "Раздельно рассмотреть зарегистрированные захваты "
            "качеств и потенциальные компенсационные переходы. "
            "Не отождествлять эти механизмы."
        ),
        data={
            "digits": _digits_data_calc(
                calculation, related_digits
            ),
            "captures": all_captures,
            "transitions": all_transitions,
        },
        author={
            "digits": _author_digits_calc(
                calculation, author, related_digits
            ),
        },
    ))

    # --------------------------------------------------------
    # 10. Символические задачи развития
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="development",
        title="Символические задачи развития",
        purpose=(
            "Рассмотреть отсутствующие показатели, "
            "связанные с ними опоры и авторские "
            "символические задачи."
        ),
        data={
            "karma": _karma_from_calc(calculation, author),
            "empty_digits": empty_digits,
            "empty_lines": empty_lines,

            # Только переходы, направленные к отсутствующим
            # цифрам. Источник и цель сохраняются.
            "transitions_to_empty_digits": (
                _filter_transitions_to_digits(
                    all_transitions, empty_digits
                )
            ),

            # Захваты отсутствующих качеств, если они есть.
            "captures_of_empty_digits": (
                _filter_captures_by_digits(
                    all_captures, empty_digits
                )
            ),
        },
        author={
            "digits": _author_digits_calc(
                calculation, author, empty_digits
            ),
        },
    ))

    # --------------------------------------------------------
    # 11. Временной срез
    # --------------------------------------------------------

    temporal = indicators.get("temporal")

    if temporal:
        resolved = resolver.resolve_temporal(
            temporal.get("personal_year")
        )
        temporal_data = {
            # year == current_year: имя ключа как в build_passport.
            "year": temporal.get("current_year"),
            "personal_year": temporal.get("personal_year"),
            "theme": resolved.get("theme", ""),
            "text": resolved.get("text", ""),
        }
    else:
        temporal_data = {}

    chapters.append(_chapter(
        key="temporal",
        title="Временной срез",
        purpose=(
            "Рассмотреть временные показатели, "
            "если они рассчитаны."
        ),
        data={
            "temporal": temporal_data,
        } if temporal_data else {},
    ))

    # --------------------------------------------------------
    # 12. Целостный портрет
    # --------------------------------------------------------

    chapters.append(_chapter(
        key="synthesis",
        title="Целостный портрет",
        purpose=(
            "Синтезировать содержание предыдущих глав "
            "в единый непротиворечивый портрет."
        ),
        data={},
        depends_on=[
            "foundation",
            "will",
            "vitality",
            "intellect",
            "relations",
            "practice",
            "direction",
            "contradictions",
            "compensations",
            "development",
            "temporal",
        ],
    ))

    return chapters
