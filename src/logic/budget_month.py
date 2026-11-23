"""Mois de rattachement : le mois de budget où une opération compte.

Par défaut, c'est le mois de sa date. Mais un salaire versé en avance (reçu le 28 octobre pour
payer novembre) compte dans le mois suivant : sinon octobre aurait deux salaires et novembre
aucun. La règle : catégorie dans NEXT_MONTH_CATEGORIES et reçu à partir du NEXT_MONTH_FROM_DAY.

La colonne counts_next_month force le choix pour une ligne (True / False) ; vide, la règle
s'applique. La date de l'opération n'est jamais modifiée.
"""

import polars as pl

from src.config import NEXT_MONTH_CATEGORIES, NEXT_MONTH_FROM_DAY

FORCED_COLUMN = "counts_next_month"


def _automatic() -> pl.Expr:
    return (
        pl.col("category").fill_null("").is_in(list(NEXT_MONTH_CATEGORIES))
        & (pl.col("amount") > 0)
        & (pl.col("date").dt.day() >= NEXT_MONTH_FROM_DAY)
    )


def add_budget_month(df: pl.DataFrame) -> pl.DataFrame:
    """Ajoute next_month (compte pour le mois suivant ?) et budget_date (une date du mois où
    l'opération compte : le 1er du mois suivant si décalée, sinon sa date)."""
    if FORCED_COLUMN in df.columns:
        forced = pl.col(FORCED_COLUMN).cast(pl.Boolean)
        next_month = pl.when(forced.is_not_null()).then(forced).otherwise(_automatic())
    else:
        next_month = _automatic()
    return df.with_columns(next_month.fill_null(False).alias("next_month")).with_columns(
        pl.when(pl.col("next_month"))
        .then(pl.col("date").dt.month_start().dt.offset_by("1mo"))
        .otherwise(pl.col("date"))
        .alias("budget_date")
    )


def in_budget_month(df: pl.DataFrame, year: int, month: int) -> pl.DataFrame:
    """Opérations qui comptent dans ce mois (selon leur mois de rattachement)."""
    if "budget_date" not in df.columns:
        df = add_budget_month(df)
    return df.filter(
        (pl.col("budget_date").dt.year() == year) & (pl.col("budget_date").dt.month() == month)
    )


def by_budget_month(df: pl.DataFrame) -> pl.DataFrame:
    """Même opérations, la date remplacée par le mois de rattachement : pour les calculs par mois
    (résumé, évolution, tableaux croisés) qui regroupent sur la colonne date."""
    if "budget_date" not in df.columns:
        df = add_budget_month(df)
    return df.with_columns(pl.col("budget_date").alias("date"))
