"""Tests du coût des projets et des remboursements."""

from datetime import date

import polars as pl
import pytest

from src.logic.budget import compute_budget_summary
from src.logic.household_budget import contributions, summarize
from src.logic.projects import clean_project, project_costs, project_names
from src.logic.reimbursements import reimbursed_amount


def _df(*rows):
    return pl.DataFrame(
        [{"id": str(i), "date": r[0], "amount": r[1], "category": r[2], "project": r[3],
          "is_transfer": r[4] if len(r) > 4 else False} for i, r in enumerate(rows)],
        schema_overrides={"category": pl.Utf8, "project": pl.Utf8},
    )


VACANCES = "Vacances août"
HOLIDAYS = _df(
    (date(2026, 8, 10), -200.0, "Restaurants & bars", VACANCES),
    (date(2026, 8, 12), -900.0, "Voyages", VACANCES),
    (date(2026, 8, 20), 300.0, "Remboursement", VACANCES),
    (date(2026, 8, 22), 150.0, "Remboursement", VACANCES),
    (date(2026, 8, 25), -50.0, "Courses", None),
)


class TestProjectCosts:
    def test_net_cost_is_spent_minus_returned(self):
        table = project_costs(HOLIDAYS)
        assert table.height == 1
        row = table.row(0, named=True)
        assert row["Projet"] == VACANCES and row["Opérations"] == 4
        assert row["Dépensé"] == 1100.0 and row["Remboursé"] == 450.0 and row["Coût net"] == 650.0
        assert (row["Du"], row["Au"]) == (date(2026, 8, 10), date(2026, 8, 22))

    def test_transfers_and_untagged_lines_are_left_out(self):
        df = _df((date(2026, 8, 1), -500.0, None, VACANCES, True), (date(2026, 8, 2), -10.0, None, None))
        assert project_costs(df).is_empty()

    def test_most_recent_project_first(self):
        df = _df((date(2026, 1, 5), -10.0, None, "Mariage"), (date(2026, 8, 5), -10.0, None, VACANCES))
        assert project_costs(df)["Projet"].to_list() == [VACANCES, "Mariage"]

    def test_empty(self):
        assert project_costs(pl.DataFrame()).is_empty()

    def test_names_by_usage_and_cleaning(self):
        assert project_names(HOLIDAYS) == [VACANCES]
        assert clean_project("  Vacances   août ") == "Vacances août"
        assert clean_project("   ") is None and clean_project(None) is None


class TestReimbursementsNetAgainstExpenses:
    def test_budget_summary_keeps_income_and_reduces_expenses(self):
        df = HOLIDAYS.filter(pl.col("project").is_not_null()).with_columns(
            pl.lit(None).cast(pl.Utf8).alias("x")
        ).drop("x")
        result = compute_budget_summary(df, 2026, 8)
        assert result["income"] == 0.0
        assert result["expenses"] == pytest.approx(650.0)   # 1 100 dépensés − 450 remboursés
        assert result["reimbursed"] == 450.0
        assert result["savings"] == pytest.approx(-650.0)   # la différence ne change pas

    def test_other_income_is_still_income(self):
        df = _df((date(2026, 8, 1), 2000.0, "CAF", None), (date(2026, 8, 2), -100.0, "Courses", None),
                 (date(2026, 8, 3), 40.0, "Remboursement", None))
        result = compute_budget_summary(df, 2026, 8)
        assert result["income"] == 2000.0 and result["expenses"] == 60.0

    def test_reimbursed_amount_ignores_expenses_and_other_categories(self):
        assert reimbursed_amount(HOLIDAYS) == 450.0
        assert reimbursed_amount(pl.DataFrame()) == 0.0

    def test_household_summary_and_contributions(self):
        df = _df((date(2026, 8, 1), 3000.0, "Salaire Bruno", None), (date(2026, 8, 2), -500.0, "Voyages", None),
                 (date(2026, 8, 3), 200.0, "Remboursement", None))
        result = summarize(df)
        assert result["income"] == 3000.0 and result["common_expenses"] == 300.0
        assert result["reimbursed"] == 200.0
        assert result["difference"] == pytest.approx(2700.0)  # inchangé : 3 200 − 500
        assert contributions(df)["category"].to_list() == ["Salaire Bruno"]
