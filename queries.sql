
-- queries.sql : requêtes SQL utilisées pour extraire les données de la base de référence SQLite (bookworld_reference.db).
-- Ces requêtes sont celles exécutées dans pipeline.py.

-- 1. Pays
-- Récupère tous les pays avec leur nom, leur devise, leur taux de TVA et leur région. 
-- Elle sert à enrichir les ventes : on ajoute le nom du pays à chaque commande à partir de country_code (Partie 2).
-- Aucun filtre sur is_active : certains pays présents dans les ventes (ex. PT) sont marqués inactifs ; ils sont conservés ici et traités ensuite lors du nettoyage.

SELECT * FROM countries;


-- 2. Canaux de vente
-- Récupère tous les canaux, actifs ou non, avec leur coût d'acquisition et leur groupe.
-- Aucun filtre sur is_active, comme pour les pays : ce statut décrit les canaux exploités aujourd'hui,
-- pas les ventes passées. Une vente passée via AFF (is_active = 0) doit rester rattachée à son canal.

SELECT * FROM channels;

-- 3. Règles par catégorie
-- Récupère le taux de marge et le canal par défaut de chaque catégorie.

SELECT * FROM category_rules;
