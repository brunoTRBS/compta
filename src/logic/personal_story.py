"""Le mois de « Mon budget », raconté du début à la fin.

Au début du mois + ce qui est rentré − ce qui est sorti − ce qui est mis de côté = à la fin du mois.

Les calculs sont ceux de la page depuis toujours (résultat et fin de mois identiques) ; seule la
présentation change. Une différence de rangement : un mois où Phi Rising a coûté de l'argent, ce
montant va dans « Ce qui est sorti » au lieu de faire baisser « Ce qui est rentré » sans le dire.
"""

from dataclasses import dataclass, field

import polars as pl

from src.config import REIMBURSEMENT_CATEGORY
from src.logic.budget import compute_cumulative_balance
from src.logic.wording import eur, month_name, more_or_less

SAVINGS_CATEGORY = "Épargne"
UNCLASSIFIED_INCOME = "Pas encore classé"


@dataclass(frozen=True)
class MonthStory:
    """Tous les chiffres d'un mois de « Mon budget » (montants positifs, sauf business)."""

    year: int
    month: int
    start: float                    # ce que tu avais au début du mois
    own_income: float               # tes rentrées perso (hors remboursements)
    business: float                 # ce que Phi Rising a rapporté (négatif : il a coûté)
    transfer_income: float          # virements reçus de Booth in Lyon ou du Livret
    expenses_gross: float           # tes dépenses, hors catégorie Épargne, avant remboursements
    reimbursed: float               # ce qu'on t'a remboursé
    savings_category: float         # dépenses classées « Épargne »
    savings_transfer: float         # virements vers le Livret
    income_by_category: list[tuple[str, float]] = field(default_factory=list)

    @property
    def business_income(self) -> float:
        return max(self.business, 0.0)

    @property
    def business_cost(self) -> float:
        return max(-self.business, 0.0)

    @property
    def income(self) -> float:
        """Ce qui est rentré."""
        return self.own_income + self.business_income + self.transfer_income

    @property
    def own_spent(self) -> float:
        """Tes dépenses, remboursements déduits."""
        return self.expenses_gross - self.reimbursed

    @property
    def spent(self) -> float:
        """Ce qui est sorti (tes dépenses, plus Phi Rising s'il a coûté ce mois-ci)."""
        return self.own_spent + self.business_cost

    @property
    def saved(self) -> float:
        """Mis de côté."""
        return self.savings_category + self.savings_transfer

    @property
    def result(self) -> float:
        """Gagné (positif) ou perdu (négatif) ce mois-ci."""
        return self.income - self.spent - self.saved

    @property
    def end(self) -> float:
        """À la fin du mois."""
        return self.start + self.result


def _monthly_sum(frame: pl.DataFrame | None, column: str) -> pl.DataFrame:
    """year, month_num, value : la colonne additionnée par mois."""
    schema = {"year": pl.Int32, "month_num": pl.Int32, "value": pl.Float64}
    if frame is None or frame.is_empty():
        return pl.DataFrame(schema=schema)
    return (
        frame.group_by(["year", "month_num"])
        .agg(pl.col(column).sum().cast(pl.Float64).alias("value"))
        .with_columns(pl.col("year").cast(pl.Int32), pl.col("month_num").cast(pl.Int32))
    )


def _value_for(monthly: pl.DataFrame, year: int, month: int) -> float:
    row = monthly.filter((pl.col("year") == year) & (pl.col("month_num") == month))
    return float(row["value"].sum()) if not row.is_empty() else 0.0


class PersonalBudget:
    """Les données de « Mon budget », lues une fois, pour raconter n'importe quel mois.

    Args:
        personal: toutes les opérations perso (virements exclus) : date, amount, category.
        business_monthly: ce que Phi Rising a rapporté par mois (year, month_num, benefice),
            voir revenue.monthly_benefice.
        transfer_income: virements reçus comptés comme revenu (consolidated.personal_income_from_transfers).
        savings_transfers: virements vers le Livret (consolidated.personal_savings_transfers).
        opening: (solde, année, mois) au début du suivi ; le solde ne compte qu'à partir de ce mois.
    """

    def __init__(
        self,
        personal: pl.DataFrame,
        business_monthly: pl.DataFrame | None,
        transfer_income: pl.DataFrame | None,
        savings_transfers: pl.DataFrame | None,
        opening: tuple[float, int, int],
    ) -> None:
        self.personal = personal
        self.business = _monthly_sum(business_monthly, "benefice")
        self.transfers_in = _monthly_sum(transfer_income, "amount")
        self.transfers_out = _monthly_sum(savings_transfers, "amount")
        self.opening_balance, self.opening_year, self.opening_month = opening
        # Ce qui s'ajoute au cumul en plus des opérations perso, mois par mois
        self._extra = (
            pl.concat([
                self.business,
                self.transfers_in,
                self.transfers_out.with_columns(-pl.col("value")),
            ])
            .group_by(["year", "month_num"])
            .agg(pl.col("value").sum().alias("benefice"))
        )

    def _month_frame(self, year: int, month: int) -> pl.DataFrame:
        if self.personal.is_empty():
            return self.personal
        return self.personal.filter(
            (pl.col("date").dt.year() == year) & (pl.col("date").dt.month() == month)
        )

    def story(self, year: int, month: int) -> MonthStory:
        frame = self._month_frame(year, month)
        opening = (
            float(self.opening_balance)
            if (year, month) >= (self.opening_year, self.opening_month)
            else 0.0
        )
        start = compute_cumulative_balance(
            self.personal, year, month, extra_monthly_benefice=self._extra, opening_balance=opening,
        )

        if frame.is_empty():
            income_rows = pl.DataFrame(schema={"category": pl.Utf8, "amount": pl.Float64})
            expenses = pl.DataFrame(schema={"category": pl.Utf8, "amount": pl.Float64})
        else:
            income_rows = frame.filter(pl.col("amount") > 0)
            expenses = frame.filter(pl.col("amount") < 0)

        reimbursed = float(
            income_rows.filter(pl.col("category") == REIMBURSEMENT_CATEGORY)["amount"].sum() or 0.0
        )
        own = income_rows.filter(
            pl.col("category").is_null() | (pl.col("category") != REIMBURSEMENT_CATEGORY)
        )
        by_category = (
            own.with_columns(pl.col("category").fill_null(UNCLASSIFIED_INCOME))
            .group_by("category")
            .agg(pl.col("amount").sum())
            .sort("amount", descending=True)
        )
        is_savings = pl.col("category") == SAVINGS_CATEGORY
        savings_category = abs(float(expenses.filter(is_savings)["amount"].sum() or 0.0))
        expenses_gross = abs(float(expenses["amount"].sum() or 0.0)) - savings_category

        return MonthStory(
            year=year,
            month=month,
            start=start,
            own_income=float(own["amount"].sum() or 0.0),
            business=_value_for(self.business, year, month),
            transfer_income=_value_for(self.transfers_in, year, month),
            expenses_gross=expenses_gross,
            reimbursed=reimbursed,
            savings_category=savings_category,
            savings_transfer=_value_for(self.transfers_out, year, month),
            income_by_category=[
                (row["category"], float(row["amount"])) for row in by_category.to_dicts()
            ],
        )

    def year(self, year: int, last_month: int) -> list[MonthStory]:
        """Les mois de janvier à last_month, à partir du début du suivi."""
        return [
            self.story(year, month)
            for month in range(1, last_month + 1)
            if (year, month) >= (self.opening_year, self.opening_month)
        ]


def month_sentence(story: MonthStory, in_progress: bool = False) -> str:
    """La phrase qui résume le mois, en markdown Streamlit (couleurs :blue[], :orange[]…)."""
    name = month_name(story.month)
    opening = f"Depuis le 1er {name}" if in_progress else f"En {name}"
    parts = [f"il est rentré **:blue[{eur(story.income)}]**"]
    if story.saved >= 1:
        parts.append(f"il est sorti **:orange[{eur(story.spent)}]**")
        parts.append(f"tu as mis **:green[{eur(story.saved)}]** de côté")
        flow = f"{parts[0]}, {parts[1]} et {parts[2]}"
    else:
        flow = f"{parts[0]} et il est sorti **:orange[{eur(story.spent)}]**"

    if abs(story.result) < 1:
        ending = "Tu as autant qu'au début du mois."
    elif in_progress:
        ending = f"Pour l'instant, tu as **{more_or_less(story.result)}** qu'au début du mois."
    else:
        ending = f"Tu finis le mois avec **{more_or_less(story.result)}** qu'au début."
    return f"{opening}, {flow}. {ending}"


def year_sentence(stories: list[MonthStory]) -> str:
    """La phrase qui résume l'année (ou les mois suivis de l'année)."""
    if not stories:
        return "Pas encore de données sur cette année."
    income = sum(s.income for s in stories)
    spent = sum(s.spent for s in stories)
    saved = sum(s.saved for s in stories)
    first = stories[0]
    since = "Depuis janvier" if first.month == 1 else f"Depuis {month_name(first.month)}"
    change = stories[-1].end - first.start
    saved_part = f" et tu as mis **:green[{eur(saved)}]** de côté" if saved >= 1 else ""
    if abs(change) < 1:
        ending = "Tu as autant qu'au départ."
    else:
        ending = f"Tu as **{more_or_less(change)}** qu'au 1er {month_name(first.month)}."
    return (
        f"{since}, il est rentré **:blue[{eur(income)}]**, il est sorti "
        f"**:orange[{eur(spent)}]**{saved_part}. {ending}"
    )
