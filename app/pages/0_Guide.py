"""Page Guide — le tutoriel complet : comment se servir de l'app, page par page, avec des exemples."""

import streamlit as st

from app.components.auth import require_auth

st.set_page_config(page_title="Guide", page_icon="📘", layout="wide")
require_auth()
st.title("📘 Guide de l'application")
st.caption(
    "Comment se servir de l'app, page par page, avec des exemples et des scénarios. "
    "Chaque page a aussi sa bulle ℹ️ en haut à droite : elle rappelle l'essentiel de la page ou de l'onglet."
)


def _page(title: str, role: str, sees: list[str], does: list[str], example: str) -> None:
    """Une page de l'app : à quoi elle sert, ce qu'on y voit, ce qu'on y fait, un exemple."""
    with st.expander(title):
        st.markdown(f"**À quoi ça sert** — {role}")
        col_sees, col_does = st.columns(2)
        with col_sees:
            st.markdown("**Ce que tu y vois**\n\n" + "\n".join(f"- {line}" for line in sees))
        with col_does:
            st.markdown("**Ce que tu y fais**\n\n" + "\n".join(f"- {line}" for line in does))
        st.info(f"**Exemple** — {example}")


def _scenario(title: str, situation: str, steps: list[str], result: str) -> None:
    """Un cas concret : la situation, les gestes, ce que l'app en fait."""
    with st.expander(title):
        st.markdown(f"**La situation** — {situation}")
        st.markdown("**Ce que tu fais**\n\n" + "\n".join(f"{i}. {step}" for i, step in enumerate(steps, 1)))
        st.success(f"**Résultat** — {result}")


tab_start, tab_routine, tab_pages, tab_scenarios, tab_lexicon, tab_help = st.tabs([
    "🚀 Démarrer", "📅 Ma routine", "🧭 Page par page", "🎬 Exemples", "📖 Les mots", "🛟 Dépannage & limites",
])

# ===========================================================================
# DÉMARRER
# ===========================================================================
with tab_start:
    st.header("Chaque semaine, 3 gestes")
    st.markdown(
        """
1. **🔄 Importer** : tu télécharges les relevés de tes banques (fichiers **CSV**) et tu les déposes.
2. **📥 À classer** : pour chaque ligne, tu dis **pour qui elle compte** et sa **catégorie**, puis tu cliques sur **Enregistrer**.
3. **👀 Regarder** : tu ouvres **Mon budget**, **Budget du foyer**, **Phi Rising** ou **Booth in Lyon**.

Tu n'écris plus rien à la main. Et plus tu coches **Pareil la prochaine fois**, moins il reste de lignes à classer.
"""
    )

    st.header("Le circuit")
    st.code(
        """
 Relevés CSV        🔄 Importer          📥 À classer                   Les budgets
 (tes banques) ─►   l'app lit les   ─►   pour chaque ligne :       ─►   👤 Mon budget   🏠 Budget du foyer
                    lignes, sans         « Ça compte pour » +           💼 Phi Rising    📸 Booth in Lyon
                    doublon              catégorie, puis Enregistrer          │
                                              ▲                              ▼
                                       🧭 Règles (l'app apprend)       🧮 Tout ensemble · 🏦 Patrimoine

 Pour corriger après coup : 🔎 Transactions      Pour les catégories et la sauvegarde : ⚙️ Paramètres
""",
        language=None,
    )

    st.header("Tes comptes")
    st.markdown(
        """
Chaque ligne a un **compte** (« Payé avec ») et un budget où elle **compte** (« Ça compte pour »).
Le compte propose un budget au départ ; **tu peux toujours le changer ligne par ligne**.

| Compte | Banque | Ça compte pour (au départ) | Comment il arrive |
|---|---|---|---|
| Compte perso | BoursoBank | 👤 **Moi** | relevé CSV |
| Compte commun | Crédit Mutuel | 🏠 **Notre foyer** | relevé CSV |
| Livret épargne | BoursoBank | 👤 Moi (épargne) | relevé CSV, ou solde saisi à la main |
| Compte pro coaching | Hello Bank | 💼 **Phi Rising** | relevé CSV (ou saisie à la main) |
| Compte pro photobooth | Revolut | 📸 **Booth in Lyon** | saisie à la main, pour l'instant |
"""
    )

    st.header("Les quatre budgets")
    st.markdown(
        """
- 👤 **Moi** : **ton** argent. Tes revenus comptent le **bénéfice de Phi Rising**, les virements reçus de
  Booth in Lyon et les retraits du Livret. Ta **part du foyer** y est une dépense (« Loyer & prêt »).
- 🏠 **Notre foyer** : le compte commun. Ce que Bruno et toi y mettez, et tout ce qui en sort (prêt, courses,
  assurances…).
- 💼 **Phi Rising** et 📸 **Booth in Lyon** : tes deux activités, avec chiffre d'affaires, URSSAF, dépenses et bénéfice.

Une ligne ne compte que dans **un seul** budget. Un achat perso payé avec la carte du commun ? Tu changes
« Ça compte pour » en **👤 Moi**. Une dépense payée avec le compte pro mais qui est pour toi ? Pareil.
"""
    )

    st.header("Première fois, pas à pas")
    st.markdown(
        """
1. **🔄 Importer** → dépose le CSV de **BoursoBank**. La première fois, l'app demande à quel compte il correspond :
   choisis *Compte perso (Boursobank)*. Elle s'en souviendra. Clique sur **Importer**.
2. Même chose avec le CSV du **Crédit Mutuel** (garde le nom de fichier d'origine : c'est le numéro du compte) et celui de **Hello Bank**.
3. **📥 À classer** → passe les lignes en revue, puis **Enregistrer**.
4. **👤 Mon budget → Ce mois-ci** et **🏠 Budget du foyer** : tes chiffres du mois.
"""
    )

# ===========================================================================
# ROUTINE
# ===========================================================================
with tab_routine:
    st.header("Chaque semaine — 10 à 15 minutes")
    st.markdown(
        """
| # | Où | Ce que tu fais |
|---|---|---|
| 1 | Sites des banques | Télécharge les CSV (la période depuis le dernier import suffit : les doublons sont ignorés). |
| 2 | 🔄 **Importer** | Dépose les fichiers, regarde l'aperçu, clique sur **Importer**. |
| 3 | 📥 **À classer** | Pour chaque ligne fausse, change **Ça compte pour** ou **Catégorie**. Coche **Pareil la prochaine fois** pour un commerçant habituel. Clique sur **✅ Enregistrer**. |
| 4 | 📥 **À classer** (bas de page) | Vérifie le **Contrôle des comptes** : chaque compte doit être complet. |
| 5 | 👤 / 🏠 | Un coup d'œil à **Mon budget** et **Budget du foyer** : où part l'argent ce mois-ci ? |
"""
    )
    st.header("Chaque mois — côté pro")
    st.markdown(
        """
- **🔄 Importer → Stripe** : synchronise les paiements du mois pour chaque activité.
- **💼 Phi Rising / 📸 Booth in Lyon → Ce mois-ci** : ce que les clients ont payé, l'URSSAF, les frais, ce que l'activité t'a rapporté, et **combien tu peux te verser**.
- **🧮 Simulateur** (dans chaque activité) : prévois les mois à venir.
- Ta **part du foyer** et tes virements entre comptes ne se saisissent pas à la main : ils arrivent par les relevés.
"""
    )
    st.header("Exemple : un dimanche soir")
    st.info(
        """
**20 h 00** — tu télécharges les CSV. **20 h 03** — tu les déposes sur Importer : *31 opérations lues, 18 déjà importées,
13 nouvelles*. **20 h 04** — **Importer**. **20 h 05** — À classer : 13 lignes. Tu changes 2 achats du commun en **👤 Moi**,
tu ranges « Boulangerie » en Courses avec **Pareil la prochaine fois** coché, tu cliques **Enregistrer**.
**20 h 10** — contrôle des comptes ✅. Terminé.
"""
    )

# ===========================================================================
# PAGE PAR PAGE
# ===========================================================================
with tab_pages:
    st.markdown("Déplie une page pour voir à quoi elle sert, ce que tu y vois, ce que tu y fais, et un exemple.")

    _page(
        "🔄 Importer — déposer tes relevés",
        "Lire les relevés bancaires (CSV) et les paiements Stripe. Ce qui est déjà importé ou déjà saisi à la main n'est jamais recréé.",
        [
            "une zone pour déposer un ou plusieurs CSV (BoursoBank, Crédit Mutuel, Hello Bank)",
            "pour chaque compte : opérations lues, déjà importées, déjà saisies à la main, nouvelles",
            "la liste des nouvelles opérations avec ce qu'elles deviendront (🏠 Notre foyer · ↘️ Ta part du foyer · 🔁 Virement entre mes comptes · 💰 Budget)",
            "un bandeau « N opérations à classer » après l'import",
            "plus bas, la synchro Stripe",
        ],
        [
            "dépose les CSV ; au 1er import d'un compte, choisis son nom (il est retenu ensuite)",
            "vérifie l'aperçu, puis clique sur **Importer**",
            "Stripe : choisis l'activité et la date de départ, puis **Synchroniser**",
        ],
        "Tu déposes un relevé Bourso déjà importé à moitié : l'aperçu annonce « 20 déjà importées, 6 nouvelles ». Seules les 6 sont enregistrées.",
    )
    _page(
        "📥 À classer — les lignes qui attendent",
        "Ranger en un seul endroit tout ce que l'import n'a pas pu décider seul.",
        [
            "**une seule liste**, avec pour chaque ligne : la date, **Payé avec** (le compte), le libellé, le montant",
            "**Ça compte pour** : 🏠 Notre foyer · 👤 Moi · 💼 Phi Rising · 📸 Booth in Lyon · 🔁 Virement entre mes comptes",
            "**Catégorie** (✨ = déjà proposée d'après tes choix passés) et la case **Pareil la prochaine fois**",
            "**Plus de détails** : de / vers pour un virement, mot reconnu, libellé de la banque, « ne pas compter dans le mois »",
            "en bas : le **Contrôle des comptes** et un menu 🛠️ Outils",
        ],
        [
            "change **Ça compte pour** si le budget est faux (tout ce qui vient du compte commun compte pour le foyer, sauf si tu le changes)",
            "choisis la **Catégorie**",
            "coche **Pareil la prochaine fois** pour qu'une règle range les prochaines seules",
            "clique sur **✅ Enregistrer** : les lignes que tu n'as pas touchées sont validées telles quelles",
        ],
        "Une ligne « DELIVEROO » payée avec le compte commun arrive en 🏠 Notre foyer. Tu passes **Ça compte pour** sur **👤 Moi**, la catégorie sur *Restaurants & bars*, tu coches **Pareil la prochaine fois**. La prochaine fois, elle ira directement chez toi.",
    )
    _page(
        "👤 Mon budget",
        "Suivre ton argent : ce qui est rentré, ce qui est sorti, ce que tu as mis de côté, ce qu'il te reste.",
        [
            "2 onglets : **Ce mois-ci** · **Cette année et évolution**",
            "**Ce mois-ci** : une phrase qui résume le mois, puis l'escalier *au début du mois → rentré → sorti → mis de côté → à la fin du mois*",
            "sous chaque chiffre, **D'où vient ce chiffre ?** donne le détail",
            "**Où part l'argent** : barres par groupe, détail par catégorie ; **Ce qui a changé** : les catégories qui s'écartent de ta moyenne des 3 mois d'avant",
            "**Cette année** : ce que tu avais à la fin de chaque mois, et une carte par catégorie avec son évolution",
        ],
        [
            "change de mois avec les flèches ‹ ›",
            "corrige ou ajoute une opération à la main (espèces) dans **Corriger ou ajouter une opération**, en bas de Ce mois-ci",
            "active **Ajouter les dépenses communes du foyer** pour la vue d'ensemble (ta part n'est comptée qu'une fois)",
        ],
        "En octobre : Revenus 3 120 €, Dépenses 1 480 €, Épargne 300 € → Différence 1 340 €. Tu vois que « Alimentation » monte de 12 % : tu ouvres le groupe pour voir quelle catégorie.",
    )
    _page(
        "🏠 Budget du foyer",
        "Suivre le compte commun : ce que vous y mettez, ce qui en sort, qui paie quoi.",
        [
            "2 onglets : **Ce mois-ci** et **Cette année et évolution**",
            "une phrase et 4 barres : mis sur le compte, dépenses communes, argent de Bruno pour lui, reste du mois ; puis le solde réel",
            "**Qui a mis combien** et **Qui a payé les dépenses communes** (par carte, prélèvements)",
            "**Ce que chacun dépense pour soi** : toi (tous tes comptes perso) et Bruno (seulement le compte commun)",
            "**Où part l'argent du foyer**, puis les opérations mises à part et **Corriger les opérations du mois** (repliés)",
        ],
        [
            "corrige un libellé ou une catégorie dans **Corriger les opérations du mois**, en bas de Ce mois-ci",
            "coche **Ne pas compter dans le mois** pour sortir un gros montant ponctuel du budget courant",
        ],
        "Le relevé du commun contient le salaire de Bruno (2 614 €), ton virement de 950 €, le prêt (829 €) : « Qui a mis combien » te montre 73 % Bruno, 27 % toi.",
    )
    _page(
        "💼 Phi Rising / 📸 Booth in Lyon — les activités",
        "Piloter une micro-entreprise : CA, cotisations URSSAF, dépenses, bénéfice, et prévoir les mois à venir.",
        [
            "5 onglets : **Ce mois-ci** · **Cette année et évolution** · Opérations · Virement · **Et si… (simulateur)**",
            "**Ce mois-ci** : une phrase et 4 barres (payé par les clients, URSSAF, frais, ce que l'activité t'a rapporté)",
            "**Combien tu peux te verser** : le compte pro, moins l'URSSAF pas encore prélevée, les frais fixes du mois prochain et un coussin de 250 €",
            "**Cagnotte URSSAF** : les mois estimés, pas encore prélevés",
            "**Cette année** : l'évolution mois par mois, tes revenus par catégorie, le plafond de la micro-entreprise, et les tableaux détaillés",
        ],
        [
            "synchronise **Stripe** (page Importer) pour les paiements clients",
            "ajoute à la main les virements clients et les charges, ou importe le relevé (Hello Bank)",
            "utilise le **Simulateur** pour prévoir ce qu'il te restera",
        ],
        "Phi Rising en octobre : les clients ont payé 2 400 € (BNC), URSSAF 672 €, frais 180 € → l'activité t'a rapporté 1 548 €. Ce montant est aussi compté dans Mon budget.",
    )
    _page(
        "🧮 Simulateur (dans chaque activité)",
        "Prévoir un mois : « si je fais ces prestations, combien me reste-t-il ? ». Rien n'est enregistré.",
        [
            "un tableau où tu ajoutes des prestations : mois, nom, type de revenu (BNC, BIC, ND…), montant, frais Stripe",
            "tes **charges pro par mois**, proposées d'après tes 3 derniers mois",
            "le total : chiffre d'affaires, URSSAF, charges, **ce qu'il te reste**, mois par mois",
            "une alerte si ton CA de l'année dépasse le plafond de la micro-entreprise",
        ],
        [
            "ajoute ou modifie des lignes (le « + » du tableau)",
            "ajuste les charges du mois ; coche le versement libératoire si tu y es",
        ],
        "Novembre : 3 séances à 300 € (BNC). URSSAF 252 € (28 %), charges 120 € → il te reste 528 €.",
    )
    _page(
        "🧮 Tout ensemble",
        "Tout sur une page : Moi, Phi Rising, Booth in Lyon et Notre foyer côte à côte.",
        [
            "revenus, dépenses et solde de chaque budget",
            "l'évolution de l'année, budget par budget",
            "le détail par compte réel (flux du mois + solde) et les mouvements internes",
        ],
        ["choisis l'année et le mois en haut de la page"],
        "Tu veux savoir ce que « rapporte » le mois : tu lis la colonne Total (Moi + Phi + Booth). Le foyer est à part : il contient les revenus de Bruno.",
    )
    _page(
        "🏦 Patrimoine",
        "Voir ce que tu possèdes, compte par compte, et son évolution.",
        [
            "le patrimoine net total et par propriétaire",
            "la répartition par type de compte et le détail des comptes",
            "l'évolution des soldes dans le temps",
        ],
        [
            "les soldes se mettent à jour tout seuls à chaque import de relevé",
            "pour un compte non importé : **Mettre à jour un solde**",
            "corrige une erreur de saisie dans **Historique des soldes**",
        ],
        "Tu as noté 12 450 € sur le Livret : tu le saisis une fois par mois, le graphique d'évolution se construit.",
    )
    _page(
        "🧭 Règles",
        "Voir, corriger et tester les règles qui rangent automatiquement les opérations.",
        [
            "le tableau de toutes les règles : mot reconnu, budget visé, sens, catégorie, « Ranger dans », priorité, actif",
            "deux compteurs : **Opérations** (libellés reconnus) et **Appliquée à** (victoires)",
            "le nombre de règles **masquées** (battues par une plus prioritaire)",
        ],
        [
            "modifie, désactive ou supprime une règle, puis **Enregistrer**",
            "**Tester un libellé** pour voir quelle règle le range",
            "**Appliquer** les règles aux opérations déjà importées sans catégorie (aperçu avant)",
        ],
        "Les règles de départ du foyer (Leclerc, Carrefour…) ne s'appliquent qu'à **Notre foyer**. Pour ranger aussi tes achats perso chez Leclerc, tu crées une règle avec **Budget visé = Moi**.",
    )
    _page(
        "🔎 Transactions",
        "Retrouver n'importe quelle opération, la corriger, la déplacer, ou agir sur plusieurs d'un coup.",
        [
            "une liste de toutes les opérations, tous budgets confondus",
            "des filtres : période, budgets, comptes, recherche (sans accents), sens, catégories, montant, à vérifier, hors du mois, virements",
            "trois chiffres : nombre, rentrées, dépenses du résultat",
            "en haut : le tableau **Coût des projets** (dépensé − remboursé = coût net) quand tu as posé des projets",
        ],
        [
            "corrige **libellé, budget, catégorie, ne pas compter dans le mois** dans le tableau, puis **Enregistrer**",
            "coche des lignes (« Sél. ») puis applique un budget / une catégorie / un **projet** à toutes",
            "exporte la recherche en CSV ; supprime avec confirmation",
        ],
        "Tu cherches « leclerc » sur « Tout » : 14 lignes. Tu les coches, Budget → Notre foyer, **Appliquer** : elles quittent ton budget perso.",
    )
    _page(
        "⚙️ Paramètres",
        "Régler les catégories, sauvegarder, vérifier les connexions.",
        [
            "**Catégories** : Liste (la même pour tous les budgets), Renommer / fusionner",
            "**Sauvegarde** : un CSV de toutes tes opérations",
            "**Statut des connexions** et **Cache**",
        ],
        [
            "change le groupe d'une catégorie, ou retire-la de la liste",
            "ajoute une catégorie : elle est proposée dans tous les budgets",
            "télécharge une **sauvegarde** avant un gros changement",
        ],
        "Tu fusionnes « Repas » dans « Repas du midi » : les 84 opérations et les règles concernées sont mises à jour d'un coup.",
    )

# ===========================================================================
# EXEMPLES
# ===========================================================================
with tab_scenarios:
    st.markdown("Des cas concrets, avec les gestes exacts. Les montants sont des exemples.")

    st.subheader("Les achats par carte")
    _scenario(
        "🥖 Du pain avec ta carte du compte commun",
        "Le relevé du commun contient « PAIEMENT CB … MARIE BLACHERE CARTE 3935 ». L'app ne connaît pas encore ce commerçant : la ligne attend dans À classer, déjà rangée dans 🏠 Notre foyer.",
        [
            "Ouvre **À classer** : la ligne dit « Payé avec : Compte commun », « Ça compte pour : 🏠 Notre foyer ».",
            "Laisse **Notre foyer** et choisis la catégorie **Courses**.",
            "Coche **Pareil la prochaine fois**, puis **Enregistrer**.",
        ],
        "La ligne est dans le budget du foyer, catégorie Courses. Les prochains achats chez ce commerçant seront classés **sans que tu aies rien à faire**. (Leclerc, Carrefour, SNCF, Matmut… sont déjà connus : ils ne te sont pas demandés.)",
    )
    _scenario(
        "🍔 Un achat perso avec la carte du compte commun",
        "Tu as payé un Deliveroo avec la carte du commun : ce n'est pas une dépense du foyer, c'est la tienne.",
        [
            "Dans **À classer**, sur la ligne, change **Ça compte pour** en **👤 Moi**.",
            "Choisis la catégorie **Restaurants & bars**.",
            "Coche **Pareil la prochaine fois** pour que les prochains Deliveroo aillent seuls chez toi, puis **Enregistrer**.",
        ],
        "La dépense sort du foyer et entre dans **Mon budget**. Tu décides ligne par ligne : l'app ne devine pas qui a payé.",
    )
    _scenario(
        "💼 Une dépense payée avec le compte pro, mais qui est pour toi",
        "Tu as payé un cadeau avec la carte du compte pro. Ce n'est pas une charge de ton activité.",
        [
            "Dans **À classer**, la ligne arrive en 💼 Phi Rising (« Payé avec : Compte pro »).",
            "Change **Ça compte pour** en **👤 Moi** et choisis la catégorie.",
        ],
        "La dépense compte dans **Mon budget** et ne baisse pas le bénéfice de Phi Rising (qui compte déjà comme revenu chez toi) : elle n'est comptée qu'une fois.",
    )
    _scenario(
        "🧾 L'URSSAF prélevée sur le compte pro",
        "Chaque mois, ton relevé pro contient un prélèvement « URSSAF ». Jusqu'à son arrivée, l'app estime l'URSSAF du mois à chaque paiement client. Le prélèvement paie le mois d'avant (déclaration mensuelle) : son montant remplace l'estimation de ce mois.",
        [
            "Dans **À classer**, sur la ligne, choisis la catégorie **URSSAF prélevée** (ou change **Ça compte pour** en **⛔ Ne pas compter** : un prélèvement URSSAF y est rangé tout seul).",
            "Coche **Pareil la prochaine fois** (dans *Plus de détails*, vérifie le mot reconnu : « URSSAF »), puis **Enregistrer**.",
        ],
        "La ligne reste dans le solde du compte (le contrôle des comptes reste ✅). Elle n'est pas une dépense de plus : sur la page de l'activité, l'URSSAF du mois d'avant passe d'« estimée » à « prélevée », et ce que l'activité t'a rapporté se corrige de l'écart.",
    )
    _scenario(
        "🏖️ Des vacances entre amis (avances et remboursements)",
        "Vous partez avec des amis. Tu avances de l'argent pour tout le monde (carte du commun, Bourso, compte pro), puis ils te remboursent par virement ou en liquide.",
        [
            "**Les dépenses** : le budget suit l'argent. Carte du commun → **🏠 Notre foyer**. Bourso ou compte pro → **👤 Moi**. Catégorie *Voyages*, *Restaurants & bars*…",
            "**Les remboursements** : un virement d'ami sur Bourso → **Ça compte pour : 👤 Moi** (ou 🏠 Notre foyer si c'était une dépense du commun), catégorie **Remboursement**.",
            "**Le liquide** : **👤 Mon budget → Corriger ou ajouter une opération → ➕ Ajouter**, en revenu, catégorie **Remboursement**. Quand tu t'en sers, saisis la dépense du même montant.",
            "**Le projet** : page **🔎 Transactions**, période du séjour, coche les lignes, **Projet → Nouveau projet… « Vacances août »**, **Appliquer**.",
        ],
        "Tes dépenses du mois baissent du montant remboursé et tes revenus ne bougent pas. Le tableau **Coût des projets** (en haut de Transactions) donne le coût net du séjour : par exemple 1 100 € dépensés − 450 € remboursés = 650 €.",
    )
    _scenario(
        "🧔 Les achats de Bruno avec sa carte (1295)",
        "Les paiements « CARTE 1295 » sont ceux de Bruno sur le compte commun.",
        [
            "Rien à faire : ils comptent pour 🏠 Notre foyer, comme tout le reste du compte commun.",
            "Si Bruno a fait un achat perso, ou un virement vers son épargne, mets-le dans la catégorie **Bruno (perso & épargne)**.",
        ],
        "Cette catégorie est affichée **à part** des dépenses communes dans Budget du foyer.",
    )

    st.subheader("Les virements")
    _scenario(
        "🏠 Ta part du foyer : 950 € par mois sur le compte commun",
        "Chaque mois, tu verses 950 € vers le commun : loyer et charges.",
        [
            "N'enregistre **rien à la main**. Le virement arrive dans le relevé du commun.",
            "Dans **À classer** : ligne ↘️ « Ta part du foyer », catégorie déjà **Participation Charlotte** (✨). Clique sur **Enregistrer**.",
        ],
        "Pour le **foyer**, c'est une rentrée. Dans **Mon budget**, l'app crée la dépense « Participation foyer » (catégorie Loyer), car ton revenu est déjà compté via le bénéfice de Phi Rising. Si tu l'avais saisie à la main dans les 10 jours, elle est rattachée, **sans doublon**.",
    )
    _scenario(
        "💼 ➜ 👤 Ton virement du compte pro vers BoursoBank",
        "Tu te verses de l'argent de ton compte pro vers ton compte perso.",
        [
            "Il apparaît dans le relevé BoursoBank, avec **Ça compte pour : 🔁 Virement entre mes comptes**.",
            "Les colonnes **De** et **Vers** se lisent comme une phrase : *De : Compte pro → Vers : Compte perso*. Vérifie l'autre compte, puis **Enregistrer**.",
        ],
        "Ni une dépense ni un revenu en plus (ton revenu est déjà compté via le bénéfice de Phi Rising). L'écriture côté pro est créée pour toi.",
    )
    _scenario(
        "💼 ➜ 🏠 Un virement du compte pro vers le compte commun",
        "Tu verses 650 € du compte pro vers le commun.",
        [
            "Dans le relevé du pro : « Ça compte pour : 🔁 Virement entre mes comptes », *Vers : Compte commun*.",
            "Clique sur **Enregistrer**. Le côté du commun vient de son propre relevé (la ligne ↘️ Ta part du foyer).",
        ],
        "La ligne du pro ne compte ni en dépense ni en revenu.",
    )
    _scenario(
        "🐖 Un virement vers ton Livret",
        "Tu mets 300 € de côté sur ton Livret.",
        [
            "Si tu importes aussi le relevé du Livret, les deux côtés sont **reliés automatiquement**.",
            "Sinon, il arrive dans **À classer** (🔁), avec le Livret proposé comme autre compte : **Enregistrer**.",
        ],
        "Le virement n'est pas une dépense : il est compté dans la ligne **Épargne** de Mon budget et réduit ton « Total fin du mois ».",
    )
    _scenario(
        "↩️ Un virement rejeté par la banque",
        "Tu vois « VIR INST … » suivi de « REJ VIR INST … » du même montant : la banque a refusé le virement puis rendu l'argent.",
        ["Rien à faire."],
        "L'app **annule les deux lignes entre elles** : aucun effet sur les budgets, et le solde reste juste.",
    )
    _scenario(
        "⚠️ Une erreur bancaire (aller-retour de 695 €)",
        "La banque a viré par erreur de l'argent du compte pro vers le commun, puis il est revenu : ça n'aurait jamais dû exister.",
        [
            "**Ne supprime pas** la ligne : elle a vraiment bougé le solde du compte.",
            "Dans **À classer**, passe **Ça compte pour** sur **🔁 Virement entre mes comptes** et vérifie l'autre compte dans les colonnes **De** et **Vers** qui apparaissent.",
            "Variante : coche **Ne pas compter dans le mois** (Budget du foyer → Corriger les opérations du mois).",
        ],
        "L'argent sorti est compensé : aucun budget n'est touché, et le **contrôle des comptes** reste ✅.",
    )

    st.subheader("Les cas particuliers")
    _scenario(
        "🎁 Une grosse rentrée ponctuelle (cagnotte du mariage, caution rendue)",
        "2 107 € arrivent sur le commun pour le mariage, et 1 230 € de caution : ça n'arrivera pas tous les mois.",
        [
            "À partir de **1 000 €**, l'app coche déjà **Ne pas compter dans le mois** pour toi.",
            "Sous ce seuil : **Budget du foyer → Corriger les opérations du mois**, coche **Ne pas compter dans le mois**, puis **Enregistrer les corrections**.",
        ],
        "La ligne n'entre plus dans le résumé du mois ni dans les graphiques, mais elle reste dans le **solde réel**. Elle est listée dans « Opérations hors du mois ».",
    )
    _scenario(
        "📅 Une dépense annuelle (assurance, taxe)",
        "Tu paies 420 € d'assurance une fois par an.",
        ["Classe-la normalement (ex. **Assurance habitation**). **Ne coche pas** « Ne pas compter dans le mois »."],
        "Elle revient chaque année : elle fait partie de ton budget. Elle crée simplement un pic dans son mois.",
    )
    _scenario(
        "💵 Une dépense en espèces",
        "Tu paies 15 € en espèces : aucun relevé ne la contiendra.",
        [
            "**👤 Mon budget → Corriger ou ajouter une opération** (en bas de Ce mois-ci) : clique sur **➕ Ajouter une transaction**, remplis la ligne, **Enregistrer**.",
        ],
        "C'est le seul cas où tu saisis à la main une dépense perso : tout le reste vient des relevés.",
    )
    _scenario(
        "🔁 Une opération déjà saisie à la main, puis importée",
        "Tu avais noté « Courses 43 € » lundi ; le relevé l'apporte jeudi.",
        ["Importe le relevé normalement."],
        "Même montant à ±4 jours : l'app **rattache** le relevé à ta saisie au lieu de créer une deuxième ligne. Ton libellé et ta catégorie sont gardés.",
    )

    st.subheader("Prévoir, corriger et entretenir")
    _scenario(
        "🧮 Prévoir un mois côté pro",
        "Tu as trois séances prévues en novembre et tu veux savoir ce qu'il te restera.",
        [
            "Ouvre **💼 Phi Rising → Simulateur**.",
            "Dans le tableau, ajoute tes prestations : mois, nom, type de revenu (BNC), montant.",
            "Vérifie les **charges pro par mois** proposées, puis lis **Il te reste**.",
        ],
        "L'URSSAF est calculée avec les mêmes taux que tes vrais chiffres. Rien n'est enregistré : c'est un brouillon.",
    )
    _scenario(
        "🔎 Retrouver et corriger des opérations après coup",
        "Tu t'aperçois que tous tes « Leclerc » du mois sont rangés chez toi alors que c'est le foyer.",
        [
            "Page **🔎 Transactions**, période *Tout* (ou le mois), recherche « leclerc ».",
            "Coche les lignes dans la colonne **Sél.**.",
            "Plus bas : **Budget → Notre foyer**, puis **Appliquer aux N ligne(s)**.",
        ],
        "Les lignes quittent ton budget perso. Si une catégorie n'existe pas dans le foyer pour certaines, l'app te le dit et ne touche pas à celles-là.",
    )
    _scenario(
        "🧹 Réunir deux catégories",
        "Tu trouves que « Voyages » et « Sorties & loisirs » font doublon pour toi.",
        [
            "Fais d'abord une **sauvegarde** (Paramètres → Sauvegarde).",
            "**⚙️ Paramètres → Catégories → Renommer / fusionner** : choisis « Voyages », tape « Sorties & loisirs ».",
            "Vérifie le nombre d'opérations concernées, puis clique sur **Renommer / fusionner**.",
        ],
        "Toutes les opérations et les règles concernées sont mises à jour d'un coup, dans tous les budgets. Les catégories protégées (Épargne, revenus pro, Frais Stripe, catégories du foyer) ne sont jamais renommées.",
    )
    _scenario(
        "🧭 Une règle range mal certaines opérations",
        "Une règle range des opérations qu'elle ne devrait pas, ou une règle ne se déclenche jamais.",
        [
            "Page **🧭 Règles** : regarde « Appliquée à » et le compteur de règles **masquées**.",
            "Utilise **Tester un libellé** avec le texte du relevé pour voir quelle règle gagne.",
            "Corrige le mot reconnu, le budget visé ou la priorité, puis **Enregistrer**.",
        ],
        "Une règle qui a des opérations mais « Appliquée à » = 0 est battue par une règle plus prioritaire : monte sa priorité ou supprime l'autre.",
    )
    _scenario(
        "✅ Le contrôle des comptes affiche ⚠️",
        "« Compte commun : écart de −47 € ».",
        [
            "Ouvre le **Détail** : il indique la période concernée.",
            "Page **🔎 Transactions**, filtre sur ce compte et cette période : cherche ce qui manque ou ce qui est en trop.",
            "Dépose de nouveau le relevé de cette période sur **Importer** : les opérations manquantes sont ajoutées, sans doublon.",
        ],
        "Cause fréquente : une période non importée, une opération supprimée, ou une saisie manuelle qui ne correspond à rien sur le compte.",
    )

# ===========================================================================
# LES MOTS
# ===========================================================================
with tab_lexicon:
    st.markdown(
        """
| Mot | Ce que ça veut dire |
|---|---|
| **Ce qui est rentré** | L'argent qui arrive vraiment chez toi dans le mois (remplace « Revenus », « Rentrées »). Dans Mon budget, il compte ce que Phi Rising t'a rapporté. |
| **Ce qui est sorti** | L'argent dépensé, moins ce qu'on t'a remboursé (remplace « Dépenses », « Sorties »). Un mois où Phi Rising a coûté de l'argent, ce montant est ici. |
| **Mis de côté** | L'argent envoyé sur le Livret (remplace « Épargne »). Toujours à toi, mais plus disponible pour le mois. |
| **Gagné / perdu** | Rentré − sorti − mis de côté (remplace « Différence », « Solde »). L'app écrit « 220 € perdus » plutôt que « −220 € ». |
| **Au début / à la fin du mois** | Ce que tu as au 1er du mois, puis au dernier jour (remplace « Reste mois précédent », « Total fin du mois »). |
| **Ce que l'activité t'a rapporté** | Payé par les clients − URSSAF − frais (remplace « Bénéfice »). S'il est négatif, l'app écrit « a coûté ». |
| **Payé avec** | Le compte d'où vient la ligne (le relevé où elle apparaît). Tu ne le changes pas. |
| **Ça compte pour** | Le budget où la ligne compte : Notre foyer, Moi, Phi Rising ou Booth in Lyon. Une ligne n'en a qu'un. |
| **Remboursement** | Une rentrée qui rend une avance (vacances, resto entre amis). Elle réduit tes dépenses au lieu de compter comme un revenu. |
| **Projet** | Une étiquette libre (« Vacances août ») posée sur des lignes de plusieurs comptes pour voir ce que le projet a coûté : dépensé − remboursé = coût net. |
| **Ne pas compter** ⛔ | Une ligne déjà comptée ailleurs. Elle reste dans le solde du compte mais sort des budgets. |
| **URSSAF prélevée** | Le vrai prélèvement URSSAF du compte pro. Il paie le mois d'avant et remplace l'URSSAF estimée de ce mois : il n'est jamais compté deux fois. |
| **Virement entre mes comptes** 🔁 | De l'argent déplacé entre deux de tes comptes : ni dépense ni revenu. **De** = d'où il part, **Vers** = où il arrive. |
| **Catégorie** | Le type de dépense ou de revenu (Courses, Loyer, Salaire…). Chaque budget a sa liste, en grande partie commune. |
| **Groupe** | Un regroupement de catégories (Logement, Alimentation, Transport…), pour lire les graphiques à deux niveaux. |
| **Pareil la prochaine fois** | Crée une **règle** : les prochaines lignes avec le même mot seront rangées toutes seules. |
| **Règle** | « Si le libellé contient tel mot, alors telle catégorie (et tel budget) ». Elle s'applique à l'import. |
| **Mot reconnu** | Le texte cherché dans le libellé par une règle (ex. LECLERC). |
| **Priorité** | L'ordre des règles : quand plusieurs s'appliquent, la plus haute gagne. |
| **Libellé de la banque** | Le texte brut de la banque. Le **libellé** affiché peut être nettoyé ou renommé par toi. |
| **Ta part du foyer** ↘️ | Ton virement mensuel au compte commun. C'est une rentrée du foyer et ta dépense « Loyer » dans Mon budget. |
| **Ne pas compter dans le mois** | Une opération ponctuelle et importante, sortie du budget courant mais gardée dans le solde. |
| **Contrôle des comptes** | La vérification que les opérations de l'app expliquent la variation réelle du solde de la banque. |
| **URSSAF** | Les cotisations de micro-entrepreneur : estimées au taux de chaque catégorie de revenu dès qu'un client paie, puis remplacées par le montant prélevé. |
| **Simulateur** | Un calculateur pour prévoir ce qu'il te restera, sans rien enregistrer. |
| **Importée / saisie à la main** | Une opération venue d'un relevé, ou notée par toi. Une saisie est rattachée au relevé correspondant. |
| **✨** | Une catégorie déjà proposée d'après tes choix passés. À vérifier d'un coup d'œil. |
"""
    )

# ===========================================================================
# DÉPANNAGE & LIMITES
# ===========================================================================
with tab_help:
    st.header("Dépannage")
    for question, answer in [
        (
            "Je n'arrive plus à me connecter (erreur de réseau ou de DNS)",
            "Le projet Supabase gratuit se met **en pause après environ une semaine d'inactivité**. Va sur le tableau de "
            "bord Supabase et restaure le projet : la connexion revient quelques minutes plus tard.",
        ),
        (
            "L'app n'affiche pas la dernière version après une mise à jour",
            "Sur Streamlit Cloud, utilise **Reboot app** : attendre ne suffit pas toujours.",
        ),
        (
            "Je ne trouve pas une opération",
            "Page **🔎 Transactions** : période *Tout*, recherche par mot du libellé. Elle est peut-être dans un autre budget "
            "(Notre foyer au lieu de Moi) ou comptée comme virement entre tes comptes (active « Inclure les virements »).",
        ),
        (
            "Mon import affiche « 0 nouvelle »",
            "C'est normal si le relevé a déjà été importé : les opérations connues sont ignorées. Vérifie la période du fichier.",
        ),
        (
            "Une catégorie manque dans la liste déroulante",
            "Elle n'existe pas pour ce budget ou ce sens (dépense / revenu). **⚙️ Paramètres → Catégories → Liste** : coche le budget concerné.",
        ),
        (
            "Un chiffre de mon budget me semble faux",
            "Cherche une opération mal rangée (Notre foyer / Moi), un virement non reconnu (compté comme dépense), ou une saisie "
            "en double d'un relevé. La page **🔎 Transactions** permet de tout passer en revue.",
        ),
        (
            "La dépense « Participation foyer » n'apparaît pas dans Mon budget",
            "Elle est créée quand tu enregistres la rentrée du foyer classée « Participation Charlotte » (le libellé de la banque "
            "doit contenir ton nom). Si elle manque : **📥 À classer → 🛠️ Outils → Recréer les participations manquantes**. "
            "Si tu l'avais déjà saisie à la main (même montant, à 10 jours près), elle est rattachée au lieu d'être recréée.",
        ),
        (
            "J'ai supprimé quelque chose par erreur",
            "Une opération importée **réapparaît** si tu redéposes le même relevé. Sinon, utilise la **sauvegarde CSV** "
            "(Paramètres) : elle contient toutes tes opérations.",
        ),
    ]:
        with st.expander(question):
            st.markdown(answer)

    st.header("Ce que l'app ne fait pas (encore)")
    st.markdown(
        """
- **« Ne pas compter dans le mois »** n'est pris en compte que dans **Notre foyer**. Dans Mon budget et les activités pro, il n'y a pas
  d'équivalent pour l'instant.
- **Les projets** (« Mariage », « Maison ») ne sont pas des étiquettes : on ne peut pas encore voir ce qu'un projet a rapporté
  et coûté.
- **La synchronisation bancaire automatique** : les relevés se déposent à la main (CSV).
- **Le relevé du compte pro** (Hello Bank) se lit. Le prélèvement URSSAF se range en **URSSAF prélevée**
  (une fois, avec « Pareil la prochaine fois ») : il remplace l'URSSAF estimée du mois d'avant. Les versements **Stripe** du relevé sont ton vrai chiffre
  d'affaires encaissé : range-les en BNC avec « Pareil la prochaine fois ». Ils ne font doublon que si tu utilises aussi la
  synchro Stripe de la page Importer. Revolut (Booth in Lyon) ne s'importe pas encore.
"""
    )
    st.header("Bonnes habitudes")
    st.markdown(
        """
- Fais le point **une fois par semaine** plutôt qu'une grosse fois par mois : les relevés sont courts et tu te souviens des achats.
- Prends l'habitude de cocher **Pareil la prochaine fois** pour les commerçants habituels : c'est ce qui fait baisser ton travail.
- Avant un gros changement (suppression en groupe, remise en ordre), fais une **sauvegarde**.
- Ne saisis **pas à la main** ce qui arrive par un relevé, ni tes virements entre comptes : ils sont reconnus à l'import.
"""
    )
