# Project Workflow

This document describes how to work with the local MVP: development, feature flows, demo steps, and how to extend.

## 1) Development Workflow
- Setup (first time)
  - `cp .env.example .env` and set keys.
  - `docker compose up -d` to start Qdrant (http://localhost:6333/readyz → OK).
  - `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`.
  - `streamlit run app.py`.
- Configuration
  - Use `OPENAI_*` vars or separate keys: `CHAT_API_KEY/BASE_URL` and `EMBEDDINGS_API_KEY/BASE_URL`.
  - Models via `CHAT_MODEL`, `EMBEDDING_MODEL`.
- Code layout
  - `core/` contains logic (config, db, llm, rag). UI wiring is in `app.py`.
- Common tasks
  - Update prompts or model names in `core/llm.py` and `core/rag.py`.
  - Adjust chunk sizes in `core/rag.py`.
  - Update schema or add tables in `core/db.py`.

## 2) Feature Workflows

### Add Meeting (Ingestion + Index)
- Open "Add Meeting" tab.
- Fill title/kind/date/participants and paste transcript (EN/VN).
- On submit:
  - Detect language → save meeting → summarize + extract metadata → save summary/metadata → chunk + embed → upsert to Qdrant.
- Outcome: The meeting appears in Manage; content available for Chat.

### Manage Meetings (Edit/Delete)
- Edit title/kind/date/participants.
  - DB updates and Qdrant payload is updated via `set_payload`.
  - No re-embedding needed for metadata-only changes.
- Delete
  - Purges vectors and DB rows for that meeting.

### Chat (RAG + Session Memory)
- Choose scope (All or single meeting).
- Ask a question (EN or VI). The app retrieves top matches and answers strictly from context with citations.
- Conversation memory
  - Kept only in current session via `st.session_state["chat_history"]`.
  - Click "Start new conversation" to clear history.

## 3) Operations
- Changing providers/keys
  - Set `CHAT_API_KEY/BASE_URL` and `EMBEDDINGS_API_KEY/BASE_URL` as needed. Restart app.
- Changing models
  - Update `CHAT_MODEL` / `EMBEDDING_MODEL` and restart.
- Re-index a meeting
  - If transcript changes significantly, delete the meeting then re-add (MVP approach).
  - For metadata-only changes, the app already updates vector payloads.

## 4) Demo Workflow (Checklist)
- Before demo
  - `.env` set with valid keys.
  - `docker compose up -d` (Qdrant healthy).
  - `streamlit run app.py` running.
  - Optional: `data/glossary.json` contains team terms.
  - Seed a short sample meeting to show end-to-end quickly.
- During demo
  - Add a new meeting with a short transcript.
  - Show auto summary + metadata.
  - Edit metadata (e.g., change kind/date) and show it reflects in Manage.
  - Ask a few questions; point to citations.
  - Start a new conversation and ask follow-ups.

## 5) Extensibility (If has enough time)
- Multi-team
  - Add `team_id` columns to DB tables and include in Qdrant payload.
  - Filter retrieval by `team_id`.
- Storage & scale
  - Migrate SQLite → Postgres; keep schema shape similar.
  - Optionally swap Qdrant to a managed/clustered instance.
- Quality
  - Add BM25 hybrid search (FTS5 for SQLite or move to Postgres) and a reranker.
  - Capture evaluation sets for retrieval/summarization.
- Operations
  - Introduce background workers for long transcripts and reindexing.
  - Add auth, RBAC, rate limits, and telemetry.
