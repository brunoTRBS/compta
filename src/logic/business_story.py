"""Les pages Phi Rising et Booth in Lyon racontées simplement.

Chaque mois : ce que les clients ont payé, l'URSSAF (estimée, ou vraiment prélevée), les frais de
l'activité, et ce qu'il reste : ce que l'activité t'a rapporté. Aujourd'hui : ce qu'il faut
garder sur le compte pro (la cagnotte URSSAF, les frais fixes, un coussin) et donc ce que tu peux
te verser.
"""

from dataclasses import dataclass
from datetime import date

import polars as pl

from src.config import SAFETY_CUSHION, STRIPE_FEES_CATEGORY, BusinessId
from src.logic.inbox import suggest_pattern
from src.logic.urssaf_paid import UrssafMonth, urssaf_months
from src.logic.wording import eur, month_name

Month = tuple[int, int]


def _previous(year: int, month: int) -> Month:
    return (year, month - 1) if month > 1 else (year - 1, 12)


# ---------------------------------------------------------------------------
# Mois par mois
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class BusinessMonth:
    """Un mois d'activité. Tous les montants sont positifs ; le sens est porté par les mots."""

    year: int
    month: int
    paid_by_clients: float
    urssaf: UrssafMonth
    costs: float

    @property
    def result(self) -> float:
        """Ce que l'activité t'a rapporté (négatif : ce qu'elle t'a coûté)."""
        return round(self.paid_by_clients - self.urssaf.used - self.costs, 2)


def business_months(
    transactions: pl.DataFrame, payments: pl.DataFrame | None, business_id: BusinessId,
) -> dict[Month, BusinessMonth]:
    """Chaque mois de l'activité, avec l'URSSAF prélevée à la place de l'estimation quand elle existe.

    Même calcul que la Vue du mois et que « ce que l'activité t'a rapporté » dans Mon budget.
    """
    flows: dict[Month, tuple[float, float]] = {}
    if not transactions.is_empty():
        grouped = (
            transactions
            .with_columns(pl.col("date").dt.year().alias("y"), pl.col("date").dt.month().alias("m"))
            .group_by("y", "m")
            .agg(
                pl.col("amount").filter(pl.col("amount") > 0).sum().alias("income"),
                pl.col("amount").filter(pl.col("amount") < 0).sum().abs().alias("costs"),
            )
        )
        flows = {(r["y"], r["m"]): (r["income"] or 0.0, r["costs"] or 0.0) for r in grouped.to_dicts()}

    result = {}
    for urssaf in urssaf_months(transactions, payments, business_id):
        key = (urssaf.year, urssaf.month)
        income, costs = flows.get(key, (0.0, 0.0))
        result[key] = BusinessMonth(urssaf.year, urssaf.month, round(income, 2), urssaf, round(costs, 2))
    return result


def empty_month(year: int, month: int) -> BusinessMonth:
    return BusinessMonth(year, month, 0.0, UrssafMonth(year, month, 0.0), 0.0)


def month_sentence(name: str, m: BusinessMonth) -> str:
    """« En novembre, tes clients ont payé 3 770 €. Il faut prévoir 1 056 € pour l'URSSAF… »"""
    when = f"En {month_name(m.month)}"
    if m.paid_by_clients < 0.5:
        parts = [f"{when}, aucun client n'a payé."]
    else:
        parts = [f"{when}, tes clients ont payé **:blue[{eur(m.paid_by_clients)}]**."]

    urssaf = m.urssaf.used
    if m.urssaf.is_paid:
        urssaf_text = f"L'URSSAF a prélevé **:orange[{eur(urssaf)}]** pour ce mois-là"
    elif urssaf >= 0.5:
        urssaf_text = f"Il faut prévoir **:orange[{eur(urssaf)}]** pour l'URSSAF"
    else:
        urssaf_text = ""

    if m.costs >= 0.5:
        costs_text = f"l'activité a coûté **:orange[{eur(m.costs)}]** de frais"
        parts.append(f"{urssaf_text} et {costs_text}." if urssaf_text else f"{costs_text[0].upper()}{costs_text[1:]}.")
    elif urssaf_text:
        parts.append(f"{urssaf_text}.")

    if m.result >= 0:
        parts.append(f"{name} t'a donc rapporté **:green[{eur(m.result)}]**.")
    else:
        parts.append(f"{name} t'a donc coûté **:orange[{eur(m.result)}]** ce mois-là.")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# L'année
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Totals:
    paid_by_clients: float = 0.0
    urssaf: float = 0.0
    costs: float = 0.0

    @property
    def result(self) -> float:
        return round(self.paid_by_clients - self.urssaf - self.costs, 2)


def totals(months: dict[Month, BusinessMonth], year: int, last_month: int) -> Totals:
    """Les montants de janvier à last_month (compris) d'une année."""
    chosen = [m for (y, mo), m in months.items() if y == year and mo <= last_month]
    return Totals(
        round(sum(m.paid_by_clients for m in chosen), 2),
        round(sum(m.urssaf.used for m in chosen), 2),
        round(sum(m.costs for m in chosen), 2),
    )


def change_pct(current: float, before: float) -> float | None:
    """Variation en %, ou None quand il n'y avait rien avant."""
    if before <= 0:
        return None
    return (current - before) / before * 100


def _compared(current: float, before: float) -> str:
    """« 18 % de plus », « 6 % de moins », « autant » ; vide s'il n'y avait rien avant."""
    pct = change_pct(current, before)
    if pct is None:
        return ""
    if abs(pct) < 5:
        return "autant"
    return f"{abs(pct):.0f} % de {'plus' if pct > 0 else 'moins'}"


def year_sentence(name: str, year: int, last_month: int, now: Totals, before: Totals,
                  ongoing: bool = False) -> str:
    """« Depuis janvier, tes clients ont payé 27 845 €, soit 18 % de plus qu'à la même période en 2025… »

    ongoing : l'année est en cours (même en décembre, on dit « depuis janvier »).
    """
    if last_month == 12 and not ongoing:
        when, period = f"En {year}", f"qu'en {year - 1}"
    else:
        when, period = "Depuis janvier", f"qu'à la même période en {year - 1}"

    clients = f"{when}, tes clients ont payé **:blue[{eur(now.paid_by_clients)}]**"
    compared = _compared(now.paid_by_clients, before.paid_by_clients)
    if compared:
        clients += f", soit **{compared}** {period}"

    verb = "rapporté" if now.result >= 0 else "coûté"
    tone = "green" if now.result >= 0 else "orange"
    result = f"{name} t'a {verb} **:{tone}[{eur(now.result)}]**"
    if now.result > 0 and before.result > 0:
        compared = _compared(now.result, before.result)
        if compared:
            result += f", soit **{compared}**"
    return f"{clients}. {result}."


def income_by_category(transactions: pl.DataFrame, year: int, last_month: int) -> dict[str, float]:
    """Ce que les clients ont payé, par catégorie (BNC, BIC…), de janvier à last_month."""
    if transactions.is_empty():
        return {}
    rows = (
        transactions
        .filter(
            (pl.col("amount") > 0)
            & (pl.col("date").dt.year() == year)
            & (pl.col("date").dt.month() <= last_month)
        )
        .with_columns(pl.col("category").fill_null("Pas encore classé"))
        .group_by("category")
        .agg(pl.col("amount").sum())
        .sort("amount", descending=True)
    )
    return {r["category"]: round(r["amount"], 2) for r in rows.to_dicts()}


# ---------------------------------------------------------------------------
# Aujourd'hui : la cagnotte URSSAF et ce que tu peux te verser
# ---------------------------------------------------------------------------

def urssaf_pot(months: dict[Month, BusinessMonth], today: date) -> list[UrssafMonth]:
    """Les mois dont l'URSSAF est estimée mais pas encore prélevée : l'argent à garder pour elle.

    Ce sont les mois après le dernier mois déjà prélevé, jusqu'au mois en cours. Sans aucun
    prélèvement enregistré, le mois en cours et le mois d'avant (déclaration mensuelle).
    """
    current = (today.year, today.month)
    paid = [key for key, m in months.items() if m.urssaf.is_paid and key <= current]
    after = max(paid) if paid else _previous(*_previous(*current))
    return [
        m.urssaf for key, m in sorted(months.items())
        if after < key <= current and not m.urssaf.is_paid and m.urssaf.estimated > 0
    ]


def last_paid(months: dict[Month, BusinessMonth], today: date) -> UrssafMonth | None:
    """Le dernier mois déjà prélevé (pour montrer où en est l'URSSAF)."""
    current = (today.year, today.month)
    paid = [m.urssaf for key, m in sorted(months.items()) if m.urssaf.is_paid and key <= current]
    return paid[-1] if paid else None


@dataclass(frozen=True)
class FixedCost:
    label: str
    amount: float


def fixed_costs(transactions: pl.DataFrame, today: date, months: int = 3) -> list[FixedCost]:
    """Les frais qui reviennent chaque mois : vus dans chacun des `months` derniers mois terminés.

    Les frais Stripe (proportionnels aux ventes) et les virements ne sont pas des frais fixes.
    Le montant est la moyenne de ces mois.
    """
    if transactions.is_empty():
        return []
    wanted, ym = [], (today.year, today.month)
    for _ in range(months):
        ym = _previous(*ym)
        wanted.append(ym[0] * 12 + ym[1])

    spent = transactions.filter(
        (pl.col("amount") < 0)
        & (pl.col("category").fill_null("") != STRIPE_FEES_CATEGORY)
        & (pl.col("date").dt.year() * 12 + pl.col("date").dt.month()).is_in(wanted)
    )
    if "is_transfer" in spent.columns:
        spent = spent.filter(~pl.col("is_transfer").fill_null(False))

    seen: dict[str, dict[int, float]] = {}
    names: dict[str, str] = {}
    for row in spent.to_dicts():
        name = suggest_pattern(row) or row.get("category") or "Sans nom"
        key = name.upper()
        names.setdefault(key, name)
        index = row["date"].year * 12 + row["date"].month
        seen.setdefault(key, {})
        seen[key][index] = seen[key].get(index, 0.0) + abs(float(row["amount"]))

    found = [
        FixedCost(names[key], round(sum(by_month.values()) / months, 2))
        for key, by_month in seen.items() if len(by_month) == months
    ]
    return sorted(found, key=lambda f: f.amount, reverse=True)


@dataclass(frozen=True)
class PayYourself:
    """Combien tu peux te verser : le compte pro, moins ce qu'il faut y laisser."""

    balance: float
    urssaf_due: float
    fixed: float
    cushion: float = SAFETY_CUSHION

    @property
    def amount(self) -> float:
        return round(self.balance - self.urssaf_due - self.fixed - self.cushion, 2)
