"""V4 config — friend's config, with Ollama removed (Gemini only)."""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent

APP_NAME = "Nyaya Sahayak"
APP_VERSION = "4.0.0"
BACKEND_PORT = int(os.environ.get("PORT", "8000"))

# Retrieval
RETRIEVAL_TOP_K = 5
RELEVANCE_SCORE_THRESHOLD = 0.5  # V4 strict guardrail (was 0.22 in friend's)

# LLM — Gemini only. NO Ollama in V4 (user decision, 29 Nov 2026).
LLM_PROVIDER = "gemini"
GEMINI_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash"]
GEMINI_TIMEOUT_SECONDS = 120

# Summarisation (friend's models; default t5-small, see summariser.py)
SUMMARIZATION_T5_MODEL = "google/flan-t5-base"
SUMMARIZATION_BART_MODEL = "facebook/bart-large-cnn"

# Embeddings (friend's)
ENGLISH_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
MULTILINGUAL_EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

DATABASE_PATH = str(BACKEND_DIR / "data" / "nyaya_sahayak.db")
