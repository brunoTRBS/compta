"""Tableau de bord partagé des activités pro (Phi Rising, Booth in Lyon), raconté simplement.

Ce mois-ci : ce que les clients ont payé, l'URSSAF, les frais, ce que l'activité t'a rapporté, la
cagnotte URSSAF et ce que tu peux te verser. Cette année : l'évolution. Les opérations, les
virements, le simulateur et les tableaux détaillés restent dans leurs onglets.
"""

import calendar
from datetime import date

import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

from app.components.breakdown_section import render_spending_breakdown
from app.components.help import tab_help
from app.components.simulator_section import render_simulator
from app.components.story import Step, color, figure_card, month_picker, sentence, staircase
from app.components.transaction_table import render_editable_transactions
from app.components.transfer_section import render_transfer_section
from src.config import (
    CA_THRESHOLDS,
    TVA_FRANCHISE_THRESHOLDS,
    URSSAF_RATES,
    URSSAF_RATES_BY_CATEGORY,
    BusinessId,
)
from src.logic.business_story import (
    BusinessMonth,
    PayYourself,
    business_months,
    change_pct,
    empty_month,
    fixed_costs,
    income_by_category,
    last_paid,
    month_sentence,
    totals,
    urssaf_pot,
    year_sentence,
)
from src.logic.categories import ordered_names
from src.logic.categorizer import apply_rules, categorization_stats, get_pending_categorization
from src.logic.revenue import (
    _MONTH_LABELS,
    aggregate_monthly_from_df,
    aggregate_revenue_by_category,
    compute_ytd_summary,
    pivot_by_category_month,
)
from src.logic.urssaf_paid import covered_month
from src.logic.wording import eur, month_name, percent_change
from src.services.db_reader import (
    invalidate_cache,
    read_accounts,
    read_categories,
    read_transactions,
    read_urssaf_payments,
)
from src.services.supabase import (
    bulk_update_categories,
    fetch_categorization_rules,
    update_transaction,
)

_MONTHS_LIST: list[str] = [_MONTH_LABELS[m] for m in range(1, 13)]
_MONTHS_MAP: dict[str, int] = {v: k for k, v in _MONTH_LABELS.items()}

_CLIENTS = "Payé par les clients"
_COSTS = "Frais de l'activité"
_RESULT = "Ce que l'activité t'a rapporté"


def render_dashboard(business_id: BusinessId, business_name: str) -> None:
    tab_month, tab_year, tab_tx, tab_transfer, tab_simulator = st.tabs(
        ["Ce mois-ci", "Cette année et évolution", "🏷️ Opérations", "🔁 Virement", "🧮 Et si… (simulateur)"]
    )

    data = _load(business_id)

    with tab_month:
        tab_help("pro_mensuelle")
        if data is not None:
            _render_month(business_id, business_name, *data)

    with tab_year:
        tab_help("pro_globale")
        if data is not None:
            _render_year(business_id, business_name, *data)

    with tab_tx:
        tab_help("pro_transactions")
        _render_transactions(business_id)

    with tab_transfer:
        tab_help("virement")
        render_transfer_section(key_prefix=f"biz_{business_id}")

    with tab_simulator:
        tab_help("pro_simulateur")
        render_simulator(business_id)


def _load(business_id: BusinessId) -> tuple[pl.DataFrame, pl.DataFrame, dict] | None:
    """Toutes les opérations de l'activité, ses prélèvements URSSAF, et chaque mois calculé."""
    try:
        transactions = read_transactions(business_id=str(business_id))
    except Exception as exc:
        st.error(f"Impossible de charger les opérations : {exc}")
        return None
    try:
        payments = read_urssaf_payments(business_id=str(business_id))
    except Exception:
        payments = pl.DataFrame()
    return transactions, payments, business_months(transactions, payments, business_id)


def _first_month(months: dict) -> tuple[int, int]:
    today = date.today()
    return min(months) if months else (today.year, today.month)


# ---------------------------------------------------------------------------
# Ce mois-ci
# ---------------------------------------------------------------------------

def _render_month(business_id: BusinessId, name: str, transactions: pl.DataFrame,
                  payments: pl.DataFrame, months: dict) -> None:
    year, month = month_picker(f"biz_{business_id}_month", _first_month(months))
    m: BusinessMonth = months.get((year, month)) or empty_month(year, month)
    month_df = transactions.filter(
        (pl.col("date").dt.year() == year) & (pl.col("date").dt.month() == month)
    ) if not transactions.is_empty() else transactions

    sentence(month_sentence(name, m))
    urssaf_label = "URSSAF prélevée" if m.urssaf.is_paid else "URSSAF à prévoir"
    staircase([
        Step(_CLIENTS, m.paid_by_clients, "in"),
        Step(urssaf_label, m.urssaf.used, "out"),
        Step(_COSTS, m.costs, "out"),
        Step(_RESULT, m.result, "level"),
    ], key=f"biz_{business_id}_stairs")

    col_in, col_urssaf, col_costs = st.columns(3)
    with col_in:
        income = income_by_category(month_df, year, month)
        figure_card(_CLIENTS, m.paid_by_clients, "blue", list(income.items()),
                    note="Les catégories que tu choisis dans « À classer » (BNC, BIC…).")
    with col_urssaf:
        _urssaf_card(business_id, m, month_df)
    with col_costs:
        costs = (
            month_df.filter(pl.col("amount") < 0)
            .with_columns(pl.col("category").fill_null("Pas encore classé"))
            .group_by("category").agg(pl.col("amount").sum().abs())
            .sort("amount", descending=True)
        ) if not month_df.is_empty() else pl.DataFrame({"category": [], "amount": []})
        figure_card(_COSTS, m.costs, "orange",
                    [(r["category"], r["amount"]) for r in costs.to_dicts()])

    today = date.today()
    if (year, month) == (today.year, today.month):
        st.divider()
        col_pay, col_pot = st.columns(2)
        with col_pay:
            _render_pay_yourself(business_id, transactions, months)
        with col_pot:
            _render_pot(months)
    st.divider()
    _render_urssaf_corrections(business_id, payments)

    with st.expander(f"Comparer les frais avec {month_name(12 if month == 1 else month - 1)}"):
        prev_year, prev_month = (year, month - 1) if month > 1 else (year - 1, 12)
        prev_df = transactions.filter(
            (pl.col("date").dt.year() == prev_year) & (pl.col("date").dt.month() == prev_month)
        ) if not transactions.is_empty() else None
        render_spending_breakdown(
            month_df, prev_df, key=f"pro_breakdown_{business_id}", by="category",
            empty_message="Aucun frais sur ce mois.",
        )

    with st.expander("Voir le tableau des revenus du mois (URSSAF par catégorie)"):
        _render_revenue_table(month_df, business_id)

    st.caption("Une opération mal rangée ? Onglet **🏷️ Opérations** pour la corriger ou en ajouter une, "
               "onglet **🔁 Virement** pour déplacer de l'argent entre tes comptes.")


def _rate(business_id: BusinessId, category: str) -> float:
    rates = URSSAF_RATES_BY_CATEGORY.get(business_id, {})
    return float(rates.get(category, URSSAF_RATES[business_id]))


def _urssaf_card(business_id: BusinessId, m: BusinessMonth, month_df: pl.DataFrame) -> None:
    if m.urssaf.is_paid:
        title = "URSSAF prélevée"
        lines = [("Estimée pendant le mois", m.urssaf.estimated), ("Vraiment prélevée", m.urssaf.paid)]
        dates = ", ".join(d.strftime("%d/%m/%Y") for d in m.urssaf.payment_dates)
        note = f"Prélevée le {dates}. Le vrai prélèvement remplace l'estimation."
    else:
        title = "URSSAF à prévoir (estimation)"
        summary = compute_ytd_summary(month_df, business_id, m.year) if not month_df.is_empty() else None
        lines = [
            (f"{category} : {eur(amount)} × {_rate(business_id, category) * 100:.0f} %",
             amount * _rate(business_id, category))
            for category, amount in income_by_category(month_df, m.year, m.month).items()
        ]
        note = ("Retirée tout de suite, elle grandit à chaque paiement client du mois. "
                "Quand l'URSSAF prélève (le mois suivant), le montant prélevé remplace l'estimation.")
        if summary and summary["stripe_fees"] > 0:
            note += f" Les frais Stripe ({eur(summary['stripe_fees'])}) sont retirés avant le calcul."
    figure_card(title, m.urssaf.used, "orange", lines, note=note)


def _render_pay_yourself(business_id: BusinessId, transactions: pl.DataFrame, months: dict) -> None:
    today = date.today()
    accounts = read_accounts(owner=str(business_id))
    balance = float(accounts["balance"].cast(pl.Float64, strict=False).fill_null(0).sum()) if not accounts.is_empty() else 0.0
    due = sum(u.used for u in urssaf_pot(months, today))
    fixed = fixed_costs(transactions, today)
    pay = PayYourself(balance, due, sum(f.amount for f in fixed))

    with st.container(border=True):
        st.markdown("#### Combien tu peux te verser")
        for label, amount, sign in [
            ("Sur le compte pro aujourd'hui", pay.balance, ""),
            ("URSSAF pas encore prélevée", pay.urssaf_due, "− "),
            ("Frais fixes du mois prochain", pay.fixed, "− "),
            ("Coussin de sécurité", pay.cushion, "− "),
        ]:
            left, right = st.columns([3, 2])
            left.markdown(label)
            right.markdown(f"**{sign}{eur(amount)}**")
        left, right = st.columns([3, 2])
        left.markdown("**Tu peux te verser**")
        if pay.amount > 0:
            right.markdown(f"### :green[{eur(pay.amount)}]")
        else:
            right.markdown("### :orange[0 €]")
            st.caption(f"Il manque {eur(pay.amount)} pour tout couvrir : mieux vaut attendre les "
                       "prochains paiements clients.")
        with st.expander("Quels frais fixes ?"):
            if fixed:
                for f in fixed:
                    left, right = st.columns([3, 2])
                    left.markdown(f.label)
                    right.markdown(f"**{eur(f.amount)}**")
            else:
                st.markdown("Aucun frais ne revient chaque mois.")
            st.caption("Repérés tout seuls : les frais vus dans chacun des 3 derniers mois (moyenne). "
                       "Les frais Stripe n'en font pas partie : ils suivent les ventes.")
        if not accounts.is_empty() and accounts["last_synced_at"].drop_nulls().len() > 0:
            st.caption(f"Solde du compte mis à jour le {str(accounts['last_synced_at'].drop_nulls().max())[:10]}.")


def _status(u, today: date) -> str:
    if u.is_paid:
        return f"Prélevé le {u.payment_dates[-1].strftime('%d/%m')}" if u.payment_dates else "Prélevé"
    if (u.year, u.month) == (today.year, today.month):
        return "Estimé · grandit encore"
    return "Estimé · pas encore prélevé"


def _render_pot(months: dict) -> None:
    today = date.today()
    pot = urssaf_pot(months, today)
    paid = last_paid(months, today)
    with st.container(border=True):
        st.markdown("#### Cagnotte URSSAF")
        st.markdown(f"À garder sur le compte pro : **:orange[{eur(sum(u.used for u in pot))}]**")
        for u in ([paid] if paid else []) + pot:
            left, mid, right = st.columns([2, 3, 2])
            left.markdown(month_name(u.month, capitalize=True))
            mid.caption(_status(u, today))
            right.markdown(f"~~{eur(u.used)}~~" if u.is_paid else f"**{eur(u.used)}**")
        if len(pot) > 1:
            st.caption("Seuls les mois **estimés** restent dans la cagnotte : "
                       + " + ".join(eur(u.used) for u in pot) + f" = {eur(sum(u.used for u in pot))}.")
        elif pot:
            st.caption("Seuls les mois **estimés** restent dans la cagnotte : un mois déjà prélevé en sort.")
        else:
            st.caption("Rien à garder pour l'URSSAF pour l'instant.")


def _render_urssaf_corrections(business_id: BusinessId, payments: pl.DataFrame) -> None:
    """Choisir le mois que paie un prélèvement URSSAF, quand ce n'est pas le mois d'avant."""
    with st.expander("Un prélèvement URSSAF ne paie pas le mois d'avant ?"):
        if payments.is_empty():
            st.markdown("Aucun prélèvement URSSAF enregistré pour cette activité. Dans **À classer**, "
                        "choisis « ⛔ Ne pas compter » sur la ligne URSSAF du compte pro : elle sera rangée "
                        "en « URSSAF prélevée ».")
            return
        rows = payments.sort("date", descending=True).to_dicts()
        choice = st.selectbox(
            "Prélèvement", range(len(rows)), key=f"urssaf_fix_{business_id}",
            format_func=lambda i: (f"{rows[i]['date'].strftime('%d/%m/%Y')} · {eur(rows[i]['amount'])} · "
                                   f"paie {_month_text(covered_month(rows[i]['date'], rows[i].get('urssaf_month')))}"),
        )
        row = rows[choice]
        auto = covered_month(row["date"])
        options: list[tuple[int, int] | None] = [None]
        index = row["date"].year * 12 + row["date"].month - 1
        options += [((index - k) // 12, (index - k) % 12 + 1) for k in range(0, 13)]
        current = row.get("urssaf_month")
        current_key = (current.year, current.month) if current else None
        picked = st.selectbox(
            "Pour le mois de", options, index=options.index(current_key) if current_key in options else 0,
            key=f"urssaf_fix_month_{business_id}_{row['id']}",
            format_func=lambda o: f"Automatique : le mois d'avant ({_month_text(auto)})" if o is None else _month_text(o),
        )
        if st.button("Enregistrer", key=f"urssaf_fix_save_{business_id}", disabled=picked == current_key):
            update_transaction(row["id"], {"urssaf_month": date(*picked, 1).isoformat() if picked else None})
            invalidate_cache()
            st.toast("Mois du prélèvement enregistré ✅")
            st.rerun()
        st.caption("Par défaut, un prélèvement paie le mois d'avant (prélevé en novembre → paie octobre).")


def _month_text(ym: tuple[int, int]) -> str:
    return f"{month_name(ym[1])} {ym[0]}"


def _render_revenue_table(df: pl.DataFrame, business_id: BusinessId) -> None:
    rev_df = aggregate_revenue_by_category(df, business_id) if not df.is_empty() else pl.DataFrame()
    if rev_df.is_empty():
        st.info("Aucun revenu sur ce mois.")
        return
    totals_row = pl.DataFrame({
        "category": ["Total"],
        "ca_brut": [rev_df["ca_brut"].sum()],
        "urssaf": [rev_df["urssaf"].sum()],
        "ca_net": [rev_df["ca_net"].sum()],
        "pct_ca": [100.0],
    })
    display_rev = pl.concat([rev_df, totals_row]).rename({
        "category": "Catégorie",
        "ca_brut": "Payé par les clients (€)",
        "urssaf": "URSSAF estimée (€)",
        "ca_net": "Après URSSAF (€)",
        "pct_ca": "Part (%)",
    })
    money = st.column_config.NumberColumn(format="%.2f €")
    st.dataframe(
        display_rev.to_pandas(), width="stretch", hide_index=True,
        column_config={
            "Payé par les clients (€)": money, "URSSAF estimée (€)": money, "Après URSSAF (€)": money,
            "Part (%)": st.column_config.NumberColumn(format="%.1f %%"),
        },
    )


# ---------------------------------------------------------------------------
# Cette année et évolution
# ---------------------------------------------------------------------------

def _render_year(business_id: BusinessId, name: str, transactions: pl.DataFrame,
                 payments: pl.DataFrame, months: dict) -> None:
    today = date.today()
    first_year = _first_month(months)[0]
    years = list(range(today.year, first_year - 1, -1)) or [today.year]
    col_year, _ = st.columns([1, 4])
    year = col_year.selectbox("Année", years, key=f"biz_{business_id}_year")
    last_month = today.month if year == today.year else 12

    now, before = totals(months, year, last_month), totals(months, year - 1, last_month)
    sentence(year_sentence(name, year, last_month, now, before, ongoing=year == today.year))

    _year_chart(business_id, months, year, last_month)

    col_cat, col_costs = st.columns(2)
    with col_cat:
        _render_categories(business_id, transactions, year, last_month)
    with col_costs:
        _render_year_costs(transactions, now, before, year, last_month)

    _render_recent_months(months, year, last_month)
    _render_ceiling(business_id, now.paid_by_clients, year)

    with st.expander("Voir les tableaux détaillés (année ou période au choix)"):
        _render_global_view(business_id)


def _year_chart(business_id: BusinessId, months: dict, year: int, last_month: int) -> None:
    rows = [months.get((year, mo)) or empty_month(year, mo) for mo in range(1, last_month + 1)]
    labels = [month_name(r.month)[:4].capitalize() for r in rows]
    fig = go.Figure([
        go.Bar(name=_CLIENTS, x=labels, y=[r.paid_by_clients for r in rows],
               marker={"color": color("blue")}, hovertemplate="%{y:,.0f} €<extra>" + _CLIENTS + "</extra>"),
        go.Bar(name=_RESULT, x=labels, y=[r.result for r in rows],
               marker={"color": [color("green") if r.result >= 0 else color("orange") for r in rows]},
               hovertemplate="%{y:,.0f} €<extra>" + _RESULT + "</extra>"),
    ])
    fig.update_layout(
        barmode="group", height=300, margin={"l": 8, "r": 8, "t": 8, "b": 8},
        legend={"orientation": "h", "y": -0.15}, yaxis={"ticksuffix": " €", "separatethousands": True},
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig, width="stretch", key=f"biz_{business_id}_year_chart",
                    config={"displayModeBar": False})
    st.caption("En orange : un mois où l'activité a coûté plus qu'elle n'a rapporté.")


def _render_categories(business_id: BusinessId, transactions: pl.DataFrame, year: int, last_month: int) -> None:
    st.markdown("#### Tes revenus par catégorie")
    now = income_by_category(transactions, year, last_month)
    before = income_by_category(transactions, year - 1, last_month)
    if not now:
        st.caption("Aucun paiement client sur cette période.")
        return
    for category, amount in now.items():
        left, mid, right = st.columns([3, 2, 2])
        left.markdown(f"**{category}** · URSSAF {_rate(business_id, category) * 100:.0f} %")
        mid.markdown(f"**{eur(amount)}**")
        right.caption(percent_change(change_pct(amount, before.get(category, 0.0))))
    period = f"janvier–{month_name(last_month)} {year - 1}" if last_month < 12 else str(year - 1)
    st.caption(f"Les catégories que tu choisis déjà dans « À classer ». Pourcentages comparés à {period}.")


def _render_year_costs(transactions: pl.DataFrame, now, before, year: int, last_month: int) -> None:
    st.markdown(f"#### {_COSTS}")
    ongoing = year == date.today().year
    when = "depuis janvier" if ongoing or last_month < 12 else f"en {year}"
    text = f"**:orange[{eur(now.costs)}]** {when}"
    pct = change_pct(now.costs, before.costs)
    if pct is not None:
        text += f", soit {abs(pct):.0f} % de {'plus' if pct > 0 else 'moins'} qu'en {year - 1}" if abs(pct) >= 5 \
            else f", autant qu'en {year - 1}"
    st.markdown(text + ".")
    if year == date.today().year:
        fixed = sum(f.amount for f in fixed_costs(transactions, date.today()))
        if fixed > 0:
            st.markdown(f"Les frais fixes (**{eur(fixed)} par mois**) passent même les mois sans client.")


def _render_recent_months(months: dict, year: int, last_month: int) -> None:
    st.markdown("#### Les derniers mois")
    rows = [months.get((year, mo)) or empty_month(year, mo) for mo in range(last_month, 0, -1)]
    table = pl.DataFrame({
        "Mois": [month_name(r.month, capitalize=True) for r in rows],
        _CLIENTS: [eur(r.paid_by_clients) for r in rows],
        "URSSAF": [
            f"{eur(r.urssaf.used)} prélevé (estimé {eur(r.urssaf.estimated)})"
            if r.urssaf.is_paid and abs(r.urssaf.gap) >= 0.5
            else f"{eur(r.urssaf.used)} {'prélevé' if r.urssaf.is_paid else 'estimé'}"
            for r in rows
        ],
        "Frais": [eur(r.costs) for r in rows],
        _RESULT: [eur(r.result) if r.result >= 0 else f"A coûté {eur(r.result)}" for r in rows],
    })
    st.dataframe(table.to_pandas(), width="stretch", hide_index=True)


def _render_ceiling(business_id: BusinessId, paid_by_clients: float, year: int) -> None:
    ceiling = float(CA_THRESHOLDS[business_id])
    tva = float(TVA_FRANCHISE_THRESHOLDS[business_id])
    share = paid_by_clients / ceiling * 100 if ceiling else 0
    with st.container(border=True):
        st.markdown("#### Plafond de la micro-entreprise")
        if paid_by_clients > ceiling:
            st.warning(f"En {year}, tes clients ont payé {eur(paid_by_clients)} : c'est plus que le plafond "
                       f"de la micro-entreprise ({eur(ceiling)}). Parles-en à un expert-comptable.")
        elif paid_by_clients > tva:
            st.warning(f"Tu as dépassé le seuil de la TVA ({eur(tva)}) : tu devras facturer la TVA à partir "
                       "du 1er jour du mois de dépassement. Parles-en à un expert-comptable.")
        else:
            st.markdown(f"Tu en es à **{share:.0f} %** ({eur(paid_by_clients)} sur {eur(ceiling)}) : tout va bien.")
        st.progress(min(share / 100, 1.0))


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
