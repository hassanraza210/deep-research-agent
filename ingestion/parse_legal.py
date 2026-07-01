"""
Structure-aware parser for EU regulations (AI Act, GDPR).

Design decision (be ready to defend this in an interview):
    EU legal text has a native retrieval unit -- the Recital and the Article.
    We chunk ALONG those boundaries instead of using fixed-size sliding windows.
    Why it matters:
      1. Every retrieved chunk maps to a citable legal unit ("Art. 6(1) AI Act"),
         which is what makes grounded, verifiable citations possible downstream.
      2. It avoids splitting a single obligation across two chunks, which is the
         main way naive fixed-size chunking silently wrecks retrieval on legal text.
    Long articles are sub-split by paragraph, but each sub-chunk keeps the full
    article citation in its metadata so the provenance is never lost.

Input: plain UTF-8 text of a regulation (see scripts/download_corpus.md for how to
       produce it from the official EUR-Lex HTML/PDF).
Output: a list of Chunk dicts, ready for embedding.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Iterator


# ---- tuning knobs -----------------------------------------------------------
# Target chunk size in *words* (rough proxy for tokens; bge-m3 handles up to 512
# tokens comfortably, and ~350 words ≈ ~500 tokens for dense English legal prose).
TARGET_WORDS = 350
# When an article exceeds TARGET_WORDS we split by paragraph; consecutive short
# paragraphs are packed together up to this ceiling.
MAX_WORDS = 450


@dataclass
class Chunk:
    id: str            # stable, human-readable id, e.g. "ai_act::art::6" or "gdpr::rec::71"
    regulation: str    # "ai_act" | "gdpr"
    unit_type: str     # "article" | "recital"
    number: str        # "6", "6#p2" (paragraph split), "71"
    title: str         # article heading if present, else ""
    text: str
    source_url: str


# EUR-Lex marks the boundary between the preamble (recitals) and the enacting
# terms with this phrase. We use it to separate the two regions.
_ENACTING_MARKER = re.compile(r"HAS ADOPTED THIS REGULATION", re.IGNORECASE)
# Recitals look like: "(1) Some text ... (2) More text ..."
_RECITAL_SPLIT = re.compile(r"\n\s*\((\d{1,3})\)\s+")
# Articles look like: "Article 6" on its own line, usually followed by a title line.
_ARTICLE_SPLIT = re.compile(r"\n\s*Article\s+(\d{1,3})\s*\n")
# Annexes / final signatures -- we stop article parsing here to avoid junk.
_TAIL_MARKER = re.compile(r"\n\s*ANNEX\s+I\b", re.IGNORECASE)


def _wc(s: str) -> int:
    return len(s.split())


def _pack_paragraphs(paragraphs: list[str]) -> Iterator[str]:
    """Greedily pack short paragraphs together up to MAX_WORDS."""
    buf: list[str] = []
    buf_wc = 0
    for p in paragraphs:
        pw = _wc(p)
        if buf and buf_wc + pw > MAX_WORDS:
            yield "\n".join(buf)
            buf, buf_wc = [], 0
        buf.append(p)
        buf_wc += pw
    if buf:
        yield "\n".join(buf)


def parse_recitals(text: str, regulation: str, source_url: str) -> list[Chunk]:
    """Extract the numbered recitals from the preamble region."""
    m = _ENACTING_MARKER.search(text)
    preamble = text[: m.start()] if m else text
    chunks: list[Chunk] = []

    parts = _RECITAL_SPLIT.split("\n" + preamble)
    # parts = ["", "1", "text1", "2", "text2", ...]
    for i in range(1, len(parts) - 1, 2):
        num = parts[i]
        body = parts[i + 1].strip()
        if not body:
            continue
        chunks.append(
            Chunk(
                id=f"{regulation}::rec::{num}",
                regulation=regulation,
                unit_type="recital",
                number=num,
                title="",
                text=_clean(body),
                source_url=source_url,
            )
        )
    return chunks


def parse_articles(text: str, regulation: str, source_url: str) -> list[Chunk]:
    """Extract articles from the enacting-terms region, sub-splitting long ones."""
    m = _ENACTING_MARKER.search(text)
    body = text[m.end():] if m else text
    tail = _TAIL_MARKER.search(body)
    if tail:
        body = body[: tail.start()]

    parts = _ARTICLE_SPLIT.split("\n" + body)
    # parts = ["<pre>", "1", "text1", "2", "text2", ...]
    chunks: list[Chunk] = []
    for i in range(1, len(parts) - 1, 2):
        num = parts[i]
        raw = parts[i + 1].strip()
        if not raw:
            continue
        title, article_body = _split_title(raw)
        article_body = _clean(article_body)

        if _wc(article_body) <= MAX_WORDS:
            chunks.append(
                Chunk(
                    id=f"{regulation}::art::{num}",
                    regulation=regulation,
                    unit_type="article",
                    number=num,
                    title=title,
                    text=article_body,
                    source_url=source_url,
                )
            )
        else:
            paragraphs = [p for p in article_body.split("\n") if p.strip()]
            for j, packed in enumerate(_pack_paragraphs(paragraphs), start=1):
                chunks.append(
                    Chunk(
                        id=f"{regulation}::art::{num}#p{j}",
                        regulation=regulation,
                        unit_type="article",
                        number=f"{num}#p{j}",
                        title=title,
                        # keep the citation anchor inside the text too, so the LLM
                        # always sees which article a sub-chunk came from
                        text=f"[Article {num} — {title}]\n{packed}" if title else f"[Article {num}]\n{packed}",
                        source_url=source_url,
                    )
                )
    return chunks


def _split_title(raw: str) -> tuple[str, str]:
    """First non-empty line after 'Article N' is usually the article title."""
    lines = raw.split("\n", 1)
    first = lines[0].strip()
    rest = lines[1].strip() if len(lines) > 1 else ""
    # Heuristic: a title is short and doesn't start with a numbered paragraph.
    if first and _wc(first) <= 15 and not re.match(r"^\d+\.", first):
        return first, rest
    return "", raw


def _clean(s: str) -> str:
    # EUR-Lex text often carries mid-line hyphen breaks and stray middots.
    s = s.replace("\u00b7", " ")            # middot artifact
    s = re.sub(r"-\s*\n\s*", "", s)          # de-hyphenate line breaks
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


def parse_regulation(text: str, regulation: str, source_url: str) -> list[Chunk]:
    """Full parse: recitals + articles."""
    return parse_recitals(text, regulation, source_url) + parse_articles(
        text, regulation, source_url
    )


def chunks_to_dicts(chunks: list[Chunk]) -> list[dict]:
    return [asdict(c) for c in chunks]
