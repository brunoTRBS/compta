"""Les briques communes des pages budget : la phrase du mois, les barres du mois, les cartes « D'où vient
ce chiffre ? », les barres simples et le choix du mois.

Une couleur par idée, la même partout : bleu = ce qui rentre, orange = ce qui sort,
vert = mis de côté, gris foncé = ce que tu as.
"""

import re
from dataclasses import dataclass
from datetime import date

import plotly.graph_objects as go
import streamlit as st

from src.logic.wording import WHERE_FROM, eur, month_name

# Des teintes moyennes, lisibles sur fond clair comme sur fond sombre (la détection du thème
# n'est pas fiable au premier affichage : les couleurs changeaient après le premier clic)
_COLORS: dict[str, str] = {
    "blue": "#3D7DD8",
    "orange": "#D9661A",
    "green": "#2E9C7F",
    "level": "#8A867D",
    "muted": "#B5B0A5",
}


def color(name: str) -> str:
    return _COLORS[name]


_COLORED = re.compile(r"\*\*:(\w+)\[(.+?)\]\*\*")
_BOLD = re.compile(r"\*\*(.+?)\*\*")


def _to_html(markdown: str) -> str:
    """Le petit sous-ensemble markdown des phrases (**gras**, **:couleur[texte]**) en HTML."""
    html = _COLORED.sub(
        lambda m: f'<strong style="color:{_COLORS.get(m.group(1), "inherit")}">'
                  f"{m.group(2)}</strong>",
        markdown,
    )
    return _BOLD.sub(r"<strong>\1</strong>", html)


def sentence(markdown: str) -> None:
    """La phrase qui résume une période, en grand."""
    st.markdown(
        f'<p style="font-size:1.3rem;line-height:1.6;margin:0 0 0.5rem">{_to_html(markdown)}</p>',
        unsafe_allow_html=True,
    )


@dataclass(frozen=True)
class Step:
    """Une marche de l'escalier.

    kind : « level » (ce que tu as à un moment), « in » (rentré), « out » (sorti), « saved »
    (mis de côté). amount est toujours positif, sauf un niveau à découvert.
    """

    label: str
    amount: float
    kind: str


_STEP_COLOR = {"level": "level", "in": "blue", "out": "orange", "saved": "green"}


def staircase(steps: list[Step], key: str) -> None:
    """Les barres du mois, toutes posées sur la même ligne : où tu en étais, ce qui est rentré,
    ce qui est sorti, ce qui est mis de côté, où tu arrives."""
    signs = {"level": "", "in": "+ ", "out": "− ", "saved": "− "}
    texts = [
        (f"− {eur(s.amount)}" if s.kind == "level" and s.amount < 0 else f"{signs[s.kind]}{eur(s.amount)}")
        for s in steps
    ]
    top = max([abs(s.amount) for s in steps] + [1.0])
    fig = go.Figure(go.Bar(
        x=[s.label for s in steps],
        y=[s.amount for s in steps],
        marker={"color": [color(_STEP_COLOR[s.kind]) for s in steps]},
        text=texts,
        textposition="outside",
        cliponaxis=False,
        hoverinfo="skip",
        width=0.55,
    ))
    low = min([s.amount for s in steps] + [0.0])
    fig.update_layout(
        height=280,
        margin={"l": 8, "r": 8, "t": 28, "b": 8},
        showlegend=False,
        yaxis={"visible": False, "range": [low * 1.15, top * 1.15]},
        xaxis={"tickfont": {"size": 14}},
        font={"size": 15},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


def figure_card(title: str, amount: float, tone: str, lines: list[tuple[str, float]],
                note: str = "") -> None:
    """Un gros chiffre, et en dessous le détail qui l'explique (replié)."""
    with st.container(border=True):
        st.caption(title)
        st.markdown(f"## :{_STREAMLIT_TONE[tone]}[{eur(amount)}]")
        with st.expander(WHERE_FROM):
            for label, value in lines:
                left, right = st.columns([3, 2])
                left.markdown(label)
                right.markdown(f"**{eur(value)}**")
            if note:
                st.caption(note)


# Couleurs natives de Streamlit (elles suivent le thème clair ou sombre)
_STREAMLIT_TONE = {"blue": "blue", "orange": "orange", "green": "green", "level": "gray"}


def simple_bars(items: list[tuple[str, float]], tone: str, key: str) -> None:
    """Barres horizontales, la plus grande en haut, avec le montant au bout."""
    if not items:
        return
    total = sum(v for _, v in items) or 1.0
    fig = go.Figure(go.Bar(
        x=[v for _, v in items],
        y=[label for label, _ in items],
        orientation="h",
        marker={"color": color(tone)},
        text=[f"{eur(v)} · {v / total * 100:.0f} %" for _, v in items],
        textposition="outside",
        cliponaxis=False,
        hoverinfo="skip",
    ))
    fig.update_layout(
        height=44 * len(items) + 40,
        margin={"l": 8, "r": 110, "t": 8, "b": 8},
        bargap=0.55,
        showlegend=False,
        xaxis={"visible": False},
        yaxis={"autorange": "reversed", "title": None, "automargin": True, "ticksuffix": "  "},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


def _month_index(year: int, month: int) -> int:
    return year * 12 + month - 1


def month_picker(key: str, first: tuple[int, int], last: tuple[int, int] | None = None) -> tuple[int, int]:
    """‹ Novembre 2026 › : le mois affiché, avec des flèches pour passer au mois d'avant ou d'après.

    Args:
        first: le premier mois proposé (année, mois).
        last: le dernier mois proposé ; par défaut le mois en cours.
    """
    today = date.today()
    last = last or (today.year, today.month)
    start, end = _month_index(*first), _month_index(*last)
    options = list(range(end, start - 1, -1))  # le plus récent d'abord
    state = f"{key}_index"
    if st.session_state.get(state) not in options:
        st.session_state[state] = end

    def shift(step: int) -> None:
        target = st.session_state[state] + step
        if start <= target <= end:
            st.session_state[state] = target

    col_prev, col_month, col_next, _ = st.columns([2, 3, 2, 4])
    col_prev.button("‹ Mois précédent", key=f"{key}_prev", on_click=shift, args=(-1,),
                    disabled=st.session_state[state] <= start, width="stretch")
    col_month.selectbox(
        "Mois affiché", options, key=state, label_visibility="collapsed",
        format_func=lambda i: f"{month_name(i % 12 + 1, capitalize=True)} {i // 12}",
    )
    at_end = st.session_state[state] >= end
    col_next.button("Mois suivant ›", key=f"{key}_next", on_click=shift, args=(1,),
                    disabled=at_end, width="stretch",
                    help="C'est le mois en cours : il n'y a pas encore de mois suivant." if at_end else None)
    index = st.session_state[state]
    return index // 12, index % 12 + 1
