"""Проверка ПИН (персонального идентификационного номера) Кыргызстана.

ПИН — 14 цифр, он есть в паспорте (ID-карте):
    1-я цифра      — пол: 1 — женский, 2 — мужской
    2–9-я цифры    — дата рождения ДДММГГГГ
    10–14-я цифры  — порядковый номер

По ПИН сайт сам узнаёт возраст и определяет, достиг ли человек пенсионного
возраста (в Кыргызстане: мужчины — 63 года, женщины — 58 лет).
Та же логика — во фронтенде: frontend/js/pin.js. Тесты: backend/tests/pin_cases.json.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

PENSION_AGE = {"m": 63, "f": 58}


@dataclass(frozen=True)
class PinResult:
    valid: bool
    gender: str | None = None  # "m" | "f"
    birth: date | None = None
    age: int | None = None
    pensioner: bool = False
    error: str | None = None  # empty | length | gender | date


def age_on(birth: date, today: date) -> int:
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))


def validate_pin(raw: str | None, today: date | None = None) -> PinResult:
    today = today or date.today()
    if raw is None or not raw.strip():
        return PinResult(False, error="empty")
    digits = re.sub(r"[\s\-]", "", raw)
    if not digits.isdigit() or len(digits) != 14:
        return PinResult(False, error="length")
    gender = {"1": "f", "2": "m"}.get(digits[0])
    if not gender:
        return PinResult(False, error="gender")
    try:
        birth = date(int(digits[5:9]), int(digits[3:5]), int(digits[1:3]))
    except ValueError:
        return PinResult(False, error="date")
    age = age_on(birth, today)
    if birth > today or birth.year < 1900 or age > 120:
        return PinResult(False, error="date")
    return PinResult(True, gender, birth, age, age >= PENSION_AGE[gender])


ERROR_TEXT = {
    "empty": "Укажите ПИН из паспорта.",
    "length": "ПИН — это 14 цифр, он есть в паспорте.",
    "gender": "ПИН начинается с 1 или 2. Проверьте первую цифру.",
    "date": "В ПИН неверная дата рождения. Проверьте цифры со 2-й по 9-ю.",
}
