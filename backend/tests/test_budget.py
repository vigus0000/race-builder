"""Cost of a car (contract section 9.3). The cases are shared with the frontend."""

import pytest

from contract_helpers import load_fixture

CASES = load_fixture("budget.json")["cases"]


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_shared_budget_case(case):
    from app.db.repositories.parts_catalog import PartRow
    from app.services.budget import quote

    parts = [PartRow(**row) for row in case["parts"]]

    result = quote(parts, case["car"], case["limit"])

    expected = case["expected"]
    assert result.total == pytest.approx(expected["total"], abs=1e-9)
    assert result.remaining == pytest.approx(expected["remaining"], abs=1e-9)
    assert result.over is expected["over"]
    assert list(result.invalid) == expected["invalid"]


def test_the_order_of_the_rows_does_not_matter():
    from app.db.repositories.parts_catalog import PartRow
    from app.services.budget import quote

    case = next(c for c in CASES if c["name"].startswith("an option that has no row"))
    parts = [PartRow(**row) for row in case["parts"]]

    assert quote(parts, case["car"], 100.0) == quote(parts[::-1], case["car"], 100.0)
