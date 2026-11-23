-- APERÇU de la liste unique de catégories (migration 018) — ne modifie RIEN.
-- À exécuter dans le SQL Editor de Supabase AVANT la migration 018.
--
-- Une ligne par catégorie utilisée aujourd'hui, par budget : combien d'opérations et de règles,
-- et ce qu'elle devient. Regarde surtout les lignes « ⚠️ inconnue » : ce sont des catégories que
-- la migration ne connaît pas. Elles resteront telles quelles (dis-le pour qu'on les range).

with category_map(old_name, new_name, sign) as (values
    -- sign : null = toutes les opérations, '+' = rentrées seulement, '-' = sorties seulement
    ('Loyer',                    'Loyer & prêt',                 null),
    ('Prêt immobilier',          'Loyer & prêt',                 null),
    ('Énergie & eau',            'Factures',                     null),
    ('Maison & équipement',      'Maison & travaux',             null),
    ('Travaux',                  'Maison & travaux',             null),
    ('Restau / Soirées',         'Restaurants & bars',           null),
    ('Repas',                    'Repas du midi',                null),
    ('Transport',                'Transport & voiture',          null),
    ('Voiture',                  'Transport & voiture',          null),
    ('Déplacement',              'Transport & voiture',          null),
    ('Autres Loisirs',           'Sorties & loisirs',            null),
    ('Voyage',                   'Voyages',                      null),
    ('Achats',                   'Shopping',                     null),
    ('Médical',                  'Santé',                        '-'),
    ('Médical',                  'Remboursement',                '+'),
    ('Abonnement',               'Abonnements',                  null),
    ('Frais bancaires & impôts', 'Banque, impôts & assurances',  null),
    ('Assurance habitation',     'Banque, impôts & assurances',  null),
    ('Autres Obligatoire',       'Divers',                       null),
    ('Epargne',                  'Épargne',                      null),
    ('Marketing',                'Marketing & pub',              null),
    ('Pub',                      'Marketing & pub',              null),
    ('Matériel',                 'Matériel & prestataires',      null),
    ('Consommable',              'Matériel & prestataires',      null),
    ('Prestataires',             'Matériel & prestataires',      null),
    ('Formations / Autres',      'Matériel & prestataires',      null),
    ('Stripe',                   'Frais Stripe',                 null),
    ('Achats perso Bruno',       'Bruno (perso & épargne)',      null),
    ('Épargne Bruno',            'Bruno (perso & épargne)',      null),
    ('CAF',                      'Aides & CAF',                  null),
    ('Autres',                   'Autres rentrées',              null),
    ('Photobooth',               'Autres rentrées',              null),
    ('Santé',                    'Remboursement',                '+'),
    -- Anciennes règles en anglais (premières versions de l'app)
    ('groceries',                'Courses',                      null),
    ('leisure',                  'Sorties & loisirs',            null),
    ('meals',                    'Restaurants & bars',           null),
    ('office_supplies',          'Matériel & prestataires',      null),
    ('rent',                     'Loyer & prêt',                 null),
    ('savings',                  'Épargne',                      null),
    ('software',                 'Abonnements',                  null),
    ('transport',                'Transport & voiture',          null),
    ('utilities',                'Factures',                     null)
),
kept(name) as (values
    ('Loyer & prêt'), ('Factures'), ('Maison & travaux'), ('Courses'), ('Repas du midi'),
    ('Restaurants & bars'), ('Transport & voiture'), ('Sorties & loisirs'), ('Voyages'),
    ('Shopping'), ('Santé'), ('Abonnements'), ('Animaux'), ('Banque, impôts & assurances'),
    ('Divers'), ('Épargne'), ('Marketing & pub'), ('Matériel & prestataires'), ('Frais Stripe'),
    ('Bruno (perso & épargne)'), ('Salaire Bruno'), ('Participation Charlotte'),
    ('Virements Bruno'), ('Aides & CAF'), ('Remboursement'), ('Autres rentrées'),
    ('BNC'), ('BIC'), ('ND'), ('Évenement Privé'), ('À ne pas compter')
),
used as (
    select category, business_id::text as budget,
           case when amount > 0 then '+' else '-' end as sign, count(*) as n
    from transactions where category is not null and category <> ''
    group by 1, 2, 3
),
rules as (
    select category, count(*) as n from categorization_rules group by 1
)
select
    u.category                                   as "catégorie actuelle",
    u.budget                                     as "budget",
    case u.sign when '+' then 'rentrées' else 'sorties' end as "sens",
    u.n                                          as "opérations",
    coalesce(r.n, 0)                             as "règles (tous budgets)",
    coalesce(
        m.new_name,
        case when u.category in (select name from kept) then '(gardée)'
             else '⚠️ inconnue : reste telle quelle' end
    )                                            as "devient"
from used u
left join category_map m
       on m.old_name = u.category and (m.sign is null or m.sign = u.sign)
left join rules r on r.category = u.category
order by (m.new_name is null and u.category not in (select name from kept)) desc,
         "devient", u.category, u.budget;
