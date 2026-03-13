import re
import unicodedata
from collections import defaultdict

# ---------------------------------------------------------------------------
# utilitaires de nettoyage / normalisation (copiés du notebook "pays complet")
# ---------------------------------------------------------------------------

CONFIDENCE_PRIORITY = {"faible": 1, "moyenne": 2, "forte": 3}


def normalize_text(text: str) -> str:
    """Retourne une version normalisée d'un texte :
    - minuscules, sans accents
    - apostrophes/tirets unifiés
    - suppression de la ponctuation inutile
    - espaces regroupés
    """
    if not isinstance(text, str):
        return ""

    text = text.lower().strip()

    # suppression des accents
    text = "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    )

    # unifier apostrophes / tirets
    text = text.replace("’", "'").replace("-", "-").replace("-", "-")

    # enlever la ponctuation parasite
    text = re.sub(r"[^a-z0-9\s\-'\/]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    return text


def term_to_pattern(term: str) -> re.Pattern:
    """Convertit un terme libre en regex "mot entier" tolérant
    variantes d'espaces/tirets.
    """
    term_norm = normalize_text(term)
    escaped = re.escape(term_norm)
    escaped = escaped.replace(r"\ ", r"[\s\-]")
    escaped = escaped.replace(r"\-", r"[\s\-]")
    return re.compile(rf"\b{escaped}\b")


def spans_overlap(span_a, span_b):
    return not (span_a[1] <= span_b[0] or span_b[1] <= span_a[0])


# ---------------------------------------------------------------------------
# règles de détection (directes puis "indirectes")
# ---------------------------------------------------------------------------

DIRECT_ORIGIN_PATTERNS = {
    "France": [
        r"\bfrance\b", r"\bfrancais\b", r"\bfrancaise\b", r"\bgaulois\b", r"\bgauloise\b"
    ],
    "Italie": [
        r"\bitalie\b", r"\bitalien\b", r"\bitalienne\b", r"\blatin\b", r"\blatine\b", r"\bromain\b", r"\bromaine\b"
    ],
    "Espagne": [
        r"\bespagne\b", r"\bespagnol\b", r"\bespagnole\b", r"\bcastillan\b", r"\bcastillane\b", r"\biberique\b"
    ],
    "Allemagne / Germanique": [
        r"\ballemagne\b", r"\ballemand\b", r"\ballemande\b", r"\bgermanique\b", r"\bgermain\b", r"\bgermaine\b"
    ],
    "Angleterre": [
        r"\bangleterre\b", r"\banglais\b", r"\banglaise\b", r"\banglo saxon\b", r"\banglo-saxon\b"
    ],
    "Irlande / Celte": [
        r"\birlande\b", r"\birlandais\b", r"\birlandaise\b", r"\bgaelique\b", r"\bcelte\b", r"\bceltique\b"
    ],
    "Écosse": [
        r"\becosse\b", r"\becossais\b", r"\becossaise\b"
    ],
    "Pays de Galles": [
        r"\bpays de galles\b", r"\bgallois\b", r"\bgalloise\b", r"\bwelsh\b"
    ],
    "Portugal": [
        r"\bportugal\b", r"\bportugais\b", r"\bportugaise\b"
    ],
    "Belgique": [
        r"\bbelgique\b", r"\bbelge\b"
    ],
    "Suisse": [
        r"\bsuisse\b"
    ],
    "Pays-Bas": [
        r"\bpays-bas\b", r"\bhollande\b", r"\bhollandais\b", r"\bhollandaise\b", r"\bneerlandais\b", r"\bneerlandaise\b"
    ],
    "Pologne": [
        r"\bpologne\b", r"\bpolonais\b", r"\bpolonaise\b"
    ],
    "Roumanie": [
        r"\broumanie\b", r"\broumain\b", r"\broumaine\b"
    ],
    "Hongrie": [
        r"\bhongrie\b", r"\bhongrois\b", r"\bhongroise\b", r"\bmagyar\b"
    ],
    "Grèce": [
        r"\bgrece\b", r"\bgrec\b", r"\bgrecque\b", r"\bhellenique\b"
    ],
    "Turquie": [
        r"\bturquie\b", r"\bturc\b", r"\bturque\b", r"\botoman\b", r"\bottoman\b"
    ],
    "Russie / Slave": [
        r"\brussie\b", r"\brusse\b", r"\brusses\b", r"\bslave\b", r"\bslavique\b", r"\bslavon\b"
    ],
    "Ukraine": [
        r"\bukraine\b", r"\bukrainien\b", r"\bukrainienne\b"
    ],
    "Arménie": [
        r"\barmenie\b", r"\barmenien\b", r"\barmenienne\b"
    ],
    "Géorgie": [
        r"\bgeorgie\b", r"\bgeorgien\b", r"\bgeorgienne\b"
    ],
    "Israël / Hébreu / Juif": [
        r"\bisrael\b", r"\bisraelien\b", r"\bisraelienne\b", r"\bhebreu\b", r"\bhebraique\b"
    ],
    # on peut rajouter d'autres régions/pays si nécessaire
}

INDIRECT_RULE_GROUPS = [
    {
        "country": "France",
        "category": "region_historique",
        "confidence": "moyenne",
        "terms": [
            "bretagne", "berry", "breton","basque", "cote", "armor", "berrichon", "berrichonne", "bourgogne", "champagne",
            "poitou", "poitevin", "poitevine", "rouergue", "rouergat", "rouergate",
            "occitan", "occitane", "occitans", "occitanes",
            "provence", "provencal", "provencale",
            "normandie", "normand", "normande",
            "gascogne", "gascon", "gasconne",
            "anjou", "angevin", "angevine",
            "lorraine", "lorrain", "lorraine",
            "alsace", "alsacien", "alsacienne",
            "flandre", "flamand", "flamande",
            "auvergne", "savoyard", "savoyarde", "savoie",
            "limousin", "limousine",
            "picardie", "picard", "picarde",
            "saintonge", "saintongeais", "saintongeaise",
            "dauphine", "berrychon"
        ],
    },
    {
        "country": "France",
        "category": "departement_ville",
        "confidence": "forte",
        "terms": [
            "ain", "aisne", "allier", "alpes-de-haute-provence", "hautes-alpes",
            "alpes-maritimes", "ardeche", "ardennes", "ariege", "aube", "aude",
            "aveyron", "bouches-du-rhone", "calvados", "cantal", "charente",
            "charente-maritime", "cher", "correze", "corse-du-sud", "haute-corse",
            "cote-d-or", "cotes-d-armor", "creuse", "dordogne", "doubs", "drome",
            "eure", "eure-et-loir", "finistere", "gard", "haute-garonne", "gers",
            "gironde", "herault", "ille-et-vilaine", "indre", "indre-et-loire",
            "isere", "jura", "landes", "loir-et-cher", "loire", "haute-loire",
            "loire-atlantique", "loiret", "lot", "lot-et-garonne", "lozere",
            "maine-et-loire", "manche", "marne", "haute-marne", "mayenne",
            "meurthe-et-moselle", "meuse", "morbihan", "moselle", "nievre", "nord",
            "oise", "orne", "pas-de-calais", "puy-de-dome", "pyrenees-atlantiques",
            "hautes-pyrenees", "pyrenees-orientales", "bas-rhin", "haut-rhin",
            "rhone", "haute-saone", "saone-et-loire", "sarthe", "savoie",
            "haute-savoie", "paris", "seine-maritime", "seine-et-marne", "yonne",
            "yvelines", "deux-sevres", "somme", "tarn", "tarn-et-garonne", "var",
            "vaucluse", "vendee", "vienne", "haute-vienne", "vosges", "essonne",
            "hauts-de-seine", "seine-saint-denis", "val-de-marne", "val-d-oise"
        ],
    },
]

# Construction des règles compilées utilisées dans la détection
RULE_SPECS = []
for country, patterns in DIRECT_ORIGIN_PATTERNS.items():
    RULE_SPECS.append({
        "country": country,
        "category": "mot_cle_direct",
        "confidence": "forte",
        "patterns": [re.compile(p, re.IGNORECASE) for p in patterns],
    })

for group in INDIRECT_RULE_GROUPS:
    RULE_SPECS.append({
        "country": group["country"],
        "category": group["category"],
        "confidence": group["confidence"],
        "patterns": [term_to_pattern(t) for t in group["terms"]],
    })


# ---------------------------------------------------------------------------
# fonction principale
# ---------------------------------------------------------------------------

def detect_origins_with_detail(text: str) -> dict:
    """Analyse un texte d'origine et retourne un dictionnaire contenant :
    - les règles qui ont matché (`origins_matches`) avec terme, pays, catégorie,
      confiance et positions dans la chaîne
    - la liste des pays détectés (`origins_detected`)
    - un résumé textuel (`origin_detail`) et la liste des termes (`origin_terms`)
    - indice de confiance maximum et origine primaire
    Cette version est dérivée du notebook "pays complet".
    """

    text_norm = normalize_text(text)

    empty_result = {
        "origins_matches": [],
        "origins_detected": [],
        "n_origins_detected": 0,
        "n_countries_detected": 0,
        "origin_terms": "",
        "origin_detail": "",
        "max_confidence": "Inconnu",
        "primary_origin": "Inconnu",
    }

    if not text_norm:
        return empty_result

    raw_matches = []
    for rule in RULE_SPECS:
        for pattern in rule["patterns"]:
            for match in pattern.finditer(text_norm):
                raw_matches.append({
                    "country": rule["country"],
                    "category": rule["category"],
                    "confidence": rule["confidence"],
                    "matched_term": match.group(0),
                    "span": match.span(),
                    "match_len": match.end() - match.start(),
                })

    if not raw_matches:
        return empty_result

    # garder les matchs les plus spécifiques lorsque les spans se chevauchent
    raw_matches = sorted(
        raw_matches,
        key=lambda x: (
            -x["match_len"],
            -CONFIDENCE_PRIORITY[x["confidence"]],
            x["span"][0],
            x["matched_term"],
        ),
    )

    filtered_matches = []
    kept_spans = []
    for item in raw_matches:
        if any(spans_overlap(item["span"], span) for span in kept_spans):
            continue
        filtered_matches.append(item)
        kept_spans.append(item["span"])

    filtered_matches = sorted(filtered_matches, key=lambda x: x["span"][0])

    grouped_by_country = defaultdict(list)
    for item in filtered_matches:
        grouped_by_country[item["country"]].append(item)

    countries = sorted(
        grouped_by_country.keys(),
        key=lambda country: (
            -max(CONFIDENCE_PRIORITY[x["confidence"]] for x in grouped_by_country[country]),
            country,
        ),
    )

    all_terms = []
    for item in filtered_matches:
        if item["matched_term"] not in all_terms:
            all_terms.append(item["matched_term"])

    detail_parts = []
    for country in countries:
        parts = [
            f"{x['matched_term']} ({x['category']}, {x['confidence']})"
            for x in grouped_by_country[country]
        ]
        detail_parts.append(f"{country}: " + ", ".join(parts))

    max_confidence_score = max(CONFIDENCE_PRIORITY[x["confidence"]] for x in filtered_matches)
    max_confidence = {1: "faible", 2: "moyenne", 3: "forte"}[max_confidence_score]
    primary_origin = countries[0] if countries else "Inconnu"

    return {
        "origins_matches": filtered_matches,
        "origins_detected": countries,
        "n_origins_detected": len(countries),
        "n_countries_detected": len(countries),
        "origin_terms": ", ".join(all_terms),
        "origin_detail": " | ".join(detail_parts),
        "max_confidence": max_confidence,
        "primary_origin": primary_origin,
    }