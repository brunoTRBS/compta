from datetime import date

import polars as pl
import pytest

from src.config import BusinessId
from src.logic.revenue import compute_ytd_summary, monthly_benefice
from src.logic.urssaf_paid import (
    UrssafMonth,
    covered_month,
    paid_by_month,
    still_to_pay,
    urssaf_months,
)

PHI = BusinessId.PHI_RISING


def _ops(rows: list[tuple[date, float, str]]) -> pl.DataFrame:
    return pl.DataFrame(
        {"date": [r[0] for r in rows], "amount": [r[1] for r in rows], "category": [r[2] for r in rows]},
        schema={"date": pl.Date, "amount": pl.Float64, "category": pl.Utf8},
    )


def _payments(rows: list[tuple[date, float, date | None]]) -> pl.DataFrame:
    return pl.DataFrame(
        {"date": [r[0] for r in rows], "amount": [r[1] for r in rows], "urssaf_month": [r[2] for r in rows]},
        schema={"date": pl.Date, "amount": pl.Float64, "urssaf_month": pl.Date},
    )


@pytest.fixture
def phi() -> pl.DataFrame:
    # Août : 2 200 € de BNC ; novembre : deux clients (1 000 € puis 2 770 €)
    return _ops([
        (date(2026, 8, 10), 2200.0, "BNC"),
        (date(2026, 8, 20), -184.0, "Matériel & prestataires"),
        (date(2026, 11, 5), 1000.0, "BNC"),
        (date(2026, 11, 20), 2770.0, "BNC"),
    ])


class TestCoveredMonth:
    def test_a_payment_pays_the_month_before(self):
        assert covered_month(date(2026, 9, 30)) == (2026, 8)

    def test_january_pays_december_of_the_year_before(self):
        assert covered_month(date(2027, 1, 3)) == (2026, 12)

    def test_the_month_can_be_corrected(self):
        assert covered_month(date(2026, 12, 2), date(2026, 10, 1)) == (2026, 10)


def test_paid_by_month_adds_lines_of_the_same_month():
    payments = _payments([
        (date(2026, 9, 30), -600.0, None),
        (date(2026, 9, 30), -10.0, None),  # majoration payée à part
        (date(2026, 12, 2), -895.0, date(2026, 10, 1)),
    ])
    assert paid_by_month(payments) == {(2026, 8): 610.0, (2026, 10): 895.0}
    assert paid_by_month(None) == {}


class TestRealPaymentReplacesTheEstimate:
    def test_estimate_grows_with_each_client_payment(self, phi):
        first = phi.filter(pl.col("date") <= date(2026, 11, 5))
        assert compute_ytd_summary(first.filter(pl.col("date").dt.month() == 11), PHI, 2026)[
            "total_charges"] == pytest.approx(280.0)
        november = phi.filter(pl.col("date").dt.month() == 11)
        assert compute_ytd_summary(november, PHI, 2026)["total_charges"] == pytest.approx(1055.6)

    def test_paid_amount_replaces_the_estimate(self, phi):
        august = phi.filter(pl.col("date").dt.month() == 8)
        estimated = compute_ytd_summary(august, PHI, 2026)
        paid = compute_ytd_summary(august, PHI, 2026, urssaf_paid=610.0)
        assert estimated["total_charges"] == pytest.approx(616.0)
        assert paid["total_charges"] == 610.0
        assert paid["urssaf_estimated"] == pytest.approx(616.0)
        assert paid["net_margin"] == pytest.approx(2200 - 184 - 610)
        assert paid["net_margin"] - estimated["net_margin"] == pytest.approx(6.0)

    def test_monthly_benefice_uses_the_payment_of_the_following_month(self, phi):
        paid = paid_by_month(_payments([(date(2026, 9, 30), -610.0, None)]))
        by_month = {
            (r["year"], r["month_num"]): r["benefice"]
            for r in monthly_benefice(phi, PHI, paid).to_dicts()
        }
        assert by_month[(2026, 8)] == pytest.approx(1406.0)
        assert by_month[(2026, 11)] == pytest.approx(3770 - 1055.6)

    def test_monthly_benefice_without_payments_is_unchanged(self, phi):
        assert monthly_benefice(phi, PHI).equals(monthly_benefice(phi, PHI, {}))

    def test_a_payment_without_any_operation_still_counts(self):
        paid = {(2026, 7): 120.0}
        rows = monthly_benefice(_ops([]), PHI, paid).to_dicts()
        assert rows == [{"year": 2026, "month_num": 7, "benefice": -120.0}]


def test_urssaf_months_and_what_is_still_to_pay(phi):
    payments = _payments([(date(2026, 9, 30), -610.0, None)])
    months = urssaf_months(phi, payments, PHI)
    assert [(m.year, m.month) for m in months] == [(2026, 8), (2026, 11)]
    august, november = months
    assert august.is_paid and august.used == 610.0 and august.gap == pytest.approx(-6.0)
    assert august.payment_dates == [date(2026, 9, 30)]
    assert not november.is_paid and november.used == pytest.approx(1055.6)
    assert still_to_pay(months) == [november]


def test_month_without_estimate_is_not_still_to_pay():
    assert still_to_pay([UrssafMonth(2026, 7, 0.0)]) == []
