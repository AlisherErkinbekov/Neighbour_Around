"""Схемы запросов: что сервер принимает и как проверяет."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .phone import ERROR_TEXT, validate_kg_phone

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


class VolunteerIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str
    districts: list[District] = Field(min_length=1)
    help: list[Help] = []
    days: list[Day] = Field(min_length=7, max_length=7)
    lang: Literal["ru", "ky"] = "ru"
    consent: bool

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
