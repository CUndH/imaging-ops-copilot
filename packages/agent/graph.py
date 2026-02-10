from __future__ import annotations
from langgraph.graph import StateGraph, END

from .memory import extract_slots, missing_critical
from .safety import assess_risk, compliance_disclaimer
from ..rag.hybrid import hybrid_retrieve
from ..observability.tracer import Tracer
from .prompts import make_clarify_questions, draft_plan, build_structured_suggestion


class ImagingOpsGraph:
    def __init__(self, bm25_index, chroma, tracer: Tracer | None = None):
        self.bm25 = bm25_index
        self.chroma = chroma
        self.tracer = tracer or Tracer()

        g = StateGraph(dict)

        g.add_node("intake", self.tracer.node("intake")(self.intake))
        # g.add_node("clarify", self.tracer.node("clarify")(self.clarify))
        g.add_node("retrieve", self.tracer.node("retrieve")(self.retrieve))
        g.add_node("draft", self.tracer.node("draft")(self.draft))
        g.add_node("risk_1", self.tracer.node("risk_1")(self.risk_1))
        g.add_node("risk_2", self.tracer.node("risk_2")(self.risk_2))
        g.add_node("finalize", self.tracer.node("finalize")(self.finalize))

        g.set_entry_point("intake")

        g.add_conditional_edges("intake", self.route_after_intake, {
            "retrieve": "retrieve",
        })

        # g.add_edge("clarify", END)

        g.add_edge("retrieve", "draft")
        g.add_edge("draft", "risk_1")

        g.add_conditional_edges("risk_1", self.route_after_risk1, {
            "retry_retrieve": "retrieve",
            "risk_2": "risk_2",
            "finalize": "finalize",
        })

        g.add_edge("risk_2", "finalize")

        g.add_edge("finalize", END)

        self.app = g.compile()

    def intake(self, state: dict) -> dict:
        """
        入口节点：
        - 记录 user turn
        - 从本轮输入抽取/更新 slots（支持 KV、多轮累积）
        - 判断关键槽位是否缺失
          - 缺失：生成追问，标记 awaiting_clarification=True（本轮会走 clarify -> END）
          - 不缺失：进入检索/生成流程，awaiting_clarification=False
        """
        user_input = state.get("user_input", "") or ""
        state.setdefault("turns", []).append({"role": "user", "content": user_input})

        # 确保 slots 与默认字段存在
        slots = state.get("slots") or {}
        slots.setdefault("actions_taken", [])
        state["slots"] = slots

        # 抽取/更新 slots（支持 “设备型号: xxx” 这种 KV 输入）
        state["slots"] = extract_slots(user_input, state["slots"])

        # 缺失检查
        missing = missing_critical(state["slots"])
        state["need_clarify"] = len(missing) > 0

        if state["need_clarify"]:
            # 生成追问（可根据模态做特异追问）
            modality = state["slots"].get("modality")
            state["clarify_questions"] = make_clarify_questions(missing, modality)
            state["branch"] = "need_clarify"
            state["awaiting_clarification"] = True
        else:
            state["clarify_questions"] = []
            state["branch"] = "has_enough_info"
            state["awaiting_clarification"] = False

        return state


    def route_after_intake(self, state: dict) -> str:
        return "retrieve"

    def clarify(self, state: dict) -> dict:
        qs = "\n".join([f"{i+1}) {q}" for i, q in enumerate(state.get("clarify_questions", []))])
        state["final_answer"] = "为了更快定位问题，我需要补齐关键信息：\n" + qs
        state["disclaimer"] = compliance_disclaimer()
        state["awaiting_clarification"] = True
        return state

    def retrieve(self, state: dict) -> dict:
        slots = state["slots"]
        q = " ".join([
            state["user_input"],
            str(slots.get("modality") or ""),
            str(slots.get("symptom") or ""),
            str(slots.get("error_code") or ""),
            str(slots.get("protocol_or_sequence") or ""),
            str(slots.get("device_model") or ""),
        ])

        state["retrieved"] = hybrid_retrieve(q, self.bm25, self.chroma, k=5, alpha=0.55)
        return state

    def draft(self, state: dict) -> dict:
        slots = state["slots"]
        retrieved = state.get("retrieved", [])
        state["structured_suggestion"] = build_structured_suggestion(slots, retrieved)
        state["final_answer"] = draft_plan(slots, retrieved)
        return state

    def risk_1(self, state: dict) -> dict:
        risk, require_confirm = assess_risk(state)
        state["risk_level"] = risk
        state["require_human_confirm"] = require_confirm

        retrieved = state.get("retrieved", [])
        top_score = retrieved[0].score if retrieved else 0.0

        if len(retrieved) == 0 or top_score < 0.25:
            if state.get("retry_count", 0) < 1:
                state["retry_count"] = state.get("retry_count", 0) + 1
                state["branch"] = "retry_retrieve"
            else:
                state["branch"] = "no_good_evidence"
        else:
            state["branch"] = "evidence_ok"
        return state

    def route_after_risk1(self, state: dict) -> str:
        if state.get("branch") == "retry_retrieve":
            return "retry_retrieve"
        if state.get("risk_level") in ("medium", "high") or state.get("require_human_confirm"):
            return "risk_2"
        return "finalize"

    def risk_2(self, state: dict) -> dict:
        if state.get("risk_level") == "high":
            state["require_human_confirm"] = True
            state["need_clarify"] = True
            state["clarify_questions"] = [
                "这是高风险场景：是否存在患者安全风险/设备冒烟异响/急停/磁体安全问题？（是/否）",
                "是否已按现场应急流程停机并通知现场工程师？（是/否）",
                "是否需要立即升级厂家支持？（是/否/不确定）",
            ]
            state["branch"] = "high_risk_force_clarify"
        else:
            state["branch"] = "medium_risk_continue"
        return state

    def route_after_risk2(self, state: dict) -> str:
        return "finalize"

    def finalize(self, state: dict) -> dict:
        state["disclaimer"] = compliance_disclaimer()

        confirm_line = ""
        if state.get("require_human_confirm"):
            confirm_line = "\n【必须人工确认】以下建议涉及风险/参数相关操作，请由合格人员确认并记录前后变化。\n"

        ss = state.get("structured_suggestion", {})
        steps = "\n".join([f"- {s}" for s in ss.get("triage_steps", [])])
        params = "\n".join([f"- {s}" for s in ss.get("parameter_suggestions", [])])

        ev = "\n".join([f"- {e.id} ({e.title})" for e in state.get("retrieved", [])[:5]]) or "- 无"

        state["final_answer"] = (
            state.get("final_answer", "")
            + confirm_line
            + "\n【排查建议（结构化）】\n"
            + steps
            + "\n\n【参数调整建议（仅建议）】\n"
            + (params or "- 暂无（需补充信息）")
            + "\n\n【建议升级/远程专家会议】\n"
            + "- 建议拉远程专家会议，按 checklist 补齐信息并同步日志/截图（脱敏）\n"
            + "\n【Evidence】\n"
            + ev
        )

        missing = missing_critical(state.get("slots", {}))
        if missing:
            qs = make_clarify_questions(missing, state["slots"].get("modality"))
            qtext = "\n".join([f"{i+1}) {q}" for i, q in enumerate(qs)])
            state["final_answer"] += "\n\n【为了更精确定位，需要补充】\n" + qtext
            state["awaiting_clarification"] = True
        else:
            state["awaiting_clarification"] = False

        state["turns"].append({"role": "assistant", "content": state["final_answer"]})
        return state
