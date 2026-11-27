-- schema_final.sql : structure de la base finale BookWorld (SQLite)
--
-- RGPD - minimisation des données : les noms et prénoms des clients (customer_first_name, customer_last_name) présents dans le CSV brut ne sont PAS stockés ici. Ils ne sont pas nécessaires à l'usage final (ventes agrégées par pays) et sont retirés avant le chargement.

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS sales_by_country;
DROP TABLE IF EXISTS sales;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS channels;
DROP TABLE IF EXISTS countries;


-- Pays (référentiel)
CREATE TABLE countries (
    country_code  TEXT PRIMARY KEY,
    country_name  TEXT NOT NULL,
    currency_code TEXT NOT NULL,
    vat_rate      REAL NOT NULL,
    region        TEXT NOT NULL,
    is_active     INTEGER NOT NULL CHECK (is_active IN (0, 1))
);

-- Canaux de vente (référentiel)
CREATE TABLE channels (
    channel_code         TEXT PRIMARY KEY,
    channel_name         TEXT NOT NULL,
    acquisition_cost_gbp REAL NOT NULL,
    channel_group        TEXT NOT NULL,
    is_active            INTEGER NOT NULL CHECK (is_active IN (0, 1))
);

-- Livres (catalogue scrapé + taux de change)
CREATE TABLE books (
    book_id   TEXT PRIMARY KEY,
    book_name TEXT NOT NULL,
    price_gbp REAL NOT NULL CHECK (price_gbp >= 0),
    price_eur REAL NOT NULL CHECK (price_eur >= 0)
);

-- Commandes (sans données personnelles)
CREATE TABLE sales (
    order_id      TEXT PRIMARY KEY,
    order_date    TEXT NOT NULL,                  -- format AAAA-MM-JJ
    book_id       TEXT NOT NULL,
    country_code  TEXT NOT NULL,
    channel_code  TEXT NOT NULL,
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    discount_rate REAL NOT NULL CHECK (discount_rate >= 0 AND discount_rate <= 1),
    revenue_gbp   REAL NOT NULL,                  -- net de remise, hors TVA
    revenue_eur   REAL NOT NULL,
    FOREIGN KEY (book_id)      REFERENCES books(book_id),
    FOREIGN KEY (country_code) REFERENCES countries(country_code),
    FOREIGN KEY (channel_code) REFERENCES channels(channel_code)
);

-- Agrégation exposée par l'API
CREATE TABLE sales_by_country (
    country_code      TEXT PRIMARY KEY,
    country_name      TEXT NOT NULL,
    total_orders      INTEGER NOT NULL,
    total_quantity    INTEGER NOT NULL,
    total_revenue_gbp REAL NOT NULL,
    total_revenue_eur REAL NOT NULL,
    FOREIGN KEY (country_code) REFERENCES countries(country_code)
);
