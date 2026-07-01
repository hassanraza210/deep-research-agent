# Getting the corpus

Two documents. Both are official, public EU law — no copyright issue in storing the text for a research tool, but note in your README that your corpus is a **snapshot** (the AI Act already has a 2025 "Digital Omnibus" amendment proposal in flight).

## The two sources

| Regulation | CELEX / ELI | Official text |
|---|---|---|
| **AI Act** — Regulation (EU) 2024/1689 | `32024R1689` | https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202401689 |
| **GDPR** — Regulation (EU) 2016/679 | `32016R0679` | https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R0679 |

## Option A — quick fetch helper (recommended)

```bash
pip install trafilatura
python scripts/fetch_corpus.py
```

This downloads both pages and extracts plain text into `data/raw/ai_act.txt` and
`data/raw/gdpr.txt`. **Then open each file and skim it** — trafilatura is good but
not perfect on EUR-Lex's markup, and the parser assumes the standard
"Whereas: … HAS ADOPTED THIS REGULATION: … Article 1 …" structure. If the recitals
or articles look mangled, fall back to Option B.

## Option B — manual (bulletproof)

1. Open each URL above, or download the PDF from EUR-Lex.
2. Save the body text as UTF-8 into `data/raw/ai_act.txt` / `data/raw/gdpr.txt`.
3. Make sure the file still contains the literal markers `HAS ADOPTED THIS REGULATION`
   and `Article 1`, `Article 2`, … — the parser keys off them.

## Then build the corpus

```bash
python -m ingestion.build_corpus
head -n 2 data/processed/chunks.jsonl | python -m json.tool
```

Eyeball the output. If Article/Recital boundaries are clean, you're done with ingestion.
