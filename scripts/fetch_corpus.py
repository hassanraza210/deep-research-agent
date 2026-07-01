"""
Optional helper: download the two regulations from EUR-Lex and extract plain text.

    pip install trafilatura
    python scripts/fetch_corpus.py

If EUR-Lex extraction looks mangled, use the manual fallback in
scripts/download_corpus.md -- the parser only needs clean UTF-8 text that keeps
the "HAS ADOPTED THIS REGULATION" marker and the "Article N" headings.
"""

from __future__ import annotations

from pathlib import Path

import trafilatura

SOURCES = {
    "ai_act.txt": "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202401689",
    "gdpr.txt": "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R0679",
}

RAW = Path("data/raw")


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for fname, url in SOURCES.items():
        print(f"fetching {fname} <- {url}")
        downloaded = trafilatura.fetch_url(url)
        if not downloaded:
            print(f"  !! fetch failed. Use the manual fallback for {fname}.")
            continue
        text = trafilatura.extract(
            downloaded,
            include_comments=False,
            include_tables=True,
            no_fallback=False,
        )
        if not text or "HAS ADOPTED THIS REGULATION" not in text.upper():
            print(f"  !! extraction looks incomplete for {fname} (missing enacting marker).")
            print("     Skim the file and consider the manual fallback.")
        (RAW / fname).write_text(text or "", encoding="utf-8")
        print(f"  wrote {RAW / fname}  ({len((text or '').split())} words)")


if __name__ == "__main__":
    main()
