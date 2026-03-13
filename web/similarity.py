from rapidfuzz.distance import Levenshtein

from .config import BASE_URL
from .helpers import slugify, normalize_str


def similarity_score(a: str, b: str) -> float:
    """
    Score de similarité entre deux noms (0-1).
    Combine distance de Levenshtein normalisée sur la forme brute
    et sur la forme normalisée (sans accents/casse), + bonus préfixe.
    """
    a, b = a.lower(), b.lower()
    lev_score    = 1.0 - Levenshtein.normalized_distance(a, b)
    prefix_bonus = 0.15 if len(a) >= 3 and len(b) >= 3 and a[:3] == b[:3] else 0
    norm_score   = 1.0 - Levenshtein.normalized_distance(normalize_str(a), normalize_str(b))
    return min(1.0, lev_score * 0.5 + norm_score * 0.35 + prefix_bonus)


def find_similar_names(query: str, names: list[dict], top_n: int = 12) -> list[dict]:
    """Trouve les noms les plus proches du nom en entrée."""
    q = query.lower()
    results = []
    for item in names:
        name = item["name"].lower()
        if name == q:
            continue
        score = similarity_score(q, name)
        if score >= 0.35:
            results.append({
                "name":  item["name"],
                "slug":  item.get("slug", slugify(item["name"])),
                "url":   item.get("url", f"{BASE_URL}/origine-du-nom/{slugify(item['name'])}/"),
                "score": round(score, 3),
            })
    return sorted(results, key=lambda x: -x["score"])[:top_n]
