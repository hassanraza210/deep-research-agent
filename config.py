"""Central config. Reads from environment (.env) with sane defaults."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# --- paths ---
ROOT = Path(__file__).parent
CHUNKS_PATH = ROOT / "data" / "processed" / "chunks.jsonl"
CACHE_DIR = ROOT / ".cache"

# --- secrets / connections ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
DATABASE_URL = os.getenv("DATABASE_URL", "")

# --- models ---
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-m3")
RERANK_MODEL = os.getenv("RERANK_MODEL", "BAAI/bge-reranker-v2-m3")
GEN_MODEL = os.getenv("GEN_MODEL", "gemini/gemini-2.5-flash")     # synthesis
PLAN_MODEL = os.getenv("PLAN_MODEL", "groq/llama-3.3-70b-versatile")  # planning/decisions
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "groq/llama-3.3-70b-versatile")  # eval judge (≠ GEN_MODEL on purpose)

# --- retrieval ---
EMBED_DIM = 1024          # bge-m3
TOP_K_DENSE = 20          # candidates from each retriever before rerank
TOP_K_BM25 = 20
TOP_K_FINAL = 6           # after rerank -> passed to the LLM
