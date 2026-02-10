from __future__ import annotations
import os
import glob
import orjson

from packages.agent.cli import build_indexes
from packages.agent.graph import ImagingOpsGraph
from packages.eval.runner import run_eval


def load_jsonl(path: str):
    items = []
    with open(path, "rb") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            items.append(orjson.loads(line))
    return items


if __name__ == "__main__":
    bm25, chroma = build_indexes("data/kb", "data/chroma")
    app = ImagingOpsGraph(bm25, chroma)

    paths = sorted(glob.glob(os.path.join("data", "eval_sets", "*.jsonl")))
    if not paths:
        raise SystemExit("No eval sets found under data/eval_sets/*.jsonl")

    all_items = []
    for p in paths:
        all_items.extend(load_jsonl(p))

    out = run_eval(app, all_items)

    os.makedirs("data/eval_out", exist_ok=True)
    with open("data/eval_out/summary.json", "wb") as f:
        f.write(orjson.dumps(out["summary"], option=orjson.OPT_INDENT_2))
    with open("data/eval_out/report.md", "w", encoding="utf-8") as f:
        f.write(out["report_md"])

    print("Wrote data/eval_out/summary.json and data/eval_out/report.md")
    print(out["summary"])
