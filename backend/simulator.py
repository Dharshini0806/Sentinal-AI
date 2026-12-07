"""Multi-Bank Consortium Simulator: Background UPI/IMPS/NEFT + 3 Attack Injectors + Replay."""

from __future__ import annotations

import random
import threading
import time
import uuid
from typing import Callable

from backend.models import BlindTransactionEvent, LocalAccountRecord
from backend.privacy_gateway import CONSORTIUM_BANKS, SovereignPrivacyGateway


FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Rohan", "Karthik", "Neha", "Ananya", "Priya",
    "Siddharth", "Vikram", "Meera", "Ishaan", "Pooja", "Rahul", "Divya", "Arjun",
]
LAST_NAMES = [
    "Sharma", "Verma", "Nair", "Patel", "Iyer", "Reddy", "Kulkarni", "Gupta",
    "Mehta", "Joshi", "Rao", "Desai", "Malhotra", "Bose", "Menon", "Singh",
]


class ConsortiumSimulator:
    """Generates sovereign accounts and streams realistic & adversarial banking traffic."""

    def __init__(
        self,
        gateway: SovereignPrivacyGateway,
        on_event: Callable[[BlindTransactionEvent], None],
    ) -> None:
        self.gateway = gateway
        self.on_event = on_event
        self._lock = threading.RLock()
        self._running = True
        self._paused = False
        self._mode = "NORMAL"  # NORMAL | PAUSED
        self._last_attack_type: str = "LAYERING"
        self._normal_accounts: list[tuple[str, str]] = []  # (bank_id, acct_token)
        self._merchant_accounts: list[tuple[str, str]] = []
        self._thread: threading.Thread | None = None
        self._stop_flag = False
        self._seed_retail_consortium()

    def _seed_retail_consortium(self) -> None:
        rng = random.Random(42)
        for bank in CONSORTIUM_BANKS:
            for idx in range(10):
                is_merchant = idx >= 8
                name = (
                    f"{rng.choice(['KisanMart', 'MetroPay', 'SwiftFoods', 'CloudRetail'])} {bank.short_code}{idx}"
                    if is_merchant
                    else f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
                )
                acct_num = f"{rng.randint(10000000000, 99999999999)}"
                ifsc = f"{bank.ifsc_prefix}000{101 + idx}"
                pan = f"{''.join(rng.choices('ABCDEGHJKLMNPQRSTVWXYZ', k=5))}{rng.randint(1000,9999)}K"
                rec = LocalAccountRecord(
                    bank_id=bank.bank_id,
                    account_number=acct_num,
                    ifsc=ifsc,
                    upi_vpa=f"{name.lower().replace(' ', '.')}.{idx}@{bank.short_code.lower()}",
                    holder_name=name,
                    pan=pan,
                    mobile=f"+91-98{rng.randint(10000000, 99999999)}",
                    device_imei=f"IMEI-{bank.short_code}-{idx}-{rng.randint(10000,99999)}",
                    kyc_tier="FULL_CKYC",
                    account_age_days=rng.randint(180, 1900),
                    dormant_days_prior=rng.randint(0, 12),
                    balance_inr=float(rng.randint(35000, 950000)),
                    mcc_category="MERCHANT" if is_merchant else "RETAIL_INDIVIDUAL",
                )
                tok = self.gateway.register_local_account(rec)
                if is_merchant:
                    self._merchant_accounts.append((bank.bank_id, tok))
                else:
                    self._normal_accounts.append((bank.bank_id, tok))

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_flag = False
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name="consortium-sim")
        self._thread.start()

    def stop(self) -> None:
        self._stop_flag = True

    def status(self) -> dict[str, object]:
        with self._lock:
            return {
                "paused": self._paused,
                "mode": "PAUSED" if self._paused else self._mode,
                "last_attack_type": self._last_attack_type,
            }

    def set_normal_traffic(self) -> dict[str, object]:
        with self._lock:
            self._paused = False
            self._mode = "NORMAL"
            return self.status()

    def toggle_pause(self, force_pause: bool | None = None) -> dict[str, object]:
        with self._lock:
            self._paused = (not self._paused) if force_pause is None else force_pause
            return self.status()

    def _run_loop(self) -> None:
        # Emit an initial burst of 12 normal transactions so dashboard is alive on boot
        for _ in range(12):
            self._emit_normal_tx()
        while not self._stop_flag:
            time.sleep(1.35)
            with self._lock:
                paused = self._paused
            if not paused:
                self._emit_normal_tx()

    def _emit_normal_tx(self) -> None:
        src_bank, src_tok = random.choice(self._normal_accounts)
        if random.random() < 0.35:
            dst_bank, dst_tok = random.choice(self._merchant_accounts)
        else:
            dst_bank, dst_tok = random.choice(self._normal_accounts)
        if src_tok == dst_tok:
            return
        rail = random.choices(["UPI", "IMPS", "NEFT"], weights=[0.65, 0.25, 0.10])[0]
        amt = (
            round(random.uniform(250, 14500), 2)
            if rail == "UPI"
            else round(random.uniform(8000, 85000), 2)
        )
        ev = self.gateway.emit_blind_transaction(
            raw_utr=f"UTR{uuid.uuid4().hex[:12].upper()}",
            src_bank_id=src_bank,
            src_acct_token=src_tok,
            dst_bank_id=dst_bank,
            dst_acct_token=dst_tok,
            rail=rail,
            amount_inr=amt,
            timestamp_ms=int(time.time() * 1000),
            ip_prefix=f"103.{random.randint(10, 220)}.{random.randint(1, 250)}.0/24",
            scenario_tag="NORMAL",
        )
        self.on_event(ev)

    def inject_attack(self, attack_type: str) -> dict[str, object]:
        """Injects one of the 3 Indian real-time mule network typologies."""
        normalized = attack_type.upper()
        if normalized not in ("LAYERING", "SMURFING", "SYNTHETIC_RING"):
            raise ValueError(f"Unsupported attack type: {attack_type}")

        with self._lock:
            self._paused = False
            self._mode = normalized
            self._last_attack_type = normalized

        ring_id = f"RING-{normalized[:3]}-{uuid.uuid4().hex[:6].upper()}"
        threading.Thread(
            target=self._execute_attack_sequence,
            args=(normalized, ring_id),
            daemon=True,
        ).start()
        return {"ring_id": ring_id, "attack_type": normalized, "status": "INJECTED"}

    def replay_last_attack(self) -> dict[str, object]:
        with self._lock:
            last = self._last_attack_type
        return self.inject_attack(last)

    def _register_mule(
        self,
        bank_idx: int,
        holder_name: str,
        device_imei: str,
        pan: str,
        age_days: int,
        dormant_days: int,
        kyc_tier: str,
        balance: float,
    ) -> tuple[str, str]:
        bank = CONSORTIUM_BANKS[bank_idx % len(CONSORTIUM_BANKS)]
        suffix = uuid.uuid4().hex[:5].upper()
        rec = LocalAccountRecord(
            bank_id=bank.bank_id,
            account_number=f"99{random.randint(100000000, 999999999)}",
            ifsc=f"{bank.ifsc_prefix}00088{bank_idx}",
            upi_vpa=f"{holder_name.lower().replace(' ', '.')}.{suffix.lower()}@{bank.short_code.lower()}",
            holder_name=holder_name,
            pan=pan,
            mobile=f"+91-97{random.randint(10000000, 99999999)}",
            device_imei=device_imei,
            kyc_tier=kyc_tier,
            account_age_days=age_days,
            dormant_days_prior=dormant_days,
            balance_inr=balance,
            mcc_category="MULE_SUSPECT",
        )
        tok = self.gateway.register_local_account(rec)
        return bank.bank_id, tok

    def _execute_attack_sequence(self, attack_type: str, ring_id: str) -> None:
        base_ts = int(time.time() * 1000)
        if attack_type == "LAYERING":
            self._run_layering_attack(ring_id, base_ts)
        elif attack_type == "SMURFING":
            self._run_smurfing_attack(ring_id, base_ts)
        else:
            self._run_synthetic_ring_attack(ring_id, base_ts)

    def _run_layering_attack(self, ring_id: str, base_ts: int) -> None:
        """₹4.8L stolen via phishing -> split & hopped across all 4 banks in ~75 seconds."""
        victim = self._register_mule(0, "Rakesh Malhotra", "IMEI-VICTIM-8810", "ABCPM4412Q", 1120, 2, "FULL_CKYC", 620000.0)
        mule_dev = f"IMEI-SYNDICATE-{ring_id[-4:]}"
        m1 = self._register_mule(1, "Suresh K.", mule_dev, "GHJKL9012P", 14, 0, "MIN_KYC", 4200.0)
        m2 = self._register_mule(1, "Imran Sheikh", f"IMEI-M2-{ring_id[-4:]}", "LMNOP3311A", 19, 0, "MIN_KYC", 1800.0)
        m3 = self._register_mule(2, "Deepak Verma", mule_dev, "QRSTU7721B", 11, 0, "EKYC_OTP", 950.0)
        m4 = self._register_mule(2, "Kavita Devi", f"IMEI-M4-{ring_id[-4:]}", "VWXYZ1122C", 240, 210, "FULL_CKYC", 500.0)
        cashout = self._register_mule(3, "Apex Exim Traders", f"IMEI-EXIT-{ring_id[-4:]}", "BNCDE6651F", 16, 0, "EKYC_OTP", 1200.0)

        hops = [
            (victim, m1, "IMPS", 260000.0, 0),
            (victim, m2, "IMPS", 220000.0, 12000),
            (m1, m3, "UPI", 248500.0, 28000),
            (m2, m4, "IMPS", 214000.0, 41000),
            (m3, cashout, "NEFT", 245000.0, 58000),
            (m4, cashout, "IMPS", 210500.0, 72000),
        ]
        for idx, (src, dst, rail, amt, offset_ms) in enumerate(hops):
            time.sleep(0.28)
            ev = self.gateway.emit_blind_transaction(
                raw_utr=f"UTR-{ring_id}-{idx+1}",
                src_bank_id=src[0],
                src_acct_token=src[1],
                dst_bank_id=dst[0],
                dst_acct_token=dst[1],
                rail=rail,
                amount_inr=amt,
                timestamp_ms=base_ts + offset_ms,
                ip_prefix="49.36.142.0/24",
                scenario_tag="LAYERING",
                ring_id=ring_id,
            )
            self.on_event(ev)

    def _run_smurfing_attack(self, ring_id: str, base_ts: int) -> None:
        """10 structured UPI transfers just under ₹50,000 PAN threshold fanning into 2 dormant mules."""
        shared_dev = f"IMEI-SMURF-{ring_id[-4:]}"
        feeders = [
            self._register_mule(i % 3, f"Feeder Acct {i+1}", shared_dev if i % 2 == 0 else f"IMEI-FD-{i}", f"SMRF{i}1122K", 12 + i * 3, 0, "MIN_KYC", 75000.0)
            for i in range(6)
        ]
        consolidator_a = self._register_mule(3, "Nitin Enterprises", f"IMEI-CON-{ring_id[-4:]}", "CONSA9912M", 410, 265, "FULL_CKYC", 800.0)
        consolidator_b = self._register_mule(2, "Vikas Logistics", f"IMEI-CONB-{ring_id[-4:]}", "CONSB4410N", 380, 240, "FULL_CKYC", 450.0)
        exit_node = self._register_mule(3, "Global Bullion Offramp", f"IMEI-BUL-{ring_id[-4:]}", "BULLN0021P", 9, 0, "EKYC_OTP", 1500.0)

        amounts = [48900.0, 49500.0, 47800.0, 49200.0, 48400.0, 49750.0, 49100.0, 48600.0]
        for idx, amt in enumerate(amounts):
            time.sleep(0.18)
            src = feeders[idx % len(feeders)]
            dst = consolidator_a if idx < 5 else consolidator_b
            ev = self.gateway.emit_blind_transaction(
                raw_utr=f"UTR-{ring_id}-S{idx+1}",
                src_bank_id=src[0],
                src_acct_token=src[1],
                dst_bank_id=dst[0],
                dst_acct_token=dst[1],
                rail="UPI",
                amount_inr=amt,
                timestamp_ms=base_ts + idx * 9500,
                ip_prefix="103.88.19.0/24",
                scenario_tag="SMURFING",
                ring_id=ring_id,
            )
            self.on_event(ev)

        for idx, (con, amt, off) in enumerate([(consolidator_a, 239000.0, 92000), (consolidator_b, 145500.0, 108000)]):
            time.sleep(0.22)
            ev = self.gateway.emit_blind_transaction(
                raw_utr=f"UTR-{ring_id}-OUT{idx+1}",
                src_bank_id=con[0],
                src_acct_token=con[1],
                dst_bank_id=exit_node[0],
                dst_acct_token=exit_node[1],
                rail="IMPS",
                amount_inr=amt,
                timestamp_ms=base_ts + off,
                ip_prefix="103.88.19.0/24",
                scenario_tag="SMURFING",
                ring_id=ring_id,
            )
            self.on_event(ev)

    def _run_synthetic_ring_attack(self, ring_id: str, base_ts: int) -> None:
        """4 fresh KYC accounts across 4 banks sharing 1 device IMEI & rotating PAN cluster."""
        ring_device = f"IMEI-SYNTH-MASTER-{ring_id[-4:]}"
        shared_pan = f"SYNTH{ring_id[-4:]}Z"
        nodes = [
            self._register_mule(0, "Arjun K. (Synth-1)", ring_device, shared_pan, 6, 0, "EKYC_OTP", 185000.0),
            self._register_mule(1, "A. Kumar (Synth-2)", ring_device, shared_pan, 8, 0, "MIN_KYC", 1200.0),
            self._register_mule(2, "Arjun Kr (Synth-3)", ring_device, "SYNTX9912L", 5, 0, "EKYC_OTP", 900.0),
            self._register_mule(3, "K. Arjun (Synth-4)", ring_device, shared_pan, 7, 0, "MIN_KYC", 600.0),
        ]
        # Cyclic + exit edges across all 4 banks using the exact same blind device token
        edges = [
            (0, 1, "UPI", 95000.0, 0),
            (0, 2, "IMPS", 88000.0, 11000),
            (1, 2, "UPI", 92500.0, 26000),
            (2, 3, "IMPS", 176000.0, 44000),
            (3, 0, "NEFT", 42000.0, 62000),
            (3, 1, "IMPS", 131000.0, 77000),
        ]
        for idx, (s_i, d_i, rail, amt, off) in enumerate(edges):
            time.sleep(0.25)
            src = nodes[s_i]
            dst = nodes[d_i]
            ev = self.gateway.emit_blind_transaction(
                raw_utr=f"UTR-{ring_id}-Y{idx+1}",
                src_bank_id=src[0],
                src_acct_token=src[1],
                dst_bank_id=dst[0],
                dst_acct_token=dst[1],
                rail=rail,
                amount_inr=amt,
                timestamp_ms=base_ts + off,
                ip_prefix="182.71.204.0/24",
                scenario_tag="SYNTHETIC_RING",
                ring_id=ring_id,
            )
            self.on_event(ev)
