from __future__ import annotations
import os
import re
from dataclasses import dataclass
from typing import List, Dict, Any, Tuple

FRONT_MATTER = re.compile(r"^---\n(.*?)\n---\n", re.S)

@dataclass
class Doc:
    doc_id: str
    title: str
    modality: str
    path: str
    text: str
    meta: Dict[str, Any]

def parse_front_matter(md: str) -> Tuple[Dict[str, Any], str]:
    m = FRONT_MATTER.search(md)
    if not m:
        return {}, md
    raw = m.group(1)
    body = md[m.end():]
    meta = {}
    for line in raw.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, body

def load_markdown_dir(kb_dir: str) -> List[Doc]:
    docs: List[Doc] = []
    for root, _, files in os.walk(kb_dir):
        for fn in files:
            if not fn.endswith(".md"):
                continue
            path = os.path.join(root, fn)
            with open(path, "r", encoding="utf-8") as f:
                md = f.read()
            meta, body = parse_front_matter(md)
            doc_id = meta.get("id") or f"KB-{fn}"
            title = meta.get("title") or fn
            modality = meta.get("modality") or "UNK"
            docs.append(Doc(doc_id=doc_id, title=title, modality=modality, path=path, text=body, meta=meta))
    return docs
