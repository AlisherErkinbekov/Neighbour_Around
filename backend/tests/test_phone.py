import json
from pathlib import Path

import pytest

from app.phone import validate_kg_phone

CASES = json.loads((Path(__file__).parent / "phone_cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("raw,e164,kind", CASES["valid"])
def test_valid(raw, e164, kind):
    r = validate_kg_phone(raw)
    assert r.valid, r
    assert r.e164 == e164
    assert r.kind == kind
    assert r.display == f"+996 {e164[4:7]} {e164[7:10]} {e164[10:]}"


@pytest.mark.parametrize("raw,error", CASES["invalid"])
def test_invalid(raw, error):
    r = validate_kg_phone(raw)
    assert not r.valid
    assert r.error == error


def test_none():
    assert validate_kg_phone(None).error == "empty"
