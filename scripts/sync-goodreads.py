#!/usr/bin/env python3
"""Update reading/data.json from a Goodreads library export.

Goodreads removed its public RSS feeds in October 2026, so this reads the CSV
from My Books > Import and export > Export Library.

Usage: py scripts/sync-goodreads.py [path/to/export.csv]
Defaults to the newest goodreads_library_export*.csv in ~/Downloads.

Books already in data.json keep their cover, link and description. New books
get a Goodreads book link and an Open Library cover, looked up by ISBN.
"""
import csv
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "reading" / "data.json"


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def find_export():
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    exports = (Path.home() / "Downloads").glob("goodreads_library_export*.csv")
    newest = max(exports, key=lambda p: p.stat().st_mtime, default=None)
    if newest is None:
        sys.exit("No goodreads_library_export*.csv found in Downloads.")
    return newest


def find_cover(row):
    # The export writes ISBNs as ="9780063021426"
    for field in ("ISBN13", "ISBN"):
        isbn = re.sub(r"[^0-9X]", "", row[field])
        if not isbn:
            continue
        url = f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg"
        try:
            with urllib.request.urlopen(url + "?default=false", timeout=30):
                return url
        except OSError:
            continue
    return None


def make_book(row, existing):
    title, author = clean(row["Title"]), clean(row["Author"])
    if (title, author) in existing:
        return existing[title, author]
    cover = find_cover(row)
    print(f"New book: {title} (cover: {cover or 'NOT FOUND, add by hand'})")
    return {
        "title": title,
        "author": author,
        "cover": cover,
        "link": f"https://www.goodreads.com/book/show/{row['Book Id']}",
        "description": None,
    }


def main():
    export = find_export()
    with open(export, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    old = json.loads(OUT.read_text(encoding="utf-8"))
    existing = {
        (clean(b["title"]), clean(b["author"])): b
        for b in old["currently_reading"] + old["favorites"]
    }

    def shelf(name):
        return [
            make_book(r, existing)
            for r in rows
            if name == r["Exclusive Shelf"]
            or name in [s.strip() for s in r["Bookshelves"].split(",")]
        ]

    data = {
        "updated": datetime.now(timezone.utc).isoformat(),
        "currently_reading": shelf("currently-reading"),
        "favorites": shelf("favorites"),
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(
        f"{export.name}: {len(data['currently_reading'])} currently reading, "
        f"{len(data['favorites'])} favorites"
    )


if __name__ == "__main__":
    main()
