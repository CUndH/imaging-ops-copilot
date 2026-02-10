from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Literal

RiskLevel = Literal["low", "medium", "high"]

@dataclass
class SlotMemory:
    modality: Optional[str] = None          # CT/MR/US
    device_model: Optional[str] = None
    software_version: Optional[str] = None
    protocol_or_sequence: Optional[str] = None
    symptom: Optional[str] = None
    error_code: Optional[str] = None
    when: Optional[str] = None
    actions_taken: List[str] = field(default_factory=list)
    environment: Optional[str] = None       # room, shielding door, temp, etc.

@dataclass
class Evidence:
    id: str
    title: str
    source_path: str
    snippet: str
    score: float

@dataclass
class AgentState:
    session_id: str
    user_input: str
    turns: List[Dict[str, str]] = field(default_factory=list)  # [{"role":"user/assistant","content":...}]
    slots: SlotMemory = field(default_factory=SlotMemory)

    # RAG
    retrieved: List[Evidence] = field(default_factory=list)

    # Control
    need_clarify: bool = False
    clarify_questions: List[str] = field(default_factory=list)
    risk_level: RiskLevel = "low"
    require_human_confirm: bool = False
    retry_count: int = 0
    branch: str = ""

    # Output
    final_answer: str = ""
    disclaimer: str = ""
    structured_suggestion: Dict[str, Any] = field(default_factory=dict)
