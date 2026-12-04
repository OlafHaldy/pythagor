
from datetime import date
from pathlib import Path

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
from ai import generate, AIError


# ------------------------------------------------------------
# Исходная дата для тестирования
# ------------------------------------------------------------

y, m, d = 1991, 2, 14
birthdate = date(y, m, d)

print("=" * 65)
print("ТЕСТ РЕАЛЬНОЙ ГЕНЕРАЦИИ: COMPENSATIONS")
print("=" * 65)


# ------------------------------------------------------------
# Расчётные данные — та же последовательность, что в app.py
# ------------------------------------------------------------

matrix = build_matrix(d, m, y)
lines_data = interpret_lines(matrix)
digits_data = interpret_digits(matrix)

facts = build_facts(
    matrix,
    lines_data,
    digits_data,
    birthdate=birthdate,
    current_year=date.today().year,
)

ai_data = {
    "birthdate": birthdate.isoformat(),
    "working_numbers": working_numbers(d, m, y),
    "matrix": matrix,
    "digits": digits_data,
    "lines": lines_data,
    "facts": facts,
}


# ------------------------------------------------------------
# Авторские трактовки и сборка паспорта
# ------------------------------------------------------------

author_interpretations = (
    load_interpretations()["interpretations"]["author"]
)

chapters = build_passport(
    ai_data,
    author_interpretations,
)

chapter = next(
    item for item in chapters
    if item["key"] == "compensations"
)

print(f"\nГлава: {chapter['title']}")
print(f"Захватов: {len(chapter['data']['captures'])}")
print(f"Переходов: {len(chapter['data']['transitions'])}")


# ------------------------------------------------------------
# Формирование промпта
# ------------------------------------------------------------

prompt = build_passport_prompt(chapter)

print(f"\nРазмер промпта: {len(prompt)} символов")
print("\nОтправляем запрос модели...\n")


# ------------------------------------------------------------
# Реальная генерация
# ------------------------------------------------------------

try:
    result = generate(prompt)

    output_path = Path("compensations_result.txt")

    output_path.write_text(
        result,
        encoding="utf-8"
    )

    print("\n" + "=" * 65)
    print("ГЕНЕРАЦИЯ ЗАВЕРШЕНА")
    print("=" * 65)

    print(result)

    print("\n" + "=" * 65)
    print(f"Результат сохранён: {output_path.resolve()}")
    print("=" * 65)

except AIError as error:
    print("\nОШИБКА ГЕНЕРАЦИИ:")
    print(error)
