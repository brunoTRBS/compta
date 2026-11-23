-- Migration 018 : une seule liste de catégories pour tous les comptes
-- Exécuter dans l'éditeur SQL Supabase AVANT de déployer le code correspondant
-- (le code utilise les nouveaux noms : Loyer & prêt, Frais Stripe, Bruno (perso & épargne)…).
--
-- AVANT : 1. sauvegarde (infra/maintenance/snapshot_save_20261123.sql) ;
--         2. aperçu (infra/maintenance/categories_preview.sql) : vérifie qu'aucune catégorie
--            utilisée n'est « ⚠️ inconnue ».
--
-- Cette migration :
--   1. renomme les anciennes catégories dans les opérations et les règles (fusions comprises) ;
--   2. retire les anciens noms de la liste ;
--   3. propose la liste unique à tous les budgets (Moi, Notre foyer, Phi Rising, Booth in Lyon),
--      chaque catégorie dans son groupe.
-- Les revenus pro (BNC, BIC, ND, Évenement Privé) restent sur les activités pro seulement : ils
-- fixent le taux URSSAF. Une catégorie inconnue de la migration n'est pas touchée.
-- Tout est dans un seul bloc DO : Postgres l'exécute en entier ou pas du tout, même dans
-- l'éditeur SQL de Supabase (qui ne garde pas un begin/commit). En cas d'erreur, rien n'est
-- modifié. Idempotente. Retour en arrière : infra/maintenance/undo_018_categories.sql.

do $migration$
begin

drop table if exists category_map;
create temporary table category_map (old_name text, new_name text, sign text);
insert into category_map (old_name, new_name, sign) values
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
    ('utilities',                'Factures',                     null);

-- ---------------------------------------------------------------------------
-- 1. Opérations et règles
-- ---------------------------------------------------------------------------
-- Anciennes règles en anglais : quelques motifs vont ailleurs que leur groupe d'origine, et
-- le sens est précisé là où il évite une erreur (frais Stripe ≠ chiffre d'affaires, retrait du
-- Livret ≠ épargne).
update categorization_rules set category = 'Abonnements'
    where category = 'leisure' and lower(pattern) in ('spotify', 'netflix');
update categorization_rules set category = 'Shopping'
    where category = 'office_supplies' and lower(pattern) in ('amazon', 'fnac');
update categorization_rules set direction = 'expense'
    where category = 'savings' and direction is null;
update categorization_rules set category = 'BNC', direction = 'income'
    where category = 'revenue' and business_id = 'phi_rising';
update categorization_rules set category = 'Évenement Privé', direction = 'income'
    where category = 'revenue' and business_id = 'booth_in_lyon';

update transactions t
set category = m.new_name
from category_map m
where t.category = m.old_name
  and (m.sign is null
       or (m.sign = '+' and t.amount > 0)
       or (m.sign = '-' and t.amount <= 0));

-- Une règle « Médical » sans sens précis range des dépenses : elle devient Santé
update categorization_rules r
set category = m.new_name
from category_map m
where r.category = m.old_name
  and (m.sign is null
       or (m.sign = '+' and r.direction = 'income')
       or (m.sign = '-' and r.direction is distinct from 'income'));

-- ---------------------------------------------------------------------------
-- 2. Anciens noms retirés de la liste
-- ---------------------------------------------------------------------------
-- (Santé reste une dépense : seules ses rentrées sont devenues des remboursements)
delete from categories
where name in (select old_name from category_map)
  and not (name = 'Santé' and direction = 'expense');

-- ---------------------------------------------------------------------------
-- 3. Liste unique, proposée à tous les budgets
-- ---------------------------------------------------------------------------
insert into categories (business_id, name, direction, group_name)
select b.business_id, c.name, c.direction, c.group_name
from (values
    ('Loyer & prêt',                'expense', 'Logement'),
    ('Factures',                    'expense', 'Logement'),
    ('Maison & travaux',            'expense', 'Logement'),
    ('Courses',                     'expense', 'Alimentation'),
    ('Repas du midi',               'expense', 'Alimentation'),
    ('Restaurants & bars',          'expense', 'Alimentation'),
    ('Transport & voiture',         'expense', 'Transport'),
    ('Sorties & loisirs',           'expense', 'Loisirs'),
    ('Voyages',                     'expense', 'Loisirs'),
    ('Shopping',                    'expense', 'Loisirs'),
    ('Santé',                       'expense', 'Santé'),
    ('Abonnements',                 'expense', 'Vie courante'),
    ('Animaux',                     'expense', 'Vie courante'),
    ('Banque, impôts & assurances', 'expense', 'Vie courante'),
    ('Divers',                      'expense', 'Vie courante'),
    ('Épargne',                     'expense', 'Épargne'),
    ('Marketing & pub',             'expense', 'Activité pro'),
    ('Matériel & prestataires',     'expense', 'Activité pro'),
    ('Frais Stripe',                'expense', 'Activité pro'),
    ('Bruno (perso & épargne)',     'expense', 'Hors dépenses communes'),
    ('Salaire Bruno',               'income',  'Revenus'),
    ('Participation Charlotte',     'income',  'Revenus'),
    ('Virements Bruno',             'income',  'Revenus'),
    ('Aides & CAF',                 'income',  'Revenus'),
    ('Remboursement',               'income',  'Revenus'),
    ('Autres rentrées',             'income',  'Revenus')
) as c(name, direction, group_name)
cross join (values
    ('personal'), ('household'), ('phi_rising'), ('booth_in_lyon')
) as b(business_id)
on conflict (business_id, name, direction) do update set group_name = excluded.group_name;

drop table category_map;

end
$migration$;

-- Vérification : 104 lignes attendues pour la liste unique (26 catégories × 4 budgets), plus
-- les revenus pro et les éventuelles catégories inconnues laissées telles quelles.
select business_id, count(*) as categories from categories group by 1 order by 1;
