from typing import List, Dict, Any, Optional, Tuple
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import Qdrant as LCQdrant
from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from .config import EMBEDDING_MODEL, EMBEDDINGS_API_KEY, EMBEDDINGS_BASE_URL, QDRANT_URL, COLLECTION_NAME

def embeddings():
    return OpenAIEmbeddings(
        model=EMBEDDING_MODEL,
        api_key=EMBEDDINGS_API_KEY,
        base_url=EMBEDDINGS_BASE_URL,
    )

def qdrant_client():
    return QdrantClient(url=QDRANT_URL, prefer_grpc=False)

def vectorstore():
    return LCQdrant(
        client=qdrant_client(),
        collection_name=COLLECTION_NAME,
        embeddings=embeddings(),
    )

def _embedding_dimension() -> int:
    # Known dimensions for common OpenAI-compatible models
    known = {
        "text-embedding-3-large": 3072,
        "text-embedding-3-small": 1536,
        "text-embedding-ada-002": 1536,
    }
    if EMBEDDING_MODEL in known:
        return known[EMBEDDING_MODEL]
    # Fallback: probe one embedding
    try:
        vec = embeddings().embed_query("dimension probe")
        return len(vec)
    except Exception:
        return 1536

def ensure_collection():
    client = qdrant_client()
    dim = _embedding_dimension()
    try:
        info = client.get_collection(COLLECTION_NAME)
        # If exists but wrong size, recreate
        current = getattr(getattr(info, "vectors_count", None), "value", None)
        # The API shape may vary; safest check: attempt to create with same name will error; we keep existing
        return
    except Exception:
        pass
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=qm.VectorParams(size=dim, distance=qm.Distance.COSINE),
    )

def split_text(text: str) -> List[str]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    return splitter.split_text(text)

def index_meeting(meeting_id: int, text: str, payload_base: Dict[str, Any]):
    texts = split_text(text)
    metas = []
    for i, _ in enumerate(texts):
        md = dict(payload_base)
        md.update({"meeting_id": meeting_id, "chunk_index": i})
        metas.append(md)
    vs = vectorstore()
    vs.add_texts(texts=texts, metadatas=metas)

def delete_meeting(meeting_id: int):
    client = qdrant_client()
    client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=qm.FilterSelector(
            filter=qm.Filter(
                must=[qm.FieldCondition(key="meeting_id", match=qm.MatchValue(value=meeting_id))]
            )
        ),
    )

def update_meeting_payload(meeting_id: int, new_payload: Dict[str, Any]):
    client = qdrant_client()
    client.set_payload(
        collection_name=COLLECTION_NAME,
        payload=new_payload,
        points=qm.FilterSelector(
            filter=qm.Filter(
                must=[qm.FieldCondition(key="meeting_id", match=qm.MatchValue(value=meeting_id))]
            )
        ),
    )

def retrieve(query: str, k: int = 8, meeting_id: Optional[int] = None) -> List[Tuple[Any, float]]:
    vs = vectorstore()
    q_filter = None
    if meeting_id is not None:
        q_filter = qm.Filter(must=[qm.FieldCondition(key="meeting_id", match=qm.MatchValue(value=meeting_id))])
    return vs.similarity_search_with_score(query, k=k, filter=q_filter)

from langchain_openai import ChatOpenAI
from .config import CHAT_MODEL, CHAT_API_KEY as KEY, CHAT_BASE_URL as BASE

def answer_with_context(
    question: str,
    docs_with_scores: List[Tuple[Any, float]],
    language_hint: Optional[str] = None,
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    context_blocks = []
    citations = []
    for doc, score in docs_with_scores:
        md = doc.metadata or {}
        title = md.get("title") or "Untitled"
        date = md.get("date") or "n/a"
        idx = md.get("chunk_index")
        context_blocks.append(f"[{title} | {date} | chunk {idx}] {doc.page_content}")
        citations.append({"title": title, "date": date, "chunk_index": idx})
    context_str = "\n\n".join(context_blocks[:8])

    sys = (
        "You are a precise Meeting QA assistant. "
        "Use ONLY the provided Context to answer; do not use outside knowledge. "
        "If the Context is insufficient to answer, reply exactly: 'I cannot find this in the meeting notes.' "
        "Keep answers concise. Prefer short sentences or bullet points. "
        "After each factual sentence or bullet, append an inline citation using the block header format [title | date | chunk N]. "
        "Never fabricate or guess citations; include only blocks that support the claim."
    )
    if language_hint and language_hint.startswith("vi"):
        sys += " Answer in Vietnamese."
    else:
        sys += " Answer in English."

    # Build message list with optional history (kept only for current session)
    messages: List[Tuple[str, str]] = [("system", sys)]
    if history:
        # Trim to last few turns to keep prompt small
        for h in history[-6:]:
            role = h.get("role", "user")
            content = h.get("content", "")
            if role not in ("user", "assistant"):
                role = "user"
            messages.append((role, content))
    user = (
        f"Question:\n{question}\n\nContext:\n{context_str}\n\n"
        "Instructions: Provide a concise answer and include citations like [title | date | chunk N]."
    )
    messages.append(("user", user))

    llm = ChatOpenAI(model=CHAT_MODEL, api_key=KEY, base_url=BASE, temperature=0.2)
    msg = llm.invoke(messages)
    return {"answer": msg.content.strip(), "citations": citations}
