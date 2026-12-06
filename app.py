import os
from datetime import date, datetime

from flask import Flask, flash, redirect, render_template, request, url_for

from facts import build_facts
from calculation import build_calculation_data
from interpreter import build_portrait, build_temporal_block
from passport_storage import create_passport, get_passport, save_legend
from schools import load_interpretations
from resolver import load_metadata, resolve_luoshu
from ai import generate_with_meta, AIError
from square_prompt import build_square_prompt
from numerology import (
    interpret_birth_day,
    interpret_birth_month,
    interpret_birth_year,
    interpret_life_path,
    interpret_energy_exchange,
    build_matrix,
    interpret_digits,
    interpret_lines,
    working_numbers,
)


app = Flask(__name__)
app.secret_key = os.environ.get("PYTHAGOR_SECRET_KEY", "pythagor-dev-secret")


def _parse_birthdate(value):
    """Разбирает дату рождения из формы. Возвращает ``date`` или ``None``."""
    try:
        y, m, d = map(int, value.split("-"))
        if not (1900 <= y <= date.today().year):
            raise ValueError
        return date(y, m, d)
    except (AttributeError, KeyError, ValueError):
        return None


def _to_date(value):
    """Преобразует сохранённую строку ISO в ``date`` (для отрисовки)."""
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


def _template_context(record):
    """Собирает контекст ``result.html`` из сохранённой записи.

    Никаких расчётов: используются только сохранённые ``view`` и
    ``calculation_data``, а также статичные метаданные и авторские
    названия плоскостей Ло-Шу.
    """
    view = record.get("view") or record.get("ai_data") or {}
    calculation_data = record.get("calculation_data")

    digits_data = view.get("digits", [])
    lines_data = view.get("lines", [])

    digit_names = {item["digit"]: item["name"] for item in digits_data}
    line_names = {item["cells"]: item["name"] for item in lines_data}

    luoshu_labels = {}
    if calculation_data:
        planes = calculation_data.get("indicators", {}).get("luoshu", {}).get("planes", {})
        luoshu_labels = {
            key: resolve_luoshu(key, plane.get("level", ""))
            for key, plane in planes.items()
        }

    return {
        "matrix": view.get("matrix", {}),
        "wn": view.get("working_numbers", []),
        "birthdate": _to_date(view.get("birthdate")),
        "birth_month": view.get("birth_month"),
        "birth_year": view.get("birth_year"),
        "birth_day": view.get("birth_day"),
        "life_path": view.get("life_path"),
        "energy_exchange": view.get("energy_exchange"),
        "digit_info": {item["digit"]: item for item in digits_data},
        "portrait": view.get("portrait"),
        "temporal": view.get("temporal"),
        "calculation_data": calculation_data,
        "metadata": load_metadata(),
        "digit_names": digit_names,
        "line_names": line_names,
        "luoshu_labels": luoshu_labels,
        "passport_id": record.get("id"),
        "legend": record.get("legend"),
    }


@app.route("/healthz")
def healthz():
    return "ok"


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        birthdate = _parse_birthdate(request.form.get("birthdate", ""))

        if birthdate is None:
            return (
                render_template("index.html", error="Введите корректную дату рождения"),
                400,
            )

        y, m, d = birthdate.year, birthdate.month, birthdate.day

        matrix = build_matrix(d, m, y)
        lines_data = interpret_lines(matrix)
        digits_data = interpret_digits(matrix)
        wn = working_numbers(d, m, y)

        facts = build_facts(
            matrix,
            lines_data,
            digits_data,
            birthdate=birthdate,
            current_year=date.today().year,
        )

        calculation_data = build_calculation_data(
            birthdate=birthdate,
            matrix=matrix,
            lines=lines_data,
            digits=digits_data,
            working_numbers=wn,
            current_year=date.today().year,
        )

        author_interpretations = load_interpretations()["interpretations"]["author"]

        # Данные для отрисовки страницы без повторного расчёта при открытии.
        view = {
            "birthdate": birthdate.isoformat(),
            "working_numbers": list(wn),
            "matrix": matrix,
            "digits": digits_data,
            "lines": lines_data,
            "birth_day": interpret_birth_day(d),
            "birth_month": interpret_birth_month(birthdate.month),
            "birth_year": interpret_birth_year(birthdate.year),
            "life_path": interpret_life_path(birthdate),
            "energy_exchange": interpret_energy_exchange(matrix),
            "portrait": build_portrait(facts),
            "temporal": build_temporal_block(facts),
        }

        passport_id = create_passport(view, author_interpretations, calculation_data)

        # PRG: после создания перенаправляем на открытие паспорта,
        # чтобы обновление страницы не запускало расчёт заново.
        return redirect(url_for("passport_view", passport_id=passport_id))

    return render_template("index.html")


@app.route("/passport/<passport_id>")
def passport_view(passport_id):
    record = get_passport(passport_id)

    if record is None:
        return (
            render_template("index.html", error="Паспорт не найден"),
            404,
        )

    context = _template_context(record)
    return render_template("result.html", **context)


@app.route("/passport/<passport_id>/legend", methods=["POST"])
def generate_legend(passport_id):
    record = get_passport(passport_id)

    if record is None:
        return (
            render_template("index.html", error="Паспорт не найден"),
            404,
        )

    calculation_data = record.get("calculation_data")
    interpretations = (
        record.get("author_interpretations")
        or load_interpretations()["interpretations"]["author"]
    )

    if not calculation_data:
        flash("Для этого паспорта нет расчётных данных — генерация недоступна.", "error")
        return redirect(url_for("passport_view", passport_id=passport_id))

    try:
        prompt = build_square_prompt(calculation_data, interpretations)
        text, meta = generate_with_meta(prompt)
    except AIError as error:
        # Техническая причина остаётся в серверном журнале.
        app.logger.exception("Не удалось создать Легенду: %s", error)

        # Посетителю показываем литературное сообщение.
        flash(
            "Сочинитель увлёкся новым романом… "
            "Похоже, автор отвлёкся от вашей Легенды и погрузился в другую историю. "
            "Не будем его торопить. Попробуйте заглянуть немного позже. "
            "Даже у вдохновения бывают свои сюжеты.",
            "error",
        )
        return redirect(url_for("passport_view", passport_id=passport_id))

    if not text or not text.strip():
        flash("Провайдер вернул пустой ответ — Легенда не обновлена.", "error")
        return redirect(url_for("passport_view", passport_id=passport_id))

    saved = save_legend(
        passport_id,
        text,
        provider=meta.get("provider"),
        model=meta.get("model"),
    )

    if not saved:
        flash(
            "Не удалось сохранить Легенду. Ранее сохранённый текст оставлен без изменений.",
            "error",
        )
        return redirect(url_for("passport_view", passport_id=passport_id))

    flash("Легенда создана и сохранена.", "success")
    return redirect(url_for("passport_view", passport_id=passport_id))


if __name__ == "__main__":
    app.run(debug=True)
