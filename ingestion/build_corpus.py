"""
Build the corpus: raw regulation text -> structured, citable chunks (JSONL).

Usage:
    python -m ingestion.build_corpus

Expects these files to exist (see scripts/download_corpus.md):
    data/raw/ai_act.txt
    data/raw/gdpr.txt

Writes:
    data/processed/chunks.jsonl   (one Chunk per line)

Run this, then EYEBALL a few output chunks. Legal-text parsing is heuristic and
may need per-source tuning -- garbage chunks here silently poison every metric
downstream, so a 5-minute sanity check now saves you days later.
"""

from __future__ import annotations

import json
from pathlib import Path

from ingestion.parse_legal import parse_regulation, chunks_to_dicts

RAW = Path("data/raw")
OUT = Path("data/processed/chunks.jsonl")

# (filename, regulation-id, canonical source url for citations)
SOURCES = [
    ("ai_act.txt", "ai_act", "https://eur-lex.europa.eu/eli/reg/2024/1689/oj"),
    ("gdpr.txt", "gdpr", "https://eur-lex.europa.eu/eli/reg/2016/679/oj"),
]


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    all_chunks: list[dict] = []
    for fname, reg, url in SOURCES:
        path = RAW / fname
        if not path.exists():
            raise SystemExit(
                f"Missing {path}. See scripts/download_corpus.md for how to fetch it."
            )
        text = path.read_text(encoding="utf-8")
        chunks = chunks_to_dicts(parse_regulation(text, reg, url))
        n_rec = sum(c["unit_type"] == "recital" for c in chunks)
        n_art = sum(c["unit_type"] == "article" for c in chunks)
        print(f"{reg:8s}: {len(chunks):4d} chunks  ({n_rec} recitals, {n_art} article-chunks)")
        all_chunks.extend(chunks)

    with OUT.open("w", encoding="utf-8") as f:
        for c in all_chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    words = [len(c["text"].split()) for c in all_chunks]
    print(f"\nTOTAL: {len(all_chunks)} chunks -> {OUT}")
    print(f"words/chunk: min={min(words)} median={sorted(words)[len(words)//2]} max={max(words)}")
    print("\nNext: eyeball a few -->  head -n 2 data/processed/chunks.jsonl | python -m json.tool")


if __name__ == "__main__":
    main()
