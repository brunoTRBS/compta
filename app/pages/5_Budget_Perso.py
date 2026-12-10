"""Page Mon budget — ce mois-ci, et cette année avec l'évolution de chaque catégorie."""

import calendar
from datetime import date

import plotly.graph_objects as go
import polars as pl
import streamlit as st

from app.components.auth import require_auth
from app.components.breakdown_section import render_spending_breakdown
from app.components.help import page_title, section_title, tab_help
from app.components.story import (
    Step,
    color,
    figure_card,
    month_picker,
    sentence,
    simple_bars,
    staircase,
)
from app.components.transaction_table import render_editable_transactions
from src.config import (
    PARTICIPATION_CATEGORY,
    PERSO_OPENING_BALANCE,
    PERSO_OPENING_BALANCE_MONTH,
    PERSO_OPENING_BALANCE_YEAR,
    BusinessId,
)
from src.logic.breakdown import household_overview
from src.logic.categories import ordered_names
from src.logic.categorizer import apply_rules, categorization_stats, get_pending_categorization
from src.logic.consolidated import personal_income_from_transfers, personal_savings_transfers
from src.logic.personal_story import PersonalBudget, month_sentence, year_sentence
from src.logic.revenue import aggregate_monthly_from_df, monthly_benefice, pivot_by_category_month
from src.logic.trends import CategoryTrend, category_trends, recent_changes
from src.logic.urssaf_paid import paid_by_month
from src.logic.wording import (
    INCOME,
    MONTHS_SHORT,
    SAVED,
    SPENT,
    eur,
    gained_or_lost,
    month_name,
    percent_change,
)
from src.services.db_reader import (
    invalidate_cache,
    read_accounts,
    read_categories,
    read_transactions,
    read_urssaf_payments,
)
from src.services.supabase import bulk_update_categories, fetch_categorization_rules

st.set_page_config(page_title="Mon budget", page_icon="💰", layout="wide")
require_auth()
page_title("Mon budget", "perso_page")

_PERSONAL = str(BusinessId.PERSONAL)
_FIRST_MONTH = (PERSO_OPENING_BALANCE_YEAR, PERSO_OPENING_BALANCE_MONTH)
# Nombre de catégories affichées en cartes sur l'année ; les autres sont repliées
_TOP_CATEGORIES = 8

try:
    personal_all = read_transactions(business_id=_PERSONAL)
    # Ce que Phi Rising t'a rapporté compte dans tes rentrées (micro-entreprise : pas de séparation
    # entre bénéfice pro et argent perso). Booth in Lyon n'y entre que par un virement.
    phi_all = read_transactions(business_id=str(BusinessId.PHI_RISING))
    # Les vrais prélèvements URSSAF remplacent l'estimation du mois qu'ils paient
    phi_urssaf_paid = paid_by_month(read_urssaf_payments(business_id=str(BusinessId.PHI_RISING)))
    # Virements inclus : ceux reçus de Booth in Lyon ou du Livret, et ceux vers le Livret
    all_with_transfers = read_transactions(include_transfers=True)
    accounts_df = read_accounts()
except Exception as exc:
    st.error(f"Impossible de charger les opérations : {exc}")
    st.stop()

budget = PersonalBudget(
    personal_all,
    monthly_benefice(phi_all, BusinessId.PHI_RISING, phi_urssaf_paid),
    personal_income_from_transfers(all_with_transfers, accounts_df),
    personal_savings_transfers(all_with_transfers, accounts_df),
    (float(PERSO_OPENING_BALANCE), *_FIRST_MONTH),
)


# Le premier mois qu'on peut ouvrir : le début du suivi, ou plus tôt s'il y a des opérations avant
_DATA_FIRST = _FIRST_MONTH
if not personal_all.is_empty():
    _earliest = personal_all["date"].min()
    _DATA_FIRST = min(_FIRST_MONTH, (_earliest.year, _earliest.month))


def _month_frame(year: int, month: int) -> pl.DataFrame:
    if personal_all.is_empty():
        return personal_all
    return personal_all.filter(
        (pl.col("date").dt.year() == year) & (pl.col("date").dt.month() == month)
    )


# ---------------------------------------------------------------------------
# Ce mois-ci
# ---------------------------------------------------------------------------
def _render_month() -> None:
    tab_help("perso_mensuelle")
    today = date.today()
    year, month = month_picker("perso_month", first=_DATA_FIRST)
    in_progress = (year, month) == (today.year, today.month)
    story = budget.story(year, month)
    name = month_name(month)

    sentence(month_sentence(story, in_progress=in_progress))

    last_day = calendar.monthrange(year, month)[1]
    end_label = "Aujourd'hui" if in_progress else f"Au {last_day} {name}"
    steps = [
        Step(f"Au 1er {name}", story.start, "level"),
        Step(INCOME, story.income, "in"),
        Step(SPENT, story.spent, "out"),
    ]
    if story.saved >= 1:
        steps.append(Step(SAVED, story.saved, "saved"))
    steps.append(Step(end_label, story.end, "level"))
    staircase(steps, key="perso_staircase")

    col_in, col_out, col_saved = st.columns(3)
    with col_in:
        lines = []
        if story.business_income:
            lines.append(("Phi Rising t'a rapporté", story.business_income))
        if story.transfer_income:
            lines.append(("Virements reçus de Booth in Lyon ou du Livret", story.transfer_income))
        lines += story.income_by_category
        figure_card(INCOME, story.income, "blue", lines,
                    "Les virements entre tes propres comptes ne comptent pas : ce n'est pas de "
                    "l'argent en plus.")
    with col_out:
        lines = [("Tes dépenses du mois", story.expenses_gross)]
        if story.reimbursed:
            lines.append(("Moins ce qu'on t'a remboursé", story.reimbursed))
        if story.business_cost:
            lines.append(("Phi Rising a coûté", story.business_cost))
        figure_card(SPENT, story.spent, "orange", lines,
                    f"Ta part du foyer (catégorie « {PARTICIPATION_CATEGORY} ») est dedans : c'est "
                    "de l'argent qui quitte ton compte.")
    with col_saved:
        lines = []
        if story.savings_transfer:
            lines.append(("Virements vers le Livret", story.savings_transfer))
        if story.savings_category:
            lines.append(("Opérations classées « Épargne »", story.savings_category))
        figure_card(SAVED, story.saved, "green", lines,
                    "Cet argent est toujours à toi, mais il n'est plus disponible pour le mois.")

    if story.business_cost:
        st.warning(
            f"Ce mois-ci, Phi Rising a **coûté {eur(story.business_cost)}** au lieu de rapporter "
            "(plus de frais et d'URSSAF que de paiements clients). Ce montant est compté dans "
            "« Ce qui est sorti »."
        )

    month_df = _month_frame(year, month)
    unclassified = month_df.filter(pl.col("category").is_null()).height if not month_df.is_empty() else 0
    if unclassified:
        st.info(f"{unclassified} opération(s) de {name} pas encore classée(s) : les chiffres "
                "peuvent encore bouger.")
        st.page_link("pages/1_A_Traiter.py", label="Les classer dans « À classer »", icon="📥")

    st.divider()
    st.subheader("D'où vient l'argent")
    sources = []
    if story.business_income:
        sources.append(("Phi Rising", story.business_income))
    if story.transfer_income:
        sources.append(("Booth in Lyon et Livret", story.transfer_income))
    sources += story.income_by_category
    if sources:
        simple_bars(sorted(sources, key=lambda s: s[1], reverse=True), "blue", key="perso_sources")
    else:
        st.caption(f"Rien n'est rentré en {name}.")

    st.divider()
    _render_spending(year, month, month_df)

    st.divider()
    _render_changes(year, month, in_progress)

    st.divider()
    with st.expander(f"Corriger ou ajouter une opération de {name}"):
        whole_year = st.radio(
            "Opérations affichées", [f"{name.capitalize()} {year}", f"Toute l'année {year}"],
            horizontal=True, key="perso_tx_scope", label_visibility="collapsed",
        ) != f"{name.capitalize()} {year}"
        if whole_year:
            shown = personal_all.filter(pl.col("date").dt.year() == year) if not personal_all.is_empty() else personal_all
        else:
            shown = month_df
        _render_corrections(shown)
    st.page_link("pages/10_Transactions.py", label="Chercher une opération dans tous les budgets", icon="🔎")


def _render_spending(year: int, month: int, month_df: pl.DataFrame) -> None:
    section_title("Où part l'argent", "repartition")
    include_foyer = st.toggle(
        "Ajouter les dépenses communes du foyer (vue d'ensemble)",
        key="perso_overview",
        help="Tes dépenses perso + les dépenses communes du compte commun. Ta participation "
             f"(catégorie « {PARTICIPATION_CATEGORY} ») n'est comptée qu'une fois, via les vraies "
             "dépenses du foyer.",
    )
    prev_year, prev_month = (year, month - 1) if month > 1 else (year - 1, 12)
    prev_df = _month_frame(prev_year, prev_month)
    try:
        if include_foyer:
            foyer_now = read_transactions(business_id=str(BusinessId.HOUSEHOLD), year=year, month=month)
            foyer_before = read_transactions(
                business_id=str(BusinessId.HOUSEHOLD), year=prev_year, month=prev_month,
            )
            spend_now = household_overview(month_df, foyer_now)
            # Sans données du foyer le mois précédent, la comparaison serait faussée
            spend_before = household_overview(prev_df, foyer_before) if not foyer_before.is_empty() else None
        else:
            spend_now, spend_before = month_df, prev_df
    except Exception as exc:
        st.error(f"Impossible de charger la répartition : {exc}")
        spend_now, spend_before = month_df, None
    render_spending_breakdown(
        spend_now, spend_before, key="perso_breakdown",
        empty_message="Aucune dépense classée sur ce mois.",
    )


def _render_changes(year: int, month: int, in_progress: bool) -> None:
    st.subheader("Ce qui a changé ce mois-ci")
    st.caption("Chaque catégorie comparée à ta moyenne des 3 mois d'avant.")
    changes = recent_changes(personal_all, year, month)
    if in_progress:
        # Le mois n'est pas fini : une baisse ne veut encore rien dire
        changes = [c for c in changes if c.delta > 0]
        st.caption("Le mois est en cours : seules les catégories qui dépassent déjà l'habitude sont montrées.")
    if not changes:
        st.caption("Rien de notable : tes catégories restent proches de d'habitude.")
        return
    for change in changes:
        with st.container(border=True):
            col_pct, col_text = st.columns([1, 6])
            tone = "orange" if change.delta > 0 else "blue"
            col_pct.markdown(f"**:{tone}[{percent_change(change.pct)}]**")
            col_text.markdown(change.sentence(month))


def _render_corrections(month_df: pl.DataFrame) -> None:
    tab_help("perso_transactions")
    perso_accounts = read_accounts(owner=_PERSONAL)
    account_options = {
        f"{a['name']} ({a.get('institution', '?')})": a["id"]
        for a in (perso_accounts.sort("name").to_dicts() if not perso_accounts.is_empty() else [])
    }
    cat_df = read_categories(business_id=_PERSONAL)
    cat_rows = cat_df.to_dicts() if not cat_df.is_empty() else []
    categories_by_direction = {
        "income": ordered_names(cat_rows, "income"),
        "expense": ordered_names(cat_rows, "expense"),
    }

    if not month_df.is_empty():
        stats = categorization_stats(month_df)
        if stats["pending"] > 0:
            col_stat, col_auto = st.columns([3, 1])
            col_stat.caption(
                f"{stats['pending']} opération(s) sans catégorie sur {stats['total']}."
            )
            if col_auto.button("⚡ Classer avec les règles", key="perso_auto_cat", width="stretch"):
                rules = fetch_categorization_rules()
                auto_df = apply_rules(get_pending_categorization(month_df), rules)
                updates = [
                    {"id": row["id"], "category": row["category"]}
                    for row in auto_df.iter_rows(named=True)
                    if row.get("category")
                ]
                if updates:
                    bulk_update_categories(updates)
                    invalidate_cache()
                    st.toast(f"{len(updates)} opération(s) classée(s) ✅", icon="✅")
                    st.rerun()
                else:
                    st.toast("Aucune règle ne correspond.", icon="ℹ️")

    render_editable_transactions(
        month_df,
        business_id=_PERSONAL,
        key="perso_tx",
        categories_by_direction=categories_by_direction,
        account_options=account_options,
    )


# ---------------------------------------------------------------------------
# Cette année et évolution
# ---------------------------------------------------------------------------
def _render_year() -> None:
    tab_help("perso_globale")
    today = date.today()
    years = list(range(today.year, _DATA_FIRST[0] - 1, -1))
    year = st.columns([2, 7])[0].selectbox("Année", years, key="perso_year")
    last_month = today.month if year == today.year else 12
    stories = budget.year(year, last_month)

    sentence(year_sentence(stories))
    if stories:
        _render_year_charts(year, last_month, stories)
    _render_detail_tables(year)


def _render_year_charts(year: int, last_month: int, stories: list) -> None:

    st.subheader("Ce que tu avais à la fin de chaque mois")
    st.caption("Sous chaque mois : ce que tu as gagné (+) ou perdu (−) dans le mois.")
    tick_text = []
    for s in stories:
        tone = "blue" if s.result >= 0 else "orange"
        sign = "+" if s.result >= 0 else "−"
        tick_text.append(
            f"{MONTHS_SHORT[s.month]}<br><span style='color:{color(tone)}'><b>{sign}{eur(s.result)}</b></span>"
        )
    fig = go.Figure(go.Bar(
        x=[s.month for s in stories],
        y=[s.end for s in stories],
        marker={"color": [color("level") if i == len(stories) - 1 else color("muted")
                          for i in range(len(stories))]},
        text=[eur(s.end) if s.end >= 0 else f"− {eur(s.end)}" for s in stories],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{text}<extra></extra>",
    ))
    fig.update_layout(
        height=320,
        margin={"l": 8, "r": 8, "t": 30, "b": 8},
        yaxis={"visible": False},
        xaxis={"tickmode": "array", "tickvals": [s.month for s in stories], "ticktext": tick_text},
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig, width="stretch", key="perso_year_ends", config={"displayModeBar": False})

    lost = sorted((s for s in stories if s.result <= -1), key=lambda s: s.result)[:3]
    for s in lost:
        reason = f" Phi Rising a coûté {eur(s.business_cost)} ce mois-là." if s.business_cost else ""
        st.caption(f"**{month_name(s.month, capitalize=True)}** : {gained_or_lost(s.result)}.{reason}")

    st.divider()
    st.subheader("Tes catégories, mois par mois")
    st.caption(
        f"Le pourcentage compare {month_name(last_month)} à ta moyenne des 3 mois d'avant "
        "(ligne pointillée). Le dernier mois est en foncé."
    )
    start = date(year - 1, 10, 1)
    year_df = personal_all.filter(
        (pl.col("date") >= start) & (pl.col("date") <= date(year, 12, 31))
    ) if not personal_all.is_empty() else personal_all
    trends = category_trends(year_df, year, last_month)
    if not trends:
        st.caption("Aucune dépense classée sur cette année.")
    else:
        _trend_grid(trends[:_TOP_CATEGORIES])
        if len(trends) > _TOP_CATEGORIES:
            with st.expander(f"Les {len(trends) - _TOP_CATEGORIES} autres catégories"):
                _trend_grid(trends[_TOP_CATEGORIES:])



def _render_detail_tables(year: int) -> None:
    """Les tableaux catégorie × mois et la courbe rentrées / sorties, sur l'année ou une période au choix."""
    with st.expander("Voir les tableaux détaillés (année ou période au choix)"):
        today = date.today()
        choice = st.radio("Période", [f"L'année {year}", "Une période au choix"], horizontal=True,
                          key="perso_detail_period")
        if choice == "Une période au choix":
            first_index = _DATA_FIRST[0] * 12 + _DATA_FIRST[1] - 1
            last_index = today.year * 12 + today.month - 1
            options = list(range(first_index, last_index + 1))

            def label(i: int) -> str:
                return f"{month_name(i % 12 + 1, capitalize=True)} {i // 12}"

            col_from, col_to = st.columns(2)
            start = col_from.selectbox("Du mois de", options, index=max(0, len(options) - 12),
                                       format_func=label, key="perso_detail_from")
            end = col_to.selectbox("Au mois de", options, index=len(options) - 1,
                                   format_func=label, key="perso_detail_to")
            if end < start:
                st.warning("Le mois de fin est avant le mois de début.")
                return
            date_from = date(start // 12, start % 12 + 1, 1)
            end_year, end_month = end // 12, end % 12 + 1
            date_to = date(end_year, end_month, calendar.monthrange(end_year, end_month)[1])
        else:
            date_from, date_to = date(year, 1, 1), date(year, 12, 31)

        period = personal_all.filter(
            (pl.col("date") >= date_from) & (pl.col("date") <= date_to)
        ) if not personal_all.is_empty() else personal_all
        if period.is_empty():
            st.caption("Aucune opération sur cette période.")
            return
        for title, direction in (("Sorties", "expense"), ("Rentrées", "income")):
            pivot = pivot_by_category_month(period, direction)
            st.markdown(f"**{title} par catégorie et par mois**")
            if pivot.is_empty():
                st.caption("Rien sur cette période.")
                continue
            numeric = [c for c in pivot.columns if c != "category"]
            st.dataframe(
                pivot.rename({"category": "Catégorie"}).to_pandas(),
                width="stretch", hide_index=True,
                column_config={c: st.column_config.NumberColumn(format="%.0f €") for c in numeric},
            )

        st.markdown("**Rentrées et sorties de tes comptes perso, mois par mois**")
        st.caption("Les opérations perso seulement, sans Phi Rising ni les virements.")
        monthly = aggregate_monthly_from_df(period)
        fig = go.Figure()
        fig.add_bar(x=monthly["month_label"].to_list(), y=monthly["revenue"].to_list(),
                    name="Rentrées", marker_color=color("blue"))
        fig.add_bar(x=monthly["month_label"].to_list(), y=monthly["expenses"].to_list(),
                    name="Sorties", marker_color=color("orange"))
        fig.update_layout(
            barmode="group", height=320, margin={"l": 8, "r": 8, "t": 8, "b": 8},
            legend={"orientation": "h", "y": -0.2}, yaxis={"ticksuffix": " €"},
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig, width="stretch", key="perso_detail_monthly",
                        config={"displayModeBar": False})


def _trend_grid(trends: list[CategoryTrend]) -> None:
    for row_start in range(0, len(trends), 2):
        cols = st.columns(2)
        for col, trend in zip(cols, trends[row_start:row_start + 2], strict=False):
            with col, st.container(border=True):
                _trend_card(trend)


def _trend_card(trend: CategoryTrend) -> None:
    change = trend.change
    pct = change.pct
    tone = "gray" if pct is not None and abs(pct) < 5 else ("orange" if change.delta > 0 else "blue")
    col_name, col_value = st.columns([3, 2])
    col_name.markdown(f"**{trend.category}**")
    col_value.markdown(f"**{eur(trend.current)}** :{tone}[{percent_change(pct)}]")
    last = len(trend.values) - 1
    fig = go.Figure(go.Bar(
        x=[MONTHS_SHORT[m] for m in trend.months],
        y=trend.values,
        marker={"color": [color("level") if i == last else color("orange") for i in range(len(trend.values))]},
        hovertemplate="%{x} : %{y:,.0f} €<extra></extra>",
    ))
    if trend.average:
        fig.add_hline(y=trend.average, line_dash="dash", line_width=2, line_color=color("level"))
    fig.update_layout(
        height=130,
        margin={"l": 4, "r": 4, "t": 4, "b": 4},
        yaxis={"visible": False},
        xaxis={"tickfont": {"size": 11}},
        bargap=0.3,
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig, width="stretch", key=f"trend_{trend.category}",
                    config={"displayModeBar": False})
    st.caption(trend.note())


tab_month, tab_year = st.tabs(["Ce mois-ci", "Cette année et évolution"])
with tab_month:
    _render_month()
with tab_year:
    _render_year()
