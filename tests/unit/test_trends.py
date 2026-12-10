from datetime import date

import polars as pl

from src.logic.trends import Change, category_trends, monthly_spending, recent_changes


def _spending(rows: list[tuple[int, int, str | None, float]]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "date": [date(y, m, 10) for y, m, _, _ in rows],
            "category": [c for _, _, c, _ in rows],
            "amount": [-a for _, _, _, a in rows],
        },
        schema={"date": pl.Date, "category": pl.Utf8, "amount": pl.Float64},
    )


def test_monthly_spending_ignores_savings_income_and_unclassified():
    df = _spending([(2026, 1, "Courses", 100.0), (2026, 1, "Épargne", 300.0), (2026, 1, None, 50.0)])
    df = pl.concat([df, pl.DataFrame({"date": [date(2026, 1, 2)], "category": ["Aides & CAF"], "amount": [250.0]})])
    assert monthly_spending(df) == {"Courses": {(2026, 1): 100.0}}


def test_recent_changes_compare_with_the_three_previous_months():
    df = _spending([
        (2026, 8, "Loisirs", 200.0), (2026, 9, "Loisirs", 180.0), (2026, 10, "Loisirs", 190.0),
        (2026, 11, "Loisirs", 280.0),
        (2026, 8, "Courses", 500.0), (2026, 9, "Courses", 510.0), (2026, 10, "Courses", 490.0),
        (2026, 11, "Courses", 515.0),  # +15 € : trop petit pour être signalé
        (2026, 8, "Transport", 410.0), (2026, 9, "Transport", 420.0), (2026, 10, "Transport", 400.0),
        (2026, 11, "Transport", 310.0),
    ])
    changes = recent_changes(df, 2026, 11)
    assert [c.category for c in changes] == ["Transport", "Loisirs"]
    loisirs = changes[1]
    assert loisirs.average == 190.0
    assert round(loisirs.pct) == 47
    assert loisirs.sentence(11) == (
        "**Loisirs : 280 €** en novembre, 90 € de plus que d'habitude (190 €)."
    )


def test_recent_changes_need_some_history():
    df = _spending([(2026, 11, "Loisirs", 280.0)])
    assert recent_changes(df, 2026, 11) == []


def test_new_category_has_no_percentage():
    change = Change("Voyages", 900.0, 0.0)
    assert change.pct is None
    assert change.sentence(11) == "**Voyages : 900 €** en novembre, rien les mois d'avant."


def test_category_trends_and_notes():
    df = _spending(
        [(2025, 12, "Abonnements", 95.0)]
        + [(2026, m, "Abonnements", v) for m, v in [(1, 95.0), (2, 95.0), (3, 120.0), (4, 140.0)]]
        + [(2026, m, "Loyer & prêt", 1100.0) for m in range(1, 5)]
        + [(2026, m, "Santé", v) for m, v in [(1, 60.0), (2, 120.0), (3, 40.0), (4, 80.0)]]
    )
    trends = category_trends(df, 2026, 4)
    assert [t.category for t in trends] == ["Loyer & prêt", "Abonnements", "Santé"]
    by_name = {t.category: t for t in trends}
    assert by_name["Abonnements"].months == [1, 2, 3, 4]
    assert by_name["Abonnements"].note() == "En hausse depuis 2 mois : 95 €, puis 120 €, puis 140 €."
    assert by_name["Loyer & prêt"].note() == "Stable : 1 100 € chaque mois."
    assert by_name["Santé"].note() == "Le mois le plus cher : février (120 €)."
    assert by_name["Abonnements"].average == (95 + 95 + 120) / 3
