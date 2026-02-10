from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple
from rank_bm25 import BM25Okapi
import re

TOKEN = re.compile(r"[A-Za-z0-9]+|[\u4e00-\u9fff]")

def tokenize(text: str) -> List[str]:
    return TOKEN.findall(text.lower())

@dataclass
class BM25Index:
    docs: List[str]
    doc_ids: List[str]
    titles: List[str]
    paths: List[str]
    bm25: BM25Okapi

def build_bm25(docs: List[Tuple[str, str, str, str]]) -> BM25Index:
    # (doc_id, title, path, text)
    corpus = [tokenize(t) for _, _, _, t in docs]
    bm25 = BM25Okapi(corpus)
    return BM25Index(
        docs=[t for _, _, _, t in docs],
        doc_ids=[i for i, _, _, _ in docs],
        titles=[ti for _, ti, _, _ in docs],
        paths=[p for _, _, p, _ in docs],
        bm25=bm25,
    )

def search_bm25(index: BM25Index, query: str, k: int = 5) -> List[Tuple[int, float]]:
    scores = index.bm25.get_scores(tokenize(query))
    ranked = sorted(list(enumerate(scores)), key=lambda x: x[1], reverse=True)[:k]
    return ranked
