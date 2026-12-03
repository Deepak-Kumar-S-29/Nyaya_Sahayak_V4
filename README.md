# Nyaya Sahayak V4 — Legal Q&A for Citizens (Hybrid)

**Hackathon: NLP, Problem Statement PS3 — BNS, BNSS, Consumer Protection Act 2019.**
V4 = Deepak's V3 + his friend's project, merged. **No Ollama anywhere.**

## What came from where

| Part | Source |
|---|---|
| Corpus — **1001 sections**: 358 BNS + 531 BNSS + 112 CPA | Friend's full extraction (996) + Deepak's 60 curated verbatim sections (55 overlapped — Deepak's text wins; 5 extra CPA sections) |
| Judgments | Deepak's 5 (1–3 real Supreme Court judgments from JUDIS, 4–5 SAMPLE, labelled) + friend's 17-judgment corpus (`data/judgments_corpus.json`, source_dataset recorded per entry) |
| Backend | Friend's FastAPI structure (lifespan, CORS, logging, `/docs`) + Deepak's V3 core modules |
| Retrieval | Friend's FAISS dense + Heading Reranker + evaluation datasets; Deepak's hybrid BM25 + dense (0.5/0.5) |
| LLM | **Gemini only** (Deepak's V3) — free key, models `gemini-3.8-flash → gemini-3.5-flash-lite → gemini-3.5-flash`, 120s timeout, 1 retry, template fallback. Ollama was removed on purpose: ~2.5 GB model, slow on a laptop, Gemini already works. |
| Summariser | TextRank + T5-small (default) / Flan-T5-base / **BART-large-cnn** (friend's; set `NYAYA_SUMMARISER_MODEL=bart`) + ROUGE |
| Storage | JSON history + **SQLite mirror** (`backend/data/nyaya_sahayak.db`) |
| UI | Friend's React 18 + Vite + Tailwind, **restyled so it does not look the same**: deep emerald + warm amber theme (was navy-and-white), emerald sidebar, amber accents, "V4" badge, new layout. Same 5 modules (Chat, Acts Browser, Retrieval Lab, Summariser, Evaluation) **plus 4 new tabs from V3**: History, Upload, Graphs, Settings |
| Features from V3 | Voice mic (Web Speech, up to 60s, continuous) + Listen speaker, deletable History, Upload judgment + act, retrieval + ROUGE graphs, Kannada answers (English/Kannada input), Settings box for Gemini key |

## V4 answer rules (new, user-asked)

1. **SHORT + BULLET POINTS ONLY** — every answer is 2–4 bullet points max, each 1 line, plus the cited section. No paragraphs, no long text. Gemini prompt and template both enforce this. Disclaimer is one short line: *"Note: General legal information only — not legal advice."*
2. **STRICT "I don't know"** — if relevance < 0.5, or the question is silly / off-topic / unknown, the answer is **only** `I don't know` (Kannada: `ನನಗೆ ಗೊತ್ತಿಲ್ಲ`) — **no cited sections, no retrieval scores/graph, no disclaimer**. Applies to Gemini AND template, and to History display.

## How to run

### 1. Backend (FastAPI, port 8000)
```bash
cd nyaya-sahayak-v4/backend
python -m pip install -r ../requirements.txt
# Heavy (optional, for real dense embeddings + T5/BART):
#   pip install torch --index-url https://download.pytorch.org/whl/cpu
#   pip install sentence-transformers transformers
python -m uvicorn main:app --host 127.0.0.1 --port 8000
# Windows: double-click run_backend.bat   |   Linux/Mac: bash ../run_backend.sh
```
API docs: http://127.0.0.1:8000/docs

### 2. Frontend (React, port 5173)
```bash
cd nyaya-sahayak-v4/frontend
npm install
npm run dev
# Open http://127.0.0.1:5173  (Vite proxies /api to the backend on 8000)
# Or build once and serve the static files:  npm run build  ->  frontend/dist/
```

### 3. Gemini key (free, 2 minutes)
Google AI Studio (aistudio.google.com) → Get API key → Create API key → paste it in the app under **Settings** → Save key → Test key. The key is stored in your browser's localStorage only — never on the server, never in code. Without a key, answers use the template (still correct, cited, short bullets).

## Endpoints (all under /api)
`GET /health`, `POST /ask` (= `/chat` for the React UI), `GET /methods?q=`, `POST /retrieve`, `GET /acts`, `GET /acts/{act}/sections`, `GET /section/{id}`, `GET /judgments`, `GET /judgments/{id}`, `POST /summarise` (= `/summarize`), `GET /sample-judgment?n=`, `GET /evaluation`, `GET /evaluation/results`, `GET /evaluation/live`, `POST /test-gemini`, `POST /upload-judgment`, `POST /upload-act`, `GET/DELETE /history`, `GET/DELETE /history/{id}`, plus `/conversations` compat shims for the React UI.

## Tests
```bash
cd backend
python tests/test_v4.py
```
Checks theft→BNS-303, defective phone→CPA-39, murder→BNS-103, arrest→BNSS-47, cheating→BNS-318, Kannada theft→BNS-303, gibberish + "What is the weather today?" → ONLY "I don't know", short-bullet format, summariser + ROUGE, history, act upload, bad Gemini key, corpus ≥ 1001. **Live Gemini is NOT tested here** (no key in the build environment) — test it with your own free key via Settings → Test key.

## Data sources
BNS (Act 45 of 2023) and BNSS (Act 46 of 2023): Gazette of India, egazette.gov.in/WriteReadData/2023/250883.pdf and 250884.pdf. CPA 2019 (Act 35 of 2019): Gazette 9 Aug 2019. Judgments 1–3: Supreme Court via JUDIS (api.sci.gov.in). Friend's 17 judgments: as supplied in `data/judgments_corpus.json` (check `source_dataset` per entry before citing in a viva).

## Zip size — why V4 is NOT 500 MB
The friend's 503 MB zip was 92% `.venv` (torch 632 MB etc.) + `node_modules` (94 MB). V4 ships **code + data only** — no `.venv`, no `node_modules`, no Ollama models, no `__MACOSX`/`__pycache__`. Install with `pip install` / `npm install` on your machine; models download on first run (~90 MB MiniLM, ~250 MB T5-small) and are cached in `~/.cache`.

## V4 test run (29 Nov 2026, build VM) — 15/15 PASS
`python tests/test_v4.py` (FastAPI on port 8001, template mode — no Gemini key in VM):
theft→BNS-303, defective phone→CPA-39, murder→BNS-103, arrest→BNSS-47, cheating→BNS-318,
Kannada theft→BNS-303; gibberish + "What is the weather today?" → ONLY "I don't know" (no citations/scores);
summariser + ROUGE (TextRank ROUGE-1 0.2857, abstractive 0.3153); history save/delete; act upload + searchable;
bad Gemini key fails gracefully; corpus 1001 sections.
Caveats from that run: dense_available=False and faiss_available=False in the VM because
sentence-transformers/torch were NOT installed there (the VM was replaced mid-build and pip packages
were wiped; the full torch install was skipped to meet the 21:30 deadline) — retrieval used the
TF-IDF fallback and still passed 15/15. Install torch + sentence-transformers on your laptop for
real dense + FAISS. Live Gemini was NOT tested (no key in VM) — test with your own free key.
One known rough edge: the defective-phone template bullet quotes a complete but procedural
sentence from CPA-39 ("Every order made by the District Commission…") — citation is correct,
wording is less direct than ideal; Gemini mode writes it more plainly.
