# BookWorld : pipeline de données et API

Projet réalisé dans le cadre du titre RNCP 37827BC01.

BookWorld est une entreprise fictive de vente de livres en ligne. Ce projet construit un pipeline de données qui :

1. collecte les données de 4 sources (CSV, base SQLite, site web, API de taux de change) ;
2. produit un jeu de données final propre, avec les ventes agrégées par pays ;
3. stocke le résultat dans une base SQLite finale, **sans données personnelles** (RGPD) ;
4. expose les ventes par pays via une API REST protégée par un token.

## Sources de données

| Source | Contenu |
|---|---|
| `sales_raw.csv` | Ventes brutes (240 commandes, janvier à juin 2025) |
| `bookworld_reference.db` | Base SQLite de référentiels : pays, canaux de vente, règles par catégorie |
| https://books.toscrape.com/ | Catalogue de livres (1ère page) : titres et prix en livres sterling |
| API Frankfurter | Taux de change livre sterling (GBP) vers euro (EUR) |

## Prérequis

- Python 3.8 ou supérieur
- Git

## Installation

Les commandes de ce README se tapent dans un **terminal**. Sous Windows, utilisez
**Git Bash**, installé avec Git. Pour l'ouvrir : menu Démarrer, tapez « Git Bash ».
Sous macOS ou Linux, utilisez le terminal habituel.

1. Choisir le dossier dans lequel le projet sera téléchargé, par exemple `Documents`,
   et s'y placer :

```bash
cd ~/Documents
```

2. Cloner le dépôt. Cela crée un dossier `bookworld-pipeline` dans le dossier courant.
   Au choix, en HTTPS ou en SSH :

```bash
git clone https://github.com/cbejar01/bookworld-pipeline.git
# ou, avec une clé SSH déjà enregistrée sur GitHub :
git clone git@github.com:cbejar01/bookworld-pipeline.git
```

3. Entrer dans le dossier du projet :

```bash
cd bookworld-pipeline
```

**Toutes les commandes suivantes (pipeline, API) se lancent depuis ce dossier.**

4. Installer les dépendances :

```bash
pip install -r requirements.txt 
# ou si cela ne fonctionne pas : 
python -m pip install -r requirements.txt
```

5. Ajouter le fichier `sales_raw.csv` à la racine du projet.
   Il n'est **pas versionné** : il contient les noms et prénoms des clients, des données personnelles qui ne doivent pas être publiées. Le fichier `bookworld_reference.db` est, lui, déjà présent dans le dépôt.

## Exécuter le pipeline

```bash
python pipeline.py
```

Le pipeline enchaîne l'extraction des 4 sources, la transformation (jointures, calcul du revenu, agrégation) puis le chargement. Il crée la base finale `bookworld_final.db` à partir du schéma `schema_final.sql`. Internet est nécessaire (scraping et API de change).

Sortie attendue : une ligne de suivi par étape (`[CSV]`, `[SQLite]`, `[Scraping]`, `[API]`, `[Transform]`, `[Load]`), puis `Pipeline terminé.`

## Lancer l'API

L'API lit la base finale : lancez d'abord le pipeline.

Elle est protégée par un **token** lu dans la variable d'environnement `API_TOKEN`. Le token n'est jamais écrit dans le code.

1. Générer un token :

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

2. Définir la variable, puis lancer le serveur dans le même terminal :

```bash
# Git Bash / Linux / macOS
export API_TOKEN="votre_token"
python api.py
```

```powershell
# PowerShell
$env:API_TOKEN="votre_token"
python api.py
```

L'API est alors disponible sur `http://127.0.0.1:5000`.

**Le terminal reste occupé tant que le serveur tourne.** Laissez-le ouvert
et utilisez un **second terminal** pour interroger l'API (section suivante).

## Utiliser l'API et l'authentification par token

1. Dans un **second terminal**, pendant que l'API tourne.

Choisir le dossier dans lequel se trouve le projet, par exemple `Documents`, et s'y placer :

``` bash
cd ~/Documents/bookworld-pipeline
```

Le token doit être envoyé dans l'en-tête HTTP `Authorization`, au format `Bearer <token>`.
Utilisez le même token que celui défini au démarrage de l'API.

| Endpoint | Méthode | Authentification | Réponse |
|---|---|---|---|
| `/health` | GET | non | `200` : `{"status": "ok"}` |
| `/sales-by-country` | GET | oui | `200` : liste JSON, un objet par pays. `401` : token manquant ou invalide |

Exemple avec `curl` :

```bash
curl -H "Authorization: Bearer votre_token" http://127.0.0.1:5000/sales-by-country
```

Exemple avec Python (dans un script ou un notebook, pendant que l'API tourne) :

```python
import requests

r = requests.get(
    "http://127.0.0.1:5000/sales-by-country",
    headers={"Authorization": "Bearer votre_token"},
)
print(r.status_code, r.json())
```

Un navigateur ne peut pas envoyer cet en-tête en saisissant simplement l'adresse : pour tester, utilisez `curl`, Python ou un outil comme Postman ou Thunder Client.

## Principaux fichiers

| Fichier | Rôle |
|---|---|
| `pipeline.py` | Pipeline : extraction, transformation, chargement |
| `queries.sql` | Requêtes SQL d'extraction sur la base de référence |
| `schema_final.sql` | Schéma de la base finale (tables, clés primaires et étrangères) |
| `api.py` | API REST (Flask) avec authentification par token |
| `bookworld_reference.db` | Base SQLite des référentiels (entrée du pipeline) |
| `requirements.txt` | Dépendances Python |
| `.gitignore` | Fichiers exclus du dépôt (données brutes, base générée, environnement) |

## RGPD

Les noms et prénoms des clients sont présents dans les données brutes, mais inutiles à l'usage final (ventes par pays). Par minimisation des données, ils sont retirés avant le chargement : ils n'existent pas dans la base finale ni dans l'API.

## Choix et limites

- Pays `NL` : absent du référentiel mais présent dans les ventes. Il est ajouté manuellement (Pays-Bas, EUR, TVA 21 %).
- Pays `PT` : marqué inactif dans le référentiel, mais conservé car il a réalisé des ventes.
- Canaux : même règle que pour les pays. Les 4 canaux du référentiel sont conservés (dont `AFF`, inactif), car `is_active` décrit l'exploitation actuelle et non les ventes passées. Le pipeline s'arrête seulement si une vente utilise un canal absent du référentiel.
- Revenu : prix × quantité × (1 − remise), hors TVA.
- Le taux de change est celui du jour d'exécution, pas celui de la date de chaque commande.
- API : un seul token partagé, HTTP sans chiffrement (HTTPS nécessaire en production), mode `debug` à désactiver en production.
