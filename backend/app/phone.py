"""Проверка телефонных номеров Кыргызстана.

Номер в Кыргызстане — это код страны +996 и 9 цифр (национальный номер).
Принимаем все привычные способы записи:

    +996 555 123 456     996555123456     00996555123456
    0555 123 456         0555 12-34-56    (0555) 12 34 56
    555 123 456

Мобильные номера начинаются с кодов операторов (первые две цифры
национального номера, см. MOBILE_PREFIXES). Городские — с цифры 3
(312 — Бишкек, 3xxx — регионы).

Эта же логика продублирована во фронтенде: frontend/js/phone.js.
Общие тестовые примеры: backend/tests/phone_cases.json.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

COUNTRY_CODE = "996"
NSN_LENGTH = 9  # длина номера без кода страны

# Первые две цифры мобильного номера (коды операторов O!, MegaCom, Beeline).
# Если появится новый код — достаточно добавить его сюда и в phone.js.
MOBILE_PREFIXES = frozenset(
    {"20", "22", "50", "51", "55", "56", "57", "70", "75", "77", "88", "99"}
)

_ALLOWED = re.compile(r"^\+?[\d\s\-().]+$")


@dataclass(frozen=True)
class PhoneResult:
    valid: bool
    e164: str | None = None  # +996555123456
    display: str | None = None  # +996 555 123 456
    kind: str | None = None  # "mobile" | "landline"
    error: str | None = None  # код ошибки: empty, chars, length, prefix


def _national(raw: str) -> str | None:
    """Достаёт 9-значный национальный номер или None."""
    digits = re.sub(r"\D", "", raw)
    plus = raw.strip().startswith("+")
    if plus:
        return digits[3:] if digits.startswith(COUNTRY_CODE) else None
    if digits.startswith("00" + COUNTRY_CODE):
        return digits[5:]
    if digits.startswith(COUNTRY_CODE) and len(digits) == 3 + NSN_LENGTH:
        return digits[3:]
    if digits.startswith("0"):  # местный формат 0XXX XXX XXX
        return digits[1:]
    return digits


def validate_kg_phone(raw: str | None) -> PhoneResult:
    """Проверяет номер и приводит его к виду +996XXXXXXXXX."""
    if raw is None or not raw.strip():
        return PhoneResult(False, error="empty")
    if not _ALLOWED.match(raw.strip()):
        return PhoneResult(False, error="chars")
    nsn = _national(raw)
    if nsn is None:  # например, +7 ... — номер другой страны
        return PhoneResult(False, error="country")
    if len(nsn) != NSN_LENGTH:
        return PhoneResult(False, error="length")
    if nsn[:2] in MOBILE_PREFIXES:
        kind = "mobile"
    elif nsn[0] == "3":
        kind = "landline"
    else:
        return PhoneResult(False, error="prefix")
    return PhoneResult(
        True,
        e164=f"+{COUNTRY_CODE}{nsn}",
        display=f"+{COUNTRY_CODE} {nsn[:3]} {nsn[3:6]} {nsn[6:]}",
        kind=kind,
    )


ERROR_TEXT = {
    "empty": "Укажите номер телефона.",
    "chars": "В номере могут быть только цифры, пробелы, «+», «-» и скобки.",
    "country": "Нужен номер Кыргызстана: он начинается с +996.",
    "length": "Номер должен содержать 9 цифр после +996 (или 10 цифр, начиная с 0).",
    "prefix": "Такого кода оператора нет в Кыргызстане. Проверьте первые цифры.",
}
