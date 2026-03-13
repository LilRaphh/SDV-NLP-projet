import re
from urllib.parse import urljoin

from config import BASE_URL, LIST_URL
from fetcher import get_soup
from utils import slugify_name, clean_text


def find_total_pages(session) -> int:
    soup = get_soup(session, LIST_URL)
    pagination = soup.select("#pagination a.page-numbers")
    numbers = []

    for a in pagination:
        text = a.get_text(strip=True)
        if text.isdigit():
            numbers.append(int(text))

        href = a.get("href", "")
        match = re.search(r"/page/(\d+)/", href)
        if match:
            numbers.append(int(match.group(1)))

    return max(numbers) if numbers else 1


def extract_names_from_page(session, page_num: int) -> list[dict]:
    url = LIST_URL if page_num == 1 else f"{LIST_URL}page/{page_num}/"
    soup = get_soup(session, url)

    items = []
    seen = set()

    for a in soup.select("a.tag"):
        name = a.get_text(" ", strip=True)
        href = (a.get("href") or "").strip()

        if not name:
            continue

        # Certains liens sont incomplets : /origine-du-nom/
        if not href or href.rstrip("/") == f"{BASE_URL}/origine-du-nom":
            slug = slugify_name(name)
            href = f"{BASE_URL}/origine-du-nom/{slug}/"
        else:
            href = urljoin(BASE_URL, href)
            if not href.endswith("/"):
                href += "/"
            slug = slugify_name(name)

        key = (name.lower(), href)
        if key in seen:
            continue
        seen.add(key)

        items.append(
            {
                "name": name,
                "detail_url": href,
                "page": page_num,
                "slug": slug,
            }
        )

    return items


def extract_origin_from_detail(session, item: dict) -> dict:
    url = item["detail_url"]

    try:
        soup = get_soup(session, url)
    except Exception as e:
        return {
            "name": item["name"],
            "detail_url": url,
            "origin": None,
            "status": "error",
            "error": str(e),
        }

    response_block = soup.select_one(".response")

    if response_block:
        origin_text = clean_text(response_block.get_text(" ", strip=True))
        return {
            "name": item["name"],
            "detail_url": url,
            "origin": origin_text if origin_text else None,
            "status": "ok",
            "source_selector": ".response",
        }

    origin_text = extract_origin_fallback(soup)

    return {
        "name": item["name"],
        "detail_url": url,
        "origin": origin_text if origin_text else None,
        "status": "ok_fallback" if origin_text else "not_found",
        "source_selector": "fallback_heading_parser" if origin_text else None,
    }


def extract_origin_fallback(soup) -> str | None:
    headings = soup.find_all(["h1", "h2", "h3", "h4"])
    target = None

    for heading in headings:
        text = heading.get_text(" ", strip=True).lower()
        if "l'origine du nom" in text or "origine du nom" in text:
            target = heading
            break

    if not target:
        return None

    chunks = []
    for sibling in target.find_next_siblings():
        if sibling.name in ["h1", "h2", "h3", "h4"]:
            break

        text = sibling.get_text(" ", strip=True)
        if text:
            chunks.append(text)

    result = clean_text(" ".join(chunks))
    return result or None