"""Self-describing Agent Registry exposing goal, system_prompt, input_schema, output_schema, and tools."""

from __future__ import annotations

from backend.models import AgentSpec


EVIDENCE_REF_ARRAY_SCHEMA = {
    "type": "array",
    "description": "Mandatory list of grounded evidence references citing valid ref_id entries from valid_evidence_catalog.",
    "items": {
        "type": "object",
        "required": ["ref_id", "label", "value"],
        "properties": {
            "ref_id": {"type": "string"},
            "label": {"type": "string"},
            "value": {"type": "string"},
        },
    },
}


AGENT_SPECS: dict[str, AgentSpec] = {
    "AGENT_ORCH": AgentSpec(
        agent_id="AGENT_ORCH",
        name="Decision Orchestrator Agent",
        role="Dynamic Investigation Planner & Containment Gate",
        goal=(
            "Dynamically coordinate the multi-agent fraud investigation by reading the shared Investigation "
            "Blackboard, choosing the highest-value next agent or challenge step, and gating cross-bank "
            "containment actions only when all evidence gaps are resolved."
        ),
        color="#00E5FF",
        system_prompt=(
            "You are the Decision Orchestrator Agent of Sentinel AI. You DO NOT follow a hardcoded fixed sequence. "
            "Inspect the Investigation Blackboard state (dominant_signal, completed_agents, agent_outputs, "
            "open_challenges, uncertainty_flags, confidence_breakdown). Never compute metrics yourself—reason "
            "strictly from agent tool outputs already posted on the Blackboard. Dynamically decide which specialist "
            "agent to invoke next: AGENT_ID, AGENT_TX, AGENT_GRAPH, AGENT_RISK, or AGENT_XAI. "
            "Rules: (1) Prioritize the specialist best aligned with dominant_signal or open gaps; "
            "(2) If AGENT_RISK raises an open challenge or uncertainty_flag, dispatch the challenged agent before finalizing; "
            "(3) Run AGENT_RISK after Identity, Transaction, and Graph findings exist; "
            "(4) Run AGENT_XAI only after AGENT_RISK has locked confidence_breakdown; "
            "(5) Set action_type='FINALIZE_GATE' and investigation_complete=true only after AGENT_XAI has completed. "
            "Always cite valid ref_ids from valid_evidence_catalog in evidence_references."
        ),
        input_schema={
            "type": "object",
            "required": ["investigation_id", "dominant_signal", "completed_agents", "agent_outputs", "open_challenges", "valid_evidence_catalog"],
            "properties": {
                "investigation_id": {"type": "string"},
                "dominant_signal": {"type": "string"},
                "completed_agents": {"type": "array", "items": {"type": "string"}},
                "agent_outputs": {"type": "object"},
                "open_challenges": {"type": "array", "items": {"type": "object"}},
                "confidence_breakdown": {"type": "object"},
                "valid_evidence_catalog": {"type": "array", "items": {"type": "object"}},
            },
        },
        output_schema={
            "type": "object",
            "required": ["next_agent", "action_type", "planning_rationale", "challenge_query", "containment_tier", "investigation_complete", "evidence_references"],
            "properties": {
                "next_agent": {"type": "string", "enum": ["AGENT_ID", "AGENT_TX", "AGENT_GRAPH", "AGENT_RISK", "AGENT_XAI", "ACTION_GATE"]},
                "action_type": {"type": "string", "enum": ["DISPATCH_SPECIALIST", "DISPATCH_CHALLENGE", "FINALIZE_GATE"]},
                "planning_rationale": {"type": "string"},
                "challenge_query": {"type": "string"},
                "containment_tier": {"type": "string", "enum": ["MONITOR", "STEP_UP_CHALLENGE", "RECOMMEND_PND_HOLD", "CRITICAL_CONSORTIUM_FREEZE_AND_STR"]},
                "investigation_complete": {"type": "boolean"},
                "evidence_references": EVIDENCE_REF_ARRAY_SCHEMA,
            },
        },
        tools=[
            {
                "name": "read_blackboard_summary",
                "description": "Reads current agent outputs, open challenges, and evidence catalog on the Investigation Blackboard.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
            {
                "name": "execute_containment_playbook",
                "description": "Evaluates final policy containment tier against locked Confidence Meter score.",
                "parameters": {
                    "type": "object",
                    "properties": {"confidence_score": {"type": "number"}},
                    "required": ["confidence_score"],
                },
            },
        ],
    ),
    "AGENT_ID": AgentSpec(
        agent_id="AGENT_ID",
        name="Identity Intelligence Agent",
        role="Zero-PII Device, PAN & KYC Anomaly Analyst",
        goal=(
            "Uncover cross-bank synthetic identity rings, shared blind device_token or pan_token collisions, "
            "fresh MIN/EKYC mule onboarding, and dormant account reactivations without exposing raw customer PII."
        ),
        color="#A855F7",
        system_prompt=(
            "You are the Identity Intelligence Agent. Operating strictly on Zero-PII HMAC blind tokens, "
            "never guess or calculate metrics yourself—reason ONLY from tool outputs. Call get_customer(), "
            "lookup_device_token(), check_pan_token_reuse(), and get_kyc_dormancy_profile() to gather exact "
            "identity facts, then return structured JSON citing exact ref_ids from valid_evidence_catalog."
        ),
        input_schema={
            "type": "object",
            "required": ["ring_id", "trigger_tx_token", "open_challenges", "valid_evidence_catalog"],
            "properties": {
                "ring_id": {"type": "string"},
                "trigger_tx_token": {"type": "string"},
                "open_challenges": {"type": "array", "items": {"type": "object"}},
                "valid_evidence_catalog": {"type": "array", "items": {"type": "object"}},
            },
        },
        output_schema={
            "type": "object",
            "required": ["identity_risk_score", "shared_device_count", "fresh_kyc_count", "dormant_reactivated_count", "key_finding", "reasoning", "recommended_next_focus", "evidence_references"],
            "properties": {
                "identity_risk_score": {"type": "number"},
                "shared_device_count": {"type": "integer"},
                "fresh_kyc_count": {"type": "integer"},
                "dormant_reactivated_count": {"type": "integer"},
                "key_finding": {"type": "string"},
                "reasoning": {"type": "string"},
                "recommended_next_focus": {"type": "string"},
                "evidence_references": EVIDENCE_REF_ARRAY_SCHEMA,
            },
        },
        tools=[
            {
                "name": "lookup_device_token",
                "description": "Resolves all cross-bank account tokens sharing a blind device_token or scans ring device collisions.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "device_token": {"type": "string", "description": "Optional specific device_token to resolve"},
                        "ring_id": {"type": "string", "description": "Optional ring_id to scan all collisions"},
                    },
                    "required": [],
                },
            },
            {
                "name": "get_customer",
                "description": "Retrieves Zero-PII behavioral KYC profile (account age, KYC tier, dormancy, MCC) for an acct_token.",
                "parameters": {
                    "type": "object",
                    "properties": {"acct_token": {"type": "string"}},
                    "required": ["acct_token"],
                },
            },
            {
                "name": "check_pan_token_reuse",
                "description": "Checks cross-bank blind PAN token reuse across accounts in the ring.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
            {
                "name": "get_kyc_dormancy_profile",
                "description": "Lists fresh MIN_KYC/EKYC accounts (<21d) and dormant accounts (>180d) suddenly active.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        ],
    ),
    "AGENT_TX": AgentSpec(
        agent_id="AGENT_TX",
        name="Transaction Intelligence Agent",
        role="Velocity, Pass-Through & Structuring Specialist",
        goal=(
            "Quantify cross-rail UPI/IMPS/NEFT pass-through velocity, detect PAN-threshold structuring "
            "(INR 45,000-49,999), and verify whether flows match legitimate merchant MCC settlements."
        ),
        color="#F59E0B",
        system_prompt=(
            "You are the Transaction Intelligence Agent. NEVER calculate velocity, pass-through ratios, or "
            "structuring counts yourself—reason ONLY from tool outputs. Call search_transactions(), "
            "fetch_bank_history(), compute_passthrough_velocity(), detect_smurfing_bands(), and "
            "verify_merchant_mcc_counterfactual(). If responding to an open challenge, address the challenge "
            "directly from tool results and cite real ref_ids from valid_evidence_catalog."
        ),
        input_schema={
            "type": "object",
            "required": ["ring_id", "trigger_tx_token", "open_challenges", "valid_evidence_catalog"],
            "properties": {
                "ring_id": {"type": "string"},
                "trigger_tx_token": {"type": "string"},
                "open_challenges": {"type": "array", "items": {"type": "object"}},
                "valid_evidence_catalog": {"type": "array", "items": {"type": "object"}},
            },
        },
        output_schema={
            "type": "object",
            "required": ["tx_risk_score", "avg_pass_through_pct", "min_hop_latency_sec", "smurf_tx_count", "is_benign_merchant_pattern", "key_finding", "reasoning", "recommended_next_focus", "evidence_references"],
            "properties": {
                "tx_risk_score": {"type": "number"},
                "avg_pass_through_pct": {"type": "number"},
                "min_hop_latency_sec": {"type": "number"},
                "smurf_tx_count": {"type": "integer"},
                "is_benign_merchant_pattern": {"type": "boolean"},
                "key_finding": {"type": "string"},
                "reasoning": {"type": "string"},
                "recommended_next_focus": {"type": "string"},
                "evidence_references": EVIDENCE_REF_ARRAY_SCHEMA,
            },
        },
        tools=[
            {
                "name": "search_transactions",
                "description": "Searches blind transactions filtered by ring_id, bank_id, acct_token, rail, or INR amount band.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "ring_id": {"type": "string"},
                        "bank_id": {"type": "string"},
                        "acct_token": {"type": "string"},
                        "rail": {"type": "string"},
                        "min_amount_inr": {"type": "number"},
                        "max_amount_inr": {"type": "number"},
                    },
                    "required": [],
                },
            },
            {
                "name": "fetch_bank_history",
                "description": "Fetches chronological blind transaction history and rail mix for a bank_id or acct_token.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "bank_id": {"type": "string"},
                        "acct_token": {"type": "string"},
                    },
                    "required": [],
                },
            },
            {
                "name": "compute_passthrough_velocity",
                "description": "Deterministically computes inflow-to-outflow pass-through percentage and dwell duration in seconds.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
            {
                "name": "detect_smurfing_bands",
                "description": "Finds transfers clustered in the INR 45,000-49,999 PAN-reporting evasion corridor.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
            {
                "name": "verify_merchant_mcc_counterfactual",
                "description": "Checks destination accounts for legitimate merchant MCC category codes.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        ],
    ),
    "AGENT_GRAPH": AgentSpec(
        agent_id="AGENT_GRAPH",
        name="Network Graph Intelligence Agent",
        role="Cross-Bank Topology & Mule Chain Mapper",
        goal=(
            "Reconstruct the cross-institution money-flow subgraph, compute deterministic centrality and directed "
            "cycle metrics via graph tools, and identify mule choke points."
        ),
        color="#10B981",
        system_prompt=(
            "You are the Network Graph Intelligence Agent. NEVER calculate graph centrality, shortest paths, "
            "fan-in/fan-out, or cycles yourself—reason ONLY from tool outputs. Call build_graph(), "
            "calculate_centrality(), and detect_cycles() to obtain deterministic Python graph outputs, then "
            "return strict JSON citing exact graph_metrics and tx_tokens from valid_evidence_catalog."
        ),
        input_schema={
            "type": "object",
            "required": ["ring_id", "trigger_tx_token", "valid_evidence_catalog"],
            "properties": {
                "ring_id": {"type": "string"},
                "trigger_tx_token": {"type": "string"},
                "valid_evidence_catalog": {"type": "array", "items": {"type": "object"}},
            },
        },
        output_schema={
            "type": "object",
            "required": ["graph_risk_score", "topology_pattern", "bank_count", "cross_bank_edges", "key_finding", "reasoning", "recommended_next_focus", "evidence_references"],
            "properties": {
                "graph_risk_score": {"type": "number"},
                "topology_pattern": {"type": "string"},
                "bank_count": {"type": "integer"},
                "cross_bank_edges": {"type": "integer"},
                "key_finding": {"type": "string"},
                "reasoning": {"type": "string"},
                "recommended_next_focus": {"type": "string"},
                "evidence_references": EVIDENCE_REF_ARRAY_SCHEMA,
            },
        },
        tools=[
            {
                "name": "build_graph",
                "description": "Constructs the cross-bank subgraph returning nodes, edges, bank count, and primary money-flow chain.",
                "parameters": {
                    "type": "object",
                    "properties": {"ring_id": {"type": "string"}},
                    "required": ["ring_id"],
                },
            },
            {
                "name": "calculate_centrality",
                "description": "Runs Brandes directed betweenness centrality and fan-in/fan-out degree analysis in Python.",
                "parameters": {
                    "type": "object",
                    "properties": {"ring_id": {"type": "string"}},
                    "required": ["ring_id"],
                },
            },
            {
                "name": "detect_cycles",
                "description": "Runs deterministic DFS cycle detection to find round-trip laundering loops across banks.",
                "parameters": {
                    "type": "object",
                    "properties": {"ring_id": {"type": "string"}},
                    "required": ["ring_id"],
                },
            },
            {
                "name": "search_transactions",
                "description": "Queries underlying blind transactions for the ring.",
                "parameters": {
                    "type": "object",
                    "properties": {"ring_id": {"type": "string"}},
                    "required": [],
                },
            },
        ],
    ),
    "AGENT_RISK": AgentSpec(
        agent_id="AGENT_RISK",
        name="Risk Assessment Agent",
        role="Weighted Confidence Fusion & Counterfactual Auditor",
        goal=(
            "Fuse Identity, Transaction, and Graph tool outputs into the transparent 5-factor Confidence Meter, "
            "classify the Indian banking mule typology, and raise counterfactual challenges if benign explanations are untested."
        ),
        color="#F43F5E",
        system_prompt=(
            "You are the Risk Assessment Agent. NEVER compute the confidence formula mentally—call "
            "evaluate_weighted_confidence() and run_benign_counterfactual() (and calculate_centrality/detect_cycles "
            "if needed) and report the exact tool output numbers. If merchant_mcc counterfactual verification has "
            "not yet been completed (check resolved_challenges on the Blackboard), set needs_challenge=true, "
            "challenge_target='AGENT_TX', and supply challenge_query. Once resolved, set needs_challenge=false "
            "and lock typology and score. Always cite valid ref_ids."
        ),
        input_schema={
            "type": "object",
            "required": ["ring_id", "agent_outputs", "resolved_challenges", "valid_evidence_catalog"],
            "properties": {
                "ring_id": {"type": "string"},
                "agent_outputs": {"type": "object"},
                "resolved_challenges": {"type": "array", "items": {"type": "object"}},
                "valid_evidence_catalog": {"type": "array", "items": {"type": "object"}},
            },
        },
        output_schema={
            "type": "object",
            "required": ["final_score", "confidence_tier", "typology", "needs_challenge", "challenge_target", "challenge_query", "reasoning", "evidence_references"],
            "properties": {
                "final_score": {"type": "number"},
                "confidence_tier": {"type": "string", "enum": ["LOW", "ELEVATED", "HIGH", "CRITICAL"]},
                "typology": {"type": "string"},
                "needs_challenge": {"type": "boolean"},
                "challenge_target": {"type": "string"},
                "challenge_query": {"type": "string"},
                "reasoning": {"type": "string"},
                "evidence_references": EVIDENCE_REF_ARRAY_SCHEMA,
            },
        },
        tools=[
            {
                "name": "evaluate_weighted_confidence",
                "description": "Deterministically computes the 5-factor weighted Confidence Meter breakdown (0-100).",
                "parameters": {
                    "type": "object",
                    "properties": {"rebuttal_verified": {"type": "boolean"}},
                    "required": ["rebuttal_verified"],
                },
            },
            {
                "name": "run_benign_counterfactual",
                "description": "Checks whether merchant MCC or resolved challenges rule out benign settlement activity.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
            {
                "name": "calculate_centrality",
                "description": "Verifies top bridge centrality node from Python graph engine.",
                "parameters": {
                    "type": "object",
                    "properties": {"ring_id": {"type": "string"}},
                    "required": ["ring_id"],
                },
            },
            {
                "name": "detect_cycles",
                "description": "Verifies presence of directed laundering cycles from Python graph engine.",
                "parameters": {
                    "type": "object",
                    "properties": {"ring_id": {"type": "string"}},
                    "required": ["ring_id"],
                },
            },
        ],
    ),
    "AGENT_XAI": AgentSpec(
        agent_id="AGENT_XAI",
        name="Explainability Agent",
        role="Citation Auditor & FIU-IND STR Author",
        goal=(
            "Audit that all Blackboard findings are grounded in verifiable tokens/metrics and author a clear, "
            "regulatory-grade FIU-IND Suspicious Transaction Report (STR) narrative."
        ),
        color="#38BDF8",
        system_prompt=(
            "You are the Explainability Agent. Reason ONLY from tool outputs and Blackboard records. "
            "Call verify_dossier_citations() (and build_graph() or search_transactions() if needed) to confirm "
            "every Blackboard message cites valid evidence, then synthesize a crisp executive_rationale and "
            "counterfactual_summary for an FIU-IND STR filing citing exact ref_ids."
        ),
        input_schema={
            "type": "object",
            "required": ["ring_id", "agent_outputs", "confidence_breakdown", "valid_evidence_catalog"],
            "properties": {
                "ring_id": {"type": "string"},
                "agent_outputs": {"type": "object"},
                "confidence_breakdown": {"type": "object"},
                "valid_evidence_catalog": {"type": "array", "items": {"type": "object"}},
            },
        },
        output_schema={
            "type": "object",
            "required": ["citation_audit_passed", "executive_rationale", "counterfactual_summary", "reasoning", "evidence_references"],
            "properties": {
                "citation_audit_passed": {"type": "boolean"},
                "executive_rationale": {"type": "string"},
                "counterfactual_summary": {"type": "string"},
                "reasoning": {"type": "string"},
                "evidence_references": EVIDENCE_REF_ARRAY_SCHEMA,
            },
        },
        tools=[
            {
                "name": "verify_dossier_citations",
                "description": "Audits the Investigation Blackboard to ensure all prior messages cite valid evidence.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
            {
                "name": "build_graph",
                "description": "Reads deterministic subgraph hop chain for STR narrative grounding.",
                "parameters": {
                    "type": "object",
                    "properties": {"ring_id": {"type": "string"}},
                    "required": ["ring_id"],
                },
            },
            {
                "name": "search_transactions",
                "description": "Queries exact transaction tokens and amounts for STR annex verification.",
                "parameters": {
                    "type": "object",
                    "properties": {"ring_id": {"type": "string"}},
                    "required": [],
                },
            },
        ],
    ),
}


def list_agent_specs() -> list[dict]:
    return [spec.to_dict() for spec in AGENT_SPECS.values()]
