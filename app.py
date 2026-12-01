from datetime import date

from flask import Flask, render_template, request

from facts import build_facts
from interpreter import (
    build_narrative,
    build_planes,
    build_portrait,
    build_conflicts_block,
    build_transitions_block,
    build_karma_block,
    build_scenarios_block,
    build_temporal_block,
    build_recommendations_block,
    build_luoshu_block,
)
from numerology import (
    build_matrix,
    interpret_digits,
    interpret_lines,
    working_numbers,
)

app = Flask(__name__)


@app.route("/healthz")
def healthz():
    return "ok"


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        try:
            y, m, d = map(int, request.form["birthdate"].split("-"))
            if not (1900 <= y <= date.today().year):
                raise ValueError
            birthdate = date(y, m, d)
        except (KeyError, ValueError):
            return (
                render_template("index.html", error="Введите корректную дату рождения"),
                400,
            )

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
        return render_template(
            "result.html",
            matrix=matrix,
            wn=working_numbers(d, m, y),
            birthdate=birthdate,
            digits=digits_data,
            digit_info={item["digit"]: item for item in digits_data},
            lines=lines_data,
            narrative=build_narrative(matrix, lines_data, facts),
            planes=build_planes(matrix),
            portrait=build_portrait(facts),
            transitions=build_transitions_block(facts),
            conflicts=build_conflicts_block(facts),
            karma=build_karma_block(facts),
            scenarios=build_scenarios_block(facts),
            temporal=build_temporal_block(facts),
            recommendations=build_recommendations_block(facts), 
            luoshu=build_luoshu_block(facts),
            facts=facts,
        )
    return render_template("index.html")


if __name__ == "__main__":
    app.run(debug=True)