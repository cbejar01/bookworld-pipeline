
-- queries.sql : requêtes SQL utilisées pour extraire les données de la base de référence SQLite (bookworld_reference.db).
-- Ces requêtes sont celles exécutées dans pipeline.py.

-- 1. Pays
-- Récupère tous les pays avec leur nom, leur devise, leur taux de TVA et leur région. 
-- Elle sert à enrichir les ventes : on ajoute le nom du pays à chaque commande à partir de country_code (Partie 2).
-- Aucun filtre sur is_active : certains pays présents dans les ventes (ex. PT) sont marqués inactifs ; ils sont conservés ici et traités ensuite lors du nettoyage.

SELECT * FROM countries;


-- 2. Canaux de vente actifs 
-- Ne garde que les canaux actuellement utilisés (is_active = 1).
-- Le canal AFF (is_active = 0) est exclu.

SELECT * FROM channels WHERE is_active = 1;

-- 3. Règles par catégorie
-- Récupère le taux de marge et le canal par défaut de chaque catégorie.

SELECT * FROM category_rules;
