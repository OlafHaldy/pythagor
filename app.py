
import os
from datetime import date, datetime, timezone

from flask import Flask, flash, redirect, render_template, request, url_for
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db, login_manager, csrf, migrate
from models import User, Passport, Generation, Legend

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

# Секретный ключ: локальный резерв допустим только для разработки.
secret_key = os.environ.get("PYTHAGOR_SECRET_KEY")
is_production = (
    os.environ.get("RENDER") == "true"
    or os.environ.get("FLASK_ENV") == "production"
)

if not secret_key:
    if is_production:
        raise RuntimeError("В production необходимо задать PYTHAGOR_SECRET_KEY")
    secret_key = "pythagor-local-development-key"

app.config["SECRET_KEY"] = secret_key

# PostgreSQL на Render, SQLite локально.
database_url = os.environ.get("DATABASE_URL")

if database_url:
    if database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://", "postgresql+psycopg://", 1
        )
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace(
            "postgresql://", "postgresql+psycopg://", 1
        )
else:
    os.makedirs(app.instance_path, exist_ok=True)
    database_url = "sqlite:///" + os.path.join(
        app.instance_path, "pythagor.db"
    ).replace("\\", "/")

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Подключаем расширения.
db.init_app(app)
login_manager.init_app(app)
csrf.init_app(app)
migrate.init_app(app, db)

login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, user_id)
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        password_confirm = request.form.get("password_confirm", "")

        if not email or len(email) > 255:
            return render_template(
                "register.html",
                error="Введите корректный адрес электронной почты.",
            ), 400

        if len(password) < 8:
            return render_template(
                "register.html",
                error="Пароль должен содержать не менее 8 символов.",
            ), 400

        if len(password) > 128:
            return render_template(
                "register.html",
                error="Пароль слишком длинный.",
            ), 400

        if password != password_confirm:
            return render_template(
                "register.html",
                error="Пароли не совпадают.",
            ), 400

        if User.query.filter_by(email=email).first():
            return render_template(
                "register.html",
                error="Аккаунт с такой почтой уже существует.",
            ), 409

        user = User(
            email=email,
            password_hash=generate_password_hash(password),
        )

        try:
            db.session.add(user)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return render_template(
                "register.html",
                error="Аккаунт с такой почтой уже существует.",
            ), 409

        login_user(user)
        flash("Аккаунт создан. Добро пожаловать!", "success")
        return redirect(url_for("dashboard"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if (
            user is None
            or not user.is_active
            or not check_password_hash(user.password_hash, password)
        ):
            return render_template(
                "login.html",
                error="Неверная почта или пароль.",
            ), 401

        login_user(user)
        flash("Вы вошли в личное пространство.", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("Вы вышли из аккаунта.", "success")
    return redirect(url_for("login"))
@app.route("/dashboard")
@login_required
def dashboard():
    passports = (
        Passport.query
        .filter_by(user_id=current_user.id)
        .order_by(Passport.created_at.desc())
        .all()
    )

    return render_template(
        "dashboard.html",
        passports=passports,
    )
@app.route("/passports")
@login_required
def passports():
    passport_list = (
        Passport.query
        .filter_by(user_id=current_user.id)
        .order_by(Passport.created_at.desc())
        .all()
    )

    return render_template(
        "passports.html",
        passports=passport_list,
    )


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


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    return render_template(
        "index.html",
        today=date.today(),
    )


@app.route("/result", methods=["POST"])
def guest_result():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    birthdate = _parse_birthdate(
        request.form.get("birthdate", "")
    )

    if birthdate is None:
        return (
            render_template(
                "index.html",
                today=date.today(),
                error="Укажите корректную дату рождения.",
            ),
            400,
        )

    birth_day = interpret_birth_day(birthdate.day)
    birth_month = interpret_birth_month(birthdate.month)
    birth_year = interpret_birth_year(birthdate.year)

    return render_template(
        "guest_result.html",
        birthdate=birthdate,
        birth_day=birth_day,
        birth_month=birth_month,
        birth_year=birth_year,
    )
@app.route("/passport/new", methods=["GET", "POST"])
@login_required
def new_passport():
    today = date.today()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        birthdate = _parse_birthdate(request.form.get("birthdate", ""))

        if not title or len(title) > 150:
            return render_template(
                "new_passport.html",
                today=today,
                error="Введите название паспорта (не более 150 символов).",
            ), 400

        if birthdate is None:
            return render_template(
                "new_passport.html",
                today=today,
                error="Введите корректную дату рождения.",
            ), 400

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
            current_year=today.year,
        )

        calculation_data = build_calculation_data(
            birthdate=birthdate,
            matrix=matrix,
            lines=lines_data,
            digits=digits_data,
            working_numbers=wn,
            current_year=today.year,
        )

        author_interpretations = load_interpretations()["interpretations"]["author"]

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

        passport = Passport(
            user_id=current_user.id,
            title=title,
            birthdate=birthdate,
            view_data=view,
            calculation_data=calculation_data,
            author_interpretations=author_interpretations,
        )

        db.session.add(passport)
        db.session.commit()

        return redirect(
            url_for("passport_view", passport_id=passport.id)
        )

    return render_template("new_passport.html", today=today)


@app.route("/passport/<passport_id>")
@login_required
def passport_view(passport_id):
    passport = Passport.query.filter_by(
        id=passport_id,
        user_id=current_user.id,
    ).first()

    if passport is None:
        return (
            render_template("index.html", error="Паспорт не найден"),
            404,
        )

    # Берём последнюю сохранённую версию Легенды.
    legend = passport.legends[-1] if passport.legends else None

    # Адаптируем ORM-модель к формату,
    # который уже ожидает функция _template_context().
    record = {
        "id": passport.id,
        "view": passport.view_data,
        "calculation_data": passport.calculation_data,
        "author_interpretations": passport.author_interpretations,
        "legend": legend,
    }

    context = _template_context(record)
    return render_template("result.html", **context)

@app.route("/passport/<passport_id>/legend", methods=["POST"])
@login_required
def generate_legend(passport_id):
    # Ищем паспорт только среди паспортов текущего пользователя.
    passport = Passport.query.filter_by(
        id=passport_id,
        user_id=current_user.id,
    ).first()

    if passport is None:
        flash("Паспорт не найден или недоступен.", "error")
        return redirect(url_for("dashboard"))

    calculation_data = passport.calculation_data
    interpretations = (
        passport.author_interpretations
        or load_interpretations()["interpretations"]["author"]
    )

    if not calculation_data:
        flash(
            "Для этого паспорта нет расчётных данных — генерация недоступна.",
            "error",
        )
        return redirect(url_for("passport_view", passport_id=passport_id))

    # Сначала регистрируем попытку генерации в БД.
    generation = Generation(
        user_id=current_user.id,
        passport_id=passport.id,
        status="pending",
    )

    db.session.add(generation)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash(
            "У вас уже выполняется генерация Легенды. "
            "Дождитесь её завершения.",
            "error",
        )
        return redirect(url_for("passport_view", passport_id=passport_id))

    # Обращаемся к ИИ только после сохранения pending.
    try:
        prompt = build_square_prompt(calculation_data, interpretations)
        text, meta = generate_with_meta(prompt)

    except AIError as error:
        app.logger.exception("Не удалось создать Легенду: %s", error)

        generation.status = "failed"
        generation.error = type(error).__name__
        generation.finished_at = datetime.now(timezone.utc)
        db.session.commit()

        flash(
            "Сочинитель увлёкся новым романом… "
            "Похоже, автор отвлёкся от вашей Легенды и погрузился в другую историю. "
            "Попробуйте заглянуть немного позже.",
            "error",
        )
        return redirect(url_for("passport_view", passport_id=passport_id))

    except Exception as error:
        app.logger.exception("Непредвиденная ошибка генерации Легенды: %s", error)

        generation.status = "failed"
        generation.error = type(error).__name__
        generation.finished_at = datetime.now(timezone.utc)
        db.session.commit()

        flash(
            "Во время создания Легенды произошла техническая ошибка.",
            "error",
        )
        return redirect(url_for("passport_view", passport_id=passport_id))

    if not text or not text.strip():
        generation.status = "failed"
        generation.error = "empty_response"
        generation.finished_at = datetime.now(timezone.utc)
        db.session.commit()

        flash(
            "Провайдер вернул пустой ответ — Легенда не обновлена.",
            "error",
        )
        return redirect(url_for("passport_view", passport_id=passport_id))

    # Определяем следующую версию Легенды.
    latest_version = (
        db.session.query(db.func.max(Legend.version))
        .filter_by(passport_id=passport.id)
        .scalar()
        or 0
    )

    meta = meta or {}
    provider = meta.get("provider")
    model = meta.get("model")

    # Успешная генерация и новая версия сохраняются одной транзакцией.
    generation.status = "success"
    generation.finished_at = datetime.now(timezone.utc)
    generation.provider = provider
    generation.model = model

    legend = Legend(
        passport_id=passport.id,
        generation_id=generation.id,
        version=latest_version + 1,
        text=text.strip(),
        provider=provider,
        model=model,
    )

    db.session.add(legend)

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception(
            "Не удалось сохранить новую версию Легенды для паспорта %s",
            passport.id,
        )

        # Если сохранение не удалось, не оставляем попытку в pending.
        failed_generation = db.session.get(Generation, generation.id)

        if failed_generation is not None:
            failed_generation.status = "failed"
            failed_generation.error = "legend_persistence_failed"
            failed_generation.finished_at = datetime.now(timezone.utc)
            db.session.commit()

        flash(
            "Не удалось сохранить Легенду. "
            "Предыдущие версии остались без изменений.",
            "error",
        )
        return redirect(url_for("passport_view", passport_id=passport_id))

    flash("Легенда создана и сохранена.", "success")
    return redirect(url_for("passport_view", passport_id=passport_id))

if __name__ == "__main__":
    app.run(debug=True)
