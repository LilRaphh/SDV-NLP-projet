"""
Statistiques INSEE des prénoms français (données 2024).

Lit les CSV :
  - data/csv/prenoms-2024-nat.csv  → tendance nationale par année
  - data/csv/prenoms-2024-reg.csv  → distribution par région
"""

import csv
from pathlib import Path

_CSV_DIR = Path("data") / "csv"
_CSV_NAT = _CSV_DIR / "prenoms-2024-nat.csv"
_CSV_REG = _CSV_DIR / "prenoms-2024-reg.csv"

# Cache mémoire : prenom_upper → résultat déjà calculé
_nat_cache: dict = {}
_reg_cache: dict = {}

REGION_NAMES: dict[str, str] = {
    "11": "Île-de-France",
    "24": "Centre-Val de Loire",
    "27": "Bourgogne-Franche-Comté",
    "28": "Normandie",
    "32": "Hauts-de-France",
    "44": "Grand Est",
    "52": "Pays de la Loire",
    "53": "Bretagne",
    "75": "Nouvelle-Aquitaine",
    "76": "Occitanie",
    "84": "Auvergne-Rhône-Alpes",
    "93": "Provence-Alpes-Côte d'Azur",
    "94": "Corse",
    "01": "Guadeloupe",
    "02": "Martinique",
    "03": "Guyane",
    "04": "La Réunion",
    "06": "Mayotte",
}


def _scan_nat(prenom_upper: str) -> list[dict]:
    """Scanne prenoms-2024-nat.csv et retourne les lignes du prénom."""
    rows = []
    if not _CSV_NAT.exists():
        return rows
    with open(_CSV_NAT, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            if row.get("prenom", "").upper() == prenom_upper:
                rows.append(row)
    return rows


def _scan_reg(prenom_upper: str) -> list[dict]:
    """Scanne prenoms-2024-reg.csv et retourne les lignes du prénom."""
    rows = []
    if not _CSV_REG.exists():
        return rows
    with open(_CSV_REG, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            if row.get("prenom", "").upper() == prenom_upper:
                rows.append(row)
    return rows


def get_prenom_stats(prenom: str) -> dict:
    """
    Tendance nationale par année pour un prénom.

    Retourne :
    {
        "prenom": str,
        "stats_nationales": [
            {"annee": "2000", "masculin": 120, "feminin": 0, "total": 120},
            ...
        ]
    }
    """
    key = prenom.upper()
    if key in _nat_cache:
        return _nat_cache[key]

    rows = _scan_nat(key)
    years: dict[str, dict] = {}
    for row in rows:
        annee = row.get("periode", "")
        sexe  = row.get("sexe", "")
        try:
            count = int(row.get("valeur", 0))
        except ValueError:
            continue
        if annee not in years:
            years[annee] = {"M": 0, "F": 0}
        if sexe == "1":
            years[annee]["M"] += count
        elif sexe == "2":
            years[annee]["F"] += count

    result = {
        "prenom": prenom,
        "stats_nationales": [
            {
                "annee":    y,
                "masculin": v["M"],
                "feminin":  v["F"],
                "total":    v["M"] + v["F"],
            }
            for y, v in sorted(years.items())
        ],
    }
    _nat_cache[key] = result
    return result


def get_prenom_regions(prenom: str) -> dict:
    """
    Distribution régionale pour un prénom (toutes années confondues).

    Retourne :
    {
        "prenom": str,
        "distribution_regions": [
            {"code": "11", "nom": "Île-de-France", "masculin": 500, "feminin": 300, "total": 800},
            ...
        ]
    }
    """
    key = prenom.upper()
    if key in _reg_cache:
        return _reg_cache[key]

    rows = _scan_reg(key)
    regions: dict[str, dict] = {}
    for row in rows:
        reg  = row.get("reg", "")
        sexe = row.get("sexe", "")
        try:
            count = int(row.get("valeur", 0))
        except ValueError:
            continue
        if reg not in regions:
            regions[reg] = {"M": 0, "F": 0}
        if sexe == "1":
            regions[reg]["M"] += count
        elif sexe == "2":
            regions[reg]["F"] += count

    distribution = sorted(
        [
            {
                "code":    code,
                "nom":     REGION_NAMES.get(code, f"Région {code}"),
                "masculin": v["M"],
                "feminin":  v["F"],
                "total":    v["M"] + v["F"],
            }
            for code, v in regions.items()
        ],
        key=lambda x: x["total"],
        reverse=True,
    )

    result = {"prenom": prenom, "distribution_regions": distribution}
    _reg_cache[key] = result
    return result
