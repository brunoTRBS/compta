"""
Constantes métier centralisées.
Mettre à jour les taux URSSAF chaque année (source : urssaf.fr/portail/home/independant/mes-cotisations).
"""

from decimal import Decimal
from enum import StrEnum


class BusinessId(StrEnum):
    PHI_RISING = "phi_rising"
    BOOTH_IN_LYON = "booth_in_lyon"
    PERSONAL = "personal"
    HOUSEHOLD = "household"  # compte commun : budget du foyer (ex-indicateur is_household)


# Compte commun du foyer : ses transactions ne doivent pas entrer telles quelles
# dans le budget perso (dépenses du conjoint, prêt, charges couvertes par la
# participation mensuelle) — elles sont importées sous l'activité « household ».
JOINT_ACCOUNT_NAME = "Compte commun"

# Repères pour trier les opérations du compte commun (voir logic/household.py) :
# la carte de l'utilisatrice sur ce compte, et son nom tel qu'il apparaît dans
# les libellés de virement.
JOINT_OWN_CARD = "3935"

# Catégorie réservée : une ligne qui la porte n'entre dans aucun budget (déjà comptée ailleurs :
# par exemple l'URSSAF payée, dont le montant est calculé), mais reste dans le solde du compte.
IGNORED_CATEGORY = "À ne pas compter"

# Catégorie d'un vrai prélèvement URSSAF (sur le compte pro). Ce n'est pas une dépense de plus : il
# remplace l'URSSAF estimée du mois qu'il paie. La déclaration est mensuelle, donc un prélèvement
# paie par défaut le mois d'avant (colonne urssaf_month pour corriger une ligne).
URSSAF_PAID_CATEGORY = "URSSAF prélevée"

# Catégorie d'une rentrée qui rembourse une dépense avancée (vacances entre amis…) : elle réduit
# les dépenses au lieu de compter comme un revenu.
REIMBURSEMENT_CATEGORY = "Remboursement"
# Catégorie des frais Stripe (dépense pro) : déduits du chiffre d'affaires.
STRIPE_FEES_CATEGORY = "Frais Stripe"
JOINT_OWN_NAME_PATTERNS = ("CHARLOTTE PARIS", "PARIS CHARLOTTE")
# Ce qu'on laisse toujours sur un compte pro avant de se verser quelque chose (« Tu peux te verser »).
SAFETY_CUSHION = 250.0

# Virement mensuel reçu sur le compte commun → dépense dans le budget perso.
# Le revenu correspondant est déjà compté dans le bénéfice Phi Rising.
PARTICIPATION_LABEL = "Participation foyer (loyer + charges)"
PARTICIPATION_CATEGORY = "Loyer & prêt"
# Catégorie (rentrée du foyer) d'un virement reçu de sa part : la classer ainsi crée sa
# dépense « Participation foyer » dans le budget perso.
HOUSEHOLD_PARTICIPATION_CATEGORY = "Participation Charlotte"

# Sorties du compte commun qui ne sont pas des dépenses communes : affichées à part
HOUSEHOLD_NON_COMMON_CATEGORIES = ("Bruno (perso & épargne)",)
# Au-delà de ce montant, une opération du foyer est proposée comme exceptionnelle
# (hors budget courant), sauf si sa catégorie est par nature régulière.
EXCEPTIONAL_THRESHOLD = 1000
HOUSEHOLD_REGULAR_CATEGORIES = ("Salaire Bruno", "Participation Charlotte", "Loyer & prêt")
# Rentrées versées en avance : un salaire reçu à partir du NEXT_MONTH_FROM_DAY (ex : le 28 octobre)
# paie le mois suivant (novembre) — il compte donc dans le budget du mois suivant. La date réelle
# reste celle de la banque (solde, contrôle des comptes). Corrigeable ligne par ligne.
NEXT_MONTH_CATEGORIES = ("Salaire Bruno",)
NEXT_MONTH_FROM_DAY = 20
# Cartes du compte commun, pour la répartition « par qui »
JOINT_CARD_OWNERS = {JOINT_OWN_CARD: "Charlotte", "1295": "Bruno"}


class TransactionSource(StrEnum):
    BANK = "bank"
    STRIPE = "stripe"
    MANUAL = "manual"


# ---------------------------------------------------------------------------
# URSSAF — Taux de cotisations sociales (micro-entreprise)
# Taux "principal" par activité, utilisé comme fallback pour les catégories
# non listées dans URSSAF_RATES_BY_CATEGORY.
# ---------------------------------------------------------------------------
URSSAF_RATES: dict[BusinessId, Decimal] = {
    BusinessId.PHI_RISING: Decimal("0.28"),     # BNC (taux principal)
    BusinessId.BOOTH_IN_LYON: Decimal("0.23"),  # revenus déclarés
}

# Taux par catégorie de revenu — prioritaire sur URSSAF_RATES.
# Phi Rising  : BNC 28 %, BIC 27 %, ND 0 % (frais Stripe déduits du BNC)
# Booth in Lyon : Évenement Privé 23 %, ND 0 %
URSSAF_RATES_BY_CATEGORY: dict[BusinessId, dict[str, Decimal]] = {
    BusinessId.PHI_RISING: {
        "BNC": Decimal("0.28"),
        "BIC": Decimal("0.27"),
        "ND": Decimal("0.00"),
    },
    BusinessId.BOOTH_IN_LYON: {
        "ND": Decimal("0.00"),
        "Évenement Privé": Decimal("0.23"),
    },
}

# Plafonds de CA annuels micro-entreprise 2024
CA_THRESHOLDS: dict[BusinessId, Decimal] = {
    BusinessId.PHI_RISING: Decimal("77700"),     # BNC / services
    BusinessId.BOOTH_IN_LYON: Decimal("77700"),  # BIC services
}

# Franchise en base de TVA 2024 (pas de TVA sous ces seuils)
TVA_FRANCHISE_THRESHOLDS: dict[BusinessId, Decimal] = {
    BusinessId.PHI_RISING: Decimal("36800"),
    BusinessId.BOOTH_IN_LYON: Decimal("36800"),
}

# ---------------------------------------------------------------------------
# Versements libératoires de l'impôt sur le revenu (optionnel)
# À activer si l'option a été choisie auprès de l'URSSAF
# ---------------------------------------------------------------------------
VERSEMENT_LIBERATOIRE_RATES: dict[BusinessId, Decimal] = {
    BusinessId.PHI_RISING: Decimal("0.022"),     # 2.2 % BNC
    BusinessId.BOOTH_IN_LYON: Decimal("0.017"),  # 1.7 % BIC services
}

# ---------------------------------------------------------------------------
# Budget Perso — solde d'ouverture
# Le suivi dans l'app a commencé en mai 2025 ; le solde réel disponible fin
# avril 2025 (avant la première transaction trackée) n'était pas 0.
# Point de départ fixe du cumul "Total fin du mois" sur Budget Perso.
# ---------------------------------------------------------------------------
PERSO_OPENING_BALANCE = Decimal("1230.10")
PERSO_OPENING_BALANCE_YEAR = 2025
PERSO_OPENING_BALANCE_MONTH = 5  # s'applique à partir de ce mois inclus


