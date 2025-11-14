import os
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL") or None

# Separate credentials (fallback to OPENAI_* if not set)
CHAT_API_KEY = os.getenv("CHAT_API_KEY") or OPENAI_API_KEY
CHAT_BASE_URL = os.getenv("CHAT_BASE_URL") or OPENAI_BASE_URL
EMBEDDINGS_API_KEY = os.getenv("EMBEDDINGS_API_KEY") or OPENAI_API_KEY
EMBEDDINGS_BASE_URL = os.getenv("EMBEDDINGS_BASE_URL") or OPENAI_BASE_URL

CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-4o-mini")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
DB_PATH = os.getenv("DB_PATH", "./data/app.db")

COLLECTION_NAME = "meeting_chunks"
