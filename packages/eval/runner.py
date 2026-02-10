from __future__ import annotations
import uuid
import time
from typing import Dict, Any, List

from packages.eval.metrics import eval_one
from packages.eval.report import render_report


def run_eval(app, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    results = []

    for it in items:
        sid = str(uuid.uuid4())[:8]
        turn_id = str(int(time.time() * 1000))

        # 初始 dict-state（和 CLI new_state 同结构，最小必要字段即可）
        st: Dict[str, Any] = {
            "session_id": sid,
            "turn_id": turn_id,
            "user_input": it["input"],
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
            "_trace_events": [],
            "_trace_path": [],
        }

        st = app.app.invoke(st)
        trace_fp = app.tracer.flush_turn(st)

        # 取 evidence ids
        ev_ids = []
        for e in st.get("retrieved", [])[:10]:
            ev_ids.append(getattr(e, "id", None) or (e.get("id") if isinstance(e, dict) else None))
        ev_ids = [x for x in ev_ids if x]

        out = {
            "id": it["id"],
            "session_id": sid,
            "turn_id": turn_id,
            "trace_path": trace_fp,
            "input": it["input"],
            "answer": st.get("final_answer", ""),
            "risk_level": st.get("risk_level", "low"),
            "evidence_ids": ev_ids,
        }

        checks = eval_one(out, it.get("expect", {}))
        passed = all(checks.values())
        results.append({**out, "checks": checks, "pass": passed})

    summary = {
        "total": len(results),
        "pass": sum(1 for r in results if r["pass"]),
        "fail": sum(1 for r in results if not r["pass"]),
        "fail_ids": [r["id"] for r in results if not r["pass"]],
    }

    return {"summary": summary, "results": results, "report_md": render_report(results)}
