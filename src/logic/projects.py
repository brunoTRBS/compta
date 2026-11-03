"""Coût des projets : tout ce qu'un projet (« Vacances août ») a coûté, tous comptes et budgets confondus.

Une opération reçoit une étiquette « projet » ; le coût net d'un projet est ce qui a été dépensé
moins ce qui a été rendu (remboursements d'amis, ventes…). Les virements entre tes comptes n'en
font pas partie.
"""

import polars as pl

from src.config import IGNORED_CATEGORY

PROJECT_COLUMNS = ("Projet", "Opérations", "Du", "Au", "Dépensé", "Remboursé", "Coût net")


def clean_project(name: str | None) -> str | None:
    """Nom de projet nettoyé (espaces en trop retirés) ; None si vide."""
    cleaned = " ".join((name or "").split())
    return cleaned or None


def project_names(df: pl.DataFrame) -> list[str]:
    """Les projets déjà utilisés, du plus utilisé au moins utilisé (pour les proposer en choix)."""
    if df.is_empty() or "project" not in df.columns:
        return []
    counts = (
        df.filter(pl.col("project").is_not_null() & (pl.col("project") != ""))
        .group_by("project").agg(pl.len().alias("n")).sort(["n", "project"], descending=[True, False])
    )
    return counts["project"].to_list()


def project_costs(df: pl.DataFrame) -> pl.DataFrame:
    """Une ligne par projet : opérations, dates, dépensé, remboursé, coût net (le plus récent d'abord).

    Args:
        df: opérations avec date, amount, project, is_transfer (virements exclus).
    """
    schema = {"Projet": pl.Utf8, "Opérations": pl.UInt32, "Du": pl.Date, "Au": pl.Date,
              "Dépensé": pl.Float64, "Remboursé": pl.Float64, "Coût net": pl.Float64}
    if df.is_empty() or "project" not in df.columns:
        return pl.DataFrame(schema=schema)
    tagged = df.filter(
        pl.col("project").is_not_null() & (pl.col("project") != "")
        & ~pl.col("is_transfer").fill_null(False)
        & (pl.col("category").fill_null("") != IGNORED_CATEGORY)
    )
    if tagged.is_empty():
        return pl.DataFrame(schema=schema)
    return (
        tagged.group_by("project")
        .agg(
            pl.len().alias("Opérations"),
            pl.col("date").min().alias("Du"),
            pl.col("date").max().alias("Au"),
            (-pl.col("amount").filter(pl.col("amount") < 0).sum()).round(2).alias("Dépensé"),
            pl.col("amount").filter(pl.col("amount") > 0).sum().round(2).alias("Remboursé"),
        )
        .with_columns((pl.col("Dépensé") - pl.col("Remboursé")).round(2).alias("Coût net"))
        .rename({"project": "Projet"})
        .sort("Au", descending=True)
    )
