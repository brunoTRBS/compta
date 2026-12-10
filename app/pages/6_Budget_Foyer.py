"""Page Budget du foyer — le compte commun, raconté simplement.

Ce mois-ci : ce que vous avez mis sur le compte commun, ce que les dépenses communes ont coûté, ce
que Bruno a utilisé pour lui, ce qu'il reste ; qui a mis combien, qui a payé, ce que chacun dépense
pour soi, où part l'argent, et les tableaux de correction. Cette année : l'évolution et les
tableaux par catégorie.
"""

from datetime import date, timedelta

import plotly.graph_objects as go
import polars as pl
import streamlit as st

from app.components.auth import require_auth
from app.components.breakdown_section import render_spending_breakdown
from app.components.help import page_title, section_title
from app.components.story import Step, color, figure_card, month_picker, sentence, staircase
from src.config import JOINT_ACCOUNT_NAME, NEXT_MONTH_FROM_DAY, BusinessId
from src.logic.budget_month import add_budget_month, by_budget_month, in_budget_month
from src.logic.categories import ordered_names
from src.logic.household_budget import (
    OTHER_PAYER,
    common_expenses,
    contributions,
    exceptional_operations,
    operation_changes,
    regular_operations,
    spending_by_payer,
)
from src.logic.household_story import (
    OwnSpending,
    bruno_spending,
    charlotte_spending,
    household_month,
    month_sentence,
)
from src.logic.revenue import pivot_by_category_month
from src.logic.wording import eur, month_name, percent_change
from src.services.db_reader import (
    invalidate_cache,
    read_categories,
    read_statement_balances,
    read_transactions,
)
from src.services.supabase import bulk_update_transaction_fields, fetch_accounts, update_transaction

st.set_page_config(page_title="Budget du foyer", page_icon="🏠", layout="wide")
require_auth()
page_title("Budget du foyer", "foyer")
st.caption("Le compte commun de Charlotte et Bruno. Les achats perso de Charlotte (carte cochée « perso ») "
           "n'y figurent pas : ils sont dans Mon budget.")

_PUT_IN = "Mis sur le compte"
_COMMON = "Dépenses communes"
_BRUNO = "Argent de Bruno pour lui"
_REST = "Reste du mois"


try:
    household_df = read_transactions(business_id=str(BusinessId.HOUSEHOLD))
    joint_account = next((a for a in fetch_accounts() if a["name"] == JOINT_ACCOUNT_NAME), None)
except Exception as exc:
    st.error(f"Impossible de charger les données : {exc}")
    st.stop()

if household_df.is_empty():
    st.info("Aucune opération du compte commun pour l'instant : importe un relevé depuis la page Importer.")
    st.stop()

# Chaque opération compte dans le mois de sa date, sauf le salaire reçu en fin de mois qui paie le
# mois suivant (voir src/logic/budget_month.py). La colonne date reste la date réelle.
household_df = add_budget_month(household_df)
regular = regular_operations(household_df)
balances = read_statement_balances(joint_account["id"]) if joint_account else pl.DataFrame()

n_uncategorized = household_df.filter(pl.col("category").is_null()).height
if n_uncategorized:
    st.warning(f"{n_uncategorized} opération(s) du foyer pas encore classée(s).")
    st.page_link("pages/1_A_Traiter.py", label="Les classer dans « À classer »", icon="📥")

first_date = household_df["budget_date"].min()

tab_month, tab_year = st.tabs(["Ce mois-ci", "Cette année et évolution"])


# ---------------------------------------------------------------------------
# Ce mois-ci
# ---------------------------------------------------------------------------

def _own_card(title: str, spending: OwnSpending, caption: str) -> None:
    with st.container(border=True):
        left, right = st.columns([3, 2])
        left.markdown(f"**{title}**")
        right.markdown(f"**{eur(spending.total)}** · {percent_change(spending.pct)}"
                       if spending.average is not None else f"**{eur(spending.total)}**")
        for label, amount in spending.lines:
            left, right = st.columns([3, 2])
            left.caption(label)
            right.caption(eur(amount))
        st.caption(caption)


def _render_month() -> None:
    year, month = month_picker("foyer_month", (first_date.year, first_date.month))
    month_df = in_budget_month(regular, year, month)
    m = household_month(month_df)
    name = month_name(month)

    sentence(month_sentence(m, f"En {name}"))
    staircase([
        Step(_PUT_IN, m.put_in, "in"),
        Step(_COMMON, m.common, "out"),
        Step(_BRUNO, m.bruno, "out"),
        Step(_REST, m.rest, "level"),
    ], key="foyer_stairs")
    if m.reimbursed:
        st.caption(f"Les dépenses communes tiennent compte de {eur(m.reimbursed)} de remboursements reçus.")

    month_end = (date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1))
    known = balances.filter(pl.col("date") <= month_end) if not balances.is_empty() else balances
    if not known.is_empty():
        last = known.sort("date").row(-1, named=True)
        st.markdown(f"Solde réel du compte commun au {last['date']:%d/%m/%Y} : **{eur(last['balance'])}**"
                    + (" (à découvert)" if last["balance"] < 0 else ""))

    col_in, col_out = st.columns(2)
    with col_in:
        contrib = contributions(month_df)
        figure_card("Qui a mis combien", m.put_in, "blue",
                    [(f"{r['category']} · {r['pct']:.0f} %", r["total"]) for r in contrib.to_dicts()],
                    note=_salary_note(month_df, year, month))
    with col_out:
        payers = spending_by_payer(month_df)
        figure_card("Qui a payé les dépenses communes", m.common + m.reimbursed, "orange",
                    [(r["payer"] if r["payer"] != OTHER_PAYER else "Prélèvements (loyer, énergie…)",
                      r["total"]) for r in payers.to_dicts()],
                    note="Selon la carte utilisée ; le reste part en prélèvements et virements.")

    st.markdown("#### Ce que chacun dépense pour soi")
    st.caption(f"En dehors des dépenses communes, en {name}. Les pourcentages comparent à la moyenne "
               "des 3 mois d'avant.")
    try:
        personal = read_transactions(business_id=str(BusinessId.PERSONAL))
    except Exception:
        personal = pl.DataFrame()
    col_c, col_b = st.columns(2)
    with col_c:
        _own_card("Charlotte", charlotte_spending(personal, year, month),
                  "Tous tes comptes perso, depuis Mon budget (sans l'épargne ni ta participation au foyer).")
    with col_b:
        _own_card("Bruno", bruno_spending(regular, year, month),
                  "Seulement ce qui passe par le compte commun : les autres comptes de Bruno ne sont pas "
                  "dans l'appli. La comparaison n'est donc pas complète.")

    section_title("Où part l'argent du foyer", "repartition", "markdown")
    prev_year, prev_month = (year, month - 1) if month > 1 else (year - 1, 12)
    render_spending_breakdown(
        common_expenses(month_df), common_expenses(in_budget_month(regular, prev_year, prev_month)),
        key="foyer_breakdown", empty_message="Aucune dépense commune ce mois-ci.",
    )

    st.divider()
    _render_exceptional(year, month)
    _render_corrections(year, month)


def _salary_note(month_df: pl.DataFrame, year: int, month: int) -> str:
    shifted = month_df.filter(pl.col("next_month")) if "next_month" in month_df.columns else month_df.clear()
    if shifted.is_empty():
        return ""
    row = shifted.sort("date").row(0, named=True)
    return (f"{row['category'] or 'La rentrée'} reçu le {row['date']:%d/%m} compte pour {month_name(month)} : "
            "c'est lui qui paie ce mois-ci.")


def _render_exceptional(year: int, month: int) -> None:
    exceptional = exceptional_operations(household_df).sort("date", descending=True)
    this_month = in_budget_month(exceptional, year, month) if not exceptional.is_empty() else exceptional
    if this_month.is_empty():
        st.caption("Pas compté ce mois-ci : aucune opération mise à part.")
    else:
        detail = ", ".join(f"{r['label']} ({eur(r['amount'])})" for r in this_month.to_dicts()[:3])
        st.markdown(f"**Pas compté ce mois-ci :** {this_month.height} opération(s) mise(s) à part ({detail}), "
                    "pour que le budget du mois reste juste.")

    with st.expander(f"Voir ou remettre dans le mois les opérations mises à part ({exceptional.height})"):
        section_title(f"Opérations hors du mois ({exceptional.height})", "foyer_exceptionnelles")
        st.caption("Hors budget courant (apport, caution, clôture de compte…). Décoche pour remettre une "
                   "opération dans le budget.")
        if exceptional.is_empty():
            st.caption("Aucune.")
            return
        exc_rows = exceptional.to_dicts()
        edited = st.data_editor(
            pl.DataFrame({
                "id": [r["id"] for r in exc_rows],
                "Date": [r["date"] for r in exc_rows],
                "Libellé": [r["label"] for r in exc_rows],
                "Catégorie": [r["category"] or "" for r in exc_rows],
                "Montant": [r["amount"] for r in exc_rows],
                "Ne pas compter dans le mois": [True] * len(exc_rows),
            }).to_pandas(),
            hide_index=True, width="stretch",
            disabled=["id", "Date", "Libellé", "Catégorie", "Montant"],
            column_config={"id": None, "Montant": st.column_config.NumberColumn(format="%.2f €")},
            key="foyer_exceptional",
        )
        if st.button("Enregistrer", key="foyer_exceptional_save"):
            updates = [
                {"id": r["id"], "is_exceptional": False}
                for r in edited.to_dict("records") if not r["Ne pas compter dans le mois"]
            ]
            try:
                bulk_update_transaction_fields(updates)
                invalidate_cache()
                st.toast(f"{len(updates)} opération(s) remise(s) dans le budget.", icon="✅")
                st.rerun()
            except Exception as exc:
                st.error(f"Erreur : {exc}")


def _render_corrections(year: int, month: int) -> None:
    month_all_df = in_budget_month(household_df, year, month).sort("date", descending=True)
    with st.expander(f"Corriger les opérations de {month_name(month)} {year} ({month_all_df.height})"):
        section_title(f"Opérations de {month_name(month)} {year} ({month_all_df.height})", "foyer_operations")
        st.caption(
            "Corrige un libellé ou une catégorie, ou coche **Ne pas compter dans le mois** pour sortir une "
            "opération du budget courant sans la supprimer (le solde du compte reste juste). Utile pour une "
            "erreur bancaire, un aller-retour, un apport…  \n"
            f"**Compte pour le mois suivant** : le salaire de Bruno reçu à partir du {NEXT_MONTH_FROM_DAY} paie "
            "le mois suivant, il y est rangé tout seul (sa date reste celle de la banque). Coche ou décoche "
            "pour corriger une ligne."
        )
        if month_all_df.is_empty():
            st.caption("Aucune opération ce mois-ci.")
            return
        month_rows = month_all_df.to_dicts()
        household_categories = read_categories(business_id=str(BusinessId.HOUSEHOLD))
        category_options = (
            ordered_names(household_categories.to_dicts()) if not household_categories.is_empty() else []
        )
        edited_month = st.data_editor(
            pl.DataFrame({
                "id": [r["id"] for r in month_rows],
                "Date": [r["date"] for r in month_rows],
                "Libellé": [r["label"] for r in month_rows],
                "Catégorie": [r["category"] or "" for r in month_rows],
                "Montant": [r["amount"] for r in month_rows],
                "Ne pas compter dans le mois": [bool(r.get("is_exceptional")) for r in month_rows],
                "Compte pour le mois suivant": [bool(r.get("next_month")) for r in month_rows],
            }).to_pandas(),
            hide_index=True, width="stretch",
            disabled=["id", "Date", "Montant"],
            column_config={
                "id": None,
                "Montant": st.column_config.NumberColumn(format="%.2f €"),
                "Catégorie": st.column_config.SelectboxColumn(options=["", *category_options]),
                "Ne pas compter dans le mois": st.column_config.CheckboxColumn(),
                "Compte pour le mois suivant": st.column_config.CheckboxColumn(
                    help="Pour une rentrée reçue en avance (salaire du 28 qui paie le mois suivant)."
                ),
            },
            key="foyer_month_ops",
        )
        if st.button("Enregistrer les corrections", key="foyer_month_save", type="primary"):
            originals = {r["id"]: r for r in month_rows}
            saved = 0
            try:
                for row in edited_month.to_dict("records"):
                    changes = operation_changes(originals[row["id"]], row)
                    if changes:
                        update_transaction(row["id"], changes)
                        saved += 1
                invalidate_cache()
                st.toast(f"{saved} opération(s) corrigée(s).", icon="✅")
                st.rerun()
            except Exception as exc:
                st.error(f"Erreur : {exc}")


# ---------------------------------------------------------------------------
# Cette année et évolution
# ---------------------------------------------------------------------------

def _render_year() -> None:
    today = date.today()
    years = list(range(today.year, first_date.year - 1, -1)) or [today.year]
    col_year, _ = st.columns([1, 4])
    year = col_year.selectbox("Année", years, key="foyer_year")
    last_month = today.month if year == today.year else 12

    year_df = by_budget_month(regular).filter(pl.col("date").dt.year() == year)
    when = "Depuis janvier" if year == today.year else f"En {year}"
    sentence(month_sentence(household_month(year_df), when))
    if year_df.is_empty():
        st.caption("Aucune opération sur l'année.")
        return

    months = list(range(1, last_month + 1))
    per_month = [household_month(in_budget_month(regular, year, mo)) for mo in months]
    labels = [month_name(mo)[:4].capitalize() for mo in months]
    fig = go.Figure([
        go.Bar(name=_PUT_IN, x=labels, y=[p.put_in for p in per_month], marker={"color": color("blue")},
               hovertemplate="%{y:,.0f} €<extra>" + _PUT_IN + "</extra>"),
        go.Bar(name="Sorti (communes + Bruno)", x=labels, y=[p.common + p.bruno for p in per_month],
               marker={"color": color("orange")}, hovertemplate="%{y:,.0f} €<extra>Sorti</extra>"),
    ])
    fig.update_layout(
        barmode="group", height=300, margin={"l": 8, "r": 8, "t": 8, "b": 8},
        legend={"orientation": "h", "y": -0.15}, yaxis={"ticksuffix": " €"},
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig, width="stretch", key="foyer_year_chart", config={"displayModeBar": False})

    if balances.height >= 2:
        st.markdown("#### Solde réel du compte commun")
        st.line_chart(balances.to_pandas(), x="date", y="balance")

    with st.expander("Voir les tableaux détaillés (par catégorie et par mois)"):
        tab_exp, tab_inc = st.tabs(["Sorties par catégorie et par mois", "Rentrées par catégorie et par mois"])
        for tab, direction in ((tab_exp, "expense"), (tab_inc, "income")):
            with tab:
                pivot = pivot_by_category_month(year_df, direction)
                if pivot.is_empty():
                    st.caption("Rien sur l'année.")
                else:
                    numeric = [c for c in pivot.columns if c != "category"]
                    st.dataframe(
                        pivot.rename({"category": "Catégorie"}).to_pandas(),
                        hide_index=True, width="stretch",
                        column_config={c: st.column_config.NumberColumn(format="%.2f €") for c in numeric},
                    )


with tab_month:
    _render_month()

with tab_year:
    _render_year()
