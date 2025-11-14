# Project Memories

This document defines how information is remembered and used by the app and by the team.

## What we store (System of Record)
- Meetings (title, kind, date, language, participants_text)
- Transcripts (raw text)
- Summaries (tl_dr, key_points, action_items, decisions, risks)
- Metadata (JSON: kind, date, participants, topics, tags)

SQLite is the system of record. Vectors in Qdrant are a derived index that can be rebuilt.

## Vector Memory
- Content: transcript chunks (1000 chars, 200 overlap)
- Payload: meeting_id, title, kind, date, language, chunk_index
- Collection: `meeting_chunks` (auto-created with correct embedding dimension)
- Reindex triggers:
  - Transcript changes → re-chunk & re-embed affected meeting
  - Metadata-only edits → update Qdrant payload via set_payload
  - Delete meeting → purge all vectors and DB rows for that meeting

## Chat Session Memory (Ephemeral)
- Kept only for current Streamlit session using `st.session_state["chat_history"]`.
- Includes last few user/assistant turns to give conversational continuity.
- Cleared when clicking "Start new conversation" or on app reload.
- Not persisted in DB.

## Team Glossary Memory (Optional)
- File: `data/glossary.json`
- Shape: `{ "terms": ["Sprint", "Jira", ...] }`
- Usage: Injected into summarization system prompt to guide terminology.
- Update process: edit file and re-run summarization for future ingests; existing summaries are not auto-rewritten.

## Model/Provider Memories
- Chat: `CHAT_MODEL` (default: gpt-4o-mini), keys/base via `CHAT_API_KEY`, `CHAT_BASE_URL`.
- Embeddings: `EMBEDDING_MODEL` (default: text-embedding-3-large), keys/base via `EMBEDDINGS_API_KEY`, `EMBEDDINGS_BASE_URL`.
- Fallbacks: `OPENAI_API_KEY`, `OPENAI_BASE_URL`.

## Prompt Contracts (Summary Extraction)
- Output strict JSON with:
  - tl_dr (string)
  - key_points (string[])
  - decisions (string[])
  - action_items ({owner, task, due_date}[]; owner/due_date may be null)
  - risks (string[])
  - metadata {kind, date, participants[], topics[], tags[]}

## Future Memory Extensions
- Store embeddings version in DB to support bulk reindexing by version.
- Add speaker and timestamps as utterances to improve citations.
- Add hybrid text search (FTS) and reranker cache of top passages.
- Persist chat transcripts for audit (post-auth, opt-in), with tenant scoping.
