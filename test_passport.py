
from datetime import date

from facts import build_facts
from numerology import (
    build_matrix,
    interpret_digits,
    interpret_lines,
    working_numbers,
)
from schools import load_interpretations
from passport import build_passport
from passport_prompt import build_passport_prompt


# ============================================================
# Вспомогательные функции теста
# ============================================================

def get_transitions(facts):
    transitions = facts.get("transitions", [])

    if not transitions:
        transitions = facts.get(
            "relationships", {}
        ).get("transitions", [])

    return transitions


def get_captures(facts):
    captures = facts.get(
        "relationships", {}
    ).get("captures", [])

    if captures:
        return captures

    result = []

    for digit, fact in facts.get("digits", {}).items():
        for capture in fact.get("captures", []):
            item = dict(capture)
            item.setdefault("digit", digit)
            result.append(item)

    return result


def transition_source(item):
    return str(item.get("from", item.get("source", "")))


def transition_target(item):
    return str(item.get("to", item.get("target", "")))


def find_chapter(chapters, key):
    return next(
        chapter for chapter in chapters
        if chapter["key"] == key
    )


# ============================================================
# Контрольная дата
# ============================================================

birthdate = date(1991, 2, 14)

matrix = build_matrix(
    birthdate.day,
    birthdate.month,
    birthdate.year,
)

digits = interpret_digits(matrix)
lines = interpret_lines(matrix)

facts = build_facts(
    matrix,
    lines,
    digits,
    birthdate=birthdate,
    current_year=date.today().year,
)

author = load_interpretations()["interpretations"]["author"]

data = {
    "birthdate": birthdate.isoformat(),
    "working_numbers": working_numbers(
        birthdate.day,
        birthdate.month,
        birthdate.year,
    ),
    "matrix": matrix,
    "digits": digits,
    "lines": lines,
    "facts": facts,
}

chapters = build_passport(data, author)


# ============================================================
# 1. Общая проверка паспорта
# ============================================================

print("\n" + "=" * 65)
print("ПРОВЕРКА СМЫСЛОВОГО ПАСПОРТА")
print("=" * 65)

print(f"\nДата: {birthdate.strftime('%d.%m.%Y')}")
print(f"Рабочие числа: {data['working_numbers']}")
print(f"Количество глав: {len(chapters)}")

assert len(chapters) == 12, "Должно быть ровно 12 глав"

keys = [chapter["key"] for chapter in chapters]

assert len(keys) == len(set(keys)), (
    "Обнаружены повторяющиеся главы"
)

assert chapters[10]["key"] == "temporal"
assert chapters[11]["key"] == "synthesis"

for chapter in chapters:
    print("\n" + "-" * 65)
    print(f"{chapter['key']}: {chapter['title']}")
    print(f"Данные доступны: {chapter['available']}")
    print(f"Поля: {list(chapter['data'].keys())}")

    digit_data = chapter["data"].get("digits", {})
    line_data = chapter["data"].get("lines", {})

    if digit_data:
        print(f"Цифры: {list(digit_data.keys())}")

    if line_data:
        print(f"Линии: {list(line_data.keys())}")

    captures = chapter["data"].get("captures", [])
    transitions = chapter["data"].get("transitions", [])

    if captures:
        print(f"Захваты: {len(captures)}")

    if transitions:
        print(f"Переходы: {len(transitions)}")


# ============================================================
# 2. Проверка всех восьми линий
# ============================================================

print("\n" + "=" * 65)
print("ПРОВЕРКА ЛИНИЙ FOUNDATION")
print("=" * 65)

foundation = find_chapter(chapters, "foundation")

expected_lines = {
    "147", "258", "369", "123",
    "456", "789", "159", "357",
}

actual_lines = set(
    foundation["data"].get("lines", {}).keys()
)

print("Ожидаемые линии:", sorted(expected_lines))
print("Полученные линии:", sorted(actual_lines))

assert actual_lines == expected_lines, (
    "В foundation отсутствуют линии или присутствуют лишние"
)

author_lines = foundation["author_interpretations"].get(
    "lines", {}
)

print("Авторские трактовки линий:", len(author_lines))

assert set(author_lines.keys()) == expected_lines, (
    "Не все восемь авторских трактовок линий переданы"
)

print("Все восемь линий и трактовок присутствуют.")


# ============================================================
# 3. Проверка распределения переходов
# ============================================================

print("\n" + "=" * 65)
print("ПРОВЕРКА РАСПРЕДЕЛЕНИЯ ПЕРЕХОДОВ")
print("=" * 65)

all_transitions = get_transitions(facts)
compensations = find_chapter(chapters, "compensations")

compensation_transitions = (
    compensations["data"].get("transitions", [])
)

print("Всего рассчитано переходов:", len(all_transitions))
print(
    "В главе compensations:",
    len(compensation_transitions)
)

assert len(compensation_transitions) == len(all_transitions), (
    "В главе compensations потеряны переходы"
)

# Проверяем сохранность всех исходных расчётных полей.
for original, prepared in zip(
    all_transitions,
    compensation_transitions
):
    for key, value in original.items():
        assert prepared.get(key) == value, (
            f"Переход {original.get('from')} → "
            f"{original.get('to')}: изменено поле {key}"
        )

# Проверяем наличие метаданных.
for transition in compensation_transitions:
    assert transition["mechanism_type"] == "compensation_transition"
    assert transition["interpretation_status"] == "potential_mechanism"

# Цифры, относящиеся к тематическим главам.
transition_groups = {
    "vitality": {"2"},
    "intellect": {"3", "5", "9"},
    "relations": {"8"},
    "practice": {"4", "6"},
    "direction": {"1", "7"},
}

for chapter_key, allowed_digits in transition_groups.items():

    chapter = find_chapter(chapters, chapter_key)

    actual = chapter["data"].get("transitions", [])

    expected = [
        item
        for item in all_transitions
        if (
            transition_source(item) in allowed_digits
            or transition_target(item) in allowed_digits
        )
    ]

    print(f"\n{chapter_key}:")
    print("  Ожидается:", len(expected))
    print("  Получено:", len(actual))

    for item in actual:
        print(
            f"  {transition_source(item)}"
            f" -> {transition_target(item)}"
        )

    assert actual == expected, (
        f"Неверное распределение переходов: {chapter_key}"
    )

print("\nРаспределение переходов по тематическим главам верно.")


# ============================================================
# 4. Проверка захватов
# ============================================================

print("\n" + "=" * 65)
print("ПРОВЕРКА РАСПРЕДЕЛЕНИЯ ЗАХВАТОВ")
print("=" * 65)

all_captures = get_captures(facts)

print("Всего рассчитано захватов:", len(all_captures))

compensation_captures = (
    compensations["data"].get("captures", [])
)

assert len(compensation_captures) == len(all_captures), (
    "В compensations потеряны захваты"
)

# Проверяем сохранность исходных данных каждого захвата.
for original, prepared in zip(
    all_captures,
    compensation_captures
):
    for key, value in original.items():
        assert prepared.get(key) == value, (
            f"Захват цифры {original.get('digit')}, "
            f"линия {original.get('line_cells')}: "
            f"изменено поле {key}"
        )

# Проверяем классификацию захватов.
for capture in compensation_captures:
    assert capture["mechanism_type"] == "capture"
    assert capture["interpretation_status"] == "authorial_interpretation"
capture_groups = {
    "will": {"1"},
    "vitality": {"2"},
    "intellect": {"3", "5", "9"},
    "relations": {"8"},
    "practice": {"4", "6"},
    "direction": {"1", "7"},
}

for chapter_key, allowed_digits in capture_groups.items():

    chapter = find_chapter(chapters, chapter_key)

    actual = chapter["data"].get("captures", [])

    expected = [
        item
        for item in all_captures
        if str(item.get("digit")) in allowed_digits
    ]

    print(f"\n{chapter_key}:")
    print("  Ожидается:", len(expected))
    print("  Получено:", len(actual))

    assert actual == expected, (
        f"Неверное распределение захватов: {chapter_key}"
    )

print("\nВсе захваты распределены корректно.")


# ============================================================
# 5. Проверка пустых цифр и развития
# ============================================================

print("\n" + "=" * 65)
print("ПРОВЕРКА ГЛАВЫ DEVELOPMENT")
print("=" * 65)

development = find_chapter(chapters, "development")

empty_digits = development["data"].get("empty_digits", [])

expected_empty = [
    digit
    for digit in map(str, range(1, 10))
    if int(
        facts.get("digits", {}).get(
            digit, {}
        ).get("count", 0)
    ) == 0
]

print("Пустые цифры:", empty_digits)

assert empty_digits == expected_empty, (
    "Список пустых цифр сформирован неверно"
)

expected_targets = [
    item
    for item in all_transitions
    if transition_target(item) in set(empty_digits)
]

actual_targets = development["data"].get(
    "transitions_to_empty_digits", []
)

print("\nПереходы к пустым цифрам:")

for item in actual_targets:
    print(
        f"  {transition_source(item)}"
        f" -> {transition_target(item)}"
    )

assert actual_targets == expected_targets, (
    "Переходы к пустым цифрам распределены неверно"
)

expected_empty_captures = [
    item
    for item in all_captures
    if str(item.get("digit")) in set(empty_digits)
]

actual_empty_captures = development["data"].get(
    "captures_of_empty_digits", []
)

assert actual_empty_captures == expected_empty_captures, (
    "Захваты пустых цифр распределены неверно"
)

print("\nПустые показатели и связанные данные проверены.")


# ============================================================
# 6. Проверка отсутствия дублирования
# ============================================================

print("\n" + "=" * 65)
print("ПРОВЕРКА ДУБЛИРОВАНИЯ")
print("=" * 65)

assert "relationships" not in compensations["data"], (
    "В compensations осталось дублирование relationships"
)

print("Поле relationships отсутствует в compensations.")

assert len(compensation_transitions) == len(all_transitions)
assert len(compensation_captures) == len(all_captures)

print("Дублирование структуры устранено.")


# ============================================================
# 7. Проверка Ло-шу
# ============================================================

print("\n" + "=" * 65)
print("ПРОВЕРКА ЛО-ШУ")
print("=" * 65)

print("Ло-шу присутствует в facts:", "luoshu" in facts)
print("Ло-шу передан в foundation:",
      "luoshu" in foundation["data"])

if facts.get("luoshu"):
    assert foundation["data"]["luoshu"] == facts["luoshu"]
    print("Данные Ло-шу переданы без изменений.")
else:
    print("В расчётных данных Ло-шу отсутствует.")


# ============================================================
# 8. Проверка промптов
# ============================================================

print("\n" + "=" * 65)
print("ПРОВЕРКА ПРОМПТОВ")
print("=" * 65)

prompts = {}

for chapter in chapters:
    if chapter["key"] == "synthesis":
        continue

    prompt = build_passport_prompt(chapter, facts)
    prompts[chapter["key"]] = prompt

    print(
        f"{chapter['key']:<18} "
        f"{len(prompt):>7} символов"
    )

print("\nИтого обычных глав:", len(prompts))

print(
    "Самая короткая:",
    min(prompts, key=lambda key: len(prompts[key]))
)

print(
    "Самая длинная:",
    max(prompts, key=lambda key: len(prompts[key]))
)


# ============================================================
# 8.1. Подробная диагностика выбранных глав
# ============================================================

diagnostic_chapters = [
    "compensations",
    "development",
    "vitality",
]

for key in diagnostic_chapters:
    print("\n" + "=" * 80)
    print(f"ПОЛНЫЙ ПРОМПТ: {key.upper()}")
    print("=" * 80)

    print(prompts[key])

    print("\n" + "-" * 80)
    print(f"КОНЕЦ ПРОМПТА: {key.upper()}")
    print("-" * 80)
# ============================================================
# 9. Проверка синтеза
# ============================================================

synthesis = find_chapter(chapters, "synthesis")

sample_chapters = [
    {
        "key": "foundation",
        "title": "Исходный строй личности",
        "text": "Тестовый текст первой главы.",
    },
    {
        "key": "will",
        "title": "Волевой склад",
        "text": "Тестовый текст второй главы.",
    },
]

synthesis_prompt = build_passport_prompt(
    synthesis,
    completed_chapters=sample_chapters,
)

contains_text = (
    "Тестовый текст первой главы." in synthesis_prompt
    and "Тестовый текст второй главы." in synthesis_prompt
)

print("\nСинтез:", len(synthesis_prompt), "символов")
print("Содержит тексты предыдущих глав:", contains_text)

assert contains_text, (
    "Синтез не получил тексты предыдущих глав"
)


# ============================================================
# 10. Итог
# ============================================================

print("\n" + "=" * 65)
print("ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ")
print("=" * 65)

print("12 глав сформированы.")
print("8 линий переданы в foundation.")
print("Переходы распределены по источникам и целям.")
print("Захваты сохранены без потерь.")
print("Пустые показатели проверены.")
print("Дублирование relationships устранено.")
print("Ло-шу проверен.")
print("Промпты сформированы.")
print("Синтез получил тексты предыдущих глав.")
