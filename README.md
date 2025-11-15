# Meeting QA (Hackathon MVP)

Local demo app to ingest meeting transcripts (EN/VN), auto-summarize + extract metadata, index to Qdrant, and chat with RAG.

## Stack
- Streamlit UI
- Python + LangChain
- SQLite (system-of-record)
- Qdrant (vector DB via Docker)
- OpenAI-compatible API (OpenAI or OpenRouter)

## Quick Start

1. Prereqs: Docker, Python 3.11+, an API key.
2. Copy env:
   ```bash
   cp .env.example .env
   # set OPENAI_API_KEY, optionally OPENAI_BASE_URL for OpenRouter
   ```
3. Start Qdrant:
   ```bash
   docker compose up -d
   curl http://localhost:6333/readyz  # should return OK
   ```
4. Install deps:
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
5. Run app:
   ```bash
   streamlit run app.py
   ```

## Usage
- Add Meeting tab: paste transcript, click "Process" to preview Meeting Notes (non-editable), then review/edit Title/Kind/Date/Time (optional)/Participants and click "Add" to save.
- Manage Meetings: edit metadata (title/kind/date/participants), delete meeting (also purges vectors).
- Chat: ask questions across all meetings or scope to one. Answers show citations.

## Models
- Default: CHAT_MODEL=gpt-4o-mini, EMBEDDING_MODEL=text-embedding-3-small.
- For OpenRouter, set `OPENAI_BASE_URL=https://api.openrouter.ai/v1` and `OPENAI_API_KEY` accordingly.

### Separate API keys for chat vs embeddings
You can use different providers/keys for chat and embeddings by setting:

```
# falls back to OPENAI_* if unset
CHAT_API_KEY=...
CHAT_BASE_URL=...
EMBEDDINGS_API_KEY=...
EMBEDDINGS_BASE_URL=...
```
Examples:
- Chat on OpenAI, embeddings on OpenRouter:
  - `CHAT_API_KEY=sk-openai...`, `CHAT_BASE_URL=` (empty)
  - `EMBEDDINGS_API_KEY=sk-openrouter...`, `EMBEDDINGS_BASE_URL=https://api.openrouter.ai/v1`
- Chat on OpenRouter, embeddings on OpenAI:
  - `CHAT_API_KEY=sk-openrouter...`, `CHAT_BASE_URL=https://api.openrouter.ai/v1`
  - `EMBEDDINGS_API_KEY=sk-openai...`, `EMBEDDINGS_BASE_URL=` (empty)

## Glossary (optional)
- Put `data/glossary.json` with shape:
  ```json
  { "terms": ["Sprint", "Jira", "Tech debt"] }
  ```
- The summarizer will try to use these terms verbatim.

## Extensibility
- Add `team_id` columns later for multi-team.
- Migrate SQLite → Postgres; swap vector store if needed.
- Add FTS/reranker, queues, observability post-hackathon.

## Troubleshooting
- If vector search fails, ensure Qdrant is running and reachable at `http://localhost:6333`.
- If LLM calls fail, verify API key and base URL.
