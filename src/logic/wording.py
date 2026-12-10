"""Les mots de l'application : un seul mot par idée, le même sur toutes les pages.

Règle d'affichage : jamais de signe moins tout seul devant un montant. On écrit « 220 € perdus »,
« 10 € de moins » ou « a coûté 120 € », pour que chaque chiffre se lise sans calcul.
"""

# Le vocabulaire commun (voir aussi la page Guide)
INCOME = "Ce qui est rentré"
SPENT = "Ce qui est sorti"
SAVED = "Mis de côté"
START_OF_MONTH = "Au début du mois"
END_OF_MONTH = "À la fin du mois"
CLIENTS_PAID = "Payé par les clients"
URSSAF_TO_PLAN = "URSSAF à prévoir"
BUSINESS_EARNED = "Ce que l'activité t'a rapporté"
WHERE_FROM = "D'où vient ce chiffre ?"

MONTHS: dict[int, str] = {
    1: "janvier", 2: "février", 3: "mars", 4: "avril", 5: "mai", 6: "juin",
    7: "juillet", 8: "août", 9: "septembre", 10: "octobre", 11: "novembre", 12: "décembre",
}
MONTHS_SHORT: dict[int, str] = {
    1: "Jan", 2: "Fév", 3: "Mar", 4: "Avr", 5: "Mai", 6: "Juin",
    7: "Juil", 8: "Août", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Déc",
}

# En dessous de ce montant, on considère qu'il n'y a pas de changement
_FLAT = 1.0


def eur(value: float) -> str:
    """Montant arrondi à l'euro, sans signe : « 1 480 € ». Le sens est porté par les mots."""
    return f"{abs(value):,.0f} €".replace(",", " ")


def month_name(month: int, capitalize: bool = False) -> str:
    """« novembre », ou « Novembre » en début de phrase."""
    name = MONTHS[month]
    return name.capitalize() if capitalize else name


def gained_or_lost(value: float) -> str:
    """« 160 € gagnés », « 220 € perdus » ou « ni gagné ni perdu »."""
    if abs(value) < _FLAT:
        return "ni gagné ni perdu"
    return f"{eur(value)} {'gagnés' if value > 0 else 'perdus'}"


def more_or_less(value: float) -> str:
    """« 160 € de plus », « 10 € de moins » ou « pareil »."""
    if abs(value) < _FLAT:
        return "pareil"
    return f"{eur(value)} de {'plus' if value > 0 else 'moins'}"


def earned_or_cost(value: float) -> str:
    """Pour une activité : « a rapporté 2 400 € » ou « a coûté 120 € »."""
    if value < 0:
        return f"a coûté {eur(value)}"
    return f"a rapporté {eur(value)}"


def percent_change(value: float | None) -> str:
    """« + 47 % », « − 24 % », « stable » (moins de 5 %) ou « nouveau » (rien avant)."""
    if value is None:
        return "nouveau"
    if abs(value) < 5:
        return "stable"
    return f"{'+' if value > 0 else '−'} {abs(value):.0f} %"
