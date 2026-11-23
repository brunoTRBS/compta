-- SAUVEGARDE du 23/11/2026, avant les migrations 017 (salaire au mois suivant) et
-- 018 (liste unique de catégories).
-- À exécuter dans le SQL Editor de Supabase (ce n'est PAS une migration).
--
-- Copie les 7 tables de données dans des tables bak_20261123_*. N'efface RIEN : une
-- sauvegarde précédente (tables bak_* sans date) reste en place.
-- Si les tables bak_20261123_* existent déjà, la requête s'arrête sans rien changer.

begin;

create table bak_20261123_transactions               as table transactions;
create table bak_20261123_categorization_rules       as table categorization_rules;
create table bak_20261123_categories                 as table categories;
create table bak_20261123_accounts                   as table accounts;
create table bak_20261123_account_balance_history    as table account_balance_history;
create table bak_20261123_recurring_transactions     as table recurring_transactions;
create table bak_20261123_stripe_transactions        as table stripe_transactions;

-- Sans RLS, ces tables seraient lisibles par l'API publique : on les verrouille
-- (aucune policy = personne ne peut les lire via l'application, seul le SQL Editor le peut).
alter table bak_20261123_transactions               enable row level security;
alter table bak_20261123_categorization_rules       enable row level security;
alter table bak_20261123_categories                 enable row level security;
alter table bak_20261123_accounts                   enable row level security;
alter table bak_20261123_account_balance_history    enable row level security;
alter table bak_20261123_recurring_transactions     enable row level security;
alter table bak_20261123_stripe_transactions        enable row level security;

commit;

-- Vérification : les deux colonnes doivent être identiques.
select 'transactions' as table_name,
       (select count(*) from transactions)              as actuel,
       (select count(*) from bak_20261123_transactions) as sauvegarde
union all
select 'categorization_rules',
       (select count(*) from categorization_rules),
       (select count(*) from bak_20261123_categorization_rules)
union all
select 'categories',
       (select count(*) from categories),
       (select count(*) from bak_20261123_categories)
union all
select 'accounts',
       (select count(*) from accounts),
       (select count(*) from bak_20261123_accounts);
