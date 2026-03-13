from pathlib import Path

# ─── Noms de famille ────────────────────────────────────────────────────────
BASE_URL        = "https://originenom.com"
LIST_URL        = f"{BASE_URL}/liste-des-noms/"
CACHE_FILE      = Path("static/data/names_cache.json")

# ─── Prénoms ────────────────────────────────────────────────────────────────
PRENOM_BASE_URL  = "https://www.signification-prenom.com"
PRENOM_CACHE_FILE = Path("static/data/prenoms_cache.json")

# ─── HTTP ───────────────────────────────────────────────────────────────────
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    )
}
REQUEST_TIMEOUT = 15
SLEEP           = 0.3
