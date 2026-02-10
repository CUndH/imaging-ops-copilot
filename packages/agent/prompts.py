from __future__ import annotations
from typing import List, Dict, Any
from .state import Evidence

def make_clarify_questions(missing: dict, modality: str | None = None) -> List[str]:
    qs = []
    order = ["modality", "device_model", "when", "symptom"]
    for k in order:
        if k in missing:
            qs.append(missing[k])

    # 通用
    qs += [
        "是否有错误码/报警信息？如有请贴一段（脱敏）。",
        "是否必现？与某个协议/序列强相关吗？",
        "你已经尝试过哪些操作（重启/重新插拔/校准/换线圈/更换探头等）？",
    ]

    # 模态特异追问（更像现场排障）
    if modality == "CT":
        qs += [
            "伪影更像哪种：环形 / 运动重影 / 条纹？（任选其一）",
            "最近是否做过 detector/gain/air calibration 或更换过部件？",
        ]
    elif modality == "MR":
        qs += [
            "是否与特定线圈/房间/时间段相关？屏蔽门是否关严？",
            "是否近期有施工/对讲机/电焊等可能的 RF 干扰源？",
        ]
    elif modality == "US":
        qs += [
            "是 B 模式噪声还是彩超/频谱多普勒噪声？",
            "是否与某个探头/preset 强相关？更换探头对比过吗？",
        ]

    return qs[:7]


def draft_plan(slots: Dict[str, Any], evidences: List[Evidence]) -> str:
    ev_lines = "\n".join([f"- {e.id} | {e.title} | score={e.score:.3f}" for e in evidences])
    return (
        f"【问题概览】\n"
        f"- 模态: {slots.get('modality') or '未知'}\n"
        f"- 现象: {slots.get('symptom') or '未知'}\n"
        f"- 错误码: {slots.get('error_code') or '无/未知'}\n\n"
        f"【命中文档】\n{ev_lines or '- 无'}\n"
    )

def build_structured_suggestion(slots: Dict[str, Any], evidences: List[Evidence]) -> dict:
    base_steps = []
    param_suggestions = []

    modality = slots.get("modality")

    if modality == "CT":
        base_steps = [
            "确认伪影类型：环形/运动/条纹；记录出现的序列与重建参数。",
            "查看近期维护/搬动/校准记录与系统日志（detector calibration / gain）。",
            "做均匀体/水模验证：判断是否必现。",
            "尝试执行空气校准/增益校准（按 SOP）。",
            "若仍存在：记录通道/幅值，升级硬件工单或厂家。",
        ]
        param_suggestions = [
            "若怀疑运动：降低 pitch / 提高旋转速度 / 加固定带。",
            "若低剂量噪声：适度提高 mAs 或启用中等迭代重建等级。",
        ]
    elif modality == "MR":
        base_steps = [
            "确认尖峰/条纹是否与时间段相关：是否施工、对讲机等外部 RF。",
            "确认屏蔽门状态与接地告警。",
            "重新插拔线圈接口/更换线圈做对比。",
            "运行噪声扫描/频谱检查（如有）。",
            "若外部干扰：记录频段与时间，走现场管理流程。",
        ]
        param_suggestions = [
            "临时规避（需工程师确认）：谨慎微调带宽/中心频率。",
            "若特定序列触发：降低并行因子或改变相位编码方向。",
        ]
    elif modality == "US":
        base_steps = [
            "确认噪声类型：彩色噪声溢出/混叠/角度校正问题。",
            "检查探头接触与耦合剂，排除接触不良。",
            "对比不同 preset/探头，判断是否与单探头相关。",
        ]
        param_suggestions = [
            "降低 color gain；提高 PRF/scale；提高 wall filter。",
            "调整取样门大小与角度校正。",
        ]
    else:
        base_steps = ["请先确认模态、设备型号、发生时间、现象与错误码。"]
        param_suggestions = []

    evidence_quotes = [f"{e.id}: {e.snippet[:180]}…" for e in evidences[:3]]

    return {
        "slots": {
            "modality": slots.get("modality"),
            "device_model": slots.get("device_model"),
            "software_version": slots.get("software_version"),
            "protocol_or_sequence": slots.get("protocol_or_sequence"),
            "error_code": slots.get("error_code"),
            "when": slots.get("when"),
        },
        "triage_steps": base_steps,
        "parameter_suggestions": param_suggestions,
        "evidence": evidence_quotes,
        "escalation": {
            "need_remote_expert_meeting": True,
            "meeting_checklist": [
                "设备型号/软件版本/协议名",
                "发生时间与现象描述",
                "错误码/日志片段（脱敏）",
                "是否必现、复现路径",
                "已尝试操作与结果（前后对比）",
            ],
        },
    }
