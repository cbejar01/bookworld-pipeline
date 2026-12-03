"""
pipeline.py - Pipeline de données BookWorld : extraction, transformation, chargement.

Sources :
  1. CSV des ventes brutes        (sales_raw.csv)
  2. Base SQLite de référentiels  (bookworld_reference.db)
  3. Catalogue scrapé             (https://books.toscrape.com/, 1ère page)
  4. Taux de change GBP -> EUR    (API Frankfurter)

Sortie : base finale SQLite (bookworld_final.db), créée avec schema_final.sql
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

# CONFIGURATION

BASE_DIR = Path(__file__).resolve().parent      # dossier où se trouve ce script
CSV_PATH = BASE_DIR / "sales_raw.csv"
DB_PATH = BASE_DIR / "bookworld_reference.db"
SCHEMA_PATH = BASE_DIR / "schema_final.sql"
FINAL_DB_PATH = BASE_DIR / "bookworld_final.db"

CATALOGUE_URL = "https://books.toscrape.com/"
FX_URL = "https://api.frankfurter.dev/v1/latest"
TIMEOUT = 20   # secondes d'attente maximum pour les requêtes web

# Pays présent dans les ventes mais absent de la table countries :
# valeurs ajoutées manuellement (hypothèse à justifier dans le rapport)
MISSING_COUNTRIES = [
    {"country_code": "NL", "country_name": "Netherlands", "currency_code": "EUR",
     "vat_rate": 21.0, "region": "Europe", "is_active": 1},
]


# REQUÊTES SQL

QUERY_COUNTRIES = "SELECT * FROM countries"
QUERY_CHANNELS = "SELECT * FROM channels"
QUERY_CATEGORY_RULES = "SELECT * FROM category_rules"



# FONCTIONS D'EXTRACTION

def extract_sales_csv(path):
    sales = pd.read_csv(path)
    print("[CSV] {} lignes, {} colonnes".format(*sales.shape))
    return sales


def extract_reference_tables(db_path):
    conn = sqlite3.connect(str(db_path))
    try:
        countries = pd.read_sql_query(QUERY_COUNTRIES, conn)
        channels = pd.read_sql_query(QUERY_CHANNELS, conn)
        category_rules = pd.read_sql_query(QUERY_CATEGORY_RULES, conn)
    finally:
        conn.close()   # la connexion est fermée même si une requête échoue

    print("[SQLite] countries: {}, channels: {}, category_rules: {}".format(
        len(countries), len(channels), len(category_rules)))
    return {
        "countries": countries,
        "channels": channels,
        "category_rules": category_rules,
    }


def scrape_catalogue(url):
    response = requests.get(url, timeout=TIMEOUT)
    response.raise_for_status()      # erreur si le site répond 404, 500...
    response.encoding = "utf-8"      # pour bien lire le symbole £

    soup = BeautifulSoup(response.text, "html.parser")
    articles = soup.select("article.product_pod") 
    if not articles:
        raise ValueError("Aucun livre trouvé sur la page : structure modifiée ?")

    books = []
    for article in articles:
        title = article.h3.a["title"]
        price_text = article.select_one("p.price_color").text
        books.append({"book_name": title, "price_text": price_text})

    catalogue = pd.DataFrame(books)
    catalogue["price_text"] = catalogue["price_text"].str.replace("£", "").astype(float)
    catalogue = catalogue.rename(columns={"price_text": "price_gbp"})

    print("[Scraping] {} livres récupérés".format(len(catalogue)))
    return catalogue


def get_gbp_eur_rate(url):
    r = requests.get(url, params={"base": "GBP", "symbols": "EUR"}, timeout=TIMEOUT)
    r.raise_for_status()
    fx_rate = r.json()["rates"]["EUR"]
    print("[API] 1 GBP = {} EUR".format(fx_rate))
    return fx_rate


# TRANSFORMATION : jointures, revenu, agrégation

def transform(sales, reference, catalogue, fx_rate):
    # 1. Prix en euros à partir du prix en livres et du taux de change
    catalogue = catalogue.copy()
    catalogue["price_eur"] = (catalogue["price_gbp"] * fx_rate).round(2)

    # 2. Référentiel des pays complété avec le pays manquant (NL)
    countries = pd.concat(
        [reference["countries"], pd.DataFrame(MISSING_COUNTRIES)], ignore_index=True
    )

    # 3. Jointures : ventes + catalogue (sur le titre), puis ventes + pays
    # validate : erreur si deux livres du catalogue ont le même titre (lignes dupliquées sinon)
    sales_full = sales.merge(catalogue, on="book_name", how="left", validate="many_to_one")
    if sales_full["price_gbp"].isna().any():
        raise ValueError("Des livres du CSV n'ont pas de prix dans le catalogue.")
    sales_full = sales_full.merge(countries, on="country_code", how="left", validate="many_to_one")
    if sales_full["country_name"].isna().any():
        raise ValueError("Des commandes ont un pays absent du référentiel.")

    # 4. Contrôle : tous les canaux des ventes doivent exister dans channels.
    # Comme pour les pays, un canal inactif (AFF) est conservé : is_active décrit
    # l'exploitation actuelle, pas les ventes passées.
    channels = reference["channels"]
    unknown = set(sales_full["channel_code"]) - set(channels["channel_code"])
    if unknown:
        raise ValueError("Canaux absents du référentiel : {}".format(unknown))

    # 5. Revenu net de remise et hors TVA
    sales_full["revenue_gbp"] = (
        sales_full["price_gbp"] * sales_full["quantity"] * (1 - sales_full["discount_rate"])
    )
    sales_full["revenue_eur"] = sales_full["revenue_gbp"] * fx_rate

    # 6. Agrégation par pays (arrondi à la fin, sur les totaux)
    sales_by_country = sales_full.groupby(["country_code", "country_name"], as_index=False).agg(
        total_orders=("order_id", "nunique"),
        total_quantity=("quantity", "sum"),
        total_revenue_gbp=("revenue_gbp", "sum"),
        total_revenue_eur=("revenue_eur", "sum"),
    ).round(2)

    # 7. Tables finales
    # RGPD : customer_first_name et customer_last_name ne sont pas sélectionnés,
    # ils n'arrivent donc jamais dans la base finale
    sales_final = sales_full[[
        "order_id", "order_date", "book_id", "country_code", "channel_code",
        "quantity", "discount_rate", "revenue_gbp", "revenue_eur",
    ]]
    books = sales_full[["book_id", "book_name", "price_gbp", "price_eur"]].drop_duplicates()

    print("[Transform] sales: {}, books: {}, sales_by_country: {}".format(
        len(sales_final), len(books), len(sales_by_country)))
    return {
        "countries": countries,
        "channels": channels,
        "books": books,
        "sales": sales_final,
        "sales_by_country": sales_by_country,
    }


# CHARGEMENT : création de la base finale

def load_database(tables, db_path, schema_path):
    schema = Path(schema_path).read_text(encoding="utf-8")
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(schema)              # (re)crée les tables vides
        conn.execute("PRAGMA foreign_keys = ON")
        # Ordre important : les tables référencées avant celles qui les référencent
        for name in ["countries", "channels", "books", "sales", "sales_by_country"]:
            tables[name].to_sql(name, conn, if_exists="append", index=False)
        conn.commit()
    finally:
        conn.close()
    print("[Load] base finale créée : {}".format(db_path))


# POINT D'ENTRÉE

def main():
    try:
        sales = extract_sales_csv(CSV_PATH)
        reference = extract_reference_tables(DB_PATH)
        catalogue = scrape_catalogue(CATALOGUE_URL)
        fx_rate = get_gbp_eur_rate(FX_URL)
        tables = transform(sales, reference, catalogue, fx_rate)
        load_database(tables, FINAL_DB_PATH, SCHEMA_PATH)
    except FileNotFoundError as err:
        print("Fichier introuvable : {}".format(err))
        sys.exit(1)
    except sqlite3.Error as err:
        print("Erreur SQLite : {}".format(err))
        sys.exit(1)
    except requests.exceptions.RequestException as err:
        print("Erreur réseau (scraping ou API) : {}".format(err))
        sys.exit(1)
    except (KeyError, ValueError) as err:
        print("Données inattendues : {}".format(err))
        sys.exit(1)

    print("Pipeline terminé.")
    return tables


if __name__ == "__main__":
    main()
