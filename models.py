
import uuid
from datetime import date, datetime, timezone

from flask_login import UserMixin
from sqlalchemy import CheckConstraint, Index, text

from extensions import db


def generate_id():
    return str(uuid.uuid4())


def utc_now():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.String(36), primary_key=True, default=generate_id)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    passports = db.relationship(
        "Passport",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    generations = db.relationship(
        "Generation",
        back_populates="user",
        cascade="all, delete-orphan",
    )


class Passport(db.Model):
    __tablename__ = "passports"

    id = db.Column(db.String(36), primary_key=True, default=generate_id)
    user_id = db.Column(
        db.String(36),
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(150), nullable=False)
    birthdate = db.Column(db.Date, nullable=False)

    view_data = db.Column(db.JSON, nullable=False, default=dict)
    calculation_data = db.Column(db.JSON, nullable=False, default=dict)
    author_interpretations = db.Column(db.JSON, nullable=False, default=dict)

    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    user = db.relationship("User", back_populates="passports")
    legends = db.relationship(
        "Legend",
        back_populates="passport",
        cascade="all, delete-orphan",
        order_by="Legend.version",
    )
    generations = db.relationship(
        "Generation",
        back_populates="passport",
        cascade="all, delete-orphan",
    )


class Generation(db.Model):
    __tablename__ = "generations"

    id = db.Column(db.String(36), primary_key=True, default=generate_id)
    user_id = db.Column(
        db.String(36),
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    passport_id = db.Column(
        db.String(36),
        db.ForeignKey("passports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    status = db.Column(db.String(20), nullable=False, default="pending")
    started_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    finished_at = db.Column(db.DateTime(timezone=True))
    provider = db.Column(db.String(100))
    model = db.Column(db.String(150))
    error = db.Column(db.Text)

    user = db.relationship("User", back_populates="generations")
    passport = db.relationship("Passport", back_populates="generations")
    legend = db.relationship("Legend", back_populates="generation", uselist=False)

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'success', 'failed')",
            name="ck_generation_status",
        ),
        Index(
            "uq_generations_one_pending_per_user",
            "user_id",
            unique=True,
            sqlite_where=text("status = 'pending'"),
            postgresql_where=text("status = 'pending'"),
        ),
    )


class Legend(db.Model):
    __tablename__ = "legends"

    id = db.Column(db.String(36), primary_key=True, default=generate_id)
    passport_id = db.Column(
        db.String(36),
        db.ForeignKey("passports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    generation_id = db.Column(
        db.String(36),
        db.ForeignKey("generations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    version = db.Column(db.Integer, nullable=False)
    text = db.Column(db.Text, nullable=False)
    provider = db.Column(db.String(100))
    model = db.Column(db.String(150))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    passport = db.relationship("Passport", back_populates="legends")
    generation = db.relationship("Generation", back_populates="legend")

    __table_args__ = (
        db.UniqueConstraint(
            "passport_id",
            "version",
            name="uq_legend_passport_version",
        ),
        CheckConstraint("version >= 1", name="ck_legend_version_positive"),
    )
