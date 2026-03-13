import time

from config import OUTPUT_DIR, SLEEP_BETWEEN_REQUESTS
from fetcher import create_session
from parsers import (
    find_total_pages,
    extract_names_from_page,
    extract_origin_from_detail,
)
from writer import save_json


def main():
    session = create_session()

    total_pages = find_total_pages(session)
    print(f"Pages détectées : {total_pages}")

    all_names = []
    seen_names = set()

    for page_num in range(1, total_pages + 1):
        print(f"[LIST] Page {page_num}/{total_pages}")
        items = extract_names_from_page(session, page_num)

        for item in items:
            key = (item["name"].lower(), item["detail_url"])
            if key not in seen_names:
                seen_names.add(key)
                all_names.append(item)

        time.sleep(SLEEP_BETWEEN_REQUESTS)

    print(f"Prenoms collectés : {len(all_names)}")

    origins = []
    for idx, item in enumerate(all_names, start=1):
        print(f"[DETAIL] {idx}/{len(all_names)} -> {item['name']}")
        result = extract_origin_from_detail(session, item)
        origins.append(result)
        time.sleep(SLEEP_BETWEEN_REQUESTS)

    noms_path = OUTPUT_DIR / "prenoms.json"
    origines_path = OUTPUT_DIR / "origines.json"

    save_json(all_names, noms_path)
    save_json(origins, origines_path)

    print("\nTerminé.")
    print(f"Fichier noms     : {noms_path}")
    print(f"Fichier origines : {origines_path}")


if __name__ == "__main__":
    main()