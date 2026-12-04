"""Единый механизм формирования промпта Легенды.

Расчётные показатели берутся из единого расчётного объекта
``calculation_data`` (``calculation.build_calculation_data``) и передаются
в промпт без пересчёта: все числа, количества, уровни и связи поступают
из расчётной базы как есть.

Авторские тексты подтягиваются адресно:

* трактовки цифр и линий по уровням — из авторского раздела ``interpretations``
  (``schools.load_interpretations``);
* тексты захватов — ``resolver.resolve_capture`` по ``interpretation_ref``;
* тексты переходов — ``resolver.resolve_transition``;
* кармические тексты — ``resolver.resolve_karma``;
* текст персонального года — ``resolver.resolve_temporal``;
* тексты плоскостей Ло-Шу — ``resolver.resolve_luoshu``;
* названия плоскостей и архетипов — ``resolver.load_metadata``.

Модуль не создаёт параллельную интерпретационную систему: он только сводит
в один промпт уже существующие расчётную конфигурацию и авторские материалы.
"""

from __future__ import annotations

import json

from analysis_protocol import build_analysis_protocol
from resolver import (
    load_metadata,
    resolve_capture,
    resolve_karma,
    resolve_luoshu,
    resolve_temporal,
    resolve_transition,
)


# Уровни ``calculation_data`` -> ключи уровней в авторских трактовках.
_DIGIT_LEVEL_KEYS = {
    "zone": "0",
    "weak": "1",
    "balanced": "2",
    "strong": "3",
    "overload": "4+",
}

_LINE_LEVEL_KEYS = {
    "zone": "0",
    "weak": "1",
    "balanced": "2",
    "strong": "3+",
    "overload": "overload",
}


def _digit_interpretation(digit: str, item: dict, interpretations: dict) -> dict:
    level = _DIGIT_LEVEL_KEYS.get(item["level"], item["level"])
    source = interpretations["digits"][digit]

    return {
        "count": item["count"],
        "level": item["level"],
        "name": source.get("name", ""),
        "text": source["levels"][level],
        "symbol_title": source.get("symbol_title", ""),
        "symbol_text": source.get("symbol_text", ""),
    }


def _line_interpretation(cells: str, item: dict, interpretations: dict) -> dict:
    level = _LINE_LEVEL_KEYS.get(item["level"], item["level"])
    source = interpretations["lines"][cells]

    return {
        "filled": item["filled"],
        "total": item["total"],
        "level": item["level"],
        "name": source.get("name", ""),
        "text": source["levels"][level],
        "symbol_title": source.get("symbol_title", ""),
        "symbol_text": source.get("symbol_text", ""),
    }


def select_author_materials(calculation_data: dict, interpretations: dict) -> dict:
    """Подбирает авторские трактовки, соответствующие расчётной конфигурации.

    Возвращает только текст и метаданные: числа берутся из ``calculation_data``,
    а здесь к ним привязываются авторские смыслы по уровням и ``interpretation_ref``.
    """

    indicators = calculation_data["indicators"]
    relationships = calculation_data["relationships"]

    digits = {
        digit: _digit_interpretation(digit, item, interpretations)
        for digit, item in indicators["digits"].items()
    }
    lines = {
        cells: _line_interpretation(cells, item, interpretations)
        for cells, item in indicators["lines"].items()
    }

    captures = []
    for capture in relationships["captures"]:
        text = resolve_capture(capture["interpretation_ref"])
        captures.append({
            "digit": capture["digit"],
            "line_cells": capture["line_cells"],
            "archetype": capture["archetype"],
            "author_text": text["full"],
        })

    transitions = []
    for transition in relationships["transitions"]:
        text = resolve_transition(transition["interpretation_ref"])
        transitions.append({
            "from": transition["from"],
            "to": transition["to"],
            "author_text": text["text"],
        })

    karma = indicators["karma"]
    karma_texts = {
        "digits": {
            digit: resolve_karma(ref)
            for digit, ref in karma["karma_refs"]["digits"].items()
        },
        "lines": {
            cells: resolve_karma(ref)
            for cells, ref in karma["karma_refs"]["lines"].items()
        },
    }

    temporal = indicators["temporal"]
    temporal_text = None
    if temporal:
        resolved = resolve_temporal(temporal["personal_year"])
        temporal_text = {
            "current_year": temporal["current_year"],
            "personal_year": temporal["personal_year"],
            "theme": resolved["theme"],
            "text": resolved["text"],
        }

    luoshu = {
        key: {
            "level": plane["level"],
            **resolve_luoshu(key, plane["level"]),
        }
        for key, plane in indicators["luoshu"]["planes"].items()
    }

    return {
        "attribution": interpretations.get("attribution", ""),
        "source_status": interpretations.get("source_status", ""),
        "metadata": load_metadata(),
        "digits": digits,
        "lines": lines,
        "captures": captures,
        "transitions": transitions,
        "karma": karma_texts,
        "temporal": temporal_text,
        "luoshu": luoshu,
    }



def build_square_prompt(calculation_data: dict, interpretations: dict) -> str:
    """Формирует промпт художественно-философской Легенды."""

    author_materials = select_author_materials(calculation_data, interpretations)
    analysis_protocol = build_analysis_protocol()

    calculation_json = json.dumps(
        calculation_data,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    )
    author_json = json.dumps(
        author_materials,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    )

    return f"""
ТВОЯ ЗАДАЧА

Ты создаёшь ЛЕГЕНДУ — индивидуальное литературно-философское
произведение о человеке, основанное на авторской символической
системе Квадрата Пифагора.

Ты не составляешь нумерологический отчёт, не объясняешь
расчётную систему и не перечисляешь характеристики матрицы.

Ты должен понять внутренний мир человека через совокупность
предоставленных данных и выразить это понимание
в форме цельного художественного повествования.

ДВА УРОВНЯ РАБОТЫ

ВНУТРЕННИЙ УРОВЕНЬ — АНАЛИЗ.

Используй calculation_data и авторские материалы как единую
аналитическую основу.

Учитывай все значимые показатели:
индивидуальные качества, линии, плоскости, доминанты,
конфликты, захваты, переходы, кармические задачи,
временные характеристики и Ло-Шу.

Сопоставляй их между собой.
Выявляй взаимное влияние, противоречия, ограничения,
возможности компенсации и направления развития.

Сохраняй точность расчётных данных и смысл авторских трактовок.
Не создавай отсутствующих связей и не делай выводов,
которые не подтверждаются исходными материалами.

ВНЕШНИЙ УРОВЕНЬ — ХУДОЖЕСТВЕННОЕ ПОВЕСТВОВАНИЕ.

Результат внутреннего анализа преобразуй в естественный
человеческий язык.

Читатель должен узнавать в тексте возможные особенности
характера, внутренние склонности, способы взаимодействия
с миром, противоречия, ограничения и потенциал развития.

Читатель не должен видеть механизм, посредством которого
были получены эти выводы.

ЗАПРЕТЫ ДЛЯ ИТОГОВОГО ТЕКСТА

Не упоминай:
- номера цифр и линий матрицы;
- количество повторений цифр;
- числовые показатели и уровни;
- обозначения strong, weak, balanced, overload, zone;
- названия расчётных механизмов и технических категорий;
- внутренние пути JSON и названия полей;
- сам факт анализа матрицы и устройство системы.

Не пиши фразы вроде:
«В вашей матрице присутствует...»
«Линия показывает...»
«Показатель свидетельствует...»
«Отсутствие цифры означает...»
«Захват этой цифры...»

Вместо этого раскрывай человеческий смысл соответствующих
особенностей непосредственно в повествовании.

КОМПОЗИЦИЯ

Построй произведение как последовательное раскрытие
внутреннего мира человека.

Начни с центрального образа и главной особенности его натуры.

Затем раскрой:
- устройство внутреннего мира и взаимодействие качеств;
- сильные стороны и обратную сторону этих качеств;
- внутренние противоречия и источники напряжения;
- области, в которых человеку предстоит становление;
- возможные опоры и способы преодоления ограничений;
- влияние текущего жизненного периода, если соответствующие
  данные присутствуют;
- итоговый образ и главное направление внутреннего развития.

Это логическая последовательность повествования,
а не перечень обязательных глав.

Не используй технические подзаголовки, нумерацию,
таблицы и списки внутри Легенды.

Переходи от одной мысли к другой естественно.
Не разбивай произведение на множество независимых
коротких характеристик.

СТИЛЬ И ЯЗЫК

Пиши зрелым, выразительным литературным языком.

Соедини аналитическую глубину философского эссе
с художественной выразительностью психологического портрета.

Допускаются метафоры, символические образы и философские
обобщения, если они раскрывают конкретные особенности
данного человека.

Избегай:
- пустого пафоса;
- искусственной мистификации;
- шаблонной эзотерической лексики;
- банальных психологических характеристик;
- назидательного тона;
- повторения одних и тех же мыслей;
- чрезмерно усложнённых и искусственных фраз.

Не идеализируй человека и не изображай его исключительно
через недостатки.

Не превращай символические интерпретации в научные,
медицинские или категорические психологические заключения.

Не придумывай биографию, события, поступки и обстоятельства,
которых нет в исходных данных.

ИНДИВИДУАЛЬНОСТЬ

Легенда должна быть написана именно по предоставленной
расчётной конфигурации.

Не используй универсальные описания, которые можно
без изменений применить к любому человеку.

Не сглаживай противоречия ради красивого образа.
Не приписывай человеку качества, которых не подтверждают
расчётные данные и авторские трактовки.

Если разные показатели указывают на противоположные
тенденции, раскрой это напряжение в человеческом характере,
не скрывая ни одной из сторон.

ЗАВЕРШЁННОСТЬ ПРОИЗВЕДЕНИЯ

Создай законченное произведение с полноценным вступлением,
последовательным развитием мысли и содержательным финалом.

Не обрывай повествование на перечислении очередного качества.
Не заканчивай текст обещанием продолжения, многоточием
или незавершённой мыслью.

Не жертвуй содержанием ради краткости, но и не растягивай
текст повторениями.

Перед завершением проверь, что все основные стороны
человеческого портрета раскрыты, а финал действительно
подводит итог всему повествованию.

ГЛАВНЫЙ ПРИНЦИП

Внутри — точный анализ символической системы.
Снаружи — цельное художественное произведение о человеке.

Не рассказывай читателю, как устроена матрица.
Расскажи ему о человеке, которого она позволяет рассмотреть.

АНАЛИТИЧЕСКИЙ ПРОТОКОЛ:

{analysis_protocol}

АВТОРСКИЕ МАТЕРИАЛЫ:

{author_json}

РАСЧЁТНЫЕ ДАННЫЕ:

{calculation_json}
""".strip()
