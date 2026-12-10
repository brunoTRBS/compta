-- Migration 019 : l'URSSAF vraiment prélevée remplace l'estimation
-- Exécuter dans l'éditeur SQL Supabase AVANT de déployer le code correspondant
-- (les pages lisent la nouvelle colonne urssaf_month).
--
-- 1. transactions.urssaf_month : le mois que paie un prélèvement URSSAF (1er jour du mois).
--    Vide = automatique : la déclaration est mensuelle, un prélèvement paie le mois d'avant.
--    À remplir seulement pour corriger une ligne (prélèvement en retard, régularisation…).
-- 2. la catégorie « URSSAF prélevée » (dépense, groupe Activité pro) pour Phi Rising et Booth in
--    Lyon. Une ligne de cette catégorie n'est pas une dépense de plus : elle remplace l'URSSAF
--    estimée du mois qu'elle paie.
-- 3. les règles qui rangeaient un libellé URSSAF en « À ne pas compter » sur une activité pro le
--    rangent désormais en « URSSAF prélevée » (pour les prochains imports).
--
-- Les anciennes lignes ne sont PAS modifiées ici : voir 20261210100100_urssaf_paid_reclass.sql.
-- Idempotente : peut être relancée sans effet.

ALTER TABLE transactions ADD COLUMN IF NOT EXISTS urssaf_month date;

INSERT INTO categories (business_id, name, direction, group_name)
VALUES
    ('phi_rising',    'URSSAF prélevée', 'expense', 'Activité pro'),
    ('booth_in_lyon', 'URSSAF prélevée', 'expense', 'Activité pro')
ON CONFLICT (business_id, name, direction) DO UPDATE SET group_name = excluded.group_name;

UPDATE categorization_rules
SET category = 'URSSAF prélevée'
WHERE category = 'À ne pas compter'
  AND pattern ILIKE '%urssaf%'
  AND business_id IN ('phi_rising', 'booth_in_lyon');
