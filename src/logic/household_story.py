"""Le budget du foyer raconté simplement : ce que vous avez mis sur le compte commun, ce que les
dépenses communes ont coûté, ce que Bruno a utilisé pour lui, et ce qu'il reste.

Et, à côté, ce que chacun dépense pour soi : Charlotte sur ses comptes perso (comme dans Mon budget,
sans l'épargne ni sa participation au foyer), Bruno seulement sur le compte commun (ses autres
comptes ne sont pas dans l'appli).
"""

from dataclasses import dataclass

import polars as pl

from src.config import PARTICIPATION_LABEL
from src.logic.budget_month import in_budget_month
from src.logic.household_budget import _is_non_common, summarize
from src.logic.trends import WINDOW, monthly_spending
from src.logic.wording import eur, month_name

Month = tuple[int, int]


def _shift(year: int, month: int, delta: int) -> Month:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


@dataclass(frozen=True)
class HouseholdMonth:
    """Un mois du compte commun. Montants positifs ; le sens est porté par les mots."""

    put_in: float
    common: float
    bruno: float
    reimbursed: float = 0.0

    @property
    def rest(self) -> float:
        """Ce qui reste en plus sur le compte (négatif : ce qui manque)."""
        return round(self.put_in - self.common - self.bruno, 2)


def household_month(df: pl.DataFrame) -> HouseholdMonth:
    """Les totaux d'une période, à partir des opérations régulières (même calcul qu'avant)."""
    s = summarize(df)
    return HouseholdMonth(s["income"], s["common_expenses"], s["non_common"], s["reimbursed"])


def month_sentence(m: HouseholdMonth, when: str) -> str:
    """« En novembre, vous avez mis 3 000 € sur le compte commun. Les dépenses communes ont coûté… »

    when : « En novembre », « En 2026 », « Depuis janvier »…
    """
    if m.put_in < 0.5:
        parts = [f"{when}, rien n'a été mis sur le compte commun."]
    else:
        parts = [f"{when}, vous avez mis **:blue[{eur(m.put_in)}]** sur le compte commun."]
    spent = f"Les dépenses communes ont coûté **:orange[{eur(m.common)}]**"
    if m.bruno >= 0.5:
        spent += f" et Bruno a utilisé **:orange[{eur(m.bruno)}]** pour lui"
    parts.append(spent + ".")
    if abs(m.rest) < 0.5:
        parts.append("Le compte est revenu au même niveau.")
    elif m.rest > 0:
        parts.append(f"Il reste **:green[{eur(m.rest)}]** de plus sur le compte.")
    else:
        parts.append(f"Le compte a baissé de **:orange[{eur(m.rest)}]** : il est sorti plus que ce qui est rentré.")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Ce que chacun dépense pour soi
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class OwnSpending:
    """Ce qu'une personne a dépensé pour elle un mois donné, comparé à la moyenne des 3 mois d'avant."""

    total: float
    average: float | None
    lines: list[tuple[str, float]]

    @property
    def pct(self) -> float | None:
        if not self.average:
            return None
        return (self.total - self.average) / self.average * 100


def _average(by_month: dict[Month, float], year: int, month: int, first: Month | None) -> float | None:
    """Moyenne des 3 mois d'avant (seulement ceux où il y a des données) ; None sans historique."""
    before = [_shift(year, month, -k) for k in range(1, WINDOW + 1)]
    if first is not None:
        before = [ym for ym in before if ym >= first]
    if not before:
        return None
    return sum(by_month.get(ym, 0.0) for ym in before) / len(before)


def charlotte_spending(personal: pl.DataFrame, year: int, month: int, top: int = 3) -> OwnSpending:
    """Les dépenses perso de Charlotte (tous ses comptes perso), sans l'épargne ni sa participation
    au foyer (elle est déjà comptée dans « vous avez mis »)."""
    if personal.is_empty():
        return OwnSpending(0.0, None, [])
    own = personal.filter(pl.col("label").fill_null("") != PARTICIPATION_LABEL)
    if "is_exceptional" in own.columns:
        own = own.filter(~pl.col("is_exceptional").fill_null(False))
    by_category = monthly_spending(own)

    by_month: dict[Month, float] = {}
    for months in by_category.values():
        for ym, amount in months.items():
            by_month[ym] = by_month.get(ym, 0.0) + amount
    first = min(by_month) if by_month else None

    current = sorted(
        ((category, months.get((year, month), 0.0)) for category, months in by_category.items()),
        key=lambda item: item[1], reverse=True,
    )
    current = [(c, round(v, 2)) for c, v in current if v >= 0.5]
    lines = current[:top]
    others = sum(v for _, v in current[top:])
    if others >= 0.5:
        lines.append(("Autres", round(others, 2)))
    return OwnSpending(round(by_month.get((year, month), 0.0), 2),
                       _average(by_month, year, month, first), lines)


def bruno_spending(household_regular: pl.DataFrame, year: int, month: int) -> OwnSpending:
    """Ce que Bruno a utilisé pour lui sur le compte commun (une seule catégorie)."""
    if household_regular.is_empty():
        return OwnSpending(0.0, None, [])

    def spent(y: int, m: int) -> float:
        rows = in_budget_month(household_regular, y, m).filter((pl.col("amount") < 0) & _is_non_common())
        return abs(float(rows["amount"].sum() or 0.0))

    first_date = household_regular["date"].min()
    first = (first_date.year, first_date.month)
    months = [_shift(year, month, -k) for k in range(0, WINDOW + 1)]
    by_month = {ym: spent(*ym) for ym in months if ym >= first}
    total = round(by_month.get((year, month), 0.0), 2)
    lines = [("Perso & épargne (une seule catégorie)", total)] if total >= 0.5 else []
    return OwnSpending(total, _average(by_month, year, month, first), lines)


def month_label(year: int, month: int) -> str:
    return f"{month_name(month, capitalize=True)} {year}"
