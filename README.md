# Pak AI Lawyer

Private, retrieval-grounded legal information assistant for Pakistan. It uses Groq for chat and local `intfloat/multilingual-e5-small` embeddings for semantic retrieval, screens requests for legal relevance before answering, and requires sources for legal claims.

> **Important:** This is legal information, not a substitute for advice from a licensed Pakistani advocate. It does not create an advocate-client relationship and should not be used for urgent deadlines, court filings, or emergencies.

## Features

- Groq chat model: `llama-3.3-70b-versatile` (configurable)
- Local semantic vector search with `intfloat/multilingual-e5-small`; no Ollama embedding model is required
- Legal relevance gate: off-topic requests are declined before they reach the lawyer workflow
- Grounded answers: retrieved source excerpts are cited as `[Source N]`; when no source is found, the assistant says so instead of inventing law
- A modern browser interface with document ingestion and source cards

## Setup

1. Install Python 3.11+ and make sure `python` is available in a new terminal.
2. Create a new Groq API key in the Groq console. Never share or commit it.
3. Create and activate a virtual environment, then install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

4. Copy `.env.example` to `.env`, then replace its `GROQ_API_KEY` placeholder with your new key. Do not share this file.
5. Launch the app:

```powershell
python app.py
```

Open `http://127.0.0.1:5000`.

The first `python ingest_sources.py` download fetches the multilingual E5-small embedding model from Hugging Face. It is much lighter than BGE-M3, and later embedding and retrieval run locally. Chat prompts and user attachments are sent to Groq, so users should be told this in your privacy policy before public deployment.

On CPU-only machines the importer uses 1,700-character chunks and shows a progress bar. If memory is limited, reduce `EMBEDDING_BATCH_SIZE` in `.env` (for example, `8`).

## Add a legal knowledge base (administrator only)

Do **not** add legal sources through the public chat. Put trusted `.txt`, `.md`, or text-based `.pdf` files in `data/admin_sources/`, then run:

```powershell
python ingest_sources.py
```

This chunks the source files and creates local multilingual E5-small embeddings in `data/knowledge.json`. Suitable material includes official statutes, rules, court judgments, and firm-approved legal notes.

Files attached by users in the chat are **not** added to the knowledge base. They are used only as temporary context for that one question, then removed from the server.

User attachments support `.txt`, `.md`, text PDFs, and scanned `.pdf`, `.png`, `.jpg`, `.jpeg`, or `.webp` files. Scanned files are transcribed through Groq's vision model before analysis (first 20 PDF pages); they are therefore sent to Groq and must be covered by your privacy notice.

For reliable answers, use official and current sources. Review every output before relying on it.

## API

- `POST /api/chat` — `{ "message": "...", "history": [] }`
- `POST /api/chat` — optionally include multipart `file` for one-question context
- `GET /api/health` — Ollama connectivity and model configuration
