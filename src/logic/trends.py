"""L'évolution des dépenses par catégorie, mois par mois.

On compare toujours un mois à la moyenne des 3 mois d'avant : comparer à un seul mois donnerait
de fausses alertes (une facture annuelle, un mois de vacances…). Que des faits, pas de conseils.
"""

from dataclasses import dataclass

import polars as pl

from src.logic.personal_story import SAVINGS_CATEGORY
from src.logic.wording import eur, month_name, more_or_less

WINDOW = 3
# Un changement n'est signalé qu'au-delà de ces deux seuils (montant et pourcentage)
MIN_AMOUNT = 30.0
MIN_PCT = 15.0


def _shift(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def monthly_spending(df: pl.DataFrame) -> dict[str, dict[tuple[int, int], float]]:
    """{catégorie: {(année, mois): dépenses}}, hors épargne et hors opérations non classées."""
    if df.is_empty():
        return {}
    grouped = (
        df.filter(
            (pl.col("amount") < 0)
            & pl.col("category").is_not_null()
            & (pl.col("category") != SAVINGS_CATEGORY)
        )
        .group_by(
            "category",
            pl.col("date").dt.year().alias("year"),
            pl.col("date").dt.month().alias("month"),
        )
        .agg(pl.col("amount").abs().sum())
    )
    result: dict[str, dict[tuple[int, int], float]] = {}
    for row in grouped.to_dicts():
        result.setdefault(row["category"], {})[(row["year"], row["month"])] = float(row["amount"])
    return result


def _first_month(df: pl.DataFrame) -> tuple[int, int] | None:
    if df.is_empty():
        return None
    first = df["date"].min()
    return first.year, first.month


@dataclass(frozen=True)
class Change:
    """Une catégorie comparée à sa moyenne des mois d'avant."""

    category: str
    current: float
    average: float

    @property
    def delta(self) -> float:
        return self.current - self.average

    @property
    def pct(self) -> float | None:
        return self.delta / self.average * 100 if self.average else None

    def sentence(self, month: int) -> str:
        """« Sorties & loisirs : 280 € en novembre, 90 € de plus que d'habitude (190 €). »"""
        if not self.average:
            return f"**{self.category} : {eur(self.current)}** en {month_name(month)}, rien les mois d'avant."
        return (
            f"**{self.category} : {eur(self.current)}** en {month_name(month)}, "
            f"{more_or_less(self.delta)} que d'habitude ({eur(self.average)})."
        )


def _average(values: dict[tuple[int, int], float], months: list[tuple[int, int]]) -> float:
    return sum(values.get(m, 0.0) for m in months) / len(months) if months else 0.0


def _previous_months(df: pl.DataFrame, year: int, month: int) -> list[tuple[int, int]]:
    """Les (au plus) 3 mois d'avant, sans remonter avant le début des données."""
    first = _first_month(df)
    months = [_shift(year, month, -i) for i in range(1, WINDOW + 1)]
    return [m for m in months if first is not None and m >= first]


def recent_changes(df: pl.DataFrame, year: int, month: int, top: int = 3) -> list[Change]:
    """Les catégories qui ont le plus changé ce mois-ci par rapport à la moyenne des 3 mois d'avant.

    Seuls les changements d'au moins 30 € et 15 % sont gardés, les plus gros d'abord.
    df doit contenir les mois d'avant (au moins 3 mois d'historique pour une vraie moyenne).
    """
    previous = _previous_months(df, year, month)
    if not previous:
        return []
    changes = []
    for category, values in monthly_spending(df).items():
        change = Change(category, values.get((year, month), 0.0), _average(values, previous))
        pct = change.pct
        if abs(change.delta) >= MIN_AMOUNT and (pct is None or abs(pct) >= MIN_PCT):
            changes.append(change)
    return sorted(changes, key=lambda c: abs(c.delta), reverse=True)[:top]


@dataclass(frozen=True)
class CategoryTrend:
    """Une catégorie sur l'année : un montant par mois et ce qu'il faut en retenir."""

    category: str
    year: int
    months: list[int]          # les mois affichés (1 = janvier)
    values: list[float]        # dépenses de chaque mois affiché
    average: float             # moyenne des 3 mois avant le dernier mois affiché

    @property
    def total(self) -> float:
        return sum(self.values)

    @property
    def current(self) -> float:
        return self.values[-1]

    @property
    def change(self) -> Change:
        return Change(self.category, self.current, self.average)

    @property
    def rising_months(self) -> int:
        """Depuis combien de mois la dépense augmente sans interruption (0 si elle n'augmente pas)."""
        count = 0
        for before, after in zip(self.values[-2::-1], self.values[::-1], strict=False):
            if after > before + 0.5:
                count += 1
            else:
                break
        return count

    def note(self) -> str:
        """Ce qu'il faut retenir, en une phrase."""
        rising = self.rising_months
        if rising >= 2:
            steps = ", puis ".join(eur(v) for v in self.values[-rising - 1:])
            return f"En hausse depuis {rising} mois : {steps}."
        if len(self.values) > 1 and max(self.values) - min(self.values) < 1:
            return f"Stable : {eur(self.current)} chaque mois."
        peak = max(range(len(self.values)), key=lambda i: self.values[i])
        return f"Le mois le plus cher : {month_name(self.months[peak])} ({eur(self.values[peak])})."


def category_trends(df: pl.DataFrame, year: int, last_month: int) -> list[CategoryTrend]:
    """Une tendance par catégorie dépensée cette année, de la plus grosse à la plus petite.

    df : les opérations de l'année, plus les 3 mois d'avant (pour la moyenne de janvier à mars).
    """
    first = _first_month(df)
    months = [
        m for m in range(1, last_month + 1)
        if first is not None and (year, m) >= first
    ]
    if not months:
        return []
    previous = _previous_months(df, year, last_month)
    trends = []
    for category, values in monthly_spending(df).items():
        series = [values.get((year, m), 0.0) for m in months]
        if sum(series) <= 0:
            continue
        trends.append(CategoryTrend(category, year, months, series, _average(values, previous)))
    return sorted(trends, key=lambda t: t.total, reverse=True)
