import json
from typing import Dict, Any, Optional, List, Literal

from langchain_openai import ChatOpenAI
from .config import CHAT_API_KEY, CHAT_BASE_URL, CHAT_MODEL
from pydantic import BaseModel, Field

class ActionItem(BaseModel):
    owner: Optional[str] = None
    task: str
    due_date: Optional[str] = None

class Metadata(BaseModel):
    kind: Optional[Literal[
        "Sprint Planning",
        "Daily Standup",
        "Refinement",
        "Retrospective",
        "Design Review",
        "Technical Discuss",
        "Other",
    ]] = None
    date: Optional[str] = None
    participants: List[str] = Field(default_factory=list)
    topics: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)

class SummaryOutput(BaseModel):
    tl_dr: str = ""
    key_points: List[str] = Field(default_factory=list)
    decisions: List[str] = Field(default_factory=list)
    action_items: List[ActionItem] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    metadata: Metadata = Field(default_factory=Metadata)

def chat_llm():
    return ChatOpenAI(
        model=CHAT_MODEL,
        api_key=CHAT_API_KEY,
        base_url=CHAT_BASE_URL,
        temperature=0.2,
    )

def summarize_and_extract(transcript: str, language: str, glossary: Optional[List[str]] = None) -> Dict[str, Any]:
    allowed_kinds = [
        "Sprint Planning",
        "Daily Standup",
        "Refinement",
        "Retrospective",
        "Design Review",
        "Technical Discuss",
        "Other",
    ]
    sys = (
        "You are a precise meeting assistant for software development teams. "
        "Summarize the transcript and extract structured fields using the provided schema. "
        "Constraints: "
        "- metadata.kind MUST be one of: " + ", ".join(allowed_kinds) + ". If unknown, use 'Other'. "
        "- metadata.date MUST include a 4-digit year (YYYY). If a time is present, include it in 24h as 'YYYY-MM-DD HH:MM'. "
        "- participants should be simple display names. "
        "- Keep outputs concise; omit duplication. "
        f"Answer in {('Vietnamese' if language.startswith('vi') else 'English')}."
    )
    if glossary:
        sys += " Use these team glossary terms verbatim if relevant: " + ", ".join(glossary[:50])
    user = f"Transcript:\n{transcript}\n"

    try:
        llm = chat_llm().with_structured_output(SummaryOutput)
        result = llm.invoke([("system", sys), ("user", user)])
        if hasattr(result, "model_dump"):
            return result.model_dump()
        if isinstance(result, dict):
            return result
        # Fallback: try to parse if it's a text
        text = str(result).strip()
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            text = text[start : end + 1]
        return json.loads(text)
    except Exception:
        return {
            "tl_dr": "",
            "key_points": [],
            "decisions": [],
            "action_items": [],
            "risks": [],
            "metadata": {"kind": None, "date": None, "participants": [], "topics": [], "tags": []},
        }
