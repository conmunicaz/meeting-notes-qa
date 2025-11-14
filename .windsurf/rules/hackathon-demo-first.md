---
trigger: always_on
---

# Project Rules

This document defines the rules for building and demoing the local MVP of Meeting QA.

## Scope and Non‑Goals (Hackathon)
- In scope: Add Meeting, Manage Meetings (edit metadata/delete), Chatbot QA (EN/VN), session‑only chat memory.
- Non‑goals (for now): auth/multi‑tenant, background queues, observability, privacy compliance, cost controls.
- Design should remain extensible to add these later.

## Tech and Versions
- Python 3.11+
- Streamlit UI, LangChain for LLM/RAG.
- SQLite for system‑of‑record.
- Qdrant (Docker) for vectors.
- OpenAI‑compatible APIs (OpenAI/OpenRouter).

## Configuration Rules
- All secrets via `.env`. Do not hardcode keys.
- Separate keys optionally supported:
  - CHAT_API_KEY / CHAT_BASE_URL
  - EMBEDDINGS_API_KEY / EMBEDDINGS_BASE_URL
  - Fallback to OPENAI_API_KEY / OPENAI_BASE_URL if unset.
- Models: `CHAT_MODEL=gpt-4o-mini` and `EMBEDDING_MODEL=text-embedding-3-large` by default.

## Data and Indexing Rules
- SQLite tables are the system of record; vectors are a derived index.
- Chunking: 1000 chars, 200 overlap (adjustable).
- Embedding: multilingual (EN/VN) model.
- Qdrant collection name: `meeting_chunks` (auto‑created).
- On meeting delete: purge transcript, summary, metadata, and all vectors for that meeting.

## Chat and Memory Rules
- Chat is retrieval‑augmented:
  - Retrieve top‑k from Qdrant; answer strictly from context; always cite.
- Memory is session‑only:
  - Use Streamlit `st.session_state["chat_history"]`.
  - Not persisted; “Start new conversation” clears history.
  - Language of answer follows user input language when possible.

## Prompting Rules
- Summarization returns strict JSON with: tl_dr, key_points[], decisions[], action_items[{owner, task, due_date}], risks[], metadata{kind,date,participants[],topics[],tags[]}.
- If `data/glossary.json` exists, include terms in system prompt and prefer exact wording.
- Chat prompt must instruct: “Only answer from provided context and cite.”

## Coding Rules
- Keep functions small, typed where practical.
- Avoid long synchronous operations in UI when texts are huge; acceptable for MVP.
- Handle API errors gracefully in UI (show `st.exception`).
- Prefer pure functions in `core/` and thin UI wiring in `app.py`.

## Extensibility Rules (Post‑Hackathon)
- Introduce `team_id` columns to tables and payloads for multi‑tenant.
- Migrate SQLite → Postgres; keep schema shapes consistent.
- Add background queue for indexing and reindexing.
- Add FTS hybrid search and a reranker.
- Add auth, RBAC, audit logging, rate limits, and telemetry.ß