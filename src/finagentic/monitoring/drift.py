"""Population Stability Index (PSI) drift detection and automated circuit-breaker remediation."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

DEFAULT_DRIFT_THRESHOLD_PSI: float = 0.25


def compute_psi(actual_dist: Sequence[float], expected_dist: Sequence[float], eps: float = 1e-3) -> float:
    """Compute Population Stability Index: ``sum((actual - expected) * ln(actual / expected))``."""
    if len(actual_dist) != len(expected_dist):
        raise ValueError("Actual and expected distributions must have identical length.")
    psi = 0.0
    for act, exp in zip(actual_dist, expected_dist):
        act_safe = max(float(act), eps)
        exp_safe = max(float(exp), eps)
        psi += (act_safe - exp_safe) * math.log(act_safe / exp_safe)
    return psi


@dataclass(frozen=True)
class DriftReport:
    """Structured telemetry snapshot for a single production traffic batch."""

    batch_id: str
    psi: float
    is_drift: bool
    status: str
    remediation: Optional[Dict[str, Any]] = None


class DriftMonitor:
    """Monitors workflow category distributions against baseline and trips a circuit breaker on drift."""

    def __init__(
        self,
        baseline_distribution: Sequence[float] = (0.10, 0.20, 0.50, 0.20),
        psi_threshold: float = DEFAULT_DRIFT_THRESHOLD_PSI,
    ) -> None:
        total = sum(baseline_distribution)
        if total <= 0:
            raise ValueError("Baseline distribution must have positive sum.")
        self.baseline = [v / total for v in baseline_distribution]
        self.psi_threshold = psi_threshold
        self.circuit_breaker_engaged: bool = False
        self.remediation_log: List[Dict[str, Any]] = []

    def evaluate_batch(self, batch_id: str, category_counts: Sequence[int], error_rate: float = 0.0) -> DriftReport:
        """Evaluate a traffic batch against baseline and engage automated remediation if PSI breaches threshold."""
        total = sum(category_counts)
        if total <= 0:
            raise ValueError("Batch category counts must sum to a positive integer.")

        actual_dist = [c / total for c in category_counts]
        psi = compute_psi(actual_dist, self.baseline)
        is_drift = psi > self.psi_threshold
        remediation: Optional[Dict[str, Any]] = None

        if is_drift:
            status = f"DRIFT ALERT (PSI={psi:.4f} > {self.psi_threshold})"
            if not self.circuit_breaker_engaged:
                self.circuit_breaker_engaged = True
                remediation = {
                    "timestamp": time.time(),
                    "triggered_by_batch": batch_id,
                    "psi_value": round(psi, 4),
                    "error_rate_pct": error_rate,
                    "remediation_actions": [
                        "Activated Fraud-Priority Routing queue",
                        "Enforced mandatory Step-Up Two-Factor Authentication (OTP) on card endpoints",
                        "Dispatched real-time alert to on-call Tier-2 Security Supervisors",
                        "Lowered automated fee waiver and provisional credit limits from $500 to $100",
                    ],
                    "circuit_breaker_status": "ENGAGED",
                }
                self.remediation_log.append(remediation)
        else:
            status = "Normal (In-Control)"

        return DriftReport(
            batch_id=batch_id,
            psi=round(psi, 4),
            is_drift=is_drift,
            status=status,
            remediation=remediation,
        )
