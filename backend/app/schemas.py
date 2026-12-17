"""Схемы запросов: что сервер принимает и как проверяет."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .phone import ERROR_TEXT, validate_kg_phone
from .pin import ERROR_TEXT as PIN_ERRORS, validate_pin

District = Literal["len", "okt", "sve", "per"]
Help = Literal["food", "meds", "doc", "home", "car", "talk"]
Category = Literal["pens", "inv"]
Status = Literal["new", "work", "done"]

_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _phone(v: str) -> str:
    res = validate_kg_phone(v)
    if not res.valid:
        raise ValueError(ERROR_TEXT[res.error or "length"])
    return res.e164  # храним в едином виде +996XXXXXXXXX


class Day(BaseModel):
    on: bool = False
    from_: str = Field("18:00", alias="from")
    to: str = "21:00"

    model_config = {"populate_by_name": True}

    @field_validator("from_", "to")
    @classmethod
    def check_time(cls, v: str) -> str:
        if not _TIME.match(v):
            raise ValueError("Время в формате ЧЧ:ММ, например 18:00.")
        return v

    @model_validator(mode="after")
    def check_order(self) -> "Day":
        if self.on and self.from_ >= self.to:
            raise ValueError("Время «с» должно быть раньше, чем «до».")
        return self


def _password(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    if len(v) < 6:
        raise ValueError("Пароль — минимум 6 символов.")
    return v


class VolunteerIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str
    districts: list[District] = Field(min_length=1)
    help: list[Help] = []
    days: list[Day] = Field(min_length=7, max_length=7)
    lang: Literal["ru", "ky", "en"] = "ru"
    team: str | None = Field(None, max_length=80)
    adult: bool = True
    password: str | None = Field(None, max_length=100)
    consent: bool

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str | None) -> str | None:
        return _password(v)

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Укажите имя.")
        return v

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _phone(v)

    @field_validator("consent")
    @classmethod
    def check_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Нужно согласие на обработку имени и телефона.")
        return v

    @field_validator("adult")
    @classmethod
    def check_adult(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Ездить к людям домой могут волонтёры с 18 лет.")
        return v

    @field_validator("team")
    @classmethod
    def check_team(cls, v: str | None) -> str | None:
        v = " ".join((v or "").split())
        return v or None

    @model_validator(mode="after")
    def check_some_day(self) -> "VolunteerIn":
        if not any(d.on for d in self.days):
            raise ValueError("Отметьте хотя бы один свободный день.")
        return self


class CallIn(BaseModel):
    """Новый звонок: его создаёт оператор линии или телефония."""

    name: str = Field(min_length=1, max_length=80)
    phone: str
    category: Category
    need: str = Field(min_length=3, max_length=1000)
    district: District | None = None
    place: str | None = Field(None, max_length=120)
    address: str = Field("", max_length=200)
    urgent: bool = False
    lat: float | None = Field(None, ge=42.7, le=43.05)  # примерно границы Бишкека
    lon: float | None = Field(None, ge=74.4, le=74.8)
    approx: Literal["pl", "pick"] = "pl"

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _phone(v)


class CallPatch(BaseModel):
    status: Status
    volunteer: str | None = Field(None, max_length=80)


class PhoneCheck(BaseModel):
    phone: str


# ---------- фото документов ----------
_PHOTO = re.compile(r"^data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$")
MAX_PHOTO = 3_000_000  # ~2 МБ картинки; сайт сжимает фото перед отправкой


def _photo(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    if len(v) > MAX_PHOTO or not _PHOTO.match(v):
        raise ValueError("Фото должно быть картинкой JPEG, PNG или WebP до 2 МБ.")
    return v


# ---------- нуждающиеся ----------
class RecipientIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str
    pin: str
    disability: Literal[1, 2, 3] | None = None
    doc_photo: str | None = None
    district: District
    place: str | None = Field(None, max_length=120)
    address: str = Field("", max_length=200)
    lat: float | None = Field(None, ge=42.7, le=43.05)
    lon: float | None = Field(None, ge=74.4, le=74.8)
    trusted_name: str | None = Field(None, max_length=80)
    trusted_phone: str | None = None
    registered_by: Literal["self", "relative", "operator"] = "self"
    password: str | None = Field(None, max_length=100)
    consent: bool

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str | None) -> str | None:
        return _password(v)

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Укажите имя.")
        return v

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _phone(v)

    @field_validator("trusted_phone")
    @classmethod
    def check_trusted_phone(cls, v: str | None) -> str | None:
        return _phone(v) if v and v.strip() else None

    @field_validator("pin")
    @classmethod
    def check_pin(cls, v: str) -> str:
        r = validate_pin(v)
        if not r.valid:
            raise ValueError(PIN_ERRORS[r.error or "length"])
        return "".join(ch for ch in v if ch.isdigit())

    @field_validator("doc_photo")
    @classmethod
    def check_photo(cls, v: str | None) -> str | None:
        return _photo(v)

    @field_validator("consent")
    @classmethod
    def check_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Нужно согласие на обработку данных.")
        return v

    @model_validator(mode="after")
    def check_eligible(self) -> "RecipientIn":
        if not validate_pin(self.pin).pensioner and not self.disability:
            raise ValueError(
                "Сервис помогает пенсионерам и людям с инвалидностью. "
                "По ПИН человек ещё не пенсионного возраста — укажите группу инвалидности."
            )
        if self.registered_by == "relative" and not (self.trusted_name and self.trusted_phone):
            raise ValueError("Если регистрирует родственник — укажите его имя и телефон.")
        return self


class RequestIn(BaseModel):
    """Просьба от зарегистрированного нуждающегося."""

    need: str = Field(min_length=3, max_length=1000)
    urgent: bool = False
    lat: float | None = Field(None, ge=42.7, le=43.05)
    lon: float | None = Field(None, ge=74.4, le=74.8)


# ---------- волонтёры: обучение и проверка ----------
class TrainingIn(BaseModel):
    answers: list[int] = Field(min_length=5, max_length=5)


class PhotoIn(BaseModel):
    photo: str

    @field_validator("photo")
    @classmethod
    def check_photo(cls, v: str) -> str:
        if not _photo(v):
            raise ValueError("Прикрепите фото документа.")
        return v


# ---------- координатор ----------
class Decision(BaseModel):
    decision: Literal["approve", "reject"]
    level: Literal["call", "doc"] = "call"


class CoordLogin(BaseModel):
    password: str = Field(min_length=1, max_length=200)


# ---------- семьи и партнёры ----------
class LeadIn(BaseModel):
    kind: Literal["family", "company", "gov"]
    name: str = Field(min_length=2, max_length=80)
    contact: str = Field(min_length=5, max_length=120)
    org: str | None = Field(None, max_length=120)
    message: str = Field("", max_length=1000)
    consent: bool

    @field_validator("contact")
    @classmethod
    def check_contact(cls, v: str) -> str:
        """Телефон Кыргызстана, международный номер (родственники за границей) или e-mail."""
        v = v.strip()
        if "@" in v:
            if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v):
                raise ValueError("Проверьте e-mail.")
            return v
        kg = validate_kg_phone(v)
        if kg.valid:
            return kg.e164
        digits = re.sub(r"\D", "", v)
        if v.startswith("+") and 8 <= len(digits) <= 15:
            return "+" + digits
        raise ValueError("Укажите телефон (+996… или международный номер с +) или e-mail.")

    @field_validator("consent")
    @classmethod
    def check_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Нужно согласие на обработку данных.")
        return v
