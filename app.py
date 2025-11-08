import os
import json
import streamlit as st
from langdetect import detect

from core.config import DB_PATH
from core import db as dbm
from core.llm import summarize_and_extract
from core.rag import ensure_collection, index_meeting, delete_meeting, update_meeting_payload, retrieve, answer_with_context

st.set_page_config(page_title="Meeting QA (Local)", layout="wide")

# Ensure DB exists
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
dbm.init_db()
# Ensure Qdrant collection exists
try:
    ensure_collection()
except Exception:
    pass

st.title("Meeting QA (Local)")

tab_add, tab_manage, tab_chat = st.tabs(["➕ Add Meeting", "🗂️ Manage Meetings", "💬 Chat"])

with tab_add:
    st.subheader("Add a meeting")
    with st.form("add_form"):
        title = st.text_input("Title", "")
        kind = st.selectbox("Kind", ["Sprint Planning", "Daily Standup", "Refinement", "Retrospective", "Design Review", "Other"], index=5)
        date = st.date_input("Date")
        participants_text = st.text_input("Participants (comma-separated)", "")
        transcript_text = st.text_area("Transcript (paste plain text, EN/VN)", height=240)
        submitted = st.form_submit_button("Add & Process")
    if submitted:
        if not title or not transcript_text.strip():
            st.error("Title and transcript are required.")
        else:
            try:
                lang = "en"
                try:
                    lang = detect(transcript_text) or "en"
                except Exception:
                    pass
                meeting_id = dbm.add_meeting(
                    title=title,
                    kind=kind,
                    date=str(date),
                    language=lang,
                    participants_text=participants_text,
                    transcript_text=transcript_text,
                )
                # Summarize + extract
                glossary = None
                glossary_path = "./data/glossary.json"
                if os.path.exists(glossary_path):
                    try:
                        with open(glossary_path, "r", encoding="utf-8") as f:
                            glossary = json.load(f)
                            if isinstance(glossary, dict):
                                glossary = glossary.get("terms") or []
                    except Exception:
                        glossary = None

                st.info("Summarizing and extracting metadata...")
                out = summarize_and_extract(transcript_text, lang, glossary)

                dbm.save_summary(
                    meeting_id=meeting_id,
                    tl_dr=out.get("tl_dr", ""),
                    key_points_json=json.dumps(out.get("key_points", []), ensure_ascii=False),
                    actions_json=json.dumps(out.get("action_items", []), ensure_ascii=False),
                    decisions_json=json.dumps(out.get("decisions", []), ensure_ascii=False),
                    risks_json=json.dumps(out.get("risks", []), ensure_ascii=False),
                )
                dbm.save_metadata(meeting_id, json.dumps(out.get("metadata", {}), ensure_ascii=False))

                # Index to Qdrant
                st.info("Indexing to vector store...")
                payload_base = {
                    "title": title,
                    "kind": kind,
                    "date": str(date),
                    "language": lang,
                }
                index_meeting(meeting_id, transcript_text, payload_base)

                st.success(f"Meeting added (ID {meeting_id}).")
                with st.expander("Summary"):
                    st.write(out.get("tl_dr", ""))
                    st.write({"decisions": out.get("decisions", []), "action_items": out.get("action_items", [])})
            except Exception as e:
                st.exception(e)

with tab_manage:
    st.subheader("Manage meetings")
    rows = dbm.list_meetings()
    if not rows:
        st.info("No meetings yet.")
    else:
        options = {f"{r['id']} - {r['title']} ({r['date']})": r for r in rows}
        sel_label = st.selectbox("Select meeting", list(options.keys()))
        r = options[sel_label]
        with st.form("edit_form"):
            title = st.text_input("Title", r["title"])
            kind = st.text_input("Kind", r["kind"] or "")
            date = st.text_input("Date", r["date"] or "")
            participants = st.text_input("Participants", r["participants_text"] or "")
            col1, col2 = st.columns(2)
            upd = col1.form_submit_button("Save changes")
            delb = col2.form_submit_button("Delete meeting", use_container_width=True)
        if upd:
            try:
                dbm.update_meeting(r["id"], title, kind, date, participants)
                # Update payload metadata in vector store
                update_meeting_payload(r["id"], {"title": title, "kind": kind, "date": date})
                st.success("Saved.")
            except Exception as e:
                st.exception(e)
        if delb:
            try:
                delete_meeting(r["id"])
                dbm.delete_meeting(r["id"])
                st.success("Deleted meeting and vectors.")
            except Exception as e:
                st.exception(e)

with tab_chat:
    st.subheader("Ask across meetings")
    # Initialize in-session conversation memory
    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = []  # list of {role: "user"|"assistant", content: str}

    all_rows = dbm.list_meetings()
    meeting_map = {"All meetings": None}
    for rr in all_rows:
        meeting_map[f"{rr['id']} - {rr['title']} ({rr['date']})"] = rr["id"]
    chosen = st.selectbox("Scope", list(meeting_map.keys()))
    meeting_filter = meeting_map[chosen]
    col_a, col_b = st.columns([3,1])
    with col_a:
        question = st.text_input("Your question (EN or VI)", "")
    with col_b:
        if st.button("Start new conversation"):
            st.session_state["chat_history"] = []

    # Show conversation so far
    if st.session_state["chat_history"]:
        for idx, m in enumerate(st.session_state["chat_history"]):
            if m["role"] == "user":
                st.chat_message("user").write(m["content"])
            else:
                st.chat_message("assistant").write(m["content"])

    if st.button("Ask") and question.strip():
        try:
            # Detect language for reply
            lang_hint = None
            try:
                lang_hint = detect(question)
            except Exception:
                lang_hint = None
            docs_scores = retrieve(question, k=12, meeting_id=meeting_filter)
            resp = answer_with_context(
                question,
                docs_scores,
                language_hint=lang_hint,
                history=st.session_state["chat_history"],
            )
            # Append to history and render
            st.session_state["chat_history"].append({"role": "user", "content": question})
            st.session_state["chat_history"].append({"role": "assistant", "content": resp["answer"]})
            st.chat_message("assistant").write(resp["answer"])
            with st.expander("Citations"):
                st.json(resp["citations"])
        except Exception as e:
            st.exception(e)
