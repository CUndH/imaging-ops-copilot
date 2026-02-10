from __future__ import annotations
from typing import List, Dict, Any
from .bm25 import BM25Index, search_bm25
from .vectorstore import ChromaStore
from ..agent.state import Evidence

def fuse_scores(bm25_pairs, vec_ids, vec_scores, alpha: float = 0.5):
    # normalize bm25 into [0,1] roughly by max
    if bm25_pairs:
        max_b = max(s for _, s in bm25_pairs) or 1.0
    else:
        max_b = 1.0

    bm25_map = {idx: (s / max_b) for idx, s in bm25_pairs}
    vec_map = {doc_id: s for doc_id, s in zip(vec_ids, vec_scores)}

    # output as dict doc_id -> score
    out: Dict[str, float] = {}
    # bm25 uses integer doc index; we will map later in caller
    return bm25_map, vec_map, alpha

def hybrid_retrieve(
    query: str,
    bm25_index: BM25Index,
    chroma: ChromaStore,
    k: int = 5,
    alpha: float = 0.5,
) -> List[Evidence]:
    bm25_top = search_bm25(bm25_index, query, k=k * 2)
    vec_ids, vec_metas, vec_scores, vec_docs = chroma.query(query, k=k * 2)

    bm25_map, vec_map, a = fuse_scores(bm25_top, vec_ids, vec_scores, alpha=alpha)

    # collect candidates from both
    candidates: Dict[str, Dict[str, Any]] = {}

    # bm25 candidates
    for doc_idx, bscore in bm25_top:
        doc_id = bm25_index.doc_ids[doc_idx]
        candidates.setdefault(doc_id, {})
        candidates[doc_id]["bm25"] = float(bscore)
        candidates[doc_id]["title"] = bm25_index.titles[doc_idx]
        candidates[doc_id]["path"] = bm25_index.paths[doc_idx]
        candidates[doc_id]["text"] = bm25_index.docs[doc_idx]

    # vector candidates
    for doc_id, meta, vscore, doc in zip(vec_ids, vec_metas, vec_scores, vec_docs):
        candidates.setdefault(doc_id, {})
        candidates[doc_id]["vec"] = float(vscore)
        candidates[doc_id]["title"] = meta.get("title", candidates[doc_id].get("title", doc_id))
        candidates[doc_id]["path"] = meta.get("path", candidates[doc_id].get("path", ""))
        candidates[doc_id]["text"] = doc

    # fuse
    fused: List[Evidence] = []
    # normalize bm25 on the fly
    max_b = max((c.get("bm25", 0.0) for c in candidates.values()), default=1.0) or 1.0
    for doc_id, c in candidates.items():
        b = (c.get("bm25", 0.0) / max_b)
        v = c.get("vec", 0.0)
        score = a * v + (1.0 - a) * b
        snippet = (c.get("text", "")[:450]).strip().replace("\n", " ")
        fused.append(Evidence(id=doc_id, title=c.get("title", doc_id), source_path=c.get("path", ""), snippet=snippet, score=float(score)))

    fused.sort(key=lambda e: e.score, reverse=True)
    return fused[:k]
