from datetime import date

import polars as pl
import pytest

from src.config import PARTICIPATION_LABEL
from src.logic.budget_month import add_budget_month, in_budget_month
from src.logic.household_budget import summarize
from src.logic.household_story import (
    HouseholdMonth,
    bruno_spending,
    charlotte_spending,
    household_month,
    month_sentence,
)


def _df(rows, **extra):
    data = {
        "date": [r[0] for r in rows],
        "amount": [r[1] for r in rows],
        "category": [r[2] for r in rows],
        "label": [r[3] if len(r) > 3 else "op" for r in rows],
        "is_exceptional": [False] * len(rows),
    }
    return pl.DataFrame(data, schema={"date": pl.Date, "amount": pl.Float64, "category": pl.Utf8,
                                      "label": pl.Utf8, "is_exceptional": pl.Boolean})


FOYER = _df([
    (date(2026, 10, 28), 1900.0, "Salaire Bruno"),       # compte pour novembre
    (date(2026, 11, 3), 1100.0, "Participation Charlotte"),
    (date(2026, 11, 5), -1250.0, "Loyer & prêt"),
    (date(2026, 11, 12), -620.0, "Courses"),
    (date(2026, 11, 20), -400.0, "Bruno (perso & épargne)"),
    (date(2026, 10, 20), -300.0, "Bruno (perso & épargne)"),
    (date(2026, 9, 20), -500.0, "Bruno (perso & épargne)"),
    (date(2026, 8, 20), -400.0, "Bruno (perso & épargne)"),
])


class TestMonth:
    def test_same_numbers_as_before(self):
        month_df = in_budget_month(add_budget_month(FOYER), 2026, 11)
        m = household_month(month_df)
        s = summarize(month_df)
        assert (m.put_in, m.common, m.bruno) == (3000.0, 1870.0, 400.0)
        assert m.rest == s["difference"] == 730.0

    def test_sentence(self):
        text = month_sentence(HouseholdMonth(3000, 2380, 400), "En novembre")
        assert text == (
            "En novembre, vous avez mis **:blue[3 000 €]** sur le compte commun. Les dépenses communes "
            "ont coûté **:orange[2 380 €]** et Bruno a utilisé **:orange[400 €]** pour lui. "
            "Il reste **:green[220 €]** de plus sur le compte."
        )

    def test_sentence_when_the_account_goes_down(self):
        text = month_sentence(HouseholdMonth(1000, 1300, 0), "En août")
        assert "Bruno" not in text
        assert "Le compte a baissé de **:orange[300 €]**" in text


class TestOwnSpending:
    def test_bruno_compared_to_three_months_before(self):
        b = bruno_spending(add_budget_month(FOYER), 2026, 11)
        assert b.total == 400.0
        assert b.average == pytest.approx(400.0)  # (300 + 500 + 400) / 3
        assert b.pct == pytest.approx(0.0)

    def test_bruno_without_history(self):
        b = bruno_spending(add_budget_month(FOYER), 2026, 8)
        assert b.total == 400.0 and b.average is None and b.pct is None

    def test_charlotte_without_savings_nor_participation(self):
        perso = _df([
            (date(2026, 11, 3), -1100.0, "Loyer & prêt", PARTICIPATION_LABEL),
            (date(2026, 11, 8), -300.0, "Courses"),
            (date(2026, 11, 9), -200.0, "Sorties & loisirs"),
            (date(2026, 11, 10), -100.0, "Transport"),
            (date(2026, 11, 11), -50.0, "Santé"),
            (date(2026, 11, 12), -500.0, "Épargne"),
            (date(2026, 10, 8), -600.0, "Courses"),
        ])
        c = charlotte_spending(perso, 2026, 11)
        assert c.total == 650.0
        assert c.lines == [("Courses", 300.0), ("Sorties & loisirs", 200.0), ("Transport", 100.0),
                           ("Autres", 50.0)]
        assert c.average == 600.0  # seul octobre existe avant novembre

    def test_charlotte_empty(self):
        assert charlotte_spending(_df([]), 2026, 11).total == 0.0
