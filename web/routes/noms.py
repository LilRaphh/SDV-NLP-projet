import random as _random
import threading
import time
from pathlib import Path

import numpy as np
from flask import Blueprint, jsonify, request

from ..config import BASE_URL, SLEEP
from ..helpers import slugify, create_session
from ..cache import load_cache, save_cache
from ..scraping import scrape_name_list, get_or_scrape_origin, scrape_origin
from ..similarity import find_similar_names
from ..geo import build_map_data, extract_geo_origin, extract_origin_keywords
from ..origin_detection import detect_origins_with_detail
from ..statistics import compute_stats

from ..semantic_similarity import (
    DEFAULT_MODEL,
    build_semantic_text,
    find_entry_by_name,
    prepare_semantic_index,
    search_semantic_neighbors,
)

_SEMANTIC_INDEX_PATH = Path("static/data/semantic_index.npz")


noms_bp = Blueprint("noms", __name__)


@noms_bp.route("/api/search", methods=["POST"])
def search():
    data  = request.get_json()
    query = (data.get("name") or "").strip()
    depth = min(max(int(data.get("depth", 1)), 1), 3)

    if not query or len(query) < 2:
        return jsonify({"error": "Veuillez entrer un nom valide (2 caractères minimum)."}), 400

    session    = create_session()
    cache      = load_cache()
    names_list = cache.get("names", [])

    if not names_list:
        print("Cache vide, scraping de la liste des noms...")
        names_list = scrape_name_list(session, max_pages=8)
        cache["names"] = names_list

    url = f"{BASE_URL}/origine-du-nom/{slugify(query)}/"
    if query.lower() not in cache.get("origins", {}):
        print(f"Scraping origine pour : {query}")
    origin_data = get_or_scrape_origin(session, cache, query, url)
    origin_data["detection"] = detect_origins_with_detail(origin_data.get("origin", ""))

    # Similarité sémantique (CamemBERT) avec fallback lexical
    try:
        semantic_index = get_semantic_index()
        if semantic_index is None:
            raise RuntimeError("Index sémantique pas encore prêt")
        entry          = find_entry_by_name(get_entries(), query)
        query_text     = build_semantic_text(entry) if entry else f"Nom : {query}"
        sem_matches    = search_semantic_neighbors(
            query_name=query,
            query_text=query_text,
            semantic_index=semantic_index,
            top_k=15,
            min_semantic_score=0.25,
            min_hybrid_score=0.30,
        )
        # Convertir au format attendu par le reste du code
        name_lower_to_entry = {n["name"].lower(): n for n in names_list}
        similar = [
            {
                "name":  m["name"],
                "slug":  name_lower_to_entry.get(m["name"].lower(), {}).get("slug", slugify(m["name"])),
                "url":   name_lower_to_entry.get(m["name"].lower(), {}).get("url", f"{BASE_URL}/origine-du-nom/{slugify(m['name'])}/"),
                "score": m["hybrid_score"],
            }
            for m in sem_matches
        ]
    except Exception as e:
        print(f"WARNING similarité sémantique : {e} → fallback lexical")
        similar = find_similar_names(query, names_list, top_n=15)

    similar_origins = {}
    new_origins_scraped = False
    for item in similar[:10]:
        key          = item["name"].lower()
        needs_scrape = key not in cache.get("origins", {})
        try:
            similar_origins[key] = get_or_scrape_origin(session, cache, item["name"], item.get("url"))
            similar_origins[key]["detection"] = detect_origins_with_detail(similar_origins[key].get("origin", ""))
            if needs_scrape:
                if similar_origins[key].get("origin"):
                    new_origins_scraped = True
                time.sleep(SLEEP)
        except Exception:
            similar_origins[key] = {"origin": None, "url": item.get("url", ""), "status": "error"}

    save_cache(cache)
    if new_origins_scraped:
        _entries_cache = None  # invalide le cache pour le prochain rebuild sémantique
    map_data = build_map_data(query, similar[:12], origin_data, similar_origins)

    # ── Niveaux 2 et 3 : depuis le cache uniquement (pas de scraping) ──
    points_l2: list[dict] = []
    points_l3: list[dict] = []
    if depth >= 2:
        sem_idx   = get_semantic_index()
        entries   = get_entries()
        origins_c = cache.get("origins", {})
        seen      = {query.lower()} | {s["name"].lower() for s in similar}

        l1_frontier = [
            (item["name"], e)
            for item in similar[:6]
            if (e := find_entry_by_name(entries, item["name"])) is not None
        ]
        for l1_name, l1_entry in l1_frontier:
            for m in search_semantic_neighbors(
                query_name=l1_name, query_text=build_semantic_text(l1_entry),
                semantic_index=sem_idx, top_k=4,
                min_semantic_score=0.28, min_hybrid_score=0.33,
            ) if sem_idx else []:
                key = m["name"].lower()
                if key in seen:
                    continue
                seen.add(key)
                txt = origins_c.get(key, {}).get("origin") or ""
                points_l2.append({
                    "name": m["name"], "score": m["hybrid_score"],
                    "origin_text": txt[:200], "level": 2,
                    "geo": extract_geo_origin(txt) if txt else None,
                })

        if depth >= 3:
            l2_frontier = [
                (pt["name"], e)
                for pt in points_l2[:8]
                if (e := find_entry_by_name(entries, pt["name"])) is not None
            ]
            for l2_name, l2_entry in l2_frontier:
                for m in search_semantic_neighbors(
                    query_name=l2_name, query_text=build_semantic_text(l2_entry),
                    semantic_index=sem_idx, top_k=3,
                    min_semantic_score=0.30, min_hybrid_score=0.35,
                ) if sem_idx else []:
                    key = m["name"].lower()
                    if key in seen:
                        continue
                    seen.add(key)
                    txt = origins_c.get(key, {}).get("origin") or ""
                    points_l3.append({
                        "name": m["name"], "score": m["hybrid_score"],
                        "origin_text": txt[:200], "level": 3,
                        "geo": extract_geo_origin(txt) if txt else None,
                    })

    map_data["points_l2"] = points_l2
    map_data["points_l3"] = points_l3
    map_data["depth"]     = depth

    return jsonify({
        "query":             query,
        "origin":            origin_data,
        "similar":           similar,
        "map":               map_data,
        "total_names_in_db": len(names_list),
    })


@noms_bp.route("/api/name-origin", methods=["POST"])
def name_origin():
    """Récupère l'origine d'un nom spécifique (survol dans le graphe)."""
    data = request.get_json()
    name = (data.get("name") or "").strip()
    url  = data.get("url", "")

    if not name:
        return jsonify({"error": "Nom manquant"}), 400

    cache = load_cache()
    if name.lower() in cache.get("origins", {}):
        result = cache["origins"][name.lower()]
        result["detection"] = detect_origins_with_detail(result.get("origin", ""))
        return jsonify(result)

    session     = create_session()
    origin_data = get_or_scrape_origin(session, cache, name, url or None)
    save_cache(cache)
    # add detection info
    origin_data["detection"] = detect_origins_with_detail(origin_data.get("origin", ""))
    return jsonify(origin_data)


@noms_bp.route("/api/refresh-cache", methods=["POST"])
def refresh_cache():
    """Recharge la liste des noms depuis originenom.com."""
    session   = create_session()
    data      = request.get_json() or {}
    max_pages = min(int(data.get("max_pages", 10)), 50)

    print(f"Rafraîchissement du cache ({max_pages} pages)...")
    names_list = scrape_name_list(session, max_pages=max_pages)

    cache          = load_cache()
    cache["names"] = names_list
    save_cache(cache)

    return jsonify({"status": "ok", "total": len(names_list)})


@noms_bp.route("/api/cache-status")
def cache_status():
    cache = load_cache()
    return jsonify({
        "names_count":   len(cache.get("names", [])),
        "origins_count": len(cache.get("origins", {})),
    })


@noms_bp.route("/api/names-list")
def names_list():
    q        = request.args.get("q", "").strip().lower()
    page     = max(1, int(request.args.get("page", 1)))
    per_page = min(int(request.args.get("per_page", 60)), 200)

    cache     = load_cache()
    all_names = cache.get("names", [])
    origins   = cache.get("origins", {})

    filtered = [n for n in all_names if q in n["name"].lower()] if q else all_names
    total    = len(filtered)
    page_items = filtered[(page - 1) * per_page : page * per_page]

    items = []
    for n in page_items:
        orig        = origins.get(n["name"].lower(), {})
        origin_text = orig.get("origin") or ""
        geo         = extract_geo_origin(origin_text)
        items.append({
            "name":    n["name"],
            "slug":    n.get("slug", ""),
            "url":     n.get("url", ""),
            "snippet": origin_text[:180] + ("…" if len(origin_text) > 180 else ""),
            "geo":     geo,
        })

    return jsonify({
        "items":    items,
        "total":    total,
        "page":     page,
        "per_page": per_page,
        "pages":    (total + per_page - 1) // per_page,
    })


@noms_bp.route("/api/random-nom")
def random_nom():
    cache   = load_cache()
    origins = cache.get("origins", {})
    pool    = [(k, v) for k, v in origins.items() if v.get("origin")]
    if not pool:
        return jsonify({"error": "Aucun nom disponible"}), 404

    name_key, origin_data = _random.choice(pool)
    name_entry   = next((n for n in cache.get("names", []) if n["name"].lower() == name_key), None)
    display_name = name_entry["name"] if name_entry else name_key.title()
    origin_text  = origin_data.get("origin") or ""

    return jsonify({
        "name":     display_name,
        "origin":   origin_data,
        "geo":      extract_geo_origin(origin_text),
        "keywords": extract_origin_keywords(origin_text),
    })


@noms_bp.route("/api/stats")
def stats():
    """Retourne les statistiques globales sur les origines en cache."""
    cache = load_cache()
    origins = cache.get("origins", {})
    stats_data = compute_stats(origins)
    return jsonify(stats_data)



_semantic_index_cache = None
_entries_cache = None
_index_building = False
_index_lock = threading.Lock()
_index_status: dict = {
    "stage": "idle",   # idle | loading | encoding | saving | ready | error
    "total": 0,
    "done": 0,
    "started_at": None,
    "error": None,
}


def load_all_data() -> list[dict]:
    """Charge noms ET prénoms depuis le cache unifié pour l'indexation sémantique."""
    cache   = load_cache()
    origins = cache.get("origins", {})
    entries = []
    for n in cache.get("names", []):
        origin_text = origins.get(n["name"].lower(), {}).get("origin", "")
        if not origin_text:
            continue  # ignorer les entrées sans texte d'origine
        entries.append({
            "name":            n["name"],
            "type":            n.get("type", "nom"),
            "origin_text_raw": origin_text,
            "origin_summary":  "",
            "origin_labels":   {},
        })
    return entries


def get_entries() -> list[dict]:
    global _entries_cache
    if _entries_cache is None:
        _entries_cache = load_all_data()
    return _entries_cache


def _build_and_save_index() -> None:
    """Construit l'index sémantique (noms + prénoms) en background et le persiste sur disque."""
    global _semantic_index_cache, _index_building, _index_status
    _index_status["started_at"] = time.time()
    try:
        print(">> [Background] Construction de l'index sémantique…")
        _index_status["stage"] = "loading"
        entries = get_entries()
        _index_status["total"] = len(entries)
        _index_status["done"]  = 0
        _index_status["stage"] = "encoding"

        def _progress(done, total):
            _index_status["done"]  = done
            _index_status["total"] = total

        index = prepare_semantic_index(entries, progress_callback=_progress)

        _index_status["stage"] = "saving"
        _SEMANTIC_INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            _SEMANTIC_INDEX_PATH,
            embeddings=index["embeddings"],
            names=[e["name"] for e in index["entries"]],
            types=[e.get("type", "nom") for e in index["entries"]],
            model=[DEFAULT_MODEL],
        )
        _semantic_index_cache = index
        _index_status["stage"] = "ready"
        _index_status["done"]  = _index_status["total"]
        noms_ct    = sum(1 for e in index["entries"] if e.get("type") == "nom")
        prenoms_ct = sum(1 for e in index["entries"] if e.get("type") == "prenom")
        print(f"   OK Index prêt ({noms_ct} noms + {prenoms_ct} prénoms)")
    except Exception as e:
        _index_status["stage"] = "error"
        _index_status["error"] = str(e)
        print(f"ERROR construction index sémantique : {e}")
    finally:
        _index_building = False


def get_semantic_index() -> dict | None:
    """
    Retourne l'index sémantique partagé (noms + prénoms), ou None si pas encore disponible.
    """
    global _semantic_index_cache, _index_building

    if _semantic_index_cache is not None:
        return _semantic_index_cache

    if _SEMANTIC_INDEX_PATH.exists():
        try:
            data        = np.load(_SEMANTIC_INDEX_PATH, allow_pickle=True)
            saved_model = str(data["model"][0])
            if saved_model == DEFAULT_MODEL:
                entries        = get_entries()
                name_to_entry  = {e["name"]: e for e in entries}
                saved_names    = list(data["names"])
                if "types" not in data:
                    # Ancien format sans types → forcer un rebuild propre
                    raise ValueError("Index sans types, reconstruction nécessaire")
                saved_types    = list(data["types"])
                valid_entries  = []
                valid_indices  = []
                for i, (n, t) in enumerate(zip(saved_names, saved_types)):
                    entry = name_to_entry.get(n)
                    if entry:
                        valid_entries.append({**entry, "type": t})  # copie, ne pas muter le cache
                        valid_indices.append(i)
                embeddings = data["embeddings"].astype(np.float32)
                if valid_indices:
                    embeddings = embeddings[valid_indices]
                _semantic_index_cache = {
                    "entries":    valid_entries,
                    "embeddings": embeddings,
                    "model_name": DEFAULT_MODEL,
                }
                noms_ct    = sum(1 for e in valid_entries if e.get("type") == "nom")
                prenoms_ct = sum(1 for e in valid_entries if e.get("type") == "prenom")
                print(f"   OK Index chargé ({noms_ct} noms + {prenoms_ct} prénoms)")
                return _semantic_index_cache
            else:
                print(f"   Modèle changé ({saved_model} → {DEFAULT_MODEL}), reconstruction…")
        except Exception as e:
            print(f"WARNING chargement index disque : {e} → reconstruction")

    with _index_lock:
        if not _index_building:
            _index_building = True
            t = threading.Thread(target=_build_and_save_index, daemon=True, name="semantic-index-builder")
            t.start()
            print(">> Index sémantique en cours de construction (fallback lexical actif)…")

    return None


@noms_bp.get("/api/index_status")
def api_index_status():
    """Retourne l'état de construction de l'index sémantique."""
    elapsed = None
    if _index_status["started_at"]:
        elapsed = int(time.time() - _index_status["started_at"])

    # Si le cache est déjà en mémoire, on est prêt (chargé depuis .npz au démarrage)
    stage = "ready" if _semantic_index_cache is not None else _index_status["stage"]

    return jsonify({
        "stage":   stage,
        "total":   _index_status["total"],
        "done":    _index_status["done"],
        "elapsed": elapsed,
        "ready":   stage == "ready",
        "error":   _index_status["error"],
    })


_LEVEL_CFG = {
    1: {"top_k": 10, "expand": 10, "min_sem": 0.22, "min_hyb": 0.28},
    2: {"top_k":  6, "expand":  6, "min_sem": 0.28, "min_hyb": 0.33},
    3: {"top_k":  4, "expand":  4, "min_sem": 0.30, "min_hyb": 0.35},
    4: {"top_k":  3, "expand":  3, "min_sem": 0.32, "min_hyb": 0.37},
}


@noms_bp.get("/api/reseau")
def api_reseau():
    """Construit le graphe de relations sémantiques jusqu'à N niveaux pour un nom/prénom."""
    query = request.args.get("nom", "").strip()
    mode  = request.args.get("mode", "nom")
    depth = min(max(int(request.args.get("depth", 2)), 1), 4)

    if not query:
        return jsonify({"error": "Le paramètre 'nom' est obligatoire."}), 400

    semantic_index = get_semantic_index()
    if semantic_index is None:
        return jsonify({
            "status":  "building",
            "message": "Index sémantique en cours de construction, réessayez dans quelques minutes.",
        }), 202

    entries     = get_entries()
    filter_type = "prenom" if mode == "prenom" else "nom"

    nodes    = {}
    links    = []
    link_set = set()

    def get_or_add_node(name, level):
        if name not in nodes:
            e = find_entry_by_name(entries, name)
            nodes[name] = {
                "id":     name,
                "level":  level,
                "origin": (e.get("origin_text_raw", "") or "")[:200] if e else "",
            }
        elif nodes[name]["level"] > level:
            nodes[name]["level"] = level

    def add_link(src, tgt, score):
        key = (min(src, tgt), max(src, tgt))
        if key not in link_set:
            link_set.add(key)
            links.append({"source": src, "target": tgt, "score": round(score, 3)})

    # ── Nœud centre ──
    get_or_add_node(query, 0)
    entry      = find_entry_by_name(entries, query)
    label      = "Prénom" if mode == "prenom" else "Nom"
    query_text = build_semantic_text(entry) if entry else f"{label} : {query}"

    # ── BFS sur depth niveaux ──
    # frontier : liste de (name, text) à expanser au prochain niveau
    frontier = [(query, query_text)]

    for level in range(1, depth + 1):
        cfg          = _LEVEL_CFG.get(level, _LEVEL_CFG[4])
        next_frontier = []

        for parent_name, parent_text in frontier[:cfg["expand"]]:
            neighbors = search_semantic_neighbors(
                query_name=parent_name,
                query_text=parent_text,
                semantic_index=semantic_index,
                top_k=cfg["top_k"],
                min_semantic_score=cfg["min_sem"],
                min_hybrid_score=cfg["min_hyb"],
                filter_type=filter_type,
            )
            for m in neighbors:
                if m["name"] == query:
                    continue
                get_or_add_node(m["name"], level)
                add_link(parent_name, m["name"], m["hybrid_score"])
                if level < depth:
                    m_entry = find_entry_by_name(entries, m["name"])
                    if m_entry:
                        next_frontier.append((m["name"], build_semantic_text(m_entry)))

        frontier = next_frontier

    return jsonify({"query": query, "depth": depth, "nodes": list(nodes.values()), "links": links})


@noms_bp.get("/api/similarite")
def api_similarite():
    nom = request.args.get("nom", "").strip()

    if not nom:
        return jsonify({"error": "Le paramètre 'nom' est obligatoire."}), 400

    semantic_index = get_semantic_index()

    if semantic_index is None:
        return jsonify({
            "query":       nom,
            "query_found": False,
            "matches":     [],
            "status":      "building",
            "message":     "L'index sémantique est en cours de construction, réessayez dans quelques minutes.",
        }), 202

    entries = get_entries()
    entry   = find_entry_by_name(entries, nom)

    query_text  = build_semantic_text(entry) if entry else f"Nom : {nom}"
    query_found = entry is not None

    matches = search_semantic_neighbors(
        query_name=nom,
        query_text=query_text,
        semantic_index=semantic_index,
        top_k=8,
        min_semantic_score=0.30,
        min_hybrid_score=0.36,
        semantic_weight=0.80,
    )

    return jsonify({"query": nom, "query_found": query_found, "matches": matches})