
import json
from pathlib import Path

SCHOOLS_FILE = Path(__file__).with_name("schools.json")


def load_schools() -> dict:
    with SCHOOLS_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


def get_school(school_id: str) -> dict:
    data = load_schools()
    school = data["schools"].get(school_id)

    if school is None:
        raise KeyError(f"Неизвестная школа: {school_id}")

    return school


def get_synthesis_rules() -> list[str]:
    data = load_schools()
    return data["synthesis"]["rules"]

INTERPRETATIONS_FILE = Path(__file__).with_name(
    "school_interpretations.json"
)


def load_interpretations() -> dict:
    with INTERPRETATIONS_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


def get_interpretation(
    school_id: str,
    category: str,
    item_id: str
) -> dict:
    data = load_interpretations()

    school = data["interpretations"].get(school_id)
    if school is None:
        raise KeyError(f"Нет интерпретаций школы: {school_id}")

    category_data = school.get(category)
    if category_data is None:
        raise KeyError(f"Неизвестная категория: {category}")

    item = category_data.get(item_id)
    if item is None:
        raise KeyError(
            f"Нет элемента {item_id} в категории {category}"
        )

    return item
