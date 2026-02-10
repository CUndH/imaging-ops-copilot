from __future__ import annotations
import re
from typing import Dict, Any, List

MODALITY_PATTERNS = {
    "CT": re.compile(r"\bCT\b|计算机断层|ct", re.I),
    "MR": re.compile(r"\bMR\b|磁共振|mri", re.I),
    "US": re.compile(r"\bUS\b|超声|彩超|b超", re.I),
}

ERROR_CODE = re.compile(r"\b([A-Z]{1,3}\-?\d{2,5})\b")
KV = re.compile(r"^\s*([A-Za-z\u4e00-\u9fff_ ]{1,20})\s*[:：]\s*(.+?)\s*$")

# 常见字段别名
KEY_MAP = {
    "设备": "device_model",
    "设备型号": "device_model",
    "型号": "device_model",
    "平台": "device_model",
    "版本": "software_version",
    "软件版本": "software_version",
    "系统版本": "software_version",
    "协议": "protocol_or_sequence",
    "protocol": "protocol_or_sequence",
    "序列": "protocol_or_sequence",
    "sequence": "protocol_or_sequence",
    "时间": "when",
    "发生时间": "when",
    "何时": "when",
    "现象": "symptom",
    "症状": "symptom",
    "问题": "symptom",
    "错误码": "error_code",
    "报错": "error_code",
    "已尝试": "actions_taken",
    "已做操作": "actions_taken",
    "尝试过": "actions_taken",
    "环境": "environment",
}

def _split_actions(v: str) -> List[str]:
    parts = re.split(r"[，,;；/、\s]+", v.strip())
    acts = [p for p in (x.strip() for x in parts) if p]
    # 归一化几个常见词
    norm = []
    for a in acts:
        if a in ("重启设备", "重启系统"):
            a = "重启"
        if a in ("重新插拔", "插拔接口"):
            a = "重新插拔"
        norm.append(a)
    return norm

def extract_slots(text: str, slots: Dict[str, Any]) -> Dict[str, Any]:
    slots.setdefault("actions_taken", [])

    # 1) 先解析多行 KV（用户补充信息常用）
    for line in text.splitlines():
        m = KV.match(line)
        if not m:
            continue
        k_raw = m.group(1).strip()
        v = m.group(2).strip()
        k = KEY_MAP.get(k_raw, None)
        if not k:
            continue

        if k == "actions_taken":
            for a in _split_actions(v):
                if a not in slots["actions_taken"]:
                    slots["actions_taken"].append(a)
        else:
            # 不覆盖已有值（更像“槽位记忆”）
            if not slots.get(k):
                slots[k] = v

    # 2) modality
    if not slots.get("modality"):
        for m, pat in MODALITY_PATTERNS.items():
            if pat.search(text):
                slots["modality"] = m
                break

    # 3) error code（即使 KV 没写，也可从文本抽）
    if not slots.get("error_code"):
        m = ERROR_CODE.search(text)
        if m:
            slots["error_code"] = m.group(1)

    # 4) symptom（粗略）
    if not slots.get("symptom"):
        t = text.lower()
        if "环形" in text:
            slots["symptom"] = "ring_artifact"
        elif "运动" in text or "重影" in text:
            slots["symptom"] = "motion_artifact"
        elif "伪影" in text or "artifact" in t:
            slots["symptom"] = "artifact"
        elif "噪声" in text or "noise" in t:
            slots["symptom"] = "noise"
        elif "条纹" in text or "spike" in t:
            slots["symptom"] = "spikes_or_stripes"
        else:
            slots["symptom"] = text[:80]

    # 5) protocol/sequence inline
    if not slots.get("protocol_or_sequence"):
        m2 = re.search(r"(序列|protocol|协议)\s*[:：]\s*([A-Za-z0-9_\- ]{2,30})", text, re.I)
        if m2:
            slots["protocol_or_sequence"] = m2.group(2).strip()

    # 6) actions inline（兜底）
    for kw, act in [("重启", "重启"), ("校准", "校准"), ("换探头", "更换探头"), ("换线圈", "更换线圈"), ("插拔", "重新插拔")]:
        if kw in text and act not in slots["actions_taken"]:
            slots["actions_taken"].append(act)

    return slots

def missing_critical(slots: Dict[str, Any]) -> Dict[str, str]:
    missing = {}
    if not slots.get("modality"):
        missing["modality"] = "请确认模态（CT / MR / 超声）"
    if not slots.get("device_model"):
        missing["device_model"] = "设备型号/平台（如某品牌+型号）"
    if not slots.get("when"):
        missing["when"] = "发生时间点（大概即可）"
    if not slots.get("symptom"):
        missing["symptom"] = "具体现象（伪影/噪声/报错/无法扫描等）"
    return missing
