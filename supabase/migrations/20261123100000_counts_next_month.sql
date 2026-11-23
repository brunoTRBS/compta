-- Migration 017 : mois de rattachement d'une opération
-- Exécuter dans l'éditeur SQL Supabase AVANT de déployer le code correspondant
-- (les pages lisent la nouvelle colonne counts_next_month).
--
-- Un salaire reçu en fin de mois (le 28 octobre) paie le mois suivant (novembre). L'app le
-- compte automatiquement dans le mois suivant (voir NEXT_MONTH_CATEGORIES dans src/config.py) ;
-- cette colonne permet de forcer le choix pour une ligne :
--   - NULL  : automatique (la règle décide)
--   - true  : compte pour le mois suivant
--   - false : compte dans le mois de sa date
-- La date de l'opération n'est jamais modifiée (solde et contrôle des comptes restent justes).
-- Idempotente : peut être relancée sans effet.

ALTER TABLE transactions ADD COLUMN IF NOT EXISTS counts_next_month boolean;
