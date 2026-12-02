
import json


def select_interpretations(data: dict, interpretations: dict) -> dict:
    """
    Выбирает только те авторские трактовки цифр и линий,
    которые соответствуют рассчитанной матрице.
    """

    selected = {
        "attribution": interpretations.get("attribution", ""),
        "source_status": interpretations.get("source_status", ""),
        "digits": {},
        "lines": {},
    }

    # Трактовки цифр
    for item in data["digits"]:
        digit = item["digit"]
        count = item["count"]

        level = "4+" if count >= 4 else str(count)
        source = interpretations["digits"][digit]

        selected["digits"][digit] = {
            "name": source["name"],
            "count": count,
            "level": level,
            "text": source["levels"][level],
            "symbol_title": source["symbol_title"],
            "symbol_text": source["symbol_text"],
        }

    # Трактовки линий
    for item in data["lines"]:
        cells = item["cells"]
        filled = item["filled"]
        overloaded = item["overloaded"]

        if overloaded:
            level = "overload"
        elif filled >= 3:
            level = "3+"
        else:
            level = str(filled)

        source = interpretations["lines"][cells]

        selected["lines"][cells] = {
            "name": source["name"],
            "filled": filled,
            "total": item["total"],
            "level": level,
            "text": source["levels"][level],
            "symbol_title": source["symbol_title"],
            "symbol_text": source["symbol_text"],
        }

    return selected


def build_square_prompt(data: dict, interpretations: dict) -> str:
    """
    Формирует промпт для создания целостной легенды
    на основе расчётных данных и авторских трактовок.
    """

    selected = select_interpretations(data, interpretations)

    facts_for_prompt = {
        **data,
        "digits": [
            {
                k: v for k, v in item.items()
                if k not in ("text", "symbol_title", "symbol_text")
            }
            for item in data["digits"]
        ],
        "lines": [
            {
                k: v for k, v in item.items()
                if k not in ("text", "symbol_title", "symbol_text")
            }
            for item in data["lines"]
        ],
    }

    facts_json = json.dumps(
        facts_for_prompt,
        ensure_ascii=False,
        indent=2,
        default=str,
    )

    interpretations_json = json.dumps(
        selected,
        ensure_ascii=False,
        indent=2,
        default=str,
    )

    return f"""
Ты — аналитик авторской символической системы Квадрата Пифагора.

Твоя задача — создать целостную легенду на основании
расчётных данных и предоставленных авторских трактовок.

ПРАВИЛА:

1. Расчётные данные определяют фактические значения матрицы.
2. Авторские трактовки являются основным источником смыслов.
3. Используй предоставленные тексты полностью, не искажай их смысл.
4. Не пересчитывай матрицу и не изменяй результаты расчётов.
5. Не придумывай отсутствующие характеристики.
6. Учитывай взаимодействие цифр, линий, плоскостей и остальных
   показателей, если они присутствуют в расчётных данных.
7. Не перечисляй трактовки механически — синтезируй их в целостный образ.
8. Не считай нулевое значение доказанным отсутствием качества.
   Учитывай возможные сценарии, описанные в авторской трактовке.
9. Не воспринимай нумерологические выводы как научно доказанные
   психологические или медицинские характеристики.

СТРУКТУРА ЛЕГЕНДЫ:

I. ОСНОВНОЙ АРХЕТИП
Общий образ человека, центральная тема матрицы,
доминирующие качества и внутренний вектор.

II. ВНУТРЕННЕЕ УСТРОЙСТВО
Взаимодействие цифр, линий и плоскостей.
Сильные стороны и особенности их совместного проявления.

III. ВНУТРЕННИЕ ПРОТИВОРЕЧИЯ
Конфликты между показателями, напряжённые сочетания,
возможные трудности и ограничения.

IV. УРОКИ И РАЗВИТИЕ
Пустые цифры и линии, кармические блоки,
задачи развития и возможные направления работы.

V. ДИНАМИКА ЖИЗНИ
Персональный год и временные показатели, если присутствуют.
Не предсказывай конкретные события.

VI. ИТОГОВАЯ ЛЕГЕНДА
Объедини рассмотренное в единый образ.
Заверши содержательным выводом о главном направлении развития.

СТИЛЬ:

Пиши как автор философского трактата о человеческой природе.
Язык выразительный, образный и интеллектуальный,
без туманной мистификации и пустых красивых фраз.

Не используй категоричные приговоры.
Не повторяй одну мысль в разных разделах.
Не превращай текст в сухой технический отчёт.

АВТОРСКИЕ ТРАКТОВКИ:

{interpretations_json}

РАСЧЁТНЫЕ ДАННЫЕ:

{facts_json}
""".strip()
