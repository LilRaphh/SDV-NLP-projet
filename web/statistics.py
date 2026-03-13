"""
Module de calcul des statistiques globales sur les origines.
Analyse les origines en cache et génère des agrégations par pays, région, etc.
"""

from collections import defaultdict
from .origin_detection import detect_origins_with_detail


def compute_stats(origins_cache: dict) -> dict:
    """
    Calcule les statistiques globales à partir du cache d'origines.
    
    origins_cache est un dict {origin_name: {\"origin\": text, ...}}
    
    Retourne :
    {
        "total_origins": int (nombre d'origines avec texte),
        "total_unique_origins": int (nombre unique d'entrées en cache),
        "countries": [{"country": str, "count": int, "unique_ids": int}, ...],
        "france_stats": {
            "total_with_france": int,
            "percentage": str,
            "categories": [...],
            "regions": [...],
            "departments": [...],
        },
    }
    """
    
    if not origins_cache:
        return {
            "total_origins": 0,
            "total_unique_origins": 0,
            "countries": [],
            "france_stats": {
                "total_with_france": 0,
                "percentage": "0%",
                "categories": [],
                "regions": [],
                "departments": [],
            },
        }
    
    # Parcourir toutes les origines mises en cache
    all_detections = []  # list of detection results
    origin_count = 0
    
    for origin_name, origin_data in origins_cache.items():
        if isinstance(origin_data, dict):
            text = origin_data.get("origin", "")
        else:
            text = str(origin_data)
        
        if text:  # only process non-empty origins
            origin_count += 1
            det = detect_origins_with_detail(text)
            all_detections.append(det)
    
    # Agréger par pays
    countries_count = defaultdict(int)
    countries_unique_ids = defaultdict(set)
    
    for det in all_detections:
        for country in det.get("origins_detected", []):
            countries_count[country] += 1
            # on peut pas vraiment récupérer origin_id ici même si on voudrait
            countries_unique_ids[country].add(id(det))  # dummy unique ID
    
    countries_list = [
        {
            "country": c,
            "count": countries_count[c],
            "unique_ids": len(countries_unique_ids[c]),
        }
        for c in sorted(countries_count.keys(), key=lambda x: countries_count[x], reverse=True)
    ]
    
    # Stats spécifiques à la France
    france_detections = [d for d in all_detections if "France" in d.get("origins_detected", [])]
    
    france_categories = defaultdict(int)
    france_terms = defaultdict(int)
    france_regions = defaultdict(int)
    france_departments = defaultdict(int)
    
    for det in france_detections:
        for match in det.get("origins_matches", []):
            if match.get("country") == "France":
                cat = match.get("category", "unknown")
                term = match.get("matched_term", "")
                france_categories[cat] += 1
                
                if cat == "region_historique":
                    france_regions[term] += 1
                elif cat == "departement_ville":
                    france_departments[term] += 1
    
    france_categories_list = [
        {"category": cat, "count": france_categories[cat]}
        for cat in sorted(france_categories.keys(), key=lambda x: france_categories[x], reverse=True)
    ]
    
    france_regions_list = [
        {"region": term, "count": france_regions[term]}
        for term in sorted(france_regions.keys(), key=lambda x: france_regions[x], reverse=True)
    ][:20]  # top 20
    
    france_departments_list = [
        {"dept": term, "count": france_departments[term]}
        for term in sorted(france_departments.keys(), key=lambda x: france_departments[x], reverse=True)
    ][:30]  # top 30
    
    return {
        "total_origins": origin_count,
        "total_unique_origins": len(origins_cache),
        "countries": countries_list,
        "france_stats": {
            "total_with_france": len(france_detections),
            "percentage": f"{len(france_detections) / max(origin_count, 1) * 100:.1f}%",
            "categories": france_categories_list,
            "regions": france_regions_list,
            "departments": france_departments_list,
        },
    }
