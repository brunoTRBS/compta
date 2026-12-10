from datetime import date

import polars as pl
import pytest

from src.logic.budget import compute_budget_summary, compute_cumulative_balance
from src.logic.personal_story import PersonalBudget, month_sentence, year_sentence


def _ops(rows: list[tuple[date, float, str | None]]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "date": [r[0] for r in rows],
            "amount": [r[1] for r in rows],
            "category": [r[2] for r in rows],
        },
        schema={"date": pl.Date, "amount": pl.Float64, "category": pl.Utf8},
    )


def _monthly(rows: list[tuple[int, int, float]], column: str) -> pl.DataFrame:
    return pl.DataFrame(
        {"year": [r[0] for r in rows], "month_num": [r[1] for r in rows], column: [r[2] for r in rows]},
        schema={"year": pl.Int32, "month_num": pl.Int32, column: pl.Float64},
    )


@pytest.fixture
def personal() -> pl.DataFrame:
    return _ops([
        (date(2026, 10, 2), 250.0, "Aides & CAF"),
        (date(2026, 10, 5), -1100.0, "Loyer & prêt"),
        (date(2026, 10, 9), -400.0, "Courses"),
        (date(2026, 11, 3), 250.0, "Aides & CAF"),
        (date(2026, 11, 4), -1100.0, "Loyer & prêt"),
        (date(2026, 11, 8), -520.0, "Courses"),
        (date(2026, 11, 12), -900.0, "Voyages"),
        (date(2026, 11, 20), 85.0, "Remboursement"),
        (date(2026, 11, 22), -100.0, "Épargne"),
        (date(2026, 11, 25), 40.0, None),
    ])


@pytest.fixture
def budget(personal) -> PersonalBudget:
    return PersonalBudget(
        personal,
        _monthly([(2026, 10, 2000.0), (2026, 11, -120.0)], "benefice"),
        _monthly([(2026, 11, 500.0)], "amount"),
        _monthly([(2026, 10, 200.0), (2026, 11, 300.0)], "amount"),
        (1000.0, 2026, 10),
    )


def test_month_story_splits_income_spending_and_savings(budget):
    story = budget.story(2026, 11)
    assert story.start == pytest.approx(1000 + 250 - 1500 + 2000 - 200)  # 1 550
    assert story.own_income == pytest.approx(290.0)  # CAF + non classé, sans le remboursement
    assert story.transfer_income == 500.0
    assert story.income == pytest.approx(790.0)  # Phi Rising a coûté : pas dans les rentrées
    assert story.expenses_gross == pytest.approx(2520.0)
    assert story.reimbursed == 85.0
    assert story.business_cost == 120.0
    assert story.spent == pytest.approx(2520 - 85 + 120)
    assert story.saved == pytest.approx(400.0)
    assert story.end == pytest.approx(story.start + story.income - story.spent - story.saved)
    assert ("Pas encore classé", 40.0) in story.income_by_category


def test_end_of_month_is_unchanged_from_the_previous_page(budget, personal):
    """Le résultat et la fin de mois sont ceux que la page calculait avant la refonte."""
    df = personal.filter(pl.col("date").dt.month() == 11)
    summary = compute_budget_summary(df, 2026, 11)
    savings_category = 100.0
    phi, transfer_in, savings_transfer = -120.0, 500.0, 300.0
    difference = summary["income"] + phi + transfer_in - summary["expenses"] - savings_transfer
    extra = _monthly(
        [(2026, 10, 2000.0 - 200.0), (2026, 11, phi + transfer_in - savings_transfer)], "benefice"
    )
    start = compute_cumulative_balance(personal, 2026, 11, extra_monthly_benefice=extra, opening_balance=1000.0)

    story = budget.story(2026, 11)
    assert story.result == pytest.approx(difference)
    assert story.end == pytest.approx(start + difference)
    assert story.spent - story.business_cost == pytest.approx(summary["expenses"] - savings_category)


def test_opening_balance_only_counts_from_the_first_tracked_month(budget):
    assert budget.story(2026, 9).start == 0.0
    assert budget.story(2026, 10).start == 1000.0


def test_year_starts_at_the_first_tracked_month(budget):
    months = [s.month for s in budget.year(2026, 11)]
    assert months == [10, 11]


def test_month_sentence(budget):
    text = month_sentence(budget.story(2026, 10))
    assert text.startswith("En octobre, il est rentré **:blue[2 250 €]**")
    assert "tu as mis **:green[200 €]** de côté" in text
    assert "Tu finis le mois avec **550 € de plus** qu'au début." in text


def test_month_sentence_in_progress_and_loss(budget):
    text = month_sentence(budget.story(2026, 11), in_progress=True)
    assert text.startswith("Depuis le 1er novembre")
    assert "de moins** qu'au début du mois" in text


def test_year_sentence(budget):
    text = year_sentence(budget.year(2026, 11))
    assert text.startswith("Depuis octobre, il est rentré")
    assert year_sentence([]) == "Pas encore de données sur cette année."
