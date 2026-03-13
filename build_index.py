#!/usr/bin/env python3
"""
Script de pré-construction de l'index sémantique.

À exécuter une fois avant de lancer le serveur :
    python build_index.py

Le fichier static/data/semantic_index.npz sera créé,
ce qui rend la page Réseau disponible immédiatement au démarrage.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import numpy as np
from web.cache import load_cache
from web.semantic_similarity import DEFAULT_MODEL, prepare_semantic_index

SEMANTIC_INDEX_PATH = Path("static/data/semantic_index.npz")


def main() -> None:
    print(">> Chargement des données…")
    cache   = load_cache()
    origins = cache.get("origins", {})

    entries = []
    for n in cache.get("names", []):
        origin_text = origins.get(n["name"].lower(), {}).get("origin", "")
        if not origin_text:
            continue
        entries.append({
            "name":            n["name"],
            "type":            n.get("type", "nom"),
            "origin_text_raw": origin_text,
            "origin_summary":  "",
            "origin_labels":   {},
        })

    print(f">> {len(entries)} entrées à encoder avec {DEFAULT_MODEL}…")
    start = time.time()

    def progress(done: int, total: int) -> None:
        pct     = done / total * 100
        elapsed = time.time() - start
        bar_len = 30
        filled  = int(bar_len * done / total)
        bar     = "█" * filled + "░" * (bar_len - filled)
        print(f"\r   [{bar}] {pct:5.1f}%  {done}/{total}  {elapsed:.0f}s", end="", flush=True)

    index = prepare_semantic_index(entries, progress_callback=progress)
    print()  # newline après la barre

    SEMANTIC_INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        SEMANTIC_INDEX_PATH,
        embeddings=index["embeddings"],
        names=[e["name"] for e in index["entries"]],
        types=[e.get("type", "nom") for e in index["entries"]],
        model=[DEFAULT_MODEL],
    )

    elapsed    = time.time() - start
    noms_ct    = sum(1 for e in index["entries"] if e.get("type") == "nom")
    prenoms_ct = sum(1 for e in index["entries"] if e.get("type") == "prenom")
    print(f"\nOK Index sauvegardé : {SEMANTIC_INDEX_PATH}")
    print(f"   {noms_ct} noms + {prenoms_ct} prénoms en {elapsed:.1f}s")


if __name__ == "__main__":
    main()
