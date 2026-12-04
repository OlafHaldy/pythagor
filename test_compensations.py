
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
from ai import generate, AIError


# Контрольная дата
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

# Собираем паспорт и выбираем одну главу
chapters = build_passport(data, author)

chapter = next(
    item for item in chapters
    if item["key"] == "compensations"
)

# Формируем промпт
prompt = build_passport_prompt(chapter, facts)

print("=" * 65)
print("ТЕСТ ГЕНЕРАЦИИ: COMPENSATIONS")
print("=" * 65)

print("Дата:", birthdate.strftime("%d.%m.%Y"))
print("Глава:", chapter["title"])
print("Размер промпта:", len(prompt), "символов")

print("\nОтправляем запрос модели...")

try:
    result = generate(prompt)

    print("\n" + "=" * 65)
    print("РЕЗУЛЬТАТ ГЕНЕРАЦИИ")
    print("=" * 65)

    print(result)

    # Сохраняем ответ отдельно для последующего анализа
    output_file = "COMPENSATIONS_RESULT.md"

    with open(output_file, "w", encoding="utf-8") as file:
        file.write("# Компенсации и точки опоры\n\n")
        file.write(f"Дата: {birthdate.strftime('%d.%m.%Y')}\n\n")
        file.write(result)

    print("\nРезультат сохранён:", output_file)

except AIError as error:
    print("\nОШИБКА AI:")
    print(error)
