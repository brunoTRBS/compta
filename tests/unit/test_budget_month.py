"""Tests du mois de rattachement (salaire reçu en fin de mois -> mois suivant)."""

from datetime import date

import polars as pl

from src.logic.budget_month import add_budget_month, by_budget_month, in_budget_month
from src.logic.household_budget import operation_changes


def _df(*rows, forced: bool = False):
    data = [
        {"id": f"t{i}", "date": d, "amount": amount, "category": category,
         **({"counts_next_month": force} if forced else {})}
        for i, (d, amount, category, *rest) in enumerate(rows)
        for force in [rest[0] if rest else None]
    ]
    schema = {"id": pl.Utf8, "date": pl.Date, "amount": pl.Float64, "category": pl.Utf8}
    if forced:
        schema["counts_next_month"] = pl.Boolean
    return pl.DataFrame(data, schema=schema)


def test_late_salary_counts_for_next_month():
    out = add_budget_month(_df((date(2026, 10, 28), 2614.12, "Salaire Bruno")))
    assert out["next_month"].to_list() == [True]
    assert out["budget_date"].to_list() == [date(2026, 11, 1)]
    assert out["date"].to_list() == [date(2026, 10, 28)]  # la date réelle ne bouge pas


def test_december_salary_counts_for_january():
    out = add_budget_month(_df((date(2026, 12, 29), 2614.12, "Salaire Bruno")))
    assert out["budget_date"].to_list() == [date(2027, 1, 1)]


def test_early_salary_stays_in_its_month():
    out = add_budget_month(_df((date(2026, 11, 2), 2614.12, "Salaire Bruno")))
    assert out["next_month"].to_list() == [False]
    assert out["budget_date"].to_list() == [date(2026, 11, 2)]


def test_other_operations_stay_in_their_month():
    out = add_budget_month(_df(
        (date(2026, 10, 28), -45.0, "Courses"),
        (date(2026, 10, 28), 950.0, "Participation Charlotte"),
        (date(2026, 10, 28), -100.0, "Salaire Bruno"),  # une sortie n'est jamais décalée
        (date(2026, 10, 28), 10.0, None),
    ))
    assert out["next_month"].to_list() == [False, False, False, False]


def test_forced_choice_wins_over_rule():
    out = add_budget_month(_df(
        (date(2026, 10, 28), 2614.12, "Salaire Bruno", False),  # forcé dans son mois
        (date(2026, 10, 30), 500.0, "Prime", True),             # forcé au mois suivant
        (date(2026, 10, 29), 2614.12, "Salaire Bruno", None),   # automatique
        forced=True,
    ))
    assert out["next_month"].to_list() == [False, True, True]


def test_in_budget_month_moves_salary_to_november():
    df = _df(
        (date(2026, 9, 29), 2600.0, "Salaire Bruno"),
        (date(2026, 10, 5), -45.0, "Courses"),
        (date(2026, 10, 28), 2614.12, "Salaire Bruno"),
    )
    october = in_budget_month(df, 2026, 10)
    assert october["amount"].to_list() == [2600.0, -45.0]
    assert in_budget_month(df, 2026, 11)["amount"].to_list() == [2614.12]


def test_by_budget_month_replaces_date_for_monthly_totals():
    out = by_budget_month(_df((date(2026, 10, 28), 2614.12, "Salaire Bruno")))
    assert out["date"].to_list() == [date(2026, 11, 1)]


def test_empty_frame():
    out = add_budget_month(_df())
    assert out.is_empty()
    assert {"next_month", "budget_date"} <= set(out.columns)


def _original(**kw):
    return {"label": "DATALYO SALAIRE", "category": "Salaire Bruno", "is_exceptional": False,
            "next_month": True, **kw}


def _edited(**kw):
    return {"Libellé": "DATALYO SALAIRE", "Catégorie": "Salaire Bruno",
            "Ne pas compter dans le mois": False, "Compte pour le mois suivant": True, **kw}


def test_unchanged_checkbox_saves_nothing():
    assert operation_changes(_original(), _edited()) == {}


def test_unchecking_forces_its_own_month():
    changes = operation_changes(_original(), _edited(**{"Compte pour le mois suivant": False}))
    assert changes == {"counts_next_month": False}


def test_checking_forces_next_month():
    changes = operation_changes(_original(next_month=False), _edited())
    assert changes == {"counts_next_month": True}
