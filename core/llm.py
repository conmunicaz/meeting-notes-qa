import json
from typing import Dict, Any, Optional, List

from langchain_openai import ChatOpenAI
from .config import CHAT_API_KEY, CHAT_BASE_URL, CHAT_MODEL

def chat_llm():
    return ChatOpenAI(
        model=CHAT_MODEL,
        api_key=CHAT_API_KEY,
        base_url=CHAT_BASE_URL,
        temperature=0.2,
    )

def summarize_and_extract(transcript: str, language: str, glossary: Optional[List[str]] = None) -> Dict[str, Any]:
    sys = (
        "You are a concise meeting assistant for software development teams. "
        "Summarize and extract structured metadata. If dates or owners are missing, output nulls. "
        "Return ONLY a single JSON object exactly matching this schema:\n"
        "{\n"
        '  "tl_dr": "string",\n'
        '  "key_points": ["string", ...],\n'
        '  "decisions": ["string", ...],\n'
        '  "action_items": [{"owner": "string|null", "task": "string", "due_date": "string|null"}],\n'
        '  "risks": ["string", ...],\n'
        '  "metadata": {\n'
        '     "kind": "string|null",\n'
        '     "date": "string|null",\n'
        '     "participants": ["string", ...],\n'
        '     "topics": ["string", ...],\n'
        '     "tags": ["string", ...]\n'
        "  }\n"
        "}\n"
        f"Answer in {('Vietnamese' if language.startswith('vi') else 'English')}."
    )
    if glossary:
        sys += "\nTeam glossary (use exact terms if relevant): " + ", ".join(glossary[:50])
    user = f"Transcript:\n{transcript}\n"

    llm = chat_llm()
    msg = llm.invoke([("system", sys), ("user", user)])
    text = msg.content.strip()
    # Ensure we parse only JSON
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        text = text[start : end + 1]
    try:
        data = json.loads(text)
    except Exception:
        data = {
            "tl_dr": "",
            "key_points": [],
            "decisions": [],
            "action_items": [],
            "risks": [],
            "metadata": {"kind": None, "date": None, "participants": [], "topics": [], "tags": []},
        }
    return data
