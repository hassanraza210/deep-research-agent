# Deep-Research Agent — EU Digital-Rights Corpus

> A research agent that answers multi-hop questions about EU AI/data-protection law,
> grounded in the AI Act + GDPR, with verifiable citations — and a real evaluation harness.

**⚠️ You write this README yourself.** It's where a screener judges whether you understand
what you shipped. The TODOs below are prompts, not text to paste. Fill each in your own words.

---

## What it does
<!-- TODO: 2-3 sentences. The task (multi-hop grounded QA over EU law), and why it's an
     agent, not plain RAG (planning + multi-hop retrieval). -->

## Live demo
<!-- TODO: link to the HF Space. Note the free-tier caveat: cold starts, no SLA. -->

## Architecture
<!-- TODO: diagram (plan -> retrieve -> synthesize+cite -> verify). Explain the ONE
     design choice you most want to defend: structure-aware (Article/Recital) chunking. -->

## Results
<!-- TODO: paste the real tables once eval runs:
     - Retrieval ablation (dense vs hybrid vs hybrid+rerank): recall@k, MRR
     - Faithfulness / hallucination rate
     - Task success on the 30-question golden set
     Do NOT round away the ugly numbers. -->

## Where it fails
<!-- TODO: the most important section. Pull real failure cases from the eval failure
     taxonomy. Also state corpus limitations: it's a fixed snapshot; the AI Act has a
     pending 2025 amendment (Digital Omnibus) not reflected here. -->

## Stack
<!-- TODO: bge-m3 embeddings, hybrid BM25+dense retrieval, bge reranker, LangGraph agent,
     Gemini (synthesis) + Groq (planning/judge) via LiteLLM, pgvector on Supabase/Neon,
     FastAPI on HF Spaces, GitHub Actions eval gate. All free-tier. -->

## Run it locally
```bash
pip install -r requirements.txt
cp .env.example .env          # fill in free API keys + DATABASE_URL
python scripts/fetch_corpus.py   # or manual: see scripts/download_corpus.md
python -m ingestion.build_corpus
pytest -q
```
