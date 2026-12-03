import hmac
import os
import sqlite3
from pathlib import Path

from flask import Flask, jsonify, request

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "bookworld_final.db"

app = Flask(__name__)


class DatabaseNotReady(Exception):
    """La base finale n'existe pas encore (pipeline non lancé)."""


def query_db(sql):
    # Évite que sqlite3.connect ne crée un fichier vide si le pipeline n'a pas été lancé
    if not DB_PATH.is_file():
        raise DatabaseNotReady()
    # Ouvre la base, exécute la requête, renvoie une liste de dictionnaires
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row      # permet d'accéder aux colonnes par leur nom
    try:
        rows = conn.execute(sql).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def check_token():
    # Renvoie None si le token est valide, sinon une réponse d'erreur
    expected = os.environ.get("API_TOKEN")      # token attendu, lu hors du code
    if not expected:
        return jsonify({"error": "Token non configuré côté serveur"}), 500

    header = request.headers.get("Authorization", "")   # ex. "Bearer abc123"
    if not header.startswith("Bearer "):
        return jsonify({"error": "Token manquant"}), 401

    token = header[len("Bearer "):]
    if not hmac.compare_digest(token.encode(), expected.encode()):
        return jsonify({"error": "Token invalide"}), 401

    return None


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/sales-by-country")
def sales_by_country():
    error = check_token()
    if error:
        return error
    try:
        data = query_db("SELECT * FROM sales_by_country ORDER BY country_code")
    except DatabaseNotReady:
        return jsonify({"error": "Base finale introuvable : lancez d'abord python pipeline.py"}), 503
    except sqlite3.Error:
        return jsonify({"error": "Base finale illisible : relancez python pipeline.py"}), 500
    return jsonify(data)


if __name__ == "__main__":
    app.run(debug=True)