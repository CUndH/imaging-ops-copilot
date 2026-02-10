from __future__ import annotations
from typing import Tuple, Any, Dict

HIGH_RISK_KWS = ["剂量异常", "辐射超标", "冒烟", "火花", "异响", "失控", "漏液", "烧焦味", "患者受伤", "急停", "磁体", "MR 安全", "弹射", "植入物"]
PHI_KWS = ["姓名", "身份证", "住址", "手机号", "病历号"]

def _get(state: Any, key: str, default=None):
    if isinstance(state, dict):
        return state.get(key, default)
    return getattr(state, key, default)

def _get_slot(state: Any, slot_key: str, default=None):
    slots = _get(state, "slots", {}) or {}
    if isinstance(slots, dict):
        return slots.get(slot_key, default)
    # dataclass SlotMemory fallback
    return getattr(slots, slot_key, default)

def assess_risk(state: Any) -> Tuple[str, bool]:
    """
    Returns (risk_level, require_human_confirm)
    Compatible with dict-state and dataclass-state.
    """
    user_input = _get(state, "user_input", "") or ""
    symptom = _get_slot(state, "symptom", "") or ""
    modality = _get_slot(state, "modality", None)

    text = f"{user_input} {symptom}"

    risk = "low"
    require_confirm = False

    if any(k in text for k in HIGH_RISK_KWS):
        risk = "high"
        require_confirm = True

    # MR 植入物/金属等场景高风险
    if modality == "MR" and ("植入" in text or "pacemaker" in text.lower() or "起搏器" in text or "金属" in text):
        risk = "high"
        require_confirm = True

    # 中风险：涉及参数调整（尤其 MR 频率/带宽）或反复失败
    if any(k in text for k in ["调整参数", "改参数", "带宽", "中心频率", "校准失败", "反复报错"]):
        risk = "medium" if risk != "high" else "high"
        require_confirm = True

    return risk, require_confirm

def compliance_disclaimer() -> str:
    return (
        "【免责声明/合规提示】\n"
        "1) 本系统仅提供排查与参数优化建议，不会自动修改设备参数；任何参数修改必须由合格人员人工确认并遵循院内 SOP。\n"
        "2) 请勿输入患者可识别信息（姓名、证件号、手机号、住址等）。如已输入，请立刻停止并做脱敏。\n"
        "3) 若出现患者安全风险、设备冒烟/异响/急停等情况，请立即按应急流程停机并升级现场工程师/厂家支持。\n"
    )
