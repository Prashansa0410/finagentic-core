"""Unit tests for PSI drift monitoring, automated circuit breaker, and DPO alignment loss."""

import math

import pytest

from finagentic.monitoring import DriftMonitor, compute_dpo_loss, compute_psi


def test_psi_zero_for_identical_distributions():
    dist = [0.10, 0.20, 0.50, 0.20]
    assert math.isclose(compute_psi(dist, dist), 0.0, abs_tol=1e-9)


def test_drift_monitor_trips_circuit_breaker_on_fraud_surge():
    monitor = DriftMonitor(baseline_distribution=(0.10, 0.20, 0.50, 0.20), psi_threshold=0.25)

    stable = monitor.evaluate_batch("Batch_1", [1, 2, 5, 2], error_rate=0.0)
    assert stable.is_drift is False
    assert monitor.circuit_breaker_engaged is False

    surge = monitor.evaluate_batch("Batch_4", [6, 3, 1, 0], error_rate=30.0)
    assert surge.is_drift is True
    assert surge.psi > 0.25
    assert monitor.circuit_breaker_engaged is True
    assert surge.remediation is not None
    assert surge.remediation["circuit_breaker_status"] == "ENGAGED"


def test_dpo_loss_matches_analytical_reference():
    res = compute_dpo_loss(
        p_preferred_policy=0.65,
        p_rejected_policy=0.10,
        p_preferred_ref=0.30,
        p_rejected_ref=0.50,
        beta=1.0,
    )
    assert math.isclose(res.ratio_preferred, 0.65 / 0.30, rel_tol=1e-6)
    assert math.isclose(res.ratio_rejected, 0.10 / 0.50, rel_tol=1e-6)
    assert math.isclose(res.scaled_margin, 2.3826278, rel_tol=1e-5)
    assert math.isclose(res.dpo_loss, 0.088304, abs_tol=1e-4)

    with pytest.raises(ValueError):
        compute_dpo_loss(0.0, 0.1, 0.3, 0.5)
