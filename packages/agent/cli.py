from __future__ import annotations
import os
import uuid
import time
from rich.console import Console
from rich.panel import Panel

from .graph import ImagingOpsGraph
from ..rag.kb_loader import load_markdown_dir
from ..rag.bm25 import build_bm25
from ..rag.vectorstore import ChromaStore

console = Console()

def build_indexes(kb_dir: str, chroma_dir: str):
    docs = load_markdown_dir(kb_dir)
    tuples = [(d.doc_id, d.title, d.path, d.text) for d in docs]
    bm25 = build_bm25(tuples)

    chroma = ChromaStore(persist_dir=chroma_dir)  # collection_name 已在 vectorstore.py 默认 kb_docs
    chroma.upsert(
        ids=[d.doc_id for d in docs],
        texts=[d.text for d in docs],
        metas=[{"title": d.title, "path": d.path, "modality": d.modality} for d in docs],
    )
    return bm25, chroma

def new_state(session_id: str) -> dict:
    # 用 dict 作为 LangGraph state（更兼容）
    return {
        "session_id": session_id,
        "user_input": "",
        "turns": [],
        "slots": {
            "modality": None,
            "device_model": None,
            "software_version": None,
            "protocol_or_sequence": None,
            "symptom": None,
            "error_code": None,
            "when": None,
            "actions_taken": [],
            "environment": None,
        },
        "retrieved": [],
        "need_clarify": False,
        "clarify_questions": [],
        "risk_level": "low",
        "require_human_confirm": False,
        "retry_count": 0,
        "branch": "",
        "final_answer": "",
        "disclaimer": "",
        "structured_suggestion": {},
        "awaiting_clarification": False,
    }

def main():
    kb_dir = os.path.join("data", "kb")
    chroma_dir = os.path.join("data", "chroma")
    bm25, chroma = build_indexes(kb_dir, chroma_dir)

    session_id = str(uuid.uuid4())[:8]
    graph = ImagingOpsGraph(bm25, chroma)

    console.print(Panel.fit(f"Imaging Ops Copilot (session={session_id})\n输入 /exit 退出", title="CLI"))

    state = new_state(session_id)

    while True:
        user = console.input("\n[bold cyan]You[/bold cyan]> ").strip()
        if user in ("/exit", "exit", "quit"):
            break

        state["user_input"] = user
        state["turn_id"] = str(int(time.time() * 1000))  # 每轮唯一
        state["_trace_events"] = []
        state["_trace_path"] = []

        state = graph.app.invoke(state)
        trace_fp = graph.tracer.flush_turn(state)


        console.print(Panel(state.get("final_answer", ""), title="Copilot"))
        disc = state.get("disclaimer")
        if disc:
            console.print(Panel(disc, title="Safety/Compliance", style="yellow"))

if __name__ == "__main__":
    main()
