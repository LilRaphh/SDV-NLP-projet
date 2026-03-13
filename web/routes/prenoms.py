import random as _random
import time

from flask import Blueprint, jsonify, request

from ..config import PRENOM_BASE_URL, SLEEP
from ..helpers import slugify, create_session
from ..cache import load_prenom_cache, save_prenom_cache
from ..scraping import scrape_prenom_list, get_or_scrape_prenom_origin
from ..similarity import find_similar_names
from ..geo import build_map_data, extract_geo_origin, extract_origin_keywords
from ..origin_detection import detect_origins_with_detail
from ..insee import get_prenom_stats, get_prenom_regions
from ..semantic_similarity import build_semantic_text, find_entry_by_name, search_semantic_neighbors
from .noms import get_semantic_index, get_entries

prenoms_bp = Blueprint("prenoms", __name__)


@prenoms_bp.route("/api/search-prenom", methods=["POST"])
def search_prenom():
    data  = request.get_json()
    query = (data.get("name") or "").strip()

    if not query or len(query) < 2:
        return jsonify({"error": "Veuillez entrer un prénom valide (2 caractères minimum)."}), 400

    session      = create_session()
    cache        = load_prenom_cache()
    prenoms_list = cache.get("prenoms", [])

    if not prenoms_list:
        print("Cache prénoms vide, scraping des prénoms courants...")
        prenoms_list      = scrape_prenom_list(session)
        cache["prenoms"]  = prenoms_list

    url = f"{PRENOM_BASE_URL}/prenom/{slugify(query)}/"
    if query.lower() not in cache.get("origins", {}):
        print(f"Scraping origine prénom : {query}")
    origin_data = get_or_scrape_prenom_origin(session, cache, query, url)
    origin_data["detection"] = detect_origins_with_detail(origin_data.get("origin", ""))

    # Recherche sémantique (CamemBERT) avec fallback lexical
    try:
        semantic_index = get_semantic_index()
        if semantic_index is None:
            raise RuntimeError("Index sémantique pas encore prêt")
        entries     = get_entries()
        entry       = find_entry_by_name(entries, query)
        query_text  = build_semantic_text(entry) if entry else f"Prénom : {query}"
        sem_matches = search_semantic_neighbors(
            query_name=query,
            query_text=query_text,
            semantic_index=semantic_index,
            top_k=15,
            min_semantic_score=0.25,
            min_hybrid_score=0.30,
            filter_type="prenom",
        )
        name_lower_to_entry = {p["name"].lower(): p for p in prenoms_list}
        similar = [
            {
                "name":  m["name"],
                "slug":  name_lower_to_entry.get(m["name"].lower(), {}).get("slug", slugify(m["name"])),
                "url":   name_lower_to_entry.get(m["name"].lower(), {}).get("url", ""),
                "score": m["hybrid_score"],
            }
            for m in sem_matches
        ]
    except Exception as e:
        print(f"WARNING similarité sémantique prénoms : {e} → fallback lexical")
        similar = find_similar_names(query, prenoms_list, top_n=30)

    similar_origins = {}
    new_origins_scraped = False
    for item in similar[:10]:
        key          = item["name"].lower()
        needs_scrape = key not in cache.get("origins", {})
        item_url = item.get("url") or ""
        prenom_url = item_url if PRENOM_BASE_URL in item_url else None
        try:
            similar_origins[key] = get_or_scrape_prenom_origin(session, cache, item["name"], prenom_url)
            similar_origins[key]["detection"] = detect_origins_with_detail(similar_origins[key].get("origin", ""))
            if needs_scrape:
                if similar_origins[key].get("origin"):
                    new_origins_scraped = True
                time.sleep(SLEEP)
        except Exception:
            similar_origins[key] = {"origin": None, "url": item_url, "status": "error"}

    save_prenom_cache(cache)
    # Invalider le cache entries pour que le prochain index sémantique inclue les nouvelles origines
    if new_origins_scraped:
        import web.routes.noms as _noms_mod
        _noms_mod._entries_cache = None
    map_data = build_map_data(query, similar[:12], origin_data, similar_origins)

    stats_nat    = get_prenom_stats(query)
    stats_region = get_prenom_regions(query)

    return jsonify({
        "query":               query,
        "origin":              origin_data,
        "similar":             similar,
        "map":                 map_data,
        "total_prenoms_in_db": len(prenoms_list),
        "stats_nationales":    stats_nat.get("stats_nationales", []),
        "distribution_regions": stats_region.get("distribution_regions", []),
    })


@prenoms_bp.route("/api/prenom-cache-status")
def prenom_cache_status():
    cache = load_prenom_cache()
    return jsonify({
        "prenoms_count": len(cache.get("prenoms", [])),
        "origins_count": len(cache.get("origins", {})),
    })


@prenoms_bp.route("/api/refresh-prenom-cache", methods=["POST"])
def refresh_prenom_cache():
    session = create_session()
    data    = request.get_json() or {}
    letters = data.get("letters") or list("abcdefghijklmnopqrstuvwxyz")

    print(f"Rafraîchissement cache prénoms ({len(letters)} lettres)...")
    prenoms_list = scrape_prenom_list(session, letters=letters)

    cache             = load_prenom_cache()
    cache["prenoms"]  = prenoms_list
    save_prenom_cache(cache)

    return jsonify({"status": "ok", "total": len(prenoms_list)})


@prenoms_bp.route("/api/prenoms-list")
def prenoms_list():
    q        = request.args.get("q", "").strip().lower()
    page     = max(1, int(request.args.get("page", 1)))
    per_page = min(int(request.args.get("per_page", 60)), 200)

    cache        = load_prenom_cache()
    all_prenoms  = cache.get("prenoms", [])
    origins      = cache.get("origins", {})

    filtered = [p for p in all_prenoms if q in p["name"].lower()] if q else all_prenoms
    total    = len(filtered)
    page_items = filtered[(page - 1) * per_page : page * per_page]

    items = []
    for p in page_items:
        orig        = origins.get(p["name"].lower(), {})
        origin_text = orig.get("origin") or ""
        geo         = extract_geo_origin(origin_text)
        items.append({
            "name":    p["name"],
            "slug":    p.get("slug", ""),
            "url":     p.get("url", ""),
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


@prenoms_bp.route("/api/prenom-stats/<name>")
def prenom_stats(name: str):
    """Tendance nationale par année (INSEE prenoms-2024-nat.csv)."""
    return jsonify(get_prenom_stats(name.strip()))


@prenoms_bp.route("/api/prenom-region/<name>")
def prenom_region(name: str):
    """Distribution régionale (INSEE prenoms-2024-reg.csv)."""
    return jsonify(get_prenom_regions(name.strip()))


@prenoms_bp.route("/api/random-prenom")
def random_prenom():
    cache   = load_prenom_cache()
    origins = cache.get("origins", {})
    pool    = [(k, v) for k, v in origins.items() if v.get("origin")]
    if not pool:
        return jsonify({"error": "Aucun prénom disponible"}), 404

    name_key, origin_data = _random.choice(pool)
    prenom_entry = next((p for p in cache.get("prenoms", []) if p["name"].lower() == name_key), None)
    display_name = prenom_entry["name"] if prenom_entry else name_key.title()
    origin_text  = origin_data.get("origin") or ""

    return jsonify({
        "name":     display_name,
        "origin":   origin_data,
        "geo":      extract_geo_origin(origin_text),
        "keywords": extract_origin_keywords(origin_text),
    })
