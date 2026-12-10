"""Tableau de bord partagé pour les activités de micro-entreprise."""

import calendar
from datetime import date

import plotly.express as px
import polars as pl
import streamlit as st

from app.components.breakdown_section import render_spending_breakdown
from app.components.help import tab_help
from app.components.simulator_section import render_simulator
from app.components.transaction_table import render_editable_transactions
from app.components.transfer_section import render_transfer_section
from src.config import BusinessId
from src.logic.categories import ordered_names
from src.logic.categorizer import apply_rules, categorization_stats, get_pending_categorization
from src.logic.revenue import (
    _MONTH_LABELS,
    aggregate_monthly_from_df,
    aggregate_revenue_by_category,
    compute_ytd_summary,
    pivot_by_category_month,
)
from src.logic.urssaf_paid import paid_by_month
from src.services.db_reader import (
    invalidate_cache,
    read_accounts,
    read_categories,
    read_transactions,
    read_urssaf_payments,
)
from src.services.supabase import bulk_update_categories, fetch_categorization_rules

_MONTHS_LIST: list[str] = [_MONTH_LABELS[m] for m in range(1, 13)]
_MONTHS_MAP: dict[str, int] = {v: k for k, v in _MONTH_LABELS.items()}


def render_dashboard(business_id: BusinessId, business_name: str) -> None:
    tab_tx, tab_transfer, tab_monthly, tab_global, tab_simulator = st.tabs(
        ["🏷️ Transactions", "🔁 Virement", "📅 Vue mensuelle", "📊 Vue globale", "🧮 Simulateur"]
    )

    with tab_tx:
        tab_help("pro_transactions")
        _render_transactions(business_id)

    with tab_transfer:
        tab_help("virement")
        render_transfer_section(key_prefix=f"biz_{business_id}")

    with tab_monthly:
        tab_help("pro_mensuelle")
        _render_monthly_view(business_id)

    with tab_global:
        tab_help("pro_globale")
        _render_global_view(business_id)

    with tab_simulator:
        tab_help("pro_simulateur")
        render_simulator(business_id)


# ---------------------------------------------------------------------------
# Vue mensuelle
# ---------------------------------------------------------------------------

def _render_monthly_view(business_id: BusinessId) -> None:
    today = date.today()
    current_year = today.year

    col_y, col_m = st.columns(2)
    with col_y:
        year: int = st.selectbox(
            "Année",
            [current_year, current_year - 1],
            key=f"mv_year_{business_id}",
        )
    with col_m:
        default_idx = today.month - 1
        month_label: str = st.selectbox(
            "Mois",
            _MONTHS_LIST,
            index=default_idx,
            key=f"mv_month_{business_id}",
        )
    month = _MONTHS_MAP[month_label]

    try:
        df = read_transactions(business_id=str(business_id), year=year, month=month)
    except Exception as exc:
        st.error(f"Impossible de charger les transactions : {exc}")
        return

    period_label = f"{month_label} {year}"

    # --- Bilan ---
    # Le vrai prélèvement URSSAF (fait le mois suivant) remplace l'estimation de ce mois
    try:
        paid = paid_by_month(read_urssaf_payments(business_id=str(business_id))).get((year, month))
    except Exception:
        paid = None
    summary = compute_ytd_summary(df, business_id, year, urssaf_paid=paid)
    benefices = summary["net_margin"]

    st.subheader(f"Bilan — {period_label}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("CA brut", f"{summary['ca']:,.2f} €")
    if paid is not None:
        c2.metric(
            "URSSAF prélevée", f"{paid:,.2f} €",
            help=f"Estimée à {summary['urssaf_estimated']:,.2f} € ; le vrai prélèvement la remplace.",
        )
    else:
        c2.metric(
            "URSSAF estimée", f"{summary['urssaf_estimated']:,.2f} €",
            help="Pas encore prélevée : l'URSSAF prélève le mois suivant. Le montant prélevé "
                 "remplacera cette estimation.",
        )
    c3.metric("Dépenses", f"{summary['expenses']:,.2f} €")
    c4.metric(
        "Bénéfices",
        f"{benefices:,.2f} €",
        delta=f"{benefices / summary['ca'] * 100:.1f} %" if summary["ca"] > 0 else None,
    )

    st.divider()

    # --- Dépenses par catégorie, avec variation sur le mois précédent ---
    st.subheader("Dépenses par catégorie")
    prev_year, prev_month = (year, month - 1) if month > 1 else (year - 1, 12)
    try:
        prev_df = read_transactions(business_id=str(business_id), year=prev_year, month=prev_month)
    except Exception:
        prev_df = None
    render_spending_breakdown(
        df, prev_df, key=f"pro_breakdown_{business_id}", by="category",
        empty_message="Aucune dépense sur ce mois.",
    )

    st.divider()

    # --- Tableau revenus par catégorie ---
    st.subheader("Revenus par catégorie")
    rev_df = aggregate_revenue_by_category(df, business_id)
    if rev_df.is_empty():
        st.info("Aucun revenu sur ce mois.")
    else:
        totals = pl.DataFrame({
            "category": ["Total"],
            "ca_brut": [rev_df["ca_brut"].sum()],
            "urssaf": [rev_df["urssaf"].sum()],
            "ca_net": [rev_df["ca_net"].sum()],
            "pct_ca": [100.0],
        })
        display_rev = pl.concat([rev_df, totals]).rename({
            "category": "Catégorie",
            "ca_brut": "CA Brut (€)",
            "urssaf": "URSSAF estimée (€)",
            "ca_net": "CA Net (€)",
            "pct_ca": "% CA net",
        })
        st.dataframe(
            display_rev.to_pandas(),
            width='stretch',
            hide_index=True,
            column_config={
                "CA Brut (€)": st.column_config.NumberColumn(format="%.2f €"),
                "URSSAF estimée (€)": st.column_config.NumberColumn(format="%.2f €"),
                "CA Net (€)": st.column_config.NumberColumn(format="%.2f €"),
                "% CA net": st.column_config.NumberColumn(format="%.1f %%"),
            },
        )


# ---------------------------------------------------------------------------
# Vue globale
# ---------------------------------------------------------------------------

def _render_global_view(business_id: BusinessId) -> None:
    today = date.today()
    current_year = today.year

    period_type: str = st.radio(
        "Période",
        ["Année complète", "Période personnalisée"],
        horizontal=True,
        key=f"gv_period_type_{business_id}",
    )

    if period_type == "Année complète":
        year: int = st.selectbox(
            "Année",
            [current_year, current_year - 1],
            key=f"gv_year_{business_id}",
        )
        date_from = date(year, 1, 1)
        date_to = date(year, 12, 31)
    else:
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            sm_label: str = st.selectbox("Mois début", _MONTHS_LIST, key=f"gv_sm_{business_id}")
        with c2:
            sy: int = st.selectbox(
                "Année début", [current_year, current_year - 1], key=f"gv_sy_{business_id}"
            )
        with c3:
            em_label: str = st.selectbox(
                "Mois fin", _MONTHS_LIST, index=len(_MONTHS_LIST) - 1, key=f"gv_em_{business_id}"
            )
        with c4:
            ey: int = st.selectbox(
                "Année fin", [current_year, current_year - 1], key=f"gv_ey_{business_id}"
            )
        sm, em = _MONTHS_MAP[sm_label], _MONTHS_MAP[em_label]
        date_from = date(sy, sm, 1)
        date_to = date(ey, em, calendar.monthrange(ey, em)[1])

    try:
        df = read_transactions(business_id=str(business_id), date_from=date_from, date_to=date_to)
    except Exception as exc:
        st.error(f"Impossible de charger les transactions : {exc}")
        return

    if df.is_empty():
        st.info("Aucune transaction sur la période sélectionnée.")
        return

    summary = compute_ytd_summary(df, business_id, date_from.year)
    if summary["is_above_threshold"] and period_type == "Année complète":
        st.warning(
            f"⚠️ CA ({summary['ca']:,.2f} €) dépasse le seuil micro-entreprise "
            f"({summary['ca_threshold']:,.2f} €). Consultez un expert-comptable."
        )
    elif summary["is_above_tva_threshold"] and period_type == "Année complète":
        st.warning(
            f"⚠️ CA ({summary['ca']:,.2f} €) dépasse le seuil de franchise en base de TVA "
            f"({summary['tva_threshold']:,.2f} €). Vous devrez facturer la TVA à partir du "
            "1er jour du mois de dépassement — consultez un expert-comptable."
        )

    # --- Tableau croisé dépenses ---
    st.subheader("Dépenses par catégorie et par mois")
    exp_pivot = pivot_by_category_month(df, "expense")
    if exp_pivot.is_empty():
        st.info("Aucune dépense sur la période.")
    else:
        _show_pivot(exp_pivot)

    st.divider()

    # --- Tableau croisé revenus ---
    st.subheader("Revenus par catégorie et par mois")
    rev_pivot = pivot_by_category_month(df, "income")
    if rev_pivot.is_empty():
        st.info("Aucun revenu sur la période.")
    else:
        _show_pivot(rev_pivot)

    st.divider()

    # --- Graphique évolution ---
    st.subheader("Évolution revenus / dépenses")
    monthly = aggregate_monthly_from_df(df)
    if monthly["revenue"].sum() > 0 or monthly["expenses"].sum() > 0:
        fig = px.line(
            monthly.to_pandas(),
            x="month_label",
            y=["revenue", "expenses"],
            labels={"month_label": "Mois", "value": "€", "variable": ""},
            color_discrete_map={"revenue": "#2ecc71", "expenses": "#e74c3c"},
            markers=True,
        )
        fig.update_layout(legend=dict(orientation="h", y=-0.2))
        st.plotly_chart(fig, width='stretch')
    else:
        st.info("Pas de données pour le graphique.")


def _show_pivot(pivot: pl.DataFrame) -> None:
    """Affiche un tableau croisé avec formatage des colonnes numériques."""
    renamed = pivot.rename({"category": "Catégorie"})
    numeric_cols = [c for c in renamed.columns if c != "Catégorie"]
    col_cfg = {c: st.column_config.NumberColumn(format="%.2f €") for c in numeric_cols}
    st.dataframe(
        renamed.to_pandas(),
        width='stretch',
        hide_index=True,
        column_config=col_cfg,
    )


# ---------------------------------------------------------------------------
# Transactions (catégorisation)
# ---------------------------------------------------------------------------

def _render_transactions(business_id: BusinessId) -> None:
    today = date.today()
    current_year = today.year

    col_y, col_m = st.columns(2)
    with col_y:
        year: int = st.selectbox(
            "Année",
            [current_year, current_year - 1],
            key=f"tx_year_{business_id}",
        )
    with col_m:
        month_options: dict[str, int | None] = {"Tous": None}
        month_options.update({_MONTH_LABELS[m]: m for m in range(1, 13)})
        # Le mois en cours par défaut (position today.month dans la liste,
        # puisque "Tous" occupe l'index 0) ; "Tous" reste sélectionnable.
        default_month_idx = today.month if year == current_year else 0
        sel_label: str = st.selectbox(
            "Mois",
            list(month_options.keys()),
            index=default_month_idx,
            key=f"tx_month_{business_id}",
        )
    sel_month = month_options[sel_label]

    try:
        df = read_transactions(business_id=str(business_id), year=year, month=sel_month)
    except Exception as exc:
        st.error(f"Impossible de charger les transactions : {exc}")
        return

    cat_df = read_categories(business_id=str(business_id))
    _cat_rows = cat_df.to_dicts() if not cat_df.is_empty() else []
    categories_by_direction = {
        "income": ordered_names(_cat_rows, "income"),
        "expense": ordered_names(_cat_rows, "expense"),
    }

    accounts_df = read_accounts(owner=str(business_id))
    account_id = accounts_df["id"][0] if not accounts_df.is_empty() else None
    if account_id is None:
        st.warning("Aucun compte configuré pour cette activité — impossible d'ajouter une transaction.")

    if not df.is_empty():
        stats = categorization_stats(df)
        if stats["pending"] > 0:
            col_stat, col_auto = st.columns([3, 1])
            with col_stat:
                st.caption(
                    f"{stats['pending']} transaction(s) sans catégorie sur {stats['total']} "
                    f"({stats['coverage_pct']:.0f} % couvert)."
                )
            with col_auto:
                if st.button("⚡ Catégoriser auto", key=f"auto_cat_{business_id}", width='stretch'):
                    rules = fetch_categorization_rules()
                    pending_df = get_pending_categorization(df)
                    auto_df = apply_rules(pending_df, rules)
                    updates = [
                        {"id": row["id"], "category": row["category"]}
                        for row in auto_df.iter_rows(named=True)
                        if row.get("category")
                    ]
                    if updates:
                        bulk_update_categories(updates)
                        invalidate_cache()
                        st.toast(f"{len(updates)} transaction(s) catégorisée(s) ✅", icon="✅")
                        st.rerun()
                    else:
                        st.toast("Aucune règle ne correspond.", icon="ℹ️")

    render_editable_transactions(
        df,
        business_id=str(business_id),
        key=f"tx_{business_id}",
        categories_by_direction=categories_by_direction,
        account_id=account_id,
    )
