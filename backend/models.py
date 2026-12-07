"""Core domain models and JSON schemas for Sentinel AI."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class BankInstitution:
    bank_id: str
    name: str
    short_code: str
    ifsc_prefix: str
    region: str
    status: str = "SYNCED"


@dataclass
class LocalAccountRecord:
    """Raw PII stored strictly inside each bank's sovereign vault. Never leaves the bank."""

    bank_id: str
    account_number: str
    ifsc: str
    upi_vpa: str
    holder_name: str
    pan: str
    mobile: str
    device_imei: str
    kyc_tier: str
    account_age_days: int
    dormant_days_prior: int
    balance_inr: float
    mcc_category: str


@dataclass
class BlindTransactionEvent:
    """Zero-PII telemetry emitted by a bank's Blind-Token Gateway to Sentinel AI."""

    tx_token: str
    src_acct_token: str
    dst_acct_token: str
    src_bank_id: str
    dst_bank_id: str
    rail: str  # UPI | IMPS | NEFT
    amount_inr: float
    timestamp_ms: int
    device_token: str
    pan_token: str
    ip_subnet_hash: str
    src_account_age_days: int
    dst_account_age_days: int
    src_dormant_days: int
    dst_dormant_days: int
    src_kyc_tier: str
    dst_kyc_tier: str
    is_merchant_mcc: bool
    scenario_tag: str = "NORMAL"
    ring_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EvidenceCitation:
    """Mandatory verifiable evidence reference attached to every agent decision."""

    type: str  # tx_token | acct_token | device_token | pan_token | graph_metric | bank_node
    ref_id: str
    label: str
    value: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BlackboardMessage:
    """Structured message exchanged between agents via the shared Investigation Blackboard."""

    message_id: str
    timestamp_ms: int
    from_agent: str
    to_agent: str  # specific agent_id or "BLACKBOARD"
    message_type: str  # PLAN_DISPATCH | TOOL_OBSERVATION | AGENT_FINDING | CHALLENGE | REBUTTAL | CONFIDENCE_VERDICT | STR_REPORT | SYSTEM_NOTICE
    summary: str
    structured_payload: dict[str, Any] = field(default_factory=dict)
    evidence_references: list[EvidenceCitation] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "message_id": self.message_id,
            "timestamp_ms": self.timestamp_ms,
            "from_agent": self.from_agent,
            "to_agent": self.to_agent,
            "message_type": self.message_type,
            "summary": self.summary,
            "structured_payload": self.structured_payload,
            "evidence_references": [e.to_dict() for e in self.evidence_references],
        }


@dataclass
class ConfidenceFactor:
    key: str
    label: str
    weight: float
    raw_score: float
    weighted_points: float
    evidence_summary: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ConfidenceBreakdown:
    final_score: float
    tier: str
    formula: str
    factors: list[ConfidenceFactor] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "final_score": round(self.final_score, 1),
            "tier": self.tier,
            "formula": self.formula,
            "factors": [f.to_dict() for f in self.factors],
        }


@dataclass
class AgentSpec:
    """Self-describing specification exposed by every Sentinel AI agent."""

    agent_id: str
    name: str
    role: str
    goal: str
    color: str
    system_prompt: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    tools: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TimelineStep:
    """Single streamed step in the real-time Agent Reasoning Timeline."""

    step_id: str
    investigation_id: str
    seq: int
    timestamp_ms: int
    step_type: str  # PLANNER_DECISION | TOOL_CALL | AGENT_THOUGHT | CHALLENGE | REBUTTAL | CONFIDENCE_CALC | ACTION_GATE | GEMINI_ERROR
    agent_id: str
    agent_name: str
    agent_goal: str
    title: str
    reasoning: str
    citations: list[EvidenceCitation] = field(default_factory=list)
    tool_used: str | None = None
    tool_output_summary: str | None = None
    structured_output: dict[str, Any] = field(default_factory=dict)
    confidence_score: float | None = None
    duration_ms: int = 0
    next_planned_agent: str | None = None
    execution_mode: str = "GEMINI_STRUCTURED"

    def to_dict(self) -> dict[str, Any]:
        cites = [c.to_dict() for c in self.citations]
        return {
            "step_id": self.step_id,
            "investigation_id": self.investigation_id,
            "seq": self.seq,
            "timestamp_ms": self.timestamp_ms,
            "step_type": self.step_type,
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "agent_goal": self.agent_goal,
            "title": self.title,
            "reasoning": self.reasoning,
            "citations": cites,
            "evidence_references": cites,
            "tool_used": self.tool_used,
            "tool_output_summary": self.tool_output_summary,
            "structured_output": self.structured_output,
            "confidence_score": self.confidence_score,
            "duration_ms": self.duration_ms,
            "next_planned_agent": self.next_planned_agent,
            "execution_mode": self.execution_mode,
        }


@dataclass
class FraudCase:
    case_id: str
    investigation_id: str
    ring_id: str
    typology: str
    status: str  # OPEN | UNDER_INVESTIGATION | CONTAINMENT_ACTIVE | STR_FILED | CLOSED_FALSE_POSITIVE | BLOCKED_GEMINI_CONFIG
    recommended_action: str
    confidence: ConfidenceBreakdown
    total_exposure_inr: float
    involved_banks: list[str]
    suspect_account_tokens: list[str]
    suspect_tx_tokens: list[str]
    bank_hold_status: dict[str, str]
    created_at_ms: int
    updated_at_ms: int
    summary: str
    timeline_steps: list[TimelineStep] = field(default_factory=list)
    blackboard: dict[str, Any] = field(default_factory=dict)
    debate_session: dict[str, Any] = field(default_factory=dict)
    str_report: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "investigation_id": self.investigation_id,
            "ring_id": self.ring_id,
            "typology": self.typology,
            "status": self.status,
            "recommended_action": self.recommended_action,
            "confidence": self.confidence.to_dict(),
            "total_exposure_inr": round(self.total_exposure_inr, 2),
            "involved_banks": self.involved_banks,
            "suspect_account_tokens": self.suspect_account_tokens,
            "suspect_tx_tokens": self.suspect_tx_tokens,
            "bank_hold_status": self.bank_hold_status,
            "created_at_ms": self.created_at_ms,
            "updated_at_ms": self.updated_at_ms,
            "summary": self.summary,
            "timeline_steps": [s.to_dict() for s in self.timeline_steps],
            "blackboard": self.blackboard,
            "debate_session": self.debate_session,
            "str_report": self.str_report,
        }
