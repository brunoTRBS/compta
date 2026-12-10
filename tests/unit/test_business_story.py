from datetime import date

import polars as pl
import pytest

from src.config import BusinessId
from src.logic.business_story import (
    PayYourself,
    Totals,
    business_months,
    change_pct,
    empty_month,
    fixed_costs,
    income_by_category,
    last_paid,
    month_sentence,
    totals,
    urssaf_pot,
    year_sentence,
)
from src.logic.revenue import monthly_benefice
from src.logic.urssaf_paid import paid_by_month

PHI = BusinessId.PHI_RISING


def _tx(rows):
    return pl.DataFrame(
        {
            "date": [r[0] for r in rows],
            "amount": [r[1] for r in rows],
            "category": [r[2] for r in rows],
            "label": [r[3] if len(r) > 3 else "op" for r in rows],
            "raw_label": [r[3] if len(r) > 3 else "op" for r in rows],
            "is_transfer": [False] * len(rows),
        },
        schema={"date": pl.Date, "amount": pl.Float64, "category": pl.Utf8, "label": pl.Utf8,
                "raw_label": pl.Utf8, "is_transfer": pl.Boolean},
    )


def _payments(rows):
    return pl.DataFrame(
        {"date": [r[0] for r in rows], "amount": [r[1] for r in rows],
         "urssaf_month": [r[2] if len(r) > 2 else None for r in rows]},
        schema={"date": pl.Date, "amount": pl.Float64, "urssaf_month": pl.Date},
    )


TX = _tx([
    (date(2026, 9, 5), 1000.0, "BNC"),
    (date(2026, 9, 10), -100.0, "Logiciels"),
    (date(2026, 10, 5), 2000.0, "BNC"),
    (date(2026, 10, 12), -300.0, "Formation"),
    (date(2026, 11, 3), 3000.0, "BNC"),
    (date(2026, 11, 20), 500.0, "BIC"),
])
PAY = _payments([(date(2026, 10, 30), -270.0)])  # paie septembre (estimé 280)


class TestBusinessMonths:
    def test_paid_replaces_estimate(self):
        months = business_months(TX, PAY, PHI)
        sept = months[(2026, 9)]
        assert sept.urssaf.is_paid and sept.urssaf.used == 270.0
        assert sept.result == 1000 - 270 - 100

    def test_estimate_when_not_paid(self):
        nov = business_months(TX, PAY, PHI)[(2026, 11)]
        assert nov.urssaf.used == pytest.approx(3000 * 0.28 + 500 * 0.27)
        assert nov.costs == 0.0

    def test_same_result_as_monthly_benefice(self):
        months = business_months(TX, PAY, PHI)
        bene = monthly_benefice(TX, PHI, paid_by_month(PAY))
        for row in bene.to_dicts():
            assert months[(row["year"], row["month_num"])].result == pytest.approx(row["benefice"])


class TestSentences:
    def test_month_estimated(self):
        m = business_months(TX, PAY, PHI)[(2026, 10)]
        text = month_sentence("Phi Rising", m)
        assert "En octobre, tes clients ont payé **:blue[2 000 €]**" in text
        assert "Il faut prévoir **:orange[560 €]** pour l'URSSAF" in text
        assert "a coûté **:orange[300 €]** de frais" in text
        assert "Phi Rising t'a donc rapporté **:green[1 140 €]**" in text

    def test_month_paid(self):
        text = month_sentence("Phi Rising", business_months(TX, PAY, PHI)[(2026, 9)])
        assert "L'URSSAF a prélevé **:orange[270 €]** pour ce mois-là" in text

    def test_month_without_clients_costs_money(self):
        m = business_months(_tx([(date(2026, 9, 10), -120.0, "Logiciels")]), None, PHI)[(2026, 9)]
        text = month_sentence("Phi Rising", m)
        assert "aucun client n'a payé" in text
        assert "L'activité a coûté **:orange[120 €]** de frais." in text
        assert "t'a donc coûté **:orange[120 €]**" in text

    def test_empty_month(self):
        assert "aucun client" in month_sentence("Booth in Lyon", empty_month(2026, 1))

    def test_year_compared(self):
        text = year_sentence("Phi Rising", 2026, 11, Totals(1180, 0, 0), Totals(1000, 0, 0))
        assert "Depuis janvier" in text and "**18 % de plus** qu'à la même période en 2025" in text

    def test_full_year_and_nothing_before(self):
        text = year_sentence("Phi Rising", 2025, 12, Totals(500, 100, 50), Totals())
        assert text.startswith("En 2025, tes clients ont payé **:blue[500 €]**.")
        assert "t'a rapporté **:green[350 €]**." in text


class TestYear:
    def test_totals_until_month(self):
        t = totals(business_months(TX, PAY, PHI), 2026, 10)
        assert t.paid_by_clients == 3000 and t.urssaf == 270 + 560 and t.costs == 400

    def test_change_pct(self):
        assert change_pct(150, 100) == 50 and change_pct(10, 0) is None

    def test_income_by_category(self):
        assert income_by_category(TX, 2026, 11) == {"BNC": 6000.0, "BIC": 500.0}
        assert income_by_category(TX, 2026, 9) == {"BNC": 1000.0}


class TestPot:
    def test_months_after_last_payment(self):
        months = business_months(TX, PAY, PHI)
        pot = urssaf_pot(months, date(2026, 11, 25))
        assert [(m.year, m.month) for m in pot] == [(2026, 10), (2026, 11)]
        assert last_paid(months, date(2026, 11, 25)).month == 9

    def test_without_any_payment_two_last_months(self):
        pot = urssaf_pot(business_months(TX, None, PHI), date(2026, 11, 25))
        assert [(m.year, m.month) for m in pot] == [(2026, 10), (2026, 11)]

    def test_paid_month_leaves_the_pot(self):
        pay = _payments([(date(2026, 10, 30), -270.0), (date(2026, 11, 28), -555.0)])
        pot = urssaf_pot(business_months(TX, pay, PHI), date(2026, 11, 29))
        assert [(m.year, m.month) for m in pot] == [(2026, 11)]

    def test_pay_yourself(self):
        assert PayYourself(4900, 1951, 250).amount == 4900 - 1951 - 250 - 250


class TestFixedCosts:
    def test_only_costs_seen_every_month(self):
        rows = []
        for month in (8, 9, 10):
            rows += [
                (date(2026, month, 3), -30.0, "Téléphone", "PRLV SFR"),
                (date(2026, month, 9), -6.0, "Frais Stripe", "STRIPE"),
            ]
        rows += [(date(2026, 9, 15), -400.0, "Formation", "FORMATION XYZ"),
                 (date(2026, 11, 3), -30.0, "Téléphone", "PRLV SFR")]
        found = fixed_costs(_tx(rows), date(2026, 11, 20))
        assert [(f.label, f.amount) for f in found] == [("SFR", 30.0)]

    def test_empty(self):
        assert fixed_costs(_tx([]), date(2026, 11, 20)) == []


def test_year_in_progress_in_december_says_since_january():
    text = year_sentence("Phi Rising", 2026, 12, Totals(100, 0, 0), Totals(), ongoing=True)
    assert text.startswith("Depuis janvier")
