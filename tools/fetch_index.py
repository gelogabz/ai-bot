"""Fetch bettergov.ph's directory index into a local corpus snapshot.

The site's search runs on Meilisearch behind ``/api/search/indexes/<uid>/search``.
This script pages through the ``bettergov`` index (services, agencies and
website records) and writes ``data/services.json``.

    python tools/fetch_index.py            # all pages
    python tools/fetch_index.py --limit 5  # stop early, for testing
"""

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

SEARCH_URL = "https://bettergov.ph/api/search/indexes/bettergov/search"
PAGE_SIZE = 100
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "services.json"


def search_page(offset, limit=PAGE_SIZE):
    body = json.dumps({"q": "", "limit": limit, "offset": offset, "attributesToRetrieve": ["*"]}).encode()
    request = urllib.request.Request(
        SEARCH_URL,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "bettergov-expert/0.1 (portfolio project)"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def fetch_all(max_pages=None):
    seen = {}
    offset = 0
    page = 0
    while True:
        payload = search_page(offset)
        hits = payload.get("hits", [])
        for hit in hits:
            seen[hit.get("id") or hit.get("slug")] = hit
        page += 1
        print(f"  page {page}: +{len(hits)} (total {len(seen)})")
        if len(hits) < PAGE_SIZE or (max_pages and page >= max_pages):
            break
        offset += PAGE_SIZE
        time.sleep(0.3)  # be gentle with the volunteer-run server
    return list(seen.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=None, help="maximum number of pages")
    args = parser.parse_args()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    records = fetch_all(max_pages=args.limit)
    OUT.write_text(json.dumps(records, ensure_ascii=False, indent=1))
    print(f"wrote {len(records)} records to {OUT}")


if __name__ == "__main__":
    main()
