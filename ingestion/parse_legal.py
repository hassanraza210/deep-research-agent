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
    Long units are sub-split, but each sub-chunk keeps its citation in metadata so
    provenance is never lost.

Robustness note:
    EUR-Lex's recitals and numbered paragraphs are laid out as two-column tables.
    When extracted to text they arrive as markdown rows like "| (1) | text |".
    _normalize_eurlex_tables() collapses those back to "(1) text" so the structure
    parser can see the numbering. We also HARD-CAP every chunk at MAX_WORDS via a
    sentence-level fallback, so a giant unit can never be silently truncated by the
    embedder (bge-m3 truncates past ~512 tokens with no error).

Input:  plain UTF-8 text of a regulation (see scripts/download_corpus.md).
Output: a list of Chunk dicts, ready for embedding.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Iterator


# ---- tuning knobs -----------------------------------------------------------
TARGET_WORDS = 350
MAX_WORDS = 450


@dataclass
class Chunk:
    id: str            # e.g. "ai_act::art::6" or "gdpr::rec::71"
    regulation: str    # "ai_act" | "gdpr"
    unit_type: str     # "article" | "recital"
    number: str        # "6", "6#p2", "71", "71#p2"
    title: str
    text: str
    source_url: str


_ENACTING_MARKER = re.compile(r"HAS ADOPTED THIS REGULATION", re.IGNORECASE)
_RECITAL_SPLIT = re.compile(r"\n\s*\((\d{1,3})\)\s+")
_ARTICLE_SPLIT = re.compile(r"\n\s*Article\s+(\d{1,3})\s*\n")
_TAIL_MARKER = re.compile(r"\n\s*ANNEX\s+I\b", re.IGNORECASE)
_SENT_SPLIT = re.compile(r"(?<=[.;:])\s+")


def _wc(s: str) -> int:
    return len(s.split())


def _normalize_eurlex_tables(text: str) -> str:
    """
    Collapse markdown table rows ('| (1) | text |') into plain lines ('(1) text').
    Drops separator rows ('| --- | --- |'). Leaves non-table lines untouched.
    """
    out: list[str] = []
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("|") and s.endswith("|") and s.count("|") >= 2:
            cells = [c.strip() for c in s.strip("|").split("|")]
            cells = [c for c in cells if c and not set(c) <= {"-", ":"}]
            if cells:
                out.append(" ".join(cells))
        else:
            out.append(line)
    return "\n".join(out)


def _hard_split(text: str, max_words: int = MAX_WORDS) -> list[str]:
    """Split oversized text by sentences so no chunk exceeds max_words."""
    if _wc(text) <= max_words:
        return [text]
    sentences = _SENT_SPLIT.split(text)
    out: list[str] = []
    buf: list[str] = []
    buf_wc = 0
    for sent in sentences:
        sw = _wc(sent)
        if buf and buf_wc + sw > max_words:
            out.append(" ".join(buf))
            buf, buf_wc = [], 0
        buf.append(sent)
        buf_wc += sw
    if buf:
        out.append(" ".join(buf))
    return out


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
    m = _ENACTING_MARKER.search(text)
    preamble = text[: m.start()] if m else text
    chunks: list[Chunk] = []

    parts = _RECITAL_SPLIT.split("\n" + preamble)
    for i in range(1, len(parts) - 1, 2):
        num = parts[i]
        body = _clean(parts[i + 1].strip())
        if not body:
            continue
        pieces = _hard_split(body)
        if len(pieces) == 1:
            chunks.append(_mk(regulation, "recital", num, "", pieces[0], source_url))
        else:
            for j, piece in enumerate(pieces, start=1):
                chunks.append(
                    _mk(regulation, "recital", f"{num}#p{j}", "",
                        f"[Recital {num}]\n{piece}", source_url)
                )
    return chunks


def parse_articles(text: str, regulation: str, source_url: str) -> list[Chunk]:
    m = _ENACTING_MARKER.search(text)
    body = text[m.end():] if m else text
    tail = _TAIL_MARKER.search(body)
    if tail:
        body = body[: tail.start()]

    parts = _ARTICLE_SPLIT.split("\n" + body)
    chunks: list[Chunk] = []
    for i in range(1, len(parts) - 1, 2):
        num = parts[i]
        raw = parts[i + 1].strip()
        if not raw:
            continue
        title, article_body = _split_title(raw)
        article_body = _clean(article_body)

        if _wc(article_body) <= MAX_WORDS:
            chunks.append(_mk(regulation, "article", num, title, article_body, source_url))
        else:
            paragraphs = [p for p in article_body.split("\n") if p.strip()]
            packed_pieces: list[str] = []
            for packed in _pack_paragraphs(paragraphs):
                packed_pieces.extend(_hard_split(packed))
            for j, piece in enumerate(packed_pieces, start=1):
                anchor = f"[Article {num} - {title}]" if title else f"[Article {num}]"
                chunks.append(
                    _mk(regulation, "article", f"{num}#p{j}", title,
                        f"{anchor}\n{piece}", source_url)
                )
    return chunks


def _mk(regulation, unit_type, number, title, text, source_url) -> Chunk:
    kind = "art" if unit_type == "article" else "rec"
    return Chunk(
        id=f"{regulation}::{kind}::{number}",
        regulation=regulation,
        unit_type=unit_type,
        number=number,
        title=title,
        text=text,
        source_url=source_url,
    )


def _split_title(raw: str) -> tuple[str, str]:
    lines = raw.split("\n", 1)
    first = lines[0].strip()
    rest = lines[1].strip() if len(lines) > 1 else ""
    if first and _wc(first) <= 15 and not re.match(r"^\d+\.", first) and not first.startswith("("):
        return first, rest
    return "", raw


def _clean(s: str) -> str:
    s = s.replace("\u00b7", " ")
    s = re.sub(r"-\s*\n\s*", "", s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


def parse_regulation(text: str, regulation: str, source_url: str) -> list[Chunk]:
    text = _normalize_eurlex_tables(text)
    return parse_recitals(text, regulation, source_url) + parse_articles(
        text, regulation, source_url
    )


def chunks_to_dicts(chunks: list[Chunk]) -> list[dict]:
    return [asdict(c) for c in chunks]
