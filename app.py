from datetime import date

from flask import Flask, render_template, request

from interpreter import build_narrative, build_planes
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
        return render_template(
            "result.html",
            matrix=matrix,
            wn=working_numbers(d, m, y),
            birthdate=birthdate,
            digits=interpret_digits(matrix),
            lines=lines_data,
            narrative=build_narrative(matrix, lines_data),
            planes=build_planes(matrix),
        )
    return render_template("index.html")


if __name__ == "__main__":
    app.run(debug=True)