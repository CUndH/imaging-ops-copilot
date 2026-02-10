from __future__ import annotations
from typing import Dict, Any, List
import json

def render_report(results: List[Dict[str, Any]]) -> str:
    total = len(results)
    fail = [r for r in results if not r["pass"]]
    lines = [
        "# Eval Report",
        f"- total: {total}",
        f"- pass: {total - len(fail)}",
        f"- fail: {len(fail)}",
        "",
        "## Failing cases",
    ]
    if not fail:
        lines.append("- None ✅")
        return "\n".join(lines)

    for r in fail:
        lines += [
            f"### {r['id']}",
            f"- input: {r['input']}",
            f"- risk: {r['risk_level']}",
            f"- checks: {json.dumps(r['checks'], ensure_ascii=False)}",
            f"- trace: {r.get('trace_path', '(missing)')}",
            "",
        ]
    return "\n".join(lines)
