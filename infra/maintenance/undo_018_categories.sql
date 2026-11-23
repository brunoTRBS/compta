-- ANNULER la migration 018 (liste unique de catégories), à partir de la sauvegarde du
-- 23/11/2026 (snapshot_save_20261123.sql). À exécuter dans le SQL Editor de Supabase.
--
-- Ne touche qu'aux catégories : remet la catégorie de chaque opération existante, les règles et
-- la liste des catégories telles qu'elles étaient dans la sauvegarde. Le reste (montants, dates,
-- opérations importées depuis, salaire au mois suivant…) n'est pas modifié.
-- Les opérations importées APRÈS la sauvegarde gardent la catégorie qu'elles ont.
-- Tout est dans un seul bloc DO : exécuté en entier ou pas du tout (même dans l'éditeur SQL de
-- Supabase). En cas d'erreur, rien n'est modifié.

do $undo$
begin

update transactions t
set category = b.category
from bak_20261123_transactions b
where t.id = b.id and t.category is distinct from b.category;

update categorization_rules r
set category = b.category, direction = b.direction
from bak_20261123_categorization_rules b
where r.id = b.id;

delete from categories;
insert into categories select * from bak_20261123_categories;

end
$undo$;

-- Vérification : le nombre de catégories doit être le même que dans la sauvegarde.
select (select count(*) from categories)              as categories,
       (select count(*) from bak_20261123_categories) as sauvegarde;
