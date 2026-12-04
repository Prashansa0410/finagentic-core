"""Direct Preference Optimization (DPO) loss calculation and implicit reward verification."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class DPOResult:
    """Numerical breakdown of a DPO preference pair evaluation."""

    ratio_preferred: float
    ratio_rejected: float
    log_ratio_preferred: float
    log_ratio_rejected: float
    scaled_margin: float
    sigmoid_prob: float
    dpo_loss: float


def compute_dpo_loss(
    p_preferred_policy: float,
    p_rejected_policy: float,
    p_preferred_ref: float,
    p_rejected_ref: float,
    beta: float = 1.0,
) -> DPOResult:
    """Compute exact DPO loss ``-ln(sigma(beta * [ln(pi/pi_ref)(y_w) - ln(pi/pi_ref)(y_l)]))``."""
    probs = (p_preferred_policy, p_rejected_policy, p_preferred_ref, p_rejected_ref)
    if any(p <= 0.0 or p > 1.0 for p in probs):
        raise ValueError("All policy probabilities must lie in (0.0, 1.0].")
    if beta <= 0.0:
        raise ValueError("Temperature parameter beta must be positive.")

    ratio_w = p_preferred_policy / p_preferred_ref
    ratio_l = p_rejected_policy / p_rejected_ref
    log_w = math.log(ratio_w)
    log_l = math.log(ratio_l)
    margin = beta * (log_w - log_l)
    sigmoid = 1.0 / (1.0 + math.exp(-margin))
    loss = -math.log(sigmoid)

    return DPOResult(
        ratio_preferred=ratio_w,
        ratio_rejected=ratio_l,
        log_ratio_preferred=log_w,
        log_ratio_rejected=log_l,
        scaled_margin=margin,
        sigmoid_prob=sigmoid,
        dpo_loss=loss,
    )
