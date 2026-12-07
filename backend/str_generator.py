"""FIU-IND Suspicious Transaction Report (STR) Generator grounded in Dossier Citations."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.models import ConfidenceBreakdown
from backend.privacy_gateway import BANK_BY_ID


def build_fiu_ind_str(
    *,
    case_id: str,
    ring_id: str,
    typology: str,
    forensics: dict[str, Any],
    confidence: ConfidenceBreakdown,
    executive_rationale: str,
    recommended_action: str,
) -> dict[str, Any]:
    """Produces a structured FIU-IND STR compliant report over Zero-PII tokens."""
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    banks = [
        f"{BANK_BY_ID[b].name} ({BANK_BY_ID[b].short_code})" if b in BANK_BY_ID else b
        for b in forensics.get("banks", [])
    ]
    edges = forensics.get("edges", [])
    annex = [
        {
            "seq": idx + 1,
            "tx_token": e["tx_token"],
            "timestamp_ms": e["timestamp_ms"],
            "src_bank": e["src_bank_id"],
            "src_acct_token": e["src_acct_token"],
            "dst_bank": e["dst_bank_id"],
            "dst_acct_token": e["dst_acct_token"],
            "rail": e["rail"],
            "amount_inr": e["amount_inr"],
        }
        for idx, e in enumerate(edges)
    ]

    return {
        "report_id": f"FIU-STR-{case_id.replace('CASE-', '')}",
        "generated_at_utc": now_iso,
        "regulatory_framework": "PMLA 2002 / FIU-IND Electronic STR Schema (India Real-Time Rails)",
        "privacy_mode": "ZERO_PII_FEDERATED_TOKENS (Local Bank Vault Unmasking Required Upon PND Hold)",
        "reporting_consortium": banks,
        "suspicion_category": typology,
        "confidence_score": confidence.final_score,
        "confidence_tier": confidence.tier,
        "confidence_formula": confidence.formula,
        "total_exposure_inr": forensics.get("unique_exposure_inr", 0.0),
        "total_hop_volume_inr": forensics.get("total_hop_volume_inr", 0.0),
        "rails_implicated": forensics.get("rails_used", []),
        "indicators": {
            "cross_bank_hops": forensics.get("cross_bank_edges", 0),
            "min_hop_latency_sec": forensics.get("min_hop_latency_sec", 0),
            "avg_pass_through_pct": forensics.get("avg_pass_through_pct", 0),
            "sub_50k_smurf_count": forensics.get("smurf_tx_count", 0),
            "shared_device_collisions": len(forensics.get("shared_devices", [])),
            "fresh_kyc_accounts": len(forensics.get("fresh_kyc_accounts", [])),
            "dormant_reactivations": len(forensics.get("dormant_reactivated", [])),
        },
        "ground_of_suspicion_narrative": executive_rationale,
        "recommended_consortium_action": recommended_action,
        "transaction_annex": annex,
    }
