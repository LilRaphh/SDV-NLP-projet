"""
Gestionnaire de cache unifié pour toutes les données du projet.

Agrège tous les fichiers JSON disponibles dans data/ et ses sous-dossiers :
  - data/noms.json + data/origines.json (données brutes)
  - data/names.json + data/origins.json (variantes de nomenclature)
  - data/output_originenom/noms.json + origines.json (noms enrichis)
  - data/output_origineprenom/prenoms.json + origines.json (prénoms)
  - data/csv/prenoms-2024-liste.csv (liste INSEE avec genre)
"""

import csv
import json
from pathlib import Path

from .config import CACHE_FILE, PRENOM_CACHE_FILE

# Chemins vers les sources de données
_DATA_DIR          = Path("data")
_NOM_DATA_DIR      = _DATA_DIR / "output_originenom"
_PRENOM_DATA_DIR   = _DATA_DIR / "output_origineprenom"
_INDEXED_NAMES_FILE = _DATA_DIR / "names.json"
_INDEXED_ORIGINS_FILE = _DATA_DIR / "origins.json"
_CSV_LISTE_FILE    = _DATA_DIR / "csv" / "prenoms-2024-liste.csv"


# ─── Helpers de conversion ───────────────────────────────────────────────────

def _load_json(path: Path):
    """Charge un fichier JSON, retourne liste vide si erreur."""
    if not path.exists():
        return []
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"WARNING: Erreur lecture {path}: {e}")
        return []


def _normalize_name_entry(item: dict) -> dict:
    """Normalise une entrée de nom pour le format unifié."""
    return {
        "name": item.get("name", "").strip(),
        "slug": item.get("slug", ""),
        "url": item.get("detail_url") or item.get("url", ""),
        "type": item.get("type", "nom"),  # "nom" ou "prenom"
    }


def _normalize_origin_entry(entry: dict) -> dict:
    """Normalise une entrée d'origine pour le format unifié."""
    return {
        "origin": entry.get("origin", ""),
        "url": entry.get("detail_url", ""),
        "status": entry.get("status", "ok"),
        "source": entry.get("source", "unknown"),
    }


def _merge_origin_entry(origins: dict, key: str, entry: dict, overwrite: bool) -> None:
    """Ajoute une origine en respectant la priorité entre sources."""
    if overwrite or key not in origins:
        origins[key] = entry


def _load_from_dir(data_dir: Path, item_type: str = "nom", items_filename: str = "noms.json") -> tuple[list, dict]:
    """
    Charge noms.json (ou prenoms.json) + origines.json d'un dossier.
    
    Args:
        data_dir: Dossier contenant noms.json/prenoms.json et origines.json
        item_type: Type d'entrée ("nom" ou "prenom")
        items_filename: Nom du fichier items ("noms.json" ou "prenoms.json")
    
    Returns:
        (liste des noms/prénoms, dict des origines)
    """
    items_path = data_dir / items_filename
    origins_path = data_dir / "origines.json"
    
    # Charger les noms/prénoms
    items = _load_json(items_path)
    name_list = [_normalize_name_entry({**item, "type": item_type}) for item in items if item.get("name")]
    
    # Charger les origines
    entries = _load_json(origins_path)
    origins = {
        entry.get("name", "").lower(): _normalize_origin_entry(entry)
        for entry in entries
        if entry.get("origin") and entry.get("name")
    }
    
    return name_list, origins


def _load_indexed_root_data() -> tuple[list, dict]:
    """
    Charge le dataset historique `data/names.json` + `data/origins.json`.

    Format attendu :
      - names.json   : [{"name": "...", "origins": ["O123", ...]}, ...]
      - origins.json : {"O123": "Texte d'origine", ...}
    """
    items = _load_json(_INDEXED_NAMES_FILE)
    origin_texts = _load_json(_INDEXED_ORIGINS_FILE)

    if not isinstance(items, list) or not isinstance(origin_texts, dict):
        return [], {}

    names = []
    origins = {}

    for item in items:
        name = (item.get("name") or "").strip()
        if not name:
            continue

        names.append({
            "name": name,
            "slug": "",
            "url": "",
            "type": "nom",
        })

        origin_ids = item.get("origins") or []
        origin_parts = []
        for origin_id in origin_ids:
            text = origin_texts.get(origin_id)
            if isinstance(text, str):
                text = text.strip()
                if text:
                    origin_parts.append(text)

        if origin_parts:
            # Plusieurs IDs peuvent référencer des variantes proches du même nom.
            combined_text = "\n\n".join(dict.fromkeys(origin_parts))
            origins[name.lower()] = {
                "origin": combined_text,
                "url": "",
                "status": "ok",
                "source": "data_indexed",
            }

    return names, origins


def _load_from_csv_liste() -> tuple[list, dict]:
    """
    Charge la liste de prénoms depuis data/csv/prenoms-2024-liste.csv (INSEE).

    Format : sexe;prenom
      sexe=1 → masculin, sexe=2 → féminin
    """
    if not _CSV_LISTE_FILE.exists():
        return [], {}
    try:
        names = []
        seen: set[str] = set()
        with open(_CSV_LISTE_FILE, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f, delimiter=";")
            for row in reader:
                prenom = (row.get("prenom") or "").strip()
                if not prenom or prenom.upper() == "_PRENOMS_RARES":
                    continue
                key = prenom.lower()
                if key in seen:
                    continue
                seen.add(key)
                sexe = (row.get("sexe") or "").strip()
                names.append({
                    "name":   prenom.capitalize(),
                    "slug":   "",
                    "url":    "",
                    "type":   "prenom",
                    "gender": "M" if sexe == "1" else "F" if sexe == "2" else "?",
                })
        return names, {}
    except Exception as e:
        print(f"WARNING: Erreur lecture {_CSV_LISTE_FILE}: {e}")
        return [], {}


def _load_all_data_sources() -> tuple[list, dict]:
    """
    Agrège TOUS les fichiers JSON disponibles dans data/ et ses sous-dossiers.
    
    Returns:
        (liste fusionnée de tous les noms, dict fusionné de toutes les origines)
    """
    all_names = []
    all_origins = {}
    
    # Sources à explorer, de la moins prioritaire à la plus prioritaire.
    sources = [
        {
            "name": "data_indexed",
            "loader": _load_indexed_root_data,
            "overwrite_origins": False,
        },
        {
            "name": "csv_liste_insee",
            "loader": _load_from_csv_liste,
            "overwrite_origins": False,
        },
        {
            "name": "data_root",
            "loader": lambda: _load_from_dir(_DATA_DIR, "nom", "noms.json"),
            "overwrite_origins": True,
        },
        {
            "name": "output_originenom",
            "loader": lambda: _load_from_dir(_NOM_DATA_DIR, "nom", "noms.json"),
            "overwrite_origins": True,
        },
        {
            "name": "output_origineprenom",
            "loader": lambda: _load_from_dir(_PRENOM_DATA_DIR, "prenom", "prenoms.json"),
            "overwrite_origins": True,
        },
    ]

    for source in sources:
        print(f"  >> Chargement depuis {source['name']}/...")
        names, origins = source["loader"]()

        if names:
            all_names.extend(names)
            item_type = names[0].get("type", "nom")
            print(f"     OK {len(names)} items charges ({item_type}s)")

        if origins:
            for key, entry in origins.items():
                _merge_origin_entry(
                    all_origins,
                    key,
                    entry,
                    overwrite=source["overwrite_origins"],
                )
            print(f"     OK {len(origins)} origines chargees")
    
    # Déduplication des noms par (nom_lower, type) — fusion des champs des deux sources
    seen: dict[tuple, dict] = {}
    for item in all_names:
        key = (item["name"].lower(), item.get("type", "nom"))
        if key not in seen:
            seen[key] = dict(item)
        else:
            # Fusionner : enrichir l'entrée existante avec les champs manquants
            existing = seen[key]
            for field in ("slug", "url", "gender"):
                if item.get(field) and not existing.get(field):
                    existing[field] = item[field]
    unique_names = list(seen.values())

    # Déduplication des origines par contenu (même texte → une seule entrée)
    text_to_key: dict[str, str] = {}
    deduped_origins: dict[str, dict] = {}
    for key, entry in all_origins.items():
        text = entry.get("origin", "").strip()
        if not text:
            continue
        if text in text_to_key:
            # Même texte déjà présent — on enrichit l'entrée existante si celle-ci a une URL
            existing_key = text_to_key[text]
            if entry.get("url") and not deduped_origins[existing_key].get("url"):
                deduped_origins[existing_key]["url"] = entry["url"]
            # On ajoute quand même un alias pour que la recherche par nom fonctionne
            if key != existing_key:
                deduped_origins[key] = deduped_origins[existing_key]
        else:
            text_to_key[text] = key
            deduped_origins[key] = entry
    all_origins = deduped_origins

    # Compter noms et prénoms
    noms_count = len([x for x in unique_names if x.get("type") == "nom"])
    prenoms_count = len([x for x in unique_names if x.get("type") == "prenom"])

    print(f"\nOK Total : {len(unique_names)} items ({noms_count} noms + {prenoms_count} prenoms), {len(all_origins)} origines")

    return unique_names, all_origins


# ─── Cache unifié ────────────────────────────────────────────────────────────

def load_cache() -> dict:
    """
    Charge le cache unifié avec tous les noms et origines disponibles.
    
    Stratégie :
    1. Utiliser le cache en mémoire si disponible
    2. Sinon, charger depuis le fichier cache (si valide avec noms + prénoms)
    3. Sinon, construire par agrégation de toutes les sources
    """
    if CACHE_FILE.exists():
        try:
            with open(CACHE_FILE, encoding="utf-8") as f:
                data = json.load(f)
            
            # Vérifier que le cache a TOUT ce qu'il faut : noms ET prénoms
            noms_count = len([x for x in data.get("names", []) if x.get("type") == "nom"])
            prenoms_count = len([x for x in data.get("names", []) if x.get("type") == "prenom"])
            
            if data.get("names") and noms_count > 0 and prenoms_count > 0:
                source_flags = data.get("metadata", {}).get("sources", {})
                if source_flags.get("data_indexed"):
                    print(f"OK Cache charge ({noms_count} noms + {prenoms_count} prenoms)")
                    return data
                print("WARNING Cache ancien format -> reconstruction")
            else:
                print(f"WARNING Cache incomplet (noms: {noms_count}, prenoms: {prenoms_count}) -> reconstruction")
        except Exception as e:
            print(f"WARNING Erreur lecture cache : {e} -> reconstruction")
    
    print(">> Construction du cache a partir de toutes les sources...")
    names, origins = _load_all_data_sources()
    
    cache = {
        "names": names,
        "origins": origins,
        "metadata": {
            "total_names": len([x for x in names if x.get("type") == "nom"]),
            "total_prenoms": len([x for x in names if x.get("type") == "prenom"]),
            "total_origins": len(origins),
            "sources": {
                "data_indexed": _INDEXED_NAMES_FILE.exists() and _INDEXED_ORIGINS_FILE.exists(),
                "data_root": (_DATA_DIR / "noms.json").exists(),
                "output_originenom": (_NOM_DATA_DIR / "noms.json").exists(),
                "output_origineprenom": (_PRENOM_DATA_DIR / "prenoms.json").exists(),
            },
        }
    }
    
    save_cache(cache)
    return cache


def save_cache(data: dict) -> None:
    """Sauvegarde le cache unifié."""
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f">> Cache sauvegarde : {CACHE_FILE}")


# ─── Cache prénoms (compatibilité) ────────────────────────────────────────────

def load_prenom_cache() -> dict:
    """Charge le cache complet (inclut noms ET prénoms)."""
    cache = load_cache()
    return {
        "prenoms": [item for item in cache.get("names", []) if item.get("type") == "prenom"],
        "names": [item for item in cache.get("names", []) if item.get("type") == "nom"],
        "origins": cache.get("origins", {}),
    }


def save_prenom_cache(data: dict) -> None:
    """Sauvegarde compatible (delègue à save_cache)."""
    save_cache(data)
