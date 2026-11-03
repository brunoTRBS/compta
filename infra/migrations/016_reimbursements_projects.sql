-- Migration 016 : remboursements et projets
-- Exécuter dans l'éditeur SQL Supabase AVANT de déployer le code correspondant
-- (les pages lisent la nouvelle colonne project).
--
-- 1. transactions.project : une étiquette libre (« Vacances août ») pour suivre ce qu'un
--    projet coûte, tous comptes et tous budgets confondus.
-- 2. la catégorie « Remboursement » (rentrée) pour Moi et Notre foyer : un virement reçu d'un ami
--    qui a remboursé une avance réduit les dépenses au lieu de compter comme un revenu.
-- Idempotente : peut être relancée sans effet.

ALTER TABLE transactions ADD COLUMN IF NOT EXISTS project text;

CREATE INDEX IF NOT EXISTS idx_transactions_project
    ON transactions (project) WHERE project IS NOT NULL;

INSERT INTO categories (business_id, name, direction, group_name) VALUES
    ('personal',  'Remboursement', 'income', 'Revenus'),
    ('household', 'Remboursement', 'income', 'Revenus')
ON CONFLICT (business_id, name, direction) DO NOTHING;
