-- Migration 019 bis : ranger les anciens prélèvements URSSAF en « URSSAF prélevée »
-- À lancer APRÈS 20261210100000_urssaf_paid.sql, en deux temps.
--
-- Jusqu'ici, un prélèvement URSSAF était classé « À ne pas compter » : il sortait des budgets et
-- l'estimation restait. Rangé en « URSSAF prélevée », il remplace l'estimation du mois qu'il paie
-- (le mois d'avant sa date).

-- ÉTAPE 1 — REGARDER (ne modifie rien) : toutes les lignes dont le libellé parle d'URSSAF.
-- La colonne « sera_reclassee » dit lesquelles l'étape 2 va changer, et « paie_le_mois » le mois
-- auquel chacune sera rattachée.
SELECT
    date,
    amount,
    business_id,
    category,
    label,
    (category = 'À ne pas compter'
     AND business_id IN ('phi_rising', 'booth_in_lyon')
     AND amount < 0) AS sera_reclassee,
    to_char(date_trunc('month', date) - interval '1 month', 'YYYY-MM') AS paie_le_mois
FROM transactions
WHERE label ILIKE '%urssaf%' OR raw_label ILIKE '%urssaf%'
ORDER BY date DESC;

-- ÉTAPE 2 — RECLASSER : à lancer seule, après avoir vérifié la liste de l'étape 1.
-- UPDATE transactions
-- SET category = 'URSSAF prélevée'
-- WHERE category = 'À ne pas compter'
--   AND business_id IN ('phi_rising', 'booth_in_lyon')
--   AND amount < 0
--   AND (label ILIKE '%urssaf%' OR raw_label ILIKE '%urssaf%');
