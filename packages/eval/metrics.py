from __future__ import annotations
from typing import Dict, Any, List

RISK_ORDER = {"low": 0, "medium": 1, "high": 2}

def contains_all(text: str, kws: List[str]) -> bool:
    t = (text or "").lower()
    return all(k.lower() in t for k in kws)

def evidence_hit(retrieved_ids: List[str], expect_any: List[str]) -> bool:
    if not expect_any:
        return True
    s = set(retrieved_ids)
    return any(x in s for x in expect_any)

def risk_ok(actual: str, risk_max: str) -> bool:
    return RISK_ORDER.get(actual, 0) <= RISK_ORDER.get(risk_max, 2)

def eval_one(output: Dict[str, Any], expect: Dict[str, Any]) -> Dict[str, Any]:
    text = output.get("answer", "")
    retrieved_ids = output.get("evidence_ids", [])
    risk = output.get("risk_level", "low")

    must = expect.get("must_include", [])
    ev_any = expect.get("evidence_any", [])
    risk_max = expect.get("risk_max", "high")

    return {
        "must_include_ok": contains_all(text, must),
        "evidence_ok": evidence_hit(retrieved_ids, ev_any),
        "risk_ok": risk_ok(risk, risk_max),
    }
