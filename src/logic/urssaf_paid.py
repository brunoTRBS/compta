"""L'URSSAF vraiment prélevée remplace l'estimation du mois qu'elle paie.

Pendant le mois, l'URSSAF est estimée à chaque paiement client (taux de chaque catégorie de
revenu) et retirée tout de suite de ce que l'activité t'a rapporté. Quand l'URSSAF prélève (ligne
classée « URSSAF prélevée » sur le compte pro), le montant prélevé remplace l'estimation de ce mois.

La déclaration est mensuelle : un prélèvement paie le mois d'avant (prélevé le 30 novembre → paie
octobre). La colonne urssaf_month corrige une ligne qui ne suit pas cette règle (prélèvement en
retard, régularisation…). Le prélèvement n'est jamais une dépense de plus : il n'est compté qu'une
fois, à la place de l'estimation.
"""

from dataclasses import dataclass, field
from datetime import date

import polars as pl

from src.config import BusinessId
from src.logic.revenue import compute_ytd_summary

Month = tuple[int, int]


def covered_month(payment_date: date, urssaf_month: date | None = None) -> Month:
    """Le mois que paie un prélèvement : celui de urssaf_month s'il est rempli, sinon le mois d'avant."""
    if urssaf_month is not None:
        return urssaf_month.year, urssaf_month.month
    if payment_date.month == 1:
        return payment_date.year - 1, 12
    return payment_date.year, payment_date.month - 1


def paid_by_month(payments: pl.DataFrame | None) -> dict[Month, float]:
    """{(année, mois payé): montant prélevé} (montants positifs, plusieurs lignes additionnées)."""
    if payments is None or payments.is_empty():
        return {}
    has_override = "urssaf_month" in payments.columns
    paid: dict[Month, float] = {}
    for row in payments.to_dicts():
        month = covered_month(row["date"], row.get("urssaf_month") if has_override else None)
        paid[month] = round(paid.get(month, 0.0) + abs(float(row["amount"])), 2)
    return paid


@dataclass(frozen=True)
class UrssafMonth:
    """L'URSSAF d'un mois : estimée, et prélevée si le prélèvement est arrivé."""

    year: int
    month: int
    estimated: float
    paid: float | None = None
    payment_dates: list[date] = field(default_factory=list)

    @property
    def is_paid(self) -> bool:
        return self.paid is not None

    @property
    def used(self) -> float:
        """Le montant compté : le prélevé s'il existe, sinon l'estimation."""
        return self.paid if self.paid is not None else self.estimated

    @property
    def gap(self) -> float:
        """Prélevé − estimé (positif : l'URSSAF a pris plus que prévu). 0 tant que rien n'est prélevé."""
        return round(self.paid - self.estimated, 2) if self.paid is not None else 0.0


def urssaf_months(
    transactions: pl.DataFrame, payments: pl.DataFrame | None, business_id: BusinessId,
) -> list[UrssafMonth]:
    """L'URSSAF de chaque mois d'une activité, du plus ancien au plus récent.

    Args:
        transactions: les opérations de l'activité (sans les prélèvements URSSAF).
        payments: les lignes « URSSAF prélevée » de l'activité (date, amount, urssaf_month).
    """
    paid = paid_by_month(payments)
    dates: dict[Month, list[date]] = {}
    if payments is not None and not payments.is_empty():
        has_override = "urssaf_month" in payments.columns
        for row in payments.to_dicts():
            month = covered_month(row["date"], row.get("urssaf_month") if has_override else None)
            dates.setdefault(month, []).append(row["date"])

    months: set[Month] = set(paid)
    if not transactions.is_empty():
        months |= {
            (d.year, d.month) for d in transactions["date"].to_list()
        }

    result = []
    for year, month in sorted(months):
        if transactions.is_empty():
            estimated = 0.0
        else:
            month_df = transactions.filter(
                (pl.col("date").dt.year() == year) & (pl.col("date").dt.month() == month)
            )
            estimated = (
                compute_ytd_summary(month_df, business_id, year)["total_charges"]
                if not month_df.is_empty() else 0.0
            )
        result.append(UrssafMonth(year, month, estimated, paid.get((year, month)),
                                  sorted(dates.get((year, month), []))))
    return result


def still_to_pay(months: list[UrssafMonth]) -> list[UrssafMonth]:
    """Les mois dont l'URSSAF est estimée mais pas encore prélevée (la cagnotte URSSAF)."""
    return [m for m in months if not m.is_paid and m.estimated > 0]
