
"""Хранилище паспортов и сохранённых Легенд.

Запись лежит в ``instance/passports/<uuid>.json`` и содержит:

* ``id`` — идентификатор паспорта (UUID4);
* ``created_at`` — дата и время создания записи;
* ``calculation_data`` — единый расчётный объект (авторитетный источник
  расчётных показателей, из него строится Паспорт и промпт Легенды);
* ``view`` — данные для отрисовки страницы без повторного расчёта
  (дата рождения, рабочие числа, матрица, цифры, линии, портрет, год);
* ``author_interpretations`` — авторские трактовки;
* ``legend`` — сохранённая Легенда либо ``null``.

Запись перезаписывается атомарно (через временный файл), чтобы сбой
записи не повредил уже сохранённые данные.
"""

import json
import os
import uuid

from pathlib import Path
from datetime import datetime, timezone


# Папка хранения паспортов
STORAGE_DIR = Path(__file__).resolve().parent / "instance" / "passports"


def _ensure_storage():
    """Создаёт папку хранения, если её ещё нет."""
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)


def create_passport(view, author_interpretations=None, calculation_data=None):
    """
    Создаёт запись нового паспорта.

    :param view: данные для отрисовки страницы (без расчётов при открытии);
    :param author_interpretations: авторские трактовки;
    :param calculation_data: единый расчётный объект.
    Возвращает уникальный идентификатор.
    """
    _ensure_storage()

    passport_id = str(uuid.uuid4())

    record = {
        "id": passport_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "calculation_data": calculation_data,
        "view": view,
        "author_interpretations": author_interpretations or {},
        "legend": None,
    }

    _save_record(passport_id, record)

    return passport_id


def save_legend(passport_id, text, provider=None, model=None):
    """Сохраняет готовую Легенду в запись паспорта.

    Пустой текст не сохраняется (возвращается ``False``) — ранее сохранённая
    Легенда в этом случае остаётся нетронутой. Возвращает ``True`` только
    после фактической успешной записи на диск.
    """
    if not isinstance(text, str) or not text.strip():
        return False

    record = get_passport(passport_id)

    if record is None:
        return False

    record["legend"] = {
        "text": text,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "model": model,
    }

    try:
        _save_record(passport_id, record)
    except OSError:
        return False

    return True


def _save_record(passport_id, record):
    """Атомарно сохраняет запись паспорта в JSON."""
    _ensure_storage()

    path = STORAGE_DIR / f"{passport_id}.json"
    tmp_path = STORAGE_DIR / f".{passport_id}.json.tmp"

    with tmp_path.open("w", encoding="utf-8") as file:
        json.dump(
            record,
            file,
            ensure_ascii=False,
            indent=2,
            default=str,
        )

    os.replace(tmp_path, path)


def get_passport(passport_id):
    """Загружает паспорт по идентификатору."""
    if not passport_id:
        return None

    path = STORAGE_DIR / f"{passport_id}.json"

    if not path.is_file():
        return None

    try:
        with path.open("r", encoding="utf-8") as file:
            record = json.load(file)
    except (OSError, json.JSONDecodeError):
        return None

    # Проверяем, что запись соответствует запрошенному ID
    if record.get("id") != passport_id:
        return None

    # Совместимость со старыми записями: ключ ``ai_data`` -> ``view``.
    if "view" not in record and "ai_data" in record:
        record["view"] = record["ai_data"]

    record.setdefault("legend", None)
    record.setdefault("calculation_data", None)

    return record
