"""Deterministic forensic tools invoked by Gemini agents via function calling."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from backend.models import ConfidenceBreakdown, ConfidenceFactor

if TYPE_CHECKING:
    from backend.agents.blackboard import InvestigationBlackboard


def tool_compute_confidence_meter(
    forensics: dict[str, Any],
    id_res: dict[str, Any] | None = None,
    tx_res: dict[str, Any] | None = None,
    graph_res: dict[str, Any] | None = None,
    rebuttal_verified: bool = False,
) -> ConfidenceBreakdown:
    """Computes the exact transparent 5-factor Confidence Meter."""
    min_lat = forensics.get("min_hop_latency_sec", 120.0)
    avg_pt = forensics.get("avg_pass_through_pct", 0.0)
    vel_raw = min(100.0, (55.0 if min_lat <= 60 else 38.0) + (avg_pt * 0.45))

    if graph_res and "graph_risk_score" in graph_res:
        graph_raw = float(graph_res["graph_risk_score"])
    else:
        bank_cnt = forensics.get("bank_count", 1)
        cross_edges = forensics.get("cross_bank_edges", 0)
        fan_in = forensics.get("fan_in_max", 0)
        graph_raw = min(100.0, bank_cnt * 19.0 + min(cross_edges, 8) * 4.5 + (fan_in >= 4) * 14.0)

    if id_res and "identity_risk_score" in id_res:
        id_base = float(id_res["identity_risk_score"])
    else:
        id_base = min(
            100.0,
            len(forensics.get("shared_devices", [])) * 38.0
            + len(forensics.get("shared_pans", [])) * 22.0
            + len(forensics.get("fresh_kyc_accounts", [])) * 14.0
            + len(forensics.get("dormant_reactivated", [])) * 18.0,
        )
    id_raw = max(
        55.0 if forensics.get("fresh_kyc_accounts") or forensics.get("dormant_reactivated") else 30.0,
        id_base,
    )

    smurf_cnt = forensics.get("smurf_tx_count", 0)
    rails = len(forensics.get("rails_used", []))
    struct_raw = min(100.0, smurf_cnt * 15.0 + rails * 26.0)

    merchant_cnt = forensics.get("merchant_mcc_count", 0)
    consensus_raw = (
        94.0 if (rebuttal_verified and merchant_cnt == 0) else (84.0 if merchant_cnt == 0 else 58.0)
    )

    dev_cnt = len(forensics.get("shared_devices", []))
    fresh_cnt = len(forensics.get("fresh_kyc_accounts", []))
    dev_word = "collision" if dev_cnt == 1 else "collisions"
    rail_word = "rail" if rails == 1 else "rails"
    tx_word = "tx" if smurf_cnt == 1 else "txs"

    specs = [
        ("velocity_passthrough", "Velocity & Pass-Through", 0.25, vel_raw, f"Min hop {min_lat}s, pass-through {avg_pt}%"),
        ("graph_topology", "Cross-Bank Graph Topology", 0.25, graph_raw, f"{forensics.get('bank_count', 1)} banks, {forensics.get('cross_bank_edges', 0)} bridges"),
        ("identity_collision", "Identity & Device Collision", 0.20, id_raw, f"{dev_cnt} device {dev_word}, {fresh_cnt} fresh KYC"),
        ("threshold_evasion", "Structuring & Rail Evasion", 0.15, struct_raw, f"{smurf_cnt} sub-₹50k {tx_word}, {rails} payment {rail_word}"),
        ("agent_consensus", "Agent Consensus & Counterfactual", 0.15, consensus_raw, "Zero merchant MCC overlap; rebuttal verified" if rebuttal_verified else "Specialist convergence"),
    ]

    factors: list[ConfidenceFactor] = []
    total = 0.0
    for key, label, weight, raw, summary in specs:
        pts = round(raw * weight, 2)
        total += pts
        factors.append(
            ConfidenceFactor(
                key=key,
                label=label,
                weight=weight,
                raw_score=round(raw, 1),
                weighted_points=pts,
                evidence_summary=summary,
            )
        )

    final_score = round(min(99.4, total), 1)
    tier = (
        "CRITICAL"
        if final_score >= 85.0
        else ("HIGH" if final_score >= 70.0 else ("ELEVATED" if final_score >= 55.0 else "LOW"))
    )
    formula = " + ".join(f"({f.raw_score:.0f} × {int(f.weight * 100)}%)" for f in factors) + f" = {final_score:.1f}"
    return ConfidenceBreakdown(final_score=final_score, tier=tier, formula=formula, factors=factors)


def execute_agent_tool(
    tool_name: str,
    args: dict[str, Any],
    blackboard: InvestigationBlackboard,
) -> dict[str, Any]:
    """Executes a registered deterministic forensic tool against GraphEngine and Blackboard."""
    f = blackboard.forensics
    ge = blackboard.graph_engine
    ring_id = str(args.get("ring_id") or blackboard.ring_id)

    if tool_name == "read_blackboard_summary":
        return blackboard.to_prompt_context()

    if tool_name == "execute_containment_playbook":
        score = float(args.get("confidence_score", 0))
        tier = (
            "CRITICAL_CONSORTIUM_FREEZE_AND_STR"
            if score >= 85.0
            else ("RECOMMEND_PND_HOLD" if score >= 70.0 else ("STEP_UP_CHALLENGE" if score >= 55.0 else "MONITOR"))
        )
        return {"containment_tier": tier, "banks_notified": f.get("banks", [])}

    # --- Core 7+ Forensic & Graph Tools ---

    if tool_name == "search_transactions":
        if ge:
            txs = ge.search_transactions(
                ring_id=args.get("ring_id") or blackboard.ring_id,
                bank_id=args.get("bank_id"),
                acct_token=args.get("acct_token"),
                rail=args.get("rail"),
                min_amount_inr=args.get("min_amount_inr"),
                max_amount_inr=args.get("max_amount_inr"),
            )
        else:
            txs = f.get("edges", [])
        return {"count": len(txs), "transactions": txs[:20]}

    if tool_name == "get_customer":
        acct_token = str(args.get("acct_token", "")).strip()
        if ge and acct_token:
            return ge.get_customer_profile(acct_token)
        return {"acct_token": acct_token, "found": False}

    if tool_name == "fetch_bank_history":
        bank_id = args.get("bank_id")
        acct_token = args.get("acct_token")
        if ge:
            return ge.fetch_bank_history(bank_id=bank_id, acct_token=acct_token)
        return {"bank_id": bank_id, "acct_token": acct_token, "transactions": f.get("edges", [])}

    if tool_name == "lookup_device_token":
        dev_tok = args.get("device_token")
        if ge:
            return ge.lookup_device_token(device_token=dev_tok, ring_id=ring_id)
        return {"ring_id": ring_id, "shared_devices": f.get("shared_devices", []), "collision_count": len(f.get("shared_devices", []))}

    if tool_name == "build_graph":
        if ge:
            sub = ge.get_ring_subgraph(ring_id)
            return {
                "ring_id": ring_id,
                "node_count": len(sub["nodes"]),
                "edge_count": len(sub["edges"]),
                "bank_count": f.get("bank_count", 1),
                "banks": f.get("banks", []),
                "cross_bank_edges": f.get("cross_bank_edges", 0),
                "ring_duration_sec": f.get("ring_duration_sec", 0),
                "primary_chain": f.get("primary_chain", []),
                "nodes": sub["nodes"][:12],
            }
        return {
            "ring_id": ring_id,
            "bank_count": f.get("bank_count", 1),
            "banks": f.get("banks", []),
            "cross_bank_edges": f.get("cross_bank_edges", 0),
            "primary_chain": f.get("primary_chain", []),
        }

    if tool_name == "calculate_centrality":
        if ge:
            return ge.calculate_centrality(ring_id)
        return {
            "ring_id": ring_id,
            "max_fan_in": f.get("fan_in_max", 0),
            "max_fan_out": f.get("fan_out_max", 0),
            "node_centrality": [],
        }

    if tool_name == "detect_cycles":
        if ge:
            return ge.detect_cycles(ring_id)
        return {"ring_id": ring_id, "cycle_count": 0, "has_round_trip_loop": False, "cycles": []}

    # --- Specialist Supporting Tools ---

    if tool_name == "check_pan_token_reuse":
        return {
            "shared_pans": f.get("shared_pans", []),
            "pan_collision_count": len(f.get("shared_pans", [])),
        }

    if tool_name == "get_kyc_dormancy_profile":
        return {
            "fresh_kyc_accounts": f.get("fresh_kyc_accounts", []),
            "dormant_reactivated": f.get("dormant_reactivated", []),
        }

    if tool_name == "compute_passthrough_velocity":
        return {
            "avg_pass_through_pct": f.get("avg_pass_through_pct", 0.0),
            "min_hop_latency_sec": f.get("min_hop_latency_sec", 0.0),
            "pass_through_nodes": f.get("pass_through_nodes", []),
            "rails_used": f.get("rails_used", []),
        }

    if tool_name == "detect_smurfing_bands":
        return {
            "smurf_tx_count": f.get("smurf_tx_count", 0),
            "smurf_tx_tokens": f.get("smurf_tx_tokens", []),
            "threshold_corridor": "INR 45,000 - 49,999 (PAN limit evasion)",
        }

    if tool_name == "verify_merchant_mcc_counterfactual":
        return {
            "merchant_mcc_count": f.get("merchant_mcc_count", 0),
            "avg_pass_through_pct": f.get("avg_pass_through_pct", 0.0),
            "min_hop_latency_sec": f.get("min_hop_latency_sec", 0.0),
            "is_benign_merchant_pattern": f.get("merchant_mcc_count", 0) > 0,
        }

    if tool_name == "evaluate_weighted_confidence":
        rebuttal_verified = bool(args.get("rebuttal_verified", len(blackboard.resolved_challenges) > 0))
        bd = tool_compute_confidence_meter(
            f,
            id_res=blackboard.agent_outputs.get("AGENT_ID"),
            tx_res=blackboard.agent_outputs.get("AGENT_TX"),
            graph_res=blackboard.agent_outputs.get("AGENT_GRAPH"),
            rebuttal_verified=rebuttal_verified,
        )
        out = bd.to_dict()
        blackboard.confidence_breakdown = out
        return out

    if tool_name == "run_benign_counterfactual":
        return {
            "merchant_mcc_count": f.get("merchant_mcc_count", 0),
            "resolved_challenges": blackboard.resolved_challenges,
            "tx_agent_verified_non_merchant": bool(
                blackboard.agent_outputs.get("AGENT_TX", {}).get("is_benign_merchant_pattern") is False
                and len(blackboard.resolved_challenges) > 0
            ),
        }

    if tool_name == "verify_dossier_citations":
        total_msgs = len(blackboard.messages)
        cited_msgs = sum(1 for m in blackboard.messages if len(m.evidence_references) > 0)
        return {
            "total_blackboard_messages": total_msgs,
            "cited_messages": cited_msgs,
            "valid_evidence_count": len(blackboard.valid_refs),
            "citation_audit_passed": total_msgs > 0 and cited_msgs == total_msgs,
        }

    raise ValueError(f"Unknown tool: {tool_name}")
