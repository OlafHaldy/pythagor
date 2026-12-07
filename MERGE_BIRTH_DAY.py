
import json
import shutil
from pathlib import Path

root = Path(__file__).parent

interpretations_path = root / "interpretations.json"
birth_day_path = root / "BIRTH_DAY.json"
backup_path = root / "interpretations.backup.json"

# Читаем оба словаря
with interpretations_path.open("r", encoding="utf-8") as f:
    interpretations = json.load(f)

with birth_day_path.open("r", encoding="utf-8") as f:
    birth_day = json.load(f)

# Проверяем структуру нового словаря
assert len(birth_day["base"]) == 9
assert len(birth_day["compound"]) == 22

# Создаём резервную копию
shutil.copy2(interpretations_path, backup_path)

# Добавляем новый раздел
interpretations["birth_day"] = birth_day

# Сохраняем объединённый файл
with interpretations_path.open("w", encoding="utf-8") as f:
    json.dump(
        interpretations,
        f,
        ensure_ascii=False,
        indent=2
    )

print("Объединение выполнено.")
print("Базовых архетипов:", len(interpretations["birth_day"]["base"]))
print("Составных чисел:", len(interpretations["birth_day"]["compound"]))
print("Резервная копия:", backup_path.name)
