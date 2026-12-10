"""Catégories : une seule liste pour tous les budgets (Moi, Foyer, activités pro).

Une catégorie est une ligne (activité, nom, sens) de la table categories. Chaque nom existe
pour toutes les activités, sauf les revenus pro (BNC, BIC, ND, Évenement Privé) qui fixent le
taux URSSAF et restent sur les activités pro. Chaque catégorie appartient à un groupe
(Logement, Alimentation…) : les graphiques montrent l'essentiel par groupe, le détail par
catégorie, et les menus listent les catégories groupe par groupe.

Renommer une catégorie vers un nom qui existe déjà la fusionne avec celui-ci.
"""

from typing import Any

from src.config import (
    HOUSEHOLD_NON_COMMON_CATEGORIES,
    HOUSEHOLD_PARTICIPATION_CATEGORY,
    PARTICIPATION_CATEGORY,
    REIMBURSEMENT_CATEGORY,
    STRIPE_FEES_CATEGORY,
    URSSAF_PAID_CATEGORY,
)

# Proposées seulement aux activités pro : les revenus pro (taux URSSAF) et l'URSSAF prélevée
PRO_ONLY_CATEGORIES = frozenset({"BNC", "BIC", "ND", "Évenement Privé", URSSAF_PAID_CATEGORY})

# Catégories dont dépendent des calculs : on ne les renomme pas et on ne les fusionne pas
# ailleurs, ni ne les supprime (Épargne → ligne Épargne du budget perso ; revenus pro → taux
# URSSAF ; frais Stripe → déduits du CA ; participation, Bruno, salaire, remboursement → budget
# du foyer et vue d'ensemble).
PROTECTED_CATEGORIES = frozenset({
    "Épargne", STRIPE_FEES_CATEGORY, PARTICIPATION_CATEGORY, HOUSEHOLD_PARTICIPATION_CATEGORY,
    REIMBURSEMENT_CATEGORY, "Salaire Bruno", *HOUSEHOLD_NON_COMMON_CATEGORIES, *PRO_ONLY_CATEGORIES,
})

SCOPE_LABELS: dict[str, str] = {
    "personal": "Moi",
    "household": "Notre foyer",
    "phi_rising": "Phi Rising",
    "booth_in_lyon": "Booth in Lyon",
}
ALL_SCOPES: tuple[str, ...] = tuple(SCOPE_LABELS)
PRO_SCOPES: tuple[str, ...] = ("phi_rising", "booth_in_lyon")

# Ordre d'affichage des groupes
GROUPS: tuple[str, ...] = (
    "Logement",
    "Alimentation",
    "Transport",
    "Loisirs",
    "Santé",
    "Vie courante",
    "Épargne",
    "Activité pro",
    "Hors dépenses communes",
    "Revenus",
)
NO_GROUP = "Sans groupe"


def scopes_for(name: str) -> tuple[str, ...]:
    """Les activités où une catégorie est proposée : toutes, sauf les revenus pro."""
    return PRO_SCOPES if name in PRO_ONLY_CATEGORIES else ALL_SCOPES


def _group_order(group: str | None) -> int:
    return GROUPS.index(group) if group in GROUPS else len(GROUPS)


def ordered_names(categories: list[dict[str, Any]], direction: str | None = None) -> list[str]:
    """Noms de catégories pour un menu : dépenses puis rentrées, groupe par groupe (ordre GROUPS),
    puis par nom. Chaque nom n'apparaît qu'une fois.

    Args:
        categories: lignes de la table categories (name, direction, group_name).
        direction: 'expense' ou 'income' pour ne garder qu'un sens ; None pour les deux.
    """
    seen: dict[str, tuple[int, int, str]] = {}
    for cat in categories:
        if direction is not None and cat["direction"] != direction:
            continue
        key = (0 if cat["direction"] == "expense" else 1, _group_order(cat.get("group_name")),
               cat["name"].lower())
        seen[cat["name"]] = min(seen.get(cat["name"], key), key)
    return sorted(seen, key=seen.__getitem__)


def resolve_category(
    current: str | None,
    chosen: str | None,
    valid: set[str],
) -> tuple[str | None, bool]:
    """Catégorie finale d'une opération après un choix, dans un budget donné.

    Args:
        current: catégorie actuelle ; chosen: catégorie choisie (None = pas de choix) ;
            valid: catégories qui existent pour ce budget et ce sens.

    Returns:
        (catégorie finale, choix refusé ?) — un choix inconnu du budget est refusé ; sans choix,
        la catégorie actuelle est gardée si elle reste valable, sinon effacée.
    """
    rejected = bool(chosen) and chosen not in valid
    if chosen and not rejected:
        return chosen, False
    if current and current in valid:
        return current, rejected
    return None, rejected


def validate_rename(old: str, new: str) -> str | None:
    """Message d'erreur si le renommage / la fusion est interdit, sinon None."""
    new = new.strip()
    if not new:
        return "Le nouveau nom ne peut pas être vide."
    if new == old:
        return "Le nouveau nom est identique à l'ancien."
    if old in PROTECTED_CATEGORIES:
        return (
            f"« {old} » ne peut pas être renommée ni fusionnée : des calculs en dépendent "
            "(ligne Épargne, taux URSSAF, frais Stripe, budget du foyer)."
        )
    return None


def plan_category_rows(
    old_rows: list[dict[str, Any]],
    new_keys: set[tuple[str, str]],
) -> tuple[list[str], list[str]]:
    """Que faire des lignes de la table categories lors d'un renommage ?

    Args:
        old_rows: lignes {id, business_id, direction} portant l'ancien nom.
        new_keys: {(business_id, direction)} qui existent déjà sous le nouveau nom.

    Returns:
        (ids_à_renommer, ids_à_supprimer) — une ligne dont le nouveau nom existe déjà
        pour la même activité et le même sens est supprimée (fusion).
    """
    to_rename: list[str] = []
    to_delete: list[str] = []
    for row in old_rows:
        if (row["business_id"], row["direction"]) in new_keys:
            to_delete.append(row["id"])
        else:
            to_rename.append(row["id"])
    return to_rename, to_delete


def list_rows(categories: list[dict[str, Any]], direction: str) -> list[dict[str, Any]]:
    """Une ligne par nom de catégorie d'un sens : {name, group, pro_only}.

    Trié par groupe (ordre GROUPS) puis par nom.
    """
    by_name: dict[str, dict[str, Any]] = {}
    for cat in categories:
        if cat["direction"] != direction:
            continue
        row = by_name.setdefault(
            cat["name"],
            {"name": cat["name"], "group": NO_GROUP, "pro_only": cat["name"] in PRO_ONLY_CATEGORIES},
        )
        if cat.get("group_name"):
            row["group"] = cat["group_name"]
    return sorted(by_name.values(), key=lambda r: (_group_order(r["group"]), r["name"].lower()))


def missing_rows(categories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Lignes à créer pour que chaque catégorie soit proposée dans toutes les activités, avec son
    groupe. Les revenus pro restent où ils sont : chacun fixe le taux URSSAF d'une activité
    précise (BNC pour Phi Rising, Évenement Privé pour Booth…)."""
    existing = {(c["business_id"], c["name"], c["direction"]) for c in categories}
    groups = {(c["name"], c["direction"]): c.get("group_name") for c in categories if c.get("group_name")}
    to_create = []
    for name, direction in sorted({(c["name"], c["direction"]) for c in categories}):
        if name in PRO_ONLY_CATEGORIES:
            continue
        for scope in scopes_for(name):
            if (scope, name, direction) not in existing:
                to_create.append({"business_id": scope, "name": name, "direction": direction,
                                  "group_name": groups.get((name, direction))})
    return to_create


def new_category_rows(name: str, direction: str, group: str | None) -> list[dict[str, Any]]:
    """Lignes à créer pour une nouvelle catégorie : une par activité concernée."""
    return [{"business_id": scope, "name": name, "direction": direction, "group_name": group}
            for scope in scopes_for(name)]


def diff_list(
    current: list[dict[str, Any]],
    edited: list[dict[str, Any]],
    direction: str,
) -> tuple[dict[str, str | None], list[str], list[str]]:
    """Différences entre la liste actuelle et la liste modifiée à l'écran.

    Args:
        current: lignes de la table categories (id, business_id, name, direction, group_name).
        edited: lignes {name, group, delete} d'un sens.
        direction: 'expense' ou 'income' (la liste affichée).

    Returns:
        (changements_de_groupe {nom: groupe ou None}, ids_à_supprimer, erreurs) — une catégorie
        protégée n'est pas supprimée.
    """
    current_groups = {
        c["name"]: c.get("group_name") or NO_GROUP for c in current if c["direction"] == direction
    }
    group_changes: dict[str, str | None] = {}
    to_delete: list[str] = []
    errors: list[str] = []
    for row in edited:
        if row.get("delete"):
            if row["name"] in PROTECTED_CATEGORIES:
                errors.append(f"« {row['name']} » ne peut pas être supprimée : des calculs en dépendent.")
                continue
            to_delete.extend(
                c["id"] for c in current if c["name"] == row["name"] and c["direction"] == direction
            )
            continue
        if row["group"] != current_groups.get(row["name"], NO_GROUP):
            group_changes[row["name"]] = None if row["group"] == NO_GROUP else row["group"]
    return group_changes, to_delete, errors
