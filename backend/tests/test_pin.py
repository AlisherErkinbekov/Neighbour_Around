import json
from datetime import date
from pathlib import Path

import pytest

from app.pin import validate_pin

CASES = json.loads((Path(__file__).parent / "pin_cases.json").read_text(encoding="utf-8"))
TODAY = date.fromisoformat(CASES["today"])


@pytest.mark.parametrize("raw,gender,birth,age,pens", CASES["valid"])
def test_valid(raw, gender, birth, age, pens):
    r = validate_pin(raw, TODAY)
    assert r.valid, r
    assert (r.gender, r.birth.isoformat(), r.age, r.pensioner) == (gender, birth, age, pens)


@pytest.mark.parametrize("raw,error", CASES["invalid"])
def test_invalid(raw, error):
    r = validate_pin(raw, TODAY)
    assert not r.valid and r.error == error
