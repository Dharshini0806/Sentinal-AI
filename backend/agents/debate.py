"""Backend Multi-Agent Debate Engine: DebateSession, Submissions & Orchestrator Synthesis."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import threading
import time
import uuid
from typing import Any

from backend.models import EvidenceCitation


DEBATE_ARGUMENT_OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["claim", "evidence", "confidence", "reasoning", "stance"],
    "properties": {
        "claim": {"type": "string", "description": "Concise falsifiable assertion regarding the suspect ring."},
        "evidence": {
            "type": "array",
            "description": "Mandatory list of grounded evidence citations from valid_evidence_catalog.",
            "items": {
                "type": "object",
                "required": ["ref_id", "label", "value"],
                "properties": {
                    "ref_id": {"type": "string"},
                    "label": {"type": "string"},
                    "value": {"type": "string"},
                },
            },
        },
        "confidence": {"type": "number", "description": "Agent confidence score from 0 to 100."},
        "reasoning": {"type": "string", "description": "Structured justification grounded in tool outputs."},
        "stance": {
            "type": "string",
            "enum": ["SUPPORT_FRAUD", "CHALLENGE_BENIGN", "REBUTTAL", "SYNTHESIS"],
        },
    },
}


@dataclass
class DebateArgument:
    """Single agent submission inside a DebateSession."""

    submission_id: str
    round_num: int
    agent_id: str
    agent_name: str
    claim: str
    evidence: list[EvidenceCitation]
    confidence: float
    reasoning: str
    stance: str = "SUPPORT_FRAUD"
    timestamp_ms: int = field(default_factory=lambda: int(time.time() * 1000))

    def to_dict(self) -> dict[str, Any]:
        return {
            "submission_id": self.submission_id,
            "round_num": self.round_num,
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "claim": self.claim,
            "evidence": [e.to_dict() for e in self.evidence],
            "confidence": round(self.confidence, 1),
            "reasoning": self.reasoning,
            "stance": self.stance,
            "timestamp_ms": self.timestamp_ms,
        }


class DebateSession:
    """Coordinates structured multi-agent debate submissions and Orchestrator collection."""

    def __init__(
        self,
        *,
        investigation_id: str,
        ring_id: str,
        topic: str,
        session_id: str | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.session_id = session_id or f"DEBATE-{uuid.uuid4().hex[:8].upper()}"
        self.investigation_id = investigation_id
        self.ring_id = ring_id
        self.topic = topic
        self.status = "OPEN"  # OPEN | CONVERGED | DISPUTED
        self.created_at_ms = int(time.time() * 1000)
        self.submissions: list[DebateArgument] = []
        self.collected_by_agent: dict[str, list[DebateArgument]] = {}
        self.consensus_confidence: float | None = None
        self.confidence_spread: float | None = None
        self.winning_claim: str | None = None
        self.orchestrator_verdict: dict[str, Any] | None = None

    def submit_argument(
        self,
        *,
        agent_id: str,
        agent_name: str,
        claim: str,
        evidence: list[EvidenceCitation],
        confidence: float,
        reasoning: str,
        stance: str = "SUPPORT_FRAUD",
        round_num: int = 1,
    ) -> DebateArgument:
        """Validates and records an agent's debate submission."""
        clean_claim = str(claim or "").strip()
        clean_reasoning = str(reasoning or "").strip()
        if not clean_claim:
            raise ValueError(f"{agent_id} debate submission requires a non-empty claim.")
        if not clean_reasoning:
            raise ValueError(f"{agent_id} debate submission requires non-empty reasoning.")
        if not evidence:
            raise ValueError(f"{agent_id} debate submission requires >= 1 grounded evidence citation.")

        conf_val = float(confidence)
        if conf_val < 0.0 or conf_val > 100.0:
            raise ValueError(f"{agent_id} confidence must be between 0 and 100; got {conf_val}.")

        arg = DebateArgument(
            submission_id=f"ARG-{uuid.uuid4().hex[:8].upper()}",
            round_num=round_num,
            agent_id=agent_id,
            agent_name=agent_name,
            claim=clean_claim,
            evidence=list(evidence),
            confidence=round(conf_val, 1),
            reasoning=clean_reasoning,
            stance=stance,
        )
        with self._lock:
            self.submissions.append(arg)
            self.collected_by_agent.setdefault(agent_id, []).append(arg)
        return arg

    def get_submissions_by_agent(self, agent_id: str) -> list[DebateArgument]:
        with self._lock:
            return list(self.collected_by_agent.get(agent_id, []))

    def get_round_submissions(self, round_num: int) -> list[DebateArgument]:
        with self._lock:
            return [s for s in self.submissions if s.round_num == round_num]

    def collect_all_responses(self) -> dict[str, dict[str, Any]]:
        """Collects the latest structured submission per participating agent."""
        with self._lock:
            latest: dict[str, dict[str, Any]] = {}
            for agent_id, items in self.collected_by_agent.items():
                if items:
                    latest[agent_id] = items[-1].to_dict()
            return latest

    def collect_and_synthesize(
        self,
        *,
        orchestrator_claim: str,
        orchestrator_evidence: list[EvidenceCitation],
        orchestrator_confidence: float,
        orchestrator_reasoning: str,
    ) -> dict[str, Any]:
        """Decision Orchestrator collects all agent responses and finalizes consensus."""
        with self._lock:
            if not self.submissions:
                raise ValueError("Cannot synthesize DebateSession with zero agent submissions.")

            latest_per_agent = {
                aid: items[-1]
                for aid, items in self.collected_by_agent.items()
                if items and aid != "AGENT_ORCH"
            }
            confs = [a.confidence for a in latest_per_agent.values()] or [float(orchestrator_confidence)]
            mean_conf = round(sum(confs) / len(confs), 1)
            spread = round(max(confs) - min(confs), 1) if len(confs) > 1 else 0.0

            # Record Decision Orchestrator's synthesis submission
            orch_arg = self.submit_argument(
                agent_id="AGENT_ORCH",
                agent_name="Decision Orchestrator Agent",
                claim=orchestrator_claim,
                evidence=orchestrator_evidence,
                confidence=orchestrator_confidence,
                reasoning=orchestrator_reasoning,
                stance="SYNTHESIS",
                round_num=max(s.round_num for s in self.submissions) + 1,
            )

            has_unresolved_challenge = any(s.stance == "CHALLENGE_BENIGN" for s in self.submissions) and not any(
                s.stance == "REBUTTAL" for s in self.submissions
            )
            self.status = "DISPUTED" if (spread > 35.0 or has_unresolved_challenge) else "CONVERGED"
            self.consensus_confidence = round(float(orchestrator_confidence), 1)
            self.confidence_spread = spread
            self.winning_claim = orch_arg.claim
            self.orchestrator_verdict = {
                "session_id": self.session_id,
                "status": self.status,
                "participating_agents": sorted(latest_per_agent.keys()),
                "collected_responses": {aid: arg.to_dict() for aid, arg in latest_per_agent.items()},
                "mean_specialist_confidence": mean_conf,
                "confidence_spread": spread,
                "final_orchestrator_confidence": self.consensus_confidence,
                "winning_claim": self.winning_claim,
                "orchestrator_submission": orch_arg.to_dict(),
            }
            return self.orchestrator_verdict

    def to_dict(self) -> dict[str, Any]:
        with self._lock:
            return {
                "session_id": self.session_id,
                "investigation_id": self.investigation_id,
                "ring_id": self.ring_id,
                "topic": self.topic,
                "status": self.status,
                "created_at_ms": self.created_at_ms,
                "submission_count": len(self.submissions),
                "participating_agents": sorted(self.collected_by_agent.keys()),
                "consensus_confidence": self.consensus_confidence,
                "confidence_spread": self.confidence_spread,
                "winning_claim": self.winning_claim,
                "submissions": [s.to_dict() for s in self.submissions],
                "orchestrator_verdict": self.orchestrator_verdict,
            }
