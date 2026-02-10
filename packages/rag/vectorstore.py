from __future__ import annotations

import os
import re
from typing import List, Dict, Any, Tuple

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer


def sanitize_collection_name(name: str) -> str:
    """
    Make a Chroma-safe collection name.
    - 3-63 chars
    - starts/ends with alnum
    - only [A-Za-z0-9_-]
    """
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", name)
    name = name.strip("_-")
    if len(name) < 3:
        name = (name + "_kb")[:3] if len(name) < 3 else name
    if len(name) > 63:
        name = name[:63]
    # ensure start/end alnum
    if not re.match(r"^[A-Za-z0-9]", name):
        name = "k" + name
    if not re.search(r"[A-Za-z0-9]$", name):
        name = name + "1"
    if len(name) < 3:
        name = "kb_docs"
    return name


class ChromaStore:
    def __init__(self, persist_dir: str, collection_name: str = "kb_docs"):
        # 强制禁用 chroma telemetry（避免 opentelemetry 版本不兼容）
        os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
        os.environ.setdefault("CHROMA_TELEMETRY", "False")
        os.environ.setdefault("OTEL_SDK_DISABLED", "true")

        safe_name = sanitize_collection_name(collection_name)

        self.client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True,  # 方便本地重建
            ),
        )
        self.col = self.client.get_or_create_collection(safe_name)
        self.model = SentenceTransformer("all-MiniLM-L6-v2")

    def upsert(self, ids: List[str], texts: List[str], metas: List[Dict[str, Any]]):
        embs = self.model.encode(texts, normalize_embeddings=True).tolist()
        self.col.upsert(ids=ids, documents=texts, metadatas=metas, embeddings=embs)

    def query(self, q: str, k: int = 5) -> Tuple[List[str], List[Dict[str, Any]], List[float], List[str]]:
        q_emb = self.model.encode([q], normalize_embeddings=True).tolist()[0]
        res = self.col.query(query_embeddings=[q_emb], n_results=k, include=["documents", "metadatas", "distances"])
        ids = res["ids"][0]
        metas = res["metadatas"][0]
        docs = res["documents"][0]
        dists = res["distances"][0]
        scores = [float(1.0 - d) for d in dists]
        return ids, metas, scores, docs
