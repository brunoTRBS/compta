"""Textes d'aide des bulles ℹ️ : un résumé de ce que fait chaque page, chaque onglet, chaque bloc.

Données pures (aucun import Streamlit) : un test vérifie que chaque bulle posée dans l'app
a bien son texte ici. Le guide complet, avec des exemples, est dans la page « Guide ».
"""

HELP: dict[str, str] = {
    # ------------------------------------------------------------------ accueil
    "accueil": """
**À quoi sert l'app** : suivre ton argent sans rien noter à la main. Tu déposes les relevés
de la banque, l'app range chaque ligne, et tu corriges seulement ce qui est faux.

**Chaque semaine, 3 gestes** : 🔄 **Importer** (déposer les CSV) → 📥 **À classer** (dire pour qui
chaque ligne compte) → 👀 **Regarder** les budgets.

👉 La page **Guide** explique tout, page par page, avec des exemples.
""",
    # ------------------------------------------------------------------ à classer
    "a_traiter": """
**Les lignes qui attendent un geste** après un import.

**Pour chaque ligne**, regarde trois choses :
- **Payé avec** : le compte d'où vient la ligne (tu ne le changes pas) ;
- **Ça compte pour** : 🏠 Notre foyer, 👤 Moi, 💼 Phi Rising, 📸 Booth in Lyon, 🔁 un virement
  entre tes comptes, ou ⛔ **Ne pas compter**. Tout ce qui vient du compte commun compte pour le
  foyer, **sauf si tu le changes** ;
- **Catégorie** : ✨ veut dire qu'elle est déjà proposée.

Puis clique sur **✅ Enregistrer**. Les lignes que tu ne touches pas sont validées telles quelles.

**Pareil la prochaine fois** : coche-la pour que les prochaines lignes avec le même mot se rangent
toutes seules (au même endroit, avec la même catégorie).

**⛔ Ne pas compter** : la ligne reste dans le solde du compte mais sort des budgets. Un prélèvement
**URSSAF** pro devient « URSSAF prélevée » : il remplace l'URSSAF estimée du mois qu'il paie.

**Un virement** : choisis « 🔁 Virement entre mes comptes » : les colonnes **De** et **Vers** apparaissent,
vérifie l'autre compte.

**Plus de détails** : projet, libellé de la banque, mot reconnu, « ne pas compter dans le mois ».

**Remboursement** : un virement reçu d'un ami qui te rend une avance se classe en catégorie
**Remboursement** : il réduit tes dépenses au lieu de compter comme un revenu. Range-le dans le même
budget que la dépense qu'il rembourse.
""",
    "controle_comptes": """
**Le contrôle des comptes** vérifie que l'app a bien **toutes** les opérations de chaque compte.

À chaque import, elle note le solde réel du relevé. Entre deux relevés, tes opérations doivent
expliquer exactement la variation du solde.

- ✅ **complet** : rien ne manque.
- ⚠️ **écart de X €** : il manque quelque chose (période non importée, ligne supprimée) ou une
  saisie ne correspond à rien. Le détail par période est dans « Détail ».
- 🆕 : un seul relevé pour l'instant, le contrôle commence au prochain.

Les **saisies à la main sans équivalent sur le relevé** (espèces, remboursement en liquide) ne sont pas comptées : elles
ne sont pas sur le relevé de la banque. L'app te rappelle leur nombre sous le compte.
Le contrôle regarde l'**écart cumulé depuis le premier relevé** : un paiement par carte que la banque passe
quelques jours après l'achat décale deux périodes en sens contraire, et ne crée donc plus d'alerte une fois passé.
""",
    # ------------------------------------------------------------------ sync
    "sync": """
**Importer** tes relevés bancaires (CSV) et tes paiements Stripe.

Les opérations déjà importées ou déjà saisies à la main ne sont **jamais recréées** : tu peux
déposer deux fois le même relevé sans risque.

Après l'import, un bandeau te renvoie vers **À classer** pour ranger ce qui reste.
""",
    "sync_banque": """
**Dépose un ou plusieurs relevés CSV** (BoursoBank, Crédit Mutuel, Hello Bank). Le compte est reconnu
automatiquement ; la première fois, l'app te demande à quel compte il correspond et s'en souvient.

**Aperçu avant import** : opérations lues, déjà importées, déjà saisies à la main, nouvelles. Déplie
la liste pour voir ce que chacune deviendra (🏠 Notre foyer, ↘️ Ta part du foyer, 🔁 Virement entre mes comptes, 💰 Budget).

Clique ensuite sur **Importer**. Crédit Mutuel : garde le nom de fichier d'origine, c'est le numéro
de compte.
""",
    "sync_stripe": """
**Synchronise tes paiements Stripe** (chiffre d'affaires de Phi Rising ou Booth in Lyon) depuis la
date choisie. Les paiements déjà présents ne sont pas recréés.
""",
    # ------------------------------------------------------------------ budget perso
    "perso_page": """
**Ton budget personnel** : ton argent à toi (compte perso, Livret, et ta part du foyer).

Deux onglets : **Ce mois-ci** (le mois raconté du début à la fin) et **Cette année et évolution**
(chaque mois de l'année, et comment chaque catégorie évolue).

**Ce qui est rentré** compte ce que **Phi Rising t'a rapporté**, les virements reçus de Booth in
Lyon et les retraits du Livret. Un virement vers le Livret est **mis de côté**.
""",
    "perso_transactions": """
**Les opérations du mois** (ou de toute l'année), en deux tableaux : sorties (↓) et rentrées (↑).

Tu peux **corriger** un libellé, un montant ou une catégorie, **ajouter** une opération à la main
(espèces) et **supprimer**. **⚡ Classer avec les règles** range les lignes sans catégorie.

Les relevés importés arrivent tout seuls : n'ajoute à la main que ce qui n'est sur aucun relevé.
""",
    "virement": """
**Un virement entre deux de tes comptes** n'est ni une dépense ni un revenu : il déplace de
l'argent. Saisis-le ici si les deux comptes ne sont pas importés.

Avec les relevés importés, c'est **automatique** : les virements sont reconnus et, s'il en manque un
côté, ils arrivent dans **À classer**. Si tu en saisis un ici, fais-le **avant** l'import du relevé,
sinon il fera doublon.
""",
    "perso_mensuelle": """
**Le mois, du début à la fin.**

Au début du mois + **ce qui est rentré** − **ce qui est sorti** − **mis de côté** = à la fin du mois.

- **Ce qui est rentré** : tes rentrées, ce que Phi Rising t'a rapporté, les virements reçus de
  Booth in Lyon ou du Livret.
- **Ce qui est sorti** : tes dépenses, moins ce qu'on t'a remboursé. Un mois où Phi Rising a
  coûté de l'argent, ce montant est ici.
- **Mis de côté** : les virements vers le Livret et la catégorie Épargne.

Sous chaque chiffre, **D'où vient ce chiffre ?** donne le détail.
""",
    "perso_globale": """
**L'année, mois par mois.**

Les barres montrent ce que tu avais à la fin de chaque mois, avec ce que tu as gagné ou perdu
dans le mois. Les cartes montrent chaque catégorie de dépense : le pourcentage compare le dernier
mois à ta moyenne des 3 mois d'avant (la ligne pointillée).

Tout en bas, **les tableaux détaillés** (catégorie par mois et rentrées / sorties) se déplient,
sur l'année ou sur une période au choix.
""",
    "repartition": """
**Où part l'argent.** Les barres montrent tes dépenses **par groupe** (Logement, Alimentation…),
la plus grosse en haut, avec le montant et la part.

Choisis un groupe dans « Détail d'un groupe » pour voir ses catégories dans le tableau. La colonne
**Variation** (▲▼) compare avec la période précédente.

Une couleur fixe par groupe, la même partout.
""",
    # ------------------------------------------------------------------ budget foyer
    "foyer": """
**Le budget du foyer** : le compte commun (Crédit Mutuel), avec ce que Bruno et toi y mettez et ce
qui en sort. Il se remplit tout seul depuis le relevé du commun.

- **La phrase et les 4 barres** : mis sur le compte, dépenses communes, argent de Bruno pour lui, reste
  du mois ; puis le solde réel du compte.
- **Qui a mis combien** / **Qui a payé** : les rentrées par origine, les dépenses par carte.
- **Ce que chacun dépense pour soi** : toi sur tes comptes perso, Bruno sur le commun seulement.
- **Corriger les opérations du mois** (replié, en bas) : pour corriger une ligne.

Le **salaire de Bruno** reçu en fin de mois (le 28 octobre, par exemple) paie le mois suivant : il
compte donc dans le budget de novembre, pas d'octobre. Il y est rangé tout seul ; sa date et le
solde du compte restent ceux de la banque.

Tout ce qui vient du compte commun compte ici, sauf ce que tu as passé en **👤 Moi** dans À classer
(un achat perso, par exemple).
""",
    "foyer_operations": """
**Corriger les opérations du mois.** Modifie un libellé ou une catégorie, ou coche
**Ne pas compter dans le mois** pour sortir une ligne du budget courant sans la supprimer (le solde du compte
reste juste).

**Compte pour le mois suivant** : cochée toute seule pour le salaire de Bruno reçu en fin de mois.
Coche-la pour une autre rentrée versée en avance, ou décoche-la si le salaire doit rester dans son
mois : la ligne change de mois, sa date ne bouge pas.

Pour déplacer une ligne vers un autre budget, utilise la page **Transactions** (colonne Budget).
""",
    "foyer_exceptionnelles": """
**Les opérations hors budget courant** : apport, caution rendue, cadeaux de mariage, erreur bancaire…
Elles ne comptent pas dans le résumé du mois ni dans les graphiques, mais restent dans le solde réel.

Décoche **Ne pas compter dans le mois** pour en remettre une dans le budget. L'app le propose d'office
à partir de 1 000 € (sauf salaire, participation et prêt).
""",
    # ------------------------------------------------------------------ pro
    "pro_page": """
**Une activité pro** (micro-entreprise) : ce que les clients paient, l'URSSAF, les frais, et ce que
l'activité t'a rapporté. Les opérations arrivent par le relevé (Hello Bank), Stripe ou la saisie à
la main.

Cinq onglets : **Ce mois-ci**, **Cette année et évolution**, **Opérations**, **Virement** et
**Et si… (simulateur)**.
""",
    "pro_transactions": """
**Les opérations de l'activité**, en dépenses (↓) et revenus (↑). Corrige, ajoute ou supprime.

Les paiements clients viennent de Stripe et des virements clients.
**⚡ Catégoriser auto** applique les règles aux lignes sans catégorie.

Tes virements vers ton perso ne sont **pas des frais** de l'activité. S'ils apparaissent sur ton
relevé BoursoBank, **À classer** crée l'écriture côté pro pour toi.
""",
    "pro_mensuelle": """
**Le mois de l'activité, en une phrase et 4 barres.**

- **Payé par les clients** : l'argent encaissé.
- **URSSAF** : **estimée** au taux de chaque catégorie, dès qu'un client paie. Quand l'URSSAF
  prélève (le mois suivant), le montant **prélevé** remplace l'estimation.
- **Frais de l'activité** : ce que l'activité a coûté.
- **Ce que l'activité t'a rapporté** : payé − URSSAF − frais.

Sur le mois en cours : **Combien tu peux te verser** (compte pro − URSSAF pas encore prélevée −
frais fixes − coussin de 250 €) et la **Cagnotte URSSAF**.
""",
    "pro_globale": """
**L'année mois par mois** : ce que les clients ont payé et ce que l'activité t'a rapporté,
comparés à l'année d'avant, tes revenus par catégorie et le plafond de la micro-entreprise.

Les tableaux par catégorie et par mois (année ou période au choix) sont en bas, dans
« Voir les tableaux détaillés ».
""",
    "pro_simulateur": """
**Un calculateur pour prévoir tes mois à venir.** Ajoute des prestations (mois, type de revenu,
montant) : l'app calcule l'URSSAF avec **les mêmes taux que tes vrais chiffres** et te montre ce
qu'il te reste après tes charges.

- **Charges pro par mois** : proposées d'après tes 3 derniers mois, modifiables.
- **Frais Stripe** : à saisir si le client paie par Stripe, ils réduisent la base de l'URSSAF.
- Une alerte prévient si ton CA de l'année dépasse le plafond de la micro-entreprise.

**Rien n'est enregistré** : c'est un brouillon, il se réinitialise quand tu quittes la page.
""",
    # ------------------------------------------------------------------ vue consolidée
    "vue_consolidee": """
**Tout sur une page** : Moi, Phi Rising, Booth in Lyon et Notre foyer côte à côte.

- **Résumé** : revenus, dépenses et solde de chaque budget. Le **foyer n'est pas additionné** au
  total (il contient les revenus de Bruno, et ta participation est déjà une dépense perso).
- **Évolution** de l'année, **détail par compte réel**, et **mouvements internes** du mois.
""",
    # ------------------------------------------------------------------ patrimoine
    "patrimoine": """
**Ce que tu possèdes**, compte par compte : comptes courants, Livret, pro.

Les soldes se mettent à jour **tout seuls** à chaque import de relevé. Tu peux aussi saisir un solde
à la main (utile pour un compte non importé) et corriger l'historique en cas d'erreur.
""",
    "patrimoine_solde": """
**Mettre à jour un solde à la main** : choisis le compte et saisis son solde actuel. Un point est
ajouté à l'historique, daté d'aujourd'hui.

Pour un compte importé par relevé, c'est inutile : le solde est noté à chaque import.
""",
    # ------------------------------------------------------------------ paramètres
    "settings": """
**Réglages de l'app** : les catégories (liste unique, renommage), une sauvegarde
de tes opérations, l'état des connexions et le cache.
""",
    "settings_categories": """
**Une seule liste de catégories** pour Moi, le foyer et les activités pro : chaque catégorie est
proposée partout, tu choisis. Seuls les revenus pro (BNC, BIC, ND, Évenement Privé) restent
réservés aux activités pro, car ils fixent le taux URSSAF.

Chaque catégorie est rangée dans un **groupe** (Logement, Alimentation…) : les menus listent les
catégories groupe par groupe, les graphiques montrent l'essentiel par groupe.

Deux onglets : **Liste** et **Renommer / fusionner**.
""",
    "settings_liste": """
**Une ligne par catégorie.** Change son groupe dans la liste déroulante, ou coche **Supprimer**
pour la retirer de la liste (les opérations déjà classées gardent leur catégorie).

Pour **changer un nom** ou réunir deux catégories, utilise l'onglet « Renommer / fusionner ». Le
formulaire du bas crée une nouvelle catégorie, proposée dans tous les budgets.
""",
    "settings_rename": """
**Renommer une catégorie** pour tout l'historique. Si le nouveau nom **existe déjà**, les deux
catégories sont **fusionnées**.

Certaines catégories sont protégées car des calculs en dépendent : Épargne, les revenus pro,
Frais Stripe, Loyer & prêt, Participation Charlotte, Salaire Bruno, Bruno (perso & épargne) et
Remboursement.
""",
    "settings_sauvegarde": """
**Une copie de toutes tes opérations** en CSV. À faire avant un gros changement (recatégorisation,
suppression en groupe). Range le fichier : il ne sert qu'en cas de problème.
""",
    "settings_statut": """
**L'état des connexions** (base de données, Stripe). Clique sur « Vérifier » : ✅ si tout répond.
Si la base ne répond pas, le projet Supabase gratuit est peut-être **en pause** (inactivité) : à
restaurer depuis son tableau de bord.
""",
    "settings_cache": """
**Le cache** garde les données 5 minutes pour que l'app reste rapide. Si un chiffre te semble
périmé après une modification, vide le cache.
""",
    # ------------------------------------------------------------------ règles
    "regles": """
**Les règles rangent automatiquement** les opérations importées dont le libellé contient leur
**motif** : elles donnent une catégorie et, si tu le précises, un autre budget.

Quand plusieurs règles s'appliquent, **la plus prioritaire gagne**. Les règles créées depuis
« À classer » ont la priorité 200.

Deux compteurs par règle : **Opérations** (libellés reconnus) et **Appliquée à** (victoires). Une
règle avec des opérations mais 0 application est **masquée** par une plus prioritaire.
""",
    "regles_test": """
**Colle un libellé de ton relevé** : l'app dit quelle règle le rangerait, dans quelle catégorie et
quel budget. Pratique pour comprendre un classement surprenant ou vérifier une nouvelle règle.
""",
    "regles_apply": """
**Appliquer les règles à l'existant** : les nouveaux imports les appliquent déjà seuls. Ce bouton
range les opérations **sans catégorie** déjà en base, après un aperçu de ce qui changerait.
""",
    # ------------------------------------------------------------------ transactions
    "transactions": """
**Toutes tes opérations, tous budgets confondus.**

**Chercher** : période, budgets, comptes, texte (sans accents), sens, catégories, montant, à
vérifier, hors du mois, virements.

**Corriger** dans le tableau : libellé, **Budget** (pour déplacer une opération d'un budget à
l'autre), catégorie, ne pas compter dans le mois, **Projet**. Puis **Enregistrer**.

**Projet** : une étiquette libre (« Vacances août ») pour suivre ce qu'un séjour ou un chantier a
coûté. Coche les lignes, choisis un projet dans « Actions sur la sélection ». Le tableau **Coût des
projets** en haut de page montre : dépensé − remboursé = **coût net**.

Le tableau affiche les 300 plus récentes du résultat : affine les filtres pour voir les autres.
""",
    "transactions_actions": """
**Appliquer un changement à plusieurs lignes** : coche-les dans la colonne « Sél. », puis choisis un
budget, une catégorie ou « ne pas compter dans le mois ».

**Supprimer** demande une confirmation. Une opération importée d'un relevé réapparaîtrait si tu
redéposes le même relevé : pour la sortir des budgets, préfère « Ne pas compter dans le mois ».
""",
}
