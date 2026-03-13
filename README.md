# Généalogie des Noms

Application web Flask d'exploration de noms et prénoms français :
carte de répartition géographique, réseau de parenté sémantique,
statistiques, liste et tirage aléatoire.

Les données proviennent de deux scrapers (originenom.com et
signification-prenom.com) et de la liste INSEE 2024.
La page **Réseau** utilise le modèle CamemBERT
(`dangvantuan/sentence-camembert-base`) pour trouver les noms
sémantiquement proches.

---

## Installation

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Démarrage

### 1. Pré-construire l'index sémantique (recommandé)

À faire une seule fois, avant le premier lancement du serveur.
Génère `static/data/semantic_index.npz` (~95 Mo) :

```bash
python build_index.py
```

Sans cette étape, l'index se construit en background au premier
démarrage (~30–40 min selon le CPU) et la page Réseau reste
indisponible pendant ce temps. Les lancements suivants sont
instantanés car le `.npz` est rechargé depuis le disque.

### 2. Lancer le serveur

```bash
python -m flask --app app run --port 5001
# ou
python app.py   # port 5000 par défaut
```

L'interface est disponible sur `http://localhost:5001`.

---

## Pages disponibles

| Page | URL | Description |
|------|-----|-------------|
| Carte | `/` | Répartition géographique par département |
| Liste | `/liste` | Liste paginée et filtrée des noms |
| Aléatoire | `/aleatoire` | Tirage aléatoire avec origine |
| Statistiques | `/statistiques` | Répartition par pays, régions, départements |
| Répartition | `/repartition` | Graphiques de distribution |
| Réseau | `/reseau` | Graphe interactif de parenté sémantique |

---

## Scrapers

Deux scrapers autonomes collectent les données brutes :

```bash
# Noms de famille (originenom.com)
cd originenom_scrapper
python main.py --max-pages 200
# → data/output_originenom/noms.json + origines.json

# Prénoms (signification-prenom.com)
cd origineprenom_scrapper
python main.py
# → data/output_origineprenom/prenoms.json + origines.json
```

---

## Structure du projet

```
projet-noms-famille/
│
├── app.py                      ← point d'entrée Flask (port 5000)
├── build_index.py              ← pré-construction de l'index sémantique
├── config.py                   ← configuration générale
├── requirements.txt
│
├── data/                       ← données sources
│   ├── names.json              ← index historique (noms + IDs origines)
│   ├── origins.json            ← textes d'origine par ID
│   ├── noms.json               ← noms scrappés (racine)
│   ├── origines.json           ← origines scrappées (racine)
│   ├── output_originenom/      ← noms enrichis (scraper noms)
│   │   ├── noms.json
│   │   └── origines.json
│   ├── output_origineprenom/   ← prénoms enrichis (scraper prénoms)
│   │   ├── prenoms.json
│   │   └── origines.json
│   └── csv/                    ← données INSEE
│       ├── prenoms-2024-liste.csv
│       ├── prenoms-2024-nat.csv
│       └── prenoms-2024-reg.csv
│
├── originenom_scrapper/        ← scraper noms (originenom.com)
│   ├── main.py
│   ├── fetcher.py
│   ├── parsers.py
│   ├── writer.py
│   ├── utils.py
│   └── config.py
│
├── origineprenom_scrapper/     ← scraper prénoms
│   ├── main.py
│   ├── fetcher.py
│   ├── parsers.py
│   ├── writer.py
│   ├── utils.py
│   └── config.py
│
├── outputs/                    ← analyses CSV (gitignored)
│
├── utils/                      ← utilitaires partagés
│   ├── api_client.py
│   └── file_utils.py
│
├── web/                        ← application Flask
│   ├── __init__.py             ← create_app(), démarrage index en background
│   ├── cache.py                ← cache unifié noms + origines
│   ├── config.py               ← URLs, chemins, timeouts
│   ├── geo.py                  ← extraction géographique
│   ├── helpers.py              ← slugify, session HTTP
│   ├── insee.py                ← données INSEE prénoms
│   ├── origin_detection.py     ← détection pays/régions dans le texte
│   ├── scraping.py             ← scraping à la demande
│   ├── semantic_similarity.py  ← embeddings CamemBERT, index sémantique
│   ├── similarity.py           ← similarité lexicale (Levenshtein)
│   ├── statistics.py           ← calcul des stats globales
│   └── routes/
│       ├── noms.py             ← /api/reseau, /api/similarite, /api/index_status
│       ├── prenoms.py          ← routes prénoms
│       └── pages.py            ← pages HTML
│
├── templates/                  ← HTML Jinja2
│   ├── base.html
│   ├── index.html
│   ├── liste.html
│   ├── aleatoire.html
│   ├── statistiques.html
│   ├── repartition.html
│   └── reseau.html
│
└── static/
    └── data/
        ├── names_cache.json        ← cache unifié (généré au démarrage)
        └── semantic_index.npz      ← index embeddings CamemBERT (généré par build_index.py)
```

---

## API

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| `POST` | `/api/search` | Recherche un nom, retourne origine + similarités |
| `GET` | `/api/reseau?nom=X&mode=nom` | Graphe de parenté sémantique (2 niveaux) |
| `GET` | `/api/similarite?nom=X` | Top-8 noms sémantiquement proches |
| `GET` | `/api/index_status` | État de construction de l'index sémantique |

### `/api/index_status`

Utile pour surveiller la construction en background :

```json
{
  "stage": "encoding",
  "done": 12800,
  "total": 34853,
  "elapsed": 142,
  "ready": false,
  "error": null
}
```

Valeurs de `stage` : `idle` → `loading` → `encoding` → `saving` → `ready`

---

## Notebook

`notebook_repartition_noms_pays_complet.ipynb` — analyse exploratoire
de la répartition géographique des noms par pays, régions et départements.
