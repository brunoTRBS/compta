"""Remboursements : une rentrée « Remboursement » réduit les dépenses au lieu de gonfler les revenus.

Exemple : tu avances 900 € pour des vacances entre amis, ils te rendent 450 €. Tes dépenses du
mois sont de 450 €, et tes revenus ne bougent pas. Le reste de l'argent (solde, reste du mois)
est le même qu'en comptant le remboursement comme un revenu.
"""

import polars as pl

from src.config import REIMBURSEMENT_CATEGORY


def reimbursed_amount(df: pl.DataFrame) -> float:
    """Total des remboursements reçus dans ces opérations (montant positif)."""
    if df.is_empty() or "category" not in df.columns:
        return 0.0
    received = df.filter((pl.col("amount") > 0) & (pl.col("category") == REIMBURSEMENT_CATEGORY))
    return round(float(received["amount"].sum() or 0.0), 2)
