
from datetime import date

from numerology import (
    build_matrix,
    interpret_digits,
    interpret_lines,
    working_numbers,
)
from calculation import build_calculation_data
from schools import load_interpretations
from square_prompt import build_square_prompt
from ai import generate, AIError


d, m, y = 14, 2, 1991
birthdate = date(y, m, d)

matrix = build_matrix(d, m, y)
lines = interpret_lines(matrix)
digits = interpret_digits(matrix)

calculation_data = build_calculation_data(
    birthdate=birthdate,
    matrix=matrix,
    lines=lines,
    digits=digits,
    working_numbers=working_numbers(d, m, y),
    current_year=date.today().year,
)

interpretations = load_interpretations()["interpretations"]["author"]
prompt = build_square_prompt(calculation_data, interpretations)

print("Размер промпта:", len(prompt))
print("Отправляем запрос Groq...")

try:
    result = generate(prompt)
    print("\n=== ЛЕГЕНДА PYTHAGOR ===\n")
    print(result)
except AIError as error:
    print("\nОШИБКА AI:")
    print(error)
