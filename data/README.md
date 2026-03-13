# Dossier `data/`

Contient toutes les données sources du projet. Les fichiers JSON et CSV
sont agrégés automatiquement au démarrage par `web/cache.py`.

---

## Sources chargées (par ordre de priorité croissante)

| Source | Fichiers | Type | Priorité |
|--------|----------|------|----------|
| Index historique | `names.json` + `origins.json` | noms | basse |
| INSEE 2024 | `csv/prenoms-2024-liste.csv` | prénoms | basse |
| Racine `data/` | `noms.json` + `origines.json` | noms | haute |
| Scraper noms | `output_originenom/noms.json` + `origines.json` | noms | haute |
| Scraper prénoms | `output_origineprenom/prenoms.json` + `origines.json` | prénoms | haute |

En cas de doublon (même nom, même texte d'origine), la source de plus
haute priorité l'emporte.

---

## Fichiers

### `names.json`
Index historique des noms de famille avec références d'origine.

```json
[
  {"name": "Durand", "origins": ["O123", "O456"]},
  ...
]
```

### `origins.json`
Textes d'origine indexés par ID.

```json
{
  "O123": "Texte expliquant l'origine du nom...",
  ...
}
```

### `noms.json` / `origines.json` (racine)
Données brutes scrappées directement dans `data/`.

### `output_originenom/`
Produit par `originenom_scrapper/` :
- `noms.json` — liste des noms avec slug et URL
- `origines.json` — textes d'origine enrichis

### `output_origineprenom/`
Produit par `origineprenom_scrapper/` :
- `prenoms.json` — liste des prénoms
- `origines.json` — textes d'origine

### `csv/prenoms-2024-liste.csv`
Liste INSEE 2024 des prénoms avec sexe (`sexe;prenom`).
Sert de base pour la liste complète des prénoms.

### `csv/prenoms-2024-nat.csv` / `prenoms-2024-reg.csv`
Données de fréquence nationale et régionale (utilisées pour la
page Répartition).

---

## Cache généré

Le cache unifié est écrit dans `static/data/names_cache.json` au
premier démarrage (ou si invalide). Il agrège toutes les sources
ci-dessus en un seul fichier JSON.

L'index sémantique (`static/data/semantic_index.npz`) est généré
séparément via `python build_index.py`.
