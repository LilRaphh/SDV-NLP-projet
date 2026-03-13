import math
import re
import random
from collections import defaultdict


# Chaque règle : (regex, [lat, lng], label, pays) - du plus spécifique au plus général
GEO_RULES = [
    # Régions françaises spécifiques
    (r'\b(breton|bretagne|armorique)\b',           [48.2, -3.0],   "Bretagne",         "France"),
    (r'\b(normand|normandie)\b',                    [49.1,  0.5],   "Normandie",        "France"),
    (r'\b(alsacien|alsace|alsacienne)\b',           [48.5,  7.5],   "Alsace",           "France"),
    (r'\b(basque|pays basque)\b',                   [43.3, -1.6],   "Pays Basque",      "France/Espagne"),
    (r'\b(occitan|languedoc|provence|gascon)\b',    [43.8,  3.5],   "Sud de la France", "France"),
    (r'\b(auvergne|massif central)\b',              [45.4,  3.1],   "Auvergne",         "France"),
    (r'\b(lorraine|champagne|picardie)\b',          [49.0,  5.5],   "Nord-Est France",  "France"),
    (r'\b(bourgogne|franche.comté)\b',              [47.0,  4.8],   "Bourgogne",        "France"),
    (r'\b(flandre|flamand)\b',                      [50.8,  2.8],   "Flandre",          "Belgique/France"),
    # France générique
    (r'\b(france|français|gaulois|gaule|franc)\b',  [46.6,  2.3],   "France",           "France"),
    # Péninsule ibérique
    (r'\b(espagnol|espagne|castillan|catalan|ibérique)\b', [40.4, -3.7], "Espagne",    "Espagne"),
    (r'\b(portugais|portugal)\b',                   [38.7, -9.1],   "Portugal",         "Portugal"),
    # Îles britanniques
    (r'\b(anglais|angleterre|britannique|saxon)\b', [51.5, -1.0],   "Angleterre",       "Royaume-Uni"),
    (r'\b(irlandais|irlande|celtique|gaélique)\b',  [53.3, -8.0],   "Irlande",          "Irlande"),
    (r'\b(écossais|écosse)\b',                      [56.5, -4.2],   "Écosse",           "Royaume-Uni"),
    # Germanique / Europe centrale
    (r'\b(germanique|allemand|allemagne|germain)\b',[51.2, 10.4],   "Allemagne",        "Allemagne"),
    (r'\b(néerlandais|flamand|pays.bas|hollandais)\b',[52.4, 5.3],  "Pays-Bas",         "Pays-Bas"),
    (r'\b(autrichien|autriche)\b',                  [47.8, 13.0],   "Autriche",         "Autriche"),
    (r'\b(suisse|helvétique)\b',                    [46.8,  8.2],   "Suisse",           "Suisse"),
    # Scandinave
    (r'\b(viking|norrois|scandinave|nordique)\b',   [61.0,  8.5],   "Scandinavie",      "Norvège/Suède"),
    (r'\b(norvégien|norvège)\b',                    [60.5,  8.5],   "Norvège",          "Norvège"),
    (r'\b(suédois|suède)\b',                        [62.0, 15.0],   "Suède",            "Suède"),
    (r'\b(danois|danemark)\b',                      [56.0, 10.0],   "Danemark",         "Danemark"),
    # Europe de l'Est / Slave
    (r'\b(slave|polonais|pologne|tchèque|bohème)\b',[50.0, 19.9],   "Pologne",          "Europe de l'Est"),
    (r'\b(russe|russie)\b',                         [55.7, 37.6],   "Russie",           "Russie"),
    (r'\b(hongrois|hongrie|magyar)\b',              [47.5, 19.0],   "Hongrie",          "Hongrie"),
    # Méditerranée
    (r'\b(latin|romain|rome|italie|italien)\b',     [41.9, 12.5],   "Italie",           "Italie"),
    (r'\b(grec|grèce|hellène|hellénique)\b',        [37.9, 23.7],   "Grèce",            "Grèce"),
    # Proche-Orient / Afrique du Nord
    (r'\b(hébreu|hébraïque|juif|israël)\b',         [31.8, 35.2],   "Proche-Orient",    "Israël"),
    (r'\b(arabe|islam|musulman|oriental)\b',        [24.7, 46.7],   "Monde arabe",      "Arabie/Moyen-Orient"),
    (r'\b(berbère|amazigh|maghrébin|maroc|algérie|tunisie)\b', [31.8, -7.1], "Maghreb", "Afrique du Nord"),
    (r'\b(turc|ottoman|turquie)\b',                 [39.9, 32.9],   "Turquie",          "Turquie"),
    # Afrique subsaharienne
    (r'\b(africain|afrique subsaharienne|wolof|bambara)\b', [5.0, 20.0], "Afrique",     "Afrique"),
    # Asie
    (r'\b(chinois|chine)\b',                        [35.9, 104.2],  "Chine",            "Chine"),
    # Amérique
    (r'\b(américain|canada|québécois|québec)\b',    [45.5, -73.6],  "Québec",           "Canada"),
]


def extract_geo_origin(origin_text: str) -> dict | None:
    """Détecte l'origine géographique à partir d'un texte d'origine."""
    if not origin_text:
        return None
    text = origin_text.lower()
    for pattern, coords, label, country in GEO_RULES:
        if re.search(pattern, text, re.IGNORECASE):
            return {"lat": coords[0], "lng": coords[1], "label": label, "country": country}
    return {"lat": 46.6, "lng": 2.3, "label": "France (indéterminé)", "country": "France"}


def extract_origin_keywords(origin_text: str) -> list[str]:
    """Extrait les mots-clés importants d'un texte d'origine."""
    if not origin_text:
        return []
    patterns = [
        r'\b(breton|normand|alsacien|gascon|provençal|occitan|basque|alsace|bretagne|normandie|provence|auvergne|lorraine|bourgogne)\b',
        r'\b(latin|grec|germanique|gaulois|hébreu|arabe|berbère|slave|celtique|viking|norrois|franc)\b',
        r'\b(moyen.âge|médiéval|XII|XIII|XIV|XV|XVI)\b',
        r'\b(forgeron|charpentier|berger|meunier|boulanger|tailleur|tisserand)\b',
        r'\b(village|hameau|lieu.dit|domaine|château|manoir)\b',
    ]
    keywords = []
    text_lower = origin_text.lower()
    for pattern in patterns:
        keywords.extend(re.findall(pattern, text_lower, re.IGNORECASE))
    return list(set(keywords))[:5]


def _spread_overlapping_points(points: list[dict]) -> list[dict]:
    """
    Étale en cercle les points qui partagent exactement les mêmes coordonnées.
    Utilise une disposition circulaire déterministe (pas de random) pour une
    présentation cohérente d'une recherche à l'autre.
    """
    # Grouper les indices par coordonnées arrondies au dixième de degré
    coord_groups: dict[tuple, list[int]] = defaultdict(list)
    for i, p in enumerate(points):
        if p.get("geo"):
            key = (round(p["geo"]["lat"], 1), round(p["geo"]["lng"], 1))
            coord_groups[key].append(i)

    result = [dict(p) for p in points]

    for key, indices in coord_groups.items():
        if len(indices) <= 1:
            continue
        n       = len(indices)
        radius  = min(3.0, 0.8 + 0.4 * n)   # rayon croît avec le nombre de points
        for j, idx in enumerate(indices):
            angle  = (2 * math.pi * j) / n
            dlat   = radius * math.cos(angle)
            dlng   = radius * math.sin(angle) * 1.4   # compenser la projection
            geo    = result[idx]["geo"]
            result[idx]["geo"] = {**geo, "lat": geo["lat"] + dlat, "lng": geo["lng"] + dlng}

    return result


def build_map_data(query: str, similar: list[dict], query_origin: dict, similar_origins: dict) -> dict:
    """Construit les données pour la carte Leaflet mondiale."""
    origin_text = query_origin.get("origin") or ""
    query_geo   = extract_geo_origin(origin_text)
    keywords    = extract_origin_keywords(origin_text)

    center = {
        "name":        query,
        "origin_text": origin_text[:300] + ("…" if len(origin_text) > 300 else ""),
        "url":         query_origin.get("url", ""),
        "geo":         query_geo,
        "is_main":     True,
        "detection":   query_origin.get("detection", {}),
    }

    raw_points = []
    for item in similar:
        item_origin = similar_origins.get(item["name"].lower(), {})
        item_text   = item_origin.get("origin") or ""
        item_geo    = extract_geo_origin(item_text)
        raw_points.append({
            "name":        item["name"],
            "score":       item["score"],
            "origin_text": item_text[:250] + ("…" if len(item_text) > 250 else ""),
            "url":         item_origin.get("url", item.get("url", "")),
            "geo":         item_geo,
            "detection":   item_origin.get("detection", {}),
        })

    # Inclure le centre dans le calcul de dispersion pour éviter qu'un point similaire
    # se retrouve exactement sur la query
    all_points = ([{"geo": query_geo}] + raw_points) if query_geo else raw_points
    spread     = _spread_overlapping_points(all_points)
    points     = spread[1:] if query_geo else spread  # retirer le centre qu'on avait ajouté

    return {"center": center, "points": points, "keywords": keywords}
