import re
import time
from urllib.parse import urljoin

import requests

from .config import BASE_URL, LIST_URL, SLEEP, PRENOM_BASE_URL
from .helpers import slugify, clean_text, get_soup


# ─── Noms de famille ────────────────────────────────────────────────────────

def scrape_name_list(session: requests.Session, max_pages: int = 5) -> list[dict]:
    """Scrape la liste des noms depuis originenom.com."""
    names = []
    seen = set()
    try:
        soup = get_soup(session, LIST_URL)
        pagination = soup.select("#pagination a.page-numbers")
        page_numbers = []
        for a in pagination:
            text = a.get_text(strip=True)
            if text.isdigit():
                page_numbers.append(int(text))
            m = re.search(r"/page/(\d+)/", a.get("href", ""))
            if m:
                page_numbers.append(int(m.group(1)))
        total = min(max(page_numbers) if page_numbers else 1, max_pages)

        for page_num in range(1, total + 1):
            url = LIST_URL if page_num == 1 else f"{LIST_URL}page/{page_num}/"
            try:
                soup = get_soup(session, url)
                for a in soup.select("a.tag"):
                    name = a.get_text(" ", strip=True)
                    if not name:
                        continue
                    slug = slugify(name)
                    href = (a.get("href") or "").strip()
                    if not href or href.rstrip("/") == f"{BASE_URL}/origine-du-nom":
                        href = f"{BASE_URL}/origine-du-nom/{slug}/"
                    else:
                        href = urljoin(BASE_URL, href)
                        if not href.endswith("/"):
                            href += "/"
                    key = name.lower()
                    if key not in seen:
                        seen.add(key)
                        names.append({"name": name, "slug": slug, "url": href})
                time.sleep(SLEEP)
            except Exception:
                continue
    except Exception as e:
        print(f"Erreur scraping liste: {e}")
    return names


def scrape_origin(session: requests.Session, name: str, url: str = None) -> dict:
    """Scrape l'origine d'un nom depuis originenom.com."""
    if not url:
        url = f"{BASE_URL}/origine-du-nom/{slugify(name)}/"
    try:
        soup = get_soup(session, url)

        block = soup.select_one(".response")
        if block:
            origin_text = clean_text(block.get_text(" ", strip=True))
            if origin_text:
                return {"origin": origin_text, "url": url, "status": "ok"}

        for heading in soup.find_all(["h1", "h2", "h3", "h4"]):
            if any(kw in heading.get_text(" ", strip=True).lower() for kw in ("origine du nom", "l'origine")):
                chunks = []
                for sib in heading.find_next_siblings():
                    if sib.name in ["h1", "h2", "h3", "h4"]:
                        break
                    t = sib.get_text(" ", strip=True)
                    if t:
                        chunks.append(t)
                if chunks:
                    return {"origin": clean_text(" ".join(chunks)), "url": url, "status": "ok_fallback"}

        meta = soup.find("meta", attrs={"name": "description"})
        if meta and meta.get("content"):
            return {"origin": clean_text(meta["content"]), "url": url, "status": "meta"}

        return {"origin": None, "url": url, "status": "not_found"}
    except requests.HTTPError as e:
        return {"origin": None, "url": url, "status": "http_error", "error": str(e)}
    except Exception as e:
        return {"origin": None, "url": url, "status": "error", "error": str(e)}


def get_or_scrape_origin(session: requests.Session, cache: dict, name: str, url: str = None) -> dict:
    """Retourne l'origine depuis le cache, ou la scrape et la met en cache si absente."""
    key = name.lower()
    if key not in cache.get("origins", {}):
        cache.setdefault("origins", {})[key] = scrape_origin(session, name, url)
    return cache["origins"][key]


# ─── Prénoms ────────────────────────────────────────────────────────────────

def _find_prenom_pagination_urls(soup, base_url: str) -> list[str]:
    """Détecte les URLs paginées de liste de prénoms pour une lettre donnée."""
    page_urls = {base_url.rstrip("/") + "/"}

    for a in soup.select("a[href]"):
        href = (a.get("href") or "").strip()
        full_url = urljoin(PRENOM_BASE_URL, href)
        if not full_url.startswith(base_url.rstrip("/") + "/"):
            continue
        page_urls.add(full_url.rstrip("/") + "/")

    return sorted(page_urls)


def scrape_prenom_list(session: requests.Session, letters: list[str] = None) -> list[dict]:
    """Scrape la liste des prénoms depuis signification-prenom.com."""
    if letters is None:
        letters = list("abcdefghijklmnopqrstuvwxyz")
    prenoms = []
    seen = set()
    for letter in letters:
        base_url = f"{PRENOM_BASE_URL}/prenom/{letter}/"
        try:
            first_page = get_soup(session, base_url)
            page_urls = _find_prenom_pagination_urls(first_page, base_url)

            for page_url in page_urls:
                soup = first_page if page_url.rstrip("/") == base_url.rstrip("/") else get_soup(session, page_url)
                for a in soup.select("a[href*='/prenom/']"):
                    prenom = a.get_text(strip=True)
                    href = (a.get("href") or "").strip()
                    full_url = urljoin(PRENOM_BASE_URL, href)
                    key = prenom.lower()

                    # On garde seulement les vraies fiches prénoms.
                    if (
                        not prenom
                        or len(prenom) <= 1
                        or prenom.isdigit()
                        or key in seen
                        or "/prenom/" not in full_url
                        or full_url.rstrip("/") == base_url.rstrip("/")
                    ):
                        continue

                    seen.add(key)
                    prenoms.append({
                        "name": prenom,
                        "slug": slugify(prenom),
                        "url": full_url,
                    })

                time.sleep(SLEEP)
        except Exception:
            continue
    return prenoms


def scrape_prenom_origin(session: requests.Session, prenom: str, url: str = None) -> dict:
    """Scrape la signification/origine d'un prénom."""
    if not url:
        url = f"{PRENOM_BASE_URL}/prenom/{slugify(prenom)}/"
    try:
        soup = get_soup(session, url)
        for selector in ["article p", ".content p", ".origin p", "main p", "p"]:
            paragraphs = soup.select(selector)
            if paragraphs:
                texts = [
                    p.get_text(separator=" ", strip=True)
                    for p in paragraphs
                    if len(p.get_text(strip=True)) > 50
                ]
                if texts:
                    return {"origin": clean_text(" ".join(texts[:3])), "url": url, "status": "ok"}
        meta = soup.find("meta", attrs={"name": "description"})
        if meta and meta.get("content"):
            return {"origin": clean_text(meta["content"]), "url": url, "status": "meta"}
        return {"origin": None, "url": url, "status": "not_found"}
    except requests.HTTPError as e:
        return {"origin": None, "url": url, "status": "http_error", "error": str(e)}
    except Exception as e:
        return {"origin": None, "url": url, "status": "error", "error": str(e)}


def get_or_scrape_prenom_origin(session: requests.Session, cache: dict, prenom: str, url: str = None) -> dict:
    """Retourne l'origine depuis le cache, ou la scrape et la met en cache si absente."""
    key = prenom.lower()
    if key not in cache.get("origins", {}):
        cache.setdefault("origins", {})[key] = scrape_prenom_origin(session, prenom, url)
    return cache["origins"][key]
