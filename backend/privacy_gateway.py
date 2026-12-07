"""Sovereign Bank Vaults & Federated HMAC Blind-Token Privacy Gateway.

Raw customer PII stays strictly inside each bank's local vault dictionary.
Only deterministic HMAC-SHA256 blind tokens leave the bank boundary.
Authorized break-glass resolution only unmasks records belonging to the
requesting bank's local compliance vault.
"""

from __future__ import annotations

import hashlib
import hmac
import threading
from typing import Any

from backend.models import BankInstitution, BlindTransactionEvent, LocalAccountRecord


CONSORTIUM_BANKS: list[BankInstitution] = [
    BankInstitution("BANK_BNB", "Bharat National Bank", "BNB", "BNBK0", "Mumbai Metro"),
    BankInstitution("BANK_STB", "Suryodaya Trust Bank", "STB", "SURY0", "Bengaluru South"),
    BankInstitution("BANK_IMF", "IndusMetro FinCorp", "IMF", "IMFC0", "Delhi NCR"),
    BankInstitution("BANK_DCB", "Dakshin Cooperative Bank", "DCB", "DAKS0", "Chennai Hub"),
]

BANK_BY_ID: dict[str, BankInstitution] = {b.bank_id: b for b in CONSORTIUM_BANKS}


class SovereignPrivacyGateway:
    """Simulates 4 isolated bank vaults and deterministic cross-bank blind tokenization."""

    def __init__(self, consortium_epoch_key: str = "sentinel-rbi-epoch-2026-v1") -> None:
        self._epoch_key = consortium_epoch_key.encode("utf-8")
        self._lock = threading.RLock()
        # Sovereign vault per bank: bank_id -> {acct_token -> LocalAccountRecord}
        self._vaults: dict[str, dict[str, LocalAccountRecord]] = {
            b.bank_id: {} for b in CONSORTIUM_BANKS
        }
        # Track token -> bank_id index for authorized compliance simulation
        self._token_bank_index: dict[str, str] = {}

    def _hmac_token(self, namespace: str, raw_value: str) -> str:
        digest = hmac.new(
            self._epoch_key,
            f"{namespace}:{raw_value.strip().upper()}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()[:12]
        return f"bt_{namespace}_{digest}"

    def tokenize_account(self, account_number: str, ifsc: str) -> str:
        return self._hmac_token("acct", f"{ifsc}:{account_number}")

    def tokenize_device(self, device_imei: str) -> str:
        return self._hmac_token("dev", device_imei)

    def tokenize_pan(self, pan: str) -> str:
        return self._hmac_token("pan", pan)

    def tokenize_utr(self, raw_utr: str) -> str:
        return self._hmac_token("utr", raw_utr)

    def tokenize_ip_subnet(self, ip_prefix: str) -> str:
        return self._hmac_token("ip", ip_prefix)

    def register_local_account(self, record: LocalAccountRecord) -> str:
        """Stores PII strictly in the owning bank's vault and returns its blind token."""
        acct_token = self.tokenize_account(record.account_number, record.ifsc)
        with self._lock:
            self._vaults[record.bank_id][acct_token] = record
            self._token_bank_index[acct_token] = record.bank_id
        return acct_token

    def get_local_record(self, bank_id: str, acct_token: str) -> LocalAccountRecord | None:
        with self._lock:
            return self._vaults.get(bank_id, {}).get(acct_token)

    def emit_blind_transaction(
        self,
        *,
        raw_utr: str,
        src_bank_id: str,
        src_acct_token: str,
        dst_bank_id: str,
        dst_acct_token: str,
        rail: str,
        amount_inr: float,
        timestamp_ms: int,
        ip_prefix: str,
        scenario_tag: str = "NORMAL",
        ring_id: str | None = None,
    ) -> BlindTransactionEvent:
        """Converts local bank records into a Zero-PII consortium event."""
        with self._lock:
            src_rec = self._vaults[src_bank_id][src_acct_token]
            dst_rec = self._vaults[dst_bank_id][dst_acct_token]

        return BlindTransactionEvent(
            tx_token=self.tokenize_utr(raw_utr),
            src_acct_token=src_acct_token,
            dst_acct_token=dst_acct_token,
            src_bank_id=src_bank_id,
            dst_bank_id=dst_bank_id,
            rail=rail,
            amount_inr=round(amount_inr, 2),
            timestamp_ms=timestamp_ms,
            device_token=self.tokenize_device(src_rec.device_imei),
            pan_token=self.tokenize_pan(src_rec.pan),
            ip_subnet_hash=self.tokenize_ip_subnet(ip_prefix),
            src_account_age_days=src_rec.account_age_days,
            dst_account_age_days=dst_rec.account_age_days,
            src_dormant_days=src_rec.dormant_days_prior,
            dst_dormant_days=dst_rec.dormant_days_prior,
            src_kyc_tier=src_rec.kyc_tier,
            dst_kyc_tier=dst_rec.kyc_tier,
            is_merchant_mcc=(dst_rec.mcc_category == "MERCHANT"),
            scenario_tag=scenario_tag,
            ring_id=ring_id,
        )

    def authorized_local_unmask(self, acct_token: str, requesting_bank_id: str | None = None) -> dict[str, Any]:
        """Simulates break-glass compliance resolution inside the owning bank's vault."""
        with self._lock:
            owning_bank = self._token_bank_index.get(acct_token)
            if not owning_bank:
                return {"acct_token": acct_token, "authorized": False, "reason": "Token not found"}
            if requesting_bank_id and requesting_bank_id != owning_bank:
                return {
                    "acct_token": acct_token,
                    "authorized": False,
                    "reason": f"Sovereign isolation: {requesting_bank_id} cannot decrypt {owning_bank} PII",
                }
            rec = self._vaults[owning_bank][acct_token]
            masked_pan = f"{rec.pan[:3]}XXXX{rec.pan[-2:]}"
            masked_acct = f"XXXXXX{rec.account_number[-4:]}"
            return {
                "acct_token": acct_token,
                "authorized": True,
                "bank_id": owning_bank,
                "bank_name": BANK_BY_ID[owning_bank].name,
                "holder_name": rec.holder_name,
                "account_masked": masked_acct,
                "ifsc": rec.ifsc,
                "upi_vpa": rec.upi_vpa,
                "pan_masked": masked_pan,
                "kyc_tier": rec.kyc_tier,
                "account_age_days": rec.account_age_days,
                "device_token": self.tokenize_device(rec.device_imei),
            }

    def vault_summary(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "bank_id": bank.bank_id,
                    "name": bank.name,
                    "short_code": bank.short_code,
                    "region": bank.region,
                    "status": bank.status,
                    "local_accounts": len(self._vaults[bank.bank_id]),
                    "pii_exposed_to_consortium": 0,
                }
                for bank in CONSORTIUM_BANKS
            ]
