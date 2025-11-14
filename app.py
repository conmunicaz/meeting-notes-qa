import os
import json
import streamlit as st
from langdetect import detect
from datetime import datetime, date as dt_date, time as dt_time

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
    with st.form("process_form"):
        transcript_text = st.text_area("Transcript (paste plain text, EN/VN)", height=240, value=st.session_state.get("add_transcript_text", ""))
        process = st.form_submit_button("Process")
    if process:
        if not transcript_text.strip():
            st.error("Transcript is required.")
        else:
            try:
                lang = "en"
                try:
                    lang = detect(transcript_text) or "en"
                except Exception:
                    pass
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
                # Summarize + extract
                st.info("Summarizing and extracting metadata...")
                out = summarize_and_extract(transcript_text, lang, glossary)
                st.session_state["add_transcript_text"] = transcript_text
                st.session_state["add_lang"] = lang
                st.session_state["add_out"] = out
                md = out.get("metadata", {}) if isinstance(out, dict) else {}
                # Suggest a title if possible from topics or TL;DR
                title_suggestion = st.session_state.get("add_title")
                if not title_suggestion:
                    topics = md.get("topics") if isinstance(md, dict) else None
                    if isinstance(topics, list) and topics:
                        title_suggestion = ", ".join([str(t) for t in topics[:3]])
                    else:
                        title_suggestion = (str(out.get("tl_dr", ""))[:80] if isinstance(out, dict) else "")
                st.session_state["add_title"] = title_suggestion or ""
                st.session_state["add_kind"] = md.get("kind") or ""
                st.session_state["add_date"] = md.get("date") or ""
                parts = md.get("participants") or []
                if isinstance(parts, list):
                    st.session_state["add_participants"] = ", ".join(parts)
                else:
                    st.session_state["add_participants"] = str(parts or "")
            except Exception as e:
                st.exception(e)
    if "add_out" in st.session_state:
        # Render uneditable Meeting Notes composed from LLM output
        out = st.session_state.get("add_out", {}) or {}
        try:
            tl = out.get("tl_dr") or ""
            kps = out.get("key_points") or []
            decs = out.get("decisions") or []
            acts = out.get("action_items") or []
            rks = out.get("risks") or []
        except Exception:
            tl, kps, decs, acts, rks = "", [], [], [], []
        md_lines = ["### Meeting Notes"]
        if tl:
            md_lines.append("**TL;DR**")
            md_lines.append(tl)
            md_lines.append("\n")
        if kps:
            md_lines.append("**Key Points**")
            for kp in kps:
                md_lines.append(f"- {kp}")
            md_lines.append("\n")
        if decs:
            md_lines.append("**Decisions**")
            for d in decs:
                md_lines.append(f"- {d}")
            md_lines.append("\n")
        if acts:
            md_lines.append("**Action Items**")
            for a in acts:
                if isinstance(a, dict):
                    owner = a.get("owner") or ""
                    task = a.get("task") or ""
                    due = a.get("due_date") or ""
                    prefix = f"[{owner}] " if owner else ""
                    suffix = f" (due: {due})" if due else ""
                    md_lines.append(f"- {prefix}{task}{suffix}")
                else:
                    md_lines.append(f"- {a}")
            md_lines.append("\n")
        if rks:
            md_lines.append("**Risks**")
            for r in rks:
                md_lines.append(f"- {r}")
            md_lines.append("\n")
        st.markdown("\n".join(md_lines))
        kinds = [
            "Sprint Planning",
            "Daily Standup",
            "Refinement",
            "Retrospective",
            "Design Review",
            "Technical Discuss",
            "Other",
        ]
        # Prepare default date/time from extracted metadata
        raw_date = st.session_state.get("add_date", "") or ""
        def_date = dt_date.today()
        def_time = dt_time(0, 0)
        try:
            if " " in raw_date:
                dt = datetime.strptime(raw_date, "%Y-%m-%d %H:%M")
                def_date = dt_date(dt.year, dt.month, dt.day)
                def_time = dt_time(dt.hour, dt.minute)
            elif raw_date:
                dt = datetime.strptime(raw_date, "%Y-%m-%d")
                def_date = dt_date(dt.year, dt.month, dt.day)
        except Exception:
            pass
        # Prepare default kind index
        default_kind = st.session_state.get("add_kind", "") or "Other"
        try:
            kind_index = kinds.index(default_kind) if default_kind in kinds else kinds.index("Other")
        except Exception:
            kind_index = len(kinds) - 1

        with st.form("confirm_form"):
            title = st.text_input("Title", st.session_state.get("add_title", ""))
            kind = st.selectbox("Kind", kinds, index=kind_index)
            date_val = st.date_input("Date", def_date)
            time_val = st.time_input("Time (optional)", def_time)
            participants_text = st.text_input("Participants (comma-separated)", st.session_state.get("add_participants", ""))
            add_submitted = st.form_submit_button("Add")
        if add_submitted:
            if not title or not st.session_state.get("add_transcript_text", "").strip():
                st.error("Title and transcript are required.")
            else:
                try:
                    dt_str = date_val.isoformat()
                    if isinstance(time_val, dt_time):
                        dt_str = f"{dt_str} {time_val.strftime('%H:%M')}"
                    meeting_id = dbm.add_meeting(
                        title=title,
                        kind=kind,
                        date=dt_str,
                        language=st.session_state.get("add_lang", "en"),
                        participants_text=participants_text,
                        transcript_text=st.session_state.get("add_transcript_text", ""),
                    )
                    out = st.session_state.get("add_out", {})
                    dbm.save_summary(
                        meeting_id=meeting_id,
                        tl_dr=out.get("tl_dr", ""),
                        key_points_json=json.dumps(out.get("key_points", []), ensure_ascii=False),
                        actions_json=json.dumps(out.get("action_items", []), ensure_ascii=False),
                        decisions_json=json.dumps(out.get("decisions", []), ensure_ascii=False),
                        risks_json=json.dumps(out.get("risks", []), ensure_ascii=False),
                    )
                    # Save combined metadata including summary fields as well
                    meta_only = out.get("metadata", {}) if isinstance(out, dict) else {}
                    combined_meta = {
                        **(meta_only if isinstance(meta_only, dict) else {}),
                        "tl_dr": out.get("tl_dr", ""),
                        "key_points": out.get("key_points", []),
                        "decisions": out.get("decisions", []),
                        "action_items": out.get("action_items", []),
                        "risks": out.get("risks", []),
                    }
                    dbm.save_metadata(meeting_id, json.dumps(combined_meta, ensure_ascii=False))
                    # Index to Qdrant
                    st.info("Indexing to vector store...")
                    payload_base = {
                        "title": title,
                        "kind": kind,
                        "date": dt_str,
                        "language": st.session_state.get("add_lang", "en"),
                    }
                    index_meeting(meeting_id, st.session_state.get("add_transcript_text", ""), payload_base)
                    st.success(f"Meeting added (ID {meeting_id}).")
                    with st.expander("Summary"):
                        st.write(out.get("tl_dr", ""))
                        st.write({"decisions": out.get("decisions", []), "action_items": out.get("action_items", [])})
                    st.session_state.pop("add_transcript_text", None)
                    st.session_state.pop("add_lang", None)
                    st.session_state.pop("add_out", None)
                    st.session_state.pop("add_title", None)
                    st.session_state.pop("add_kind", None)
                    st.session_state.pop("add_date", None)
                    st.session_state.pop("add_participants", None)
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
